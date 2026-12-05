#!/usr/bin/env bash
# Build the Training Companion Connect IQ app.
#
#   ./build.sh              -> build a runnable .prg for the simulator (default device)
#   ./build.sh --device     -> build a signed .iq / sideloadable .prg for a real watch
#   DEVICE=fenix943mm ./build.sh   -> override target device
#   ./build.sh --test       -> build the core's (:test) functions and run them in the open simulator
#   ./build.sh --release    -> the real app as a store upload (all devices) under the PUBLIC app id, without
#                              the two developer settings (API and web URL): bin/TrainingCompanion.iq
#   ./build.sh --beta       -> the same under the beta app id (the manifest's): bin/TrainingCompanionBeta.iq
#   ./build.sh --demo       -> the real app (same id and name, so it uploads as a new version) with the
#                              demo programmes (SOF, Kettlebell, Uphill) and no pairing. Writes bin/TrainingCompanionDemo.iq
#                              (store test upload, all devices) and the sideload .prg for $DEVICE.
#                              The real app's sources are untouched; demoProgrammes stays false there.
#
# The version is garmin/VERSION (MAJOR.MINOR.PATCH, as ios/VERSION). The manifest has none:
# it is typed into the store's upload form, which --release and --demo print with the tag
# for it (ciq-v<VERSION>). Demo and real builds share the app id, so they share the sequence.
#
# Requires: the Connect IQ SDK and a developer key.
set -euo pipefail

# --- config (auto-detected; override via env) --------------------------------
SDK_MAC="$HOME/Library/Application Support/Garmin/ConnectIQ/Sdks/connectiq-sdk-mac-9.2.0-2026-06-09-92a1605b2"
SDK_WIN="$HOME/AppData/Roaming/Garmin/ConnectIQ/Sdks/connectiq-sdk-win-9.2.0-2026-06-09-92a1605b2"

if [ -n "${CIQ_SDK:-}" ]; then
  SDK="$CIQ_SDK"
elif [ -d "$SDK_MAC" ]; then
  SDK="$SDK_MAC"
else
  SDK="$SDK_WIN"
fi

KEY="${CIQ_KEY:-$HOME/.garmin-keys/developer_key}"
DEVICE="${DEVICE:-fenix947mm}"     # also try fenix943mm

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$HERE/bin"
mkdir -p "$OUT"

# Use the native binary (no .bat on Mac/Linux)
if [ -f "$SDK/bin/monkeyc" ]; then
  MONKEYC="$SDK/bin/monkeyc"
else
  MONKEYC="$SDK/bin/monkeyc.bat"
fi

# The store's two apps (see --release below).
BETA_APP_ID="53706dd3629d4c98b0becbb18135b01e"
PUBLIC_APP_ID="f1480ac2491f4efa8828ee943c1f5c27"

VERSION="$(tr -d '[:space:]' < "$(dirname "$HERE")/VERSION")"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "ERROR: garmin/VERSION must be MAJOR.MINOR.PATCH, not '$VERSION'"; exit 1; }

# --- preflight ---------------------------------------------------------------
[ -f "$MONKEYC" ] || { echo "ERROR: monkeyc not found at $MONKEYC (set CIQ_SDK)."; exit 1; }
[ -f "$KEY" ]     || { echo "ERROR: developer key not found at $KEY (set CIQ_KEY)."; exit 1; }

# --- build -------------------------------------------------------------------
if [ "${1:-}" == "--demo" ]; then
  # Staged beside this directory, so the jungle's ../core still resolves.
  STAGE="$(dirname "$HERE")/.demo-stage"
  rm -rf "$STAGE"; mkdir -p "$STAGE"
  cp -R "$HERE/source" "$HERE/resources" "$HERE/manifest.xml" "$HERE/monkey.jungle" "$HERE/packages.jungle" "$STAGE/"
  perl -pi -e 's|(<property id="demoProgrammes" type="boolean">)false|${1}true|' "$STAGE/resources/properties/properties.xml"
  perl -pi -e 's|"stamp": "dev"|"stamp": "'"$(date +%H%M)"'"|' "$STAGE"/resources/jsonData/demo_*.json
  grep -q 'id="demoProgrammes" type="boolean">true' "$STAGE/resources/properties/properties.xml" \
    || { echo "ERROR: demoProgrammes not enabled"; exit 1; }
  echo "Building demo .iq (all devices) ..."
  "$MONKEYC" -e -o "$OUT/TrainingCompanionDemo.iq" -f "$STAGE/monkey.jungle;$STAGE/packages.jungle" -y "$KEY" -r
  echo "Building demo sideload .prg for $DEVICE ..."
  "$MONKEYC" -o "$OUT/TrainingCompanionDemo-$DEVICE.prg" -f "$STAGE/monkey.jungle;$STAGE/packages.jungle" -y "$KEY" -d "$DEVICE" -r
  rm -rf "$STAGE"
  echo "Built: $OUT/TrainingCompanionDemo.iq  and  $OUT/TrainingCompanionDemo-$DEVICE.prg"
  echo "Version $VERSION: type it in the store's upload form, then: git tag ciq-v$VERSION && git push origin ciq-v$VERSION"
  exit 0
fi

