import os
import json
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication, QMenu
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.controller import DesktopController
    from deskbound.packs import PackError
    from deskbound.resources import example_pack_path
    from deskbound.settings import load_settings


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_instances_persist_independently_and_can_be_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.add_instance()
            self.assertEqual(len(controller.windows), 2)
            controller.set_scale(1, 1.5)
            controller.set_frequency(1, 0)
            saved = load_settings(path)
            self.assertEqual(saved[0].scale, 1)
            self.assertEqual(saved[1].scale, 1.5)
            self.assertEqual(saved[1].frequency, 0)
            controller.remove_instance(1)
            self.assertEqual(len(load_settings(path)), 1)
            controller.shutdown()

    def test_motion_choice_persists_independently_for_each_companion(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.add_instance()
            self.assertTrue(callable(getattr(controller, "set_motion", None)))
            controller.set_motion(1, False)
            saved = load_settings(path)
            self.assertIs(saved[0].motion, True)
            self.assertIs(saved[1].motion, False)
            controller.shutdown()
            restored = DesktopController(self.app, path, use_tray=False, show_windows=False)
            self.assertIs(restored.settings[0].motion, True)
            self.assertIs(restored.settings[1].motion, False)
            restored.shutdown()

    def test_tray_motion_action_changes_and_persists_the_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.menu = QMenu()
            controller._rebuild_menu()
            companion = next(action.menu() for action in controller.menu.actions() if action.menu())
            actions = {action.text(): action for action in companion.actions()}
            self.assertIn("Animate frames", actions)
            motion = actions["Animate frames"]
            self.assertTrue(motion.isChecked())
            motion.trigger()
            self.assertIs(controller.settings[0].motion, False)
            self.assertIs(load_settings(path)[0].motion, False)
            controller.shutdown()

    def test_activity_menu_only_affects_the_selected_companion(self):
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "custom"
            shutil.copytree(example_pack_path(), pack)
            manifest_path = pack / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["behavior"]["activities"] = {
                "paint_nails": {"label": "Paint nails", "sprite": "sleep", "duration": 20},
                "arts": {"label": "Arts & crafts", "sprite": "giggle", "duration": 20},
            }
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           pack_override=pack, use_tray=False, show_windows=False)
            controller.add_instance()
            controller.menu = QMenu()
            controller._rebuild_menu()
            companions = [a.menu() for a in controller.menu.actions() if a.menu()]
            activities = next(a.menu() for a in companions[1].actions() if a.text() == "Activities")
            self.assertIn("Arts && crafts", [a.text() for a in activities.actions()])
            next(a for a in activities.actions() if a.text() == "Paint nails").trigger()
            self.assertEqual(controller.windows[1].engine.pose, "sleep")
            self.assertEqual(controller.windows[1].current_sprite.name, "sleep")
            self.assertEqual(controller.windows[0].engine.pose, "stand")
            controller._rebuild_menu()
            companions = [a.menu() for a in controller.menu.actions() if a.menu()]
            activities = next(a.menu() for a in companions[1].actions() if a.text() == "Activities")
            next(a for a in activities.actions() if a.text() == "Stop current activity").trigger()
            self.assertEqual(controller.windows[1].engine.pose, "stand")
            controller.shutdown()

    def test_temporarily_missing_pack_does_not_erase_saved_preference(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            missing = Path(folder) / "missing-pack"
            controller = DesktopController(self.app, path, pack_override=missing, use_tray=False, show_windows=False)
            self.assertEqual(controller.windows[0].pack.id, "org.vestigia.example-pip")
            self.assertEqual(load_settings(path)[0].pack, str(missing.resolve()))
            controller.shutdown()


    def test_each_instance_can_choose_and_restore_its_own_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            custom = Path(folder) / "other"
            shutil.copytree(example_pack_path(), custom)
            manifest = json.loads((custom / "manifest.json").read_text(encoding="utf-8"))
            manifest.update(id="example.other", name="Another friend")
            (custom / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.add_instance()
            original_position = (controller.settings[1].x, controller.settings[1].y)
            controller.set_pack(1, custom)
            self.assertEqual(controller.windows[0].pack.id, "org.vestigia.example-pip")
            self.assertEqual(controller.windows[1].pack.id, "example.other")
            self.assertEqual((controller.settings[1].x, controller.settings[1].y), original_position)
            self.assertEqual(load_settings(path)[1].pack, str(custom.resolve()))
            controller.shutdown()
            restored = DesktopController(self.app, path, use_tray=False, show_windows=False)
            self.assertEqual(restored.windows[1].pack.id, "example.other")
            restored.shutdown()

    def test_invalid_pack_selection_preserves_existing_window_and_setting(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            original = controller.windows[0]
            with self.assertRaises(PackError):
                controller.set_pack(0, Path(folder) / "absent")
            self.assertIs(controller.windows[0], original)
            self.assertEqual(controller.settings[0].pack, "example")
            self.assertEqual(load_settings(path)[0].pack, "example")
            controller.shutdown()

if __name__ == "__main__":
    unittest.main()
