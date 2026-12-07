use super::{ambiguous, limit, unsupported, Result, MAX_TEXT_BYTES};
use serde_json::{json, Value};
use std::collections::HashMap;

pub(crate) fn insert(tags: &mut HashMap<String, String>, key: &str, value: String) -> Result<()> {
    if value.len() > MAX_TEXT_BYTES || value.contains('\0') {
        return Err(limit());
    }
    let key = key.to_ascii_lowercase();
    if matches!(
        key.as_str(),
        "track"
            | "tracknumber"
            | "disc"
            | "discnumber"
            | "disk"
            | "date"
            | "year"
            | "originalyear"
            | "creation_time"
    ) && value
        .chars()
        .any(|character| character.is_numeric() && !character.is_ascii_digit())
    {
        return Err(unsupported());
    }
    if tags.insert(key, value).is_some() {
        return Err(ambiguous());
    }
    Ok(())
}

fn first<'a>(tags: &'a HashMap<String, String>, aliases: &[&str]) -> Option<&'a str> {
    aliases
        .iter()
        .filter_map(|key| tags.get(*key))
        .map(|value| value.trim_matches(python_whitespace))
        .find(|value| !value.is_empty())
}
pub(super) fn leading_int(value: Option<&str>) -> Option<u32> {
    let digits: String = value?
        .trim_start_matches(python_whitespace)
        .chars()
        .take_while(char::is_ascii_digit)
        .collect();
    if digits.is_empty() {
        return None;
    }
    let significant = digits.trim_start_matches('0');
    if significant.is_empty() {
        Some(0)
    } else {
        significant.chars().take(4).collect::<String>().parse().ok()
    }
}
fn python_whitespace(character: char) -> bool {
    character.is_whitespace() || matches!(character, '\u{1c}'..='\u{1f}')
}
pub(super) fn year(value: Option<&str>) -> Option<u32> {
    let bytes = value?.as_bytes();
    bytes
        .windows(4)
        .find(|window| window.iter().all(u8::is_ascii_digit))
        .and_then(|window| std::str::from_utf8(window).ok()?.parse().ok())
}
pub(super) fn metadata(tags: &HashMap<String, String>, duration: f64) -> Value {
    json!({
        "title":first(tags,&["title"]), "artist":first(tags,&["artist","author","performer"]),
        "album":first(tags,&["album"]), "album_artist":first(tags,&["album_artist","albumartist","band"]),
        "track_number":leading_int(first(tags,&["track","tracknumber"])),
        "disc_number":leading_int(first(tags,&["disc","discnumber","disk"])),
        "year":year(first(tags,&["date","year","originalyear","creation_time"])),
        "genre":first(tags,&["genre"]), "duration_seconds":duration
    })
}
