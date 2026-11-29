#!/usr/bin/env bash
# Generates ios/AuraBridge.xcodeproj from project.yml.
# Run after cloning and after any pull that changes ios/project.yml or adds/removes Swift files.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v xcodegen >/dev/null; then
  echo "XcodeGen is missing. Install it with: brew install xcodegen" >&2
  exit 1
fi

if [ ! -f Config/Local.xcconfig ]; then
  cp Config/Local.xcconfig.example Config/Local.xcconfig
  echo "Created ios/Config/Local.xcconfig. Set AURA_TEAM_ID and AURA_BUNDLE_ID in it, then run this again." >&2
  exit 1
fi

if grep -q "XXXXXXXXXX" Config/Local.xcconfig; then
  echo "Set AURA_TEAM_ID in ios/Config/Local.xcconfig first." >&2
  exit 1
fi

xcodegen generate --spec project.yml
echo "Done. Open ios/AuraBridge.xcodeproj, select your iPhone, press Cmd+R."
