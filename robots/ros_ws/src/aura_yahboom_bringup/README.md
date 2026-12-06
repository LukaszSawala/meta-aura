# aura_yahboom_bringup

Everything the Yahboom car needs on the VM, for the real car and the simulated one (D18, step 1: wheel odometry only).

```
sh ~/start_agent_computer.sh                                    # real car: the micro-ROS agent first
ros2 launch aura_yahboom_bringup bringup.launch.py              # real car
ros2 launch aura_yahboom_bringup bringup.launch.py sim:=true    # after aura_sim's yahboom.launch.py
```

| Node | In | Out | Parameters |
|---|---|---|---|
| `robot_state_publisher` (+ `joint_state_publisher` on the real car) | — | `/tf_static`, wheel TF | from aura_yahboom_description |
| `ekf_filter_node` (robot_localization) | `/odom_raw` velocities | `/odometry/filtered`, TF `odom` → `base_footprint` | `config/ekf.yaml`: 30 Hz, 2D, wheel odometry only |
| `cmd_vel_timeout` | `/cmd_vel` | `/cmd_vel` (zero) | `timeout` 0.5 s (launch argument `cmd_vel_timeout`) |

`cmd_vel_timeout`: the car keeps driving on its last command (status.md, 2026-12-07). When no non-zero command arrives for `timeout` seconds, the node publishes zero three times on the same topic, once per silence. A teleop that publishes only on key presses therefore moves the car for at most 0.5 s per press.

Frames: `odom` → `base_footprint` → the model's frames. The car's own `odom_frame` stays inside `/odom_raw` messages; nothing publishes it as TF.

## Files

| Path | Contents |
|---|---|
| `launch/bringup.launch.py` | the launch above |
| `config/ekf.yaml` | robot_localization settings |
| `aura_yahboom_bringup/cmd_vel_timeout.py` | the timeout node; its decision logic (`Watchdog`) has no ROS code, so it is unit-tested alone |
| `test/test_watchdog.py` | 5 tests of that logic; `test_flake8.py`, `test_pep257.py`: ROS style checks |
| `setup.py`, `setup.cfg`, `resource/` | Python package boilerplate that `ros2 pkg create` generates |

## To do

- IMU fusion (D18 step 2) after the gyro offset is confirmed across power cycles.
- The EKF uses the car's fixed covariances (pose 0.001, twist 0.0001); set them from the floor calibration drive.
- Alex Gomez's safety layer (MIT, robots/yahboom/README.md) covers more cases than this timeout; compare before adding more safety logic.
