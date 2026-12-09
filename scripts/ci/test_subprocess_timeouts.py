import ast
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
BLOCKING = {"run", "check_output", "check_call", "call"}


def unbounded(path: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in BLOCKING):
            continue
        if not (isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"):
            continue
        if not any(keyword.arg == "timeout" for keyword in node.keywords):
            found.append(f"{path.relative_to(SCRIPTS)}:{node.lineno}")
    return found


class SubprocessTimeoutTest(unittest.TestCase):
    def test_every_script_bounds_the_processes_it_waits_for(self):
        scripts = [path for path in sorted(SCRIPTS.rglob("*.py")) if not path.name.startswith(("test_", "test-"))]
        self.assertGreater(len(scripts), 20)
        self.assertEqual([call for path in scripts for call in unbounded(path)], [])


if __name__ == "__main__":
    unittest.main()
