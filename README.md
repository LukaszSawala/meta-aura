# Meta Aura

Mission control for Meta AI glasses (tested on Oakley Meta HSTN) and home robots.
The glasses stream their camera, microphone, motion sensor and button presses through an iPhone to a hub on a laptop.
A browser dashboard on the hub shows all of it live and sends commands back.
The robots run on ROS 2 in an Ubuntu VM on the same laptop; joining them to the hub is not built yet.

```mermaid
flowchart LR
  G["Glasses"] -- "Bluetooth" --> P["iPhone: AuraBridge"]
  P -- "WebSocket" --> H["Hub (laptop)"]
  H --> D["Dashboard (browser)"]
  Y["Yahboom car"] -- "Wi-Fi, micro-ROS" --> R["ROS 2 in the VM (laptop)"]
  F["Freenove 4WD"] -. "planned" .-> R
  R -. "planned" .- H
```

Solid lines work today; dashed ones are planned ([docs/robots.md](docs/robots.md)).

The iPhone only relays: it forwards the camera's compressed video unchanged and turns hub commands into SDK calls.
Everything that decides or computes (video decoding, button actions, head tracking) runs in the hub, so changing behaviour needs no app rebuild.
Several people can connect their own glasses to one hub; each iPhone is one "testbed".

## What works

Measured on real glasses (details and dates in [docs/status.md](docs/status.md)):

| Feature | Result |
|---|---|
| Live video | 720×1280 at ~20 fps over Bluetooth, phone locked |
| Photos | from the dashboard or a glasses button press |
| Microphone | live in the browser, recordable to WAV |
| Buttons | capture-button press reaches the hub and runs its bound action |
| Head tracking | accelerometer and gyroscope arrive; after the 5-pose calibration the dashboard shows left/right and up/down %. Drifts after ~15 movements; Re-center fixes it |
| Ping glasses | works from the phone screen; which speaker played it is not yet recorded (T13) |
| Sensors with the camera off | head tracking and buttons run with the stream stopped |

Not yet tested on glasses: touchpad gestures and triple presses (T14), speech with the phone locked (T13), drift after the latest fixes (T15).

Robots (details in [docs/robots.md](docs/robots.md)): the Yahboom micro-ROS car is driven from ROS 2 in the VM; the Freenove 4WD is not on ROS yet.
Planned: robots on the dashboard, "drive to where I look", head-tilt teleoperation.

## The dashboard

`http://localhost:8765` on the hub. Shown here with the built-in simulator (`tools/fake_phone.py`), which needs no glasses.

![Dashboard](docs/images/dashboard.png)

| Section | What it shows or does |
|---|---|
| Top bar | which testbed this tab controls; green dots: hub, phone and glasses connected |
| Metrics strip | glasses battery, stream state, video bandwidth, decoded fps, phone → dashboard delay, phone battery |
| Viewfinder | live camera; Start stream (`S`), Photo (`P`), Mic (`M`) |
| Session | connect the glasses; camera resolution (360p–720p) and fps (2–30) |
| Devices | battery, temperature, worn, link; battery history every 30 s |
| Microphone | waveform; Listen plays it in the browser, Record WAV saves it |
| Glasses controls | what each glasses gesture does (below) |
| Head tracking | head angles and control output (below) |
| Photos, Events | saved photos; everything the hub and phones report |

### Glasses controls

![Glasses controls](docs/images/glasses-controls.png)

Each glasses gesture gets an action: photo, toggle stream, toggle mic, re-center head, start calibration, or log only.
Click, double and hold are listed for the capture button and the touchpad; "+" adds triple presses and swipes.
The hub counts quick repeat presses itself, so a double or triple binding delays a single press by up to 0.4 s; with none bound, a press acts at once.
A green dot marks gestures your glasses have actually sent.

### Head tracking and calibration

![Head tracking](docs/images/head-tracking.png)

- **Raw IMU** (left): pitch and roll from gravity, compass heading if the glasses have one, the raw accelerometer.
- **Relative to straight ahead** (right): the same angles minus your "straight ahead" pose. Yaw (turning left/right) is the gyroscope integrated over time, so it slowly drifts; Re-center zeroes it.
- **Control output** (bars and dot): position between your calibrated extremes, e.g. "35% left, 54% up". This is what will steer robots.

Calibrate once per wearer. The glasses speak each prompt; any glasses press (or Confirm pose, or `C`) records the pose:

![Calibration](docs/images/calibration-wizard.png)

Re-center only resets "straight ahead" and keeps the ranges; bind it to a gesture to fix drift without touching the laptop.

## The iPhone app

AuraBridge has four sections: **Glasses** (connect, disconnect, ping: speaks through the glasses to prove the link and the audio route), **Activity** (camera, mic, head tracking, buttons, last error), **Hub** (address and testbed name), and **Setup** (one-time link with the Meta AI app).
After setup the phone can stay locked in a pocket.

## Repository

| Folder | Contents | Runs on |
|---|---|---|
| `hub/` | Python hub, dashboard, simulator, tests | the main machine (macOS or Windows) |
| `ios/` | AuraBridge, the iPhone app | each tester's iPhone; built on a Mac |
| `robots/` | robot facts, Freenove firmware changes, ROS 2 workspace | the Ubuntu VM; firmware on the robots |
| `docs/` | setup, protocol, robots, status, decisions | — |

## Start here

1. Run the hub: [docs/hub.md](docs/hub.md)
2. Build the iPhone app: [docs/ios.md](docs/ios.md)
3. Two people, one hub: [docs/testbeds.md](docs/testbeds.md)
4. Robots: [docs/robots.md](docs/robots.md)

What was measured and what is untested: [docs/status.md](docs/status.md). Why things are built this way: [docs/decisions.md](docs/decisions.md).
Coding agents: read [AGENTS.md](AGENTS.md) first.

## Credits

Built on Meta's [Wearables Device Access Toolkit for iOS](https://github.com/meta/meta-wearables-dat-ios) (DAT SDK).
The app's session, stream, photo and microphone handling follows Meta's `CameraAccess` sample from that repository.
Using the SDK requires accepting the [Meta Wearables Developer Terms](https://wearables.developer.meta.com/terms).

## License

MIT ([LICENSE](LICENSE)), for our own code. Not covered: Yahboom's code in `robots/yahboom/vendor/` and `robots/yahboom/tools/config_robot.py` (Yahboom's script; only its `__main__` is ours), which Yahboom ships without a license, and Meta's DAT SDK, under Meta's terms above.
