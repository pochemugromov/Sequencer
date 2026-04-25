import sys
import os
import time
import unittest
import random

# Allow imports from the project root regardless of working directory.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from random_config import RandomConfig
from step import Step
from sequencer import Sequencer


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------

class MockSender:
    def __init__(self):
        self.calls: list[tuple] = []

    def send_note(self, instrument, pitch, velocity, pan, delay_mix):
        self.calls.append((instrument, pitch, velocity, pan, delay_mix))


def make_sequencer(bpm: float = 120.0) -> tuple[Sequencer, MockSender]:
    sender = MockSender()
    seq = Sequencer(sender, bpm=bpm)
    return seq, sender


# ---------------------------------------------------------------------------
# RandomConfig tests
# ---------------------------------------------------------------------------

class TestRandomConfig(unittest.TestCase):

    def test_resolve_range_int(self):
        cfg = RandomConfig(enabled=True, mode="range", min_val=10, max_val=20)
        rng = random.Random(42)
        for _ in range(50):
            v = cfg.resolve(rng)
            self.assertIsInstance(v, int)
            self.assertGreaterEqual(v, 10)
            self.assertLessEqual(v, 20)

    def test_resolve_range_float(self):
        cfg = RandomConfig(enabled=True, mode="range", min_val=-1.0, max_val=1.0)
        rng = random.Random(42)
        for _ in range(50):
            v = cfg.resolve(rng)
            self.assertIsInstance(v, float)
            self.assertGreaterEqual(v, -1.0)
            self.assertLessEqual(v, 1.0)

    def test_resolve_set(self):
        choices = [10, 20, 30]
        cfg = RandomConfig(enabled=True, mode="set", values=choices)
        rng = random.Random(42)
        for _ in range(50):
            v = cfg.resolve(rng)
            self.assertIn(v, choices)

    def test_defaults(self):
        cfg = RandomConfig()
        self.assertFalse(cfg.enabled)
        self.assertEqual(cfg.mode, "range")


# ---------------------------------------------------------------------------
# Step tests
# ---------------------------------------------------------------------------

class TestStep(unittest.TestCase):

    def test_defaults(self):
        s = Step()
        self.assertFalse(s.enabled)
        self.assertEqual(s.pitch, 60)
        self.assertEqual(s.velocity, 100)
        self.assertEqual(s.pan, 0.0)
        self.assertEqual(s.delay_mix, 0.0)

    def test_rand_config_for_routing(self):
        s = Step()
        self.assertIs(s.rand_config_for("pitch"), s.pitch_rand)
        self.assertIs(s.rand_config_for("velocity"), s.velocity_rand)
        self.assertIs(s.rand_config_for("pan"), s.pan_rand)
        self.assertIs(s.rand_config_for("delay_mix"), s.delay_mix_rand)

    def test_rand_config_for_unknown_param(self):
        s = Step()
        with self.assertRaises(ValueError):
            s.rand_config_for("timbre")

    def test_default_rand_config_ranges(self):
        s = Step()
        self.assertEqual(s.pitch_rand.min_val, 0)
        self.assertEqual(s.pitch_rand.max_val, 127)
        self.assertEqual(s.velocity_rand.min_val, 0)
        self.assertEqual(s.velocity_rand.max_val, 127)
        self.assertEqual(s.pan_rand.min_val, -1.0)
        self.assertEqual(s.pan_rand.max_val, 1.0)
        self.assertEqual(s.delay_mix_rand.min_val, 0.0)
        self.assertEqual(s.delay_mix_rand.max_val, 1.0)

    def test_resolved_returns_base_when_disabled(self):
        s = Step(pitch=64, velocity=80, pan=0.5, delay_mix=0.3)
        rng = random.Random()
        self.assertEqual(s.resolved_pitch(rng), 64)
        self.assertEqual(s.resolved_velocity(rng), 80)
        self.assertEqual(s.resolved_pan(rng), 0.5)
        self.assertAlmostEqual(s.resolved_delay_mix(rng), 0.3)

    def test_resolved_does_not_overwrite_base_values(self):
        s = Step(pitch=64, velocity=80, pan=0.5, delay_mix=0.3)
        s.pitch_rand.enabled = True
        s.velocity_rand.enabled = True
        s.pan_rand.enabled = True
        s.delay_mix_rand.enabled = True
        rng = random.Random(1)
        for _ in range(20):
            s.resolved_pitch(rng)
            s.resolved_velocity(rng)
            s.resolved_pan(rng)
            s.resolved_delay_mix(rng)
        self.assertEqual(s.pitch, 64)
        self.assertEqual(s.velocity, 80)
        self.assertEqual(s.pan, 0.5)
        self.assertAlmostEqual(s.delay_mix, 0.3)

    def test_resolved_pitch_randomized(self):
        s = Step(pitch=64)
        s.pitch_rand.enabled = True
        rng = random.Random(1)
        results = {s.resolved_pitch(rng) for _ in range(50)}
        # Multiple distinct values should be generated.
        self.assertGreater(len(results), 1)

    def test_each_step_has_independent_rand_configs(self):
        # Dataclass default_factory must produce a new instance per step.
        s1, s2 = Step(), Step()
        self.assertIsNot(s1.pitch_rand, s2.pitch_rand)


