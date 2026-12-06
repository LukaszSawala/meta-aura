# Yahboom's code (as shipped)

Copied 2026-12-06 from Yahboom's factory VM (image "VM22.04 For MicRos V2.1.1, 2024/05/04"), unchanged (D15). Course: https://www.yahboom.net/study/MicroROS-ESP32. Yahboom's `package.xml` files declare no license.

| Folder | Contents | Copied from (VM) |
|---|---|---|
| `yahboomcar_ws/src/` | 15 ROS 2 packages: description (URDF, meshes), bringup, ctrl (keyboard teleop), laser, nav, msgs, multi, ESP32 car/camera/mediapipe | `~/yahboomcar_ws/src/` |
| `samples/` | ESP-IDF and micro-ROS firmware samples; Wi-Fi values in their `sdkconfig` are Yahboom's placeholders | `~/Documents/code/Samples/` |
| `firmware/` | factory firmware images V1.1.3, V2.0.0, V2.1.0; Yahboom's topic list (PDF) | `~/Documents/code/Factory-Firmware/` |
| `start_agent_computer.sh` | micro-ROS agent over Wi-Fi UDP 8090, in Docker | `~/start_agent_computer.sh` |

Left out:

| Item | Get it from |
|---|---|
| `robot_localization` (upstream, 45 MB) | `sudo apt install ros-humble-robot-localization` |
| `yahboom_esp32_mediapipe/.../file/shape_predictor_68_face_landmarks.dat` (dlib, 96 MB) | dlib's model download (`shape_predictor_68_face_landmarks.dat.bz2`); `06_FaceLandmarks.py` expects it at the path in its line 134 |
| `Samples/*.tar.gz` (ESP-IDF components, 2 × 72 MB) | Yahboom's download for the course |
| Wi-Fi settings Lukasz used | never in the repo (D16); `robots/yahboom/tools/` |

Do not edit files here. To change one, copy it to our own folder and say so in that folder's README.
The VM still builds and sources `~/yahboomcar_ws`; this copy is not built.
