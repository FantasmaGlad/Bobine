use super::State;

pub const EVENT_BYTES: usize = if cfg!(target_pointer_width = "64") {
    24
} else {
    16
};
const HEADER: usize = EVENT_BYTES - 8;
const EV_KEY: u16 = 1;
const EV_ABS: u16 = 3;
const ABS_HAT0X: u16 = 0x10;
const ABS_HAT0Y: u16 = 0x11;
const KEY_MAX: u16 = 0x2ff;
pub const BTN_DPAD_UP: u16 = 0x220;
pub const BTN_DPAD_DOWN: u16 = 0x221;
pub const BTN_DPAD_LEFT: u16 = 0x222;
pub const BTN_DPAD_RIGHT: u16 = 0x223;

#[derive(Debug, Default)]
pub struct Hat {
    x: i32,
    y: i32,
}

impl Hat {
    fn axis(&mut self, horizontal: bool, value: i32) -> Vec<(u16, State)> {
        let (previous, negative, positive) = if horizontal {
            (&mut self.x, BTN_DPAD_LEFT, BTN_DPAD_RIGHT)
        } else {
            (&mut self.y, BTN_DPAD_UP, BTN_DPAD_DOWN)
        };
        let value = value.signum();
        if *previous == value {
            return Vec::new();
        }
        let button = |direction: i32| if direction < 0 { negative } else { positive };
        let mut changes = Vec::new();
        if *previous != 0 {
            changes.push((button(*previous), State::Release));
        }
        if value != 0 {
            changes.push((button(value), State::Press));
        }
        *previous = value;
        changes
    }
}

fn key_state(value: i32) -> Option<State> {
    match value {
        0 => Some(State::Release),
        1 => Some(State::Press),
        2 => Some(State::Repeat),
        _ => None,
    }
}

pub fn decode(raw: &[u8; EVENT_BYTES], hat: &mut Hat) -> Vec<(u16, State)> {
    let kind = u16::from_ne_bytes([raw[HEADER], raw[HEADER + 1]]);
    let code = u16::from_ne_bytes([raw[HEADER + 2], raw[HEADER + 3]]);
    let value = i32::from_ne_bytes([
        raw[HEADER + 4],
        raw[HEADER + 5],
        raw[HEADER + 6],
        raw[HEADER + 7],
    ]);
    match (kind, code) {
        (EV_KEY, code) if code <= KEY_MAX => key_state(value)
            .map(|state| vec![(code, state)])
            .unwrap_or_default(),
        (EV_ABS, ABS_HAT0X) => hat.axis(true, value),
        (EV_ABS, ABS_HAT0Y) => hat.axis(false, value),
        _ => Vec::new(),
    }
}

#[cfg(test)]
pub fn raw(kind: u16, code: u16, value: i32) -> [u8; EVENT_BYTES] {
    let mut bytes = [0u8; EVENT_BYTES];
    bytes[HEADER..HEADER + 2].copy_from_slice(&kind.to_ne_bytes());
    bytes[HEADER + 2..HEADER + 4].copy_from_slice(&code.to_ne_bytes());
    bytes[HEADER + 4..].copy_from_slice(&value.to_ne_bytes());
    bytes
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn key_presses_releases_and_repeats_are_kept() {
        let mut hat = Hat::default();
        assert_eq!(decode(&raw(1, 164, 1), &mut hat), vec![(164, State::Press)]);
        assert_eq!(
            decode(&raw(1, 164, 2), &mut hat),
            vec![(164, State::Repeat)]
        );
        assert_eq!(
            decode(&raw(1, 164, 0), &mut hat),
            vec![(164, State::Release)]
        );
    }

    #[test]
    fn other_events_and_out_of_range_codes_are_dropped() {
        let mut hat = Hat::default();
        assert!(decode(&raw(0, 0, 0), &mut hat).is_empty());
        assert!(decode(&raw(4, 4, 589825), &mut hat).is_empty());
        assert!(decode(&raw(3, 0, 32767), &mut hat).is_empty());
        assert!(decode(&raw(1, 0x300, 1), &mut hat).is_empty());
        assert!(decode(&raw(1, 164, 7), &mut hat).is_empty());
    }

    #[test]
    fn the_hat_becomes_dpad_buttons() {
        let mut hat = Hat::default();
        assert_eq!(
            decode(&raw(3, 0x11, -1), &mut hat),
            vec![(BTN_DPAD_UP, State::Press)]
        );
        assert!(decode(&raw(3, 0x11, -1), &mut hat).is_empty());
        assert_eq!(
            decode(&raw(3, 0x11, 1), &mut hat),
            vec![(BTN_DPAD_UP, State::Release), (BTN_DPAD_DOWN, State::Press)]
        );
        assert_eq!(
            decode(&raw(3, 0x11, 0), &mut hat),
            vec![(BTN_DPAD_DOWN, State::Release)]
        );
        assert_eq!(
            decode(&raw(3, 0x10, 1), &mut hat),
            vec![(BTN_DPAD_RIGHT, State::Press)]
        );
        assert_eq!(
            decode(&raw(3, 0x10, -1), &mut hat)[1],
            (BTN_DPAD_LEFT, State::Press)
        );
    }
}
