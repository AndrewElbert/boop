#!/bin/bash
# build.sh - builds Boop's program for the real robot: M5Stack's software, with our hooks (stackchan.patch), our glue (robot/) and our screens.
# It never touches the robot: there is no "flash" in here.
#   ./build.sh          the result is <build>/boop/stack-chan.bin
#   ./build.sh copy     only the copy of M5Stack's source with our changes in it, for whoever builds a part of it
# A second copy of this folder needs its own place for what it builds: BOOP_BUILD=/some/folder ./build.sh
set -eu
main() {                                                                        # as one piece, so nobody can change the script under its own feet
here="$(cd "$(dirname "$0")" && pwd)"; tools="$HOME/homelab/tools/robot"; build="${BOOP_BUILD:-$tools/build}"
[ -n "${BOOP_BUILD:-}" ] || [ "$here" = "$HOME/homelab/robot/boop/firmware" ] || {
    echo "STOP: this is a second copy of the project. It needs a place of its own for what it builds, or two programs get mixed: BOOP_BUILD=/some/folder $0 $*"; exit 1; }
original="$tools/stackchan/firmware"; copy="$build/boop-src"; out="$build/boop"
mkdir -p "$build"

# 1. a copy of M5Stack's source, so the original stays as it was. (-c: the Mac only notes what is different, so 800 MB cost nothing)
[ -d "$copy" ] || cp -Rc "$original" "$copy"
if ! cmp -s "$here/stackchan.patch" "$copy/.hooks"; then                        # new hooks: first the old ones out, then the new ones in
    for list in "$copy/.hooks" "$here/stackchan.patch"; do
        [ -f "$list" ] && sed -n 's|^+++ b/\([^	]*\).*|\1|p' "$list" | while read -r f; do cp "$original/$f" "$copy/$f"; done
    done
    rm -f "$copy/.hooks"
    patch -d "$copy" -p1 --quiet < "$here/stackchan.patch"
    cp "$here/stackchan.patch" "$copy/.hooks"
fi

# 2. our glue. Only what has changed is copied, so only that is built again
glue="$copy/main/hal/boop"; mkdir -p "$glue"
state="$(git -C "$here" rev-parse --short HEAD)"; [ -z "$(git -C "$here" status --porcelain -- "$here/.." )" ] || state="$state+"
printf '#pragma once\n#define BOOP_VERSION "1"\n#define BOOP_BUILD "%s"\n' "$state" > "$build/build.h"
for f in "$here"/robot/*.h "$here"/robot/*.cc "$build/build.h"; do
    n="$(basename "$f")"
    [ -f "$glue/$n" ] || touch "$copy/main/CMakeLists.txt"                      # a new file: the list of files has to be made again, and that takes a while
    cmp -s "$f" "$glue/$n" || cp "$f" "$glue/"
done
for f in "$glue"/*; do n="$(basename "$f")"; [ -f "$here/robot/$n" ] || [ "$n" = build.h ] || { rm "$f"; touch "$copy/main/CMakeLists.txt"; }; done
[ "${1:-}" = copy ] && return

# 3. build
# shellcheck disable=SC1091
. "$here/tools/env.sh"
if [ ! -f "$out/build.ninja" ] || [ "$here/settings.defaults" -nt "$out.sdkconfig" ]; then
    rm -f "$out.sdkconfig"
    idf.py -C "$copy" -B "$out" -DSDKCONFIG="$out.sdkconfig" -DIDF_TARGET=esp32s3 -DEXTRA_COMPONENT_DIRS="$here/components" \
        -DSDKCONFIG_DEFAULTS="$copy/sdkconfig.defaults;$here/settings.defaults" reconfigure > "$out.log" 2>&1 || { tail -40 "$out.log"; exit 1; }
fi
gone="$(sed -n -e 's/^\(CONFIG_[A-Z0-9_]*\)=n$/# \1 is not set/p' -e t -e '/^CONFIG_/p' "$here/settings.defaults" | grep -vxF -f "$out.sdkconfig" || true)"      # the tools forget it without a word
[ -z "$gone" ] || { echo "$gone"; echo "STOP: these lines of settings.defaults did not arrive in the program. Does Espressif call them something else by now?"; exit 1; }
nice -n 10 ninja -C "$out" -j "${JOBS:-6}" > "$out.log" 2>&1 || { grep -E "error|FAILED|undefined" -A8 "$out.log" | head -80; exit 1; }

# 4. is it ours, and does it fit?
hot="$(python3 -I "$here/tools/hot.py" look "$out/stack-chan.map")" || {       # a function that got a new name is not in the fast memory any more, and the linker says nothing
    echo "$hot"; echo "STOP: more than a fifth of the hot functions is missing, so the list belongs to another program. How to make it anew: tools/hot.py"; exit 1; }
echo "$hot" | sed '$d'
python3 -I - "$out/stack-chan.bin" "$out/stack-chan.map" "$(echo "$hot" | tail -1)" <<'PY'
import re, sys
b, m = open(sys.argv[1], "rb").read(), open(sys.argv[2], errors="replace").read()
mark = b[288:352].split(b"\0")[0].decode("ascii", "replace")
room = 0x4F0000
assert b[0] == 0xE9 and mark.startswith("BOOP "), "this is not Boop's program: %r" % mark
assert len(b) <= room, "%d bytes, but there is only room for %d" % (len(b), room)
inside = m[m.index("\n.iram0.vectors"):m.index("\n.flash.text")]            # what sits in the small memory all day: code and tables
assert "libesp_new_jpeg.a(" not in inside.split("\n.dram0.dummy")[0], "28 kB of JPEG code are back in the small memory: see components/boop/memory.lf"
outside = m[m.index("\n.ext_ram.bss"):m.index("_ext_ram_bss_end")]                # variables in the big memory. The two of the Wi-Fi may: they never use S32C1I
ready = set(re.findall(r" /\S+/(lib[^/\s]+\.a)\(", outside)) - {"libnet80211.a", "libpp.a"}
assert not ready, "%s came ready-made and has variables in the big memory, where S32C1I does not work: see components/boop/memory.lf" % ", ".join(ready)
assert all("__wrap_mbedtls_" + f in m for f in ("psa_key_agreement_ecdh", "psa_ecp_export_public_key", "mpi_mod_mpi")), "his keys are made the slow way again: did the library rename something? See robot/quick_keys.cc"
assert "__wrap_esp_tls_conn_new_sync" in m and "__wrap_mbedtls_ssl_set_bio" in m, "his lines wait again before they send: did the library rename something? See robot/quick_line.cc"
left = 0x3FCF8000 - 4556 - int(re.search(r"(0x[0-9a-f]+) +_heap_low_start = ", m)[1], 16)   # to the end of that memory, without what belongs to the chip itself
print("%s, %d bytes, %d %% of the room. %d bytes of the small memory are free at the start. %s" % (mark, len(b), len(b) * 100 // room, left, sys.argv[3]))
PY
}
main "$@"; exit
