import os
import json
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.window import CompanionWindow
    from deskbound.packs import load_pack
    from deskbound.resources import example_pack_path
    from deskbound.settings import InstanceSettings


def make_animated_pack(folder):
    root = Path(folder) / "animated"
    shutil.copytree(example_pack_path(), root)
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["animations"] = {
        "stand": [{"sprite": "stand", "duration": 0.5},
                  {"sprite": "sign", "duration": 0.5}]
    }
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return load_pack(root)


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.pack = load_pack(example_pack_path())

    def test_changing_pose_keeps_anchor_and_updates_image(self):
        instance = InstanceSettings(x=300, y=400)
        window = CompanionWindow(self.pack, instance, lambda: None, timer=False)
        old = window.current_sprite
        window.show_pose("sign")
        self.assertNotEqual(window.current_sprite.name, old.name)
        self.assertEqual((instance.x, instance.y), (300, 400))
        self.assertEqual(window.x() + window.current_sprite.origin[0], 300)
        self.assertEqual(window.y() + window.current_sprite.origin[1], 400)
        window.close()

    def test_click_triggers_reaction(self):
        instance = InstanceSettings(x=300, y=400)
        window = CompanionWindow(self.pack, instance, lambda: None, timer=False)
        window.show()
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
        self.assertEqual(window.engine.pose, "wink")
        window.close()

    def test_drag_moves_anchor_and_release_reacts(self):
        instance = InstanceSettings(x=300, y=400)
        window = CompanionWindow(self.pack, instance, lambda: None, timer=False)
        window.show()
        QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
        QTest.mouseMove(window, QPoint(158, 140), delay=1)
        self.assertEqual(window.engine.pose, "dangle")
        self.assertEqual((instance.x, instance.y), (330, 420))
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
        self.assertEqual(window.engine.pose, "land")
        window.close()

    def test_drag_reaction_can_animate_without_blocking_relocation(self):
        with tempfile.TemporaryDirectory() as folder:
            pack = make_animated_pack(folder)
            pack.animations["dangle"] = (("sign", 1.0), ("dangle", 3.0))
            instance = InstanceSettings(x=300, y=400)
            window = CompanionWindow(pack, instance, lambda: None, timer=False)
            window.show()
            QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
            QTest.mouseMove(window, QPoint(158, 140), delay=1)
            self.assertEqual(window.engine.pose, "dangle")
            self.assertEqual(window.current_sprite.name, "sign")
            self.assertEqual((instance.x, instance.y), (330, 420))
            QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
            self.assertEqual(window.engine.pose, "land")
            window.close()

    def test_liora_nails_and_protest_use_the_actual_pack(self):
        pack = load_pack(Path(__file__).resolve().parents[1] / "packs" / "liora-draft")
        now = [0.0]
        instance = InstanceSettings(x=300, y=400, frequency=0)
        window = CompanionWindow(pack, instance, lambda: None, timer=False, clock=lambda: now[0])
        window.show()
        window.engine.start_activity("paint_nails")
        window.show_pose(window.engine.pose)
        self.assertEqual(window.current_sprite.name, "nails")
        now[0] = 1.1
        window._tick()
        self.assertEqual(window.current_sprite.name, "nails_detail")
        QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(120, 120))
        QTest.mouseMove(window, QPoint(150, 140), delay=1)
        self.assertEqual(window.current_sprite.name, "dangle_protest")
        self.assertEqual((instance.x, instance.y), (330, 420))
        now[0] = 2.4
        window._tick()
        self.assertEqual(window.current_sprite.name, "dangle")
        now[0] = 6.4
        window._tick()
        self.assertEqual(window.current_sprite.name, "dangle_protest")
        instance.motion = False
        window.show_pose(window.engine.pose)
        self.assertEqual(window.current_sprite.name, "dangle")
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(150, 140))
        now[0] += 1.8
        window._tick()
        self.assertEqual(window.current_sprite.name, "nails")
        window.close()


    def test_high_resolution_art_uses_declared_display_ratio(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "pack"
            shutil.copytree(example_pack_path(), root)
            path = root / "manifest.json"
            manifest = json.loads(path.read_text(encoding="utf-8"))
            manifest["pixel_ratio"] = 2
            path.write_text(json.dumps(manifest), encoding="utf-8")
            pack = load_pack(root)
            instance = InstanceSettings(x=300, y=400)
            window = CompanionWindow(pack, instance, lambda: None, timer=False)
            self.assertEqual((window.width(), window.height()), (128, 128))
            self.assertEqual((window.x(), window.y()), (236, 280))
            window.close()

    def test_animated_frames_keep_the_world_anchor_and_survive_layout_refresh(self):
        import inspect
        self.assertIn("clock", inspect.signature(CompanionWindow).parameters)
        with tempfile.TemporaryDirectory() as folder:
            pack = make_animated_pack(folder)
            now = [0.0]
            instance = InstanceSettings(x=300, y=400)
            window = CompanionWindow(pack, instance, lambda: None, timer=False, clock=lambda: now[0])
            self.assertEqual(window.current_sprite.name, "stand")
            now[0] = 0.6
            window._tick()
            self.assertEqual(window.current_sprite.name, "sign")
            self.assertEqual((window.x(), window.y()), (150, 140))
            instance.scale = 2
            window.show_pose(window.engine.pose)
            self.assertEqual(window.current_sprite.name, "sign")
            self.assertEqual((window.x(), window.y()), (0, -120))
            now[0] = 1.1
            window._tick()
            self.assertEqual(window.current_sprite.name, "stand")
            self.assertEqual((window.x(), window.y()), (44, -80))
            window.close()

    def test_reactions_interrupt_animation_then_the_idle_pose_restarts(self):
        import inspect
        self.assertIn("clock", inspect.signature(CompanionWindow).parameters)
        with tempfile.TemporaryDirectory() as folder:
            now = [0.0]
            window = CompanionWindow(make_animated_pack(folder), InstanceSettings(x=300, y=400),
                                     lambda: None, timer=False, clock=lambda: now[0])
            window.show()
            now[0] = 0.6
            window._tick()
            self.assertEqual(window.current_sprite.name, "sign")
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
            self.assertEqual(window.engine.pose, "wink")
            self.assertEqual(window.current_sprite.name, "wink")
            now[0] = 2.2
            window._tick()
            self.assertEqual(window.current_sprite.name, "stand")
            now[0] = 2.8
            window._tick()
            self.assertEqual(window.current_sprite.name, "sign")
            QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
            QTest.mouseMove(window, QPoint(158, 140), delay=1)
            self.assertEqual(window.current_sprite.name, "dangle")
            now[0] = 4.0
            window._tick()
            self.assertEqual(window.current_sprite.name, "dangle")
            QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
            self.assertEqual(window.current_sprite.name, "land")
            window.close()

    def test_motion_off_keeps_reactions_but_disables_frame_playback(self):
        import inspect
        self.assertIn("motion", inspect.signature(InstanceSettings).parameters)
        self.assertIn("clock", inspect.signature(CompanionWindow).parameters)
        with tempfile.TemporaryDirectory() as folder:
            now = [0.0]
            window = CompanionWindow(make_animated_pack(folder), InstanceSettings(x=300, y=400, motion=False),
                                     lambda: None, timer=False, clock=lambda: now[0])
            window.show()
            now[0] = 0.6
            window._tick()
            self.assertEqual(window.current_sprite.name, "stand")
            QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
            self.assertEqual(window.current_sprite.name, "wink")
            window.close()

if __name__ == "__main__":
    unittest.main()
