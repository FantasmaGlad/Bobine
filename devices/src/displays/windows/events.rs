use std::sync::mpsc::Sender;
use std::sync::{Mutex, OnceLock};
use windows_sys::Win32::Foundation::{HWND, LPARAM, LRESULT, WPARAM};
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DefWindowProcW, DispatchMessageW, GetMessageW, RegisterClassExW,
    TranslateMessage, MSG, WM_DEVICECHANGE, WM_DISPLAYCHANGE, WNDCLASSEXW,
};

static EVENTS: OnceLock<Mutex<Sender<()>>> = OnceLock::new();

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
    let class_name: Vec<u16> = "BobineDisplayEvents\0".encode_utf16().collect();
    // SAFETY: a null name asks for the module handle of the running executable.
    let instance = unsafe { GetModuleHandleW(std::ptr::null()) };
    let class = WNDCLASSEXW {
        cbSize: std::mem::size_of::<WNDCLASSEXW>() as u32,
        lpfnWndProc: Some(procedure),
        hInstance: instance,
        lpszClassName: class_name.as_ptr(),
        ..Default::default()
    };
    // SAFETY: class points to a fully initialized WNDCLASSEXW whose class name outlives the window.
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
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            instance,
            std::ptr::null(),
        )
    };
    if window.is_null() {
        return;
    }
    let mut message = MSG::default();
    // SAFETY: message is a writable MSG and a null window reads every message of this thread; the loop ends when the queue is closed or fails.
    while unsafe { GetMessageW(&mut message, std::ptr::null_mut(), 0, 0) } > 0 {
        // SAFETY: message was just filled by GetMessageW.
        unsafe {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
    }
}
