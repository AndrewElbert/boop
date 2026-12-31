#!/bin/bash
# test.sh - builds Boop's program and plays all tests that "robot trial program" wants to see: four with the simulated chip, and one with the driver of his camera, which that chip does not have. And then "talk", where he speaks.
# Nothing goes to the robot. About eight minutes.
#   ./test.sh           one line for each; the logs of what is wrong stay, and it says where
# Commit first: a good test counts only for what is in Git. It never runs more than two at a time, more would choke this Mac.
# A second copy of this folder needs its own place for what it builds: BOOP_BUILD=/some/folder ./test.sh
set -u
camera() { "$here/../../.venv/bin/python" "$here/../../tests/test_camera.py" && "$here/../../.venv/bin/python" "$here/../../trials.py" tested camera; }
main() {                                                                        # as one piece, so nobody can change the script under its own feet
here="$(cd "$(dirname "$0")" && pwd)"; logs="$(mktemp -d "${TMPDIR:-/tmp}/boop-test.XXXXXX")"; export JOBS="${JOBS:-3}"
run() {
    local name="$1" began=$SECONDS; shift
    if "$@" > "$logs/$name.log" 2>&1; then echo "good   $name, $((SECONDS - began)) s: $(grep -v '^$' "$logs/$name.log" | grep -v '^(' | tail -1 | cut -c1-140)"
    else touch "$logs/wrong"; echo "WRONG  $name, $((SECONDS - began)) s. All of it: $logs/$name.log"; grep -E "WRONG|rror|STOP|assert" "$logs/$name.log" | tail -12; fi
}
[ -z "$(git -C "$here" status --porcelain -- "$here/..")" ] || echo "note   something in robot/boop is not in Git: these tests will not count for a trial"
run camera camera
[ -f "$logs/wrong" ] && exit 1                                                  # three seconds, and it says that the patch fits
run build "$here/build.sh" & run simulate "$here/simulate.sh" & wait
[ -f "$logs/wrong" ] && exit 1
run alive "$here/simulate.sh" alive & slow=$!
run boot python3 "$here/simulator/boot_test.py"
run install "$HOME/homelab/tools/esptool/.venv/bin/python" -I "$here/simulator/install_test.py"
run talk "$here/simulate.sh" talk
wait $slow
[ -f "$logs/wrong" ] && exit 1
rm -r "$logs"; echo "ALL GOOD in $SECONDS s"
}
main; exit
