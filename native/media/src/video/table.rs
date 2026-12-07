use super::{corrupt, unsupported, Result};
use crate::mp4::boxes::{be32, boxes, once};

pub(super) struct Table<'a> {
    pub(super) entry: ([u8; 4], &'a [u8]),
    pub(super) stts: &'a [u8],
    pub(super) ctts: Option<&'a [u8]>,
    pub(super) ticks: u64,
    pub(super) samples: u64,
    pub(super) delta: Option<u64>,
    pub(super) bytes: u64,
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

pub(super) fn table(minf: &[u8]) -> Result<Table<'_>> {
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

pub(super) fn composition(table: &Table) -> Result<(i128, i128)> {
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
