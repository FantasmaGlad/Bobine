use super::bits::Bits;
use super::{corrupt, unsupported, Result};

const MPEG4_AUDIO: u8 = 0x40;
const LOW_COMPLEXITY: u32 = 2;
const SPECTRAL_BAND: u32 = 5;
const SYNC_EXTENSION: u32 = 0x2B7;

fn descriptor<'a>(data: &'a [u8], at: &mut usize, tag: u8) -> Result<&'a [u8]> {
    if data.get(*at) != Some(&tag) {
        return Err(unsupported());
    }
    *at += 1;
    let mut length = 0_usize;
    for index in 0..4 {
        let byte = *data.get(*at).ok_or_else(corrupt)?;
        *at += 1;
        length = (length << 7) | usize::from(byte & 0x7F);
        if byte & 0x80 == 0 {
            break;
        }
        if index == 3 {
            return Err(corrupt());
        }
    }
    let end = at.checked_add(length).ok_or_else(corrupt)?;
    let body = data.get(*at..end).ok_or_else(corrupt)?;
    *at = end;
    Ok(body)
}

fn audio_specific(config: &[u8]) -> Result<u32> {
    let mut bits = Bits::new(config);
    if bits.read(5)? != LOW_COMPLEXITY || bits.read(4)? > 12 {
        return Err(unsupported());
    }
    let layout = bits.read(4)?;
    let channels = match layout {
        1..=6 => layout,
        7 => 8,
        _ => return Err(unsupported()),
    };
    if bits.read(3)? != 0 {
        return Err(unsupported());
    }
    if bits.left() >= 16 {
        if bits.read(11)? != SYNC_EXTENSION || bits.read(5)? != SPECTRAL_BAND || bits.flag()? {
            return Err(unsupported());
        }
    } else if layout == 1 {
        return Err(unsupported());
    }
    if !bits.only_zeros_left()? {
        return Err(unsupported());
    }
    Ok(channels)
}

pub(super) fn channels(esds: &[u8]) -> Result<u32> {
    if esds.len() < 4 || esds[..4] != [0, 0, 0, 0] {
        return Err(unsupported());
    }
    let mut at = 4;
    let stream = descriptor(esds, &mut at, 3)?;
    if stream.len() < 3 || stream[2] & 0xE0 != 0 {
        return Err(unsupported());
    }
    let mut inner = 3;
    let decoder = descriptor(stream, &mut inner, 4)?;
    if decoder.len() < 13 || decoder[0] != MPEG4_AUDIO {
        return Err(unsupported());
    }
    let mut specific = 13;
    audio_specific(descriptor(decoder, &mut specific, 5)?)
}
