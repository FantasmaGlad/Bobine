const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

pub(crate) fn encode(data: &[u8]) -> String {
    let mut out = String::with_capacity(data.len().div_ceil(3) * 4);
    for chunk in data.chunks(3) {
        let triple = (u32::from(chunk[0]) << 16)
            | (u32::from(*chunk.get(1).unwrap_or(&0)) << 8)
            | u32::from(*chunk.get(2).unwrap_or(&0));
        out.push(char::from(ALPHABET[(triple >> 18) as usize & 63]));
        out.push(char::from(ALPHABET[(triple >> 12) as usize & 63]));
        out.push(if chunk.len() > 1 {
            char::from(ALPHABET[(triple >> 6) as usize & 63])
        } else {
            '='
        });
        out.push(if chunk.len() > 2 {
            char::from(ALPHABET[triple as usize & 63])
        } else {
            '='
        });
    }
    out
}

pub(crate) fn decode(text: &[u8]) -> Option<Vec<u8>> {
    if text.is_empty() || !text.len().is_multiple_of(4) {
        return None;
    }
    let mut out = Vec::with_capacity(text.len() / 4 * 3);
    let last = text.len() / 4 - 1;
    for (index, quad) in text.chunks(4).enumerate() {
        let padding = quad.iter().rev().take_while(|byte| **byte == b'=').count();
        if padding > 2 || (padding > 0 && index != last) {
            return None;
        }
        let mut triple = 0_u32;
        for (slot, byte) in quad.iter().enumerate() {
            let value = if slot >= 4 - padding {
                0
            } else {
                ALPHABET.iter().position(|candidate| candidate == byte)? as u32
            };
            triple = (triple << 6) | value;
        }
        let bytes = [(triple >> 16) as u8, (triple >> 8) as u8, triple as u8];
        out.extend_from_slice(&bytes[..3 - padding]);
        if padding > 0 && triple & ((1 << (8 * padding)) - 1) != 0 {
            return None;
        }
    }
    Some(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn round_trips_and_rejects_irregular_input() {
        for length in 0..40_usize {
            let data: Vec<u8> = (0..length).map(|index| (index * 37 + 11) as u8).collect();
            let encoded = encode(&data);
            assert_eq!(encoded.len(), length.div_ceil(3) * 4);
            if length > 0 {
                assert_eq!(decode(encoded.as_bytes()).unwrap(), data);
            }
        }
        assert_eq!(encode(b"Man"), "TWFu");
        assert_eq!(encode(b"Ma"), "TWE=");
        for bad in ["", "TWF", "TW=u", "TWE=TWE=", "TW*u", "TWF=", "TR=="] {
            assert!(decode(bad.as_bytes()).is_none(), "{bad}");
        }
    }
}
