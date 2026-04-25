import random
import threading
from typing import Any

from step import Step

_NUM_TRACKS = 4
_NUM_STEPS = 16
_PITCH_BOUNDS = (0, 127)
_VELOCITY_BOUNDS = (0, 127)
_PAN_BOUNDS = (-1.0, 1.0)
_DELAY_MIX_BOUNDS = (0.0, 1.0)
_RANDOMIZABLE_PARAMS: frozenset[str] = frozenset({"pitch", "velocity", "pan", "delay_mix"})
_TRACK_METADATA: tuple[dict, ...] = (
    {"id": 0, "name": "Kick", "short": "K", "sample": "kick.wav", "csound_table": 1, "osc_instrument": 1},
    {"id": 1, "name": "Snare", "short": "S", "sample": "snare.wav", "csound_table": 2, "osc_instrument": 2},
    {"id": 2, "name": "Hi-Hat", "short": "H", "sample": "hat.wav", "csound_table": 3, "osc_instrument": 3},
    {"id": 3, "name": "Crash", "short": "C", "sample": "crash.wav", "csound_table": 4, "osc_instrument": 4},
)


class Sequencer:
    def __init__(self, sender: Any, bpm: float = 120.0) -> None:
        self._validate_bpm(bpm)
        self._bpm = bpm
        self._sender = sender
        self._tracks: list[list[Step]] = [
            [Step() for _ in range(_NUM_STEPS)] for _ in range(_NUM_TRACKS)
        ]
        self._current_step: int = 0
        self._transport: str = "stopped"  # "stopped" | "playing" | "paused"
        self._rng = random.Random()
        self._lock = threading.RLock()
        # _play_event is set while the sequencer is running; cleared on pause/stop.
        self._play_event = threading.Event()
        # _interrupt_event wakes the sleeping timing thread immediately on pause/stop/bpm-change.
        self._interrupt_event = threading.Event()
        self._running = True
        self._thread = threading.Thread(target=self._timing_loop, daemon=True, name="sequencer-timing")
        self._thread.start()

    # -------------------------------------------------------------------------
    # Transport
    # -------------------------------------------------------------------------

    def play(self) -> None:
        with self._lock:
            self._transport = "playing"
            self._interrupt_event.clear()
            self._play_event.set()

    def pause(self) -> None:
        with self._lock:
            self._transport = "paused"
            self._play_event.clear()
            self._interrupt_event.set()

    def stop(self) -> None:
        with self._lock:
            self._transport = "stopped"
            self._play_event.clear()
            self._current_step = 0
            self._interrupt_event.set()

    def set_bpm(self, bpm: float) -> None:
        self._validate_bpm(bpm)
        with self._lock:
            self._bpm = bpm
            # Wake the timing thread so the new interval takes effect immediately.
            self._interrupt_event.set()

    # -------------------------------------------------------------------------
    # Step control
    # -------------------------------------------------------------------------

    def set_step_enabled(self, instrument: int, index: int, enabled: bool) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        with self._lock:
            self._tracks[instrument][index].enabled = enabled

    def set_step_pitch(self, instrument: int, index: int, pitch: int) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        self._validate_pitch(pitch)
        with self._lock:
            self._tracks[instrument][index].pitch = pitch

    def set_step_velocity(self, instrument: int, index: int, velocity: int) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        self._validate_velocity(velocity)
        with self._lock:
            self._tracks[instrument][index].velocity = velocity

    def set_step_pan(self, instrument: int, index: int, pan: float) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        self._validate_pan(pan)
        with self._lock:
            self._tracks[instrument][index].pan = pan

    def set_step_delay_mix(self, instrument: int, index: int, delay_mix: float) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        self._validate_delay_mix(delay_mix)
        with self._lock:
            self._tracks[instrument][index].delay_mix = delay_mix

    def reset_track(self, instrument: int) -> None:
        self._validate_instrument(instrument)
        with self._lock:
            self._tracks[instrument] = [Step() for _ in range(_NUM_STEPS)]

    def trigger_step(self, instrument: int, index: int) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        with self._lock:
            step = self._tracks[instrument][index]
            self._send_step(instrument, step)

    # -------------------------------------------------------------------------
    # Randomization control
    # -------------------------------------------------------------------------

    def set_randomize(self, instrument: int, index: int, param: str, enabled: bool) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        self._validate_param(param)
        with self._lock:
            self._tracks[instrument][index].rand_config_for(param).enabled = enabled

    def set_random_range(self, instrument: int, index: int, param: str, min_val: int | float, max_val: int | float) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        self._validate_param(param)
        self._validate_range_bounds(param, min_val, max_val)
        with self._lock:
            cfg = self._tracks[instrument][index].rand_config_for(param)
            cfg.mode = "range"
            cfg.min_val = min_val
            cfg.max_val = max_val

    def set_random_set(self, instrument: int, index: int, param: str, values: list) -> None:
        self._validate_instrument(instrument)
        self._validate_index(index)
        self._validate_param(param)
        if not values:
            raise ValueError("values list must not be empty")
        with self._lock:
            cfg = self._tracks[instrument][index].rand_config_for(param)
            cfg.mode = "set"
            cfg.values = list(values)

    # -------------------------------------------------------------------------
    # State queries
    # -------------------------------------------------------------------------

    def get_step(self, instrument: int, index: int) -> dict:
        self._validate_instrument(instrument)
        self._validate_index(index)
        with self._lock:
            s = self._tracks[instrument][index]
            return {
                "enabled": s.enabled,
                "pitch": s.pitch,
                "velocity": s.velocity,
                "pan": s.pan,
                "delay_mix": s.delay_mix,
                "randomize": {
                    param: self._rand_config_dict(s.rand_config_for(param))
                    for param in ("pitch", "velocity", "pan", "delay_mix")
                },
            }

    def get_state(self) -> dict:
        with self._lock:
            return {
                "bpm": self._bpm,
                "transport": self._transport,
                "current_step": self._current_step,
                "track_meta": self.get_track_metadata(),
                "tracks": [
                    [self.get_step(i, j) for j in range(_NUM_STEPS)]
                    for i in range(_NUM_TRACKS)
                ],
            }

    def get_track_metadata(self) -> list[dict]:
        return [dict(track) for track in _TRACK_METADATA]

    # -------------------------------------------------------------------------
    # Internal: timing loop
    # -------------------------------------------------------------------------

    def _timing_loop(self) -> None:
        while self._running:
            self._play_event.wait()
            if not self._running:
                break
            with self._lock:
                self._fire_current_step()
                self._advance_step()
            # Sleep for exactly one step interval, but wake immediately if interrupted.
            self._interrupt_event.wait(timeout=60.0 / self._bpm)
            self._interrupt_event.clear()

    def _fire_current_step(self) -> None:
        for instrument, track in enumerate(self._tracks):
            step = track[self._current_step]
            if not step.enabled:
                continue
            self._send_step(instrument, step)

    def _send_step(self, instrument: int, step: Step) -> None:
        pitch = step.resolved_pitch(self._rng)
        velocity = step.resolved_velocity(self._rng)
        pan = step.resolved_pan(self._rng)
        delay_mix = step.resolved_delay_mix(self._rng)
        osc_instrument = _TRACK_METADATA[instrument]["osc_instrument"]
        self._sender.send_note(osc_instrument, pitch, velocity, pan, delay_mix)

    def _advance_step(self) -> None:
        self._current_step = (self._current_step + 1) % _NUM_STEPS

    # -------------------------------------------------------------------------
    # Internal: validation
    # -------------------------------------------------------------------------

    @staticmethod
    def _validate_bpm(bpm: float) -> None:
        if bpm <= 0:
            raise ValueError(f"BPM must be positive, got {bpm}")

    @staticmethod
    def _validate_instrument(instrument: int) -> None:
        if not (0 <= instrument < _NUM_TRACKS):
            raise IndexError(f"Instrument index {instrument} out of range 0–{_NUM_TRACKS - 1}")

    @staticmethod
    def _validate_index(index: int) -> None:
        if not (0 <= index < _NUM_STEPS):
            raise IndexError(f"Step index {index} out of range 0–{_NUM_STEPS - 1}")

    @staticmethod
    def _validate_pitch(pitch: int) -> None:
        lo, hi = _PITCH_BOUNDS
        if not (lo <= pitch <= hi):
            raise ValueError(f"Pitch {pitch} out of range {lo}–{hi}")

    @staticmethod
    def _validate_velocity(velocity: int) -> None:
        lo, hi = _VELOCITY_BOUNDS
        if not (lo <= velocity <= hi):
            raise ValueError(f"Velocity {velocity} out of range {lo}–{hi}")

    @staticmethod
    def _validate_pan(pan: float) -> None:
        lo, hi = _PAN_BOUNDS
        if not (lo <= pan <= hi):
            raise ValueError(f"Pan {pan} out of range {lo}–{hi}")

    @staticmethod
    def _validate_delay_mix(delay_mix: float) -> None:
        lo, hi = _DELAY_MIX_BOUNDS
        if not (lo <= delay_mix <= hi):
            raise ValueError(f"Delay mix {delay_mix} out of range {lo}–{hi}")

    @staticmethod
    def _validate_param(param: str) -> None:
        if param not in _RANDOMIZABLE_PARAMS:
            raise ValueError(f"Unknown param: {param!r}. Must be one of {sorted(_RANDOMIZABLE_PARAMS)}")

    @staticmethod
    def _validate_range_bounds(param: str, min_val: int | float, max_val: int | float) -> None:
        if min_val > max_val:
            raise ValueError(f"min_val {min_val} must be <= max_val {max_val}")
        bounds = {
            "pitch": _PITCH_BOUNDS,
            "velocity": _VELOCITY_BOUNDS,
            "pan": _PAN_BOUNDS,
            "delay_mix": _DELAY_MIX_BOUNDS,
        }[param]
        lo, hi = bounds
        if min_val < lo or max_val > hi:
            raise ValueError(f"Range [{min_val}, {max_val}] exceeds {param} bounds [{lo}, {hi}]")

    @staticmethod
    def _rand_config_dict(cfg: Any) -> dict:
        return {
            "enabled": cfg.enabled,
            "mode": cfg.mode,
            "min": cfg.min_val,
            "max": cfg.max_val,
            "values": list(cfg.values),
        }