# ---------------------------------------------------------------------------
# Sequencer — validation tests
# ---------------------------------------------------------------------------

class TestSequencerValidation(unittest.TestCase):

    def setUp(self):
        self.seq, _ = make_sequencer()

    def test_invalid_bpm(self):
        with self.assertRaises(ValueError):
            Sequencer(MockSender(), bpm=0)
        with self.assertRaises(ValueError):
            Sequencer(MockSender(), bpm=-10)

    def test_invalid_instrument_raises_index_error(self):
        with self.assertRaises(IndexError):
            self.seq.set_step_enabled(-1, 0, True)
        with self.assertRaises(IndexError):
            self.seq.set_step_enabled(4, 0, True)

    def test_invalid_index_raises_index_error(self):
        for method, extra in [
            (self.seq.set_step_enabled, (True,)),
            (self.seq.set_step_pitch, (60,)),
            (self.seq.set_step_velocity, (100,)),
            (self.seq.set_step_pan, (0.0,)),
            (self.seq.set_step_delay_mix, (0.5,)),
            (self.seq.set_randomize, ("pitch", True)),
            (self.seq.set_random_range, ("pitch", 0, 127)),
            (self.seq.set_random_set, ("pitch", [60])),
            (self.seq.get_step, ()),
        ]:
            with self.assertRaises(IndexError, msg=f"{method.__name__} should raise IndexError"):
                method(0, -1, *extra)
            with self.assertRaises(IndexError, msg=f"{method.__name__} should raise IndexError"):
                method(0, 16, *extra)

    def test_pitch_out_of_range(self):
        with self.assertRaises(ValueError):
            self.seq.set_step_pitch(0, 0, -1)
        with self.assertRaises(ValueError):
            self.seq.set_step_pitch(0, 0, 128)

    def test_velocity_out_of_range(self):
        with self.assertRaises(ValueError):
            self.seq.set_step_velocity(0, 0, -1)
        with self.assertRaises(ValueError):
            self.seq.set_step_velocity(0, 0, 128)

    def test_pan_out_of_range(self):
        with self.assertRaises(ValueError):
            self.seq.set_step_pan(0, 0, -1.1)
        with self.assertRaises(ValueError):
            self.seq.set_step_pan(0, 0, 1.1)

    def test_delay_mix_out_of_range(self):
        with self.assertRaises(ValueError):
            self.seq.set_step_delay_mix(0, 0, -0.1)
        with self.assertRaises(ValueError):
            self.seq.set_step_delay_mix(0, 0, 1.1)

    def test_unknown_param_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.seq.set_randomize(0, 0, "timbre", True)
        with self.assertRaises(ValueError):
            self.seq.set_random_range(0, 0, "timbre", 0, 10)
        with self.assertRaises(ValueError):
            self.seq.set_random_set(0, 0, "timbre", [1])

    def test_random_range_min_gt_max(self):
        with self.assertRaises(ValueError):
            self.seq.set_random_range(0, 0, "pitch", 100, 50)

    def test_random_range_out_of_param_bounds(self):
        with self.assertRaises(ValueError):
            self.seq.set_random_range(0, 0, "pitch", 0, 200)
        with self.assertRaises(ValueError):
            self.seq.set_random_range(0, 0, "pan", -2.0, 0.0)

    def test_random_set_empty_list(self):
        with self.assertRaises(ValueError):
            self.seq.set_random_set(0, 0, "pitch", [])


