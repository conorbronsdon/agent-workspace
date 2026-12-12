"""Offline contract for the reviewed validator copy and workspace CI."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts/validate_skill.py"


class ValidatorTests(unittest.TestCase):
    def test_reviewed_copy(self):
        manifest = (ROOT / ".ssot.yaml").read_text(encoding="utf-8")
        pin = re.search(r"(?m)^    file: scripts/validate_skill\.py\n    sha256: ([a-f0-9]{64})$", manifest)
        self.assertIsNotNone(pin, "missing validator pin")
        source = VALIDATOR.read_text(encoding="utf-8").encode("utf-8")
        self.assertEqual(hashlib.sha256(source).hexdigest(), pin.group(1))

    def test_strict_handles_multiline_descriptions_and_missing_links(self):
        with tempfile.TemporaryDirectory() as directory:
            skill = Path(directory) / "example"
            skill.mkdir()
            page = skill / "SKILL.md"
            header = "---\nname: example\ndescription: >-\n  Read the\n  workspace guide.\n---\n"

            def validate(body):
                page.write_text(header + body, encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, str(VALIDATOR), "--json", "--strict", str(skill)],
                    capture_output=True, text=True,
                )
                json.loads(result.stdout)
                return result.returncode

            self.assertEqual(validate("Read the [guide](guide.md)."), 1)
            (skill / "guide.md").write_text("Guide", encoding="utf-8")
            self.assertEqual(validate("Read the [guide](guide.md)."), 0)
            self.assertEqual(validate("Line\n" * 501), 1)
