import sys
import os
import json
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sequencer import Sequencer
from server import create_app


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

class MockSender:
    def __init__(self):
        self.calls: list[tuple] = []

    def send_note(self, instrument, pitch, velocity, pan, delay_mix):
        self.calls.append((instrument, pitch, velocity, pan, delay_mix))


class _BaseServerTest(unittest.TestCase):
    def setUp(self):
        self.sender = MockSender()
        self.seq = Sequencer(self.sender, bpm=120.0)
        self.client = create_app(self.seq).test_client()

    def post_json(self, url: str, body: dict):
        return self.client.post(url, json=body)

    def get(self, url: str):
        return self.client.get(url)

    def _json(self, response) -> dict:
        return json.loads(response.data)


# ---------------------------------------------------------------------------
# Transport endpoints
# ---------------------------------------------------------------------------

class TestTransportEndpoints(_BaseServerTest):

    def test_play_returns_ok(self):
        r = self.client.post("/play")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self._json(r), {"status": "ok"})

    def test_pause_returns_ok(self):
        r = self.client.post("/pause")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self._json(r), {"status": "ok"})

    def test_stop_returns_ok(self):
        r = self.client.post("/stop")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self._json(r), {"status": "ok"})

    def test_play_starts_sequencer(self):
        self.client.post("/play")
        self.assertEqual(self.seq.get_state()["transport"], "playing")
        self.seq.stop()

    def test_pause_stops_sequencer(self):
        self.client.post("/play")
        self.client.post("/pause")
        self.assertEqual(self.seq.get_state()["transport"], "paused")

    def test_stop_resets_position(self):
        self.client.post("/play")
        self.client.post("/stop")
        self.assertEqual(self.seq.get_state()["transport"], "stopped")
        self.assertEqual(self.seq.get_state()["current_step"], 0)


# ---------------------------------------------------------------------------
# HTML route
# ---------------------------------------------------------------------------

class TestHtmlRoute(_BaseServerTest):

    def test_index_returns_html_interface(self):
        r = self.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Mini Step Sequencer", r.data)
        self.assertIn(b"static/css/styles.css", r.data)
        self.assertIn(b"static/js/app.js", r.data)


# ---------------------------------------------------------------------------
# Sample assets
# ---------------------------------------------------------------------------

class TestSampleAssets(_BaseServerTest):

    def test_sample_route_serves_kick_wav(self):
        r = self.get("/samples/kick.wav")
        try:
            self.assertEqual(r.status_code, 200)
            self.assertGreater(len(r.data), 100)
        finally:
            r.close()

    def test_sample_route_missing_file_returns_404(self):
        r = self.get("/samples/missing.wav")
        self.assertEqual(r.status_code, 404)


# ---------------------------------------------------------------------------
# BPM endpoint
# ---------------------------------------------------------------------------

class TestBpmEndpoint(_BaseServerTest):

    def test_bpm_sets_bpm(self):
        r = self.post_json("/bpm", {"bpm": 90})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self._json(r), {"status": "ok"})
        self.assertEqual(self.seq.get_state()["bpm"], 90.0)

    def test_bpm_accepts_float(self):
        r = self.post_json("/bpm", {"bpm": 140.5})
        self.assertEqual(r.status_code, 200)
        self.assertAlmostEqual(self.seq.get_state()["bpm"], 140.5)

    def test_bpm_zero_returns_400(self):
        r = self.post_json("/bpm", {"bpm": 0})
        self.assertEqual(r.status_code, 400)

    def test_bpm_negative_returns_400(self):
        r = self.post_json("/bpm", {"bpm": -1})
        self.assertEqual(r.status_code, 400)

    def test_bpm_missing_field_returns_400(self):
        r = self.post_json("/bpm", {})
        self.assertEqual(r.status_code, 400)

    def test_bpm_bool_rejected_returns_400(self):
        r = self.post_json("/bpm", {"bpm": True})
        self.assertEqual(r.status_code, 400)


# ---------------------------------------------------------------------------
# Track step control endpoints
# ---------------------------------------------------------------------------

