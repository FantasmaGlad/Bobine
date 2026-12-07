use crate::base64;
use crate::image;
use crate::{aiff, flac, mp3, mp4, ogg, wav};
use lofty::config::{apply_global_options, GlobalOptions, ParseOptions, ParsingMode};
use lofty::file::{AudioFile, FileType};
use lofty::probe::Probe;
use serde_json::{json, Value};
use std::fs::File;
use std::io::{BufReader, Read, Seek};
use std::path::Path;

mod errors;
mod layout;
mod source;
mod tags;
#[cfg(test)]
mod tests;

pub(crate) use errors::{
    ambiguous, ambiguous_cover, changed, corrupt, cover_error, limit, read_exact, unsupported,
    Result,
};
pub(crate) use layout::{BudgetReader, Duration, Layout, Picture};
pub(crate) use source::{checked_metadata, open_unchanged};
pub(crate) use tags::insert;
use tags::metadata;

pub(crate) const MAX_FILE_BYTES: u64 = 512 * 1024 * 1024;
pub(crate) const MAX_METADATA_BYTES: usize = 4 * 1024 * 1024;
pub(crate) const MAX_TEXT_BYTES: usize = 64 * 1024;
const MAX_READ_BYTES: usize = 16 * 1024 * 1024;
pub(crate) const MAX_CHAIN_BYTES: u64 = 128 * 1024 * 1024;
const MAX_GAPLESS_TRIM_SECONDS: f64 = 0.4;

#[derive(Clone, Copy, PartialEq)]
enum Kind {
    Mp3,
    Flac,
    Wav,
    Mp4,
    Ogg,
    Aiff,
}

impl Kind {
    fn of(extension: &str) -> Option<Self> {
        Some(match extension {
            "mp3" => Self::Mp3,
            "flac" => Self::Flac,
            "wav" => Self::Wav,
            "m4a" => Self::Mp4,
            "ogg" | "opus" => Self::Ogg,
            "aiff" | "aif" => Self::Aiff,
            _ => return None,
        })
    }
    fn lofty(self) -> Option<FileType> {
        match self {
            Self::Mp3 => Some(FileType::Mpeg),
            Self::Flac => Some(FileType::Flac),
            Self::Wav => Some(FileType::Wav),
            _ => None,
        }
    }
}

pub(crate) const FORMATS: [&str; 8] = ["mp3", "flac", "wav", "m4a", "ogg", "opus", "aiff", "aif"];

fn scan_layout<R: Read + Seek>(
    reader: &mut R,
    kind: Kind,
    length: u64,
    cover_only: bool,
) -> Result<Layout> {
    match kind {
        Kind::Mp3 => mp3::scan(reader, length, cover_only),
        Kind::Flac => flac::scan(reader, length, cover_only),
        Kind::Wav => wav::scan(reader, length),
        Kind::Mp4 => mp4::scan(reader, length, cover_only),
        Kind::Ogg => ogg::scan(reader, length, cover_only),
        Kind::Aiff => aiff::scan(reader, length),
    }
}

fn resolve_duration(
    reader: &mut BufReader<BudgetReader<File>>,
    layout: &Layout,
    kind: Kind,
) -> Result<f64> {
    match (layout.duration, kind.lofty()) {
        (Duration::Exact(seconds), _) => positive(seconds),
        (Duration::Checked(reference), Some(file_type)) => {
            let parsed = lofty_duration(reader, file_type)?;
            if !reference.is_finite() || reference <= 0.0 {
                return Err(corrupt());
            }
            if parsed - reference < -0.001 || parsed - reference > MAX_GAPLESS_TRIM_SECONDS {
                return Err(ambiguous());
            }
            Ok(reference)
        }
        (Duration::Lofty, Some(file_type)) => lofty_duration(reader, file_type),
        _ => Err(unsupported()),
    }
}

pub(crate) fn inspect(path: &str, profile: &str, cover_only: bool) -> Result<Value> {
    let path = Path::new(path);
    let info = checked_metadata(path, MAX_FILE_BYTES)?;
    let format = path
        .extension()
        .and_then(|extension| extension.to_str())
        .map(str::to_ascii_lowercase)
        .ok_or_else(unsupported)?;
    let kind = Kind::of(&format).ok_or_else(unsupported)?;
    let (file, opened) = open_unchanged(path, &info)?;
    let chain = if kind == Kind::Mp3 && opened.len() <= MAX_CHAIN_BYTES {
        opened.len() as usize
    } else {
        0
    };
    let mut reader = BufReader::new(BudgetReader {
        inner: file,
        remaining: MAX_READ_BYTES + chain,
    });
    let layout = scan_layout(&mut reader, kind, opened.len(), cover_only)?;
    let duration = resolve_duration(&mut reader, &layout, kind)?;
    let after = reader.get_ref().inner.metadata().map_err(|_| corrupt())?;
    if after.len() != opened.len() || after.modified().ok() != opened.modified().ok() {
        return Err(changed());
    }
    if cover_only {
        return Ok(json!({"status":"ok","cover":cover(&layout)?}));
    }
    Ok(
        json!({"status":"ok","profile":profile,"format":format,"metadata":metadata(&layout.tags, duration)}),
    )
}

fn positive(seconds: f64) -> Result<f64> {
    if seconds.is_finite() && seconds > 0.0 {
        Ok(seconds)
    } else {
        Err(corrupt())
    }
}

fn lofty_duration(reader: &mut BufReader<BudgetReader<File>>, file_type: FileType) -> Result<f64> {
    reader.rewind().map_err(|_| corrupt())?;
    apply_global_options(
        GlobalOptions::new()
            .allocation_limit(MAX_METADATA_BYTES)
            .use_custom_resolvers(false)
            .preserve_format_specific_items(false),
    );
    let options = ParseOptions::new()
        .parsing_mode(ParsingMode::Strict)
        .implicit_conversions(false)
        .read_tags(false)
        .read_cover_art(false);
    let tagged = Probe::with_file_type(&mut *reader, file_type)
        .options(options)
        .read()
        .map_err(|_| {
            if reader.get_ref().remaining == 0 {
                limit()
            } else {
                corrupt()
            }
        })?;
    positive(tagged.properties().duration().as_secs_f64())
}

fn cover(layout: &Layout) -> Result<Value> {
    match (layout.pictures, &layout.picture) {
        (0, _) => Ok(Value::Null),
        (1, Some(picture)) => {
            let mime = image::classify(&picture.data, picture.declared.as_deref())?;
            Ok(
                json!({"mime":mime,"bytes":picture.data.len(),"data_base64":base64::encode(&picture.data)}),
            )
        }
        _ => Err(ambiguous_cover()),
    }
}
