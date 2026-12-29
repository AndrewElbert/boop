#!/bin/bash
# original.sh - builds M5Stack's software exactly as it is published, to compare it with ours. It never touches the robot.
# The result is ~/homelab/tools/robot/build/original/stack-chan.bin
set -eu
here="$(cd "$(dirname "$0")" && pwd)"; build="${BOOP_BUILD:-$HOME/homelab/tools/robot/build}"
# shellcheck disable=SC1091
. "$here/env.sh"
mkdir -p "$build"
idf.py -C "$HOME/homelab/tools/robot/stackchan/firmware" -B "$build/original" -DSDKCONFIG="$build/original.sdkconfig" reconfigure
nice -n 10 ninja -C "$build/original" -j "${JOBS:-6}"
ls -la "$build/original/stack-chan.bin"
