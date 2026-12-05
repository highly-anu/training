#!/usr/bin/env bash
# The store listing's screenshots, without a click: each screen is a demo build
# that opens on it (TrainingCompanionCIQ/source/DebugLaunch.mc, build.sh --shot),
# run in a freshly started Connect IQ simulator, whose window is captured (also
# when another window covers it) and cropped to the round 454 px face.
#
#   garmin/tools/shots/shots.sh            # every screen below
#   garmin/tools/shots/shots.sh sets rest  # only these
#
# Writes garmin/TrainingCompanionCIQ/resources/screenshots/NN-<name>.png. The
# simulator opens and closes once a screen (about 25 s each) and takes the
# keyboard focus as it opens. FACE_X / FACE_Y are where the face sits in the
# simulator's window for the fenix 9 Pro 47mm at the window's default size.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$(cd "$HERE/../../TrainingCompanionCIQ" && pwd)"
SDK="${CIQ_SDK:-$HOME/Library/Application Support/Garmin/ConnectIQ/Sdks/connectiq-sdk-mac-9.2.0-2026-06-09-92a1605b2}"
DEVICE="${DEVICE:-fenix9pro47mm}"; FACE_X="${FACE_X:-110}"; FACE_Y="${FACE_Y:-260}"; FACE="${FACE:-454}"
OUT="$APP/resources/screenshots"; TMP="$(mktemp -d)"; mkdir -p "$OUT"
export DEVICE

# name|spec, in the listing's order (DebugLaunch.mc says what each key does).
SHOTS=(
  "list|prog=sof"
  "sets|prog=sof;start=1;hr=128;ticks=95;laps=2;lapTicks=3;after=20"
  "interval|prog=kb;start=1;hr=142;step=2;ticks=75"
  "rest|prog=sof;start=1;hr=135;ticks=80;laps=1;after=45"
  "hrsum|prog=sof;start=1;hr=140;ticks=1500;laps=6;lapTicks=30;summary=hr"
  "zones|prog=sof;start=1;hr=140;ticks=1500;laps=6;lapTicks=30;summary=zones"
  "steps|prog=sof;start=1;hr=138;ticks=600;laps=9;lapTicks=20;page=2"
  "heart|prog=sof;start=1;hr=138;ticks=900;laps=3;lapTicks=40;page=1"
  "summary|prog=sof;start=1;hr=140;ticks=1500;laps=6;lapTicks=30;summary=summary"
)

swiftc -O "$HERE/crop.swift" -o "$TMP/crop"
swiftc -O "$HERE/winid.swift" -o "$TMP/winid"

quit() {
  pkill -f "connectiq-sdk-mac.*/bin/monkeydo" || true
  pkill -f "java -classpath .*connectiq-sdk-mac" || true
  pkill -f "connectiq-sdk-mac.*/bin/shell" || true
  pkill -x simulator || true
}

n=0
for entry in "${SHOTS[@]}"; do
  n=$((n + 1)); name="${entry%%|*}"; spec="${entry#*|}"
  if [ $# -gt 0 ] && [[ ! " $* " == *" $name "* ]]; then continue; fi
  "$APP/build.sh" --shot "$spec" "$name" >/dev/null
  # A fresh simulator each time: a second monkeydo does not replace a running app.
  quit; sleep 2
  ("$SDK/bin/connectiq" >/dev/null 2>&1 &); sleep 7
  ("$SDK/bin/monkeydo" "$APP/bin/Shot-$name-$DEVICE.prg" "$DEVICE" >"$TMP/$name.log" 2>&1 &); sleep 13
  if grep -q "Encountered an app crash" "$TMP/$name.log"; then echo "CRASHED: $name"; grep -v '^$' "$TMP/$name.log" | head -6; quit; exit 1; fi
  screencapture -x -o -l "$("$TMP/winid")" "$TMP/$name-window.png"
  "$TMP/crop" "$TMP/$name-window.png" "$OUT/$(printf %02d "$n")-$name.png" "$FACE_X" "$FACE_Y" "$FACE"
  echo "$OUT/$(printf %02d "$n")-$name.png"
done
quit

# The listing's hero image (1440 x 720), from three of the screens.
if [ $# -eq 0 ]; then
  swiftc -O "$HERE/hero.swift" -o "$TMP/hero"
  "$TMP/hero" "$APP/store/app_icon_500.png" "$OUT/hero.png" "$OUT/03-interval.png" "$OUT/02-sets.png" "$OUT/05-hrsum.png"
  echo "$OUT/hero.png"
fi
