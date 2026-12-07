use super::{changed, corrupt, limit, unsupported, Result};
use crate::MediaError;
use std::fs::File;
use std::io;
use std::path::Path;

pub(crate) fn checked_metadata(path: &Path, max_bytes: u64) -> Result<std::fs::Metadata> {
    if !path.is_absolute()
        || path.as_os_str().to_str().is_none()
        || path.to_string_lossy().contains('\0')
    {
        return Err(unsupported());
    }
    let info = std::fs::symlink_metadata(path).map_err(|error| {
        if error.kind() == io::ErrorKind::NotFound {
            MediaError::new("not_found", "Media file does not exist")
        } else {
            MediaError::new("unreadable", "Media file cannot be read")
        }
    })?;
    if !info.file_type().is_file() {
        return Err(unsupported());
    }
    if info.len() > max_bytes {
        return Err(limit());
    }
    Ok(info)
}

pub(crate) fn open_unchanged(
    path: &Path,
    info: &std::fs::Metadata,
) -> Result<(File, std::fs::Metadata)> {
    let file =
        File::open(path).map_err(|_| MediaError::new("unreadable", "Media file cannot be read"))?;
    let opened = file.metadata().map_err(|_| corrupt())?;
    if !opened.is_file()
        || opened.len() != info.len()
        || opened.modified().ok() != info.modified().ok()
    {
        return Err(changed());
    }
    Ok((file, opened))
}
