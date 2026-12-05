use super::change::{differs, normalized};
use super::report::report;
use super::Display;
use std::sync::mpsc::{Receiver, RecvTimeoutError};
use std::time::Duration;

pub const SETTLE: Duration = Duration::from_millis(400);
pub const REFRESH: Duration = Duration::from_secs(30);

pub fn run(
    events: &Receiver<()>,
    list: &dyn Fn() -> Result<Vec<Display>, String>,
    emit: &mut dyn FnMut(&str) -> bool,
    settle: Duration,
    refresh: Duration,
) {
    let mut last: Option<Result<Vec<Display>, String>> = None;
    loop {
        let current = list().map(normalized);
        if differs(last.as_ref(), &current) {
            if !emit(&report(&current)) {
                return;
            }
            last = Some(current);
        }
        match events.recv_timeout(refresh) {
            Ok(()) => settle_burst(events, settle),
            Err(RecvTimeoutError::Timeout) => {}
            Err(RecvTimeoutError::Disconnected) => return,
        }
    }
}

fn settle_burst(events: &Receiver<()>, settle: Duration) {
    while events.recv_timeout(settle).is_ok() {}
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::RefCell;
    use std::sync::mpsc::channel;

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
    fn a_burst_of_events_gives_one_reading_and_only_changes_are_emitted() {
        let (sender, receiver) = channel();
        let readings = RefCell::new(vec![
            vec![display("DP-1")],
            vec![display("DP-1")],
            vec![display("DP-1"), display("HDMI-A-1")],
        ]);
        let calls = RefCell::new(0);
        let list = || {
            *calls.borrow_mut() += 1;
            let mut queue = readings.borrow_mut();
            Ok(if queue.len() > 1 {
                queue.remove(0)
            } else {
                queue[0].clone()
            })
        };
        for _ in 0..5 {
            sender.send(()).unwrap();
        }
        let mut lines = Vec::new();
        let mut emit = |line: &str| {
            lines.push(line.to_string());
            lines.len() < 2
        };
        run(
            &receiver,
            &list,
            &mut emit,
            Duration::from_millis(5),
            Duration::from_millis(5),
        );
        assert_eq!(lines.len(), 2);
        assert!(lines[1].contains("HDMI-A-1"));
        assert!(*calls.borrow() <= 3);
    }

    #[test]
    fn the_loop_ends_when_the_event_source_is_gone() {
        let (sender, receiver) = channel::<()>();
        drop(sender);
        let mut emit = |_: &str| true;
        run(
            &receiver,
            &|| Ok(vec![]),
            &mut emit,
            Duration::from_millis(1),
            Duration::from_millis(1),
        );
    }
}
