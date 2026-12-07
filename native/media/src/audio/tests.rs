use super::tags::{leading_int, year};
use super::*;
use std::collections::HashMap;
use std::io::{Cursor, Read, Seek};

#[test]
fn mapping_matches_ascii_numeric_and_alias_rules() {
    assert_eq!(leading_int(Some("005/12")), Some(5));
    assert_eq!(leading_int(Some("00000")), Some(0));
    assert_eq!(leading_int(Some("000/12")), Some(0));
    assert_eq!(leading_int(Some("12345/6")), Some(1234));
    assert_eq!(leading_int(Some("-3")), None);
    assert_eq!(year(Some("recorded in 1999")), Some(1999));
    let tags = HashMap::from([
        ("date".into(), "unknown".into()),
        ("year".into(), "2024".into()),
        ("title".into(), "  Padded  ".into()),
    ]);
    let meta = metadata(&tags, 1.0);
    assert_eq!(meta["title"], "Padded");
    assert!(meta["year"].is_null());
}

#[test]
fn duplicate_tags_are_ambiguous_and_budget_is_cumulative() {
    let mut tags = HashMap::new();
    insert(&mut tags, "title", "A".into()).unwrap();
    assert!(insert(&mut tags, "TITLE", "B".into()).is_err());
    let mut budget = BudgetReader {
        inner: Cursor::new(vec![0; 10]),
        remaining: 3,
    };
    let mut out = [0; 3];
    budget.read_exact(&mut out).unwrap();
    budget.rewind().unwrap();
    assert!(budget.read(&mut out).is_err());
}

#[test]
fn cover_is_absent_single_or_refused() {
    let jpeg = {
        let mut bytes = vec![0xff, 0xd8, 0xff, 0xc0, 0, 11, 8, 0, 4, 0, 4, 1, 1, 0x11, 0];
        bytes.extend_from_slice(&[0xff, 0xda, 0, 2, 0xff, 0xd9]);
        bytes
    };
    let mut layout = Layout::default();
    assert!(cover(&layout).unwrap().is_null());
    layout
        .add_picture(true, || {
            Ok(Picture {
                declared: Some("image/jpeg".into()),
                data: jpeg.clone(),
            })
        })
        .unwrap();
    let value = cover(&layout).unwrap();
    assert_eq!(value["mime"], "image/jpeg");
    assert_eq!(value["bytes"], jpeg.len());
    layout.add_picture(true, || unreachable!()).unwrap();
    assert_eq!(cover(&layout).unwrap_err().reason, "ambiguous_cover");
}
