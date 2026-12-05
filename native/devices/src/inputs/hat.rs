use super::State;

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
    pub fn axis(&mut self, horizontal: bool, value: i32) -> Vec<(u16, State)> {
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
