# Status

Update this file when a test runs. Every number has a date and a testbed.

## Current state (2026-11-29)

| Part | State |
|---|---|
| Hub + dashboard | works with the simulator: 2 testbeds at once, HEVC decode, photos, mic, motion, button action; `uv run pytest` passes |
| AuraBridge app | commit 867152c (protocol 3, speech, gestures, new screen) builds and runs on testbed L, 2026-11-29 |
| Video path | changed from "phone decodes + sends JPEG" (measured below) to "phone forwards HEVC, hub decodes" (unmeasured, T10) |

## Measured

Testbed L: Oakley Meta HSTN, iPhone 14 Pro, SDK 1.1.0, free Apple team, Bluetooth Classic.
T1–T5 and the 2026-11-29 log rows were measured with the earlier prototype (Meta's CameraAccess sample + JPEG forwarding).

| Test | Date | Testbed | Result |
|---|---|---|---|
| T1 stream over Bluetooth Classic on a free team | 2026-11-28 | L | pass |
| T2 frames reach the laptop | 2026-11-28 | L | pass |
| T3 resolution | 2026-11-28 | L | low 360×640, medium 504×896, high 720×1280 all delivered; ~20 fps at high |
| T3 JPEG size (quality 0.6) | 2026-11-28 | L | 40 KB low, 60 KB medium, 90–137 KB high per frame |
| T4 glasses → laptop latency, high | 2026-11-28 | L | 213, 253, 228 ms (mean 231 ms; includes ~20–40 ms monitor lag) |
| T5 streaming with the phone locked | 2026-11-28 | L | pass, once the app stops ending the session on background |

## Open tests

| Test | Procedure | Pass |
|---|---|---|
| T6 Motion: roll and compass | Start tracking; tilt your head to the right shoulder; then face north (phone compass) | note roll's sign; heading ≈ 0 facing north, or "no compass" |
| T7 glasses battery drain | A: 720p 24 fps stream, phone locked, 45–60 min. B: session on, stream off, 60 min | %/hour for A and B from `data/telemetry.csv` |
| T8 photo delay | 5 photos with the stream off, 5 with it on | `elapsed_ms` per photo on the dashboard cards |
| T9 idle survival | phone locked, session on, stream off, ≥ 1 h | Phone pill never turns "silent" |
| T10 HEVC forwarding | stream 720p 24 fps with AuraBridge | dashboard shows decoded fps ≥ 20, kbit/s, latency vs T4 |
| T11 microphone | A: Mic with the app open. B: lock the phone, then Mic | waveform moves; Record WAV gives a file > 44 bytes; for a failure, the error text in Events |
| T13 speech on the glasses | A: Ping glasses with the app open. B: phone locked, Calibrate from the dashboard | heard in the glasses; the phone shows "Spoke … via" naming the glasses; for B, whether iOS speaks from the background |
| T14 gesture names | Enable buttons; on the button: click, double, hold; on the touchpad: tap, double tap, tap and hold, swipe each way | which rows get a green dot; for anything else, the raw name in the box under the table |
| T15 gyro drift | Re-center; sit still 60 s; then turn your head 90° left and back 10 times | left/right after each: within ±10 % of 0. Send the `data/motion/` file for analysis |

## Results log

| Date | Testbed | Test | Result | Notes |
|---|---|---|---|---|
| 2026-11-29 | L | T6 Inputs | pass | capture-button press reached the hub and triggered a photo; free team + Developer Mode suffice |
| 2026-11-29 | L | T6 Motion | unclear | attached and started, dashboard showed nothing; the prototype drew only orientation quaternions and did not count samples |
| 2026-11-29 | L | T11 microphone | fail | status never reported mic on; WAV was 44 bytes (header only); the app was in the background the whole time |
| 2026-11-29 | L | T11 microphone | pass | second run of the prototype; foreground/background state not recorded |
| 2026-11-29 | L | T6 Motion (AuraBridge) | partial | samples arrive; no orientation quaternion (yaw shown as n/a); accel looking level (-9.7, -0.3, -0.8): gravity on -X, opposite sign to Meta's BirdSpotter note. Pose now computed in `hub/aura_hub/head.py`; pitch/roll signs and heading unverified |
| 2026-11-29 | L | dashboard latency | wrong | showed negative values: it subtracted phone and hub clocks. Now offset-corrected via ping/pong (± half the round trip) |
| 2026-11-29 | L | battery, mixed use | 96% → 90% in 15 min | session on throughout, ~2.4 min streaming at 720p, motion on ~10 min; not a clean T7 |
| 2026-11-29 | L | AuraBridge 867152c build | pass | built and ran; Ping glasses, live phone screen, "log only" binding all worked |
| 2026-11-29 | L | T12 sensors without a stream | pass | telemetry 21:00–21:25: 97 status rows (~3 min) with session started, camera stopped, motion receiving, buttons active |
| 2026-11-29 | L | T6 Motion fields | partial | first sample has accel only; later samples carry gyro (calibration recorded yaw from gyro); no compass seen |
| 2026-11-29 | L | T6 pitch sign | resolved | calibrated full up = -44.8°, down = +42.0° under "up is -accel": the sign was wrong. Now up is +accel, as in Meta's GlassesAim.swift; saved calibrations are converted |
| 2026-11-29 | L | head tracking | drift | after ~15 head movements left/right had drifted; Re-center fixed it. Then: 15 Hz, rectangle integration. Now 30 Hz, trapezoid, raw samples logged (T15) |
| 2026-11-29 | L | battery, mixed use | 76% → 51% in 67 min | 20:18–21:25, session mostly on, camera mostly off, motion and buttons on part of the time (telemetry.csv) |
