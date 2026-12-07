use crate::inputs::xinput::{changes, held};
use crate::inputs::{Input, Report, Support};
use std::sync::mpsc::Sender;
use std::time::{Duration, Instant};
use windows_sys::Win32::Foundation::ERROR_SUCCESS;
use windows_sys::Win32::UI::Input::XboxController::{XInputGetState, XINPUT_STATE};

const SLOTS: usize = 4;
const POLL: Duration = Duration::from_millis(16);
const RESCAN: Duration = Duration::from_secs(2);

#[derive(Clone, Copy)]
struct Slot {
    connected: bool,
    held: u32,
    next_probe: Instant,
}

pub fn start(sender: Sender<Report>) {
    let spawned = std::thread::Builder::new()
        .name("xinput".into())
        .spawn(move || poll(&sender));
    if let Err(error) = spawned {
        eprintln!("gamepad reading unavailable: {error}");
    }
}

fn poll(sender: &Sender<Report>) {
    let now = Instant::now();
    let mut slots = [Slot {
        connected: false,
        held: 0,
        next_probe: now,
    }; SLOTS];
    loop {
        let now = Instant::now();
        for (index, slot) in slots.iter_mut().enumerate() {
            if !slot.connected && now < slot.next_probe {
                continue;
            }
            let current = read(index);
            slot.connected = current.is_some();
            if !slot.connected {
                slot.next_probe = now + RESCAN;
            }
            let current = current.unwrap_or(0);
            for (code, state) in changes(slot.held, current) {
                let input = Input {
                    support: Support::Gamepad,
                    device: format!("XInput {index}"),
                    code,
                    state,
                };
                if sender.send(Ok(input)).is_err() {
                    return;
                }
            }
            slot.held = current;
        }
        std::thread::sleep(POLL);
    }
}

fn read(index: usize) -> Option<u32> {
    let mut state = XINPUT_STATE::default();
    // SAFETY: index is below XUSER_MAX_COUNT and state is a writable XINPUT_STATE.
    let status = unsafe { XInputGetState(index as u32, &mut state) };
    (status == ERROR_SUCCESS).then(|| {
        let pad = state.Gamepad;
        held(pad.wButtons, pad.bLeftTrigger, pad.bRightTrigger)
    })
}
