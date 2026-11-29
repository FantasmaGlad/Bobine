use super::ffi::{
    CreateWindowExW, DefWindowProcW, DispatchMessageW, GetMessageW, GetModuleHandleW, Message,
    RegisterClassExW, TranslateMessage, WindowClass, WM_DEVICECHANGE, WM_DISPLAYCHANGE,
};
use std::sync::mpsc::Sender;
use std::sync::{Mutex, OnceLock};

static EVENTS: OnceLock<Mutex<Sender<()>>> = OnceLock::new();

unsafe extern "system" fn procedure(
    window: isize,
    message: u32,
    w_param: usize,
    l_param: isize,
) -> isize {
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
    let class_name: Vec<u16> = "BobineDisplayEvents\0".encode_utf16().collect();
    // SAFETY: a null name asks for the module handle of the running executable.
    let instance = unsafe { GetModuleHandleW(std::ptr::null()) };
    let class = WindowClass {
        size: std::mem::size_of::<WindowClass>() as u32,
        style: 0,
        procedure: Some(procedure),
        class_extra: 0,
        window_extra: 0,
        instance,
        icon: 0,
        cursor: 0,
        background: 0,
        menu_name: std::ptr::null(),
        class_name: class_name.as_ptr(),
        small_icon: 0,
    };
    // SAFETY: class points to a fully initialized WindowClass whose class name outlives the window.
    if unsafe { RegisterClassExW(&class) } == 0 {
        return;
    }
    // SAFETY: a hidden top-level window of the class registered above; top-level windows receive WM_DISPLAYCHANGE broadcasts.
    let window = unsafe {
        CreateWindowExW(
            0,
            class_name.as_ptr(),
            class_name.as_ptr(),
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            instance,
            std::ptr::null_mut(),
        )
    };
    if window == 0 {
        return;
    }
    let mut message = Message::default();
    // SAFETY: message is a writable Message; the loop ends when the queue is closed or fails.
    while unsafe { GetMessageW(&mut message, 0, 0, 0) } > 0 {
        // SAFETY: message was just filled by GetMessageW.
        unsafe {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
    }
}
