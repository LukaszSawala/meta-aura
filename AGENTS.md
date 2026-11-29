# Agent guide

Read before changing anything: `README.md`, `docs/status.md`, and `docs/protocol.md` if you touch messages.

## Where things live

One job per file. Extend the file that owns the job; do not add a second path for it.

| File | Owns |
|---|---|
| `hub/aura_hub/server.py` | routing between phones and dashboards; per-phone state; gesture bindings; calibration flow |
| `hub/aura_hub/protocol.py` | binary packet format (hub side) |
| `hub/aura_hub/video.py` | HEVC decode and dashboard previews |
| `hub/aura_hub/gestures.py` | gesture catalog shown on the dashboard; raw phone inputs to catalog keys; repeat-press counting |
| `hub/aura_hub/head.py` | head pose, yaw, calibration and control percentages; the glasses' axis convention |
| `hub/aura_hub/storage.py` | everything written to `data/` |
| `hub/aura_hub/web/js/main.js` | dashboard wiring: messages to state, controls to commands |
| `hub/aura_hub/web/js/views.js` | dashboard rendering (no sending) |
| `hub/aura_hub/web/js/media.js` | preview, audio, canvases |
| `hub/tools/fake_phone.py` | simulated phone with real HEVC video, for work without glasses |
| `ios/AuraBridge/App/Bridge.swift` | the only place that turns hub commands into glasses actions and builds status |
| `ios/AuraBridge/Glasses/Glasses.swift` | DAT registration, session, camera stream, photo |
| `ios/AuraBridge/Glasses/HEVCPacketizer.swift` | SDK frames to Annex-B access units |
| `ios/AuraBridge/Glasses/Microphone.swift` | glasses mic over Bluetooth HFP |
| `ios/AuraBridge/Glasses/Sensors.swift` | experimental Motion and Inputs; names each input as a `gesture` |
| `ios/AuraBridge/Glasses/Speaker.swift` | spoken prompts (iOS text-to-speech) |
| `ios/AuraBridge/Hub/HubClient.swift` | phone WebSocket, reconnects, video backpressure |
| `ios/AuraBridge/Hub/HubProtocol.swift` | binary packet format (phone side) |

## Rules

1. **Protocol changes touch three files together:** `docs/protocol.md`, `hub/aura_hub/protocol.py`, `ios/AuraBridge/Hub/HubProtocol.swift`. Bump `VERSION` when old peers would break.
2. **Writing (docs, comments, commit messages):** every sentence must change what the reader does or knows. Prefer numbers to adjectives and plain words to jargon. Delete any sentence that fails this; treat a failing sentence as a bug.
3. **Comments** say why, not what, in at most 2 lines. Longer only for a hardware or SDK fact the code cannot show.
4. **Facts need evidence.** Measurements go in `docs/status.md` with date and testbed. Design choices go in `docs/decisions.md` with the evidence behind them. Mark anything unmeasured as untested.
5. **Swift 6 concurrency.** State and UI are `@MainActor`. SDK callbacks and audio taps run off the main thread; create those closures in `nonisolated` code (see `Microphone.installTap`), or they crash at runtime.
6. **Python.** The hub is one asyncio process. Run CPU work (decode, JPEG) with `asyncio.to_thread`.
7. **Never commit** `ios/Config/Local.xcconfig`, `ios/*.xcodeproj`, or `hub/data/`.

## Verify before calling work done

| Change | Check |
|---|---|
| hub or dashboard | `cd hub && uv run pytest` passes; for UI, run `uv run python -m aura_hub` and `uv run python -m tools.fake_phone`, then look at http://localhost:8765 |
| iPhone app | `ios/scripts/bootstrap.sh`, then build in Xcode. Without a Mac, say the change is unbuilt. |
| behaviour on real glasses | record the result in `docs/status.md` |
