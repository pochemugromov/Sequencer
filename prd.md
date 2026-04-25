# PRD: Python Sequencer Core

## Goal
A headless Python sequencer with 16 fixed steps at a fixed BPM that loops continuously. Exposes a clean API for a GUI to control playback and note parameters. Fires an OSC message (via an injected sender) each time an active step is triggered.

## Features

### Sequencer
- 16 step slots in fixed positions, indexed 0–15
- Fixed BPM, default: 120
- Playback modes: play (looping), pause (freezes position), stop (resets to step 0)
- Step interval calculated from BPM: `60 / BPM` seconds per step (4/4, one step = one 16th note)
- Timing loop runs on a dedicated background thread (`threading` module)

### Note / Step
Each step has the following parameters:

| Parameter | Type    | Range         | Default | Randomizable |
|-----------|---------|---------------|---------|--------------|
| enabled   | bool    | true / false  | false   | No           |
| pitch     | int     | 0–127 (MIDI)  | 60      | Yes          |
| velocity  | int     | 0–127 (MIDI)  | 100     | Yes          |
| pan       | float   | -1.0 to 1.0   | 0.0     | Yes          |

### Randomization (per parameter, per step)
- Each randomizable parameter has an independent `randomize` flag (bool, default: false)
- When `randomize` is true, a new value is generated **every time that step is triggered**
- Two boundary modes (mutually exclusive per parameter):
  - **Range mode:** `min` and `max` values; picks a uniformly random value within the range (int for pitch/velocity, float for pan)
  - **Set mode:** a list of discrete values; picks one value at random from the list
- Boundary defaults when randomize is first enabled: full range for each parameter

### API (public interface)

**Transport**
- `play()` — start or resume playback
- `pause()` — pause at current step
- `stop()` — stop and reset to step 0

**Step control**
- `set_step_enabled(index: int, enabled: bool)`
- `set_step_pitch(index: int, pitch: int)`
- `set_step_velocity(index: int, velocity: int)`
- `set_step_pan(index: int, pan: float)`

**Randomization control**
- `set_randomize(index: int, param: str, enabled: bool)`
- `set_random_range(index: int, param: str, min_val, max_val)`
- `set_random_set(index: int, param: str, values: list)`

**State read**
- `get_step(index: int) -> dict` — returns all current parameters and randomization config for a step
- `get_state() -> dict` — returns full sequencer state (all 16 steps + transport status + BPM)

### OSC Integration
- Sequencer accepts an injected OSC sender object at construction time
- Interface contract: sender must expose `send_note(pitch, velocity, pan)` 
- Sequencer calls `sender.send_note(...)` when a step fires
- Sequencer has no knowledge of UDP, addresses, or Csound internals

## Behaviour
- Disabled steps are silently skipped (no OSC message sent)
- Pause preserves the current step position; play resumes from that position
- Stop resets step position to 0
- Randomized values replace the step's live values each trigger but do not overwrite the stored defaults/base values
- Invalid parameter values (out of range) raise a `ValueError` at the API boundary
- Invalid step index raises an `IndexError`
- BPM is set at construction; not changeable at runtime for now

## Out of Scope (for now)
- Variable BPM / tempo changes during playback
- Multiple simultaneous tracks
- Saving or loading sequences to/from disk
- MIDI output (all output is via OSC only)
- Time signatures other than 4/4 (step count is always 16)
- GUI implementation
- OSC send logic / Csound communication details
- Swing, groove, or per-step timing offsets
- Step probability (chance a step fires)
