import json
import tempfile
import unittest
from pathlib import Path

from deskbound.geometry import top_left_for_anchor
from deskbound.settings import InstanceSettings, load_settings, save_settings


class PersistenceTests(unittest.TestCase):
    def test_anchor_keeps_sprite_registration_stable(self):
        self.assertEqual(top_left_for_anchor((300, 400), (80, 180), 1.5), (180, 130))
        self.assertEqual(top_left_for_anchor((300, 400), (100, 200), 1.5), (150, 100))

    def test_independent_instances_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "settings.json"
            values = [InstanceSettings(x=12, y=-50, scale=0.75),
                      InstanceSettings(x=300, y=400, scale=1.5, visible=False, frequency=0)]
            save_settings(path, values)
            self.assertEqual(load_settings(path), values)

    def test_corrupt_settings_return_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(load_settings(path), [InstanceSettings()])

    def test_legacy_settings_keep_position_and_default_motion_on(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"schema": 1, "instances": [{"x": 12, "y": 34, "scale": 0.75}]}), encoding="utf-8")
            item = load_settings(path)[0]
            self.assertEqual((item.x, item.y, item.scale), (12, 34, 0.75))
            self.assertIs(getattr(item, "motion", None), True)

    def test_invalid_motion_data_preserves_companions_and_disables_motion(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"schema": 1, "instances": [{"x": 12, "y": 34}], "motion": None}), encoding="utf-8")
            item = load_settings(path)[0]
            self.assertEqual((item.x, item.y), (12, 34))
            self.assertIs(item.motion, False)

    def test_saved_instance_rows_remain_readable_by_legacy_v1_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            save_settings(path, [InstanceSettings(x=12, y=34, motion=False)])
            row = json.loads(path.read_text(encoding="utf-8"))["instances"][0]
            legacy_fields = {"x", "y", "scale", "visible", "topmost", "click_through", "frequency", "pack"}
            self.assertTrue(set(row) <= legacy_fields)
            self.assertEqual((row["x"], row["y"]), (12, 34))

    def test_saving_a_one_shot_iterator_preserves_each_motion_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            values = (item for item in [InstanceSettings(x=12, motion=True),
                                        InstanceSettings(x=34, motion=False)])
            save_settings(path, values)
            saved = load_settings(path)
            self.assertEqual([(item.x, item.motion) for item in saved], [(12, True), (34, False)])

    def test_maximum_supported_scene_with_wardrobes_round_trips(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            choices = {f"slot_{i:02d}" + "a" * 57: "b" * 64 for i in range(16)}
            values = [InstanceSettings(x=i, y=34, pack="🌼" * 1024,
                                       wardrobe_pack="example.friend", wardrobe=choices.copy())
                      for i in range(20)]
            save_settings(path, values)
            self.assertEqual(load_settings(path), values)


if __name__ == "__main__":
    unittest.main()
