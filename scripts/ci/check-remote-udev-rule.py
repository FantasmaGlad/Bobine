import fcntl
import glob
import os
import struct
import subprocess
import sys

UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
UI_GET_SYSNAME = 0x8040552C
EV_KEY = 1
BUS_BLUETOOTH = 0x05
BUS_HOST = 0x19
REMOTE_KEYS = [103, 105, 106, 108, 113, 114, 115, 158, 164, 352]
KEYBOARD_KEYS = list(range(1, 32)) + [114, 115]


def create(name, bustype, keys):
    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
    for key in keys:
        fcntl.ioctl(fd, UI_SET_KEYBIT, key)
    os.write(fd, struct.pack("80sHHHHi256i", name.encode(), bustype, 0x1D6B, 0x0104, 1, 0, *([0] * 256)))
    fcntl.ioctl(fd, UI_DEV_CREATE)
    sysname = fcntl.ioctl(fd, UI_GET_SYSNAME, bytes(64)).split(b"\0", 1)[0].decode()
    nodes = glob.glob(f"/sys/devices/virtual/input/{sysname}/event*")
    if len(nodes) != 1:
        raise SystemExit(f"{name} : noeud event introuvable sous {sysname}")
    return fd, nodes[0]


def has_uaccess(sys_path, rules_dir):
    command = ["udevadm", "test", "--action=add", sys_path]
    if rules_dir:
        command[2:2] = ["--extra-rules-dir", rules_dir]
    output = subprocess.run(command, capture_output=True, text=True, timeout=30, check=True).stdout
    tags = [line.strip() for line in output.splitlines() if line.strip().startswith("TAGS=")]
    if not tags:
        raise SystemExit(f"{sys_path} : aucune ligne TAGS dans la sortie de udevadm test")
    return ":uaccess:" in tags[0]


def keyboards():
    for node in glob.glob("/sys/class/input/event*"):
        properties = subprocess.run(
            ["udevadm", "info", "--query=property", node], capture_output=True, text=True, timeout=10, check=True
        ).stdout
        if "ID_INPUT_KEYBOARD=1" in properties.splitlines():
            yield os.path.realpath(node)


def main():
    rules_dir = sys.argv[1] if len(sys.argv) > 1 else None
    expected = [
        ("bobine remote bluetooth", BUS_BLUETOOTH, REMOTE_KEYS, True),
        ("bobine keyboard bluetooth", BUS_BLUETOOTH, KEYBOARD_KEYS, False),
        ("bobine remote host", BUS_HOST, REMOTE_KEYS, False),
    ]
    created = []
    failures = []
    try:
        for name, bustype, keys, wanted in expected:
            fd, node = create(name, bustype, keys)
            created.append(fd)
            if has_uaccess(node, rules_dir) != wanted:
                failures.append(f"{name} : uaccess attendu {wanted}")
        for node in keyboards():
            if has_uaccess(node, rules_dir):
                failures.append(f"{node} : clavier ouvert à la session")
    finally:
        for fd in created:
            fcntl.ioctl(fd, UI_DEV_DESTROY)
            os.close(fd)
    if failures:
        raise SystemExit("\n".join(failures))
    print("Règle des télécommandes : télécommande Bluetooth ouverte, claviers et bus système fermés.")


if __name__ == "__main__":
    main()
