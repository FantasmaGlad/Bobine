use std::mem::size_of;

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct Luid {
    pub low: u32,
    pub high: i32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct Rational {
    pub numerator: u32,
    pub denominator: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct PathSourceInfo {
    pub adapter_id: Luid,
    pub id: u32,
    pub mode_info_idx: u32,
    pub status_flags: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct PathTargetInfo {
    pub adapter_id: Luid,
    pub id: u32,
    pub mode_info_idx: u32,
    pub output_technology: u32,
    pub rotation: u32,
    pub scaling: u32,
    pub refresh_rate: Rational,
    pub scan_line_ordering: u32,
    pub target_available: i32,
    pub status_flags: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct PathInfo {
    pub source_info: PathSourceInfo,
    pub target_info: PathTargetInfo,
    pub flags: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct ModeInfo {
    pub info_type: u32,
    pub id: u32,
    pub adapter_id: Luid,
    pub data: [u32; 12],
}

const _: () = assert!(size_of::<PathInfo>() == 72);
const _: () = assert!(size_of::<ModeInfo>() == 64);

pub const QDC_ONLY_ACTIVE_PATHS: u32 = 2;
pub const MODE_INFO_TYPE_SOURCE: u32 = 1;
pub const ERROR_SUCCESS: i32 = 0;
pub const ERROR_INSUFFICIENT_BUFFER: i32 = 122;

#[link(name = "user32")]
extern "system" {
    pub fn GetDisplayConfigBufferSizes(
        flags: u32,
        path_count: *mut u32,
        mode_count: *mut u32,
    ) -> i32;
    pub fn QueryDisplayConfig(
        flags: u32,
        path_count: *mut u32,
        paths: *mut PathInfo,
        mode_count: *mut u32,
        modes: *mut ModeInfo,
        topology: *mut u32,
    ) -> i32;
}

#[repr(C)]
pub struct WindowClass {
    pub size: u32,
    pub style: u32,
    pub procedure: Option<unsafe extern "system" fn(isize, u32, usize, isize) -> isize>,
    pub class_extra: i32,
    pub window_extra: i32,
    pub instance: isize,
    pub icon: isize,
    pub cursor: isize,
    pub background: isize,
    pub menu_name: *const u16,
    pub class_name: *const u16,
    pub small_icon: isize,
}

#[repr(C)]
#[derive(Default)]
pub struct Message {
    pub window: isize,
    pub message: u32,
    pub w_param: usize,
    pub l_param: isize,
    pub time: u32,
    pub x: i32,
    pub y: i32,
    pub private: u32,
}

pub const WM_DISPLAYCHANGE: u32 = 0x007E;
pub const WM_DEVICECHANGE: u32 = 0x0219;

#[link(name = "kernel32")]
extern "system" {
    pub fn GetModuleHandleW(name: *const u16) -> isize;
}

#[link(name = "user32")]
extern "system" {
    pub fn RegisterClassExW(class: *const WindowClass) -> u16;
    pub fn CreateWindowExW(
        extended_style: u32,
        class_name: *const u16,
        title: *const u16,
        style: u32,
        x: i32,
        y: i32,
        width: i32,
        height: i32,
        parent: isize,
        menu: isize,
        instance: isize,
        parameter: *mut std::ffi::c_void,
    ) -> isize;
    pub fn DefWindowProcW(window: isize, message: u32, w_param: usize, l_param: isize) -> isize;
    pub fn GetMessageW(message: *mut Message, window: isize, first: u32, last: u32) -> i32;
    pub fn TranslateMessage(message: *const Message) -> i32;
    pub fn DispatchMessageW(message: *const Message) -> isize;
}
