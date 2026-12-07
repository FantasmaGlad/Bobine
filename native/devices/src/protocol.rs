use serde::Serialize;
use serde_json::{json, Map, Value};

pub const PROTOCOL_VERSION: u64 = 1;
pub const MAX_LINE_BYTES: usize = 64 * 1024;

pub const ERR_PARSE: i64 = -32700;
pub const ERR_INVALID_REQUEST: i64 = -32600;
pub const ERR_METHOD_NOT_FOUND: i64 = -32601;
pub const ERR_INVALID_PARAMS: i64 = -32602;
pub const ERR_APPLICATION: i64 = -32000;

pub const METHODS: &[&str] = &[
    "hello",
    "audio.list",
    "audio.set_default",
    "audio.set_volume",
    "bluetooth.status",
    "bluetooth.set_power",
    "bluetooth.scan",
    "bluetooth.pair",
    "bluetooth.connect",
    "bluetooth.disconnect",
    "bluetooth.forget",
];

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct RpcError {
    pub code: i64,
    pub message: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub data: Option<Value>,
}

impl RpcError {
    pub fn app(code: &str, message: impl Into<String>) -> Self {
        RpcError {
            code: ERR_APPLICATION,
            message: message.into(),
            data: Some(json!({ "code": code })),
        }
    }
    pub fn app_with_detail(code: &str, message: impl Into<String>, detail: &str) -> Self {
        RpcError {
            code: ERR_APPLICATION,
            message: message.into(),
            data: Some(json!({ "code": code, "detail": detail })),
        }
    }
    pub fn unsupported(message: impl Into<String>) -> Self {
        Self::app("unsupported", message)
    }
    pub fn invalid_params(message: impl Into<String>) -> Self {
        RpcError {
            code: ERR_INVALID_PARAMS,
            message: message.into(),
            data: None,
        }
    }
}

pub type RpcResult = Result<Value, RpcError>;

pub trait Platform {
    fn name(&self) -> &'static str;
    fn capabilities(&self) -> Value;
    fn call(&self, method: &str, params: &Map<String, Value>) -> RpcResult;
}

pub fn handle_line(platform: &dyn Platform, line: &str) -> String {
    let response = match serde_json::from_str::<Value>(line) {
        Err(_) => error_response(
            Value::Null,
            RpcError {
                code: ERR_PARSE,
                message: "JSON invalide".into(),
                data: None,
            },
        ),
        Ok(value) => handle_value(platform, value),
    };
    response.to_string()
}

fn invalid_request(message: &str) -> RpcError {
    RpcError {
        code: ERR_INVALID_REQUEST,
        message: message.into(),
        data: None,
    }
}

fn handle_value(platform: &dyn Platform, value: Value) -> Value {
    let Some(obj) = value.as_object() else {
        return error_response(Value::Null, invalid_request("Requête invalide"));
    };
    let id = obj.get("id").cloned().unwrap_or(Value::Null);
    if !(id.is_null() || id.is_u64() || id.is_i64() || id.is_string()) {
        return error_response(Value::Null, invalid_request("Identifiant invalide"));
    }
    match dispatch(platform, obj) {
        Ok(value) => json!({ "jsonrpc": "2.0", "id": id, "result": value }),
        Err(err) => error_response(id, err),
    }
}

fn request_method(obj: &Map<String, Value>) -> Result<&str, RpcError> {
    if obj.get("jsonrpc").and_then(Value::as_str) != Some("2.0") {
        return Err(invalid_request("jsonrpc doit valoir 2.0"));
    }
    let method = obj
        .get("method")
        .and_then(Value::as_str)
        .ok_or_else(|| invalid_request("Méthode manquante"))?;
    if !METHODS.contains(&method) {
        return Err(RpcError {
            code: ERR_METHOD_NOT_FOUND,
            message: format!("Méthode introuvable : {method}"),
            data: None,
        });
    }
    Ok(method)
}

