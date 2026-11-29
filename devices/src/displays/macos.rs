use super::Display;

type DisplayId = u32;

#[repr(C)]
struct Point {
    x: f64,
    y: f64,
}

#[repr(C)]
struct Size {
    width: f64,
    height: f64,
}

#[repr(C)]
struct Rect {
    origin: Point,
    size: Size,
}

const MAX_DISPLAYS: u32 = 16;

#[link(name = "CoreGraphics", kind = "framework")]
extern "C" {
    fn CGGetActiveDisplayList(max: u32, displays: *mut DisplayId, count: *mut u32) -> i32;
    fn CGDisplayBounds(display: DisplayId) -> Rect;
    fn CGDisplayIsBuiltin(display: DisplayId) -> u32;
    fn CGDisplayIsMain(display: DisplayId) -> u32;
    fn CGDisplayPixelsWide(display: DisplayId) -> usize;
    fn CGDisplayPixelsHigh(display: DisplayId) -> usize;
}

pub fn list() -> Result<Vec<Display>, String> {
    let mut ids = [0 as DisplayId; MAX_DISPLAYS as usize];
    let mut count = 0u32;
    // SAFETY: ids has room for MAX_DISPLAYS identifiers and count is a writable u32.
    let status = unsafe { CGGetActiveDisplayList(MAX_DISPLAYS, ids.as_mut_ptr(), &mut count) };
    if status != 0 {
        return Err(format!("CGGetActiveDisplayList failed ({status})"));
    }
    Ok(ids[..count.min(MAX_DISPLAYS) as usize]
        .iter()
        .map(|&id| display(id))
        .collect())
}

fn display(id: DisplayId) -> Display {
    // SAFETY: id comes from the active display list; these getters only read the state of that display.
    let (bounds, builtin, primary, width, height) = unsafe {
        (
            CGDisplayBounds(id),
            CGDisplayIsBuiltin(id) != 0,
            CGDisplayIsMain(id) != 0,
            CGDisplayPixelsWide(id),
            CGDisplayPixelsHigh(id),
        )
    };
    Display {
        name: format!("display-{id}"),
        x: bounds.origin.x as i32,
        y: bounds.origin.y as i32,
        width: width as u32,
        height: height as u32,
        primary,
        builtin,
    }
}
