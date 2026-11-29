# iPhone app (AuraBridge)

Built on a Mac, installed on each tester's iPhone. A free Apple ID works; builds then expire after 7 days and a free team can have at most 3 apps on a device.

## Requirements

- Xcode 26.4 or newer, signed in under Xcode > Settings > Accounts
- XcodeGen: `brew install xcodegen`
- iPhone on iOS 17.2+, Developer Mode on (Settings > Privacy & Security, appears after first connecting to Xcode)
- Glasses: Developer Mode on in the Meta AI app (Settings > App Info: tap the version number repeatedly)

## Build

```
ios/scripts/bootstrap.sh
```

First run creates `ios/Config/Local.xcconfig`. Set:

| Key | Value |
|---|---|
| `AURA_TEAM_ID` | Xcode > Settings > Accounts > your team, 10 characters |
| `AURA_BUNDLE_ID` | unique per person, e.g. `com.yourname.aurabridge` |

Run the script again, open `ios/AuraBridge.xcodeproj`, plug in the iPhone, select it, press Cmd+R.
Re-run the script after any pull that changes `ios/project.yml` or adds or removes Swift files.

## First run on the phone

1. **Link glasses** opens Meta AI; approve; you return to AuraBridge.
2. Enter the hub's Phone URL and a testbed name, tap **Save and reconnect**. Hub shows `connected`.
3. Start a stream from the dashboard once while the phone is unlocked: the first time, the camera permission prompt opens Meta AI.
4. Lock the phone. Streaming continues in the background.

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| "Your team has no devices from which to generate a provisioning profile" | Xcode has not seen this iPhone | Plug in, unlock, select the iPhone as run destination, click Try Again |
| "Untrusted Developer" on launch | first install from this Apple ID | iPhone Settings > General > VPN & Device Management > trust |
| "Build input file cannot be found" | project out of date with the files | `ios/scripts/bootstrap.sh` |
| "maximum number of apps for free development profiles" | a free team allows 3 apps per device | delete an old development app (e.g. CameraAccess) from the iPhone |
| Capability "Hotspot Configuration" not supported | free accounts cannot use the glasses' Wi-Fi transport | do not add it; this app uses Bluetooth Classic ([decisions.md](decisions.md), D1) |
| Hub stays `offline` | wrong URL, firewall, or different network | check the URL the hub prints; [hub.md](hub.md) |
| Hub stays `offline`, hub log says "rejected a phone speaking protocol N" | the app is older than the hub | pull, `ios/scripts/bootstrap.sh`, rebuild |
| Ping glasses speaks on the phone speaker | the glasses are not the iPhone's Bluetooth audio output | pick them in Control Center > AirPlay; "Spoke … via" names the output used |
