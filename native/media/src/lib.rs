mod aiff;
mod audio;
mod base64;
mod flac;
#[cfg(feature = "fuzzing")]
pub mod fuzzing;
mod image;
mod mp3;
mod mp4;
mod ogg;
mod video;
mod vorbis;
mod wav;

use serde::Deserialize;
use serde_json::{json, value::RawValue, Value};
use std::io::{self, BufRead, Write};

pub const REQUEST_BYTES: usize = 64 * 1024;
pub const RESPONSE_BYTES: usize = 8 * 1024 * 1024;
pub const COVER_BYTES: usize = 4 * 1024 * 1024;
const MAX_ID: u64 = (1_u64 << 53) - 1;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    jsonrpc: String,
    id: u64,
    method: String,
    #[serde(default = "empty_params")]
    params: Box<RawValue>,
}

fn empty_params() -> Box<RawValue> {
    RawValue::from_string("{}".to_owned()).expect("static JSON object")
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Empty {}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct AudioParams {
    path: String,
    profile: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct VideoParams {
    path: String,
}

#[derive(Debug)]
pub(crate) struct MediaError {
    reason: &'static str,
    message: &'static str,
}

impl MediaError {
    pub(crate) fn new(reason: &'static str, message: &'static str) -> Self {
        Self { reason, message }
    }
}

fn error(id: Value, code: i32, reason: &str, message: &str) -> Value {
    json!({"jsonrpc":"2.0","id":id,"error":{"code":code,"message":message,"data":{"reason":reason}}})
}

fn parse_request(raw: &[u8]) -> std::result::Result<Request, Value> {
    if raw.len() > REQUEST_BYTES {
        return Err(error(
            Value::Null,
            -32001,
            "limit_exceeded",
            "Request exceeds byte limit",
        ));
    }
    let request: Request = serde_json::from_slice(raw).map_err(|_| {
        let (code, reason, message) = if serde_json::from_slice::<Value>(raw).is_err() {
            (-32700, "parse_error", "Invalid JSON")
        } else {
            (-32600, "invalid_request", "Invalid request envelope")
        };
        error(Value::Null, code, reason, message)
    })?;
    if request.jsonrpc != "2.0" || request.id == 0 || request.id > MAX_ID {
        return Err(error(
            Value::Null,
            -32600,
            "invalid_request",
            "Invalid request envelope",
        ));
    }
    Ok(request)
}

fn hello(id: &Value, params: &str) -> std::result::Result<Value, Value> {
    if serde_json::from_str::<Empty>(params).is_err() {
        return Err(error(
            id.clone(),
            -32602,
            "invalid_params",
            "Invalid hello parameters",
        ));
    }
    Ok(json!({
        "protocol_version":1,
        "binary_version":env!("CARGO_PKG_VERSION"),
        "profiles":["radio-v1","course-duration-v1"],
        "formats":audio::FORMATS,
        "video_formats":video::FORMATS,
        "capabilities":{"probe_audio":true,"extract_cover":true,"probe_video":true,"experimental":true},
        "limits":{"request_bytes":REQUEST_BYTES,"response_bytes":RESPONSE_BYTES,"cover_bytes":COVER_BYTES}
    }))
}

fn audio_call(id: &Value, params: &str, cover_only: bool) -> std::result::Result<Value, Value> {
    let params: AudioParams = serde_json::from_str(params).map_err(|_| {
        error(
            id.clone(),
            -32602,
            "invalid_params",
            "Invalid audio parameters",
        )
    })?;
    if !matches!(params.profile.as_str(), "radio-v1" | "course-duration-v1") {
        return Err(error(
            id.clone(),
            -32602,
            "invalid_params",
            "Unknown audio profile",
        ));
    }
    audio::inspect(&params.path, &params.profile, cover_only)
        .map_err(|failure| error(id.clone(), -32001, failure.reason, failure.message))
}

fn video_call(id: &Value, params: &str) -> std::result::Result<Value, Value> {
    let params: VideoParams = serde_json::from_str(params).map_err(|_| {
        error(
            id.clone(),
            -32602,
            "invalid_params",
            "Invalid video parameters",
        )
    })?;
    video::inspect(&params.path)
        .map_err(|failure| error(id.clone(), -32001, failure.reason, failure.message))
}

pub fn dispatch(raw: &[u8]) -> Value {
    let request = match parse_request(raw) {
        Ok(request) => request,
        Err(response) => return response,
    };
    let id = json!(request.id);
    let params = request.params.get();
    let result = match request.method.as_str() {
        "hello" => hello(&id, params),
        "probe_audio" => audio_call(&id, params, false),
        "extract_cover" => audio_call(&id, params, true),
        "probe_video" => video_call(&id, params),
        _ => Err(error(
            id.clone(),
            -32601,
            "method_not_found",
            "Unknown method",
        )),
    };
    match result {
        Ok(result) => json!({"jsonrpc":"2.0","id":id,"result":result}),
        Err(response) => response,
    }
}

fn encode_response(line: &[u8], oversized: bool) -> io::Result<Vec<u8>> {
    let response = if oversized || line.len() > REQUEST_BYTES {
        error(
            Value::Null,
            -32001,
            "limit_exceeded",
            "Request exceeds byte limit",
        )
    } else {
        dispatch(line)
    };
    let encoded = serde_json::to_vec(&response)?;
    if encoded.len() <= RESPONSE_BYTES {
        return Ok(encoded);
    }
    Ok(serde_json::to_vec(&error(
        response["id"].clone(),
        -32001,
        "limit_exceeded",
        "Response exceeds byte limit",
    ))?)
}

pub fn serve<R: BufRead, W: Write>(mut reader: R, mut writer: W) -> io::Result<()> {
    while let Some((line, oversized)) = bobine_protocol::read_line(&mut reader, REQUEST_BYTES)? {
        writer.write_all(&encode_response(&line, oversized)?)?;
        writer.write_all(b"\n")?;
        writer.flush()?;
    }
    Ok(())
}

#[cfg(test)]
mod tests;