# ---------------------------------------------------------------------------
# Sequencer — step mutation tests
# ---------------------------------------------------------------------------

class TestSequencerStepMutation(unittest.TestCase):

    def setUp(self):
        self.seq, _ = make_sequencer()

    def test_set_step_enabled(self):
        self.seq.set_step_enabled(0, 3, True)
        self.assertTrue(self.seq.get_step(0, 3)["enabled"])

    def test_set_step_enabled_on_different_tracks(self):
        self.seq.set_step_enabled(0, 0, True)
        self.seq.set_step_enabled(1, 0, False)
        self.assertTrue(self.seq.get_step(0, 0)["enabled"])
        self.assertFalse(self.seq.get_step(1, 0)["enabled"])

    def test_set_step_pitch(self):
        self.seq.set_step_pitch(0, 5, 72)
        self.assertEqual(self.seq.get_step(0, 5)["pitch"], 72)

    def test_set_step_velocity(self):
        self.seq.set_step_velocity(0, 7, 64)
        self.assertEqual(self.seq.get_step(0, 7)["velocity"], 64)

    def test_set_step_pan(self):
        self.seq.set_step_pan(0, 0, -0.5)
        self.assertEqual(self.seq.get_step(0, 0)["pan"], -0.5)

    def test_set_step_delay_mix(self):
        self.seq.set_step_delay_mix(0, 0, 0.75)
        self.assertAlmostEqual(self.seq.get_step(0, 0)["delay_mix"], 0.75)

    def test_set_randomize(self):
        self.seq.set_randomize(0, 2, "pitch", True)
        self.assertTrue(self.seq.get_step(0, 2)["randomize"]["pitch"]["enabled"])

    def test_set_random_range(self):
        self.seq.set_random_range(0, 1, "velocity", 40, 80)
        r = self.seq.get_step(0, 1)["randomize"]["velocity"]
        self.assertEqual(r["mode"], "range")
        self.assertEqual(r["min"], 40)
        self.assertEqual(r["max"], 80)

    def test_set_random_set(self):
        self.seq.set_random_set(0, 4, "pan", [-0.5, 0.0, 0.5])
        r = self.seq.get_step(0, 4)["randomize"]["pan"]
        self.assertEqual(r["mode"], "set")
        self.assertEqual(r["values"], [-0.5, 0.0, 0.5])

    def test_tracks_are_independent(self):
        self.seq.set_step_pitch(0, 0, 48)
        self.seq.set_step_pitch(1, 0, 60)
        self.seq.set_step_pitch(2, 0, 72)
        self.seq.set_step_pitch(3, 0, 84)
        self.assertEqual(self.seq.get_step(0, 0)["pitch"], 48)
        self.assertEqual(self.seq.get_step(1, 0)["pitch"], 60)
        self.assertEqual(self.seq.get_step(2, 0)["pitch"], 72)
        self.assertEqual(self.seq.get_step(3, 0)["pitch"], 84)


# ---------------------------------------------------------------------------
# Sequencer — state query tests
# ---------------------------------------------------------------------------

