# Robots

The robot half of Meta Aura: a Yahboom micro-ROS car and a Freenove 4WD now, a drone later, all controlled from the hub.
Robot facts live in `robots/<robot>/README.md`; measurements in [status.md](status.md); settled choices in [decisions.md](decisions.md).

## Goal

Relearn and apply robotics properly: ROS 2, sensor fusion, SLAM, localization, motion planning, then several robots working together.
The long-term example: "find my basketball" makes a drone scout and spot the ball, and the ground robot drives to it without seeing it itself.
Order: the Yahboom car first, until mapping and navigation work; drone and multi-robot work wait for that.

How Lukasz wants it built:

- **Proper methods, not shortcuts.** Goal reaching uses a real motion planner with obstacle avoidance, not hand-tuned turns.
- **Best available sensor for each job.** If the iPhone's LiDAR maps the apartment better than the car's lidar, use it, after a test shows it (R8).
- **The apartment changes.** The layout stays (walls, kitchen); objects move often (chairs, boxes, a ball). Robots must adapt live, without a new scan for every change: the scan is the fixed layout, and what moves is sensed and updated by the robots. The drone helps but cannot see everything.
- **Evidence before change.** Build a working bare-bones system with defaults first (D21), then tune each part. Change a part only when repeated tests under recorded conditions show the problem.
- **Professional, current methods.** Pick today's best maintained method for each job, not the simplest one that works; a result should hold up as a demo.
- **Learning first.** Each step should be understood, not only working.
- **Discussion before decisions.** Agents put major choices under Open questions with options and evidence; Lukasz decides; the choice then moves to decisions.md. Do not install, flash or restructure on an open question.

## Current setup

```mermaid
flowchart LR
  Y["Yahboom car<br/>ESP32-S3, MS200 lidar"] -- "Wi-Fi UDP 8090" --> A["micro-ROS agent"]
  F["Freenove 4WD<br/>Uno, no encoders"] -. "USB serial, then wireless (O6)" .-> B["aura_freenove_bridge<br/>planned"]
  subgraph VM["Ubuntu 22.04 VM: ROS 2 Humble"]
    A --> R(("ROS 2 graph"))
    B -.-> R
    K["teleop"] --> R
  end
  R -. "not chosen (O1)" .- H["Aura hub"]
```

Solid lines work today; dashed ones are planned.

## Run the Yahboom car from the VM

1. **Network.** VMware Virtual Network Editor: VMnet0 bridged to the laptop's Wi-Fi adapter (not "Automatic"); the VM's adapter set to Bridged. Pass: the VM's `ip a` shows an address on the laptop's subnet. Give it a DHCP reservation: the robot stores this IP.

   On this VM (read 2026-12-06, status.md): `ens33` has 192.168.178.248/24 from DHCP, gateway 192.168.178.1, the home router's subnet, so the adapter is bridged; VMware NAT would give a VMnet8 address with gateway `.2`. Still to record on Windows: whether VMnet0 is bound to the Wi-Fi adapter or "Automatic", and whether the router reserves .248.