class TestStepControlEndpoints(_BaseServerTest):

    def test_enabled_sets_step(self):
        r = self.post_json("/track/0/step/3/enabled", {"enabled": True})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(self.seq.get_step(0, 3)["enabled"])

    def test_enabled_on_different_tracks(self):
        self.post_json("/track/0/step/0/enabled", {"enabled": True})
        self.post_json("/track/1/step/0/enabled", {"enabled": False})
        self.assertTrue(self.seq.get_step(0, 0)["enabled"])
        self.assertFalse(self.seq.get_step(1, 0)["enabled"])

    def test_pitch_sets_step(self):
        r = self.post_json("/track/0/step/5/pitch", {"pitch": 72})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.seq.get_step(0, 5)["pitch"], 72)

    def test_velocity_sets_step(self):
        r = self.post_json("/track/0/step/7/velocity", {"velocity": 64})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.seq.get_step(0, 7)["velocity"], 64)

    def test_pan_sets_step(self):
        r = self.post_json("/track/0/step/0/pan", {"pan": -0.5})
        self.assertEqual(r.status_code, 200)
        self.assertAlmostEqual(self.seq.get_step(0, 0)["pan"], -0.5)

    def test_pan_accepts_integer_zero(self):
        r = self.post_json("/track/0/step/0/pan", {"pan": 0})
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(self.seq.get_step(0, 0)["pan"], float)
        self.assertEqual(self.seq.get_step(0, 0)["pan"], 0.0)

    def test_delay_mix_sets_step(self):
        r = self.post_json("/track/0/step/2/delay-mix", {"delay_mix": 0.75})
        self.assertEqual(r.status_code, 200)
        self.assertAlmostEqual(self.seq.get_step(0, 2)["delay_mix"], 0.75)

    def test_delay_mix_accepts_integer_zero(self):
        r = self.post_json("/track/0/step/0/delay-mix", {"delay_mix": 0})
        self.assertEqual(r.status_code, 200)
        self.assertIsInstance(self.seq.get_step(0, 0)["delay_mix"], float)
        self.assertEqual(self.seq.get_step(0, 0)["delay_mix"], 0.0)

    def test_delay_mix_out_of_range_returns_400(self):
        r = self.post_json("/track/0/step/0/delay-mix", {"delay_mix": 1.5})
        self.assertEqual(r.status_code, 400)

    def test_track_3_accessible(self):
        r = self.post_json("/track/3/step/15/pitch", {"pitch": 48})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.seq.get_step(3, 15)["pitch"], 48)


# ---------------------------------------------------------------------------
# Track reset endpoint
# ---------------------------------------------------------------------------

class TestTrackResetEndpoint(_BaseServerTest):

    def test_track_reset_restores_defaults(self):
        self.seq.set_step_enabled(1, 0, True)
        self.seq.set_step_pitch(1, 0, 88)
        self.seq.set_step_velocity(1, 0, 33)
        self.seq.set_step_pan(1, 0, -0.5)
        self.seq.set_step_delay_mix(1, 0, 0.8)
        self.seq.set_randomize(1, 0, "pitch", True)

        r = self.client.post("/track/1/reset")

        self.assertEqual(r.status_code, 200)
        self.assertEqual(self._json(r), {"status": "ok"})
        step = self.seq.get_step(1, 0)
        self.assertFalse(step["enabled"])
        self.assertEqual(step["pitch"], 60)
        self.assertEqual(step["velocity"], 100)
        self.assertEqual(step["pan"], 0.0)
        self.assertEqual(step["delay_mix"], 0.0)
        self.assertFalse(step["randomize"]["pitch"]["enabled"])

    def test_track_reset_does_not_reset_other_tracks(self):
        self.seq.set_step_enabled(2, 0, True)
        self.seq.set_step_pitch(2, 0, 72)

        r = self.client.post("/track/1/reset")

        self.assertEqual(r.status_code, 200)
        self.assertTrue(self.seq.get_step(2, 0)["enabled"])
        self.assertEqual(self.seq.get_step(2, 0)["pitch"], 72)

    def test_track_reset_invalid_instrument_returns_404(self):
        r = self.client.post("/track/4/reset")
        self.assertEqual(r.status_code, 404)


# ---------------------------------------------------------------------------
# Randomization endpoints
# ---------------------------------------------------------------------------

class TestRandomizationEndpoints(_BaseServerTest):

    def test_randomize_sets_enabled(self):
        r = self.post_json("/track/0/step/2/randomize", {"param": "pitch", "enabled": True})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(self.seq.get_step(0, 2)["randomize"]["pitch"]["enabled"])

    def test_random_range_sets_range(self):
        r = self.post_json("/track/0/step/1/random-range", {"param": "velocity", "min": 40, "max": 80})
        self.assertEqual(r.status_code, 200)
        rand = self.seq.get_step(0, 1)["randomize"]["velocity"]
        self.assertEqual(rand["mode"], "range")
        self.assertEqual(rand["min"], 40)
        self.assertEqual(rand["max"], 80)

    def test_random_set_sets_values(self):
        r = self.post_json("/track/0/step/4/random-set", {"param": "pan", "values": [-0.5, 0.0, 0.5]})
        self.assertEqual(r.status_code, 200)
        rand = self.seq.get_step(0, 4)["randomize"]["pan"]
        self.assertEqual(rand["mode"], "set")
        self.assertEqual(rand["values"], [-0.5, 0.0, 0.5])

    def test_random_range_with_float_bounds(self):
        r = self.post_json("/track/0/step/0/random-range", {"param": "pan", "min": -0.5, "max": 0.5})
        self.assertEqual(r.status_code, 200)
        rand = self.seq.get_step(0, 0)["randomize"]["pan"]
        self.assertAlmostEqual(rand["min"], -0.5)
        self.assertAlmostEqual(rand["max"], 0.5)


# ---------------------------------------------------------------------------
# State endpoint
# ---------------------------------------------------------------------------

