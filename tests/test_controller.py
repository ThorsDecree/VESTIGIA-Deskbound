import os
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QCoreApplication, QEvent, QPoint
    from PySide6.QtGui import QColor, QContextMenuEvent, QImage
    from PySide6.QtWidgets import QApplication, QMenu
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.controller import DesktopController
    from deskbound.packs import PackError
    from deskbound.resources import example_pack_path
    from deskbound.settings import InstanceSettings, load_settings, save_settings


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_repeated_packs_share_images_but_explicit_reload_reads_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, pack_override=root,
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            first, second = controller.windows
            self.assertIs(first.pack, second.pack)
            self.assertIs(first._images, second._images)
            self.assertIsNot(first.settings, second.settings)
            original_color = first._images["stand"].pixelColor(0, 0)
            changed_color = QColor("#ff00ff")
            self.assertNotEqual(original_color, changed_color)
            image = QImage(str(root / "sprites" / "stand.png"))
            image.fill(changed_color)
            self.assertTrue(image.save(str(root / "sprites" / "stand.png")))
            controller.set_pack(0, root)
            self.assertIsNot(controller.windows[0]._images, controller.windows[1]._images)
            self.assertEqual(controller.windows[0]._images["stand"].pixelColor(0, 0), changed_color)
            self.assertEqual(controller.windows[1]._images["stand"].pixelColor(0, 0), original_color)
            controller.add_instance()
            self.assertIs(controller.windows[2]._images, controller.windows[0]._images)
            self.assertEqual(controller.windows[2]._images["stand"].pixelColor(0, 0), changed_color)
            controller.shutdown()

            restored = DesktopController(self.app, path, use_tray=False, show_windows=False)
            self.assertIs(restored.windows[0]._images, restored.windows[1]._images)
            self.assertIs(restored.windows[0]._images, restored.windows[2]._images)
            self.assertEqual(restored.windows[0]._images["stand"].pixelColor(0, 0), changed_color)
            restored.shutdown()

    def test_startup_preserves_full_backup_if_saved_extensions_are_damaged(self):
        for group, field in (("primary", "motion"), ("primary", "wardrobe"),
                             ("overflow", "motion"), ("overflow", "wardrobe")):
            with self.subTest(group=group, field=field), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "settings.json"
                values = [InstanceSettings(x=100 + i, y=200, motion=i % 2 == 0,
                                           wardrobe_pack="org.vestigia.example-pip",
                                           wardrobe={"outfit": "violet_sweater"})
                          for i in range(25)]
                save_settings(path, values)
                data = json.loads(path.read_text(encoding="utf-8"))
                target = data if group == "primary" else data["overflow"]
                target[field] = []
                path.write_text(json.dumps(data), encoding="utf-8")
                controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
                recovery = list(path.parent.glob(path.name + ".recovery-*.json"))
                self.assertEqual(len(recovery), 1)
                self.assertEqual(load_settings(recovery[0]), values)
                controller.shutdown()

    def test_scale_all_changes_each_companion_and_persists_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.add_instance()
            controller.set_scale(0, 0.5)
            controller.set_scale(1, 1.5)
            controller.toggle_visibility(1)
            positions = [(item.x, item.y) for item in controller.settings]
            controller.menu = QMenu()
            controller._rebuild_menu()
            menu = next(a.menu() for a in controller.menu.actions() if a.text() == "Scale all")
            with patch.object(controller, "save", wraps=controller.save) as saved:
                next(a for a in menu.actions() if a.text() == "200%").trigger()
                self.assertEqual(saved.call_count, 1)
            self.assertEqual([item.scale for item in controller.settings], [2.0, 2.0])
            self.assertEqual([item.scale for item in load_settings(path)], [2.0, 2.0])
            self.assertEqual([(item.x, item.y) for item in controller.settings], positions)
            self.assertFalse(load_settings(path)[1].visible)
            controller.shutdown()

    def test_right_click_opens_only_that_characters_controls(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.add_instance()
            target = controller.windows[1]
            target.show()
            position = QPoint(120, 120)
            event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, position, target.mapToGlobal(position))
            self.app.sendEvent(target, event)
            menu = controller.character_menu
            self.assertTrue(menu.isVisible())
            scale = next(a.menu() for a in menu.actions() if a.text() == "Scale")
            next(a for a in scale.actions() if a.text() == "150%").trigger()
            self.assertEqual([item.scale for item in controller.settings], [1.0, 1.5])
            self.assertEqual(target.engine.pose, target.pack.fallback)
            self.assertEqual([item.scale for item in load_settings(path)], [1.0, 1.5])
            controller.shutdown()

    def test_context_menu_tracks_its_character_after_another_is_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            controller.add_instance()
            target = controller.windows[2]
            target.show()
            pos = QPoint(120, 120)
            self.app.sendEvent(target, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, target.mapToGlobal(pos)))
            menu = controller.character_menu
            scale = next(a.menu() for a in menu.actions() if a.text() == "Scale")
            choice = next(a for a in scale.actions() if a.text() == "150%")
            controller.remove_instance(1)
            choice.trigger()
            self.assertIs(controller.windows[1], target)
            self.assertEqual([item.scale for item in controller.settings], [1.0, 1.5])
            controller.shutdown()

    def test_click_through_does_not_open_a_character_context_menu(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            target = controller.windows[0]
            target.settings.click_through = True
            pos = QPoint(120, 120)
            self.app.sendEvent(target, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, target.mapToGlobal(pos)))
            self.assertFalse(controller.character_menu.isVisible())
            controller.shutdown()

    def test_removed_character_menu_cannot_control_another_character(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            target = controller.windows[1]
            target.show()
            pos = QPoint(120, 120)
            self.app.sendEvent(target, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, target.mapToGlobal(pos)))
            scale = next(a.menu() for a in controller.character_menu.actions() if a.text() == "Scale")
            choice = next(a for a in scale.actions() if a.text() == "200%")
            controller.remove_instance(1)
            choice.trigger()
            self.assertEqual(controller.settings[0].scale, 1.0)
            controller.shutdown()

    def test_existing_menu_still_targets_the_same_character_after_pack_switch(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            target = controller.settings[1]
            controller.menu = QMenu()
            controller._rebuild_menu()
            companion = next(a.menu() for a in controller.menu.actions() if a.text().endswith(" #2"))
            scale = next(a.menu() for a in companion.actions() if a.text() == "Scale")
            choice = next(a for a in scale.actions() if a.text() == "150%")
            controller.set_pack(1, "example")
            choice.trigger()
            self.assertIs(controller.settings[1], target)
            self.assertEqual([item.scale for item in controller.settings], [1.0, 1.5])
            controller.shutdown()

    def test_pack_dialog_tracks_character_if_another_is_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "other"
            shutil.copytree(example_pack_path(), root)
            manifest = root / "manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["id"] = "example.other"
            manifest.write_text(json.dumps(data), encoding="utf-8")
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            controller.add_instance()
            target = controller.settings[1]

            def choose(*args):
                controller.remove_instance(0)
                return str(root)

            with patch("deskbound.gui.controller.QFileDialog.getExistingDirectory", side_effect=choose):
                controller.choose_pack(1)
            self.assertIs(controller.settings[0], target)
            self.assertEqual(controller.windows[0].pack.id, "example.other")
            self.assertEqual(controller.windows[1].pack.id, "org.vestigia.example-pip")
            controller.shutdown()

    def test_pack_dialog_does_nothing_if_its_character_was_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.add_instance()

            def choose(*args):
                controller.remove_instance(1)
                return str(example_pack_path())

            with patch("deskbound.gui.controller.QFileDialog.getExistingDirectory", side_effect=choose):
                controller.choose_pack(1)
            self.assertEqual(len(controller.windows), 1)
            self.assertEqual(controller.settings[0].pack, "example")
            controller.shutdown()

    def test_stale_wardrobe_action_does_not_apply_to_a_replacement_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "other"
            shutil.copytree(example_pack_path(), root)
            manifest = root / "manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["id"] = "example.other"
            data["wardrobe"] = {}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            controller.menu = QMenu()
            controller._rebuild_menu()
            companion = next(a.menu() for a in controller.menu.actions() if a.text().endswith(" #2"))
            wardrobe = next(a.menu() for a in companion.actions() if a.text() == "Wardrobe")
            outfit = next(a.menu() for a in wardrobe.actions() if a.text() == "Outfit")
            choice = next(a for a in outfit.actions() if a.text() == "Violet sweater")
            controller.set_pack(1, root)
            choice.trigger()
            self.assertEqual(controller.settings[1].wardrobe, {})
            self.assertEqual(controller.windows[1].pack.id, "example.other")
            controller.shutdown()

    def test_rebuilding_menus_does_not_accumulate_submenus(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            controller.menu = QMenu()
            counts = []
            context_counts = []
            for _ in range(6):
                controller._rebuild_menu()
                controller._open_context_menu(controller.windows[0], QPoint(100, 100))
                controller.character_menu.hide()
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                self.app.processEvents()
                counts.append(len(controller.menu.findChildren(QMenu)))
                context_counts.append(len(controller.character_menu.findChildren(QMenu)))
            self.assertEqual(counts, [counts[0]] * len(counts))
            self.assertEqual(context_counts, [context_counts[0]] * len(context_counts))
            controller.shutdown()

    def test_more_than_twenty_companions_can_be_added_and_restored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            for _ in range(63):
                controller.add_instance()
            self.assertEqual(len(controller.windows), 64)
            controller.add_instance()
            self.assertEqual(len(controller.windows), 64)
            controller.set_scale(50, 2)
            self.assertEqual(len(load_settings(path)), 64)
            controller.shutdown()
            restored = DesktopController(self.app, path, use_tray=False, show_windows=False)
            self.assertEqual(len(restored.windows), 64)
            self.assertEqual(restored.settings[50].scale, 2)
            restored.shutdown()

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
            companion = next(action.menu() for action in controller.menu.actions() if action.text().endswith(" #1"))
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
            companions = [a.menu() for a in controller.menu.actions() if a.menu() and " #" in a.text()]
            activities = next(a.menu() for a in companions[1].actions() if a.text() == "Activities")
            self.assertIn("Arts && crafts", [a.text() for a in activities.actions()])
            next(a for a in activities.actions() if a.text() == "Paint nails").trigger()
            self.assertEqual(controller.windows[1].engine.pose, "sleep")
            self.assertEqual(controller.windows[1].current_sprite.name, "sleep")
            self.assertEqual(controller.windows[0].engine.pose, "stand")
            controller._rebuild_menu()
            companions = [a.menu() for a in controller.menu.actions() if a.menu() and " #" in a.text()]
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
