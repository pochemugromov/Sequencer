# Python Sequencer Core

## What This Is
A headless 16-step sequencer library in Python. No GUI, no audio. Exposes an API for transport control and per-step parameter/randomization management. Fires OSC messages via an injected sender on each active step.

## Tech Stack
- Python 3.12+
- `threading` for the timing loop
- No external dependencies beyond the standard library
- OSC sender is injected — no OSC library imported in the sequencer itself

## Architecture
- `Sequencer` — main class; owns transport state, the step array, and the timing thread
- `Step` — dataclass representing one step's parameters and randomization config
- `RandomConfig` — small dataclass per parameter: `enabled`, `mode` (range | set), `min`/`max` or `values`
- Sequencer receives an OSC sender at `__init__` via dependency injection; calls `sender.send_note(pitch, velocity, pan)`
- Timing loop: dedicated daemon thread; sleeps `60 / BPM` seconds between steps

## Code Style
- Type hints on all public methods
- snake_case for functions and variables, PascalCase for classes
- Dataclasses (`@dataclass`) for `Step` and `RandomConfig`
- No global state
- All validation at API boundaries; raise `ValueError` / `IndexError` early

## Coding Principles
- **Single responsibility.** Every function does one thing. If you need an "and" to describe what it does, split it.
- **Small functions.** If a function exceeds ~30 lines, extract sub-operations.
- **No god classes.** `Sequencer` orchestrates; it does not also implement randomization logic — that lives in `RandomConfig` or a helper.
- **Descriptive names over comments.** Prefer `calculate_step_interval_seconds()` over `calc()`.
- **Comment why, not what.** Explain non-obvious timing or threading decisions, not what the code visibly does.
- **Fail early and clearly.** Validate inputs at every public API boundary.

## What NOT To Do
- Do not import `python-osc`, `liblo`, or any OSC library — the sender is always injected
- Do not implement saving, loading, MIDI output, or multi-track logic
- Do not add swing, probability, or variable BPM — that's a future concern
- Do not build any GUI or CLI interface
