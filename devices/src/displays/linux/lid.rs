use std::path::Path;

pub fn closed(root: &Path) -> bool {
    std::fs::read_dir(root)
        .map(|entries| {
            entries.flatten().any(|lid| {
                std::fs::read_to_string(lid.path().join("state"))
                    .is_ok_and(|state| state.contains("closed"))
            })
        })
        .unwrap_or(false)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_closed_lid_is_seen_and_a_missing_one_is_open() {
        let root = std::env::temp_dir().join(format!("bobine-lid-{}", std::process::id()));
        std::fs::create_dir_all(root.join("LID")).unwrap();
        std::fs::write(root.join("LID/state"), "state:      closed\n").unwrap();
        assert!(closed(&root));
        std::fs::write(root.join("LID/state"), "state:      open\n").unwrap();
        assert!(!closed(&root));
        assert!(!closed(&root.join("absent")));
        std::fs::remove_dir_all(root).unwrap();
    }
}
