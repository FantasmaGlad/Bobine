use super::*;
use std::io::Cursor;

const SPS_720P: &str = "6764001facd9405005bb011000000300100000030320f1831960";
const SPS_720P_FULL: &str = "6764001facd9405005bb016c800000030080000019078c18cb";
const SPS_720P_10BIT: &str = "676e001fa6cd9405005bb011000003000100000300320f183196";
const SPS_CROPPED: &str = "67640028acd940780227a9b011000003000100000300300f183196";
const ESDS_MONO: &str =
    "0000000003808080250002000480808017401500000000010f3e00010f3e0580808005118856e500068080800102";
const ESDS_SURROUND: &str =
    "00000000038080802500020004808080174015000000000534080002a440058080800511b056e500068080800102";

fn hex(text: &str) -> Vec<u8> {
    (0..text.len())
        .step_by(2)
        .map(|at| u8::from_str_radix(&text[at..at + 2], 16).unwrap())
        .collect()
}

fn atom(kind: &[u8; 4], body: &[u8]) -> Vec<u8> {
    let mut bytes = ((body.len() + 8) as u32).to_be_bytes().to_vec();
    bytes.extend_from_slice(kind);
    bytes.extend_from_slice(body);
    bytes
}

fn full(kind: &[u8; 4], body: &[u8]) -> Vec<u8> {
    atom(kind, &[&[0, 0, 0, 0], body].concat())
}

fn words(values: &[u32]) -> Vec<u8> {
    values
        .iter()
        .flat_map(|value| value.to_be_bytes())
        .collect()
}

fn header(kind: &[u8; 4], scale: u32, duration: u32) -> Vec<u8> {
    let mut body = words(&[0, 0, scale, duration]);
    body.resize(96, 0);
    full(kind, &body)
}

fn handler(kind: &[u8; 4]) -> Vec<u8> {
    full(b"hdlr", &[&[0, 0, 0, 0], &kind[..], &[0; 13]].concat())
}

fn avcc(sps: &str) -> Vec<u8> {
    let sps = hex(sps);
    let mut body = vec![1, sps[1], sps[2], sps[3], 0xFF, 0xE1];
    body.extend_from_slice(&(sps.len() as u16).to_be_bytes());
    body.extend_from_slice(&sps);
    body.extend_from_slice(&[1, 0, 4, 0x68, 0xEB, 0xE3, 0xCB]);
    atom(b"avcC", &body)
}

fn visual_entry(width: u16, height: u16, children: &[u8]) -> Vec<u8> {
    let mut body = vec![0; 78];
    body[6..8].copy_from_slice(&1_u16.to_be_bytes());
    body[24..26].copy_from_slice(&width.to_be_bytes());
    body[26..28].copy_from_slice(&height.to_be_bytes());
    body.extend_from_slice(children);
    atom(b"avc1", &body)
}

fn sound_entry(esds: &str) -> Vec<u8> {
    let mut body = vec![0; 28];
    body[6..8].copy_from_slice(&1_u16.to_be_bytes());
    body.extend_from_slice(&atom(b"esds", &hex(esds)));
    atom(b"mp4a", &body)
}

struct Spec {
    handler: [u8; 4],
    entry: Vec<u8>,
    scale: u32,
    samples: u32,
    delta: u32,
    size: u32,
    edit: Option<(u32, u32)>,
}

fn trak(spec: &Spec) -> Vec<u8> {
    let ticks = spec.samples * spec.delta;
    let stbl = [
        full(b"stsd", &[words(&[1]), spec.entry.clone()].concat()),
        full(b"stts", &words(&[1, spec.samples, spec.delta])),
        full(b"stsz", &words(&[spec.size, spec.samples])),
        full(b"stsc", &words(&[1, 1, 1, 1])),
        full(b"stco", &words(&[1, 48])),
    ]
    .concat();
    let minf = [atom(b"dinf", &[]), atom(b"stbl", &stbl)].concat();
    let mdia = [
        header(b"mdhd", spec.scale, ticks),
        handler(&spec.handler),
        atom(b"minf", &minf),
    ]
    .concat();
    let mut body = full(b"tkhd", &[0; 80]);
    if let Some((segment, start)) = spec.edit {
        body.extend(atom(
            b"edts",
            &full(b"elst", &words(&[1, segment, start, 0x0001_0000])),
        ));
    }
    body.extend(atom(b"mdia", &mdia));
    atom(b"trak", &body)
}

fn video(sps: &str) -> Spec {
    Spec {
        handler: *b"vide",
        entry: visual_entry(1280, 720, &avcc(sps)),
        scale: 12_800,
        samples: 125,
        delta: 512,
        size: 1000,
        edit: Some((5000, 0)),
    }
}

fn sound() -> Spec {
    Spec {
        handler: *b"soun",
        entry: sound_entry(ESDS_MONO),
        scale: 48_000,
        samples: 235,
        delta: 1024,
        size: 200,
        edit: Some((5000, 1024)),
    }
}

fn file(moov_children: &[Vec<u8>]) -> Vec<u8> {
    let mut bytes = atom(b"ftyp", b"isom\0\0\x02\0isomiso2avc1mp41");
    bytes.extend(atom(b"mdat", &[0; 32]));
    let moov = [vec![header(b"mvhd", 1000, 5000)], moov_children.to_vec()].concat();
    bytes.extend(atom(b"moov", &moov.concat()));
    bytes
}

