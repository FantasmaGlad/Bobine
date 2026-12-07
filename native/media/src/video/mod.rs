use crate::audio::{changed, checked_metadata, limit, open_unchanged, read_exact, BudgetReader};
use crate::mp4::boxes::{boxes, once};
use crate::mp4::{box_header, header_times};
use crate::MediaError;
use serde_json::{json, Value};
use std::io::{BufReader, Read, Seek, SeekFrom};
use std::path::Path;
use track::{Stream, Track};

mod aac;
mod avc;
mod bits;
mod table;
#[cfg(test)]
mod tests;
mod track;

pub(crate) type Result<T> = std::result::Result<T, MediaError>;

pub(crate) const FORMATS: [&str; 3] = ["mp4", "m4v", "mov"];
const MAX_VIDEO_BYTES: u64 = 1 << 40;
const MAX_MOOV_BYTES: u64 = 32 * 1024 * 1024;
const MAX_READ_BYTES: usize = 33 * 1024 * 1024;
const MAX_TOP_BOXES: usize = 4096;
const MAX_TRACKS: usize = 16;
const BRANDS: [&[u8; 4]; 10] = [
    b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"qt  ",
];

pub(crate) fn corrupt() -> MediaError {
    MediaError::new("corrupt", "Invalid or truncated video data")
}
pub(crate) fn unsupported() -> MediaError {
    MediaError::new("unsupported", "Video layout is outside the native subset")
}
pub(crate) fn ambiguous() -> MediaError {
    MediaError::new(
        "ambiguous_metadata",
        "Video metadata cannot be mapped without ambiguity",
    )
}

fn brand<R: Read>(reader: &mut R, body: u64) -> Result<()> {
    if !(8..=256).contains(&body) {
        return Err(unsupported());
    }
    let mut data = vec![0; body as usize];
    read_exact(reader, &mut data)?;
    if !BRANDS.iter().any(|known| data[..4] == known[..]) {
        return Err(unsupported());
    }
    Ok(())
}

fn movie_box<R: Read + Seek>(reader: &mut R, file_len: u64) -> Result<Vec<u8>> {
    let (mut position, mut seen) = (0_u64, 0_usize);
    let mut moov: Option<Vec<u8>> = None;
    while position < file_len {
        seen += 1;
        if seen > MAX_TOP_BOXES {
            return Err(limit());
        }
        let (kind, size, body) = box_header(reader, position, file_len)?;
        match &kind {
            b"ftyp" if position == 0 => brand(reader, body)?,
            _ if position == 0 => return Err(unsupported()),
            b"moov" if moov.is_some() => return Err(ambiguous()),
            b"moov" if body > MAX_MOOV_BYTES => return Err(limit()),
            b"moov" => {
                let mut data = vec![0; body as usize];
                read_exact(reader, &mut data)?;
                moov = Some(data);
            }
            b"mdat" | b"free" | b"skip" | b"wide" => {}
            _ => return Err(unsupported()),
        }
        position += size;
        reader
            .seek(SeekFrom::Start(position))
            .map_err(|_| corrupt())?;
    }
    moov.ok_or_else(corrupt)
}

fn ratio(numerator: u128, denominator: u128) -> String {
    let (mut a, mut b) = (numerator, denominator);
    while b != 0 {
        (a, b) = (b, a % b);
    }
    format!("{}/{}", numerator / a, denominator / a)
}

fn rescale(value: u128, multiplier: u128, divisor: u128) -> u128 {
    (value * multiplier + divisor / 2) / divisor
}

fn stream_json(track: &Track) -> Result<Value> {
    Ok(match track::stream(track)? {
        Stream::Video {
            width,
            height,
            pix_fmt,
            delta,
        } => json!({
            "codec_type": "video",
            "codec_name": "h264",
            "width": width,
            "height": height,
            "pix_fmt": pix_fmt,
            "r_frame_rate": ratio(u128::from(track.scale), u128::from(delta)),
            "avg_frame_rate": ratio(u128::from(track.samples) * u128::from(track.scale), u128::from(track.ticks)),
            "bit_rate": rescale(u128::from(track.bytes), u128::from(track.scale) * 8, u128::from(track.duration.min(track.ticks))).to_string(),
        }),
        Stream::Audio { channels } => json!({
            "codec_type": "audio",
            "codec_name": "aac",
            "channels": channels,
        }),
    })
}

fn movie(moov: &[u8]) -> Result<Value> {
    let (mut header, mut traks, mut user_before) = (None, Vec::new(), Vec::new());
    for (kind, inner) in boxes(moov)? {
        match &kind {
            b"mvhd" => once(&mut header, inner)?,
            b"trak" if traks.len() < MAX_TRACKS => traks.push(inner),
            b"udta" | b"meta" => user_before.push(traks.len()),
            b"iods" | b"free" | b"skip" => {}
            _ => return Err(unsupported()),
        }
    }
    let (_, scale, _) = header_times(header.ok_or_else(corrupt)?)?;
    if scale == 0 {
        return Err(corrupt());
    }
    let tracks = traks
        .into_iter()
        .map(|body| track::track(body, scale))
        .collect::<Result<Vec<_>>>()?;
    let first = |handler: &[u8; 4]| tracks.iter().position(|track| &track.handler == handler);
    let video = first(b"vide").ok_or_else(unsupported)?;
    if user_before.iter().any(|&index| index <= video) {
        return Err(unsupported());
    }
    let chosen: Vec<&Track> = [Some(video), first(b"soun")]
        .into_iter()
        .flatten()
        .map(|index| &tracks[index])
        .collect();
    let longest = tracks
        .iter()
        .filter(|track| matches!(&track.handler, b"vide" | b"soun"))
        .map(|track| track.end.0)
        .max()
        .ok_or_else(corrupt)?;
    if tracks.iter().any(|track| track.end.1 > longest) {
        return Err(ambiguous());
    }
    Ok(json!({
        "format": {"duration": format!("{}.{:06}", longest / 1_000_000, longest % 1_000_000)},
        "streams": chosen.iter().map(|track| stream_json(track)).collect::<Result<Vec<_>>>()?,
    }))
}

pub(crate) fn scan<R: Read + Seek>(reader: &mut R, file_len: u64) -> Result<Value> {
    movie(&movie_box(reader, file_len)?)
}

pub(crate) fn inspect(path: &str) -> Result<Value> {
    let path = Path::new(path);
    let info = checked_metadata(path, MAX_VIDEO_BYTES)?;
    let format = path
        .extension()
        .and_then(|extension| extension.to_str())
        .map(str::to_ascii_lowercase)
        .filter(|extension| FORMATS.contains(&extension.as_str()))
        .ok_or_else(unsupported)?;
    let (file, opened) = open_unchanged(path, &info)?;
    let mut reader = BufReader::new(BudgetReader {
        inner: file,
        remaining: MAX_READ_BYTES,
    });
    let probe = scan(&mut reader, opened.len())?;
    let after = reader.get_ref().inner.metadata().map_err(|_| corrupt())?;
    if after.len() != opened.len() || after.modified().ok() != opened.modified().ok() {
        return Err(changed());
    }
    Ok(json!({"status": "ok", "format": format, "probe": probe}))
}