2. **Robot settings.** Wi-Fi (2.4 GHz), agent IP, port 8090, domain ID: put them in `~/.config/meta-aura/yahboom.env` (keys in `robots/yahboom/tools/yahboom.env.example`), connect the car by USB, run `python3 robots/yahboom/tools/config_robot.py`, then reboot the car. Values in use: [robots/yahboom/README.md](../robots/yahboom/README.md).
3. **Agent.** Start it (command in the robot README), then power the robot from a charged battery (8.4 V charger; USB-C does not charge it). The agent log shows a session.
4. **Check.** `export ROS_DOMAIN_ID=<robot's>` (this VM's `~/.bashrc` already sets 20), then `ros2 node list` and `ros2 topic echo /scan --once`.
5. **Drive**, wheels off the floor first: `sudo apt install ros-humble-teleop-twist-keyboard`, then `ros2 run teleop_twist_keyboard teleop_twist_keyboard`.

| Symptom | Cause |
|---|---|
| no session in the agent log | wrong agent IP or port, 5 GHz network, or the router isolates Wi-Fi clients |
| no session; the car's USB boot log shows `sta ip` and `ROS Domain ID:20`, then nothing; no UDP from the car reaches the VM; the car beeps without stop | battery empty (seen once, 2026-12-06, status.md). Switch off, charge with the 8.4 V charger |
| session, but no nodes in `ros2 node list` | `ROS_DOMAIN_ID` differs between VM and robot |
| agent will not start | another agent is still running (robot README) |
| `apt install ros-humble-…` finds nothing new; `apt-get update` warns `EXPKEYSIG F42ED6FBAB17C654` | the ROS 2 apt signing key on the VM expired; renew it before installing |

### This VM

| Item | Value (read 2026-12-06) |
|---|---|
| Image | Yahboom's factory VM, "VM22.04 For MicRos V2.1.1, 2024/05/04" (`~/Version.txt`); Ubuntu 22.04.3, user `yahboom` |
| ROS | Humble; `~/.bashrc` sources `/opt/ros/humble/setup.bash`, then Yahboom's workspaces with `--extend` (robot README) |
| `ROS_DOMAIN_ID` | 20, set in `~/.bashrc` and printed by every new shell |
| Agent | `sh ~/start_agent_computer.sh`: Docker image `microros/micro-ros-agent:humble`, UDP 8090 |
| Teleop used so far | Yahboom's `ros2 run yahboomcar_ctrl yahboom_keyboard` (shell history); `teleop_twist_keyboard` 2.3.2 is also installed |
| ROS apt source | `packages.ros.org/ros2/ubuntu` with key `F42ED6FBAB17C654`, valid until 2030-06-01 (read 2026-12-07). Yahboom's image used `mirrors.tuna.tsinghua.edu.cn/ros2` with the expired key |
| Gazebo | Fortress (`ignition-gazebo6` 6.18.0) with `ros-humble-ros-gz`, installed 2026-12-07; Yahboom's image also has Gazebo Classic 11 |

## Roadmap

| Stage | Contents | State |
|---|---|---|
| 1 | Yahboom teleop from the VM | works (status.md, 2026-12-06) |
| 2 | Freenove on the ROS graph: firmware timeout, serial bridge, teleop | not started (R5, R6) |
| 3 | apartment scan with the iPhone; robot lidar map; compare them | starting (R7, R8) |
| 4 | simulation of the Yahboom car in the scanned apartment | works: `aura_sim`, same topics and frames as the car (status.md, 2026-12-07) |
| 5 | localization and goal reaching with a motion planner | not started |
| 6 | robots on the hub dashboard; glasses commands ("drive to where I look") | not started (O1, O2) |
| 7 | drone; multi-robot tasks | later |

## Open questions

Each lists the options known so far. None is decided.

| # | Question | Options and evidence | Unblocks |
|---|---|---|---|
| O1 | How do the hub (Windows) and ROS (VM) talk? | not researched yet | stage 6 |
| O2 | One command path for every input (keyboard, dashboard, glasses gestures, voice)? | proposed 2026-12-02: each robot takes velocity on its own topic and goals through the navigation stack; one arbiter picks the active input and stops the robot when that input goes silent. Topic names and namespaces not chosen | stage 6; affects stage 2 topic names |
| O4 | How is the apartment scanned, and in what format is it kept? | first scan with the RTAB-Map iOS app (open source; live loop closure; exports PLY/OBJ and an `rtabmap_ros` database; multi-session). Keep raw data as the master copy; generate per-robot products from it (Gazebo world, 2D map at lidar height, later 3D for the drone). A custom app (fork RTAB-Map's, or own Swift on ARKit) only after the first scan shows what is missing; a free Apple team means weekly reinstalls (D2) Next scan: windows come out as holes with visual artifacts (2026-12-07 scan); a way to model them properly is still open | stages 3–4 |
| O5 | Does the car localize on a map from the phone scan as well as on its own lidar map? | the phone records only surfaces it sees from hand height; the lidar scans one plane near the floor (height to record). Test it (R8) | stage 5 |
| O6 | Freenove wireless link | nRF24: reflash the RF remote (if the kit has one) as a USB radio for the VM. Or BLE: pass a Bluetooth adapter into the VM and talk to the BT05/JDY-33 module | stage 2 |
| O7 | How does the Freenove know where it is? | it has no encoders or IMU (robot README). Options not researched | stage 5 for the Freenove |
| O8 | How do maps stay valid when furniture moves? | not researched yet; RTAB-Map's multi-session mapping is one candidate | stage 5 |
