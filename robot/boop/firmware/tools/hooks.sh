#!/bin/bash
# hooks.sh - writes down what we changed in M5Stack's source. Change a file in <build>/boop-src, run build.sh until it works, and then this:
# the difference to the original becomes stackchan.patch. Our own files (robot/, components/) do not belong in there.
set -eu
here="$(cd "$(dirname "$0")/.." && pwd)"; tools="$HOME/homelab/tools/robot"; copy="${BOOP_BUILD:-$tools/build}/boop-src"
cd "$tools/stackchan/firmware"
new="$(mktemp)"
{ diff -rq main "$copy/main" || true; diff -rq components "$copy/components" || true; diff -rq xiaozhi-esp32/main "$copy/xiaozhi-esp32/main" || true; } | sed -n 's/^Files \(.*\) and .* differ$/\1/p' | sort | while read -r f; do
    diff -u --label "a/$f" --label "b/$f" "$f" "$copy/$f" >> "$new" || true
done
mv "$new" "$here/stackchan.patch"; chmod 644 "$here/stackchan.patch"; cp "$here/stackchan.patch" "$copy/.hooks"
echo "$(grep -c '^+++' "$here/stackchan.patch") files, $(wc -l < "$here/stackchan.patch" | tr -d ' ') lines"
