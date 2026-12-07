use super::*;
use std::io::{BufReader, Cursor};

fn call(method: &str, params: Value) -> Value {
    dispatch(
        json!({"jsonrpc":"2.0","id":7,"method":method,"params":params})
            .to_string()
            .as_bytes(),
    )
}

#[test]
fn hello_and_unknown_method() {
    let hello = call("hello", json!({}));
    assert_eq!(hello["id"], 7);
    assert_eq!(hello["result"]["protocol_version"], 1);
    assert_eq!(hello["result"]["capabilities"]["experimental"], true);
    assert_eq!(hello["result"]["limits"]["cover_bytes"], COVER_BYTES);
    assert_eq!(call("missing", json!({}))["error"]["code"], -32601);
    assert_eq!(
        call("hello", json!({"extra":true}))["error"]["code"],
        -32602
    );
    assert_eq!(call("hello", Value::Null)["error"]["code"], -32602);
}

#[test]
fn strict_envelopes_and_params() {
    for raw in [
        "{}",
        "[]",
        "null",
        r#"{"jsonrpc":"2.0","id":0,"method":"hello"}"#,
        r#"{"jsonrpc":"2.0","id":true,"method":"hello"}"#,
        r#"{"jsonrpc":"2.0","id":1,"id":2,"method":"hello"}"#,
        r#"{"jsonrpc":"2.0","id":9007199254740992,"method":"hello"}"#,
        r#"{"jsonrpc":"2.0","id":1.0,"method":"hello"}"#,
    ] {
        assert_eq!(dispatch(raw.as_bytes())["error"]["code"], -32600, "{raw}");
    }
    assert_eq!(dispatch(b"{")["error"]["code"], -32700);
    assert_eq!(
        call("probe_audio", json!({"path":"/x","profile":"unknown"}))["error"]["code"],
        -32602
    );
    assert_eq!(dispatch(br#"{"jsonrpc":"2.0","id":1,"method":"probe_audio","params":{"path":"/x","path":"/y","profile":"radio-v1"}}"#)["error"]["code"], -32602);
}

#[test]
fn bounded_line_reader_recovers_after_oversize_and_handles_eof() {
    let mut input = vec![b' '; REQUEST_BYTES * 3];
    input.extend_from_slice(b"\n{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"hello\",\"params\":{}}");
    let mut output = Vec::new();
    serve(BufReader::with_capacity(7, Cursor::new(input)), &mut output).unwrap();
    let replies: Vec<Value> = output
        .split(|&b| b == b'\n')
        .filter(|line| !line.is_empty())
        .map(|line| serde_json::from_slice(line).unwrap())
        .collect();
    assert_eq!(replies.len(), 2);
    assert_eq!(replies[0]["error"]["data"]["reason"], "limit_exceeded");
    assert_eq!(replies[1]["result"]["protocol_version"], 1);
    let mut empty = Vec::new();
    serve(Cursor::new([]), &mut empty).unwrap();
    assert!(empty.is_empty());
}

#[test]
fn exact_boundary_and_crlf() {
    let request = br#"{"jsonrpc":"2.0","id":1,"method":"hello"}"#;
    for ending in [b"\n".as_slice(), b"\r\n".as_slice()] {
        let mut input = request.to_vec();
        input.resize(REQUEST_BYTES, b' ');
        input.extend_from_slice(ending);
        let mut output = Vec::new();
        serve(BufReader::with_capacity(5, Cursor::new(input)), &mut output).unwrap();
        assert_eq!(
            serde_json::from_slice::<Value>(&output).unwrap()["result"]["protocol_version"],
            1
        );
    }
    let mut input = request.to_vec();
    input.resize(REQUEST_BYTES + 1, b' ');
    let mut output = Vec::new();
    serve(Cursor::new(input), &mut output).unwrap();
    assert_eq!(
        serde_json::from_slice::<Value>(&output).unwrap()["error"]["data"]["reason"],
        "limit_exceeded"
    );
}
