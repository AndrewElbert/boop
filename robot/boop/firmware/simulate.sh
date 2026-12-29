#!/bin/bash
# simulate.sh - builds the screen program for Boop's chip and runs it on a simulated one. Nothing goes to the robot.
#   ./simulate.sh           plays the tape: all pictures, compared with the browser version (a good minute)
#   ./simulate.sh count     the same with a clock that counts instructions: how much work every screen is for the chip (a few minutes)
#   ./simulate.sh alive     everybody talks at once, with a pretend Mac at the other end of a real line (a good minute)
#   ./simulate.sh build     only build the tape program
# A second copy of this folder needs its own place for what it builds: BOOP_BUILD=/some/folder ./simulate.sh
set -eu
main() {                                                                        # as one piece, so nobody can change the script under its own feet
here="$(cd "$(dirname "$0")" && pwd)"; tools="$HOME/homelab/tools/robot"; build="${BOOP_BUILD:-$tools/build}"
[ -n "${BOOP_BUILD:-}" ] || [ "$here" = "$HOME/homelab/robot/boop/firmware" ] || {
    echo "STOP: this is a second copy of the project. It needs a place of its own for what it builds, or two programs get mixed: BOOP_BUILD=/some/folder $0 $*"; exit 1; }
program=simulator; [ "${1:-}" = alive ] && program=alive
out="$build/$program"; work="$build/tape"; [ $program = alive ] && work="$build/alive-work"
mkdir -p "$work"
export STACKCHAN="$tools/stackchan/firmware" BOOP_PROGRAM=$program
# shellcheck disable=SC1091
. "$here/tools/env.sh"
if [ ! -f "$out/build.ninja" ] || [ "$here/settings.defaults" -nt "$out/build.ninja" ] || [ "$here/simulator/sdkconfig.defaults" -nt "$out/build.ninja" ]; then
    rm -f "$out.sdkconfig"                                                      # it is made from the three lists of settings; an old one would win against them
    idf.py -C "$here/simulator" -B "$out" -DSDKCONFIG="$out.sdkconfig" -DIDF_TARGET=esp32s3 \
        -DSDKCONFIG_DEFAULTS="$STACKCHAN/sdkconfig.defaults;$here/settings.defaults;$here/simulator/sdkconfig.defaults" reconfigure > "$out.log" 2>&1 || { tail -30 "$out.log"; exit 1; }
fi
nice -n 10 ninja -C "$out" -j "${JOBS:-6}" > "$out.log" 2>&1 || { grep -E "error|warning: |FAILED" -A6 "$out.log" | head -60; exit 1; }
grep -E "binary size" "$out.log" || true
[ "${1:-}" = build ] && exit 0
(cd "$out" && python -m esptool --chip esp32s3 merge-bin --output "$work/flash.bin" --pad-to-size 16MB @flash_args > /dev/null)
python="$HOME/homelab/robot/.venv/bin/python"
if [ $program = alive ]; then "$python" -I "$here/simulator/alive.py" "$work"; "$python" "$here/../../trials.py" tested alive; exit; fi
"$HOME/homelab/tools/drawing/venv/bin/python" -I "$here/simulator/play.py" "$work" "$@"
"$python" "$here/../../trials.py" tested simulate                               # before a program goes on, "robot trial" asks whether this one passed
}
main "$@"; exit
