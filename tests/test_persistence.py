import json
import runpy
import tempfile
import unittest
from pathlib import Path

from deskbound.geometry import top_left_for_anchor
from deskbound.settings import MAX_SETTINGS_BYTES, InstanceSettings, load_settings, save_settings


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
                      for i in range(64)]
            save_settings(path, values)
            restored = load_settings(path)
            self.assertEqual(len(restored), 64)
            self.assertEqual(restored, values)

    def test_large_scenes_keep_a_legacy_prefix_and_recoverable_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            values = [InstanceSettings(x=i, y=34, motion=i % 2 == 0,
                                       wardrobe_pack="example.friend", wardrobe={"prop": "star"})
                      for i in range(51)]
            save_settings(path, values)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(data["instances"]), 20)
            self.assertEqual(len(data["motion"]), 20)
            self.assertEqual(len(data["wardrobe"]), 20)
            self.assertEqual(len(data["overflow"]["instances"]), 31)
            self.assertEqual(load_settings(path), values)
            backup = path.with_name(path.name + ".full-scene-backup")
            self.assertEqual(load_settings(backup), values)
            # Exercise the actual previous reader and writer, not a simulated
            # downgrade. Its first 20 remain usable and its save drops overflow.
            legacy = runpy.run_path(str(Path(__file__).parent / "fixtures" / "settings_pre_64.py"))
            old_items = legacy["load_settings"](path)
            self.assertEqual(len(old_items), 20)
            self.assertEqual([item.x for item in old_items], list(range(20)))
            legacy["save_settings"](path, old_items)
            self.assertEqual(len(load_settings(path)), 20)
            self.assertEqual(load_settings(backup), values)
            # If the user starts adding characters after opening an old build,
            # retain the previous larger backup before replacing the latest one.
            new_scene = load_settings(path) + [InstanceSettings(x=999)]
            save_settings(path, new_scene)
            recovery = list(path.parent.glob(path.name + ".recovery-*.json"))
            self.assertEqual(len(recovery), 1)
            self.assertEqual(load_settings(recovery[0]), values)
            self.assertEqual(load_settings(backup), new_scene)

    def test_oversized_scene_is_recoverable_after_previous_reader_falls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            values = [InstanceSettings(x=i, pack="\U0001f31f" * 1024) for i in range(64)]
            save_settings(path, values)
            legacy = runpy.run_path(str(Path(__file__).parent / "fixtures" / "settings_pre_64.py"))
            self.assertGreater(path.stat().st_size, legacy["MAX_SETTINGS_BYTES"])
            old_items = legacy["load_settings"](path)
            self.assertEqual(len(old_items), 1)
            self.assertEqual(old_items[0].pack, "example")
            legacy["save_settings"](path, old_items)
            backup = path.with_name(path.name + ".full-scene-backup")
            self.assertEqual(load_settings(backup), values)
            new_scene = [InstanceSettings(x=i) for i in range(21)]
            save_settings(path, new_scene)
            recovery = list(path.parent.glob(path.name + ".recovery-*.json"))
            self.assertEqual(len(recovery), 1)
            self.assertEqual(load_settings(recovery[0]), values)

    def test_malformed_overflow_does_not_erase_legacy_companions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"schema": 1, "instances": [{"x": 12, "y": 34}],
                                        "overflow": {"instances": "invalid"}}), encoding="utf-8")
            self.assertEqual((load_settings(path)[0].x, load_settings(path)[0].y), (12, 34))

    def test_unexpectedly_large_backup_does_not_replace_either_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            values = [InstanceSettings(x=i) for i in range(21)]
            save_settings(path, values)
            original = path.read_bytes()
            backup = path.with_name(path.name + ".full-scene-backup")
            backup.write_bytes(b"x" * (MAX_SETTINGS_BYTES + 1))
            with self.assertRaises(OSError):
                save_settings(path, values)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(backup.stat().st_size, MAX_SETTINGS_BYTES + 1)


if __name__ == "__main__":
    unittest.main()
