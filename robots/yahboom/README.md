# Yahboom ESP32 micro-ROS car (standard version)

Sources: Yahboom's MicroROS-ESP32 course (https://www.yahboom.net/study/MicroROS-ESP32) and its lesson pages, read 2026-12-06. Rows marked "to record" are not yet checked on this robot.

## Hardware

| Part | Fact | Source |
|---|---|---|
| Controller | ESP32-S3 on Yahboom's microROS control board; runs the factory firmware | product page |
| Lidar | ORBBEC MS200 TOF | product page |
| Drive | 4 × MD310Z20 encoder motors; skid-steer or not: to record | product page |
| IMU | on the control board; model: to record. Publishes `/imu` at 24.4 Hz | course chapter 16.10; rate: R1 in status.md |
| Battery | 7.4 V, 2000 mAh, ~5 h claimed. Charge it with the 8.4 V DC charger in the battery's charging port; USB-C only powers the board. Below the alarm voltage the buzzer beeps without stop | product page; control-board page (https://www.yahboom.net/public/upload/upload-html/1713429128/Brief%20introduction%20of%20microROS%20control%20board.html, read 2026-12-06); status.md 2026-12-06 |
| Camera | none (standard version) | product page |

## Link to ROS 2

The firmware is a micro-ROS client. It sends over Wi-Fi UDP to a micro-ROS agent on the VM, which puts its topics on the VM's ROS 2 graph.

