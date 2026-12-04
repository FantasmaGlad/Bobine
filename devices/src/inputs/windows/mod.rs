mod gamepads;
mod remotes;

use super::Input;
use std::sync::mpsc::Sender;

pub fn start(sender: Sender<Input>) {
    remotes::start(sender.clone());
    gamepads::start(sender);
}
