import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ("packaging/linux/DEBIAN/postinst", "packaging/rpm/bobine.spec", "packaging/arch/bobine.install")


class RemoteUdevRuleWiring(unittest.TestCase):
    def test_every_package_reloads_the_rule_after_install(self):
        for hook in HOOKS:
            with self.subTest(hook=hook):
                self.assertIn("/usr/lib/bobine/configure-input-access", (ROOT / hook).read_text(encoding="utf-8"))

    def test_the_rule_is_staged_with_the_udev_rules(self):
        stage = (ROOT / "packaging/common/stage_root.sh").read_text(encoding="utf-8")
        self.assertIn('"${DEST}/usr/lib/udev/rules.d/70-bobine-remotes.rules"', stage)

    def test_keyboards_are_excluded_before_any_tag(self):
        lines = (ROOT / "packaging/linux/inputs/70-bobine-remotes.rules").read_text(encoding="utf-8").splitlines()
        exclusion = next(i for i, line in enumerate(lines) if "ID_INPUT_KEYBOARD" in line)
        first_tag = next(i for i, line in enumerate(lines) if "uaccess" in line)
        self.assertIn("GOTO", lines[exclusion])
        self.assertLess(exclusion, first_tag)


if __name__ == "__main__":
    unittest.main()
