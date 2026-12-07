mod ffi;

use crate::inputs::hid::{Change, Device};
use crate::inputs::{Input, Report};
use core_foundation::array::CFArray;
use core_foundation::base::{kCFAllocatorDefault, CFType, TCFType};
use core_foundation::dictionary::CFDictionary;
use core_foundation::number::CFNumber;
use core_foundation::runloop::{kCFRunLoopDefaultMode, CFRunLoop};
use core_foundation::string::CFString;
use ffi::{
    IOHIDDeviceGetProperty, IOHIDDeviceRef, IOHIDElementGetDevice, IOHIDElementGetLogicalMax,
    IOHIDElementGetLogicalMin, IOHIDElementGetUsage, IOHIDElementGetUsagePage, IOHIDManagerCreate,
    IOHIDManagerOpen, IOHIDManagerRegisterDeviceRemovalCallback,
    IOHIDManagerRegisterInputValueCallback, IOHIDManagerScheduleWithRunLoop,
    IOHIDManagerSetDeviceMatchingMultiple, IOHIDManagerSetInputValueMatchingMultiple,
    IOHIDValueGetElement, IOHIDValueGetIntegerValue, IOHIDValueRef, IOReturn, NO_OPTIONS, SUCCESS,
};
use std::cell::RefCell;
use std::collections::HashMap;
use std::ffi::c_void;
use std::sync::mpsc::Sender;

const DEVICES_READ: [(i32, i32); 3] = [(0x0C, 0x01), (0x01, 0x05), (0x01, 0x04)];
const VALUES_READ: [(i32, Option<i32>); 3] = [(0x0C, None), (0x09, None), (0x01, Some(0x39))];

thread_local! {
    static SENDER: RefCell<Option<Sender<Report>>> = const { RefCell::new(None) };
    static DEVICES: RefCell<HashMap<usize, (String, Device)>> = RefCell::new(HashMap::new());
}

pub fn start(sender: Sender<Report>) {
    let spawned = std::thread::Builder::new()
        .name("iohid".into())
        .spawn(move || listen(sender));
    if let Err(error) = spawned {
        eprintln!("remote control and gamepad reading unavailable: {error}");
    }
}

fn listen(sender: Sender<Report>) {
    SENDER.with(|slot| *slot.borrow_mut() = Some(sender));
    // SAFETY: a manager with the default allocator and no options, kept for the life of the thread.
    let manager = unsafe { IOHIDManagerCreate(kCFAllocatorDefault, NO_OPTIONS) };
    if manager.is_null() {
        eprintln!("remote control and gamepad reading unavailable: no HID manager");
        return;
    }
    let devices = criteria(
        DEVICES_READ.map(|(page, usage)| vec![("DeviceUsagePage", page), ("DeviceUsage", usage)]),
    );
    let values = criteria(VALUES_READ.map(|(page, usage)| {
        let mut pairs = vec![("UsagePage", page)];
        pairs.extend(usage.map(|usage| ("Usage", usage)));
        pairs
    }));
    let run_loop = CFRunLoop::get_current();
    // SAFETY: manager is valid, both arrays outlive the calls that copy them and the callbacks only touch this thread's state.
    unsafe {
        IOHIDManagerSetDeviceMatchingMultiple(manager, devices.as_concrete_TypeRef());
        IOHIDManagerSetInputValueMatchingMultiple(manager, values.as_concrete_TypeRef());
        IOHIDManagerRegisterInputValueCallback(manager, received, std::ptr::null_mut());
        IOHIDManagerRegisterDeviceRemovalCallback(manager, removed, std::ptr::null_mut());
        IOHIDManagerScheduleWithRunLoop(
            manager,
            run_loop.as_concrete_TypeRef(),
            kCFRunLoopDefaultMode,
        );
    }
    // SAFETY: manager is valid and scheduled on this thread's run loop.
    let status = unsafe { IOHIDManagerOpen(manager, NO_OPTIONS) };
    if status != SUCCESS {
        eprintln!("some HID devices could not be opened: {status:#x}");
    }
    CFRunLoop::run_current();
}

fn criteria<const N: usize>(
    sets: [Vec<(&'static str, i32)>; N],
) -> CFArray<CFDictionary<CFString, CFNumber>> {
    let dictionaries: Vec<_> = sets
        .iter()
        .map(|pairs| {
            let pairs: Vec<_> = pairs
                .iter()
                .map(|&(key, value)| (CFString::from_static_string(key), CFNumber::from(value)))
                .collect();
            CFDictionary::from_CFType_pairs(&pairs)
        })
        .collect();
    CFArray::from_CFTypes(&dictionaries)
}

// SAFETY: called by the HID manager on its run loop; value stays valid for the call.
unsafe extern "C" fn received(
    _context: *mut c_void,
    _result: IOReturn,
    _sender: *mut c_void,
    value: IOHIDValueRef,
) {
    // SAFETY: value is valid during the callback and its element and device belong to the manager.
    let (device, page, usage, integer, min, max) = unsafe {
        let element = IOHIDValueGetElement(value);
        (
            IOHIDElementGetDevice(element),
            IOHIDElementGetUsagePage(element),
            IOHIDElementGetUsage(element),
            IOHIDValueGetIntegerValue(value) as i64,
            IOHIDElementGetLogicalMin(element) as i64,
            IOHIDElementGetLogicalMax(element) as i64,
        )
    };
    let (label, changes) = DEVICES.with(|devices| {
        let mut devices = devices.borrow_mut();
        let (label, state) = devices
            .entry(device as usize)
            .or_insert_with(|| (label(device), Device::default()));
        let changes = state.value(page, usage, integer, min, max);
        (label.clone(), changes)
    });
    send(&label, changes);
}

// SAFETY: called by the HID manager on its run loop; device is only used as a key.
unsafe extern "C" fn removed(
    _context: *mut c_void,
    _result: IOReturn,
    _sender: *mut c_void,
    device: IOHIDDeviceRef,
) {
    let known = DEVICES.with(|devices| devices.borrow_mut().remove(&(device as usize)));
    if let Some((label, mut state)) = known {
        send(&label, state.release());
    }
}

fn label(device: IOHIDDeviceRef) -> String {
    let number = |key: &'static str| {
        let key = CFString::from_static_string(key);
        // SAFETY: device is a live device of the manager and key a valid string.
        let property = unsafe { IOHIDDeviceGetProperty(device, key.as_concrete_TypeRef()) };
        if property.is_null() {
            return 0;
        }
        // SAFETY: the property follows the get rule, so it is retained here before use.
        let property = unsafe { CFType::wrap_under_get_rule(property) };
        property
            .downcast::<CFNumber>()
            .and_then(|number| number.to_i32())
            .unwrap_or(0)
    };
    format!("HID {:04x}:{:04x}", number("VendorID"), number("ProductID"))
}

fn send(label: &str, changes: Vec<Change>) {
    let delivered = SENDER.with(|slot| {
        let slot = slot.borrow();
        let Some(sender) = slot.as_ref() else {
            return false;
        };
        changes.into_iter().all(|(support, code, state)| {
            let input = Input {
                support,
                device: label.to_string(),
                code,
                state,
            };
            sender.send(Ok(input)).is_ok()
        })
    });
    if !delivered {
        CFRunLoop::get_current().stop();
    }
}
