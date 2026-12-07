#[cfg(any(target_os = "linux", target_os = "macos", windows, test))]
use serde::Serialize;

#[cfg(any(target_os = "linux", test))]
mod capabilities;
#[cfg(any(windows, target_os = "macos", test))]
mod consumer;
#[cfg(any(target_os = "linux", test))]
mod event;
#[cfg(any(target_os = "linux", target_os = "macos", test))]
mod hat;
#[cfg(any(target_os = "macos", test))]
mod hid;
#[cfg(target_os = "linux")]
mod linux;
#[cfg(target_os = "macos")]
mod macos;
#[cfg(windows)]
mod windows;
#[cfg(any(windows, test))]
mod xinput;

#[cfg(target_os = "linux")]
use linux as system;
#[cfg(target_os = "macos")]
use macos as system;
#[cfg(windows)]
use windows as system;

#[cfg(any(target_os = "linux", target_os = "macos", windows, test))]
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Support {
    Remote,
    Gamepad,
}

#[cfg(any(target_os = "linux", target_os = "macos", windows, test))]
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum State {
    Press,
    Release,
    #[cfg(any(target_os = "linux", test))]
    Repeat,
}

#[cfg(any(target_os = "linux", target_os = "macos", windows, test))]
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Input {
    pub support: Support,
    pub device: String,
    pub code: u16,
    pub state: State,
}

#[cfg(any(target_os = "linux", target_os = "macos", windows, test))]
pub type Report = Result<Input, String>;

#[cfg(any(target_os = "linux", target_os = "macos", windows, test))]
pub fn line(input: &Input) -> String {
    serde_json::to_string(input).unwrap_or_default()
}

#[cfg(any(target_os = "linux", target_os = "macos", windows, test))]
pub fn failure(error: &str) -> String {
    serde_json::json!({ "error": error }).to_string()
}

#[cfg(any(target_os = "linux", target_os = "macos", windows))]
pub fn follow() -> i32 {
    use std::io::Write;
    let (sender, receiver) = std::sync::mpsc::channel();
    system::start(sender);
    crate::displays::exit_with_parent();
    let mut out = std::io::stdout();
    for report in receiver {
        let text = match &report {
            Ok(input) => line(input),
            Err(error) => failure(error),
        };
        if writeln!(out, "{text}").and_then(|()| out.flush()).is_err() {
            break;
        }
    }
    0
}

#[cfg(not(any(target_os = "linux", target_os = "macos", windows)))]
pub fn follow() -> i32 {
    eprintln!("native input reading is not available on this system");
    2
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_input_is_one_json_line() {
        let input = Input {
            support: Support::Remote,
            device: "Remote \"A\"".into(),
            code: 164,
            state: State::Press,
        };
        assert_eq!(
            line(&input),
            r#"{"support":"remote","device":"Remote \"A\"","code":164,"state":"press"}"#
        );
    }

    #[test]
    fn a_failure_is_one_json_line() {
        assert_eq!(
            failure("/dev/input/event5: Permission denied"),
            r#"{"error":"/dev/input/event5: Permission denied"}"#
        );
    }
}
