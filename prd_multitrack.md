# PRD: Multi-Instrument Sequencer (4 Tracks)

## Goal
Extend the existing single-instrument sequencer to support 4 independent step tracks that share a single transport. Update the HTTP server accordingly.

## Changes to Sequencer Core

### Structure
- `Sequencer` now owns 4 tracks, indexed 0–3 internally (1–4 in OSC messages)
- Each track has its own 16 independent steps with the same per-step parameters and randomization config as before (pitch, velocity, pan)
- A single BPM, a single timing thread, and a single transport state (play/pause/stop) are shared across all 4 tracks
- On each step tick, all 4 tracks are evaluated — any enabled step on any track fires its OSC message

### OSC Message Change
- `sender.send_note(instrument, pitch, velocity, pan)` — `instrument` is the new first argument
- `instrument` value: `1–4` (track index + 1); `0` means silence and is never sent by the sequencer
- Disabled steps produce no OSC call (unchanged behaviour)

### Updated API

All existing step-control and randomization methods gain an `instrument` parameter as the first argument:

**Step control**
- `set_step_enabled(instrument: int, index: int, enabled: bool)`
- `set_step_pitch(instrument: int, index: int, pitch: int)`
- `set_step_velocity(instrument: int, index: int, velocity: int)`
- `set_step_pan(instrument: int, index: int, pan: float)`

**Randomization control**
- `set_randomize(instrument: int, index: int, param: str, enabled: bool)`
- `set_random_range(instrument: int, index: int, param: str, min_val, max_val)`
- `set_random_set(instrument: int, index: int, param: str, values: list)`

**State read**
- `get_step(instrument: int, index: int) -> dict`
- `get_state() -> dict` — now returns all 4 tracks; structure: `{"bpm": 120, "transport": "stopped", "tracks": [[ ...16 steps... ], ...]}`

**Transport (unchanged)**
- `play()`, `pause()`, `stop()` — apply to all tracks simultaneously

### Validation
- `instrument` must be 0–3; raises `ValueError` if out of range
- All existing step index and parameter validation unchanged

## Changes to HTTP Server

### URL Structure
All step and randomization endpoints now include `<instrument>` (0-indexed) in the path:

**Step control**
- `POST /track/<instrument>/step/<index>/enabled`
- `POST /track/<instrument>/step/<index>/pitch`
- `POST /track/<instrument>/step/<index>/velocity`
- `POST /track/<instrument>/step/<index>/pan`

**Randomization**
- `POST /track/<instrument>/step/<index>/randomize`
- `POST /track/<instrument>/step/<index>/random-range`
- `POST /track/<instrument>/step/<index>/random-set`

**Transport (unchanged)**
- `POST /play`, `POST /pause`, `POST /stop`

**State (unchanged URL, updated response)**
- `GET /state` — returns full state for all 4 tracks

### Error handling
- Invalid instrument index → 404 with `{"error": "invalid instrument index"}`
- All existing error behaviour unchanged

## Out of Scope (for now)
- Per-instrument BPM or independent transport
- Muting or soloing individual instruments
- Copying steps between instruments
- Per-instrument BPM
- More or fewer than 4 instruments