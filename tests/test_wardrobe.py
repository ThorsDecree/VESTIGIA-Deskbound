import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication, QMenu
except ImportError:
    QApplication = None

from deskbound.packs import PackError, load_pack
from deskbound.resources import example_pack_path

if QApplication is not None:
    from deskbound.gui.controller import DesktopController
    from deskbound.gui.window import CompanionWindow
    from deskbound.settings import InstanceSettings, load_settings


def make_pack(folder):
    root = Path(folder) / "custom"
    shutil.copytree(example_pack_path(), root)
    path = root / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["sprites"]["scarf_layer"] = {"file": "sprites/scarf-test.png", "origin": [128, 240]}
    layer = QImage(256, 256, QImage.Format.Format_ARGB32)
    layer.fill(Qt.GlobalColor.transparent)
    painter = QPainter(layer)
    painter.fillRect(0, 0, 10, 10, QColor("magenta"))
    painter.end()
    layer.save(str(root / "sprites/scarf-test.png"))
    data["wardrobe"] = {
        "outfit": {"label": "Outfit", "layer": "front", "options": {
            "scarf": {"label": "Cozy scarf", "frames": {"stand": "scarf_layer", "wink": "scarf_layer"}}
        }}
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return root, data


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class WardrobeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_slot_rejects_missing_or_misregistered_pose_art(self):
        with tempfile.TemporaryDirectory() as folder:
            root, data = make_pack(folder)
            manifest = root / "manifest.json"
            for frames, origin in (({"stand": "missing"}, [128, 240]),
                                   ({"missing": "scarf_layer"}, [128, 240]),
                                   ({"sign": "scarf_layer"}, [151, 260]),
                                   ({"stand": "scarf_layer"}, [127, 240])):
                data["wardrobe"]["outfit"]["options"]["scarf"]["frames"] = frames
                data["sprites"]["scarf_layer"]["origin"] = origin
                manifest.write_text(json.dumps(data), encoding="utf-8")
                with self.subTest(frames=frames, origin=origin), self.assertRaises(PackError):
                    load_pack(root)

    def test_malformed_wardrobe_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root, data = make_pack(folder)
            manifest = root / "manifest.json"
            valid = data["wardrobe"]["outfit"]
            cases = [[], {"bad slot": valid}, {"outfit": {**valid, "layer": "middle"}},
                     {"outfit": {**valid, "label": "Bad\nlabel"}},
                     {"outfit": {**valid, "options": {}}},
                     {"outfit": {**valid, "options": {"a": {"label": "A", "frames": {}}}}},
                     {f"slot_{i}": valid for i in range(17)}]
            for wardrobe in cases:
                data["wardrobe"] = wardrobe
                manifest.write_text(json.dumps(data), encoding="utf-8")
                with self.subTest(wardrobe=wardrobe), self.assertRaises(PackError):
                    load_pack(root)

    def test_cropped_overlay_is_registered_and_drawn_within_the_base_canvas(self):
        with tempfile.TemporaryDirectory() as folder:
            root, data = make_pack(folder)
            layer = QImage(10, 10, QImage.Format.Format_ARGB32)
            layer.fill(QColor("magenta"))
            layer.save(str(root / "sprites/scarf-test.png"))
            # With the base origin at (128, 240), this places the crop at (110, 180).
            data["sprites"]["scarf_layer"]["origin"] = [18, 60]
            (root / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
            pack = load_pack(root)
            item = InstanceSettings(x=300, y=400)
            item.wardrobe_pack, item.wardrobe = pack.id, {"outfit": "scarf"}
            window = CompanionWindow(pack, item, lambda: None, timer=False)
            window.show()
            self.assertEqual(window.grab().toImage().pixelColor(115, 185), QColor("magenta"))
            self.assertEqual((window.x(), window.y()), (172, 160))
            window.close()

    def test_behind_layers_are_occluded_by_the_character(self):
        with tempfile.TemporaryDirectory() as folder:
            root, data = make_pack(folder)
            overlay = QImage(10, 10, QImage.Format.Format_ARGB32)
            overlay.fill(QColor("magenta"))
            overlay.save(str(root / "sprites/scarf-test.png"))
            data["sprites"]["scarf_layer"]["origin"] = [18, 60]
            data["wardrobe"]["outfit"]["layer"] = "behind"
            (root / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
            pack = load_pack(root)
            item = InstanceSettings(x=300, y=400)
            item.wardrobe_pack, item.wardrobe = pack.id, {"outfit": "scarf"}
            window = CompanionWindow(pack, item, lambda: None, timer=False)
            window.show()
            self.assertEqual(window.grab().toImage().pixelColor(115, 185), QColor("#e8b852"))
            window.close()

    def test_real_liora_pack_can_add_a_cropped_overlay(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "liora"
            shutil.copytree(Path(__file__).resolve().parents[1] / "packs" / "liora-draft", root)
            manifest = root / "manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            overlay = QImage(600, 600, QImage.Format.Format_ARGB32)
            overlay.fill(QColor("magenta"))
            overlay.save(str(root / "sprites/wardrobe-test.png"))
            data["sprites"]["wardrobe_test"] = {"file": "sprites/wardrobe-test.png", "origin": [527, 1143]}
            data["wardrobe"] = {"prop": {"label": "Prop", "layer": "front", "options": {
                "test": {"label": "Test", "frames": {"stand": "wardrobe_test"}}
            }}}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            pack = load_pack(root)
            self.assertEqual(pack.wardrobe["prop"].options["test"].frames["stand"], "wardrobe_test")

    def test_selected_layer_follows_animation_and_hides_for_unmapped_poses(self):
        with tempfile.TemporaryDirectory() as folder:
            root, _ = make_pack(folder)
            pack = load_pack(root)
            now = [0.0]
            item = InstanceSettings(x=300, y=400)
            item.wardrobe_pack = pack.id
            item.wardrobe = {"outfit": "scarf"}
            window = CompanionWindow(pack, item, lambda: None, timer=False, clock=lambda: now[0])
            window.show()
            self.app.processEvents()
            self.assertEqual(window.grab().toImage().pixelColor(5, 5), QColor("magenta"))
            now[0] = 4.1
            window._tick()
            self.assertEqual(window.current_sprite.name, "wink")
            self.assertEqual(window.grab().toImage().pixelColor(5, 5), QColor("magenta"))
            window.show_pose("sign")
            self.assertEqual(window.grab().toImage().pixelColor(5, 5).alpha(), 0)
            self.assertEqual((window.x(), window.y()), (150, 140))
            window.close()

    def test_menu_selects_and_restores_wardrobe_per_companion(self):
        with tempfile.TemporaryDirectory() as folder:
            root, _ = make_pack(folder)
            settings_path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, settings_path, pack_override=root,
                                           use_tray=False, show_windows=False)
            controller.add_instance()
            controller.menu = QMenu()
            controller._rebuild_menu()
            companions = [a.menu() for a in controller.menu.actions() if a.menu() and " #" in a.text()]
            wardrobe = next(a.menu() for a in companions[1].actions() if a.text() == "Wardrobe")
            outfit = next(a.menu() for a in wardrobe.actions() if a.text() == "Outfit")
            next(a for a in outfit.actions() if a.text() == "Cozy scarf").trigger()
            self.assertEqual(controller.settings[0].wardrobe, {})
            self.assertEqual(controller.settings[1].wardrobe, {"outfit": "scarf"})
            self.assertEqual(load_settings(settings_path)[1].wardrobe, {"outfit": "scarf"})
            controller.shutdown()
            restored = DesktopController(self.app, settings_path, use_tray=False, show_windows=False)
            self.assertEqual(restored.settings[1].wardrobe, {"outfit": "scarf"})
            restored.menu = QMenu()
            restored._rebuild_menu()
            companions = [a.menu() for a in restored.menu.actions() if a.menu() and " #" in a.text()]
            wardrobe = next(a.menu() for a in companions[1].actions() if a.text() == "Wardrobe")
            outfit = next(a.menu() for a in wardrobe.actions() if a.text() == "Outfit")
            self.assertTrue(next(a for a in outfit.actions() if a.text() == "Cozy scarf").isChecked())
            next(a for a in outfit.actions() if a.text() == "None").trigger()
            self.assertEqual(load_settings(settings_path)[1].wardrobe, {})
            restored.shutdown()

    def test_pip_can_wear_an_outfit_and_hold_a_prop_at_the_same_time(self):
        with tempfile.TemporaryDirectory() as folder:
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            window = controller.windows[0]
            controller.set_wardrobe(0, "outfit", "violet_sweater")
            controller.set_wardrobe(0, "prop", "star_wand")
            window.show()
            rendered = window.grab().toImage()
            self.assertEqual(rendered.pixelColor(100, 185), QColor("#7950a4"))
            self.assertEqual(rendered.pixelColor(30, 84), QColor("#ffdc6d"))
            self.assertEqual(load_settings(controller.path)[0].wardrobe,
                             {"outfit": "violet_sweater", "prop": "star_wand"})
            controller.shutdown()

    def test_switching_character_packs_does_not_apply_a_previous_characters_clothes(self):
        with tempfile.TemporaryDirectory() as folder:
            root, data = make_pack(folder)
            data["id"] = "example.different"
            (root / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
            controller = DesktopController(self.app, Path(folder) / "settings.json",
                                           use_tray=False, show_windows=False)
            controller.set_wardrobe(0, "outfit", "violet_sweater")
            controller.set_pack(0, root)
            self.assertEqual(controller.settings[0].wardrobe, {})
            self.assertIsNone(controller.settings[0].wardrobe_pack)
            controller.set_wardrobe(0, "outfit", "scarf")
            self.assertEqual(load_settings(controller.path)[0].wardrobe_pack, "example.different")
            controller.shutdown()

    def test_command_line_pack_override_clears_previous_pack_wardrobe(self):
        with tempfile.TemporaryDirectory() as folder:
            root, data = make_pack(folder)
            data["id"] = "example.different"
            (root / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.set_wardrobe(0, "outfit", "violet_sweater")
            controller.shutdown()
            switched = DesktopController(self.app, path, pack_override=root, use_tray=False, show_windows=False)
            self.assertEqual(switched.settings[0].wardrobe, {})
            switched.set_pack(0, "example")
            self.assertEqual(switched.settings[0].wardrobe, {})
            switched.shutdown()

    def test_invalid_saved_wardrobe_does_not_erase_companion_position(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"schema": 1, "instances": [{"x": 12, "y": 34}],
                                        "wardrobe": [{"pack": "example.friend", "choices": {"outfit": []}}]}),
                            encoding="utf-8")
            item = load_settings(path)[0]
            self.assertEqual((item.x, item.y, item.wardrobe), (12, 34, {}))

    def test_missing_pack_fallback_cannot_overwrite_its_saved_wardrobe(self):
        with tempfile.TemporaryDirectory() as folder:
            root, data = make_pack(folder)
            data["id"] = "example.temporarily-missing"
            (root / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, pack_override=root,
                                           use_tray=False, show_windows=False)
            controller.set_wardrobe(0, "outfit", "scarf")
            controller.shutdown()
            away = root.with_name("temporarily-away")
            root.rename(away)
            fallback = DesktopController(self.app, path, use_tray=False, show_windows=False)
            fallback.menu = QMenu()
            fallback._rebuild_menu()
            companion = next(a.menu() for a in fallback.menu.actions() if a.text().endswith(" #1"))
            self.assertNotIn("Wardrobe", [a.text() for a in companion.actions()])
            with self.assertRaises(ValueError):
                fallback.set_wardrobe(0, "outfit", "violet_sweater")
            self.assertEqual(load_settings(path)[0].wardrobe, {"outfit": "scarf"})
            fallback.shutdown()
            away.rename(root)
            restored = DesktopController(self.app, path, use_tray=False, show_windows=False)
            self.assertEqual(restored.settings[0].wardrobe, {"outfit": "scarf"})
            self.assertEqual(restored.windows[0].pack.id, "example.temporarily-missing")
            restored.shutdown()

    def test_reserved_fields_in_instance_rows_cannot_inject_wardrobe_state(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"schema": 1, "instances": [{
                "x": 12, "y": 34, "wardrobe_pack": "org.vestigia.example-pip", "wardrobe": []
            }]}), encoding="utf-8")
            item = load_settings(path)[0]
            self.assertEqual((item.x, item.y), (12, 34))
            self.assertEqual(item.wardrobe, {})
            self.assertIsNone(item.wardrobe_pack)


if __name__ == "__main__":
    unittest.main()
