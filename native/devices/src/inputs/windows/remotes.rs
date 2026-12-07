use crate::inputs::consumer::{changes, codes, reports};
use crate::inputs::{Input, Report, Support};
use std::cell::RefCell;
use std::collections::hash_map::Entry;
use std::collections::HashMap;
use std::mem::size_of;
use std::sync::mpsc::Sender;
use windows_sys::Win32::Devices::HumanInterfaceDevice::{
    HidP_GetUsages, HidP_Input, HidP_MaxUsageListLength, HIDP_STATUS_SUCCESS, PHIDP_PREPARSED_DATA,
};
use windows_sys::Win32::Foundation::{HANDLE, HWND, LPARAM, LRESULT, WPARAM};
use windows_sys::Win32::UI::Input::{
    GetRawInputData, GetRawInputDeviceInfoW, RegisterRawInputDevices, HRAWINPUT, RAWINPUTDEVICE,
    RAWINPUTHEADER, RIDEV_DEVNOTIFY, RIDEV_INPUTSINK, RIDI_DEVICEINFO, RIDI_PREPARSEDDATA,
    RID_DEVICE_INFO, RID_INPUT, RIM_TYPEHID,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    DefWindowProcW, PostQuitMessage, GIDC_REMOVAL, HWND_MESSAGE, WM_INPUT, WM_INPUT_DEVICE_CHANGE,
};

const CONSUMER_PAGE: u16 = 0x0C;
const CONSUMER_CONTROL: u16 = 0x01;
const MAX_PACKET: u32 = 4096;
const MAX_PREPARSED: u32 = 64 * 1024;
const MAX_USAGES: u32 = 64;

struct Device {
    label: String,
    preparsed: Vec<u64>,
    capacity: u32,
    held: Vec<u16>,
}

thread_local! {
    static SENDER: RefCell<Option<Sender<Report>>> = const { RefCell::new(None) };
    static DEVICES: RefCell<HashMap<usize, Device>> = RefCell::new(HashMap::new());
}

pub fn start(sender: Sender<Report>) {
    let spawned = std::thread::Builder::new()
        .name("raw-input".into())
        .spawn(move || listen(sender));
    if let Err(error) = spawned {
        eprintln!("remote control reading unavailable: {error}");
    }
}

fn listen(sender: Sender<Report>) {
    SENDER.with(|slot| *slot.borrow_mut() = Some(sender));
    let Some(window) = crate::win32::hidden_window("BobineInputs", Some(procedure), HWND_MESSAGE)
    else {
        eprintln!("remote control reading unavailable: no message window");
        return;
    };
    let device = RAWINPUTDEVICE {
        usUsagePage: CONSUMER_PAGE,
        usUsage: CONSUMER_CONTROL,
        dwFlags: RIDEV_INPUTSINK | RIDEV_DEVNOTIFY,
        hwndTarget: window,
    };
    // SAFETY: one fully initialized RAWINPUTDEVICE, passed with its size.
    if unsafe { RegisterRawInputDevices(&device, 1, size_of::<RAWINPUTDEVICE>() as u32) } == 0 {
        let error = std::io::Error::last_os_error();
        eprintln!("remote control reading unavailable: {error}");
        return;
    }
    crate::win32::pump();
}

// SAFETY: window procedure, called by Windows with the arguments of one message.
unsafe extern "system" fn procedure(
    window: HWND,
    message: u32,
    w_param: WPARAM,
    l_param: LPARAM,
) -> LRESULT {
    match message {
        WM_INPUT => received(l_param as HRAWINPUT),
        WM_INPUT_DEVICE_CHANGE if w_param as u32 == GIDC_REMOVAL => removed(l_param as usize),
        _ => {}
    }
    // SAFETY: the message is forwarded unchanged to the default procedure.
    unsafe { DefWindowProcW(window, message, w_param, l_param) }
}

fn received(handle: HRAWINPUT) {
    let header_size = size_of::<RAWINPUTHEADER>() as u32;
    let mut size = 0u32;
    // SAFETY: a null buffer only asks for the size of the packet.
    let probe = unsafe {
        GetRawInputData(
            handle,
            RID_INPUT,
            std::ptr::null_mut(),
            &mut size,
            header_size,
        )
    };
    if probe != 0 || size < header_size || size > MAX_PACKET {
        return;
    }
    let mut buffer = vec![0u64; (size as usize).div_ceil(8)];
    // SAFETY: buffer is 8-byte aligned and holds at least size bytes.
    let read = unsafe {
        GetRawInputData(
            handle,
            RID_INPUT,
            buffer.as_mut_ptr().cast(),
            &mut size,
            header_size,
        )
    };
    if read == u32::MAX || read < header_size || read > size {
        return;
    }
    // SAFETY: read is at least the header size and buffer is aligned for RAWINPUTHEADER.
    let header = unsafe { buffer.as_ptr().cast::<RAWINPUTHEADER>().read() };
    if header.dwType != RIM_TYPEHID {
        return;
    }
    let bytes: Vec<u8> = buffer.iter().flat_map(|word| word.to_ne_bytes()).collect();
    if let Some(reports) = reports(&bytes[header_size as usize..read as usize]) {
        let reports: Vec<&[u8]> = reports.collect();
        DEVICES.with(|devices| update(&mut devices.borrow_mut(), header.hDevice, &reports));
    }
}

