# PRD: Sequencer HTTP Server

## Goal
A simple Flask HTTP server that wraps the existing `Sequencer` API and exposes it to a frontend via JSON endpoints. One sequencer instance per server process.

## Features

### Transport Endpoints
- `POST /play` — calls `sequencer.play()`
- `POST /pause` — calls `sequencer.pause()`
- `POST /stop` — calls `sequencer.stop()`

### Step Control Endpoints
- `POST /step/<index>/enabled` — body: `{"enabled": bool}` → calls `set_step_enabled(index, enabled)`
- `POST /step/<index>/pitch` — body: `{"pitch": int}` → calls `set_step_pitch(index, pitch)`
- `POST /step/<index>/velocity` — body: `{"velocity": int}` → calls `set_step_velocity(index, velocity)`
- `POST /step/<index>/pan` — body: `{"pan": float}` → calls `set_step_pan(index, pan)`

### Randomization Endpoints
- `POST /step/<index>/randomize` — body: `{"param": str, "enabled": bool}` → calls `set_randomize(index, param, enabled)`
- `POST /step/<index>/random-range` — body: `{"param": str, "min": number, "max": number}` → calls `set_random_range(index, param, min, max)`
- `POST /step/<index>/random-set` — body: `{"param": str, "values": list}` → calls `set_random_set(index, param, values)`

### State Endpoint
- `GET /state` — returns full sequencer state via `sequencer.get_state()`

## Behaviour
- All responses are JSON
- Successful commands return `{"status": "ok"}`
- `GET /state` returns the dict from `sequencer.get_state()` directly
- Errors return HTTP 4xx with `{"error": "<message>"}`:
  - Invalid step index → 404
  - Missing or wrong-type body field → 400
  - `ValueError` from sequencer (out-of-range value) → 400
  - Unexpected server error → 500 with `{"error": "<message>"}`
- Server holds a single global `Sequencer` instance, created at startup
- OSC sender is injected into `Sequencer` at startup (stubbed or real)
- Flask runs in debug mode for now; host and port are configurable via constants at the top of the file (defaults: `localhost`, `5000`)

## Out of Scope (for now)
- Authentication or API keys
- WebSockets or any server-to-frontend push mechanism
- Multiple sequencer instances
- Request logging or history
- HTTPS
