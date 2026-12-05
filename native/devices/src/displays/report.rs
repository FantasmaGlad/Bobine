use super::Display;

pub fn report(result: &Result<Vec<Display>, String>) -> String {
    match result {
        Ok(displays) => serde_json::json!({ "displays": displays }).to_string(),
        Err(error) => serde_json::json!({ "error": error }).to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_report_is_one_json_line() {
        let display = Display {
            name: "eDP-1".into(),
            model: None,
            x: 0,
            y: 0,
            width: 1920,
            height: 1080,
            primary: true,
            builtin: true,
        };
        assert_eq!(
            report(&Ok(vec![display])),
            r#"{"displays":[{"builtin":true,"height":1080,"name":"eDP-1","primary":true,"width":1920,"x":0,"y":0}]}"#
        );
        assert_eq!(report(&Err("no".into())), r#"{"error":"no"}"#);
    }
}
