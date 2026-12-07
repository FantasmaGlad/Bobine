use crate::MediaError;
use std::io::{self, Read};

pub(crate) type Result<T> = std::result::Result<T, MediaError>;

pub(crate) fn corrupt() -> MediaError {
    MediaError::new("corrupt", "Invalid or truncated audio data")
}
pub(crate) fn unsupported() -> MediaError {
    MediaError::new(
        "unsupported",
        "Audio layout is outside the experimental subset",
    )
}
pub(crate) fn ambiguous() -> MediaError {
    MediaError::new(
        "ambiguous_metadata",
        "Metadata cannot be mapped without ambiguity",
    )
}
pub(crate) fn ambiguous_cover() -> MediaError {
    MediaError::new(
        "ambiguous_cover",
        "Embedded images require the reference image pipeline",
    )
}
pub(crate) fn cover_error(error: MediaError) -> MediaError {
    if error.reason == "limit_exceeded" {
        error
    } else {
        ambiguous_cover()
    }
}
pub(crate) fn limit() -> MediaError {
    MediaError::new("limit_exceeded", "Media inspection limit exceeded")
}
pub(crate) fn read_exact(reader: &mut impl Read, bytes: &mut [u8]) -> Result<()> {
    reader.read_exact(bytes).map_err(|error| {
        if error.kind() == io::ErrorKind::Other {
            limit()
        } else {
            corrupt()
        }
    })
}

pub(crate) fn changed() -> MediaError {
    MediaError::new("unreadable", "Media changed during inspection")
}