class TestStateEndpoint(_BaseServerTest):

    def test_state_returns_200(self):
        r = self.get("/state")
        self.assertEqual(r.status_code, 200)

    def test_state_shape(self):
        r = self.get("/state")
        data = self._json(r)
        self.assertIn("bpm", data)
        self.assertIn("transport", data)
        self.assertIn("current_step", data)
        self.assertIn("track_meta", data)
        self.assertIn("tracks", data)
        self.assertEqual(data["track_meta"][0]["name"], "Kick")
        self.assertEqual(data["track_meta"][0]["sample"], "kick.wav")
        self.assertEqual(data["track_meta"][3]["name"], "Crash")
        self.assertEqual(len(data["tracks"]), 4)
        for track in data["tracks"]:
            self.assertEqual(len(track), 16)
            self.assertIn("delay_mix", track[0])

    def test_instruments_returns_csound_mapping(self):
        r = self.get("/instruments")
        self.assertEqual(r.status_code, 200)
        data = self._json(r)
        self.assertEqual(len(data), 4)
        self.assertEqual(data[0]["osc_instrument"], 1)
        self.assertEqual(data[0]["csound_table"], 1)
        self.assertEqual(data[3]["sample"], "crash.wav")

    def test_trigger_step_sends_osc_message(self):
        self.seq.set_step_pitch(2, 4, 77)
        self.seq.set_step_velocity(2, 4, 66)
        r = self.client.post("/track/2/step/4/trigger")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.sender.calls, [(3, 77, 66, 0.0, 0.0)])

    def test_state_reflects_mutations(self):
        self.seq.set_step_pitch(1, 0, 72)
        r = self.get("/state")
        data = self._json(r)
        self.assertEqual(data["tracks"][1][0]["pitch"], 72)

    def test_state_bpm(self):
        r = self.get("/state")
        self.assertEqual(self._json(r)["bpm"], 120.0)

    def test_state_transport_stopped_initially(self):
        r = self.get("/state")
        self.assertEqual(self._json(r)["transport"], "stopped")


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestErrorHandling(_BaseServerTest):

    def test_out_of_range_step_index_returns_404(self):
        r = self.post_json("/track/0/step/16/pitch", {"pitch": 60})
        self.assertEqual(r.status_code, 404)

    def test_out_of_range_step_index_has_error_key(self):
        r = self.post_json("/track/0/step/16/pitch", {"pitch": 60})
        self.assertIn("error", self._json(r))

    def test_invalid_instrument_returns_404(self):
        r = self.post_json("/track/4/step/0/pitch", {"pitch": 60})
        self.assertEqual(r.status_code, 404)

    def test_negative_instrument_returns_404(self):
        r = self.post_json("/track/-1/step/0/pitch", {"pitch": 60})
        self.assertEqual(r.status_code, 404)

    def test_invalid_instrument_has_error_key(self):
        r = self.post_json("/track/4/step/0/pitch", {"pitch": 60})
        self.assertIn("error", self._json(r))

    def test_non_integer_url_segment_returns_404(self):
        r = self.post_json("/track/0/step/foo/pitch", {"pitch": 60})
        self.assertEqual(r.status_code, 404)

    def test_missing_field_returns_400(self):
        r = self.post_json("/track/0/step/0/pitch", {})
        self.assertEqual(r.status_code, 400)

    def test_missing_field_has_error_key(self):
        r = self.post_json("/track/0/step/0/pitch", {})
        self.assertIn("error", self._json(r))

    def test_wrong_type_returns_400(self):
        r = self.post_json("/track/0/step/0/pitch", {"pitch": "sixty"})
        self.assertEqual(r.status_code, 400)

    def test_bool_rejected_as_int_pitch(self):
        r = self.post_json("/track/0/step/0/pitch", {"pitch": True})
        self.assertEqual(r.status_code, 400)

    def test_bool_rejected_as_int_velocity(self):
        r = self.post_json("/track/0/step/0/velocity", {"velocity": True})
        self.assertEqual(r.status_code, 400)

    def test_sequencer_value_error_returns_400(self):
        r = self.post_json("/track/0/step/0/pitch", {"pitch": 999})
        self.assertEqual(r.status_code, 400)

    def test_sequencer_value_error_has_error_key(self):
        r = self.post_json("/track/0/step/0/pitch", {"pitch": 999})
        self.assertIn("error", self._json(r))

    def test_unexpected_error_returns_500(self):
        with patch.object(self.seq, "set_step_pitch", side_effect=RuntimeError("boom")):
            r = self.post_json("/track/0/step/0/pitch", {"pitch": 60})
        self.assertEqual(r.status_code, 500)

    def test_unexpected_error_has_error_key(self):
        with patch.object(self.seq, "set_step_pitch", side_effect=RuntimeError("boom")):
            r = self.post_json("/track/0/step/0/pitch", {"pitch": 60})
        self.assertIn("error", self._json(r))

    def test_no_body_returns_400_for_step_endpoints(self):
        r = self.client.post("/track/0/step/0/pitch")
        self.assertEqual(r.status_code, 400)

    def test_negative_step_index_returns_404(self):
        r = self.post_json("/track/0/step/-1/pitch", {"pitch": 60})
        self.assertEqual(r.status_code, 404)


if __name__ == "__main__":
    unittest.main()
