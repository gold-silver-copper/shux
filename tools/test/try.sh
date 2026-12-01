#!/usr/bin/env bash
# try.sh: in the test container, a few panes and a viewer in a fux pane (the "terminal"), driven
# by hand: `seen PATTERN`, `keys BYTES`, `screen`. Sourced by the checks.
export XDG_RUNTIME_DIR=/run/t HOME=/root SHELL=/bin/bash PATH=/shux:$PATH
mkdir -p -m 700 /run/t
seen() { local n=0; until grep -q -- "$1" "$V/shown/screen" 2> /dev/null; do n=$((n + 1)); [ $n -lt "${2:-50}" ] || { echo "NOT SEEN: $1"; return 1; }; sleep 0.1; done; }
keys() { printf "$1" > "$V/in"; }
screen() { grep -v '^ *$' "$V/shown/screen"; }
view() { V=$(cd / && COLUMNS=${2:-100} LINES=${3:-30} fux start "t/v$RANDOM" -- shux view "${1:-main}"); }
