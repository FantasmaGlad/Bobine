use std::io::ErrorKind;
use std::path::Path;

pub fn closed(root: &Path) -> Result<bool, String> {
    let entries = match std::fs::read_dir(root) {
        Ok(entries) => entries,
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(false),
        Err(error) => return Err(format!("{}: {error}", root.display())),
    };
    for entry in entries {
        let lid = entry.map_err(|error| format!("{}: {error}", root.display()))?;
        let state = lid.path().join("state");
        let text = std::fs::read_to_string(&state)
            .map_err(|error| format!("{}: {error}", state.display()))?;
        if text.contains("closed") {
            return Ok(true);
        }
    }
    Ok(false)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn root(name: &str) -> std::path::PathBuf {
        std::env::temp_dir().join(format!("bobine-lid-{name}-{}", std::process::id()))
    }

    #[test]
    fn a_closed_lid_is_seen_and_a_missing_one_is_open() {
        let root = root("state");
        std::fs::create_dir_all(root.join("LID")).unwrap();
        std::fs::write(root.join("LID/state"), "state:      closed\n").unwrap();
        assert_eq!(closed(&root), Ok(true));
        std::fs::write(root.join("LID/state"), "state:      open\n").unwrap();
        assert_eq!(closed(&root), Ok(false));
        assert_eq!(closed(&root.join("absent")), Ok(false));
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn a_lid_whose_state_cannot_be_read_is_an_error() {
        let root = root("unreadable");
        std::fs::create_dir_all(root.join("LID")).unwrap();
        let error = closed(&root).unwrap_err();
        assert!(error.contains("state"), "{error}");
        std::fs::remove_dir_all(root).unwrap();
    }
}
