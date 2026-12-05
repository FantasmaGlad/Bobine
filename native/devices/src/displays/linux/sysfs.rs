use super::edid::monitor_name;
use crate::displays::Display;
use std::path::Path;

const BUILTIN_CONNECTORS: [&str; 3] = ["eDP", "LVDS", "DSI"];

pub fn displays(drm: &Path, lid_closed: bool) -> Result<Vec<Display>, String> {
    let entries = std::fs::read_dir(drm).map_err(|error| format!("{}: {error}", drm.display()))?;
    let mut found: Vec<Display> = entries
        .flatten()
        .filter_map(|entry| connector(&entry.path(), lid_closed))
        .collect();
    found.sort_by(|a, b| a.name.cmp(&b.name));
    let primary = found.iter().position(|d| d.builtin).unwrap_or(0);
    if let Some(display) = found.get_mut(primary) {
        display.primary = true;
    }
    Ok(found)
}

fn connector(path: &Path, lid_closed: bool) -> Option<Display> {
    let file_name = path.file_name()?.to_str()?;
    let name = file_name
        .strip_prefix("card")?
        .split_once('-')?
        .1
        .to_string();
    if std::fs::read_to_string(path.join("status")).ok()?.trim() != "connected" {
        return None;
    }
    let builtin = BUILTIN_CONNECTORS
        .iter()
        .any(|prefix| name.starts_with(prefix));
    if builtin && lid_closed {
        return None;
    }
    let (width, height) = std::fs::read_to_string(path.join("modes"))
        .ok()
        .and_then(|modes| resolution(&modes))
        .unwrap_or((0, 0));
    let model = std::fs::read(path.join("edid"))
        .ok()
        .and_then(|edid| monitor_name(&edid));
    Some(Display {
        name,
        model,
        x: 0,
        y: 0,
        width,
        height,
        primary: false,
        builtin,
    })
}

fn resolution(modes: &str) -> Option<(u32, u32)> {
    let (width, height) = modes.lines().next()?.split_once('x')?;
    let height: String = height.chars().take_while(char::is_ascii_digit).collect();
    Some((width.trim().parse().ok()?, height.parse().ok()?))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn connector_dir(root: &Path, name: &str, status: &str, modes: &str) {
        let dir = root.join(name);
        std::fs::create_dir_all(&dir).unwrap();
        std::fs::write(dir.join("status"), format!("{status}\n")).unwrap();
        std::fs::write(dir.join("modes"), modes).unwrap();
    }

    #[test]
    fn connected_connectors_with_the_panel_as_primary_unless_the_lid_is_closed() {
        let root = std::env::temp_dir().join(format!("bobine-drm-{}", std::process::id()));
        connector_dir(&root, "card1-eDP-1", "connected", "1920x1200\n1280x800\n");
        connector_dir(&root, "card1-HDMI-A-1", "connected", "3840x2160i\n");
        connector_dir(&root, "card1-DP-1", "disconnected", "");
        std::fs::create_dir_all(root.join("version")).unwrap();
        let open = displays(&root, false).unwrap();
        assert_eq!(
            open.iter()
                .map(|d| (d.name.as_str(), d.builtin, d.primary, d.width, d.height))
                .collect::<Vec<_>>(),
            vec![
                ("HDMI-A-1", false, false, 3840, 2160),
                ("eDP-1", true, true, 1920, 1200)
            ]
        );
        let closed = displays(&root, true).unwrap();
        assert_eq!(
            closed
                .iter()
                .map(|d| (d.name.as_str(), d.primary))
                .collect::<Vec<_>>(),
            vec![("HDMI-A-1", true)]
        );
        assert!(displays(&root.join("absent"), false).is_err());
        std::fs::remove_dir_all(root).unwrap();
    }
}