fn update(devices: &mut HashMap<usize, Device>, handle: HANDLE, reports: &[&[u8]]) {
    let device = match devices.entry(handle as usize) {
        Entry::Occupied(entry) => entry.into_mut(),
        Entry::Vacant(entry) => match describe(handle) {
            Some(device) => entry.insert(device),
            None => return,
        },
    };
    for report in reports {
        let Some(current) = usages(device, report) else {
            continue;
        };
        let current = codes(&current);
        let held = std::mem::replace(&mut device.held, current);
        send(&device.label, changes(&held, &device.held));
    }
}

fn usages(device: &Device, report: &[u8]) -> Option<Vec<u16>> {
    let mut report = report.to_vec();
    let mut usages = vec![0u16; device.capacity as usize];
    let mut length = device.capacity;
    // SAFETY: usages holds length entries, preparsed comes from this device and report is a writable copy of its bytes.
    let status = unsafe {
        HidP_GetUsages(
            HidP_Input,
            CONSUMER_PAGE,
            0,
            usages.as_mut_ptr(),
            &mut length,
            device.preparsed.as_ptr() as PHIDP_PREPARSED_DATA,
            report.as_mut_ptr(),
            report.len() as u32,
        )
    };
    (status == HIDP_STATUS_SUCCESS).then(|| {
        usages.truncate(length.min(device.capacity) as usize);
        usages
    })
}

fn describe(handle: HANDLE) -> Option<Device> {
    let mut info = RID_DEVICE_INFO {
        cbSize: size_of::<RID_DEVICE_INFO>() as u32,
        ..Default::default()
    };
    let mut size = info.cbSize;
    let target = std::ptr::addr_of_mut!(info).cast();
    // SAFETY: info is a writable RID_DEVICE_INFO whose size is given in size.
    if unsafe { GetRawInputDeviceInfoW(handle, RIDI_DEVICEINFO, target, &mut size) } == u32::MAX
        || info.dwType != RIM_TYPEHID
    {
        return None;
    }
    // SAFETY: dwType says the hid member of the union is the one filled.
    let hid = unsafe { info.Anonymous.hid };
    let preparsed = preparsed(handle)?;
    let data = preparsed.as_ptr() as PHIDP_PREPARSED_DATA;
    // SAFETY: data is the preparsed data of this device, read just above.
    let capacity = unsafe { HidP_MaxUsageListLength(HidP_Input, CONSUMER_PAGE, data) };
    Some(Device {
        label: format!("HID {:04x}:{:04x}", hid.dwVendorId, hid.dwProductId),
        preparsed,
        capacity: capacity.min(MAX_USAGES),
        held: Vec::new(),
    })
}

fn preparsed(handle: HANDLE) -> Option<Vec<u64>> {
    let mut size = 0u32;
    let empty = std::ptr::null_mut();
    // SAFETY: a null buffer only asks for the size of the preparsed data.
    if unsafe { GetRawInputDeviceInfoW(handle, RIDI_PREPARSEDDATA, empty, &mut size) } != 0
        || size == 0
        || size > MAX_PREPARSED
    {
        return None;
    }
    let mut data = vec![0u64; (size as usize).div_ceil(8)];
    let target = data.as_mut_ptr().cast();
    // SAFETY: data is 8-byte aligned and holds at least size bytes.
    let read = unsafe { GetRawInputDeviceInfoW(handle, RIDI_PREPARSEDDATA, target, &mut size) };
    (read != u32::MAX && read <= size).then_some(data)
}

fn removed(key: usize) {
    let device = DEVICES.with(|devices| devices.borrow_mut().remove(&key));
    if let Some(device) = device {
        send(&device.label, changes(&device.held, &[]));
    }
}

fn send(label: &str, changes: Vec<(u16, crate::inputs::State)>) {
    let delivered = SENDER.with(|slot| {
        let slot = slot.borrow();
        let Some(sender) = slot.as_ref() else {
            return false;
        };
        changes.into_iter().all(|(code, state)| {
            let input = Input {
                support: Support::Remote,
                device: label.to_string(),
                code,
                state,
            };
            sender.send(Ok(input)).is_ok()
        })
    });
    if !delivered {
        // SAFETY: ends the message loop of this thread once the reader is gone.
        unsafe { PostQuitMessage(0) };
    }
}