class TestSequencerStateQueries(unittest.TestCase):

    def setUp(self):
        self.seq, _ = make_sequencer()

    def test_get_step_shape(self):
        step = self.seq.get_step(0, 0)
        self.assertIn("enabled", step)
        self.assertIn("pitch", step)
        self.assertIn("velocity", step)
        self.assertIn("pan", step)
        self.assertIn("delay_mix", step)
        self.assertIn("randomize", step)
        for param in ("pitch", "velocity", "pan", "delay_mix"):
            r = step["randomize"][param]
            self.assertIn("enabled", r)
            self.assertIn("mode", r)
            self.assertIn("min", r)
            self.assertIn("max", r)
            self.assertIn("values", r)

    def test_get_step_defaults(self):
        step = self.seq.get_step(0, 0)
        self.assertFalse(step["enabled"])
        self.assertEqual(step["pitch"], 60)
        self.assertEqual(step["velocity"], 100)
        self.assertEqual(step["pan"], 0.0)
        self.assertEqual(step["delay_mix"], 0.0)
        self.assertFalse(step["randomize"]["pitch"]["enabled"])

    def test_get_state_shape(self):
        state = self.seq.get_state()
        self.assertIn("bpm", state)
        self.assertIn("transport", state)
        self.assertIn("current_step", state)
        self.assertIn("track_meta", state)
        self.assertIn("tracks", state)
        self.assertEqual(state["track_meta"][0]["sample"], "kick.wav")
        self.assertEqual(state["track_meta"][3]["osc_instrument"], 4)
        self.assertEqual(len(state["tracks"]), 4)
        for track in state["tracks"]:
            self.assertEqual(len(track), 16)

    def test_get_state_bpm(self):
        seq, _ = make_sequencer(bpm=90)
        self.assertEqual(seq.get_state()["bpm"], 90.0)

    def test_transport_string_stopped_initially(self):
        self.assertEqual(self.seq.get_state()["transport"], "stopped")

    def test_transport_string_playing(self):
        self.seq.play()
        self.assertEqual(self.seq.get_state()["transport"], "playing")
        self.seq.stop()

    def test_transport_string_paused(self):
        self.seq.play()
        self.seq.pause()
        self.assertEqual(self.seq.get_state()["transport"], "paused")
        self.seq.stop()

    def test_get_state_returns_independent_copy(self):
        # Mutating the returned dict must not affect internal state.
        state = self.seq.get_state()
        state["tracks"][0][0]["pitch"] = 999
        self.assertEqual(self.seq.get_step(0, 0)["pitch"], 60)


# ---------------------------------------------------------------------------
# Sequencer — BPM tests
# ---------------------------------------------------------------------------

class TestSequencerBpm(unittest.TestCase):

    def test_set_bpm_updates_bpm(self):
        seq, _ = make_sequencer(bpm=120.0)
        seq.set_bpm(90.0)
        self.assertEqual(seq.get_state()["bpm"], 90.0)

    def test_set_bpm_zero_raises(self):
        seq, _ = make_sequencer()
        with self.assertRaises(ValueError):
            seq.set_bpm(0)

    def test_set_bpm_negative_raises(self):
        seq, _ = make_sequencer()
        with self.assertRaises(ValueError):
            seq.set_bpm(-10)


# ---------------------------------------------------------------------------
# Sequencer — transport behaviour tests
# ---------------------------------------------------------------------------

