use crate::audio::Result;
use crate::MediaError;

const MAX_PIXELS: u64 = 40_000_000;

fn refuse() -> MediaError {
    MediaError::new(
        "ambiguous_cover",
        "Embedded images require the reference image pipeline",
    )
}

pub(crate) fn classify(data: &[u8], declared: Option<&str>) -> Result<&'static str> {
    let mime = if data.starts_with(&[0xff, 0xd8, 0xff]) {
        jpeg(data)?;
        "image/jpeg"
    } else if data.starts_with(b"\x89PNG\r\n\x1a\n") {
        png(data)?;
        "image/png"
    } else {
        return Err(refuse());
    };
    if let Some(declared) = declared {
        let declared = declared.trim().to_ascii_lowercase();
        let matches = match mime {
            "image/jpeg" => declared == "image/jpeg" || declared == "image/jpg",
            _ => declared == "image/png",
        };
        if !matches {
            return Err(refuse());
        }
    }
    Ok(mime)
}

fn pixels(width: u32, height: u32) -> Result<()> {
    if width == 0 || height == 0 || u64::from(width) * u64::from(height) > MAX_PIXELS {
        return Err(refuse());
    }
    Ok(())
}

fn jpeg(data: &[u8]) -> Result<()> {
    let mut position = 2;
    let mut frame = false;
    loop {
        if data.get(position) != Some(&0xff) {
            return Err(refuse());
        }
        while data.get(position + 1) == Some(&0xff) {
            position += 1;
        }
        let marker = *data.get(position + 1).ok_or_else(refuse)?;
        let length = match data.get(position + 2..position + 4) {
            Some(bytes) => usize::from(u16::from_be_bytes([bytes[0], bytes[1]])),
            None => return Err(refuse()),
        };
        if length < 2 {
            return Err(refuse());
        }
        let segment = data
            .get(position + 4..position + 2 + length)
            .ok_or_else(refuse)?;
        match marker {
            0xc0..=0xc2 => {
                if frame || segment.len() < 6 {
                    return Err(refuse());
                }
                let components = segment[5];
                if segment[0] != 8
                    || !matches!(components, 1 | 3)
                    || segment.len() != 6 + 3 * usize::from(components)
                {
                    return Err(refuse());
                }
                let height = u32::from(u16::from_be_bytes([segment[1], segment[2]]));
                let width = u32::from(u16::from_be_bytes([segment[3], segment[4]]));
                pixels(width, height)?;
                frame = true;
            }
            0xc3 | 0xc5..=0xc7 | 0xc9..=0xcb | 0xcd..=0xcf => return Err(refuse()),
            0xe1 if segment.starts_with(b"Exif\0\0") => exif_upright(&segment[6..])?,
            0xee if segment.starts_with(b"Adobe") => return Err(refuse()),
            0xda => return if frame { Ok(()) } else { Err(refuse()) },
            0xd9 => return Err(refuse()),
            _ => {}
        }
        position += 2 + length;
    }
}

fn exif_upright(tiff: &[u8]) -> Result<()> {
    let little = match tiff.get(..4) {
        Some(b"II*\0") => true,
        Some(b"MM\0*") => false,
        _ => return Err(refuse()),
    };
    let read16 = |at: usize| -> Result<u16> {
        let bytes = tiff.get(at..at + 2).ok_or_else(refuse)?;
        Ok(if little {
            u16::from_le_bytes([bytes[0], bytes[1]])
        } else {
            u16::from_be_bytes([bytes[0], bytes[1]])
        })
    };
    let read32 = |at: usize| -> Result<u32> {
        let bytes = tiff.get(at..at + 4).ok_or_else(refuse)?;
        let array = [bytes[0], bytes[1], bytes[2], bytes[3]];
        Ok(if little {
            u32::from_le_bytes(array)
        } else {
            u32::from_be_bytes(array)
        })
    };
    let ifd = read32(4)? as usize;
    let count = usize::from(read16(ifd)?);
    for index in 0..count {
        let entry = ifd + 2 + index * 12;
        if read16(entry)? == 0x0112
            && (read16(entry + 2)? != 3 || read32(entry + 4)? != 1 || read16(entry + 8)? != 1)
        {
            return Err(refuse());
        }
    }
    Ok(())
}

fn png_header(body: &[u8]) -> Result<bool> {
    let width = u32::from_be_bytes([body[0], body[1], body[2], body[3]]);
    let height = u32::from_be_bytes([body[4], body[5], body[6], body[7]]);
    pixels(width, height)?;
    let (depth, color, compression, filter, interlace) =
        (body[8], body[9], body[10], body[11], body[12]);
    if depth != 8
        || !matches!(color, 0 | 2 | 3 | 4 | 6)
        || compression != 0
        || filter != 0
        || interlace != 0
    {
        return Err(refuse());
    }
    Ok(color == 3)
}

fn png_chunk(data: &[u8], position: usize) -> Result<(&[u8], &[u8], usize)> {
    let head = data.get(position..position + 8).ok_or_else(refuse)?;
    let length = u32::from_be_bytes([head[0], head[1], head[2], head[3]]) as usize;
    let body = data
        .get(position + 8..position + 8 + length)
        .ok_or_else(refuse)?;
    if data
        .get(position + 8 + length..position + 12 + length)
        .is_none()
    {
        return Err(refuse());
    }
    Ok((&head[4..8], body, length))
}

fn png(data: &[u8]) -> Result<()> {
    let mut position = 8;
    let mut header = false;
    let mut palette_needed = false;
    let mut palette = false;
    let mut image_data = false;
    loop {
        let (kind, body, length) = png_chunk(data, position)?;
        match kind {
            b"IHDR" => {
                if header || length != 13 {
                    return Err(refuse());
                }
                header = true;
                palette_needed = png_header(body)?;
            }
            _ if !header => return Err(refuse()),
            b"PLTE" => palette = true,
            b"IDAT" => image_data = true,
            b"IEND" => {
                return if image_data && (palette || !palette_needed) {
                    Ok(())
                } else {
                    Err(refuse())
                }
            }
            b"acTL" | b"eXIf" | b"fdAT" => return Err(refuse()),
            other if other[0].is_ascii_uppercase() => return Err(refuse()),
            _ => {}
        }
        position += 12 + length;
    }
}

#[cfg(test)]
mod tests;
