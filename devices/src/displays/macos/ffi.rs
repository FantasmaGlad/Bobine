pub type DisplayId = u32;

#[repr(C)]
pub struct Point {
    pub x: f64,
    pub y: f64,
}

#[repr(C)]
pub struct Size {
    pub width: f64,
    pub height: f64,
}

#[repr(C)]
pub struct Rect {
    pub origin: Point,
    pub size: Size,
}

pub const MAX_DISPLAYS: u32 = 16;

#[link(name = "CoreGraphics", kind = "framework")]
extern "C" {
    pub fn CGGetActiveDisplayList(max: u32, displays: *mut DisplayId, count: *mut u32) -> i32;
    pub fn CGDisplayBounds(display: DisplayId) -> Rect;
    pub fn CGDisplayIsBuiltin(display: DisplayId) -> u32;
    pub fn CGDisplayIsMain(display: DisplayId) -> u32;
    pub fn CGDisplayPixelsWide(display: DisplayId) -> usize;
    pub fn CGDisplayPixelsHigh(display: DisplayId) -> usize;
    pub fn CGDisplayRegisterReconfigurationCallback(
        callback: ReconfigurationCallback,
        user_info: *mut std::ffi::c_void,
    ) -> i32;
}

pub type ReconfigurationCallback =
    unsafe extern "C" fn(display: DisplayId, flags: u32, user_info: *mut std::ffi::c_void);
pub const BEGIN_CONFIGURATION: u32 = 1;

#[link(name = "CoreFoundation", kind = "framework")]
extern "C" {
    pub fn CFRunLoopRun();
}
