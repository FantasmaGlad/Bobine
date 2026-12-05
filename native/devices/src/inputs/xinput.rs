use super::State;

const LEFT_TRIGGER: u32 = 1 << 16;
const RIGHT_TRIGGER: u32 = 1 << 17;
const TRIGGER_THRESHOLD: u8 = 30;

const BUTTONS: [(u32, u16); 16] = [
    (0x0001, 0x220),
    (0x0002, 0x221),
    (0x0004, 0x222),
    (0x0008, 0x223),
    (0x0010, 0x13B),
    (0x0020, 0x13A),
    (0x0040, 0x13D),
    (0x0080, 0x13E),
    (0x0100, 0x136),
    (0x0200, 0x137),
    (0x1000, 0x130),
    (0x2000, 0x131),
    (0x4000, 0x134),
    (0x8000, 0x133),
    (LEFT_TRIGGER, 0x138),
    (RIGHT_TRIGGER, 0x139),
];

pub fn held(buttons: u16, left_trigger: u8, right_trigger: u8) -> u32 {
    let mut held = u32::from(buttons);
    if left_trigger > TRIGGER_THRESHOLD {
        held |= LEFT_TRIGGER;
    }
    if right_trigger > TRIGGER_THRESHOLD {
        held |= RIGHT_TRIGGER;
    }
    held
}

pub fn changes(previous: u32, current: u32) -> Vec<(u16, State)> {
    BUTTONS
        .iter()
        .filter(|&&(mask, _)| (previous ^ current) & mask != 0)
        .map(|&(mask, code)| {
            let state = if current & mask != 0 {
                State::Press
            } else {
                State::Release
            };
            (code, state)
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn face_buttons_use_the_linux_gamepad_codes() {
        assert_eq!(
            changes(0, held(0xF000, 0, 0)),
            vec![
                (0x130, State::Press),
                (0x131, State::Press),
                (0x134, State::Press),
                (0x133, State::Press)
            ]
        );
    }

    #[test]
    fn the_dpad_and_triggers_become_buttons() {
        let pressed = held(0x0001, 255, 10);
        assert_eq!(
            changes(0, pressed),
            vec![(0x220, State::Press), (0x138, State::Press)]
        );
        assert_eq!(
            changes(pressed, 0),
            vec![(0x220, State::Release), (0x138, State::Release)]
        );
    }

    #[test]
    fn an_unchanged_state_emits_nothing() {
        assert!(changes(held(0x1000, 0, 0), held(0x1000, 0, 0)).is_empty());
    }
}