class TestSequencerTransport(unittest.TestCase):

    def test_stop_resets_position_to_zero(self):
        seq, sender = make_sequencer(bpm=6000)
        seq.set_step_enabled(0, 0, True)
        seq.play()
        time.sleep(0.05)
        seq.stop()
        self.assertEqual(seq.get_state()["current_step"], 0)
        self.assertEqual(seq.get_state()["transport"], "stopped")

    def test_pause_preserves_position(self):
        seq, _ = make_sequencer(bpm=6000)
        seq.set_step_enabled(0, 0, True)
        seq.play()
        time.sleep(0.05)
        seq.pause()
        pos_after_pause = seq.get_state()["current_step"]
        time.sleep(0.1)
        pos_after_wait = seq.get_state()["current_step"]
        self.assertEqual(pos_after_pause, pos_after_wait)
        self.assertEqual(seq.get_state()["transport"], "paused")

    def test_play_resumes_from_paused_position(self):
        seq, sender = make_sequencer(bpm=6000)
        # Enable all steps on track 0 so OSC fires every step.
        for i in range(16):
            seq.set_step_enabled(0, i, True)
        seq.play()
        time.sleep(0.1)
        seq.pause()
        calls_at_pause = len(sender.calls)
        self.assertGreater(calls_at_pause, 0)
        seq.play()
        time.sleep(0.1)
        seq.stop()
        self.assertGreater(len(sender.calls), calls_at_pause)

    def test_disabled_steps_do_not_fire_osc(self):
        seq, sender = make_sequencer(bpm=6000)
        # All steps disabled by default; none should fire.
        seq.play()
        time.sleep(0.15)
        seq.stop()
        self.assertEqual(sender.calls, [])

    def test_enabled_steps_fire_osc(self):
        seq, sender = make_sequencer(bpm=6000)
        seq.set_step_enabled(0, 0, True)
        seq.play()
        time.sleep(0.15)
        seq.stop()
        self.assertGreater(len(sender.calls), 0)

    def test_osc_fires_with_correct_values(self):
        seq, sender = make_sequencer(bpm=6000)
        seq.set_step_enabled(0, 0, True)
        seq.set_step_pitch(0, 0, 72)
        seq.set_step_velocity(0, 0, 64)
        seq.set_step_pan(0, 0, 0.5)
        seq.set_step_delay_mix(0, 0, 0.25)
        seq.play()
        time.sleep(0.02)
        seq.stop()
        self.assertGreater(len(sender.calls), 0)
        instrument, pitch, velocity, pan, delay_mix = sender.calls[0]
        self.assertEqual(instrument, 1)  # track 0 → instrument 1
        self.assertEqual(pitch, 72)
        self.assertEqual(velocity, 64)
        self.assertAlmostEqual(pan, 0.5)
        self.assertAlmostEqual(delay_mix, 0.25)

    def test_trigger_step_sends_current_step_values(self):
        seq, sender = make_sequencer()
        seq.set_step_pitch(3, 2, 70)
        seq.set_step_velocity(3, 2, 80)
        seq.set_step_pan(3, 2, -0.25)
        seq.set_step_delay_mix(3, 2, 0.5)

        seq.trigger_step(3, 2)

        self.assertEqual(sender.calls, [(4, 70, 80, -0.25, 0.5)])

    def test_multiple_tracks_fire_independently(self):
        seq, sender = make_sequencer(bpm=6000)
        seq.set_step_enabled(0, 0, True)
        seq.set_step_enabled(2, 0, True)
        seq.play()
        time.sleep(0.02)
        seq.stop()
        instruments_fired = {call[0] for call in sender.calls}
        self.assertIn(1, instruments_fired)  # track 0 → instrument 1
        self.assertIn(3, instruments_fired)  # track 2 → instrument 3

    def test_randomized_values_stay_within_range(self):
        seq, sender = make_sequencer(bpm=6000)
        seq.set_step_enabled(0, 0, True)
        seq.set_randomize(0, 0, "pitch", True)
        seq.set_random_range(0, 0, "pitch", 60, 72)
        seq.set_randomize(0, 0, "pan", True)
        seq.set_randomize(0, 0, "delay_mix", True)
        seq.play()
        time.sleep(0.15)
        seq.stop()
        for _inst, pitch, _vel, pan, delay_mix in sender.calls:
            self.assertGreaterEqual(pitch, 60)
            self.assertLessEqual(pitch, 72)
            self.assertGreaterEqual(pan, -1.0)
            self.assertLessEqual(pan, 1.0)
            self.assertGreaterEqual(delay_mix, 0.0)
            self.assertLessEqual(delay_mix, 1.0)


if __name__ == "__main__":
    unittest.main()
