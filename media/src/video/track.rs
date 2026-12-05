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

struct Table<'a> {
    entry: ([u8; 4], &'a [u8]),
    stts: &'a [u8],
    ctts: Option<&'a [u8]>,
    ticks: u64,
    samples: u64,
    delta: Option<u64>,
    bytes: u64,
}

fn entry(description: &[u8]) -> Result<([u8; 4], &[u8])> {
    if be32(description, 0)? != 0 || be32(description, 4)? != 1 {
        return Err(unsupported());
    }
    match boxes(description.get(8..).ok_or_else(corrupt)?)?.as_slice() {
        [single] => Ok(*single),
        _ => Err(unsupported()),
    }
}

fn runs(table: &[u8]) -> Result<Vec<(u64, u64)>> {
    let count = be32(table, 4)? as usize;
    if count > table.len() / 8 {
        return Err(corrupt());
    }
    (0..count)
        .map(|index| Ok((be32(table, 8 + index * 8)?, be32(table, 12 + index * 8)?)))
        .collect()
}

fn times(stts: &[u8]) -> Result<(u64, u64, Option<u64>)> {
    if be32(stts, 0)? != 0 {
        return Err(unsupported());
    }
    let entries = runs(stts)?;
    let (mut ticks, mut samples, mut delta) = (0_u64, 0_u64, None);
    for (index, &(number, step)) in entries.iter().enumerate() {
        samples = samples.checked_add(number).ok_or_else(corrupt)?;
        ticks = number
            .checked_mul(step)
            .and_then(|span| ticks.checked_add(span))
            .ok_or_else(corrupt)?;
        let last_single = index + 1 == entries.len() && index > 0 && number == 1;
        match delta {
            None => delta = Some(step),
            Some(first) if first != step && !last_single => delta = Some(0),
            _ => {}
        }
    }
    if samples == 0 || ticks == 0 {
        return Err(unsupported());
    }
    Ok((ticks, samples, delta.filter(|&value| value > 0)))
}

fn sizes(stsz: &[u8], samples: u64) -> Result<u64> {
    if be32(stsz, 0)? != 0 || be32(stsz, 8)? != samples {
        return Err(unsupported());
    }
    let fixed = be32(stsz, 4)?;
    if fixed != 0 {
        return fixed.checked_mul(samples).ok_or_else(corrupt);
    }
    if samples > (stsz.len() / 4) as u64 {
        return Err(corrupt());
    }
    (0..samples as usize).try_fold(0_u64, |total, index| {
        total
            .checked_add(be32(stsz, 12 + index * 4)?)
            .ok_or_else(corrupt)
    })
}

fn table(minf: &[u8]) -> Result<Table<'_>> {
    let mut stbl = None;
    for (kind, inner) in boxes(minf)? {
        match &kind {
            b"vmhd" | b"smhd" | b"nmhd" | b"sthd" | b"gmhd" | b"dinf" => {}
            b"stbl" => once(&mut stbl, inner)?,
            _ => return Err(unsupported()),
        }
    }
    let (mut stsd, mut stts, mut stsz, mut ctts) = (None, None, None, None);
    for (kind, inner) in boxes(stbl.ok_or_else(corrupt)?)? {
        match &kind {
            b"stsd" => once(&mut stsd, inner)?,
            b"stts" => once(&mut stts, inner)?,
            b"stsz" => once(&mut stsz, inner)?,
            b"ctts" => once(&mut ctts, inner)?,
            b"stsc" | b"stco" | b"co64" | b"stss" | b"cslg" | b"sdtp" | b"sgpd" | b"sbgp" => {}
            _ => return Err(unsupported()),
        }
    }
    let stts = stts.ok_or_else(corrupt)?;
    let (ticks, samples, delta) = times(stts)?;
    Ok(Table {
        entry: entry(stsd.ok_or_else(corrupt)?)?,
        stts,
        ctts,
        ticks,
        samples,
        delta,
        bytes: sizes(stsz.ok_or_else(corrupt)?, samples)?,
    })
}

fn composition(table: &Table) -> Result<(i128, i128)> {
    let Some(ctts) = table.ctts else {
        return Ok((0, i128::from(table.ticks)));
    };
    if be32(ctts, 0)? > 1 << 24 {
        return Err(unsupported());
    }
    let offsets = runs(ctts)?;
    if offsets.iter().map(|&(count, _)| count).sum::<u64>() != table.samples {
        return Err(unsupported());
    }
    let mut shifts = offsets.iter().flat_map(|&(count, offset)| {
        std::iter::repeat_n(i128::from(offset as u32 as i32), count as usize)
    });
    let (mut first, mut last, mut dts) = (i128::MAX, i128::MIN, 0_i128);
    for (count, step) in runs(table.stts)? {
        for _ in 0..count {
            let shown = dts + shifts.next().ok_or_else(corrupt)?;
            first = first.min(shown);
            last = last.max(shown + i128::from(step));
            dts += i128::from(step);
        }
    }
    Ok((first, last))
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
