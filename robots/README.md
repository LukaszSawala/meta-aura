# Robots

Code and facts for the home robots. ROS 2 Humble runs in an Ubuntu 22.04 VM on the Windows laptop that also runs the hub; how the two talk is not decided yet ([docs/robots.md](../docs/robots.md), open questions).

| Folder | Contents | Runs on |
|---|---|---|
| `yahboom/` | facts about the Yahboom ESP32 micro-ROS car: hardware, firmware settings, topics it publishes | — |
| `yahboom/vendor/` | Yahboom's ROS packages, firmware samples and images, as shipped | the VM; firmware on the car |
| `yahboom/tools/` | `config_robot.py`: writes Wi-Fi, agent and domain settings to the car over USB | the VM |
| `freenove/` | facts about the Freenove FNK0041 4WD car: hardware, serial protocol | — |
| `freenove/firmware/` | our changes to Freenove's Arduino sketches | the car's Uno-compatible board |
| `ros_ws/` | the ROS 2 workspace with our packages; `colcon build` here | the VM |
| `data/` | recordings, scans, maps; not committed | the VM or the laptop |

A robot folder holds what is true about that robot. ROS packages for any robot live in `ros_ws/src/`, so one `colcon build` builds everything.

Yahboom's code is kept unchanged in `yahboom/vendor/`, outside `ros_ws/` ([D15](../docs/decisions.md)). Credentials stay out of the repo ([D16](../docs/decisions.md)).
