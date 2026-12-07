use std::sync::mpsc::Sender;

const AF_NETLINK: i32 = 16;
const SOCK_DGRAM: i32 = 2;
const SOCK_CLOEXEC: i32 = 0o2000000;
const NETLINK_KOBJECT_UEVENT: i32 = 15;
const KERNEL_GROUP: u32 = 1;
const BUFFER_BYTES: usize = 8192;
const EINTR: i32 = 4;
const ENOBUFS: i32 = 105;

#[derive(Debug, PartialEq, Eq)]
pub enum Recovery {
    Retry,
    Reread,
    Stop,
}

pub fn recovery(errno: Option<i32>) -> Recovery {
    match errno {
        Some(EINTR) => Recovery::Retry,
        Some(ENOBUFS) => Recovery::Reread,
        _ => Recovery::Stop,
    }
}

#[repr(C)]
struct NetlinkAddress {
    family: u16,
    pad: u16,
    pid: u32,
    groups: u32,
}

extern "C" {
    fn socket(domain: i32, kind: i32, protocol: i32) -> i32;
    fn bind(socket: i32, address: *const NetlinkAddress, length: u32) -> i32;
    fn recv(socket: i32, buffer: *mut u8, length: usize, flags: i32) -> isize;
}

pub fn is_drm_event(message: &[u8]) -> bool {
    message
        .split(|&b| b == 0)
        .any(|field| field == b"SUBSYSTEM=drm")
}

pub fn start(sender: Sender<()>) -> Result<(), String> {
    // SAFETY: plain socket creation; the descriptor is owned by the event thread below for the life of the process.
    let fd = unsafe {
        socket(
            AF_NETLINK,
            SOCK_DGRAM | SOCK_CLOEXEC,
            NETLINK_KOBJECT_UEVENT,
        )
    };
    if fd < 0 {
        return Err("netlink socket unavailable".into());
    }
    let address = NetlinkAddress {
        family: AF_NETLINK as u16,
        pad: 0,
        pid: 0,
        groups: KERNEL_GROUP,
    };
    // SAFETY: address is a valid sockaddr_nl of the given length for this netlink socket.
    if unsafe { bind(fd, &address, std::mem::size_of::<NetlinkAddress>() as u32) } < 0 {
        return Err("netlink kernel events unavailable".into());
    }
    std::thread::Builder::new()
        .name("display-events".into())
        .spawn(move || {
            let mut buffer = [0u8; BUFFER_BYTES];
            loop {
                // SAFETY: buffer is writable for its whole length; recv writes at most that many bytes.
                let read = unsafe { recv(fd, buffer.as_mut_ptr(), buffer.len(), 0) };
                if read < 0 {
                    let error = std::io::Error::last_os_error();
                    match recovery(error.raw_os_error()) {
                        Recovery::Retry => continue,
                        Recovery::Reread if sender.send(()).is_ok() => continue,
                        Recovery::Reread => return,
                        Recovery::Stop => {
                            eprintln!("display events stopped, periodic reading only: {error}");
                            return;
                        }
                    }
                }
                if is_drm_event(&buffer[..read as usize]) && sender.send(()).is_err() {
                    return;
                }
            }
        })
        .map(|_| ())
        .map_err(|error| error.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_drm_kernel_events_count() {
        assert!(is_drm_event(
            b"change@/devices/pci0000:00/drm/card1\0ACTION=change\0SUBSYSTEM=drm\0HOTPLUG=1\0"
        ));
        assert!(!is_drm_event(
            b"add@/devices/usb1\0ACTION=add\0SUBSYSTEM=usb\0"
        ));
        assert!(!is_drm_event(b"SUBSYSTEM=drmish\0"));
    }

    #[test]
    fn lost_events_force_a_reading_and_only_a_real_failure_stops_the_thread() {
        assert_eq!(recovery(Some(EINTR)), Recovery::Retry);
        assert_eq!(recovery(Some(ENOBUFS)), Recovery::Reread);
        assert_eq!(recovery(Some(9)), Recovery::Stop);
        assert_eq!(recovery(None), Recovery::Stop);
    }
}
