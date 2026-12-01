import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMenu
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.controller import DesktopController
    from deskbound.resources import example_pack_path
    from deskbound.settings import load_couch_settings, load_settings


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class CouchControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_controller(self, folder):
        return DesktopController(self.app, Path(folder) / "settings.json", use_tray=False, show_windows=False)

    def test_a_couch_can_be_added_to_a_scene(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            self.assertTrue(callable(getattr(controller, "add_couch", None)))
            controller.add_couch()
            self.assertIsNotNone(controller.couch_window)
            controller.shutdown()

    def test_seated_crew_moves_with_couch_and_restores_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_instance()
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            controller.settings[1].x, controller.settings[1].y = 360, 165
            controller.settings[2].x, controller.settings[2].y = 700, 500
            self.assertTrue(controller.seat_character(0, "left"))
            self.assertTrue(controller.seat_character(1, "perch"))
            controller.move_couch(180, 140)
            self.assertEqual([(i.x, i.y) for i in controller.settings], [(310, 290), (440, 205), (700, 500)])
            controller.shutdown()
            restored = self.make_controller(folder)
            self.assertEqual(restored.couch_settings.seats, {"left": 0, "perch": 1})
            self.assertEqual([(i.x, i.y) for i in restored.settings], [(310, 290), (440, 205), (700, 500)])
            self.assertEqual((restored.couch_settings.x, restored.couch_settings.y), (180, 140))
            restored.shutdown()

    def test_spots_are_opt_in_close_by_and_not_shared(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            controller.settings[1].x, controller.settings[1].y = 700, 500
            self.assertFalse(controller.seat_character(1, "left"))
            self.assertEqual(controller.couch_settings.seats, {})
            self.assertTrue(controller.seat_character(0, "left"))
            controller.settings[1].x, controller.settings[1].y = 230, 250
            self.assertFalse(controller.seat_character(1, "left"))
            self.assertEqual(controller.couch_settings.seats, {"left": 0})
            controller.menu = QMenu()
            controller._rebuild_menu()
            companion = next(a.menu() for a in controller.menu.actions() if a.text().endswith(" #2"))
            seats = next(a.menu() for a in companion.actions() if a.text() == "Sit or perch")
            self.assertFalse(next(a for a in seats.actions() if a.text().startswith("Left cushion")).isEnabled())
            self.assertIn("standing art", next(a.text() for a in seats.actions() if a.text().startswith("Right cushion")))
            controller.shutdown()

    def test_couch_drag_moves_and_saves_occupied_spots(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            couch = controller.couch_window
            couch.show()
            QTest.mousePress(couch, Qt.MouseButton.LeftButton, pos=QPoint(50, 120))
            QTest.mouseMove(couch, QPoint(90, 140), delay=1)
            QTest.mouseRelease(couch, Qt.MouseButton.LeftButton, pos=QPoint(90, 140))
            self.assertEqual((controller.couch_settings.x, controller.couch_settings.y), (140, 120))
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (270, 270))
            saved = load_couch_settings(controller.path, load_settings(controller.path))
            self.assertEqual((saved.x, saved.y), (140, 120))
            controller.shutdown()

    def test_dragging_a_seated_character_stands_them_up(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            window = controller.windows[0]
            window.show()
            QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
            QTest.mouseMove(window, QPoint(158, 140), delay=1)
            QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
            self.assertEqual(controller.couch_settings.seats, {})
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (260, 270))
            controller.move_couch(120, 110)
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (260, 270))
            controller.shutdown()

    def test_removing_an_earlier_companion_keeps_the_seat_with_its_owner(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_instance()
            controller.add_instance()
            target = controller.settings[2]
            controller.add_couch()
            controller.move_couch(100, 100)
            target.x, target.y = 490, 250
            self.assertTrue(controller.seat_character(2, "right"))
            controller.remove_instance(0)
            controller.move_couch(120, 120)
            self.assertIs(controller.settings[1], target)
            self.assertEqual(controller.couch_settings.seats, {"right": 1})
            self.assertEqual((target.x, target.y), (510, 270))
            controller.shutdown()

    def test_pack_seating_pose_and_frequency_resume_on_standing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            manifest_path = root / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["seating"] = {"sit": "sleep", "perch": "sign"}
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            controller = self.make_controller(folder)
            controller.set_pack(0, root)
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            self.assertEqual(controller.windows[0].current_sprite.name, "sleep")
            controller.set_frequency(0, 2)
            self.assertEqual(controller.windows[0].engine.frequency, 0)
            controller.leave_couch(0)
            self.assertEqual(controller.windows[0].engine.frequency, 2)
            self.assertEqual(controller.couch_settings.seats, {})
            controller.shutdown()

    def test_seated_windows_remain_above_couch_without_changing_saved_topmost(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.toggle_flag(0, "topmost")
            self.assertFalse(controller.settings[0].topmost)
            self.assertFalse(bool(controller.windows[0].windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            self.assertFalse(controller.settings[0].topmost)
            self.assertTrue(bool(controller.windows[0].windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
            controller.toggle_flag(0, "topmost")
            controller.toggle_flag(0, "topmost")
            self.assertTrue(bool(controller.windows[0].windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
            controller.leave_couch(0)
            self.assertFalse(bool(controller.windows[0].windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
            self.assertFalse(controller.settings[0].topmost)
            controller.shutdown()

    def test_pack_override_preserves_existing_couch_occupant(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            controller.shutdown()
            restored = DesktopController(self.app, Path(folder) / "settings.json",
                                         pack_override=example_pack_path(), use_tray=False, show_windows=False)
            self.assertEqual(restored.couch_settings.seats, {"left": 0})
            self.assertTrue(restored.windows[0].seated)
            restored.shutdown()

    def test_couch_scale_keeps_occupants_attached_and_remove_releases_them(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            controller.set_couch_scale(2)
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (360, 400))
            controller.remove_couch()
            self.assertFalse(controller.windows[0].seated)
            self.assertIsNone(controller.couch_settings)
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (360, 400))
            controller.shutdown()

    def test_showing_an_offscreen_occupant_keeps_the_seat_anchor(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            right = self.app.primaryScreen().availableGeometry().right()
            controller.move_couch(right - 40, 100)
            anchor = (right + 90, 250)
            controller.show_windows = True
            controller.toggle_visibility(0)
            controller.toggle_visibility(0)
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), anchor)
            self.assertEqual(controller.couch_settings.seats, {"left": 0})
            controller.shutdown()

    def test_dragging_releases_temporary_topmost_after_drag_finishes(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.toggle_flag(0, "topmost")
            controller.add_couch()
            controller.move_couch(100, 100)
            controller.settings[0].x, controller.settings[0].y = 230, 250
            self.assertTrue(controller.seat_character(0, "left"))
            window = controller.windows[0]
            window.show()
            QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
            QTest.mouseMove(window, QPoint(158, 140), delay=1)
            self.assertTrue(bool(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
            QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
            self.assertEqual((controller.settings[0].x, controller.settings[0].y), (260, 270))
            self.assertFalse(bool(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
            controller.shutdown()

    def test_partially_visible_couch_stays_put_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            screen = self.app.primaryScreen().availableGeometry()
            x, y = screen.left() - 10, screen.top() + 100
            controller = self.make_controller(folder)
            controller.add_couch()
            controller.move_couch(x, y)
            controller.shutdown()
            restored = self.make_controller(folder)
            self.assertEqual((restored.couch_settings.x, restored.couch_settings.y), (x, y))
            restored.shutdown()

    def test_couch_move_and_scale_keep_all_seat_coordinates_valid(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = self.make_controller(folder)
            controller.add_couch()
            controller.move_couch(999700, 100)
            self.assertNotEqual(controller.couch_settings.x, 999700)
            controller.move_couch(999500, 100)
            self.assertEqual(controller.couch_settings.x, 999500)
            controller.set_couch_scale(2)
            self.assertEqual(controller.couch_settings.scale, 1)
            controller.shutdown()


if __name__ == "__main__":
    unittest.main()
