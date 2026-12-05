use super::{corrupt, unsupported, Result};

pub(super) struct Bits<'a> {
    data: &'a [u8],
    at: usize,
}

impl<'a> Bits<'a> {
    pub(super) fn new(data: &'a [u8]) -> Self {
        Self { data, at: 0 }
    }

    pub(super) fn left(&self) -> usize {
        self.data.len() * 8 - self.at
    }

    pub(super) fn bit(&mut self) -> Result<u32> {
        let byte = self.data.get(self.at / 8).ok_or_else(corrupt)?;
        let value = (byte >> (7 - self.at % 8)) & 1;
        self.at += 1;
        Ok(u32::from(value))
    }

    pub(super) fn read(&mut self, count: u32) -> Result<u32> {
        let mut value = 0;
        for _ in 0..count {
            value = (value << 1) | self.bit()?;
        }
        Ok(value)
    }

    pub(super) fn flag(&mut self) -> Result<bool> {
        Ok(self.bit()? == 1)
    }

    pub(super) fn golomb(&mut self) -> Result<u32> {
        let mut zeros = 0;
        while self.bit()? == 0 {
            zeros += 1;
            if zeros > 31 {
                return Err(unsupported());
            }
        }
        let rest = self.read(zeros)?;
        ((1_u64 << zeros) - 1 + u64::from(rest))
            .try_into()
            .map_err(|_| unsupported())
    }

    pub(super) fn only_zeros_left(&mut self) -> Result<bool> {
        while self.left() > 0 {
            if self.bit()? == 1 {
                return Ok(false);
            }
        }
        Ok(true)
    }
}
