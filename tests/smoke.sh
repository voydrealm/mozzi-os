#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
TMUX_TMPDIR="$(mktemp -d)"
export TMUX_TMPDIR
export HOME="$TMUX_TMPDIR"
unset TMUX
server() { tmux -L mozzi-os "$@"; }
trap 'server kill-server 2>/dev/null || true; rm -rf "$TMUX_TMPDIR"' EXIT
COLUMNS=140 LINES=40 ./mozzi --detached
server list-panes
server list-keys -T root | grep ' F6 .*display-menu'
test "$(server list-panes | wc -l)" -eq 3
./mozzi new
test "$(server list-panes | wc -l)" -eq 2
./mozzi theme
test "$(server show -v @work_theme)" = light
./mozzi save %0
test "$(find "$HOME/Documents/tmux" -name '*.txt' | wc -l)" -eq 1
./mozzi --detached
test "$(server list-windows | wc -l)" -eq 2
sleep 1
server capture-pane -pt %1 | grep SYSTEM
echo 'Smoke test passed'
