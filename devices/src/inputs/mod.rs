#[cfg(any(target_os = "linux", test))]
use serde::Serialize;

#[cfg(any(target_os = "linux", test))]
mod capabilities;
#[cfg(any(target_os = "linux", test))]
mod event;
#[cfg(target_os = "linux")]
mod linux;

#[cfg(any(target_os = "linux", test))]
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Support {
    Remote,
    Gamepad,
}

#[cfg(any(target_os = "linux", test))]
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum State {
    Press,
    Release,
    Repeat,
}

#[cfg(any(target_os = "linux", test))]
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Input {
    pub support: Support,
    pub device: String,
    pub code: u16,
    pub state: State,
}

#[cfg(any(target_os = "linux", test))]
pub fn line(input: &Input) -> String {
    serde_json::to_string(input).unwrap_or_default()
}

#[cfg(target_os = "linux")]
pub fn follow() -> i32 {
    linux::follow()
}

#[cfg(not(target_os = "linux"))]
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
}
