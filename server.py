import functools
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import HTTPException

from sequencer import Sequencer
from osc_sender import OSCSender

HOST = "localhost"
PORT = 5000
DEBUG = True
CSOUND_DIR = Path(__file__).resolve().parent / "csound"

_MISSING = object()


class _StubSender:
    def send_note(self, instrument: int, pitch: int, velocity: int, pan: float, delay_mix: float) -> None:
        pass


# ---------------------------------------------------------------------------
# Error handling decorator
# ---------------------------------------------------------------------------

def _handle_sequencer_errors(f):
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except IndexError as e:
            return jsonify({"error": str(e)}), 404
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        except HTTPException:
            raise
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    return wrapper


# ---------------------------------------------------------------------------
# Body helpers
# ---------------------------------------------------------------------------

def _get_body() -> dict:
    return request.get_json(silent=True) or {}


def _require_bool(data: dict, key: str) -> bool:
    val = data.get(key, _MISSING)
    if val is _MISSING:
        raise ValueError(f"Missing required field: '{key}'")
    if not isinstance(val, bool):
        raise ValueError(f"Field '{key}' must be a boolean")
    return val


def _require_int(data: dict, key: str) -> int:
    val = data.get(key, _MISSING)
    if val is _MISSING:
        raise ValueError(f"Missing required field: '{key}'")
    # bool is a subclass of int in Python; JSON true/false must not be accepted as int.
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field '{key}' must be an integer")
    return val


def _require_float_or_int(data: dict, key: str) -> float:
    val = data.get(key, _MISSING)
    if val is _MISSING:
        raise ValueError(f"Missing required field: '{key}'")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"Field '{key}' must be a number")
    return float(val)


def _require_number(data: dict, key: str) -> int | float:
    val = data.get(key, _MISSING)
    if val is _MISSING:
        raise ValueError(f"Missing required field: '{key}'")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"Field '{key}' must be a number")
    return val


def _require_str(data: dict, key: str) -> str:
    val = data.get(key, _MISSING)
    if val is _MISSING:
        raise ValueError(f"Missing required field: '{key}'")
    if not isinstance(val, str):
        raise ValueError(f"Field '{key}' must be a string")
    return val


def _require_list(data: dict, key: str) -> list:
    val = data.get(key, _MISSING)
    if val is _MISSING:
        raise ValueError(f"Missing required field: '{key}'")
    if not isinstance(val, list):
        raise ValueError(f"Field '{key}' must be a list")
    return val


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------

def create_app(sequencer: Sequencer) -> Flask:
    app = Flask(__name__)
    _register_routes(app, sequencer)
    return app


def _register_routes(app: Flask, seq: Sequencer) -> None:

    @app.route("/", methods=["GET"])
    def index():
        return render_template("index.html")

    @app.route("/samples/<path:filename>", methods=["GET"])
    def sample(filename: str):
        return send_from_directory(CSOUND_DIR, filename)

    # --- Transport ---

    @app.route("/play", methods=["POST"])
    @_handle_sequencer_errors
    def play():
        seq.play()
        return jsonify({"status": "ok"})

    @app.route("/pause", methods=["POST"])
    @_handle_sequencer_errors
    def pause():
        seq.pause()
        return jsonify({"status": "ok"})

    @app.route("/stop", methods=["POST"])
    @_handle_sequencer_errors
    def stop():
        seq.stop()
        return jsonify({"status": "ok"})

    @app.route("/bpm", methods=["POST"])
    @_handle_sequencer_errors
    def bpm():
        data = _get_body()
        bpm_val = _require_float_or_int(data, "bpm")
        seq.set_bpm(bpm_val)
        return jsonify({"status": "ok"})

    # --- Track step control ---

    @app.route("/track/<int:instrument>/step/<int:index>/enabled", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_enabled(instrument: int, index: int):
        data = _get_body()
        enabled = _require_bool(data, "enabled")
        seq.set_step_enabled(instrument, index, enabled)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/step/<int:index>/pitch", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_pitch(instrument: int, index: int):
        data = _get_body()
        pitch = _require_int(data, "pitch")
        seq.set_step_pitch(instrument, index, pitch)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/step/<int:index>/velocity", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_velocity(instrument: int, index: int):
        data = _get_body()
        velocity = _require_int(data, "velocity")
        seq.set_step_velocity(instrument, index, velocity)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/step/<int:index>/pan", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_pan(instrument: int, index: int):
        data = _get_body()
        pan = _require_float_or_int(data, "pan")
        seq.set_step_pan(instrument, index, pan)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/step/<int:index>/delay-mix", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_delay_mix(instrument: int, index: int):
        data = _get_body()
        delay_mix = _require_float_or_int(data, "delay_mix")
        seq.set_step_delay_mix(instrument, index, delay_mix)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/reset", methods=["POST"])
    @_handle_sequencer_errors
    def track_reset(instrument: int):
        seq.reset_track(instrument)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/step/<int:index>/trigger", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_trigger(instrument: int, index: int):
        seq.trigger_step(instrument, index)
        return jsonify({"status": "ok"})

    # --- Track randomization ---

    @app.route("/track/<int:instrument>/step/<int:index>/randomize", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_randomize(instrument: int, index: int):
        data = _get_body()
        param = _require_str(data, "param")
        enabled = _require_bool(data, "enabled")
        seq.set_randomize(instrument, index, param, enabled)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/step/<int:index>/random-range", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_random_range(instrument: int, index: int):
        data = _get_body()
        param = _require_str(data, "param")
        min_val = _require_number(data, "min")
        max_val = _require_number(data, "max")
        seq.set_random_range(instrument, index, param, min_val, max_val)
        return jsonify({"status": "ok"})

    @app.route("/track/<int:instrument>/step/<int:index>/random-set", methods=["POST"])
    @_handle_sequencer_errors
    def track_step_random_set(instrument: int, index: int):
        data = _get_body()
        param = _require_str(data, "param")
        values = _require_list(data, "values")
        seq.set_random_set(instrument, index, param, values)
        return jsonify({"status": "ok"})

    # --- State ---

    @app.route("/state", methods=["GET"])
    def state():
        return jsonify(seq.get_state())

    @app.route("/instruments", methods=["GET"])
    def instruments():
        return jsonify(seq.get_track_metadata())


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    seq = Sequencer(OSCSender(), bpm=120.0)
    app = create_app(seq)
    app.run(host=HOST, port=PORT, debug=DEBUG)
