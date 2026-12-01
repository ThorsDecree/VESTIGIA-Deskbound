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
        self.assertEqual(pack.behavior.activities, {})

    def test_manual_activity_declarations_load(self):
        self.manifest["behavior"]["activities"] = {
            "paint_nails": {"label": "Paint nails", "sprite": "idle", "duration": 20}
        }
        activity = self.load().behavior.activities["paint_nails"]
        self.assertEqual((activity.label, activity.sprite, activity.duration), ("Paint nails", "idle", 20.0))

    def test_invalid_manual_activities_are_rejected(self):
        valid = {"label": "Paint nails", "sprite": "idle", "duration": 20}
        cases = [
            [], {"Bad id": valid}, {"a": {}}, {"a": {**valid, "sprite": "missing"}},
            {"a": {**valid, "label": ""}}, {"a": {**valid, "label": "X" * 65}},
            {"a": {**valid, "label": "Bad\nlabel"}}, {"a": {**valid, "duration": 0}},
            {"a": {**valid, "duration": 3601}}, {"a": {**valid, "duration": True}},
            {"a": {**valid, "duration": float("nan")}}, {"a": {**valid, "extra": "field"}},
            {f"activity_{i}": valid for i in range(33)},
        ]
        for activities in cases:
            with self.subTest(activities=activities):
                self.manifest["behavior"]["activities"] = activities
                with self.assertRaises(PackError):
                    self.load()

    def test_pack_can_declare_high_resolution_pixel_ratio(self):
        self.manifest["pixel_ratio"] = 5
        self.assertEqual(self.load().pixel_ratio, 5)

    def test_animation_frames_loop_at_the_declared_boundaries(self):
        self.manifest["sprites"]["wink"] = {"file": "idle.png", "origin": [0, 1]}
        self.manifest["animations"] = {
            "idle": [{"sprite": "idle", "duration": 0.5},
                     {"sprite": "wink", "duration": 0.25},
                     {"sprite": "idle", "duration": 0.25}]
        }
        pack = self.load()
        self.assertTrue(callable(getattr(pack, "frame", None)), "packs resolve animation frames")
        for elapsed, expected in [(0.0, "idle"), (0.49, "idle"), (0.5, "wink"),
                                  (0.74, "wink"), (0.75, "idle"), (1.0, "idle"),
                                  (1.5, "wink")]:
            with self.subTest(elapsed=elapsed):
                self.assertEqual(pack.frame("idle", elapsed).name, expected)
        self.assertEqual(pack.frame("wink", 12).name, "wink")
        self.assertEqual(pack.frame("unknown", 0.5).name, "wink")

    def test_invalid_animations_are_rejected_when_loading(self):
        valid = {"sprite": "idle", "duration": 0.5}
        cases = [
            [], {"missing": [valid]}, {"idle": []},
            {"idle": [{"sprite": "missing", "duration": 0.5}]},
            {"idle": [{"sprite": "idle", "duration": 0}]},
            {"idle": [{"sprite": "idle", "duration": 0.19}]},
            {"idle": [{"sprite": "idle", "duration": 60.01}]},
            {"idle": [{"sprite": "idle", "duration": True}]},
            {"idle": [{"sprite": "idle", "duration": float("nan")}]},
            {"idle": [{"sprite": "idle", "duration": 0.5, "unexpected": "field"}]},
            {"idle": [valid] * 33},
        ]
        for animations in cases:
            with self.subTest(animations=animations):
                self.manifest["animations"] = animations
                with self.assertRaises(PackError):
                    self.load()

    def test_enormous_frame_duration_is_reported_as_a_pack_error(self):
        self.manifest["animations"] = {"idle": [{"sprite": "idle", "duration": 10 ** 400}]}
        try:
            self.load()
        except PackError:
            pass
        except Exception as exc:
            self.fail(f"unbounded duration escaped pack validation: {type(exc).__name__}")
        else:
            self.fail("unbounded duration was accepted")

    def test_decimal_frame_boundaries_and_cycle_wrap_are_not_delayed(self):
        self.manifest["sprites"]["wink"] = {"file": "idle.png", "origin": [0, 1]}
        self.manifest["animations"] = {
            "idle": [{"sprite": "idle", "duration": 1.0}, {"sprite": "wink", "duration": 0.8},
                     {"sprite": "idle", "duration": 1.0}, {"sprite": "wink", "duration": 0.8},
                     {"sprite": "idle", "duration": 2.0}, {"sprite": "wink", "duration": 0.3}]
        }
        pack = self.load()
        for elapsed, expected in [(2.8, "wink"), (5.6, "wink"), (5.9, "idle")]:
            with self.subTest(elapsed=elapsed):
                self.assertEqual(pack.frame("idle", elapsed).name, expected)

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
