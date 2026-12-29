#!/bin/bash
# build.sh - turns the code for Boop's screen into web/boop.wasm, the preview for the browser.
# The first time it also builds LVGL (about a minute); later only our own files (a few seconds).
# Needs ~/homelab/tools/drawing with lvgl (v9.5.0, the version Boop uses) and wasi-sdk (a compiler for browser code).
set -eu
here="$(cd "$(dirname "$0")" && pwd)"; tools="$HOME/homelab/tools/drawing"; out="$tools/build"
sdk="$(ls -d "$tools"/wasi-sdk-*-macos | tail -1)"; lvgl="$tools/lvgl"
common="--target=wasm32-wasip1 --sysroot=$sdk/share/wasi-sysroot -O2 -g0 -ffunction-sections -fdata-sections -DLV_CONF_INCLUDE_SIMPLE -I$here -I$here/src -I$here/fonts -I$tools/cjson -I$lvgl -Wno-unused-command-line-argument"
own="$out/own-$(printf %s "$here" | cksum | cut -d' ' -f1)"                    # every copy of this folder has its own parts, or two of them would mix
export sdk common out own lvgl here
parts="$out/lvgl-$(cksum < "$here/lv_conf.h" | cut -d' ' -f1)"; lib="$parts.a"                 # LVGL depends on its settings: every version of them has its own library. By what is in the file, because a copy of the project always looks new
export parts
mkdir -p "$parts" "$own"
one() { nice -n 10 xargs -P 5 -I{} bash -c "$1" _ {}; }
if [ ! -f "$lib" ]; then
    echo "building LVGL, once"
    (cd "$lvgl" && find src -name "*.c" | grep -vE "/(drivers|freetype|ffmpeg|thorvg|gltf|nema_gfx|vg_lite|opengles|renesas|nxp|espressif|dma2d|eve|sdl|libjpeg_turbo|libpng|libwebp|rlottie|gstreamer|fsdrv|expat)/") |
        one 'f="$1"; o="$parts/$(echo "$f" | tr / _).o"; [ "$o" -nt "$lvgl/$f" ] || "$sdk/bin/clang" $common -w -c "$lvgl/$f" -o "$o"'
    "$sdk/bin/llvm-ar" rcs "$lib-$$" "$parts"/*.o && mv -f "$lib-$$" "$lib"     # in one move: another copy may be reading it
fi
new="$(ls -t "$here"/src/*.h "$here"/lv_conf.h | head -1)"; export new
ls "$here"/src/*.cpp "$here"/src/*.c "$here"/fonts/*.c "$here"/web/*.cpp "$tools"/cjson/cJSON.c 2>/dev/null |
    one 'f="$1"; o="$own/$(basename "$f").o"; if [ "$o" -nt "$f" ] && [ "$o" -nt "$new" ]; then exit 0; fi
         case "$f" in *.cpp) "$sdk/bin/clang++" $common -std=gnu++20 -fno-exceptions -fno-rtti -Wall -Wextra -Wno-missing-field-initializers -c "$f" -o "$o" ;; *) "$sdk/bin/clang" $common -w -c "$f" -o "$o" ;; esac'
[ "${1:-}" = lvgl ] && exit 0
for o in "$own"/*.o; do b="$(basename "$o" .o)"; [ -e "$here/src/$b" ] || [ -e "$here/fonts/$b" ] || [ -e "$here/web/$b" ] || [ -e "$tools/cjson/$b" ] || rm -f "$o"; done
"$sdk/bin/clang++" $common -mexec-model=reactor -fno-exceptions "$own"/*.o "$lib" -Wl,--gc-sections,--strip-all,-z,stack-size=131072 -o "$here/web/boop.wasm"
echo "web/boop.wasm: $(($(stat -f %z "$here/web/boop.wasm") / 1024)) KB"
