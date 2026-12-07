use super::{macos, windows};

#[test]
fn macos_audio_and_bluetooth() {
    let audio = r#"{"SPAudioDataType":[{"_items":[
      {"_name":"MacBook Pro Speakers","coreaudio_default_audio_output_device":"spaudio_yes","coreaudio_device_output":2,"coreaudio_device_transport":"coreaudio_device_type_builtin"},
      {"_name":"AirPods","coreaudio_device_output":2,"coreaudio_device_transport":"coreaudio_device_type_bluetooth"},
      {"_name":"Micro","coreaudio_device_input":1}]}]}"#;
    let (devices, default_id) = macos::audio(audio).unwrap();
    assert_eq!(devices.len(), 2);
    assert_eq!(default_id.as_deref(), Some("MacBook Pro Speakers"));
    assert_eq!(devices[0]["kind"], "internal");
    assert_eq!(devices[1]["kind"], "bluetooth");

    let bt = r#"{"SPBluetoothDataType":[{"controller_properties":{"controller_state":"attrib_on"},
      "device_connected":[{"AirPods":{"device_address":"AA-BB-CC-DD-EE-FF","device_minorType":"Headphones","device_batteryLevelMain":"80%"}}],
      "device_not_connected":[{"Souris":{"device_address":"11:22:33:44:55:66","device_minorType":"Mouse"}}]}]}"#;
    let (powered, devices) = macos::bluetooth(bt).unwrap();
    assert!(powered);
    assert_eq!(devices[0]["address"], "AA:BB:CC:DD:EE:FF");
    assert_eq!(devices[0]["connected"], true);
    assert_eq!(devices[0]["kind"], "headphones");
    assert_eq!(devices[0]["battery"], 80);
    assert_eq!(devices[1]["kind"], "mouse");
}

#[test]
fn powershell_json_and_bluetooth() {
    let array = |text| windows::powershell_json_array(text).unwrap();
    assert_eq!(array("").len(), 0);
    assert_eq!(array(r#"{"a":1}"#).len(), 1);
    assert_eq!(array(r#"[{"a":1},{"a":2}]"#).len(), 2);
    let items = array(
        r#"[{"FriendlyName":"JBL","Status":"OK","InstanceId":"BTHENUM\\DEV_88B2CC9C410E\\7&1&0&BLUETOOTHDEVICE_88B2CC9C410E"},{"FriendlyName":"Radio","Status":"OK","InstanceId":"USB\\VID_8087"}]"#,
    );
    let devices = windows::bluetooth(&items);
    assert_eq!(devices.len(), 1);
    assert_eq!(devices[0]["address"], "88:B2:CC:9C:41:0E");
    assert_eq!(devices[0]["connected"], true);
}

#[test]
fn powershell_output_that_is_not_a_list_is_an_error() {
    for text in ["Get-AudioDevice : not recognized", "3", r#"[{"a":1}"#] {
        let error = windows::powershell_json_array(text).unwrap_err();
        assert_eq!(error.data.unwrap()["code"], "parse_failed", "{text}");
    }
}

#[test]
fn a_bluetooth_scan_that_is_not_a_list_is_not_read_as_empty() {
    assert_eq!(macos::discovered("[]"), Some(Vec::new()));
    assert_eq!(
        macos::discovered(r#"[{"address":"88-b2-cc-9c-41-0e"}]"#).map(|found| found.len()),
        Some(1)
    );
    for text in ["", "Failed to start inquiry", r#"{"address":"x"}"#] {
        assert_eq!(macos::discovered(text), None, "{text}");
    }
}
