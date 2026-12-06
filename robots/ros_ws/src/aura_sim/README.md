# aura_sim

Gazebo Fortress worlds and a launch that puts the simulated Yahboom car in them (D19).

```
ros2 launch aura_sim yahboom.launch.py                          # apartment, with GUI
ros2 launch aura_sim yahboom.launch.py headless:=true           # server only
ros2 launch aura_yahboom_bringup bringup.launch.py sim:=true    # then the same bringup as the real car
```

While the real car is on, run the simulation on another domain (`export ROS_DOMAIN_ID=21`): both publish the same topic names.

| Launch argument | Default | Meaning |
|---|---|---|
| `world` | `apartment` | `apartment` (needs the generated model below) or `empty` |
| `headless` | `false` | server only |
| `x`, `y`, `yaw` | −6.17, 2.62, 0 | spawn pose; the default lies within 0.3 m of the phone's path during the scan (so inside the flat) and is the point there farthest from obstacles: 0.59 m clear |
| `software_gl` | `true` | Mesa software OpenGL; in this VM the virtual GPU's OpenGL renders an empty lidar (status.md 2026-12-07) |
| `verbosity` | 1 | Gazebo log level 0–4 |

Topics: those of `aura_yahboom_description` (`/cmd_vel`, `/odom_raw`, `/scan`, `/imu`, `/joint_states`) plus `/clock`; the bridge is `config/yahboom_bridge.yaml`. Frames: the car's, from robot_state_publisher.

## Files

| Path | Contents |
|---|---|
| `launch/yahboom.launch.py` | starts Gazebo, spawns the car, starts robot_state_publisher and the bridge |
| `worlds/apartment.sdf` | ground plane, light, sensor and physics systems, and the generated `apartment` model |
| `worlds/empty.sdf` | the same without the apartment, for tests |
| `config/yahboom_bridge.yaml` | which Gazebo topics become which ROS topics |
| `tools/scan_to_world.sh` | turns an RTAB-Map scan database into a Gazebo model in `robots/data/worlds/` |

## The apartment world

The scan database is the master copy; the mesh is generated into `robots/data/worlds/<name>/` (not committed):

```
robots/ros_ws/src/aura_sim/tools/scan_to_world.sh /mnt/hgfs/SHARED-VM/scan-ams-v1.db apartment -1.36 --ymin -2 --ymax 10
```

- Arguments: database, model name, floor height in the scan's frame (−1.36 m for `scan-ams-v1.db`, status.md), then `rtabmap-export` options.
- `--ymin -2 --ymax 10` leaves out the misplaced first room. Give both bounds: an unset `--ymax` defaults to 0 and keeps only 106 of 1206 nodes.
- It runs RTAB-Map 0.25 in Docker (`introlab3it/rtabmap:jammy`, 4.2 GB), because apt's 0.23.14 cannot open iOS 0.24 databases.
- The floor (up to 6 cm above it) and everything above 2.3 m are cut; Gazebo's ground plane is the floor.
- The launch finds `robots/data/worlds` through its symlinked launch file (`colcon build --symlink-install`); `AURA_WORLDS` overrides.

## To do

- The big room's walls are doubled in the scan (two outlines at an angle); the next scan should fix them, and windows need a solution (docs/robots.md, O4).
- The mesh is both visual and collision (98 605 faces); add a decimated collision mesh if physics gets slow (real-time factor 0.87 now).
- Rooms east of x = 0 read 0.10–0.23 m lower than the big room's floor; with one ground plane, their walls start below it.
