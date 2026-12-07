mod edid;
mod lid;
mod sysfs;
mod uevent;

use crate::displays::Display;
use std::path::Path;

pub use uevent::start as start_events;

pub fn list() -> Result<Vec<Display>, String> {
    let lid_closed = lid::closed(Path::new("/proc/acpi/button/lid"))?;
    sysfs::displays(Path::new("/sys/class/drm"), lid_closed)
}
