mod gamepads;
mod remotes;

use super::Report;
use std::sync::mpsc::Sender;

pub fn start(sender: Sender<Report>) {
    remotes::start(sender.clone());
    gamepads::start(sender);
}
