# RNGSequencer

A headless 4-track 16-step sequencer with per-step randomization. Controlled over HTTP, outputs audio via Csound through OSC.

## Signal chain

```
HTTP client  →  Flask server (port 5000)
             →  Python Sequencer (timing thread)
             →  OSCSender  →  UDP/OSC (port 8888)
             →  Csound player.csd  →  audio output
```

---

## Prerequisites

- Python 3.12+
- [Csound](https://csound.com/download.html) installed and on `PATH`

---

## Setup

```bash
# Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## Running

Start **Csound first** — it must be listening on port 8888 before the sequencer fires any notes.

**Terminal 1 — Csound audio engine:**
```bash
csound -odac csound\player.csd
```

**Terminal 2 — HTTP server:**
```bash
python server.py
```

Server is now available at `http://localhost:5000`.

> To change host, port, or BPM edit the constants at the top of `server.py`.

---

## API Reference

All request bodies are JSON (`Content-Type: application/json`).  
All responses are JSON.

**Success response**
```json
{ "status": "ok" }
```

**Error response**
```json
{ "error": "<message>" }
```

| Condition | Status |
|---|---|
| Instrument index out of 0–3 | 404 |
| Step index out of 0–15 | 404 |
| Missing / wrong-type field | 400 |
| Value out of allowed range | 400 |
| Unexpected server error | 500 |

---

### Transport

#### `POST /play`
Start or resume playback on all tracks.

```
POST /play
→ 200  { "status": "ok" }
```

#### `POST /pause`
Pause all tracks at the current step position.

```
POST /pause
→ 200  { "status": "ok" }
```

#### `POST /stop`
Stop all tracks and reset to step 0.

```
POST /stop
→ 200  { "status": "ok" }
```

#### `POST /bpm`
Set the sequencer BPM. Takes effect immediately (current step interval is interrupted).

```
POST /bpm
{ "bpm": 140.5 }
→ 200  { "status": "ok" }
```

| Field | Type | Range |
|---|---|---|
| `bpm` | float or int | > 0 |

---

### Step control

Tracks are indexed `0–3`. Steps are indexed `0–15`. All parameters are independent per track per step.

#### `POST /track/{instrument}/step/{index}/enabled`
Enable or disable a step. Disabled steps are silently skipped.

```
POST /track/0/step/0/enabled
{ "enabled": true }
→ 200  { "status": "ok" }
```

| Field | Type | Values |
|---|---|---|
| `enabled` | bool | `true` / `false` |

#### `POST /track/{instrument}/step/{index}/pitch`
Set the MIDI pitch of a step.

```
POST /track/0/step/0/pitch
{ "pitch": 60 }
→ 200  { "status": "ok" }
```

| Field | Type | Range | Default |
|---|---|---|---|
| `pitch` | int | 0–127 | 60 |

#### `POST /track/{instrument}/step/{index}/velocity`
Set the MIDI velocity of a step. Normalized to 0.0–1.0 before sending to Csound.

```
POST /track/0/step/0/velocity
{ "velocity": 100 }
→ 200  { "status": "ok" }
```

| Field | Type | Range | Default |
|---|---|---|---|
| `velocity` | int | 0–127 | 100 |

#### `POST /track/{instrument}/step/{index}/pan`
Set the stereo pan of a step. Normalized to 0.0–1.0 before sending to Csound.

```
POST /track/0/step/0/pan
{ "pan": -0.5 }
→ 200  { "status": "ok" }
```

| Field | Type | Range | Default |
|---|---|---|---|
| `pan` | float | -1.0 (full left) to 1.0 (full right) | 0.0 |

#### `POST /track/{instrument}/step/{index}/delay-mix`
Set the delay wet/dry mix for a step.

```
POST /track/0/step/0/delay-mix
{ "delay_mix": 0.5 }
→ 200  { "status": "ok" }
```

| Field | Type | Range | Default |
|---|---|---|---|
| `delay_mix` | float | 0.0 (dry) to 1.0 (full wet) | 0.0 |

---

### Randomization

Each of `pitch`, `velocity`, `pan`, and `delay_mix` can be independently randomized on every trigger. Two modes are available: **range** (uniform random within bounds) and **set** (pick from a discrete list).

#### `POST /track/{instrument}/step/{index}/randomize`
Enable or disable randomization for a parameter.

```
POST /track/0/step/0/randomize
{ "param": "pitch", "enabled": true }
→ 200  { "status": "ok" }
```

| Field | Type | Values |
|---|---|---|
| `param` | string | `"pitch"` / `"velocity"` / `"pan"` / `"delay_mix"` |
| `enabled` | bool | `true` / `false` |

#### `POST /track/{instrument}/step/{index}/random-range`
Set range mode: pick a uniformly random value between `min` and `max` on each trigger.

```
POST /track/0/step/0/random-range
{ "param": "pitch", "min": 48, "max": 72 }
→ 200  { "status": "ok" }
```

| Field | Type | Notes |
|---|---|---|
| `param` | string | `"pitch"` / `"velocity"` / `"pan"` / `"delay_mix"` |
| `min` | number | Must be ≤ `max` and within the parameter's allowed range |
| `max` | number | Must be ≥ `min` and within the parameter's allowed range |

#### `POST /track/{instrument}/step/{index}/random-set`
Set mode: pick one value at random from a discrete list on each trigger.

```
POST /track/0/step/0/random-set
{ "param": "pan", "values": [-1.0, 0.0, 1.0] }
→ 200  { "status": "ok" }
```

| Field | Type | Notes |
|---|---|---|
| `param` | string | `"pitch"` / `"velocity"` / `"pan"` / `"delay_mix"` |
| `values` | list | Non-empty list of numbers |

---

### State

#### `GET /state`
Return the full sequencer state for all tracks.

```
GET /state
→ 200
{
  "bpm": 120.0,
  "transport": "stopped",
  "current_step": 0,
  "tracks": [
    [
      {
        "enabled": false,
        "pitch": 60,
        "velocity": 100,
        "pan": 0.0,
        "delay_mix": 0.0,
        "randomize": {
          "pitch":     { "enabled": false, "mode": "range", "min": 0,    "max": 127, "values": [] },
          "velocity":  { "enabled": false, "mode": "range", "min": 0,    "max": 127, "values": [] },
          "pan":       { "enabled": false, "mode": "range", "min": -1.0, "max": 1.0, "values": [] },
          "delay_mix": { "enabled": false, "mode": "range", "min": 0.0,  "max": 1.0, "values": [] }
        }
      },
      ...
    ],
    ...
  ]
}
```

`transport` is one of `"stopped"`, `"playing"`, or `"paused"`.  
`tracks` is an array of 4 tracks; each track is an array of 16 steps.

---

## Quick-start example

```bash
# Enable steps 0, 4, 8, 12 on track 0 (four-on-the-floor)
curl -X POST http://localhost:5000/track/0/step/0/enabled  -H "Content-Type: application/json" -d '{"enabled": true}'
curl -X POST http://localhost:5000/track/0/step/4/enabled  -H "Content-Type: application/json" -d '{"enabled": true}'
curl -X POST http://localhost:5000/track/0/step/8/enabled  -H "Content-Type: application/json" -d '{"enabled": true}'
curl -X POST http://localhost:5000/track/0/step/12/enabled -H "Content-Type: application/json" -d '{"enabled": true}'

# Put a bass note on track 1 at step 0
curl -X POST http://localhost:5000/track/1/step/0/enabled -H "Content-Type: application/json" -d '{"enabled": true}'
curl -X POST http://localhost:5000/track/1/step/0/pitch   -H "Content-Type: application/json" -d '{"pitch": 36}'

# Randomize pan on track 0 step 4 between -0.8 and 0.8
curl -X POST http://localhost:5000/track/0/step/4/random-range \
  -H "Content-Type: application/json" \
  -d '{"param": "pan", "min": -0.8, "max": 0.8}'
curl -X POST http://localhost:5000/track/0/step/4/randomize \
  -H "Content-Type: application/json" \
  -d '{"param": "pan", "enabled": true}'

# Start playback
curl -X POST http://localhost:5000/play

# Check state
curl http://localhost:5000/state

# Stop
curl -X POST http://localhost:5000/stop
```

---

## Running tests

```bash
python -m unittest discover tests/ -v
```
