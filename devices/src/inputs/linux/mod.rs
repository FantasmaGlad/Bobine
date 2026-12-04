use super::capabilities::{bitmap, classify};
use super::event::{decode, Hat, EVENT_BYTES};
use super::{line, Input, Support};
use std::collections::HashSet;
use std::fs::File;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::mpsc::{channel, Sender};
use std::sync::{Arc, Mutex};
use std::time::Duration;

const RESCAN: Duration = Duration::from_secs(2);
const SYSFS_BYTES: u64 = 4096;

type Open = Arc<Mutex<HashSet<PathBuf>>>;

pub fn follow() -> i32 {
    let (sender, receiver) = channel();
    let open = Open::default();
    std::thread::spawn(move || loop {
        scan(
            Path::new("/sys/class/input"),
            Path::new("/dev/input"),
            &open,
            &sender,
        );
        std::thread::sleep(RESCAN);
    });
    crate::displays::exit_with_parent();
    let mut out = std::io::stdout();
    for input in receiver {
        if writeln!(out, "{}", line(&input))
            .and_then(|()| out.flush())
            .is_err()
        {
            break;
        }
    }
    0
}

fn sysfs_text(path: &Path) -> Option<String> {
    let mut text = String::new();
    File::open(path)
        .ok()?
        .take(SYSFS_BYTES)
        .read_to_string(&mut text)
        .ok()?;
    Some(text.trim().to_string())
}

fn support(device: &Path) -> Option<Support> {
    let ev = sysfs_text(&device.join("capabilities/ev"))?;
    let keys = sysfs_text(&device.join("capabilities/key"))?;
    classify(&bitmap(&ev), &bitmap(&keys))
}

pub fn scan(sys: &Path, dev: &Path, open: &Open, sender: &Sender<Input>) {
    let Ok(entries) = std::fs::read_dir(sys) else {
        return;
    };
    for entry in entries.flatten() {
        let name = entry.file_name();
        let Some(name) = name.to_str().filter(|name| name.starts_with("event")) else {
            continue;
        };
        let node = dev.join(name);
        if open.lock().map_or(true, |set| set.contains(&node)) {
            continue;
        }
        let device = entry.path().join("device");
        let Some(kind) = support(&device) else {
            continue;
        };
        let Ok(file) = File::open(&node) else {
            continue;
        };
        let label = sysfs_text(&device.join("name")).unwrap_or_default();
        if let Ok(mut set) = open.lock() {
            set.insert(node.clone());
        }
        let (open, sender) = (Arc::clone(open), sender.clone());
        std::thread::spawn(move || {
            read(file, kind, &label, &sender);
            if let Ok(mut set) = open.lock() {
                set.remove(&node);
            }
        });
    }
}

fn read(mut file: File, support: Support, device: &str, sender: &Sender<Input>) {
    let mut raw = [0u8; EVENT_BYTES];
    let mut hat = Hat::default();
    while file.read_exact(&mut raw).is_ok() {
        for (code, state) in decode(&raw, &mut hat) {
            let input = Input {
                support,
                device: device.to_string(),
                code,
                state,
            };
            if sender.send(input).is_err() {
                return;
            }
        }
    }
}

#[cfg(test)]
mod tests;
