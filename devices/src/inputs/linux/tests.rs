use super::*;
use crate::inputs::event::raw;
use crate::inputs::State;
use std::sync::mpsc::channel;
use std::time::Duration;

fn device(sys: &Path, name: &str, label: &str, ev: &str, keys: &str) {
    let base = sys.join(name).join("device");
    std::fs::create_dir_all(base.join("capabilities")).unwrap();
    std::fs::write(base.join("capabilities/ev"), ev).unwrap();
    std::fs::write(base.join("capabilities/key"), keys).unwrap();
    std::fs::write(base.join("name"), format!("{label}\n")).unwrap();
}

fn workspace(tag: &str) -> PathBuf {
    let root = std::env::temp_dir().join(format!("bobine-inputs-{tag}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&root);
    std::fs::create_dir_all(root.join("dev")).unwrap();
    root
}

#[test]
fn remotes_and_gamepads_are_read_and_keyboards_never_opened() {
    let root = workspace("scan");
    let (sys, dev) = (root.join("sys"), root.join("dev"));
    device(
        &sys,
        "event5",
        "Remote",
        "13",
        "0 0 100000000 0 0 3800000000 0 0",
    );
    device(&sys, "event2", "Keyboard", "120013", "fffffffffffffffe");
    let mut events = raw(1, 164, 1).to_vec();
    events.extend_from_slice(&raw(0, 0, 0));
    events.extend_from_slice(&raw(1, 164, 0));
    std::fs::write(dev.join("event5"), events).unwrap();
    std::fs::write(dev.join("event2"), raw(1, 30, 1)).unwrap();
    let (sender, receiver) = channel();
    let open = Open::default();
    scan(&sys, &dev, &open, &sender);
    let first = receiver.recv_timeout(Duration::from_secs(2)).unwrap();
    let second = receiver.recv_timeout(Duration::from_secs(2)).unwrap();
    assert_eq!(
        (
            first.support,
            first.device.as_str(),
            first.code,
            first.state
        ),
        (Support::Remote, "Remote", 164, State::Press)
    );
    assert_eq!((second.code, second.state), (164, State::Release));
    assert!(receiver.recv_timeout(Duration::from_millis(200)).is_err());
    let _ = std::fs::remove_dir_all(root);
}

#[test]
fn an_unreadable_node_is_skipped_until_a_later_scan() {
    let root = workspace("missing");
    let (sys, dev) = (root.join("sys"), root.join("dev"));
    device(&sys, "event7", "Pad", "1b", "7fdb000000000000 0 0 0 0");
    let (sender, receiver) = channel();
    let open = Open::default();
    scan(&sys, &dev, &open, &sender);
    assert!(open.lock().unwrap().is_empty());
    std::fs::write(dev.join("event7"), raw(1, 0x130, 1)).unwrap();
    scan(&sys, &dev, &open, &sender);
    let input = receiver.recv_timeout(Duration::from_secs(2)).unwrap();
    assert_eq!((input.support, input.code), (Support::Gamepad, 0x130));
    let _ = std::fs::remove_dir_all(root);
}
