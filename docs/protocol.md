# Protocol (version 3)

Implementations: `hub/aura_hub/protocol.py` and `ios/AuraBridge/Hub/HubProtocol.swift`. Change all three files together.

Version 3 (2026-11-29) added `gesture` on input events, `say`/`said`, and hub-side bindings and calibration. A version 2 app is refused: rebuild it.

## Connections

| Endpoint | Client | Purpose |
|---|---|---|
| `ws://<hub>:8765/phone` | AuraBridge | one per phone; the hub tells phones apart by `phone_id` |
| `ws://<hub>:8765/ui` | dashboard | any number of tabs |
| `http://<hub>:8765/data/...` | dashboard | saved photos |

## Binary packets

`[kind: u8][sent_at_ms: u64 LE, sender's wall clock][payload]`

| kind | Direction | Payload |
|---|---|---|
| 1 video | phone → hub | `flags: u8` (bit 0 = keyframe) + one HEVC access unit, Annex-B. Keyframes start with VPS/SPS/PPS. |
| 2 photo | phone → hub | JPEG. Always preceded by a `photo` JSON event. |
| 3 audio | phone → hub → dashboard | `sample_rate: u32 LE` + PCM16 LE mono |
| 4 preview | hub → dashboard | JPEG of the latest decoded frame |

## Phone → hub JSON

The first message must be `hello`, or the hub closes the socket.

| type | Fields |
|---|---|
| `hello` | `protocol`, `phone_id` (stable per install), `name` (testbed name) |
| `status` | every 2 s and after each change: `name`, `registered`, `session`, `stream`, `resolution`, `fps`, `mic`, `photo_pending`, `video_bytes_sent`, `glasses{available,name,link,battery,charging,thermal,worn}`, `handset{battery,charging,low_power,app}`, `sensors{motion,inputs,motion_linked,inputs_linked,motion_samples}` |
| `photo_started` | `one_shot`: true if the stream was off |
| `photo` | `bytes`, `width`, `height`, `one_shot`, `elapsed_ms` (request to arrival) |
| `photo_error`, `error` | `message` |
| `capability` | `name` (`motion`/`inputs`), `result`, `detail` |
| `motion` | `accel`, `gyro`, `mag`, `q` [x,y,z,w], each only if the glasses send it; `source`, `t_ms` |
| `input` | `gesture` (binding key: `capture:<press>`, `nav:<direction>`, `select`, `back`, `button:<name>`, `drag:<action>`), `source` when known, `event` (SDK description), `drag` [x, y, dx, dy] for drags |
| `said` | `text`, `route` (the iOS audio output it played on) |
| `pong` | `hub_ms` (copied from `ping`), `phone_ms` (phone clock when answering) |

## Hub → phone commands

`{"cmd": "<name>", ...}`

| cmd | Arguments | Effect |
|---|---|---|
| `start_session` / `stop_session` | — | connect to / release the glasses |
| `start_stream` | `resolution` (`low`/`medium`/`high`), `fps` (2, 7, 15, 24, 30) | starts the session first if needed |
| `set_stream` | same | restarts a running stream with new settings |
| `stop_stream` | — | |
| `photo` | `settle_ms` (default 600) | if the stream is off: start it, wait `settle_ms`, capture, stop |
| `mic_start` / `mic_stop` | — | glasses mic over Bluetooth HFP |
| `motion_start` / `motion_stop` | `hz` | experimental; starts the session if needed, no camera needed |
| `inputs_start` / `inputs_stop` | — | experimental; starts the session if needed |
| `say` | `text` | speak through the phone's audio output (the glasses when they are the Bluetooth audio device); answered with `said` |
| `status` | — | send a status now |
| `ping` | `hub_ms` | answer with `pong` at once; sent every 5 s to estimate the phone-hub clock offset |

## Dashboard → hub JSON

| Message | Effect |
|---|---|
| `{"phone": id, "cmd": ...}` | forwarded to that phone without `phone` |
| `{"hub": "watch", "phone": id}` | this tab receives that phone's preview and audio |
| `{"hub": "settings", "preview_fps": n, "bindings": {gesture: action}}` | either field optional; bindings merge into the saved ones. Gesture keys come from the hub's catalog (`aura_hub/gestures.py`: `button:1`, `button:2`, `button:3`, `button:hold`, `touch:1`…`touch:3`, `touch:hold`, `swipe:<dir>`) or are raw names the catalog does not cover. Actions: `photo`, `toggle_stream`, `toggle_mic`, `recenter`, `calibrate`, `none` (removes the binding). Saved to `data/settings.json` |
| `{"hub": "calibrate", "phone": id, "action": a}` | `start`, `confirm`, `cancel`, `recenter`. Saved per phone to `data/calibration.json` |
| `{"hub": "record", "phone": id, "on": bool}` | record that phone's mic to `data/audio/` |

Hub → dashboard JSON: `hub` (every 1 s: `settings`, `actions`, `gestures` [{group, items: [{key, label, basic, seen}]}], `phones` with `calibration` {active, step, index, total, message, centered, calibrated, calibrated_at}), every phone event with a `phone` field added, `gesture` {key, action} once repeat presses are counted, `photo_saved`, `history`, `history_point`, `log`.

The hub adds `head` to each `motion` event (`aura_hub/head.py`), degrees unless noted:

| Field | Meaning |
|---|---|
| `pitch`, `roll` | from gravity; pitch > 0 looking up (testbed L, 2026-11-29) |
| `heading` | compass, 0 = magnetic north; null without a magnetometer |
| `yaw`, `yaw_source` | `gyro` (integrated, 0 at the last center) or `compass`; null if neither |
| `rel` | pitch, yaw, roll minus the "straight ahead" pose; null before the first center |
| `control` | `x` (+ right) and `y` (+ up), -100..100 % of the calibrated extremes; null until calibrated |

During calibration any gesture except `back` confirms the current pose instead of running its binding.

`hub.phones[].stats` latency fields: `network_ms` (phone send → hub receive, clock-offset corrected; error up to ±`rtt_ms`/2), `decode_ms` (hub receive → preview ready), `rtt_ms`. Neither includes glasses → phone; status.md T4 measures end to end.
