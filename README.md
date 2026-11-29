# Meta Aura

Mission control for Meta AI glasses (tested on Oakley Meta HSTN), with home robots next.
The glasses stream camera, microphone and sensors through an iPhone to a hub on a laptop.
A browser dashboard on the hub controls the glasses and shows everything live.

```
Glasses ──Bluetooth──► iPhone: AuraBridge ──WebSocket──► Hub (laptop) ──► Dashboard (browser)
```

| Folder | Contents | Runs on |
|---|---|---|
| `hub/` | Python hub and the dashboard | the main machine (macOS or Windows) |
| `ios/` | AuraBridge, the iPhone app | each tester's iPhone; built on a Mac |
| `docs/` | setup, protocol, status, decisions | — |

## Start here

1. Run the hub: [docs/hub.md](docs/hub.md)
2. Build the iPhone app: [docs/ios.md](docs/ios.md)
3. Two people, one hub: [docs/testbeds.md](docs/testbeds.md)

What works, what was measured, and what is untested: [docs/status.md](docs/status.md).
Coding agents: read [AGENTS.md](AGENTS.md) first.

## Credits

Built on Meta's [Wearables Device Access Toolkit for iOS](https://github.com/meta/meta-wearables-dat-ios) (DAT SDK).
The app's session, stream, photo and microphone handling follows Meta's `CameraAccess` sample from that repository.
Using the SDK requires accepting the [Meta Wearables Developer Terms](https://wearables.developer.meta.com/terms).
