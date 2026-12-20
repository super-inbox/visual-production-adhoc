"""Exercise saved evidence without making generation requests."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from pipeline import process, save, prepare
from inspection import audit

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "daily_reports/2026-12-20/cardigan-e2e"


class Replay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "run"
        prepare(HERE / "cardigan.json", self.root)
        for stage in ("tryon", "light", "scene", "poster"):
            receipt = FIXTURE / (stage + ".json")
            shutil.copy(receipt, self.root)
            shutil.copy(FIXTURE / json.loads(receipt.read_text())["file"], self.root)

    def test_replay(self):
        audit(self.root, process(self.root))
        self.assertEqual(
            json.loads((self.root / "audit.json").read_text()),
            json.loads((FIXTURE / "audit.json").read_text()),
        )

    def test_tampering(self):
        (self.root / "light.jpg").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "corrupt result: light"):
            process(self.root)

    def test_plan(self):
        path = self.root / "tasks.json"
        data = json.loads(path.read_text())
        data["tasks"][1]["instruction"] = "changed"
        save(path, data)
        with self.assertRaisesRegex(ValueError, "Stale.*light"):
            process(self.root)
        data["tasks"].pop()
        save(path, data)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            process(self.root)

    def test_misaligned_photo(self):
        path = self.root / "poster.json"
        data = json.loads(path.read_text())
        data["usage"]["photo_box"][0] += 1
        save(path, data)
        with self.assertRaisesRegex(ValueError, "Technical gate failed"):
            audit(self.root, process(self.root))
