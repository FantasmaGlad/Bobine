use std::io::{self, BufRead};

/// Reads one newline-terminated line without its line ending, keeping at most `limit + 1` bytes; a longer line is drained and flagged.
pub fn read_line<R: BufRead>(reader: &mut R, limit: usize) -> io::Result<Option<(Vec<u8>, bool)>> {
    let mut line = Vec::with_capacity(1024);
    let mut oversized = false;
    let mut received = false;
    loop {
        let chunk = reader.fill_buf()?;
        if chunk.is_empty() {
            break;
        }
        received = true;
        let newline = chunk.iter().position(|&byte| byte == b'\n');
        let used = newline.map_or(chunk.len(), |pos| pos + 1);
        let payload = if newline.is_some() { used - 1 } else { used };
        if !oversized {
            if line.len().saturating_add(payload) <= limit + 1 {
                line.extend_from_slice(&chunk[..payload]);
            } else {
                oversized = true;
                line.clear();
            }
        }
        reader.consume(used);
        if newline.is_some() {
            break;
        }
    }
    if !received {
        return Ok(None);
    }
    if line.last() == Some(&b'\r') {
        line.pop();
    }
    Ok(Some((line, oversized)))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::{BufReader, Cursor};

    #[test]
    fn oversized_line_is_drained_and_the_next_one_is_read() {
        let mut input = vec![b'x'; 1024];
        input.extend_from_slice(b"\nnext\n");
        let mut reader = BufReader::with_capacity(7, Cursor::new(input));
        assert_eq!(
            read_line(&mut reader, 16).unwrap(),
            Some((Vec::new(), true))
        );
        assert_eq!(
            read_line(&mut reader, 16).unwrap(),
            Some((b"next".to_vec(), false))
        );
        assert_eq!(read_line(&mut reader, 16).unwrap(), None);
    }

    #[test]
    fn crlf_and_missing_final_newline() {
        let mut reader = Cursor::new(b"one\r\ntwo".to_vec());
        assert_eq!(
            read_line(&mut reader, 16).unwrap(),
            Some((b"one".to_vec(), false))
        );
        assert_eq!(
            read_line(&mut reader, 16).unwrap(),
            Some((b"two".to_vec(), false))
        );
        assert_eq!(read_line(&mut reader, 16).unwrap(), None);
    }
}
