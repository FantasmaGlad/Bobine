use super::*;

struct Fake;
impl Platform for Fake {
    fn name(&self) -> &'static str {
        "fake"
    }
    fn capabilities(&self) -> Value {
        capabilities_all(true, "")
    }
    fn call(&self, method: &str, params: &Map<String, Value>) -> RpcResult {
        match method {
            "audio.list" => Ok(json!({"supported": true, "devices": [], "default_id": null})),
            "bluetooth.pair" => Ok(json!({"address": params["address"]})),
            _ => Err(RpcError::unsupported("non géré")),
        }
    }
}

fn call(line: &str) -> Value {
    serde_json::from_str(&handle_line(&Fake, line)).unwrap()
}

#[test]
fn hello_announces_the_protocol_version_and_capabilities() {
    let r = call(r#"{"jsonrpc":"2.0","id":1,"method":"hello"}"#);
    assert_eq!(r["id"], 1);
    assert_eq!(r["result"]["protocol_version"], PROTOCOL_VERSION);
    assert_eq!(r["result"]["platform"], "fake");
    assert_eq!(
        r["result"]["capabilities"]["bluetooth_connect"]["supported"],
        true
    );
}

#[test]
fn unknown_methods_never_reach_the_platform() {
    for method in ["system.exec", "shell", "wifi.connect", "../hello", ""] {
        let r = call(&format!(
            r#"{{"jsonrpc":"2.0","id":2,"method":"{method}"}}"#
        ));
        assert_eq!(r["error"]["code"], ERR_METHOD_NOT_FOUND, "méthode {method}");
    }
}

#[test]
fn malformed_requests_get_structured_errors() {
    assert_eq!(call("pas du json")["error"]["code"], ERR_PARSE);
    assert_eq!(call("[1,2]")["error"]["code"], ERR_INVALID_REQUEST);
    assert_eq!(
        call(r#"{"jsonrpc":"1.0","id":1,"method":"hello"}"#)["error"]["code"],
        ERR_INVALID_REQUEST
    );
    assert_eq!(
        call(r#"{"jsonrpc":"2.0","id":{"a":1},"method":"hello"}"#)["error"]["code"],
        ERR_INVALID_REQUEST
    );
    assert_eq!(
        call(r#"{"jsonrpc":"2.0","id":1,"method":"hello","params":[1]}"#)["error"]["code"],
        ERR_INVALID_PARAMS
    );
}

#[test]
fn params_are_validated_before_the_platform() {
    let bad = [
        r#"{"jsonrpc":"2.0","id":1,"method":"audio.set_default","params":{}}"#,
        r#"{"jsonrpc":"2.0","id":1,"method":"audio.set_default","params":{"id":"a\nb"}}"#,
        r#"{"jsonrpc":"2.0","id":1,"method":"bluetooth.pair","params":{"address":"nop"}}"#,
        r#"{"jsonrpc":"2.0","id":1,"method":"bluetooth.pair","params":{"address":"AA:BB:CC:DD:EE:GG"}}"#,
        r#"{"jsonrpc":"2.0","id":1,"method":"audio.set_volume","params":{"id":"x","volume":9}}"#,
        r#"{"jsonrpc":"2.0","id":1,"method":"bluetooth.set_power","params":{"on":"oui"}}"#,
    ];
    for line in bad {
        assert_eq!(call(line)["error"]["code"], ERR_INVALID_PARAMS, "{line}");
    }
    let ok = call(
        r#"{"jsonrpc":"2.0","id":"abc","method":"bluetooth.pair","params":{"address":"AA:BB:CC:DD:EE:FF"}}"#,
    );
    assert_eq!(ok["id"], "abc");
    assert_eq!(ok["result"]["address"], "AA:BB:CC:DD:EE:FF");
}

#[test]
fn application_errors_carry_a_stable_code() {
    let r = call(r#"{"jsonrpc":"2.0","id":7,"method":"audio.set_default","params":{"id":"x"}}"#);
    assert_eq!(r["error"]["code"], ERR_APPLICATION);
    assert_eq!(r["error"]["data"]["code"], "unsupported");
}

#[test]
fn helpers() {
    assert!(
        is_valid_mac("aa:BB:00:11:22:ff")
            && !is_valid_mac("aa:bb:00:11:22")
            && !is_valid_mac("aabbccddeeff")
    );
    assert!(is_safe_text("Café", 64) && !is_safe_text("", 64) && !is_safe_text("a\u{7}b", 64));
    assert!(!is_safe_text(&"x".repeat(65), 64));
}