fn dispatch(platform: &dyn Platform, obj: &Map<String, Value>) -> RpcResult {
    let method = request_method(obj)?;
    let empty = Map::new();
    let params = match obj.get("params") {
        None | Some(Value::Null) => &empty,
        Some(Value::Object(map)) => map,
        Some(_) => return Err(RpcError::invalid_params("params doit être un objet")),
    };
    validate_params(method, params)?;
    if method == "hello" {
        return Ok(json!({
            "protocol_version": PROTOCOL_VERSION,
            "version": env!("CARGO_PKG_VERSION"),
            "platform": platform.name(),
            "capabilities": platform.capabilities(),
        }));
    }
    platform.call(method, params)
}

fn error_response(id: Value, err: RpcError) -> Value {
    json!({ "jsonrpc": "2.0", "id": id, "error": err })
}

fn get_str<'a>(params: &'a Map<String, Value>, key: &str) -> Result<&'a str, RpcError> {
    params
        .get(key)
        .and_then(Value::as_str)
        .ok_or_else(|| RpcError::invalid_params(format!("paramètre texte manquant : {key}")))
}

fn get_bool(params: &Map<String, Value>, key: &str) -> Result<bool, RpcError> {
    params
        .get(key)
        .and_then(Value::as_bool)
        .ok_or_else(|| RpcError::invalid_params(format!("paramètre booléen manquant : {key}")))
}

pub fn is_safe_text(text: &str, max_bytes: usize) -> bool {
    !text.is_empty() && text.len() <= max_bytes && !text.chars().any(|c| c.is_control())
}

pub fn is_valid_mac(text: &str) -> bool {
    let parts: Vec<&str> = text.split(':').collect();
    parts.len() == 6
        && parts
            .iter()
            .all(|p| p.len() == 2 && p.chars().all(|c| c.is_ascii_hexdigit()))
}

fn validate_volume(params: &Map<String, Value>) -> Result<(), RpcError> {
    check_text(params, "id", 256)?;
    if let Some(v) = params.get("volume").filter(|v| !v.is_null()) {
        let n = v
            .as_f64()
            .ok_or_else(|| RpcError::invalid_params("volume doit être un nombre"))?;
        if !(0.0..=1.5).contains(&n) {
            return Err(RpcError::invalid_params("volume hors de [0, 1,5]"));
        }
    }
    if let Some(m) = params.get("muted") {
        if !m.is_null() && !m.is_boolean() {
            return Err(RpcError::invalid_params("muted doit être un booléen"));
        }
    }
    Ok(())
}

fn validate_params(method: &str, params: &Map<String, Value>) -> Result<(), RpcError> {
    match method {
        "audio.set_default" => check_text(params, "id", 256),
        "audio.set_volume" => validate_volume(params),
        "bluetooth.set_power" | "bluetooth.scan" => get_bool(params, "on").map(|_| ()),
        "bluetooth.pair" | "bluetooth.connect" | "bluetooth.disconnect" | "bluetooth.forget" => {
            if is_valid_mac(get_str(params, "address")?) {
                Ok(())
            } else {
                Err(RpcError::invalid_params("adresse Bluetooth invalide"))
            }
        }
        _ => Ok(()),
    }
}

fn check_text(params: &Map<String, Value>, key: &str, max: usize) -> Result<(), RpcError> {
    let text = get_str(params, key)?;
    if is_safe_text(text, max) {
        Ok(())
    } else {
        Err(RpcError::invalid_params(format!("{key} invalide")))
    }
}

pub fn capabilities_all(supported: bool, reason: &str) -> Value {
    let keys = [
        "audio_list",
        "audio_set_default",
        "audio_set_volume",
        "bluetooth_status",
        "bluetooth_power",
        "bluetooth_scan",
        "bluetooth_pair",
        "bluetooth_connect",
        "bluetooth_forget",
    ];
    let mut map = Map::new();
    for key in keys {
        let mut entry = Map::new();
        entry.insert("supported".into(), Value::Bool(supported));
        if !supported {
            entry.insert("reason".into(), Value::String(reason.to_string()));
        }
        map.insert(key.into(), Value::Object(entry));
    }
    Value::Object(map)
}

#[cfg(test)]
mod tests;