fn probe(bytes: &[u8]) -> Result<Value> {
    scan(&mut Cursor::new(bytes), bytes.len() as u64)
}

fn reason(bytes: &[u8]) -> &'static str {
    probe(bytes).unwrap_err().reason
}

#[test]
fn sequence_parameters_give_size_depth_and_range() {
    let read = |text: &str| avc::sequence(&hex(text)).unwrap();
    assert_eq!(
        read(SPS_720P),
        avc::Sps {
            width: 1280,
            height: 720,
            bit_depth: 8,
            full_range: None
        }
    );
    assert_eq!(read(SPS_720P_FULL).full_range, Some(true));
    assert_eq!(read(SPS_720P_10BIT).bit_depth, 10);
    let cropped = read(SPS_CROPPED);
    assert_eq!((cropped.width, cropped.height), (1918, 1078));
    assert_eq!(
        avc::sequence(&hex("6800")).unwrap_err().reason,
        "unsupported"
    );
    assert_eq!(avc::sequence(&hex("6764")).unwrap_err().reason, "corrupt");
}

#[test]
fn audio_configuration_gives_channels_and_refuses_hidden_upmix() {
    assert_eq!(aac::channels(&hex(ESDS_MONO)).unwrap(), 1);
    assert_eq!(aac::channels(&hex(ESDS_SURROUND)).unwrap(), 6);
    let plain = |config: &str| {
        let size = config.len() / 2;
        let body = format!(
            "0000000003{:02x}000200 04{:02x}40150000000001f4000001f400 05{size:02x}{config}",
            3 + 2 + 13 + 2 + size,
            13 + 2 + size
        )
        .replace(' ', "");
        aac::channels(&hex(&body))
    };
    assert_eq!(plain("1190").unwrap(), 2);
    assert_eq!(plain("1188").unwrap_err().reason, "unsupported");
    assert_eq!(plain("118856e580").unwrap_err().reason, "unsupported");
    assert_eq!(plain("2b88").unwrap_err().reason, "unsupported");
}

#[test]
fn ordinary_file_matches_the_ffprobe_document() {
    let value = probe(&file(&[trak(&video(SPS_720P)), trak(&sound())])).unwrap();
    assert_eq!(value["format"], json!({"duration": "5.000000"}));
    assert_eq!(
        value["streams"][0],
        json!({"codec_type": "video", "codec_name": "h264", "width": 1280, "height": 720,
               "pix_fmt": "yuv420p", "r_frame_rate": "25/1", "avg_frame_rate": "25/1", "bit_rate": "200000"})
    );
    assert_eq!(
        value["streams"][1],
        json!({"codec_type": "audio", "codec_name": "aac", "channels": 1})
    );
}

#[test]
fn full_range_and_ten_bit_pictures() {
    let range = probe(&file(&[trak(&video(SPS_720P_FULL))])).unwrap();
    assert_eq!(range["streams"][0]["pix_fmt"], "yuvj420p");
    let deep = probe(&file(&[trak(&video(SPS_720P_10BIT))])).unwrap();
    assert_eq!(deep["streams"][0]["pix_fmt"], "yuv420p10le");
}

#[test]
fn longest_track_sets_the_duration_and_trimmed_tracks_stay_shorter() {
    let mut longer = sound();
    longer.samples = 260;
    longer.edit = None;
    let value = probe(&file(&[trak(&video(SPS_720P)), trak(&longer)])).unwrap();
    assert_eq!(value["format"]["duration"], "5.546667");
}

#[test]
fn unclear_or_foreign_layouts_fall_back() {
    let mut mismatch = video(SPS_720P);
    mismatch.entry = visual_entry(1920, 1080, &avcc(SPS_720P));
    assert_eq!(reason(&file(&[trak(&mismatch)])), "ambiguous_metadata");
    let mut late = sound();
    late.edit = Some((5200, 0));
    assert_eq!(
        reason(&file(&[trak(&video(SPS_720P)), trak(&late)])),
        "ambiguous_metadata"
    );
    assert_eq!(reason(&file(&[trak(&sound())])), "unsupported");
    assert_eq!(
        reason(&file(&[atom(b"udta", &[]), trak(&video(SPS_720P))])),
        "unsupported"
    );
    assert_eq!(
        reason(&file(&[trak(&video(SPS_720P)), atom(b"mvex", &[])])),
        "unsupported"
    );
    let mut hevc = video(SPS_720P);
    hevc.entry = atom(b"hvc1", &[0; 78]);
    assert_eq!(reason(&file(&[trak(&hevc)])), "unsupported");
}

#[test]
fn broken_files_are_rejected_without_panic() {
    let good = file(&[trak(&video(SPS_720P)), trak(&sound())]);
    for cut in [0, 7, 30, good.len() / 2, good.len() - 1] {
        assert!(probe(&good[..cut]).is_err());
    }
    let mut no_brand = good.clone();
    no_brand[8..12].copy_from_slice(b"heic");
    assert_eq!(reason(&no_brand), "unsupported");
}
