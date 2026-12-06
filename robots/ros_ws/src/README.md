# ROS 2 packages

Our packages only; Yahboom's are in `robots/yahboom/vendor/` (D15). Build from `robots/ros_ws`:

```
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

| Rule | Why |
|---|---|
| Create packages with `ros2 pkg create`; one package per job, named `aura_<job>` | the name says what to extend, and `aura_` avoids clashes with vendor packages |
| Every node's topics, frames and parameters go in its package README | other agents wire nodes from the README, not by reading code |
| Topic names and frames for a real robot copy the table in that robot's README | SLAM, navigation and simulation then run unchanged on real and simulated robots |

| Package | Job |
|---|---|
| [`aura_yahboom_description`](aura_yahboom_description/README.md) | the Yahboom car's model and its Gazebo sensors |
| [`aura_yahboom_bringup`](aura_yahboom_bringup/README.md) | the Yahboom car on the VM: model, odometry TF, command timeout |
| [`aura_sim`](aura_sim/README.md) | Gazebo Fortress worlds from the apartment scan; the simulated car |

Planned: `aura_freenove_bridge` (serial ↔ `cmd_vel`, R5–R6). New packages need Lukasz's decision first ([docs/robots.md](../../../docs/robots.md)).
