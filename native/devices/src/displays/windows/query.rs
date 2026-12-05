use crate::displays::technology::is_builtin_technology;
use crate::displays::Display;
use windows_sys::Win32::Devices::Display::{
    GetDisplayConfigBufferSizes, QueryDisplayConfig, DISPLAYCONFIG_MODE_INFO,
    DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE, DISPLAYCONFIG_PATH_INFO, QDC_ONLY_ACTIVE_PATHS,
};
use windows_sys::Win32::Foundation::{ERROR_INSUFFICIENT_BUFFER, ERROR_SUCCESS};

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
        let mut paths = vec![DISPLAYCONFIG_PATH_INFO::default(); path_count as usize];
        let mut modes = vec![DISPLAYCONFIG_MODE_INFO::default(); mode_count as usize];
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

fn display(path: &DISPLAYCONFIG_PATH_INFO, modes: &[DISPLAYCONFIG_MODE_INFO]) -> Display {
    // SAFETY: QDC_ONLY_ACTIVE_PATHS without QDC_VIRTUAL_MODE_AWARE fills the modeInfoIdx member of the union.
    let index = unsafe { path.sourceInfo.Anonymous.modeInfoIdx };
    let source = modes
        .get(index as usize)
        .filter(|mode| mode.infoType == DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE);
    let (width, height, x, y) = source.map_or((0, 0, 0, 0), |mode| {
        // SAFETY: infoType is DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE, so the union holds sourceMode.
        let source_mode = unsafe { mode.Anonymous.sourceMode };
        (
            source_mode.width,
            source_mode.height,
            source_mode.position.x,
            source_mode.position.y,
        )
    });
    Display {
        name: format!("display-{}", path.targetInfo.id),
        model: None,
        x,
        y,
        width,
        height,
        primary: source.is_some() && x == 0 && y == 0,
        builtin: is_builtin_technology(path.targetInfo.outputTechnology as u32),
    }
}
