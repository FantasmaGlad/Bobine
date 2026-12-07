use super::Result;
use std::collections::HashMap;
use std::io::{self, Read, Seek, SeekFrom};

#[derive(Default, Debug, Clone, Copy, PartialEq)]
pub(crate) enum Duration {
    #[default]
    Lofty,
    Checked(f64),
    Exact(f64),
}

#[derive(Debug)]
pub(crate) struct Picture {
    pub declared: Option<String>,
    pub data: Vec<u8>,
}

#[derive(Default, Debug)]
pub(crate) struct Layout {
    pub tags: HashMap<String, String>,
    pub pictures: usize,
    pub picture: Option<Picture>,
    pub duration: Duration,
}

impl Layout {
    pub(crate) fn add_picture(
        &mut self,
        want: bool,
        picture: impl FnOnce() -> Result<Picture>,
    ) -> Result<()> {
        self.pictures += 1;
        if want && self.pictures == 1 {
            self.picture = Some(picture()?);
        }
        Ok(())
    }
}

pub(crate) struct BudgetReader<R> {
    pub(crate) inner: R,
    pub(crate) remaining: usize,
}
impl<R: Read> Read for BudgetReader<R> {
    fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
        if buffer.is_empty() {
            return Ok(0);
        }
        if self.remaining == 0 {
            return Err(io::Error::other("media read budget exhausted"));
        }
        let limit = buffer.len().min(self.remaining);
        let read = self.inner.read(&mut buffer[..limit])?;
        self.remaining -= read;
        Ok(read)
    }
}
impl<R: Seek> Seek for BudgetReader<R> {
    fn seek(&mut self, position: SeekFrom) -> io::Result<u64> {
        self.inner.seek(position)
    }
}
