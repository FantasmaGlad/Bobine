use serde::Serialize;

mod change;
mod report;
#[cfg(any(target_os = "windows", test))]
mod technology;
mod watch;

#[cfg(target_os = "linux")]
mod linux;
#[cfg(target_os = "macos")]
mod macos;
#[cfg(target_os = "windows")]
mod windows;

#[cfg(target_os = "linux")]
use linux as system;
#[cfg(target_os = "macos")]
use macos as system;
#[cfg(target_os = "windows")]
use windows as system;

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Display {
    pub name: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub model: Option<String>,
    pub x: i32,
    pub y: i32,
    pub width: u32,
    pub height: u32,
    pub primary: bool,
    pub builtin: bool,
}

pub fn once() -> i32 {
    let result = system::list();
    println!("{}", report::report(&result));
    i32::from(result.is_err())
}

pub fn follow() -> i32 {
    let (sender, receiver) = std::sync::mpsc::channel();
    if let Err(error) = system::start_events(sender.clone()) {
        eprintln!("display events unavailable, periodic reading only: {error}");
    }
    exit_with_parent();
    let mut out = std::io::stdout();
    let mut emit = |line: &str| {
        use std::io::Write;
        writeln!(out, "{line}").and_then(|()| out.flush()).is_ok()
    };
    watch::run(
        &receiver,
        &system::list,
        &mut emit,
        watch::SETTLE,
        watch::REFRESH,
    );
    drop(sender);
    0
}

pub(crate) fn exit_with_parent() {
    std::thread::spawn(|| {
        let mut sink = Vec::new();
        let _ = std::io::Read::read_to_end(&mut std::io::stdin(), &mut sink);
        std::process::exit(0);
    });
}
