use crate::audio::{
    ambiguous, corrupt, cover_error, limit, read_exact, unsupported, Layout, Result,
    MAX_METADATA_BYTES, MAX_TEXT_BYTES,
};
use crate::vorbis::{self, Pictures};
use crate::COVER_BYTES;
use std::io::{Read, Seek, SeekFrom};

fn skip<R: Seek>(reader: &mut R, size: usize) -> Result<()> {
    reader
        .seek(SeekFrom::Current(size as i64))
        .map(|_| ())
        .map_err(|_| corrupt())
}

fn read_comments<R: Read>(
    reader: &mut R,
    size: usize,
    comments_seen: &mut bool,
    layout: &mut Layout,
) -> Result<()> {
    if *comments_seen {
        return Err(ambiguous());
    }
    *comments_seen = true;
    if size > MAX_TEXT_BYTES {
        return Err(limit());
    }
    let mut content = vec![0; size];
    read_exact(reader, &mut content)?;
    vorbis::read(&content, layout, Pictures::Refuse, false)
}

fn read_picture<R: Read + Seek>(
    reader: &mut R,
    size: usize,
    want_cover: bool,
    layout: &mut Layout,
) -> Result<()> {
    if size > COVER_BYTES + MAX_TEXT_BYTES {
        return Err(limit());
    }
    let mut read = false;
    layout.add_picture(want_cover, || {
        read = true;
        let mut content = vec![0; size];
        read_exact(reader, &mut content).map_err(cover_error)?;
        vorbis::flac_picture(&content).map_err(cover_error)
    })?;
    if !read {
        skip(reader, size)?;
    }
    Ok(())
}

