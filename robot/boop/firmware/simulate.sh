#!/bin/bash
# simulate.sh - builds the screen program for Boop's chip and runs it on a simulated one. Nothing goes to the robot.
#   ./simulate.sh           plays the tape: all pictures, compared with the browser version (a good minute)
#   ./simulate.sh count     the same with a clock that counts instructions: how much work every screen is for the chip (a few minutes)
#   ./simulate.sh slow      plays a day of Boop's on a chip that knows how slow its memory is: what a picture really costs, and where the time goes (some minutes)
#   ./simulate.sh alive     everybody talks at once, with a pretend Mac at the other end of a real line (a good minute)
#   ./simulate.sh talk      he speaks, with M5Stack's sound service as it is on Boop: does anything have to wait for ever? (a minute, and ./build.sh has to be done before)
#   ./simulate.sh ear       his real ear, in rooms made of numbers: does he hear his name, also while he talks, and does he notice when somebody stops talking? (a good minute. Nothing sounds)
#   ./simulate.sh build     only build the tape program
# A second copy of this folder needs its own place for what it builds: BOOP_BUILD=/some/folder ./simulate.sh
set -eu
main() {                                                                        # as one piece, so nobody can change the script under its own feet
here="$(cd "$(dirname "$0")" && pwd)"; tools="$HOME/homelab/tools/robot"; build="${BOOP_BUILD:-$tools/build}"
[ -n "${BOOP_BUILD:-}" ] || [ "$here" = "$HOME/homelab/robot/boop/firmware" ] || {
    echo "STOP: this is a second copy of the project. It needs a place of its own for what it builds, or two programs get mixed: BOOP_BUILD=/some/folder $0 $*"; exit 1; }
program=simulator; case "${1:-}" in alive|talk|ear) program="$1" ;; esac
out="$build/$program"; work="$build/tape"; [ $program = simulator ] || work="$build/$program-work"; [ "${1:-}" = slow ] && work="$build/slow"
mkdir -p "$work"
export STACKCHAN="$tools/stackchan/firmware" BOOP_PROGRAM=$program
# shellcheck disable=SC1091
. "$here/tools/env.sh"
more=""
if [ $program = talk ]; then
    [ -f "$build/boop.sdkconfig" ] || { echo "STOP: this test takes M5Stack's settings from the finished program, so first: $here/build.sh"; exit 1; }
    "$here/build.sh" copy
    export BOOP_SRC="$build/boop-src" BOOP_SETTINGS="$build/boop.sdkconfig" IDF_COMPONENT_MANAGER=0; more=";$here/simulator/talk/sdkconfig.defaults"
fi
[ $program = ear ] && export IDF_COMPONENT_MANAGER=0
if [ ! -f "$out/build.ninja" ] || [ "$here/settings.defaults" -nt "$out/build.ninja" ] || [ "$here/simulator/sdkconfig.defaults" -nt "$out/build.ninja" ]; then
    rm -f "$out.sdkconfig"                                                      # it is made from the three lists of settings; an old one would win against them
    idf.py -C "$here/simulator" -B "$out" -DSDKCONFIG="$out.sdkconfig" -DIDF_TARGET=esp32s3 \
        -DSDKCONFIG_DEFAULTS="$STACKCHAN/sdkconfig.defaults;$here/settings.defaults;$here/simulator/sdkconfig.defaults$more" reconfigure > "$out.log" 2>&1 || { tail -30 "$out.log"; exit 1; }
fi
nice -n 10 ninja -C "$out" -j "${JOBS:-6}" > "$out.log" 2>&1 || { grep -E "error|warning: |FAILED" -A6 "$out.log" | head -60; exit 1; }
grep -E "binary size" "$out.log" || true
[ "${1:-}" = build ] && exit 0
(cd "$out" && python -m esptool --chip esp32s3 merge-bin --output "$work/flash.bin" --pad-to-size 16MB @flash_args > /dev/null)
python="$HOME/homelab/robot/.venv/bin/python"
if [ "${1:-}" = slow ]; then                                                    # see simulator/slow/slow.py
    docker build -q -t boop-simulator-slow "$here/simulator/slow" > /dev/null
    { xtensa-esp32s3-elf-nm -n -S -C "$out/boop-simulator.elf"; xtensa-esp32s3-elf-nm -n -S "$ESP_ROM_ELF_DIR/esp32s3_rev0_rom.elf" | grep " [tT] "; } | sort > "$work/names.txt"         # the program's functions, and those in the chip's own ROM
    "$python" -I "$here/simulator/slow/slow.py" "$work" "${@:2}"; exit
fi
if [ $program = ear ]; then                                                     # see simulator/ear.py
    docker build -q -t boop-simulator-slow "$here/simulator/slow" > /dev/null                                     # the first time that takes ten minutes
    sr="$STACKCHAN/managed_components/espressif__esp-sr/model"; rm -rf "$work/names"; mkdir -p "$work/names"; cp -R "$sr/wakenet_model/wn9l_histackchan_tts3" "$work/names/"
    python "$sr/pack_model.py" -m "$work/names" -o srmodels.bin > "$work/names.log"; dd if="$work/names/srmodels.bin" of="$work/flash.bin" bs=1048576 seek=10 conv=notrunc 2> /dev/null
    "$python" -I "$here/simulator/ear.py" "$work" "${@:2}"; exit
fi
if [ $program = alive ]; then "$python" -I "$here/simulator/alive.py" "$work"; "$python" "$here/../../trials.py" tested alive; exit; fi
if [ $program = talk ]; then "$python" -I "$here/simulator/talk.py" "$work"; exit; fi
"$HOME/homelab/tools/drawing/venv/bin/python" -I "$here/simulator/play.py" "$work" "$@"
"$python" "$here/../../trials.py" tested simulate                               # before a program goes on, "robot trial" asks whether this one passed
}
main "$@"; exit
