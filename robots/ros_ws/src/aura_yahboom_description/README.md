# aura_yahboom_description

The Yahboom car's model: Yahboom's URDF (`robots/yahboom/vendor/.../yahboomcar_description/urdf/MicroROS.urdf`) with the changes below, plus Gazebo Fortress sensors that publish what the real car publishes.

```
ros2 launch aura_yahboom_description display.launch.py      # RViz with wheel and servo sliders
ros2 launch aura_yahboom_description description.launch.py  # robot_state_publisher only
```

`description.launch.py` arguments: `sim` (add the Gazebo plugins), `use_sim_time`, `joint_state_publisher` (zero joint states; the real car publishes none).

## Files

| Path | Contents |
|---|---|
| `urdf/yahboom.urdf.xacro` | the model: links, joints, masses, collision shapes; includes the Gazebo file when `sim:=true` |
| `urdf/yahboom.gazebo.xacro` | Gazebo plugins: diff drive, joint states, lidar, IMU |
| `launch/description.launch.py` | robot_state_publisher (and optionally zero joint states) |
| `launch/display.launch.py` | RViz with sliders, to look at the model |
| `rviz/model.rviz` | RViz layout: grid, model, TF, `/scan` |
| `CMakeLists.txt` | installs the folders above and Yahboom's meshes from `vendor/` |

## Changes from Yahboom's URDF

| Change | Why |
|---|---|
| `imu_Link` → `imu_frame`, `radar_Link` → `laser_frame` | the frames the car stamps on `/imu` and `/scan` (robots/yahboom/README.md, Frames) |
| root `base_footprint`, `base_link` 0.04525 m above it | wheel radius 0.024 + axle offset 0.02125; Yahboom's launch uses 0.05, which floats the wheels |
| every mass and inertia × 2.391 | CAD total 0.3555 kg; the car weighs ~0.850 kg (robots/yahboom/README.md, Measured) |
| collisions are boxes and cylinders, not meshes | wheel cylinders r 0.024 give clean ground contact; meshes cost physics time |
| right wheel axes +y, not −y | Gazebo's diff drive expects positive joint velocity = forward on both sides |
| one inertia for all wheels, products dropped | the four CAD wheels differ below 0.1 % |
| `meshes/` installed from `vendor/` | Yahboom's files stay unchanged (D15) |

## Frames

`base_footprint` → `base_link` → `laser_frame` (0, 0, 0.0789), `imu_frame` (−0.003, −0.003, 0.0317), wheels `zq`/`yq`/`zh`/`yh`_Link (left front, right front, left rear, right rear), servo mount `jq1_Link` → `jq2_Link`. Lidar plane 0.124 m above the floor.

## Gazebo (`sim:=true`, file `urdf/yahboom.gazebo.xacro`)

| Gazebo topic | Matches the real car's | Settings |
|---|---|---|
| `/cmd_vel` | `/cmd_vel` | diff drive on two joints per side, track 0.135 m, wheel radius 0.024 m |
| `/odom_raw` | `/odom_raw`, `odom_frame` → `base_footprint` | 11 Hz; its TF goes to `sim/tf_unused` because the car publishes none |
| `/scan` | `/scan`, `laser_frame` | gpu_lidar, 360 beams from −π, 1°, 0.12–8 m, 12 Hz, noise σ 0.01 m |
| `/imu` | `/imu`, `imu_frame` | 25 Hz, gyro noise σ 0.0005 rad/s |
| `/joint_states` | none on the car | wheel angles |

aura_sim bridges these to ROS.

## To do

- Lidar height: CAD 0.124 m vs ~0.115 m measured; the MS200's optical centre inside its 33 mm housing is to record.
- Track: replace 0.135 m with the value from the floor calibration drive; a skid-steer car's effective track is wider than its geometric one.
- The real gyro's fixed offset (0.525 rad/s on z, status.md 2026-12-07) is not simulated; decide after it is confirmed across power cycles.
- Wheel friction is Gazebo's default (μ 1); turning in the sim is not compared with the car yet.
