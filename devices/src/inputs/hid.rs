use super::consumer;
use super::hat::Hat;
use super::{State, Support};

const DESKTOP_PAGE: u32 = 0x01;
const BUTTON_PAGE: u32 = 0x09;
const CONSUMER_PAGE: u32 = 0x0C;
const HAT_SWITCH: u32 = 0x39;
const BTN_SOUTH: u16 = 0x130;
const BUTTONS: u32 = 15;
const EIGHT_WAY: [(i32, i32); 8] = [
    (0, -1),
    (1, -1),
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
];
const FOUR_WAY: [(i32, i32); 4] = [(0, -1), (1, 0), (0, 1), (-1, 0)];

pub type Change = (Support, u16, State);

#[derive(Debug, Default)]
pub struct Device {
    hat: Hat,
    held: Vec<(Support, u16)>,
}

impl Device {
    pub fn value(&mut self, page: u32, usage: u32, value: i64, min: i64, max: i64) -> Vec<Change> {
        match (page, usage) {
            (CONSUMER_PAGE, usage) => {
                let code = u16::try_from(usage).ok().and_then(consumer::code);
                self.key(Support::Remote, code, value)
            }
            (BUTTON_PAGE, 1..=BUTTONS) => {
                let code = BTN_SOUTH + usage as u16 - 1;
                self.key(Support::Gamepad, Some(code), value)
            }
            (DESKTOP_PAGE, HAT_SWITCH) => {
                let (x, y) = direction(value, min, max);
                self.directions(x, y)
            }
            _ => Vec::new(),
        }
    }

    pub fn release(&mut self) -> Vec<Change> {
        let mut changes: Vec<Change> = self
            .held
            .drain(..)
            .map(|(support, code)| (support, code, State::Release))
            .collect();
        changes.extend(self.directions(0, 0));
        changes
    }

    fn key(&mut self, support: Support, code: Option<u16>, value: i64) -> Vec<Change> {
        let Some(code) = code else {
            return Vec::new();
        };
        let held = self.held.iter().position(|&known| known == (support, code));
        match (value != 0, held) {
            (true, None) => {
                self.held.push((support, code));
                vec![(support, code, State::Press)]
            }
            (false, Some(index)) => {
                self.held.remove(index);
                vec![(support, code, State::Release)]
            }
            _ => Vec::new(),
        }
    }

    fn directions(&mut self, x: i32, y: i32) -> Vec<Change> {
        let mut changes = self.hat.axis(true, x);
        changes.extend(self.hat.axis(false, y));
        changes
            .into_iter()
            .map(|(code, state)| (Support::Gamepad, code, state))
            .collect()
    }
}

fn direction(value: i64, min: i64, max: i64) -> (i32, i32) {
    let positions: &[(i32, i32)] = match max.checked_sub(min) {
        Some(7) => &EIGHT_WAY,
        Some(3) => &FOUR_WAY,
        _ => &[],
    };
    value
        .checked_sub(min)
        .and_then(|index| usize::try_from(index).ok())
        .and_then(|index| positions.get(index).copied())
        .unwrap_or((0, 0))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::inputs::hat::{BTN_DPAD_DOWN, BTN_DPAD_LEFT, BTN_DPAD_RIGHT, BTN_DPAD_UP};

    #[test]
    fn consumer_usages_are_remote_keys_pressed_once() {
        let mut device = Device::default();
        let press = vec![(Support::Remote, 164, State::Press)];
        assert_eq!(device.value(0x0C, 0xCD, 1, 0, 1), press);
        assert!(device.value(0x0C, 0xCD, 1, 0, 1).is_empty());
        let release = vec![(Support::Remote, 164, State::Release)];
        assert_eq!(device.value(0x0C, 0xCD, 0, 0, 1), release);
        assert!(device.value(0x0C, 0xCD, 0, 0, 1).is_empty());
        assert!(device.value(0x0C, 0x30, 1, 0, 1).is_empty());
        assert!(device.value(0x0C, 0x1_00CD, 1, 0, 1).is_empty());
    }

    #[test]
    fn buttons_follow_the_linux_generic_gamepad_order() {
        let mut device = Device::default();
        let south = vec![(Support::Gamepad, 0x130, State::Press)];
        assert_eq!(device.value(0x09, 1, 1, 0, 1), south);
        let thumb = vec![(Support::Gamepad, 0x13E, State::Press)];
        assert_eq!(device.value(0x09, 15, 1, 0, 1), thumb);
        assert!(device.value(0x09, 0, 1, 0, 1).is_empty());
        assert!(device.value(0x09, 16, 1, 0, 1).is_empty());
        assert!(device.value(0x07, 4, 1, 0, 1).is_empty());
        assert!(device.value(0x01, 0x30, 200, 0, 255).is_empty());
    }

    #[test]
    fn the_hat_switch_becomes_dpad_buttons() {
        let mut device = Device::default();
        let up = vec![(Support::Gamepad, BTN_DPAD_UP, State::Press)];
        assert_eq!(device.value(0x01, 0x39, 0, 0, 7), up);
        let up_right = vec![(Support::Gamepad, BTN_DPAD_RIGHT, State::Press)];
        assert_eq!(device.value(0x01, 0x39, 1, 0, 7), up_right);
        let neutral = vec![
            (Support::Gamepad, BTN_DPAD_RIGHT, State::Release),
            (Support::Gamepad, BTN_DPAD_UP, State::Release),
        ];
        assert_eq!(device.value(0x01, 0x39, 8, 0, 7), neutral);
        let left = vec![(Support::Gamepad, BTN_DPAD_LEFT, State::Press)];
        assert_eq!(device.value(0x01, 0x39, 4, 1, 4), left);
        let unknown_hat = vec![(Support::Gamepad, BTN_DPAD_LEFT, State::Release)];
        assert_eq!(device.value(0x01, 0x39, 2, 0, 2), unknown_hat);
    }

    #[test]
    fn a_removed_device_releases_everything_it_held() {
        let mut device = Device::default();
        device.value(0x0C, 0xE9, 1, 0, 1);
        device.value(0x01, 0x39, 4, 0, 7);
        let released = vec![
            (Support::Remote, 115, State::Release),
            (Support::Gamepad, BTN_DPAD_DOWN, State::Release),
        ];
        assert_eq!(device.release(), released);
        assert!(device.release().is_empty());
    }
}
