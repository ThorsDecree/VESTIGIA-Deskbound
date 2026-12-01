import json
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deskbound.packs import PackError, load_pack
from deskbound.resources import example_pack_path
from deskbound import settings
from deskbound.settings import InstanceSettings, load_settings, save_settings

CouchSettings = getattr(settings, "CouchSettings", None)
load_couch_settings = getattr(settings, "load_couch_settings", None)


class CouchPackTests(unittest.TestCase):
    def test_old_packs_load_without_seating_poses(self):
        self.assertEqual(getattr(load_pack(example_pack_path()), "seating", None), {})

    def test_optional_seat_and_perch_poses_are_pack_sprite_names(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            manifest_path = root / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["seating"] = {"sit": "sleep", "perch": "sign"}
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(load_pack(root).seating, {"sit": "sleep", "perch": "sign"})
            for bad in ({"sit": "not_a_sprite"}, {"hover": "stand"}, {"sit": None}, []):
                with self.subTest(bad=bad):
                    manifest["seating"] = bad
                    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                    with self.assertRaises(PackError):
                        load_pack(root)


class CouchPersistenceTests(unittest.TestCase):
    def test_complete_scene_is_parsed_from_one_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            people = [InstanceSettings(x=250, y=300), InstanceSettings(x=400, y=300)]
            couch = CouchSettings(x=100, y=120, seats={"right": 1})
            save_settings(path, people, couch=couch)
            original_read = Path.read_text
            with patch.object(Path, "read_text", autospec=True, side_effect=original_read) as read:
                restored, restored_couch = settings.load_scene(path)
            self.assertEqual(restored, people)
            self.assertEqual(restored_couch, couch)
            self.assertEqual(read.call_count, 1)

    def test_couch_and_occupants_round_trip_without_losing_companions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            people = [InstanceSettings(x=250, y=300), InstanceSettings(x=400, y=300, pack="other")]
            couch = CouchSettings(x=100, y=120, scale=1.25, seats={"left": 0, "perch": 1})
            save_settings(path, people, couch=couch)
            self.assertEqual(load_settings(path), people)
            self.assertEqual(load_couch_settings(path, people), couch)
            backup = path.with_name(path.name + ".full-scene-backup")
            self.assertEqual(load_couch_settings(backup, people), couch)

    def test_old_reader_can_save_the_characters_and_the_couch_backup_survives(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            people = [InstanceSettings(x=250, y=300)]
            couch = CouchSettings(x=100, y=120, seats={"left": 0})
            save_settings(path, people, couch=couch)
            legacy = runpy.run_path(str(Path(__file__).parent / "fixtures" / "settings_pre_64.py"))
            old_people = legacy["load_settings"](path)
            legacy["save_settings"](path, old_people)
            self.assertIsNone(load_couch_settings(path, load_settings(path)))
            backup = path.with_name(path.name + ".full-scene-backup")
            self.assertEqual(load_couch_settings(backup, people), couch)

    def test_immediately_previous_build_cannot_overwrite_the_couch_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            people = [InstanceSettings(x=250 + i, y=300) for i in range(21)]
            couch = CouchSettings(x=100, y=120, seats={"left": 20})
            save_settings(path, people, couch=couch)
            legacy = runpy.run_path(str(Path(__file__).parent / "fixtures" / "settings_pre_couch.py"))
            old_people = legacy["load_settings"](path)
            self.assertEqual(len(old_people), 21)
            legacy["save_settings"](path, old_people)
            self.assertIsNone(load_couch_settings(path, load_settings(path)))
            backup = path.with_name(path.name + ".couch-scene-backup")
            self.assertEqual(settings.load_scene(backup), (people, couch))

    def test_invalid_couch_data_cannot_hijack_or_erase_companions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            people = [InstanceSettings(x=250, y=300), InstanceSettings(x=400, y=300, pack="other")]
            save_settings(path, people, couch=CouchSettings(x=100, y=120, seats={"left": 0}))
            data = json.loads(path.read_text(encoding="utf-8"))
            data["couch"]["seats"] = {"left": {"index": 1, "pack": "wrong-pack"},
                                      "right": {"index": 99, "pack": "other"}}
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_settings(path), people)
            couch = load_couch_settings(path, people)
            self.assertEqual(couch.seats, {})

            data["couch"]["scale"] = 10 ** 500
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(settings.load_scene(path), (people, None))

            data["couch"].update({"x": 999950, "y": 120, "scale": 1})
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(settings.load_scene(path), (people, None))
            with self.assertRaises(ValueError):
                save_settings(path, people, couch=CouchSettings(x=999950, y=120))


if __name__ == "__main__":
    unittest.main()
