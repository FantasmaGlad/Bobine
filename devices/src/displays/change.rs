use super::Display;

pub fn normalized(mut displays: Vec<Display>) -> Vec<Display> {
    displays.sort_by(|a, b| (&a.name, a.x, a.y).cmp(&(&b.name, b.x, b.y)));
    displays
}

pub fn differs(
    previous: Option<&Result<Vec<Display>, String>>,
    current: &Result<Vec<Display>, String>,
) -> bool {
    previous != Some(current)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn display(name: &str) -> Display {
        Display {
            name: name.into(),
            model: None,
            x: 0,
            y: 0,
            width: 1920,
            height: 1080,
            primary: false,
            builtin: false,
        }
    }

    #[test]
    fn order_does_not_count_as_a_change() {
        let a = normalized(vec![display("HDMI-A-1"), display("DP-1")]);
        let b = normalized(vec![display("DP-1"), display("HDMI-A-1")]);
        assert!(!differs(Some(&Ok(a)), &Ok(b)));
    }

    #[test]
    fn first_reading_a_new_screen_and_a_failure_are_changes() {
        let one = Ok(vec![display("DP-1")]);
        assert!(differs(None, &one));
        assert!(differs(
            Some(&one),
            &Ok(vec![display("DP-1"), display("HDMI-A-1")])
        ));
        assert!(differs(Some(&one), &Err("probe failed".into())));
    }
}
