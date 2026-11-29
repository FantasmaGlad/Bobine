use serde::Serialize;

#[cfg(target_os = "macos")]
mod macos;
#[cfg(target_os = "windows")]
mod windows;

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Display {
    pub name: String,
    pub x: i32,
    pub y: i32,
    pub width: u32,
    pub height: u32,
    pub primary: bool,
    pub builtin: bool,
}

#[cfg(target_os = "windows")]
pub fn list() -> Result<Vec<Display>, String> {
    windows::list()
}

#[cfg(target_os = "macos")]
pub fn list() -> Result<Vec<Display>, String> {
    macos::list()
}

#[cfg(not(any(target_os = "windows", target_os = "macos")))]
pub fn list() -> Result<Vec<Display>, String> {
    Err("display probe unsupported on this system".into())
}

#[cfg(any(target_os = "windows", test))]
pub fn is_builtin_technology(technology: u32) -> bool {
    matches!(technology, 0x8000_0000 | 6 | 11 | 13)
}

pub fn report(result: Result<Vec<Display>, String>) -> (String, i32) {
    match result {
        Ok(displays) => (serde_json::json!({ "displays": displays }).to_string(), 0),
        Err(error) => (serde_json::json!({ "error": error }).to_string(), 1),
    }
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

    #[test]
    fn the_report_is_one_json_line_with_an_exit_code() {
        let display = Display {
            name: "display-1".into(),
            x: 0,
            y: 0,
            width: 1920,
            height: 1080,
            primary: true,
            builtin: true,
        };
        assert_eq!(
            report(Ok(vec![display])),
            (r#"{"displays":[{"builtin":true,"height":1080,"name":"display-1","primary":true,"width":1920,"x":0,"y":0}]}"#.to_string(), 0)
        );
        assert_eq!(
            report(Err("no".into())),
            (r#"{"error":"no"}"#.to_string(), 1)
        );
    }
}
