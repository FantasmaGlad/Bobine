#[cfg(any(windows, test))]
use super::State;

const CONSUMER_KEYS: [(u16, u16); 20] = [
    (0x41, 353),
    (0x42, 103),
    (0x43, 108),
    (0x44, 105),
    (0x45, 106),
    (0x46, 1),
    (0x9C, 402),
    (0x9D, 403),
    (0xB0, 207),
    (0xB1, 201),
    (0xB3, 208),
    (0xB4, 168),
    (0xB5, 163),
    (0xB6, 165),
    (0xB7, 166),
    (0xCD, 164),
    (0xE2, 113),
    (0xE9, 115),
    (0xEA, 114),
    (0x224, 158),
];

pub fn code(usage: u16) -> Option<u16> {
    CONSUMER_KEYS
        .iter()
        .find(|&&(known, _)| known == usage)
        .map(|&(_, code)| code)
}

#[cfg(any(windows, test))]
pub fn codes(usages: &[u16]) -> Vec<u16> {
    let mut codes = Vec::new();
    for code in usages.iter().filter_map(|&usage| code(usage)) {
        if !codes.contains(&code) {
            codes.push(code);
        }
    }
    codes
}

#[cfg(any(windows, test))]
pub fn changes(previous: &[u16], current: &[u16]) -> Vec<(u16, State)> {
    let released = previous
        .iter()
        .filter(|code| !current.contains(code))
        .map(|&code| (code, State::Release));
    let pressed = current
        .iter()
        .filter(|code| !previous.contains(code))
        .map(|&code| (code, State::Press));
    released.chain(pressed).collect()
}

#[cfg(any(windows, test))]
pub fn reports(hid: &[u8]) -> Option<std::slice::Chunks<'_, u8>> {
    let size = u32::from_ne_bytes(hid.get(0..4)?.try_into().ok()?) as usize;
    let count = u32::from_ne_bytes(hid.get(4..8)?.try_into().ok()?) as usize;
    let body = hid.get(8..8 + size.checked_mul(count)?)?;
    (size > 0).then(|| body.chunks(size))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn consumer_usages_become_the_linux_key_codes() {
        assert_eq!(codes(&[0xCD, 0xE9, 0x224, 0x41]), vec![164, 115, 158, 353]);
    }

    #[test]
    fn unknown_and_repeated_usages_are_dropped() {
        assert_eq!(codes(&[0x01, 0xCD, 0xCD, 0x30]), vec![164]);
    }

    #[test]
    fn a_report_releases_what_it_no_longer_holds() {
        assert_eq!(changes(&[], &[164]), vec![(164, State::Press)]);
        assert!(changes(&[164], &[164]).is_empty());
        assert_eq!(
            changes(&[164], &[115]),
            vec![(164, State::Release), (115, State::Press)]
        );
        assert_eq!(changes(&[115], &[]), vec![(115, State::Release)]);
    }

    fn packet(size: u32, count: u32, body: &[u8]) -> Vec<u8> {
        let mut packet = size.to_ne_bytes().to_vec();
        packet.extend(count.to_ne_bytes());
        packet.extend(body);
        packet
    }

    #[test]
    fn a_packet_splits_into_its_reports() {
        let packet = packet(3, 2, &[1, 0xCD, 0, 1, 0xE9, 0]);
        let reports: Vec<&[u8]> = reports(&packet).unwrap().collect();
        assert_eq!(reports, vec![&[1, 0xCD, 0][..], &[1, 0xE9, 0][..]]);
    }

    #[test]
    fn a_packet_announcing_more_than_it_carries_is_refused() {
        assert!(reports(&packet(3, 3, &[1, 0xCD, 0, 1, 0xE9, 0])).is_none());
        assert!(reports(&packet(u32::MAX, u32::MAX, &[])).is_none());
        assert!(reports(&packet(0, 4, &[])).is_none());
        assert!(reports(&[0, 0, 0]).is_none());
    }
}
