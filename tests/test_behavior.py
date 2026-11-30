import random
import unittest

from deskbound.behavior import BehaviorEngine, BehaviorSpec


class Clock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class BehaviorTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.spec = BehaviorSpec(
            default="stand", click=("wink", "giggle", "sign"),
            drag="dangle", drop="land", hover="wink",
            idle=(("nap", 1, 10.0),), idle_after=5.0,
            reaction_seconds=1.0,
        )
        self.engine = BehaviorEngine(self.spec, clock=self.clock, rng=random.Random(7))

    def test_repeated_clicks_escalate_then_reset(self):
        self.engine.handle("click")
        self.assertEqual(self.engine.pose, "wink")
        self.engine.handle("click")
        self.assertEqual(self.engine.pose, "giggle")
        self.engine.handle("click")
        self.assertEqual(self.engine.pose, "sign")
        self.clock.advance(4)
        self.engine.handle("click")
        self.assertEqual(self.engine.pose, "wink")

    def test_reaction_pauses_and_resumes_ambient_activity(self):
        self.clock.advance(5)
        self.engine.update()
        self.assertEqual(self.engine.pose, "nap")
        self.clock.advance(3)
        self.engine.handle("click")
        self.assertEqual(self.engine.pose, "wink")
        self.clock.advance(1)
        self.engine.update()
        self.assertEqual(self.engine.pose, "nap")
        self.clock.advance(6.9)
        self.engine.update()
        self.assertEqual(self.engine.pose, "nap")
        self.clock.advance(.2)
        self.engine.update()
        self.assertEqual(self.engine.pose, "stand")

    def test_drag_pose_persists_until_drop(self):
        self.engine.handle("drag_start")
        self.clock.advance(60)
        self.engine.update()
        self.assertEqual(self.engine.pose, "dangle")
        self.engine.handle("drag_end")
        self.assertEqual(self.engine.pose, "land")
        self.clock.advance(1.1)
        self.engine.update()
        self.assertEqual(self.engine.pose, "stand")

    def test_ambient_frequency_can_be_disabled(self):
        self.engine.set_frequency(0)
        self.clock.advance(1000)
        self.engine.update()
        self.assertEqual(self.engine.pose, "stand")


if __name__ == "__main__":
    unittest.main()
