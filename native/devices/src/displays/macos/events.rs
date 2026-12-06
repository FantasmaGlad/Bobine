use super::ffi::{CGDisplayRegisterReconfigurationCallback, DisplayId, BEGIN_CONFIGURATION};
use core_foundation::runloop::CFRunLoop;
use std::sync::mpsc::Sender;
use std::sync::{Mutex, OnceLock};

static EVENTS: OnceLock<Mutex<Sender<()>>> = OnceLock::new();

// SAFETY: called by Quartz on the run loop that registered it; no pointer argument is read.
unsafe extern "C" fn reconfigured(
    _display: DisplayId,
    flags: u32,
    _user_info: *mut std::ffi::c_void,
) {
    if flags & BEGIN_CONFIGURATION != 0 {
        return;
    }
    if let Some(events) = EVENTS.get() {
        if let Ok(sender) = events.lock() {
            let _ = sender.send(());
        }
    }
}

pub fn start(sender: Sender<()>) -> Result<(), String> {
    EVENTS
        .set(Mutex::new(sender))
        .map_err(|_| "display events already started".to_string())?;
    std::thread::Builder::new()
        .name("display-events".into())
        .spawn(|| {
            // SAFETY: registers a callback without user data, delivered by the run loop of this thread.
            let status = unsafe {
                CGDisplayRegisterReconfigurationCallback(reconfigured, std::ptr::null_mut())
            };
            if status == 0 {
                CFRunLoop::run_current();
            }
        })
        .map(|_| ())
        .map_err(|error| error.to_string())
}
