mod displays;
mod exec;
mod inputs;
mod parse;
mod platform;
mod protocol;
#[cfg(windows)]
mod win32;

use std::io::{BufRead, Write};

const TOO_LONG: &str =
    r#"{"jsonrpc":"2.0","id":null,"error":{"code":-32600,"message":"Requête trop longue"}}"#;
const NOT_TEXT: &str =
    r#"{"jsonrpc":"2.0","id":null,"error":{"code":-32700,"message":"Requête illisible"}}"#;

#[derive(Debug, PartialEq)]
enum Line {
    End,
    TooLong,
    NotText,
    Text(String),
}

fn next_line<R: BufRead>(reader: &mut R, max: usize) -> Line {
    match bobine_protocol::read_line(reader, max) {
        Ok(Some((bytes, oversized))) if oversized || bytes.len() > max => Line::TooLong,
        Ok(Some((bytes, _))) => String::from_utf8(bytes).map_or(Line::NotText, Line::Text),
        Ok(None) | Err(_) => Line::End,
    }
}

fn serve<R: BufRead, W: Write>(platform: &dyn protocol::Platform, mut reader: R, mut out: W) {
    loop {
        let reply = match next_line(&mut reader, protocol::MAX_LINE_BYTES) {
            Line::End => break,
            Line::TooLong => TOO_LONG.to_owned(),
            Line::NotText => NOT_TEXT.to_owned(),
            Line::Text(text) if text.trim().is_empty() => continue,
            Line::Text(text) => protocol::handle_line(platform, text.trim()),
        };
        if writeln!(out, "{reply}").is_err() || out.flush().is_err() {
            break;
        }
    }
}

fn main() {
    let arguments: Vec<String> = std::env::args().skip(1).collect();
    if arguments.first().map(String::as_str) == Some("displays") {
        let code = if arguments.get(1).map(String::as_str) == Some("--watch") {
            displays::follow()
        } else {
            displays::once()
        };
        std::process::exit(code);
    }
    if arguments.first().map(String::as_str) == Some("inputs") {
        std::process::exit(inputs::follow());
    }
    let platform = platform::current();
    serve(
        platform.as_ref(),
        std::io::stdin().lock(),
        std::io::stdout().lock(),
    );
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::{BufReader, Cursor};

    fn replies(input: Vec<u8>) -> Vec<String> {
        let platform = platform::current();
        let mut output = Vec::new();
        serve(
            platform.as_ref(),
            BufReader::with_capacity(64, Cursor::new(input)),
            &mut output,
        );
        String::from_utf8(output)
            .unwrap()
            .lines()
            .map(str::to_owned)
            .collect()
    }

    fn hello() -> Vec<u8> {
        br#"{"jsonrpc":"2.0","id":1,"method":"hello"}"#.to_vec()
    }

    #[test]
    fn long_line_is_refused_without_buffering_it_then_the_next_is_served() {
        let mut input = vec![b'x'; 1024 * 1024];
        input.push(b'\n');
        input.extend(hello());
        input.push(b'\n');
        let replies = replies(input);
        assert_eq!(replies.len(), 2);
        assert_eq!(replies[0], TOO_LONG);
        assert!(replies[1].contains("\"protocol_version\":1"));
    }

    #[test]
    fn request_at_the_limit_is_served_and_one_byte_more_is_refused() {
        for (size, refused) in [
            (protocol::MAX_LINE_BYTES, false),
            (protocol::MAX_LINE_BYTES + 1, true),
        ] {
            for ending in [b"\n".as_slice(), b"\r\n".as_slice()] {
                let mut input = hello();
                input.resize(size, b' ');
                input.extend_from_slice(ending);
                let replies = replies(input);
                assert_eq!(replies.len(), 1);
                assert_eq!(replies[0] == TOO_LONG, refused, "{size} {ending:?}");
            }
        }
    }

    #[test]
    fn blank_lines_are_skipped() {
        let mut input = b"\n  \r\n".to_vec();
        input.extend(hello());
        assert_eq!(replies(input).len(), 1);
    }

    #[test]
    fn invalid_utf8_is_refused_then_the_next_request_is_served() {
        let mut input = vec![0xff, b'\n'];
        input.extend(hello());
        input.push(b'\n');
        let replies = replies(input);
        assert_eq!(replies.len(), 2);
        assert_eq!(replies[0], NOT_TEXT);
        assert!(replies[1].contains("\"protocol_version\":1"));
    }
}
