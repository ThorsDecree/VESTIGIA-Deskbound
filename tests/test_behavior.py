import random
import unittest

from deskbound.behavior import ActivitySpec, BehaviorEngine, BehaviorSpec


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
            activities={"paint_nails": ActivitySpec("Paint nails", "nails", 10.0)},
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

    def test_manual_activity_works_with_ambient_off_and_expires(self):
        self.engine.set_frequency(0)
        self.engine.start_activity("paint_nails")
        self.assertEqual(self.engine.pose, "nails")
        self.clock.advance(9.9)
        self.assertEqual(self.engine.update(), "nails")
        self.clock.advance(.2)
        self.assertEqual(self.engine.update(), "stand")

    def test_manual_activity_pauses_for_drag_and_drop(self):
        self.engine.set_frequency(0)
        self.engine.start_activity("paint_nails")
        self.clock.advance(3)
        self.engine.handle("drag_start")
        self.clock.advance(20)
        self.assertEqual(self.engine.update(), "dangle")
        self.engine.handle("drag_end")
        self.clock.advance(1)
        self.assertEqual(self.engine.update(), "nails")
        self.clock.advance(6.9)
        self.assertEqual(self.engine.update(), "nails")
        self.clock.advance(.2)
        self.assertEqual(self.engine.update(), "stand")

    def test_late_tick_accounts_for_time_after_reaction_ends(self):
        self.engine.set_frequency(0)
        self.engine.start_activity("paint_nails")
        self.clock.advance(3)
        self.engine.handle("click")
        self.clock.advance(5)
        self.assertEqual(self.engine.update(), "nails")
        self.clock.advance(3.1)
        self.assertEqual(self.engine.update(), "stand")

    def test_very_late_tick_finishes_activity_after_reaction(self):
        self.engine.set_frequency(0)
        self.engine.start_activity("paint_nails")
        self.clock.advance(3)
        self.engine.handle("click")
        self.clock.advance(27)
        self.assertEqual(self.engine.update(), "stand")

    def test_starting_during_reaction_queues_and_stop_keeps_reaction(self):
        self.engine.set_frequency(0)
        self.engine.handle("click")
        self.engine.start_activity("paint_nails")
        self.assertEqual(self.engine.pose, "wink")
        self.clock.advance(1)
        self.assertEqual(self.engine.update(), "nails")
        self.engine.handle("drag_start")
        self.engine.stop_activity()
        self.assertEqual(self.engine.pose, "dangle")
        self.engine.handle("drag_end")
        self.clock.advance(1)
        self.assertEqual(self.engine.update(), "stand")

    def test_unknown_activity_does_not_change_current_state(self):
        self.engine.start_activity("paint_nails")
        with self.assertRaises(KeyError):
            self.engine.start_activity("unknown")
        self.assertEqual(self.engine.pose, "nails")


if __name__ == "__main__":
    unittest.main()
