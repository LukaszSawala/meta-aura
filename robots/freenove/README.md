# Freenove 4WD car (FNK0041)

Source: Freenove's tutorial and sketches, https://github.com/Freenove/Freenove_4WD_Car_Kit (Tutorial.pdf), read 2026-11-29.

## Hardware

| Part | Fact |
|---|---|
| Controller | Uno-compatible board with a CH340 USB-serial chip; Arduino IDE board "Arduino/Genuino Uno" |
| Drive | 4 motors without encoders; M1+M2 and M3+M4 wired in parallel, so only left and right sides are controllable. Direction pins D3 (right), D4 (left); PWM pins D5 (right), D6 (left) |
| Sensors | HC-SR04 ultrasonic on a servo (D2), 3 line-tracking sensors (A1–A3), battery voltage on A0 (shared with the buzzer) |
| Wireless | Bluetooth module on pins 0/1 (BT05 or JDY-33-BLE, 9600 baud); IR receiver or nRF24L01 on the receiver port (D9–D13) |
| Odometry | none: no encoders, no IMU. It cannot know where it is without added sensing or external tracking |

## Serial protocol (Bluetooth sketch 06.4)

The Bluetooth module shares the hardware serial port with USB, so the same firmware reads commands from a USB cable or from Bluetooth. Unplug the module before uploading, or the upload fails.

Commands are `<letter>#<int>#…#` followed by `\n`, at 9600 baud.

| Command | Meaning | Example |
|---|---|---|
| `A#l#r#` | left and right motor PWM, -255..255 | `A#100#100#` |
| `B#` | stop | |
| `C#mode#r#g#b#` | LED mode and colour | `C#2#100#150#200#` |
| `D#on#` | buzzer | `D#1#` |
| `I#mV#` | car → host: battery voltage every 3 s | `I#7400#` |

The Uno resets when a serial port opens; wait ~2 s before sending.

Safety gap: sketch 06.4 has no command timeout, so the car keeps its last speed if the link drops. The RF24 sketch (05.x) stops after 1000 ms without data. Fixing this is the first firmware change (R5 in status.md).

## RF remote (only in the "with remote" kit)

The remote sends 8 ints by nRF24L01 to address `Free1`: POT1, POT2, joystick X, Y, Z, S1, S2, S3 (analog 0–1023; buttons and switches 0 = pressed/on). Whether this kit has the remote: to record.

## Firmware

`firmware/` holds sketches we change. Freenove's files are CC BY-NC-SA 3.0: keep their license header in any file copied from their repo.
