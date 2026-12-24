#!/bin/bash
# Runs every playtest group in parallel (4 at a time). Usage: tests/run_all.sh [group ...]
cd "$(dirname "$0")/.."
mkdir -p tests/out
G="${GODOT:-Godot_v4.8-stable_win64_console.exe}"
groups=("$@"); [ $# -eq 0 ] && groups=(moves dive falling paths tower tower_glide ground_runes crypt nave north east_and_portals altar)
printf '%s\n' "${groups[@]}" | xargs -P 4 -I{} sh -c 'timeout 90 "$0" --headless --fixed-fps 60 --path . --script res://tests/playtest.gd -- {} > tests/out/{}.log 2>&1 || true' "$G"
for g in "${groups[@]}"; do echo "== $g"; grep -vE '^Godot Engine|^$|leaked at exit|cleanup \(core|resources still in use|clear \(core' "tests/out/$g.log"; grep -q RESULT "tests/out/$g.log" || echo "  FAIL no result (crash or timeout)"; done
