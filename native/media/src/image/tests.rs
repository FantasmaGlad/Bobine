use super::*;

fn tiny_jpeg(precision: u8, components: u8) -> Vec<u8> {
    let mut bytes = vec![0xff, 0xd8, 0xff, 0xe0, 0, 16];
    bytes.extend_from_slice(b"JFIF\0\x01\x01\0\0\x01\0\x01\0\0");
    bytes.extend_from_slice(&[
        0xff,
        0xc0,
        0,
        8 + 3 * components,
        precision,
        0,
        4,
        0,
        4,
        components,
    ]);
    for index in 0..components {
        bytes.extend_from_slice(&[index + 1, 0x11, 0]);
    }
    bytes.extend_from_slice(&[0xff, 0xda, 0, 2, 0xff, 0xd9]);
    bytes
}

#[test]
fn jpeg_families() {
    assert_eq!(
        classify(&tiny_jpeg(8, 3), Some("image/jpg")).unwrap(),
        "image/jpeg"
    );
    assert_eq!(classify(&tiny_jpeg(8, 1), None).unwrap(), "image/jpeg");
    assert!(classify(&tiny_jpeg(12, 3), None).is_err());
    assert!(classify(&tiny_jpeg(8, 4), None).is_err());
    assert!(classify(&tiny_jpeg(8, 3), Some("image/png")).is_err());
    assert!(classify(&tiny_jpeg(8, 3), Some("-->")).is_err());
    let jpeg = tiny_jpeg(8, 3);
    assert!(classify(&jpeg[..20], None).is_err());
}

#[test]
fn jpeg_exif_orientation_must_be_neutral() {
    let exif = |orientation: u16| {
        let mut tiff = b"II*\0\x08\0\0\0\x01\0".to_vec();
        tiff.extend_from_slice(&[0x12, 0x01, 3, 0, 1, 0, 0, 0]);
        tiff.extend_from_slice(&orientation.to_le_bytes());
        tiff.extend_from_slice(&[0, 0, 0, 0, 0, 0]);
        let mut segment = b"Exif\0\0".to_vec();
        segment.extend_from_slice(&tiff);
        let mut bytes = vec![0xff, 0xd8, 0xff, 0xe1];
        bytes.extend_from_slice(&((segment.len() + 2) as u16).to_be_bytes());
        bytes.extend_from_slice(&segment);
        bytes.extend_from_slice(&tiny_jpeg(8, 3)[2..]);
        bytes
    };
    assert!(classify(&exif(1), None).is_ok());
    assert!(classify(&exif(6), None).is_err());
}

fn chunk(kind: &[u8; 4], body: &[u8]) -> Vec<u8> {
    let mut bytes = (body.len() as u32).to_be_bytes().to_vec();
    bytes.extend_from_slice(kind);
    bytes.extend_from_slice(body);
    bytes.extend_from_slice(&[0; 4]);
    bytes
}

fn tiny_png(depth: u8, color: u8, interlace: u8) -> Vec<u8> {
    let mut header = Vec::new();
    header.extend_from_slice(&4_u32.to_be_bytes());
    header.extend_from_slice(&4_u32.to_be_bytes());
    header.extend_from_slice(&[depth, color, 0, 0, interlace]);
    let mut bytes = b"\x89PNG\r\n\x1a\n".to_vec();
    bytes.extend(chunk(b"IHDR", &header));
    if color == 3 {
        bytes.extend(chunk(b"PLTE", &[0; 3]));
    }
    bytes.extend(chunk(b"IDAT", &[0]));
    bytes.extend(chunk(b"IEND", &[]));
    bytes
}

#[test]
fn png_families() {
    for color in [0, 2, 3, 4, 6] {
        assert_eq!(
            classify(&tiny_png(8, color, 0), Some("image/png")).unwrap(),
            "image/png"
        );
    }
    assert!(classify(&tiny_png(16, 2, 0), None).is_err());
    assert!(classify(&tiny_png(8, 2, 1), None).is_err());
    assert!(classify(&tiny_png(8, 1, 0), None).is_err());
    assert!(classify(&tiny_png(8, 2, 0), Some("image/jpeg")).is_err());
    let mut animated = tiny_png(8, 2, 0);
    animated.splice(33..33, chunk(b"acTL", &[0; 8]));
    assert!(classify(&animated, None).is_err());
    assert!(classify(b"GIF89a", None).is_err());
}