pub(crate) fn scan<R: Read + Seek>(
    reader: &mut R,
    file_len: u64,
    want_cover: bool,
) -> Result<Layout> {
    let mut magic = [0; 4];
    read_exact(reader, &mut magic)?;
    if &magic != b"fLaC" {
        return Err(unsupported());
    }
    let mut layout = Layout::default();
    let mut position = 4_u64;
    let mut total = 0_usize;
    let mut comments_seen = false;
    for block_index in 0..128 {
        let mut header = [0; 4];
        read_exact(reader, &mut header)?;
        let kind = header[0] & 0x7f;
        let size =
            (usize::from(header[1]) << 16) | (usize::from(header[2]) << 8) | usize::from(header[3]);
        position += 4 + size as u64;
        total += size;
        if position > file_len {
            return Err(corrupt());
        }
        if total > MAX_METADATA_BYTES {
            return Err(limit());
        }
        if block_index == 0 && (kind != 0 || size != 34) {
            return Err(corrupt());
        }
        match kind {
            0 if block_index == 0 => skip(reader, size)?,
            1 | 3 => skip(reader, size)?,
            4 => read_comments(reader, size, &mut comments_seen, &mut layout)?,
            6 => read_picture(reader, size, want_cover, &mut layout)?,
            _ => return Err(unsupported()),
        }
        if header[0] & 0x80 != 0 {
            if position >= file_len {
                return Err(corrupt());
            }
            return Ok(layout);
        }
    }
    Err(limit())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    const STREAMINFO: [u8; 34] = [0; 34];

    fn block(kind: u8, last: bool, body: &[u8]) -> Vec<u8> {
        let mut bytes = vec![kind | if last { 0x80 } else { 0 }];
        bytes.extend_from_slice(&(body.len() as u32).to_be_bytes()[1..]);
        bytes.extend_from_slice(body);
        bytes
    }

    fn comments(items: &[&str]) -> Vec<u8> {
        let mut bytes = 0_u32.to_le_bytes().to_vec();
        bytes.extend_from_slice(&(items.len() as u32).to_le_bytes());
        for item in items {
            bytes.extend_from_slice(&(item.len() as u32).to_le_bytes());
            bytes.extend_from_slice(item.as_bytes());
        }
        bytes
    }

    fn picture(data: &[u8]) -> Vec<u8> {
        let mut bytes = 3_u32.to_be_bytes().to_vec();
        bytes.extend_from_slice(&10_u32.to_be_bytes());
        bytes.extend_from_slice(b"image/jpeg");
        for _ in 0..5 {
            bytes.extend_from_slice(&0_u32.to_be_bytes());
        }
        bytes.extend_from_slice(&(data.len() as u32).to_be_bytes());
        bytes.extend_from_slice(data);
        bytes
    }

    fn stream(blocks: &[Vec<u8>]) -> Vec<u8> {
        let mut bytes = b"fLaC".to_vec();
        bytes.extend(blocks.iter().flatten());
        bytes.extend_from_slice(&[0xff, 0xf8]);
        bytes
    }

    fn scanned(bytes: &[u8], want_cover: bool) -> Result<Layout> {
        scan(&mut Cursor::new(bytes), bytes.len() as u64, want_cover)
    }

    fn reason(bytes: &[u8]) -> &'static str {
        scanned(bytes, false).unwrap_err().reason
    }

    #[test]
    fn tags_are_read_and_padding_and_seek_table_are_skipped() {
        let bytes = stream(&[
            block(0, false, &STREAMINFO),
            block(3, false, &[0; 18]),
            block(4, false, &comments(&["TITLE=A", "ARTIST=B"])),
            block(1, true, &[0; 64]),
        ]);
        let layout = scanned(&bytes, false).unwrap();
        assert_eq!(layout.tags["title"], "A");
        assert_eq!(layout.tags["artist"], "B");
        assert_eq!((layout.tags.len(), layout.pictures), (2, 0));
    }

    #[test]
    fn the_stream_must_start_with_the_marker_and_a_stream_info_block() {
        let mut other = stream(&[block(0, true, &STREAMINFO)]);
        other[..4].copy_from_slice(b"OggS");
        assert_eq!(reason(&other), "unsupported");
        assert_eq!(
            reason(&stream(&[block(4, true, &comments(&[]))])),
            "corrupt"
        );
        assert_eq!(reason(&stream(&[block(0, true, &[0; 33])])), "corrupt");
        assert_eq!(reason(b"fLaC\x80\x00"), "corrupt");
    }

    #[test]
    fn metadata_must_end_before_the_end_of_the_file() {
        let mut bytes = stream(&[block(0, true, &STREAMINFO)]);
        assert!(scanned(&bytes, false).is_ok());
        bytes.truncate(bytes.len() - 2);
        assert_eq!(reason(&bytes), "corrupt");
        let cut = stream(&[block(0, false, &STREAMINFO), block(1, true, &[0; 64])]);
        assert_eq!(reason(&cut[..cut.len() - 40]), "corrupt");
    }

    #[test]
    fn unknown_blocks_and_a_second_comment_block_are_refused() {
        for kind in [0, 2, 5, 7, 65, 126] {
            let bytes = stream(&[block(0, false, &STREAMINFO), block(kind, true, &[0; 34])]);
            assert_eq!(reason(&bytes), "unsupported", "{kind}");
        }
        let twice = stream(&[
            block(0, false, &STREAMINFO),
            block(4, false, &comments(&["TITLE=A"])),
            block(4, true, &comments(&["ARTIST=B"])),
        ]);
        assert_eq!(reason(&twice), "ambiguous_metadata");
    }

    #[test]
    fn the_first_picture_is_kept_only_when_the_cover_is_wanted() {
        let bytes = stream(&[
            block(0, false, &STREAMINFO),
            block(6, false, &picture(&[0xff, 0xd8, 0xff])),
            block(6, false, &picture(&[1, 2])),
            block(4, true, &comments(&["TITLE=A"])),
        ]);
        let wanted = scanned(&bytes, true).unwrap();
        assert_eq!(wanted.pictures, 2);
        let kept = wanted.picture.unwrap();
        assert_eq!(kept.data, [0xff, 0xd8, 0xff]);
        assert_eq!(kept.declared.as_deref(), Some("image/jpeg"));
        let counted = scanned(&bytes, false).unwrap();
        assert_eq!((counted.pictures, counted.picture.is_none()), (2, true));
        assert_eq!(counted.tags["title"], "A");
    }

    #[test]
    fn a_malformed_picture_is_an_ambiguous_cover_only_when_it_is_read() {
        let mut body = picture(&[0xff, 0xd8, 0xff]);
        body.push(0);
        let bytes = stream(&[block(0, false, &STREAMINFO), block(6, true, &body)]);
        assert_eq!(scanned(&bytes, true).unwrap_err().reason, "ambiguous_cover");
        assert_eq!(scanned(&bytes, false).unwrap().pictures, 1);
    }

    #[test]
    fn sizes_and_block_count_are_bounded() {
        let header = |kind: u8, size: usize| {
            let mut bytes = stream(&[block(0, false, &STREAMINFO)]);
            bytes.truncate(bytes.len() - 2);
            bytes.push(kind);
            bytes.extend_from_slice(&(size as u32).to_be_bytes()[1..]);
            bytes
        };
        let far = 1_u64 << 32;
        let text = header(4, MAX_TEXT_BYTES + 1);
        assert_eq!(
            scan(&mut Cursor::new(&text), far, false)
                .unwrap_err()
                .reason,
            "limit_exceeded"
        );
        let padding = header(1, MAX_METADATA_BYTES - STREAMINFO.len() + 1);
        assert_eq!(
            scan(&mut Cursor::new(&padding), far, false)
                .unwrap_err()
                .reason,
            "limit_exceeded"
        );
        let allowed = header(1, MAX_METADATA_BYTES - STREAMINFO.len());
        assert_eq!(
            scan(&mut Cursor::new(&allowed), far, false)
                .unwrap_err()
                .reason,
            "corrupt"
        );
        let mut blocks = vec![block(0, false, &STREAMINFO)];
        blocks.extend((0..127).map(|_| block(1, false, &[])));
        assert_eq!(reason(&stream(&blocks)), "limit_exceeded");
        blocks.pop();
        blocks.push(block(1, true, &[]));
        assert!(scanned(&stream(&blocks), false).is_ok());
    }
}
