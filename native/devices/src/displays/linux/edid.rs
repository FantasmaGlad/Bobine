const DESCRIPTORS: [usize; 4] = [54, 72, 90, 108];
const MONITOR_NAME: u8 = 0xFC;

pub fn monitor_name(edid: &[u8]) -> Option<String> {
    DESCRIPTORS.iter().find_map(|&start| {
        let block = edid.get(start..start + 18)?;
        if block[..3] != [0, 0, 0] || block[3] != MONITOR_NAME {
            return None;
        }
        let text: String = block[5..]
            .iter()
            .take_while(|&&b| b != b'\n')
            .map(|&b| b as char)
            .collect();
        let name = text.trim().to_string();
        (!name.is_empty() && name.chars().all(|c| c.is_ascii_graphic() || c == ' ')).then_some(name)
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn edid_with_name(name: &[u8], at: usize) -> Vec<u8> {
        let mut edid = vec![0u8; 128];
        edid[at + 3] = MONITOR_NAME;
        for (i, b) in name.iter().enumerate() {
            edid[at + 5 + i] = *b;
        }
        edid[at + 5 + name.len()] = b'\n';
        edid
    }

    #[test]
    fn the_monitor_name_descriptor_gives_the_model() {
        assert_eq!(
            monitor_name(&edid_with_name(b"DELL U2720Q", 72)),
            Some("DELL U2720Q".into())
        );
        assert_eq!(monitor_name(&edid_with_name(b"TV", 108)), Some("TV".into()));
    }

    #[test]
    fn short_empty_or_binary_edid_gives_no_name() {
        assert_eq!(monitor_name(&[]), None);
        assert_eq!(monitor_name(&[0u8; 128]), None);
        assert_eq!(monitor_name(&edid_with_name(&[0x01, 0x02], 54)), None);
    }
}
