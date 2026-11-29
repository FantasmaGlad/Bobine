use super::{is_builtin_technology, Display};
use std::mem::size_of;

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct Luid {
    low: u32,
    high: i32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct Rational {
    numerator: u32,
    denominator: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct PathSourceInfo {
    adapter_id: Luid,
    id: u32,
    mode_info_idx: u32,
    status_flags: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct PathTargetInfo {
    adapter_id: Luid,
    id: u32,
    mode_info_idx: u32,
    output_technology: u32,
    rotation: u32,
    scaling: u32,
    refresh_rate: Rational,
    scan_line_ordering: u32,
    target_available: i32,
    status_flags: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct PathInfo {
    source_info: PathSourceInfo,
    target_info: PathTargetInfo,
    flags: u32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct ModeInfo {
    info_type: u32,
    id: u32,
    adapter_id: Luid,
    data: [u32; 12],
}

const _: () = assert!(size_of::<PathInfo>() == 72);
const _: () = assert!(size_of::<ModeInfo>() == 64);

const QDC_ONLY_ACTIVE_PATHS: u32 = 2;
const MODE_INFO_TYPE_SOURCE: u32 = 1;
const ERROR_SUCCESS: i32 = 0;
const ERROR_INSUFFICIENT_BUFFER: i32 = 122;

#[link(name = "user32")]
extern "system" {
    fn GetDisplayConfigBufferSizes(flags: u32, path_count: *mut u32, mode_count: *mut u32) -> i32;
    fn QueryDisplayConfig(
        flags: u32,
        path_count: *mut u32,
        paths: *mut PathInfo,
        mode_count: *mut u32,
        modes: *mut ModeInfo,
        topology: *mut u32,
    ) -> i32;
}

pub fn list() -> Result<Vec<Display>, String> {
    for _ in 0..3 {
        let (mut path_count, mut mode_count) = (0u32, 0u32);
        // SAFETY: both counters are valid, writable u32 values owned by this frame.
        let status = unsafe {
            GetDisplayConfigBufferSizes(QDC_ONLY_ACTIVE_PATHS, &mut path_count, &mut mode_count)
        };
        if status != ERROR_SUCCESS {
            return Err(format!("GetDisplayConfigBufferSizes failed ({status})"));
        }
        let mut paths = vec![PathInfo::default(); path_count as usize];
        let mut modes = vec![ModeInfo::default(); mode_count as usize];
        // SAFETY: the buffers hold path_count and mode_count elements, which the counters announce; the topology pointer may be null without QDC_DATABASE_CURRENT.
        let status = unsafe {
            QueryDisplayConfig(
                QDC_ONLY_ACTIVE_PATHS,
                &mut path_count,
                paths.as_mut_ptr(),
                &mut mode_count,
                modes.as_mut_ptr(),
                std::ptr::null_mut(),
            )
        };
        if status == ERROR_INSUFFICIENT_BUFFER {
            continue;
        }
        if status != ERROR_SUCCESS {
            return Err(format!("QueryDisplayConfig failed ({status})"));
        }
        paths.truncate(path_count as usize);
        modes.truncate(mode_count as usize);
        return Ok(paths.iter().map(|path| display(path, &modes)).collect());
    }
    Err("display configuration kept changing".into())
}

fn display(path: &PathInfo, modes: &[ModeInfo]) -> Display {
    let source = modes
        .get(path.source_info.mode_info_idx as usize)
        .filter(|mode| mode.info_type == MODE_INFO_TYPE_SOURCE);
    let (width, height, x, y) = source.map_or((0, 0, 0, 0), |mode| {
        (
            mode.data[0],
            mode.data[1],
            mode.data[3] as i32,
            mode.data[4] as i32,
        )
    });
    Display {
        name: format!("display-{}", path.target_info.id),
        x,
        y,
        width,
        height,
        primary: source.is_some() && x == 0 && y == 0,
        builtin: is_builtin_technology(path.target_info.output_technology),
    }
}
