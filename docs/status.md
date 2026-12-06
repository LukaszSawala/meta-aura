# Status

Update this file when a test runs. Every number has a date and a testbed (glasses) or robot.
Glasses come first; robots are under [Robots](#robots).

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

## Robots

Robots: **Y** Yahboom ESP32 micro-ROS car, factory firmware. **F** Freenove FNK0041, Bluetooth sketch 06.4. VM: Yahboom's factory image V2.1.1 (Ubuntu 22.04.3, ROS 2 Humble), VMware Workstation on the Windows laptop.

### Current state (2026-12-06)

| Part | State |
|---|---|
| Y | firmware V2.1.0; connects to the VM's agent over Wi-Fi; topics, rates and frames recorded (R1, robots/yahboom/README.md); publishes no TF |
| F | works standalone with Freenove's app; nothing on the ROS graph yet (R5, R6) |
| Simulation | none; Yahboom ships no Gazebo package (robots/yahboom/README.md) |
| Apartment scan | RTAB-Map iOS app downloaded 2026-12-06; no scan yet (R7) |

### Open tests

| Test | Procedure | Pass |
|---|---|---|
| R1 Y topics | robot connected: `ros2 topic list -t`; for each topic `ros2 topic hz` and `ros2 topic info -v`; `ros2 run tf2_tools view_frames` | table in robots/yahboom/README.md filled; TF tree PDF saved under `robots/data/` |
| R2 Y vendor model | `grep -c "<inertial\|<collision" <path>/MicroROS.urdf`; `check_urdf`; `ros2 launch yahboomcar_description display_launch.py` | counts noted; model loads; its frame names match R1's TF tree (list any differences) |
| R3 Y drive | Yahboom lessons 08.5 and 08.6 (linear and angular speed calibration); note wheel layout | measured vs commanded speed before and after; skid-steer or not recorded in the robot README |
| R4 VM network | reboot laptop and VM; start agent; power robot | session within 30 s without changing robot settings |
| R5 F timeout firmware | sketch 06.4 plus: stop if no command for 300 ms. Wheels up; send `A#100#100#` once over USB serial | wheels stop within 0.5 s; flashed version recorded here |
| R6 F from the VM | USB passthrough of the CH340 to the VM (`/dev/ttyUSB0`, user in `dialout`); wait 2 s after opening; send `A#100#100#`, then `A#0#0#` | wheels turn, then stop; battery line `I#…#` arrives every 3 s |
| R7 apartment scan | RTAB-Map iOS app, whole apartment in one session, ending where it started | loop closures accepted; exported mesh and database copied to `robots/data/scans/` with date; drift at the start/end point noted |
| R8 phone map vs lidar map | build a 2D map with Y's lidar; slice the R7 scan at Y's lidar height; overlay | mean misalignment of walls in cm; list objects in one map and not the other |
| R9 simulator in the VM | run Gazebo Fortress with a lidar robot in a world built from R7 | real-time factor ≥ 1.0 with the lidar running, or the measured value |

### Results log

| Date | Robot | Test | Result | Notes |
|---|---|---|---|---|
| 2026-12-06 | Y | teleop from the VM | pass | reported by Lukasz; details not recorded |
| 2026-12-06 | VM | settings read without the robot | — | `ip -4 a`: `ens33` 192.168.178.248/24, DHCP, gateway 192.168.178.1 (bridged). `~/.bashrc`: `ROS_DOMAIN_ID=20`, sources `/opt/ros/humble` + Yahboom workspaces. Agent: `~/start_agent_computer.sh` → Docker `micro-ros-agent:humble udp4 --port 8090 -v4` (container running, no session in its log). Robot config script: agent 192.168.178.248:8090, domain 20, empty namespace. `apt-get update`: ROS key expired (`EXPKEYSIG F42ED6FBAB17C654`) |
| 2026-12-06 | Y | agent connection, battery empty | fail | car switched on, USB to the VM. Settings read back over USB: V2.1.0, agent 192.168.178.248:8090, domain 20, `CAR_TYPE_COMPUTER`, empty namespace. Boot log: joined Wi-Fi as 192.168.178.10, logged `ROS Domain ID:20`, then nothing for 40 s. `tcpdump` on the VM: ARP from the car, never an ARP for .248 and no UDP; the VM pinged the car (4/4, 51–111 ms). The buzzer beeped without stop; the battery had been on USB-C only, which does not charge it |
| 2026-12-06 | Y | agent connection, battery charged | pass | after charging with the 8.4 V charger, same settings and network: session at once, UDP both ways on 8090; `/battery` read 82 (8.2 V). One failure and one success, so "empty battery stops the firmware before the agent" is observed, not proven |
| 2026-12-06 | Y | R1 topics | pass | node `/YB_Car_Node`. 20 s counts: `/scan` 12.3 Hz, `/imu` 24.4 Hz, `/odom_raw` 10.9 Hz, `/battery` 1.0 Hz; subscriptions `/cmd_vel`, `/beep`, `/servo_s1`, `/servo_s2`; all RELIABLE, VOLATILE. Frames `laser_frame`, `imu_frame`, `odom_frame` → `base_footprint`. `view_frames`: no TF. `/scan` 360 points, 1°, 0.12–8 m. Table in robots/yahboom/README.md; output in `robots/data/r1/` |
| 2026-12-06 | Y | R2, first half | pass | `~/yahboomcar_ws/src/yahboomcar_description/urdf/MicroROS.urdf` (md5 c78d1a26…, same as the installed copy): `grep -c "<inertial\|<collision"` = 18 (9 + 9). `check_urdf`: parses, robot `micro4.0`, root `base_link` with 7 children (`imu_Link`, `jq1_Link`→`jq2_Link`, `radar_Link`, `yh_Link`, `yq_Link`, `zh_Link`, `zq_Link`). Second half, without RViz: the car sends no TF, and the URDF's `imu_Link`/`radar_Link` differ from the stamped `imu_frame`/`laser_frame`; Yahboom bridges them with static links (IMU offset equal to the URDF's; lidar 0.094 m vs the URDF's 0.079 m). Still open: the RViz launch (needs the VM's desktop) |
| 2026-12-07 | scan | apartment scan `scan-ams-v1.db` (RTAB-Map iOS 0.24.2, 325 MB; Windows shared folder, `/mnt/hgfs/SHARED-VM/` in the VM) | partial | 4 sessions, 23:35–23:58 on 2026-12-06, 1249 nodes, 148 loop closures; all sessions linked. The first 2 min 40 s (nodes 1–152) sit 5–9 m away from the rest: tracking jumped 5.9 m in 6.6 s, and only 2 loop-closure links tie that part in. No 2D map or mesh stored. |
| 2026-12-07 | scan | export `scan-ams-v1.db` in the VM | partial | apt's `ros-humble-rtabmap` 0.23.14 refuses the file ("database version (0.24.2) is more recent than rtabmap installed version"); Docker image `introlab3it/rtabmap:jammy` (RTAB-Map 0.25.2, built 2026-12-01) opens it. Exported 1206 optimized poses and a 5 cm cloud (355 574 points). No node has a local occupancy grid, so `--map` gives nothing; a 2D map has to be cut from the cloud. Nodes 1–152 form a separate room 5 m south of the rest, its walls doubled at an angle. Floor of the main room: −1.36 m ± 0.05 m in every 1 m cell with over 800 points; the rooms east of x = 0 read 0.10–0.23 m lower (drift or a real step: to check). Slice 0.10–0.50 m above the floor: main room outline closed, walls 0.1–0.2 m thick; east rooms show doubled walls |
| 2026-12-07 | Y | first scripted floor drive (battery 7.8 V; script logs `/odom_raw`, `/imu`, `/scan`; front lidar distance and scan rotation as reference; log in `robots/data/drives/`) | partial | **No command timeout:** after one `/cmd_vel` of 0.10 m/s and then silence, the car drove on at 0.10 m/s for the full 1.5 s until a zero command. **Straight, 0.10 m/s:** odometry vs lidar 0.133 vs 0.123 m, 0.077 vs 0.078 m, 0.208 vs 0.197 m back (0 to +8 %; runs too short for a calibration). **Turn in place, command 0.6 rad/s for 3 s:** lidar 81° left and 80° right; odometry 84° and 81°; bias-corrected gyro 82° and 80°. Reached rate: odometry 0.5–0.66 rad/s left, 0.19–0.44 rad/s right (asymmetric ramp). **First wheel motion** 323 ms after the first command (includes 11 Hz odometry). **IMU at rest:** gyro offset (−0.318, −0.124, +0.525) rad/s, noise 0.0005 rad/s; uncorrected, yaw drifts 30°/s. Gravity 9.79 m/s², roll 6.2°, pitch −1.5° (floor or mounting: to check). `orientation` is not filled (w = 1), all covariances 0. No exact-zero gyro samples in 340 |
| 2026-12-07 | sim | Gazebo Fortress in this VM: `aura_sim` + `aura_yahboom_description`, headless, domain 21 | pass | Rates (sim time): `/scan` 12.1 Hz, `/imu` 25.0 Hz, `/odom_raw` 11.0 Hz; frames `laser_frame`, `imu_frame`, `odom_frame` → `base_footprint`, as on the real car. Scan 360 × 1° from −π, 0.12–8 m. `laser_frame` 0.124 m above `base_footprint`. Real-time factor 0.98 empty world, 0.87 apartment. Simulated scan overlaid on the scan cloud 8–17 cm above the floor: walls coincide. 0.10 m/s for 2 s moved the car 0.216 m (Gazebo's pose) |
| 2026-12-07 | sim | gpu_lidar rendering in this VM | fixed | A bare lidar 1 m from a box returned all `inf` with ogre2 and all 0.12 m (`range_min`) with ogre on the VM's OpenGL; with `LIBGL_ALWAYS_SOFTWARE=1` both returned 0.92–0.93 m (box face at 0.90 m). `aura_sim` sets software OpenGL by default (`software_gl`) |
| 2026-12-07 | sim + Y | `cmd_vel_timeout` (0.5 s): one 0.10 m/s command, then silence | pass | Sim: 0.054 m travelled in 2 s, then still (Gazebo's pose). Real car on the floor, battery 7.6 V: odometry shows motion 0.29–0.57 s after the command, 0.028 m travelled (lidar: 0.026 m); without the node the car drove on until a zero command (row above) |
