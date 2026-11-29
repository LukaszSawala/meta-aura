# Status

Update this file when a test runs. Every number has a date and a testbed.

## Current state (2026-11-29)

| Part | State |
|---|---|
| Hub + dashboard | works with the simulator: 2 testbeds at once, HEVC decode, photos, mic, motion, button action; `uv run pytest` passes |
| AuraBridge app | builds (Xcode 26.4) and runs on testbed L since 2026-11-29; changes after commit 8c54c95 are unbuilt (protocol 3, speech, gestures, new screen) |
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
| T6 Motion (Inputs passed, see log) | Start motion; look level, then up, then tilt your head to the right shoulder, then turn to face north (phone compass) | level ≈ 0/0; looking up gives pitch > 0; note roll's sign; heading ≈ 0 facing north, or "no magnetometer"; paste the Events line `motion receiving` |
| T7 glasses battery drain | A: 720p 24 fps stream, phone locked, 45–60 min. B: session on, stream off, 60 min | %/hour for A and B from `data/telemetry.csv` |
| T8 photo delay | 5 photos with the stream off, 5 with it on | `elapsed_ms` per photo on the dashboard cards |
| T9 idle survival | phone locked, session on, stream off, ≥ 1 h | Phone pill never turns "silent" |
| T10 HEVC forwarding | stream 720p 24 fps with AuraBridge | dashboard shows decoded fps ≥ 20, kbit/s, latency vs T4 |
| T11 microphone | A: Mic with the app open. B: lock the phone, then Mic | waveform moves; Record WAV gives a file > 44 bytes; for a failure, the error text in Events |
| T12 sensors without a stream | Disconnect; on the dashboard press Start tracking only | session reaches started, motion samples count up, camera stays stopped |
| T13 speech on the glasses | A: Ping glasses with the app open. B: phone locked, Calibrate from the dashboard | heard in the glasses; Events `said … via` names the glasses; for B, whether iOS speaks from the background |
| T14 gesture names | Enable buttons; press capture, tap, swipe each way, long-press | every gesture appears in Glasses controls; note the names and sources |
| T15 gyro yaw | Calibrate, then turn your head 90° left and back 10 times | control x returns to within ±10 % of 0 (drift); note yaw degrees vs the real 90° (gyro units are assumed rad/s) |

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
