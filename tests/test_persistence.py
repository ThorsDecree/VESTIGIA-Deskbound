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


if __name__ == "__main__":
    unittest.main()
