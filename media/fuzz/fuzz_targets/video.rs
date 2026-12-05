#![no_main]

use bobine_media::fuzzing::video;
use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    video(data);
});
