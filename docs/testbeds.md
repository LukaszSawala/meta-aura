# Testbeds

A testbed is one person's glasses + iPhone with AuraBridge. Any number of testbeds can connect to one hub; the dashboard's selector switches between them.

## Each person

1. Builds AuraBridge with their own `AURA_TEAM_ID` and `AURA_BUNDLE_ID` ([ios.md](ios.md)).
2. Sets a distinct testbed name in the app; the hub labels data with it and stores the phone id in photo names and `telemetry.csv`.

## Reaching the hub

| Phone is | Hub URL | Status |
|---|---|---|
| on the hub's Wi-Fi | `ws://<hub LAN IP>:8765/phone` | works |
| elsewhere | `ws://<hub Tailscale IP>:8765/phone`, with Tailscale on the phone and the hub | untested; iOS may block unencrypted `ws://` outside the local network |

The dashboard is reachable from any browser that can reach port 8765 on the hub.
