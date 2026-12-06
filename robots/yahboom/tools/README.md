# Yahboom tools

| File | What it does |
|---|---|
| `config_robot.py` | writes Wi-Fi, agent IP and port, ROS domain and car type to the car over USB serial (115200 baud). Yahboom's script; only `__main__` is ours: it reads `~/.config/meta-aura/yahboom.env` (D16). Values take effect after the car reboots |
| `yahboom.env.example` | the keys `config_robot.py` reads; copy to `~/.config/meta-aura/yahboom.env` and fill in. The real file never enters the repo |

```
python3 robots/yahboom/tools/config_robot.py   # car on USB, /dev/ttyUSB0
```

The car's serial boot log prints the Wi-Fi password in plain text: do not paste it anywhere.