| Setting | Value on this robot | Where it is set |
|---|---|---|
| Wi-Fi network | Lukasz's home network, 2.4 GHz (ESP32-S3 has no 5 GHz); name and password stay out of this public repo | robot configuration |
| Agent IP | 192.168.178.248, the VM's bridged address | robot configuration |
| Agent port | 8090 (Yahboom's default) | robot configuration and agent command |
| `ROS_DOMAIN_ID` | 20; the VM's `~/.bashrc` also sets 20 | robot configuration and the VM's `~/.bashrc` |
| ROS namespace | empty, so topics have no prefix | robot configuration |
| Car type | `CAR_TYPE_COMPUTER` (agent over Wi-Fi UDP, not serial to a Raspberry Pi) | robot configuration |
| Motor PID, IMU yaw PID | (1, 0.2, 0.2), (1, 0, 0.2) | robot configuration |
| Firmware version | V2.1.0, compiled 2024-05-07 (the VM also holds V1.1.3 and V2.0.0 images) | read over USB and in the boot log, 2026-12-06 |
| Car's IP | 192.168.178.10, from the router's DHCP; no reservation known | boot log, 2026-12-06 |
| Lidar model | to record. The car has no screen (Lukasz, 2026-12-06); whether the firmware needs a lidar selection is unknown | — |

"Robot configuration" is `robots/yahboom/tools/config_robot.py` (Yahboom's script; only its `__main__` changed to read `~/.config/meta-aura/yahboom.env`, D16). It runs over USB serial (`/dev/ttyUSB0`, 115200 baud) on the VM; values take effect after the car reboots.
Values above were read back from the car over USB on 2026-12-06 (the script's `read_*` functions), and the agent session in R1 confirms them.

The boot log on the USB serial port (115200 baud) prints the Wi-Fi password in plain text. Never paste it into an issue, a commit or a chat.

Agent command. Our VM is Yahboom's factory image, where `sh ~/start_agent_computer.sh` runs exactly this line (read 2026-12-06):

```
docker run -it --rm -v /dev:/dev -v /dev/shm:/dev/shm --privileged --net=host microros/micro-ros-agent:humble udp4 --port 8090 -v4
```

Only one agent may run. A terminal closed without Ctrl+C leaves the container running: `docker ps | grep micro-ros-agent`, then `docker stop <id>`.

## Topics

Measured 2026-12-06 (R1 in status.md): one node, `/YB_Car_Node`; every endpoint RELIABLE, VOLATILE. Rates are 20 s counts over Wi-Fi to the VM. Yahboom's sheet (`vendor/firmware/ROS node topic information.pdf`) gives the same topics and 12, 25, 11 and 1 Hz. Every SLAM, navigation and simulation package must match this table.

| Topic | Type | Rate | Frame | Direction |
|---|---|---|---|---|
| `/scan` | `sensor_msgs/LaserScan` | 12.3 Hz (gaps 33–197 ms) | `laser_frame` | car → VM |
| `/imu` | `sensor_msgs/Imu` | 24.4 Hz (gaps 7–142 ms) | `imu_frame` | car → VM |
| `/odom_raw` | `nav_msgs/Odometry` | 10.9 Hz (gaps 39–194 ms) | `odom_frame` → `base_footprint` | car → VM |
| `/battery` | `std_msgs/UInt16` | 1.0 Hz | — | car → VM; volts × 10 (82 = 8.2 V) |
| `/cmd_vel` | `geometry_msgs/Twist` | — | — | VM → car |
| `/beep` | `std_msgs/UInt16` | — | — | VM → car; 0 off, 1 on, ≥ 10 on for that many ms (Yahboom's sheet) |
| `/servo_s1`, `/servo_s2` | `std_msgs/Int32` | — | — | VM → car; degrees, S1 −90..90, S2 −90..20 (Yahboom's sheet) |

`/scan`: 360 points per scan, 1° apart, −π..π, range 0.12–8 m as the message reports it (one message, 2026-12-06).

### Frames

The car publishes no TF (`view_frames`: "No tf data received", 2026-12-06). Yahboom's launch files build the tree on the VM:

| Link | From | Source in `vendor/yahboomcar_ws/src/` |
|---|---|---|
| `odom` → `base_footprint` | `robot_localization` EKF fusing `/odom_raw` and `/imu/data` | `yahboomcar_bringup` launch; EKF parameters in `~/yahboomcar_ws/src/robot_localization/params/ekf.yaml` (VM only, not in the copy) |
| `/imu` → `/imu/data` | `imu_complementary_filter` (from `~/imu_ws`) | `yahboomcar_bringup` launch |
| `base_footprint` → `base_link` | static, z 0.05 m | `yahboomcar_description/launch/description_launch.py` |
| `base_link` → `imu_frame` | static, (−0.003, −0.003, 0.032) m | `yahboomcar_bringup` launch |
| `base_link` → `laser_frame` | static, (−0.0046, 0, 0.094) m; only in the mapping launches | `yahboomcar_nav/launch/map_gmapping_launch.py`, `map_cartographer_launch.py` |

The URDF's sensor links are `imu_Link` and `radar_Link`, not the `imu_frame` and `laser_frame` the car stamps. Yahboom adds the static links above instead, so the URDF's own sensor links go unused. We build our own tree instead (decisions.md, D18).

## Vendor workspace

A copy of Yahboom's code, as shipped, is in [`vendor/`](vendor/README.md) (D15).

Yahboom's ROS packages are in their VM image at `~/yahboomcar_ws/src/` (factory VM user `yahboom`; inside their Docker image `/root/yahboomcar_ws/src/`). Path on our VM: `/home/yahboom/yahboomcar_ws/src/` (163 MB, 16 packages; read 2026-12-06). `~/.bashrc` also sources `~/gmapping_ws`, `~/imu_ws` (imu_tools), `~/yahboomcar_ros2_ws/yahboomcar_ws` (ROS 2 tutorial packages `pkg_*`) and `~/uros_ws` (a native `micro_ros_agent` build, an alternative to the Docker agent).
Yahboom's packages declare no license (`<license>TODO: License declaration</license>` in each `package.xml`); `robot_localization` in the same folder is upstream, Apache 2.0.

| Package | Use | Notes |
|---|---|---|
| `yahboomcar_description` | `urdf/MicroROS.urdf`; `display_launch.py` shows it in RViz with joint sliders | 9 links, each with `<inertial>` and a mesh `<collision>`; masses sum to 0.355 kg; the real car's weight: to record. Joints: 4 continuous wheels `zq`, `yq`, `zh`, `yh` (`*_Joint`), fixed `imu_Link` and `radar_Link`, revolute `jq1_Link` → `jq2_Link`. Root `base_link`; no `base_footprint`. Its sensor links differ from the frames the car stamps (Frames, above) |
| `yahboomcar_ctrl` | `ros2 run yahboomcar_ctrl yahboom_keyboard`: keyboard teleop | used for the first drive (VM shell history, 2026-12-06) |

## Simulation

Yahboom ships no Gazebo package for this car. Their Gazebo lesson (ROS 2 basics course, lesson 22) spawns a generic box in Gazebo Classic. A simulated car is our work; see [docs/robots.md](../../docs/robots.md), open question O3.

## Community work on this car

Read 2026-12-07. No widely used implementation exists (GitHub repositories with 0–2 stars). Two document this car in detail; their values below are claims until our tests (status.md) confirm them on this car.

| Repository | License | What it has |
|---|---|---|
| https://github.com/alexandergmzx/yahboomcar-ros2 | MIT | same ESP32 car, same firmware contract (`/YB_Car_Node`, domain 20, same topics and rates as we measured). Safety layer, corrected EKF with A/B data, UMBmark odometry protocol and tool (`docs/odometry-calibration.md`, `tools/umbmark.py`), 2D simulator. Its README mentions Jazzy; Humble compatibility: to check |
| https://github.com/anghelloerr/enjambre-ovejas-lobo | none stated (`NOASSERTION`): read only, do not copy | Pi5 version of the car, same chassis and board. Parameter table with a source per value (`docs/01_parametros.md`), Gazebo Fortress model, odometry error study (`docs/05_odometria.md`) |

| Claim | Value | Claimed by | How we check it |
|---|---|---|---|
| Track, wheelbase | 0.135 m, 0.095 m (URDF wheel joints) | both | ruler |
| Wheel radius | 0.024 m (STL bounding box; "measure it, the wheel looks bigger") | anghelloerr | calipers |
| `base_footprint` → `base_link` | 0.050 m in Yahboom's launch; 0.045 m if r = 0.024 (wheels would float 5 mm) | anghelloerr | from the measured wheel radius |
| Kinematic constant `ROBOT_APB` | 0.115 m = half track + half wheelbase | anghelloerr | the float 0.115 occurs once in our V2.1.0 image (2026-12-07); its use is not shown |
| Encoder | 13 lines × 4 × 1:20 = 1040 counts per wheel turn; PID every 10 ms | anghelloerr | not observable from ROS; untested |
| Mass | URDF 0.355 kg is CAD default density, not real | anghelloerr | kitchen scale |
| Drive | 4-wheel skid-steer: turns slip, so effective track is wider than 0.135 m | both | floor calibration drive |
| `/odom_raw` speed | commanded 0.15 m/s read 0.170 m/s (~13 % high) | alexandergmzx | on a stand: command, read `/odom_raw` |
| No command timeout | the car keeps the last `/cmd_vel` indefinitely; a crashed teleop leaves it driving | alexandergmzx ("measured three ways") | on a stand: one command, watch whether the wheels keep turning |
| Gyro fault | the gyro intermittently reads exactly 0 while turning | alexandergmzx | on a stand: turn, read `/imu` |
| Yahboom's EKF | trusts the wheels: 2239 mm phantom travel on a stand vs 6 mm with their corrected config | alexandergmzx | when we add IMU fusion (D18, step 2) |

Until the stand test says otherwise, treat the car as having no command timeout: stop it by publishing zero, or switch it off.

We reuse Alex's code where it fits (MIT; keep his copyright line in each copied file and name him in the package README).

## Still to measure on this car

Nothing here moves the car:
- calipers: diameter of all four wheels
- ruler: track (left–right wheel centres), wheelbase (front–rear axles), lidar scan-plane height above the floor
- kitchen scale: the whole car with battery
- lidar's forward direction: a box 0.5 m straight ahead, `ros2 topic echo /scan --once`, the index of the shortest range

On a stand, wheels off the floor (moves the wheels):
- one `/cmd_vel` message at 0.15 m/s: do the wheels stop by themselves? Compare `/odom_raw` with the command; repeat at 0.3 m/s and while turning, checking `/imu` angular z for exact zeros

On the floor: the odometry calibration drive (Alex's `docs/odometry-calibration.md`: a 2 m square, 5 times each way, needs 3 × 3 m clear).