if [ "${1:-}" == "--shot" ]; then
  # A demo build that opens straight on one screen (source/DebugLaunch.mc), for
  # screenshots: ./build.sh --shot "prog=sof;start=1;ticks=90" [name]. No glance,
  # so the simulator opens the app itself. Writes bin/Shot-<name>-$DEVICE.prg.
  SPEC="${2:?usage: build.sh --shot \"<spec>\" [name]}"; NAME="${3:-shot}"
  STAGE="$(dirname "$HERE")/.shot-stage"
  rm -rf "$STAGE"; mkdir -p "$STAGE"
  cp -R "$HERE/source" "$HERE/resources" "$HERE/manifest.xml" "$HERE/monkey.jungle" "$HERE/packages.jungle" "$STAGE/"
  perl -pi -e 's|(<property id="demoProgrammes" type="boolean">)false|${1}true|' "$STAGE/resources/properties/properties.xml"
  SPEC="$SPEC" perl -pi -e 's|const SPEC = "";|const SPEC = "$ENV{SPEC}";|' "$STAGE/source/DebugLaunch.mc"
  grep -q "const SPEC = \"$SPEC\";" "$STAGE/source/DebugLaunch.mc" || { echo "ERROR: the shot's spec was not written"; exit 1; }
  perl -pi -e 's|function getGlanceView\(\)|function getGlanceViewOff()|' "$STAGE/source/TrainingCompanionApp.mc"
  "$MONKEYC" -o "$OUT/Shot-$NAME-$DEVICE.prg" -f "$STAGE/monkey.jungle;$STAGE/packages.jungle" -y "$KEY" -d "$DEVICE"
  rm -rf "$STAGE"
  echo "Built: $OUT/Shot-$NAME-$DEVICE.prg"
  exit 0
fi

if [ "${1:-}" == "--test" ]; then
  # The core's (:test) functions (../core/test), run in the simulator.
  TJ="$HERE/.test.jungle"   # beside monkey.jungle, so ../core/test resolves
  printf 'base.sourcePath = $(base.sourcePath);../core/test\n' > "$TJ"
  echo "Building unit tests for $DEVICE ..."
  (cd "$HERE" && "$MONKEYC" --unit-test -o "$OUT/Tests-$DEVICE.prg" -f "monkey.jungle;packages.jungle;$TJ" -y "$KEY" -d "$DEVICE")
  echo "Running (the simulator must be open: ./run-sim.sh) ..."
  rm -f "$TJ"
  "$SDK/bin/monkeydo" "$OUT/Tests-$DEVICE.prg" "$DEVICE" -t
  exit 0
fi

if [ "${1:-}" == "--release" ] || [ "${1:-}" == "--beta" ]; then
  grep -q 'id="demoProgrammes" type="boolean">false' "$HERE/resources/properties/properties.xml" \
    || { echo "ERROR: demoProgrammes must default to false in a release"; exit 1; }
  # Staged beside this directory (as --demo), so the jungle's ../core still resolves:
  # a store build shows no developer setting. The two URL settings stay in the sources
  # for the simulator and a sideloaded build; their properties stay in every build.
  STAGE="$(dirname "$HERE")/.release-stage"
  rm -rf "$STAGE"; mkdir -p "$STAGE"
  cp -R "$HERE/source" "$HERE/resources" "$HERE/manifest.xml" "$HERE/monkey.jungle" "$HERE/packages.jungle" "$STAGE/"
  perl -0pi -e 's{\s*<setting propertyKey="(?:apiBaseUrl|webBaseUrl)".*?</setting>}{}gs' "$STAGE/resources/settings/settings.xml"
  if grep -q 'propertyKey="[a-zA-Z]*BaseUrl"' "$STAGE/resources/settings/settings.xml"; then echo "ERROR: a developer setting is left in the release"; exit 1; fi
  grep -q 'propertyKey="cueTones"' "$STAGE/resources/settings/settings.xml" || { echo "ERROR: the release lost its settings"; exit 1; }
  # The store keeps a beta app and a public one apart by app id: an app uploaded
  # as beta can never be published, so the public listing is another id. The
  # manifest's id is the beta's (and the simulator's, a sideload's, the demo's);
  # --release writes the public one. Two ids are two apps on a watch, each with
  # its own storage: a watch paired in one pairs again in the other.
  NAME="TrainingCompanionBeta"
  if [ "$1" == "--release" ]; then
    NAME="TrainingCompanion"
    perl -pi -e "s|id=\"$BETA_APP_ID\"|id=\"$PUBLIC_APP_ID\"|" "$STAGE/manifest.xml"
    grep -q "id=\"$PUBLIC_APP_ID\"" "$STAGE/manifest.xml" || { echo "ERROR: the public app id was not written"; exit 1; }
  fi
  echo "Building $1 .iq (all devices) ..."
  "$MONKEYC" -e -o "$OUT/$NAME.iq" -f "$STAGE/monkey.jungle;$STAGE/packages.jungle" -y "$KEY" -r
  rm -rf "$STAGE"
  echo "Built: $OUT/$NAME.iq  (store upload, $([ "$1" == "--release" ] && echo "the public app" || echo "the beta app"))"
  echo "Version $VERSION: type it in the store's upload form, then: git tag ciq-v$VERSION && git push origin ciq-v$VERSION"
  exit 0
fi

if [ "${1:-}" == "--device" ]; then
  echo "Building sideloadable .prg for $DEVICE ..."
  "$MONKEYC" \
    -o "$OUT/TrainingCompanion-$DEVICE.prg" \
    -f "$HERE/monkey.jungle;$HERE/packages.jungle" \
    -y "$KEY" \
    -d "$DEVICE" \
    -r
  echo "Built: $OUT/TrainingCompanion-$DEVICE.prg  (copy to GARMIN/APPS/ on the watch)"
else
  echo "Building simulator .prg for $DEVICE ..."
  "$MONKEYC" \
    -o "$OUT/TrainingCompanion.prg" \
    -f "$HERE/monkey.jungle;$HERE/packages.jungle" \
    -y "$KEY" \
    -d "$DEVICE"
  echo "Built: $OUT/TrainingCompanion.prg   (run ./run-sim.sh)"
fi
