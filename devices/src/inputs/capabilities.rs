use super::Support;

const EV_KEY: usize = 1;
const BTN_GAMEPAD: usize = 0x130;
const REMOTE_KEYS: [usize; 14] = [
    103, 108, 105, 106, 113, 114, 115, 158, 163, 164, 165, 352, 353, 402,
];
const KEYBOARD_LOW_KEYS: u64 = 0xffff_fffe;

pub fn bitmap(text: &str) -> Vec<u64> {
    text.split_whitespace()
        .rev()
        .map(|word| u64::from_str_radix(word, 16).unwrap_or(0))
        .collect()
}

pub fn has(bits: &[u64], index: usize) -> bool {
    bits.get(index / 64)
        .is_some_and(|word| word & (1 << (index % 64)) != 0)
}

pub fn classify(ev: &[u64], keys: &[u64]) -> Option<Support> {
    if !has(ev, EV_KEY) {
        return None;
    }
    if has(keys, BTN_GAMEPAD) {
        return Some(Support::Gamepad);
    }
    let keyboard = keys
        .first()
        .is_some_and(|low| low & KEYBOARD_LOW_KEYS == KEYBOARD_LOW_KEYS);
    let remote = REMOTE_KEYS.iter().any(|&code| has(keys, code));
    (remote && !keyboard).then_some(Support::Remote)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn kind(ev: &str, keys: &str) -> Option<Support> {
        classify(&bitmap(ev), &bitmap(keys))
    }

    #[test]
    fn sysfs_words_are_read_lowest_last() {
        let bits = bitmap("8000 10000000000000 0");
        assert!(has(&bits, 116));
        assert!(has(&bits, 143));
        assert!(!has(&bits, 0));
        assert!(!has(&bits, 4096));
    }

    #[test]
    fn keyboards_stay_with_the_browser() {
        assert_eq!(kind("120013", "180000 20000 4000000000000020 0 0 10500f02140007 ff803078f900d401 feffffdfffcfffff fffffffffffffffe"), None);
    }

    #[test]
    fn a_media_remote_is_read() {
        assert_eq!(
            kind("13", "0 0 100000000 0 0 3800000000 0 0"),
            Some(Support::Remote)
        );
        assert_eq!(kind("3", "1 0 0 0 0 0 0"), None);
    }

    #[test]
    fn a_gamepad_is_read_and_switches_are_not() {
        assert_eq!(
            kind("1b", "7fdb000000000000 0 0 0 0"),
            Some(Support::Gamepad)
        );
        assert_eq!(kind("21", "0"), None);
    }
}
