# Hub

Runs on the main machine. Needs [uv](https://docs.astral.sh/uv/getting-started/installation/); uv installs Python and dependencies.

```
cd hub
uv run python -m aura_hub
```

It prints:

```
  Dashboard  http://localhost:8765
  Phone URL  ws://192.168.x.x:8765/phone   <- enter this in AuraBridge
  Data       .../hub/data
```

Options: `--port 9000`, `--data <folder>`.

## Without glasses

```
uv run python -m tools.fake_phone                    # in a second terminal
uv run python -m tools.fake_phone --name "Rig 2"     # a second simulated testbed
```

The simulator streams real HEVC video and answers every command.

## Dashboard

| Control | Effect |
|---|---|
| testbed selector (top right) | which phone this tab watches and controls |
| Connect glasses | starts the DAT session |
| Start stream / `S` | starts the camera with the selected resolution and fps |
| Photo / `P` | stream on: captures; stream off: starts, captures, stops |
| Mic / `M` | glasses microphone; Listen plays it, Record WAV saves it |
| Dashboard preview | preview fps sent to browsers; does not change the camera |
| Capture button | what a capture-button press on the glasses does (needs Enable buttons) |

## Data

| Path | Contents |
|---|---|
| `data/photos/` | every photo, named `<time>_<phone_id>.jpg` |
| `data/telemetry.csv` | one row per phone status (~2 s): battery, thermal, stream state, video kbit/s, decoded fps |
| `data/audio/` | WAV recordings |

## Troubleshooting

| Symptom | Fix |
|---|---|
| Phone never connects (Windows) | Allow Python on private networks in Windows Firewall; set the Wi-Fi profile to Private. |
| Phone never connects (macOS) | Accept "incoming connections" for Python. |
| Phone and hub on different networks | See [testbeds.md](testbeds.md). |
