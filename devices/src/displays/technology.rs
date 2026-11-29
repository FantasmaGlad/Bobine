pub fn is_builtin_technology(technology: u32) -> bool {
    matches!(technology, 0x8000_0000 | 6 | 11 | 13)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn internal_panels_are_builtin_and_cables_are_not() {
        for technology in [0x8000_0000, 6, 11, 13] {
            assert!(is_builtin_technology(technology), "{technology}");
        }
        for technology in [0, 5, 10, 12, 15, 16, 17] {
            assert!(!is_builtin_technology(technology), "{technology}");
        }
    }
}
