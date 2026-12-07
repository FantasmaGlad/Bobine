use super::table::{composition, table, Table};
use super::{aac, ambiguous, avc, corrupt, unsupported, Result};
use crate::mp4::boxes::{be32, be64, boxes, once};
use crate::mp4::header_times;

const VISUAL_ENTRY: usize = 78;
const SOUND_ENTRY: usize = 28;

#[derive(Debug, PartialEq)]
pub(super) enum Stream {
    Video {
        width: u32,
        height: u32,
        pix_fmt: &'static str,
        delta: u64,
    },
    Audio {
        channels: u32,
    },
}

pub(super) struct Track<'a> {
    pub(super) handler: [u8; 4],
    pub(super) user_data: bool,
    entry: ([u8; 4], &'a [u8]),
    delta: Option<u64>,
    pub(super) scale: u64,
    pub(super) duration: u64,
    pub(super) samples: u64,
    pub(super) ticks: u64,
    pub(super) bytes: u64,
    pub(super) end: (u128, u128),
}

fn simple_edit(edits: &[u8]) -> Result<(u64, i128)> {
    let list = boxes(edits)?;
    let [(kind, elst)] = list.as_slice() else {
        return Err(unsupported());
    };
    if kind != b"elst" || be32(elst, 4)? != 1 {
        return Err(unsupported());
    }
    let (segment, start, rate) = match elst.first() {
        Some(0) => (
            be32(elst, 8)?,
            i128::from(be32(elst, 12)? as u32 as i32),
            be32(elst, 16)?,
        ),
        Some(1) => (
            be64(elst, 8)?,
            i128::from(be64(elst, 16)? as i64),
            be32(elst, 24)?,
        ),
        _ => return Err(unsupported()),
    };
    if start < 0 || rate != 0x0001_0000 {
        return Err(unsupported());
    }
    Ok((segment, start))
}

pub(super) fn micros(value: u128, scale: u64) -> u128 {
    (value * 1_000_000 + u128::from(scale) / 2) / u128::from(scale)
}

fn timeline(
    edits: Option<&[u8]>,
    table: &Table,
    duration: u64,
    scale: u64,
    movie_scale: u64,
) -> Result<(u128, u128)> {
    let (first, last) = composition(table)?;
    match edits {
        None if first == 0 && last == i128::from(table.ticks) && duration == table.ticks => {
            let end = micros(u128::from(table.ticks), scale);
            Ok((end, end))
        }
        None => Err(unsupported()),
        Some(edits) => {
            let (segment, start) = simple_edit(edits)?;
            let available = u128::try_from(last - start).map_err(|_| unsupported())?;
            if first > start || available == 0 || segment == 0 {
                return Err(unsupported());
            }
            let (kept, shown) = (
                micros(u128::from(segment), movie_scale),
                micros(available, scale),
            );
            Ok((kept.min(shown), kept.max(shown)))
        }
    }
}

fn media(body: &[u8]) -> Result<(&[u8], &[u8], &[u8])> {
    let (mut mdhd, mut hdlr, mut minf) = (None, None, None);
    for (kind, inner) in boxes(body)? {
        match &kind {
            b"mdhd" => once(&mut mdhd, inner)?,
            b"hdlr" => once(&mut hdlr, inner)?,
            b"minf" => once(&mut minf, inner)?,
            b"elng" => {}
            _ => return Err(unsupported()),
        }
    }
    Ok((
        mdhd.ok_or_else(corrupt)?,
        hdlr.ok_or_else(corrupt)?,
        minf.ok_or_else(corrupt)?,
    ))
}

pub(super) fn track(body: &[u8], movie_scale: u64) -> Result<Track<'_>> {
    let (mut edits, mut mdia, mut user) = (None, None, None);
    for (kind, inner) in boxes(body)? {
        match &kind {
            b"tkhd" | b"tref" => {}
            b"edts" => once(&mut edits, inner)?,
            b"mdia" => once(&mut mdia, inner)?,
            b"udta" => once(&mut user, inner)?,
            _ => return Err(unsupported()),
        }
    }
    let (mdhd, hdlr, minf) = media(mdia.ok_or_else(corrupt)?)?;
    let handler: [u8; 4] = hdlr
        .get(8..12)
        .and_then(|kind| kind.try_into().ok())
        .ok_or_else(corrupt)?;
    let (_, scale, duration) = header_times(mdhd)?;
    if scale == 0 || duration == 0 {
        return Err(unsupported());
    }
    let table = table(minf)?;
    Ok(Track {
        handler,
        user_data: user.is_some(),
        end: timeline(edits, &table, duration, scale, movie_scale)?,
        entry: table.entry,
        delta: table.delta,
        scale,
        duration,
        samples: table.samples,
        ticks: table.ticks,
        bytes: table.bytes,
    })
}

fn picture_format(sps: &avc::Sps, colour: Option<&[u8]>) -> Result<&'static str> {
    let declared = match colour {
        None => None,
        Some(body) => match body.get(..4) {
            Some(b"nclx") => Some(body.get(10).ok_or_else(corrupt)? & 0x80 != 0),
            Some(b"nclc") => None,
            _ => return Err(unsupported()),
        },
    };
    let full = match (sps.full_range, declared) {
        (Some(full), _) => full,
        (None, Some(true)) => return Err(unsupported()),
        (None, _) => false,
    };
    Ok(match (sps.bit_depth, full) {
        (8, false) => "yuv420p",
        (8, true) => "yuvj420p",
        (10, _) => "yuv420p10le",
        _ => return Err(unsupported()),
    })
}

fn visual(body: &[u8], delta: Option<u64>) -> Result<Stream> {
    let fixed = body.get(..VISUAL_ENTRY).ok_or_else(corrupt)?;
    let declared = (
        u32::from(u16::from_be_bytes([fixed[24], fixed[25]])),
        u32::from(u16::from_be_bytes([fixed[26], fixed[27]])),
    );
    let (mut config, mut colour) = (None, None);
    for (kind, inner) in boxes(&body[VISUAL_ENTRY..])? {
        match &kind {
            b"avcC" => once(&mut config, inner)?,
            b"colr" => once(&mut colour, inner)?,
            b"pasp" | b"btrt" => {}
            _ => return Err(unsupported()),
        }
    }
    let sps = avc::configuration(config.ok_or_else(unsupported)?)?;
    if (sps.width, sps.height) != declared {
        return Err(ambiguous());
    }
    Ok(Stream::Video {
        width: sps.width,
        height: sps.height,
        pix_fmt: picture_format(&sps, colour)?,
        delta: delta.ok_or_else(unsupported)?,
    })
}

fn sound(body: &[u8]) -> Result<Stream> {
    let fixed = body.get(..SOUND_ENTRY).ok_or_else(corrupt)?;
    if fixed[8..10] != [0, 0] {
        return Err(unsupported());
    }
    let mut descriptor = None;
    for (kind, inner) in boxes(&body[SOUND_ENTRY..])? {
        match &kind {
            b"esds" => once(&mut descriptor, inner)?,
            b"btrt" => {}
            _ => return Err(unsupported()),
        }
    }
    Ok(Stream::Audio {
        channels: aac::channels(descriptor.ok_or_else(unsupported)?)?,
    })
}

pub(super) fn stream(track: &Track) -> Result<Stream> {
    match (&track.handler, &track.entry.0) {
        (b"vide", b"avc1") if !track.user_data => visual(track.entry.1, track.delta),
        (b"soun", b"mp4a") => sound(track.entry.1),
        _ => Err(unsupported()),
    }
}
