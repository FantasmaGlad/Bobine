use windows_sys::Win32::Foundation::HWND;
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DispatchMessageW, GetMessageW, RegisterClassExW, TranslateMessage, MSG,
    WNDCLASSEXW, WNDPROC,
};

pub fn hidden_window(class: &str, procedure: WNDPROC, parent: HWND) -> Option<HWND> {
    let class_name: Vec<u16> = class.encode_utf16().chain(Some(0)).collect();
    // SAFETY: a null name asks for the module handle of the running executable.
    let instance = unsafe { GetModuleHandleW(std::ptr::null()) };
    let window_class = WNDCLASSEXW {
        cbSize: std::mem::size_of::<WNDCLASSEXW>() as u32,
        lpfnWndProc: procedure,
        hInstance: instance,
        lpszClassName: class_name.as_ptr(),
        ..Default::default()
    };
    // SAFETY: window_class is fully initialized and its class name outlives both calls below.
    if unsafe { RegisterClassExW(&window_class) } == 0 {
        return None;
    }
    // SAFETY: a hidden window of the class registered above, top-level when parent is null.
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
            parent,
            std::ptr::null_mut(),
            instance,
            std::ptr::null(),
        )
    };
    (!window.is_null()).then_some(window)
}

pub fn pump() {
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
