import json
import os
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMenu
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.controller import DesktopController
    from deskbound.gui.pond import PondWindow
    from deskbound.resources import example_pack_path
    from deskbound import scene, settings


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class PondTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_controller(self, folder):
        return DesktopController(self.app, Path(folder) / "settings.json", use_tray=False, show_windows=False)

    def test_little_frog_jumps_splashes_and_returns_to_pad(self):
        frame_at = getattr(scene, "pond_frame_at", None)
        self.assertTrue(callable(frame_at))
        resting = frame_at(0)
        jumping = frame_at(2.5)
        splash = frame_at(3.7)
        returning = frame_at(6.0)
        self.assertTrue(resting.frog_visible)
        self.assertTrue(jumping.frog_visible)
        self.assertLess(jumping.frog_y, resting.frog_y)
        self.assertFalse(splash.frog_visible)
        self.assertGreater(splash.ripple_radius, 0)
        self.assertTrue(returning.frog_visible)
        self.assertEqual(frame_at(10), resting)

    def test_pond_renders_different_frames_for_the_frog_and_splash(self):
        now = [0.0]
        pond = PondWindow(settings.PondSettings(x=20, y=20), clock=lambda: now[0])
        pond.show()
        self.app.processEvents()
        resting = pond.grab().toImage()
        now[0] = 3.7
        pond.update()
        self.app.processEvents()
        splash = pond.grab().toImage()
        self.assertNotEqual(resting, splash)
        pond.timer.stop()
        pond.hide()

    def test_pausing_pond_freezes_and_resumes_the_current_frame(self):
        now = [0.0]
        pond = PondWindow(settings.PondSettings(x=20, y=20), clock=lambda: now[0])
        pond.show()
        now[0] = 2.5
        pond.update()
        self.app.processEvents()
        before_pause = pond.grab().toImage()
        pond.set_animation(False)
        now[0] = 8.0
        pond.update()
        self.app.processEvents()
        self.assertEqual(before_pause, pond.grab().toImage())
        pond.set_animation(True)
        pond.update()
        self.app.processEvents()
        self.assertEqual(before_pause, pond.grab().toImage())
        pond.timer.stop()
        pond.hide()

    def test_pond_can_coexist_with_the_couch(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_couch()
            self.assertTrue(callable(getattr(controller, "add_pond", None)))
            controller.add_pond()
            self.assertIsNotNone(controller.pond_window)
            self.assertIsNotNone(controller.couch_window)
            controller.shutdown()

    def test_two_occupants_travel_with_the_pond_and_return_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_pond()
            controller.move_pond(100, 100)
            controller.settings[0].x, controller.settings[0].y = 240, 180
            controller.settings[1].x, controller.settings[1].y = 725, 175
            self.assertTrue(controller.seat_pond_character(0, "rock"))
            self.assertTrue(controller.seat_pond_character(1, "frog"))
            controller.move_pond(130, 150)
            self.assertEqual([(s.x, s.y) for s in controller.settings], [(270, 230), (755, 225)])
            controller.shutdown()
            restored = self.make_controller(folder)
            self.assertEqual(restored.pond_settings.seats, {"rock": 0, "frog": 1})
            self.assertEqual([(s.x, s.y) for s in restored.settings], [(270, 230), (755, 225)])
            restored.shutdown()

    def test_pond_spots_are_nearby_exclusive_and_distinct_from_couch_spots(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.add_pond()
            controller.move_pond(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 180
            controller.settings[1].x, controller.settings[1].y = 2000, 2000
            menu = QMenu()
            controller._populate_companion_menu(menu, controller.windows[0])
            pond_choices = next(action.menu() for action in menu.actions() if action.text() == "Sit by the pond")
            self.assertTrue(next(a for a in pond_choices.actions() if a.text().startswith("Rock")).isEnabled())
            self.assertTrue(any(a.text() == "Bring to front (same layer)" for a in menu.actions()))
            self.assertFalse(controller.seat_pond_character(1, "frog"))
            self.assertTrue(controller.seat_pond_character(0, "frog"))
            self.assertFalse(controller.seat_character(0, "left"))
            controller.settings[1].x, controller.settings[1].y = 230, 180
            self.assertFalse(controller.seat_pond_character(1, "frog"))
            self.assertTrue(controller.seat_character(1, "left"))
            self.assertFalse(controller.seat_pond_character(1, "rock"))
            controller.shutdown()

    def test_scaling_and_removing_pond_preserves_and_releases_occupant(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_pond()
            controller.move_pond(100, 100)
            controller.settings[0].x, controller.settings[0].y = 240, 180
            self.assertTrue(controller.seat_pond_character(0, "rock"))
            controller.set_pond_scale(2)
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (380, 260))
            controller.remove_pond()
            self.assertIsNone(controller.pond_settings)
            self.assertFalse(controller.windows[0].seated)
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (380, 260))
            controller.shutdown()

    def test_dragging_a_pond_occupant_stands_them_up(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_pond()
            controller.move_pond(100, 100)
            controller.settings[0].x, controller.settings[0].y = 240, 180
            self.assertTrue(controller.seat_pond_character(0, "rock"))
            window = controller.windows[0]
            window.show()
            QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
            QTest.mouseMove(window, QPoint(158, 140), delay=1)
            QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
            self.assertEqual(controller.pond_settings.seats, {})
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (270, 200))
            controller.move_pond(120, 110)
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (270, 200))
            controller.shutdown()

    def test_character_stacking_survives_restart_removal_and_addition(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_instance()
            controller.bring_to_front(0)
            self.assertEqual(controller.z_order, [1, 2, 0])
            controller.shutdown()
            restored = self.make_controller(folder)
            self.assertEqual(restored.z_order, [1, 2, 0])
            restored.remove_instance(1)
            self.assertEqual(restored.z_order, [1, 0])
            restored.add_instance()
            self.assertEqual(restored.z_order, [1, 0, 2])
            restored.send_to_back(2)
            self.assertEqual(restored.z_order, [2, 1, 0])
            restored.shutdown()

    def test_downgrading_to_the_couch_build_preserves_the_pond_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            people = [settings.InstanceSettings(x=i + 100, y=200) for i in range(3)]
            couch = settings.CouchSettings(x=100, y=100, seats={"left": 0})
            pond = settings.PondSettings(x=120, y=300, seats={"frog": 1})
            settings.save_settings(path, people, couch=couch, pond=pond, z_order=[1, 2, 0])
            old = runpy.run_path(str(Path(__file__).parent / "fixtures" / "settings_pre_pond.py"))
            old_people, old_couch = old["load_scene"](path)
            old["save_settings"](path, old_people, couch=old_couch)
            _, _, loaded_pond, order, _ = settings.load_desktop_scene(path)
            self.assertIsNone(loaded_pond)
            self.assertEqual(order, [0, 1, 2])
            backup = path.with_name(path.name + ".habitat-scene-backup")
            _, saved_couch, saved_pond, saved_order, _ = settings.load_desktop_scene(backup)
            self.assertEqual(saved_couch, couch)
            self.assertEqual(saved_pond, pond)
            self.assertEqual(saved_order, [1, 2, 0])

    def test_pond_drag_and_motion_preference_persist(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_pond()
            controller.move_pond(100, 100)
            pond = controller.pond_window
            pond.show()
            QTest.mousePress(pond, Qt.MouseButton.LeftButton, pos=QPoint(300, 115))
            QTest.mouseMove(pond, QPoint(340, 135), delay=1)
            QTest.mouseRelease(pond, Qt.MouseButton.LeftButton, pos=QPoint(340, 135))
            self.assertEqual((controller.pond_settings.x, controller.pond_settings.y), (140, 120))
            controller.set_pond_motion(False)
            self.assertFalse(pond.timer.isActive())
            controller.shutdown()
            restored = self.make_controller(folder)
            self.assertEqual((restored.pond_settings.x, restored.pond_settings.y), (140, 120))
            self.assertFalse(restored.pond_settings.motion)
            self.assertFalse(restored.pond_window.timer.isActive())
            restored.shutdown()

    def test_pond_uses_optional_sit_pose_and_preserves_seat_when_pack_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            manifest_path = root / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["seating"] = {"sit": "sleep"}
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            controller = self.make_controller(folder)
            controller.add_pond()
            controller.move_pond(100, 100)
            controller.settings[0].x, controller.settings[0].y = 240, 180
            self.assertTrue(controller.seat_pond_character(0, "rock"))
            controller.set_pack(0, root)
            self.assertEqual(controller.pond_settings.seats, {"rock": 0})
            self.assertEqual(controller.windows[0].current_sprite.name, "sleep")
            controller.leave_seat(0)
            self.assertFalse(controller.windows[0].seated)
            controller.shutdown()

    def test_scene_order_survives_moving_furniture_and_removing_an_occupant(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_instance()
            controller.add_pond()
            controller.move_pond(100, 100)
            controller.settings[2].x, controller.settings[2].y = 240, 180
            self.assertTrue(controller.seat_pond_character(2, "rock"))
            controller.bring_to_front(0)
            controller.move_pond(120, 120)
            self.assertEqual(controller.z_order, [1, 2, 0])
            controller.remove_instance(0)
            self.assertEqual(controller.pond_settings.seats, {"rock": 1})
            self.assertEqual(controller.z_order, [0, 1])
            controller.shutdown()
            restored = self.make_controller(folder)
            self.assertEqual(restored.pond_settings.seats, {"rock": 1})
            restored.shutdown()

    def test_damaged_pond_or_stacking_does_not_erase_the_rest_of_the_scene(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            people = [settings.InstanceSettings(x=100, y=100), settings.InstanceSettings(x=200, y=200)]
            couch = settings.CouchSettings(x=50, y=50, seats={"left": 0})
            pond = settings.PondSettings(x=100, y=100, seats={"rock": 1})
            settings.save_settings(path, people, couch=couch, pond=pond, z_order=[1, 0])
            data = json.loads(path.read_text(encoding="utf-8"))
            data["pond"]["seats"]["rock"] = {"index": 0, "pack": "example"}
            data["stacking"]["order"] = [0, 0]
            path.write_text(json.dumps(data), encoding="utf-8")
            restored, restored_couch, restored_pond, order, _ = settings.load_desktop_scene(path)
            self.assertEqual(restored, people)
            self.assertEqual(restored_couch, couch)
            self.assertEqual(restored_pond.seats, {})
            self.assertEqual(order, [0, 1])
            data["pond"]["scale"] = 10 ** 500
            path.write_text(json.dumps(data), encoding="utf-8")
            restored, restored_couch, restored_pond, _, _ = settings.load_desktop_scene(path)
            self.assertEqual(restored, people)
            self.assertEqual(restored_couch, couch)
            self.assertIsNone(restored_pond)

    def test_maximum_scene_with_custom_order_and_both_props_remains_recoverable(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            choices = {f"slot_{i:02d}" + "a" * 57: "b" * 64 for i in range(16)}
            people = [settings.InstanceSettings(x=i, y=34, pack="\U0001f31f" * 1024,
                                               wardrobe_pack="example.friend", wardrobe=choices.copy())
                      for i in range(64)]
            couch = settings.CouchSettings(x=100, y=100, seats={"left": 0, "right": 1, "perch": 2})
            pond = settings.PondSettings(x=100, y=300, seats={"rock": 3, "frog": 4})
            order = list(reversed(range(64)))
            settings.save_settings(path, people, couch=couch, pond=pond, z_order=order)
            self.assertLessEqual(path.stat().st_size, settings.MAX_SETTINGS_BYTES)
            self.assertEqual(settings.load_desktop_scene(path), (people, couch, pond, order, True))
            backup = path.with_name(path.name + ".habitat-scene-backup")
            self.assertEqual(settings.load_desktop_scene(backup), (people, couch, pond, order, True))

    def test_oversized_serialized_scene_does_not_overwrite_current_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            settings.save_settings(path, [settings.InstanceSettings(x=123)])
            original = path.read_bytes()
            oversized = [settings.InstanceSettings(pack="\U0001f31f" * 150000)]
            with self.assertRaises(ValueError):
                settings.save_settings(path, oversized, pond=settings.PondSettings(x=100, y=100))
            self.assertEqual(path.read_bytes(), original)
            self.assertFalse(path.with_name(path.name + ".habitat-scene-backup").exists())

    def test_layer_controls_reorder_characters_within_the_same_window_band(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_instance()
            controller.toggle_flag(1, "topmost")
            controller.bring_to_front(0)
            self.assertEqual(controller.z_order, [2, 1, 0])
            controller.send_to_back(0)
            self.assertEqual(controller.z_order, [0, 1, 2])
            controller.shutdown()

    def test_default_perch_depth_survives_until_user_explicitly_changes_order(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            controller.settings[1].x, controller.settings[1].y = 360, 165
            self.assertTrue(controller.seat_character(0, "left"))
            self.assertTrue(controller.seat_character(1, "perch"))
            controller.show_windows = True
            order = []
            with patch.object(controller.windows[0], "raise_", side_effect=lambda: order.append(0)), \
                 patch.object(controller.windows[1], "raise_", side_effect=lambda: order.append(1)):
                controller._raise_companions()
                self.assertEqual(order, [1, 0])
                order.clear()
                controller.bring_to_front(1)
                self.assertEqual(order, [0, 1])
            controller.shutdown()
            restored = self.make_controller(folder)
            self.assertTrue(restored.has_custom_order)
            restored.show_windows = True
            order = []
            with patch.object(restored.windows[0], "raise_", side_effect=lambda: order.append(0)), \
                 patch.object(restored.windows[1], "raise_", side_effect=lambda: order.append(1)):
                restored._raise_companions()
            self.assertEqual(order, [0, 1])
            restored.shutdown()

    def test_standing_and_drag_release_restore_normal_window_order(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.toggle_flag(0, "topmost")
            controller.toggle_flag(1, "topmost")
            controller.add_pond()
            controller.move_pond(100, 100)
            controller.settings[0].x, controller.settings[0].y = 240, 180
            self.assertTrue(controller.seat_pond_character(0, "rock"))
            controller.show_windows = True
            order = []
            with patch.object(controller.windows[0], "raise_", side_effect=lambda: order.append(0)), \
                 patch.object(controller.windows[1], "raise_", side_effect=lambda: order.append(1)):
                controller.leave_seat(0)
                self.assertEqual(order[-2:], [0, 1])
                self.assertTrue(controller.seat_pond_character(0, "rock"))
                window = controller.windows[0]
                window.show()
                order.clear()
                QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
                QTest.mouseMove(window, QPoint(158, 140), delay=1)
                QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
                self.assertEqual(order[-2:], [0, 1])
            controller.shutdown()
