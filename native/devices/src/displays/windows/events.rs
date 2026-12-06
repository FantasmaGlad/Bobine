use std::sync::mpsc::Sender;
use std::sync::{Mutex, OnceLock};
use windows_sys::Win32::Foundation::{HWND, LPARAM, LRESULT, WPARAM};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    DefWindowProcW, WM_DEVICECHANGE, WM_DISPLAYCHANGE,
};

static EVENTS: OnceLock<Mutex<Sender<()>>> = OnceLock::new();

// SAFETY: window procedure, called by Windows with the arguments of one message.
unsafe extern "system" fn procedure(
    window: HWND,
    message: u32,
    w_param: WPARAM,
    l_param: LPARAM,
) -> LRESULT {
    if message == WM_DISPLAYCHANGE || message == WM_DEVICECHANGE {
        if let Some(events) = EVENTS.get() {
            if let Ok(sender) = events.lock() {
                let _ = sender.send(());
            }
        }
    }
    // SAFETY: forwards the message Windows gave this window procedure, unchanged.
    unsafe { DefWindowProcW(window, message, w_param, l_param) }
}

pub fn start(sender: Sender<()>) -> Result<(), String> {
    EVENTS
        .set(Mutex::new(sender))
        .map_err(|_| "display events already started".to_string())?;
    std::thread::Builder::new()
        .name("display-events".into())
        .spawn(pump)
        .map(|_| ())
        .map_err(|error| error.to_string())
}

fn pump() {
    if crate::win32::hidden_window("BobineDisplayEvents", Some(procedure), std::ptr::null_mut())
        .is_some()
    {
        crate::win32::pump();
    }
}
