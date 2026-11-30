import base64
import json
import tempfile
import unittest
from pathlib import Path

from deskbound.packs import PackError, load_pack

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLttAAAAABJRU5ErkJggg=="
)


class PackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "idle.png").write_bytes(PNG)
        self.manifest = {
            "schema": "deskbound.character/v1", "id": "example.friend",
            "version": "1.0.0", "name": "Friend", "author": "Example",
            "license": "CC0-1.0", "rig": "full-sprite/v1",
            "fallback": "idle", "sprites": {"idle": {"file": "idle.png", "origin": [0, 1]}},
            "behavior": {"click": ["idle"], "drag": "idle", "drop": "idle",
                         "idle": [{"sprite": "idle", "weight": 1, "duration": 4}]},
        }

    def tearDown(self):
        self.temp.cleanup()

    def load(self):
        (self.root / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        return load_pack(self.root)

    def test_valid_pack_and_fallback(self):
        pack = self.load()
        self.assertEqual(pack.name, "Friend")
        self.assertEqual(pack.sprite("missing").name, "idle")

    def test_pack_can_declare_high_resolution_pixel_ratio(self):
        self.manifest["pixel_ratio"] = 5
        self.assertEqual(self.load().pixel_ratio, 5)

    def test_invalid_pixel_ratio_is_rejected(self):
        self.manifest["pixel_ratio"] = 0
        with self.assertRaises(PackError):
            self.load()

    def test_parent_traversal_is_rejected(self):
        self.manifest["sprites"]["idle"]["file"] = "../outside.png"
        with self.assertRaises(PackError):
            self.load()

    def test_unknown_schema_is_rejected(self):
        self.manifest["schema"] = "deskbound.character/v2"
        with self.assertRaises(PackError):
            self.load()

    def test_missing_behavior_reference_is_rejected(self):
        self.manifest["behavior"]["click"] = ["oops"]
        with self.assertRaises(PackError):
            self.load()

    def test_png_header_pixel_limit_is_enforced(self):
        data = bytearray(PNG)
        data[16:20] = (100000).to_bytes(4, "big")
        (self.root / "idle.png").write_bytes(data)
        with self.assertRaises(PackError):
            self.load()

    def test_unknown_dependency_is_rejected(self):
        self.manifest["dependencies"] = [{"id": "missing.pack", "version": "1.0.0"}]
        with self.assertRaises(PackError):
            self.load()

    def test_symlinked_asset_is_rejected(self):
        try:
            (self.root / "link.png").symlink_to(self.root / "idle.png")
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        self.manifest["sprites"]["idle"]["file"] = "link.png"
        with self.assertRaises(PackError):
            self.load()


if __name__ == "__main__":
    unittest.main()
