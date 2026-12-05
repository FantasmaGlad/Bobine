use super::bits::Bits;
use super::{corrupt, unsupported, Result};

const CHROMA_PROFILES: [u32; 13] = [100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135];
const MAX_SIDE: u32 = 16_384;

#[derive(Debug, PartialEq)]
pub(super) struct Sps {
    pub(super) width: u32,
    pub(super) height: u32,
    pub(super) bit_depth: u32,
    pub(super) full_range: Option<bool>,
}

pub(super) fn configuration(avcc: &[u8]) -> Result<Sps> {
    if avcc.len() < 8 || avcc[0] != 1 || avcc[5] & 0x1F != 1 {
        return Err(unsupported());
    }
    let length = usize::from(u16::from_be_bytes([avcc[6], avcc[7]]));
    sequence(avcc.get(8..8 + length).ok_or_else(corrupt)?)
}

fn unescape(nal: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(nal.len());
    let mut zeros = 0;
    for &byte in nal {
        if zeros >= 2 && byte == 3 {
            zeros = 0;
            continue;
        }
        zeros = if byte == 0 { zeros + 1 } else { 0 };
        out.push(byte);
    }
    out
}

fn depth(bits: &mut Bits) -> Result<u32> {
    let chroma = bits.golomb()?;
    if chroma != 1 {
        return Err(unsupported());
    }
    let luma = bits.golomb()?;
    if bits.golomb()? != luma || !matches!(luma, 0 | 2) {
        return Err(unsupported());
    }
    bits.flag()?;
    if bits.flag()? {
        return Err(unsupported());
    }
    Ok(luma + 8)
}

fn side(units: u32, scale: u32, crop: u32) -> Result<u32> {
    let full = units
        .checked_add(1)
        .and_then(|count| count.checked_mul(scale))
        .ok_or_else(unsupported)?;
    let cut = crop.checked_mul(2).ok_or_else(unsupported)?;
    match full.checked_sub(cut) {
        Some(value) if value > 0 && value <= MAX_SIDE => Ok(value),
        _ => Err(unsupported()),
    }
}

fn signal_range(bits: &mut Bits) -> Result<Option<bool>> {
    if bits.flag()? && bits.read(8)? == 255 {
        bits.read(32)?;
    }
    if bits.flag()? {
        bits.flag()?;
    }
    if bits.flag()? {
        bits.read(3)?;
        return Ok(Some(bits.flag()?));
    }
    Ok(None)
}

pub(super) fn sequence(nal: &[u8]) -> Result<Sps> {
    let (&header, body) = nal.split_first().ok_or_else(corrupt)?;
    if header & 0x1F != 7 {
        return Err(unsupported());
    }
    let payload = unescape(body);
    let mut bits = Bits::new(&payload);
    let profile = bits.read(8)?;
    bits.read(16)?;
    bits.golomb()?;
    let bit_depth = if CHROMA_PROFILES.contains(&profile) {
        depth(&mut bits)?
    } else {
        8
    };
    bits.golomb()?;
    match bits.golomb()? {
        0 => {
            bits.golomb()?;
        }
        2 => {}
        _ => return Err(unsupported()),
    }
    bits.golomb()?;
    bits.flag()?;
    let (width_units, height_units) = (bits.golomb()?, bits.golomb()?);
    if !bits.flag()? {
        return Err(unsupported());
    }
    bits.flag()?;
    let (mut right, mut bottom) = (0, 0);
    if bits.flag()? {
        let (left, cut_right, top, cut_bottom) = (
            bits.golomb()?,
            bits.golomb()?,
            bits.golomb()?,
            bits.golomb()?,
        );
        if left != 0 || top != 0 {
            return Err(unsupported());
        }
        (right, bottom) = (cut_right, cut_bottom);
    }
    let full_range = if bits.flag()? {
        signal_range(&mut bits)?
    } else {
        None
    };
    Ok(Sps {
        width: side(width_units, 16, right)?,
        height: side(height_units, 16, bottom)?,
        bit_depth,
        full_range,
    })
}
