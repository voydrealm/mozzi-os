#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
TMUX_TMPDIR="$(mktemp -d)"
export TMUX_TMPDIR HOME="$TMUX_TMPDIR" SHELL=/bin/bash
unset TMUX TMUX_PANE CODEX_HOME CLAUDE_CONFIG_DIR
server() { tmux -L mozzi-os "$@"; }
trap 'server kill-server 2>/dev/null || true; rm -rf "$TMUX_TMPDIR"' EXIT
pane() { server list-panes -t work:0 -F '#{pane_id} #{@role}' | awk -v kind="$1" '$2==kind {print $1}'; }
mkdir "$HOME/bin"
printf '#!/bin/sh\necho "$@" > "$HOME/started"\nexec sleep 60\n' > "$HOME/bin/codex"
chmod +x "$HOME/bin/codex"
export PATH="$HOME/bin:$PATH"
python3 tests/fixtures.py "$HOME"
COLUMNS=120 LINES=29 ./mozzi --detached
server list-keys -T root | grep -q ' F6 .*display-menu'
sleep 2
test "$(server list-panes -t work:0 | wc -l)" -eq 10
server capture-pane -pt "$(pane nav)" | grep PROJECTS
server capture-pane -pt "$(pane stats)" | grep SYSTEM
server capture-pane -pt "$(pane nav)" | grep "Polish navigation"
server capture-pane -pt "$(pane stats)" | grep "Context 25%"
server capture-pane -pt "$(pane stats)" | grep "Context 26%"
window=$(server display -pt work:0 '#{window_id}')
for group in main shell; do
  first=$(pane "$group")
  ./mozzi tab "$window" "$group" new
  second=$(pane "$group")
  test "$first" != "$second"
  ./mozzi tab "$window" "$group" close "$first"
  test "$(pane "$group")" = "$second"
  ./mozzi tab "$window" "$group" select "$first"
  test "$(pane "$group")" = "$first"
done
test ! -e "$HOME/started"
python3 - "$window" <<'CHECK'
from activity import recent
from desk import tab_action, tabs
import sys
win = sys.argv[1]
_, tool, _, cwd, sid = next(c for c in recent() if c[1]=='codex')
tab_action(win, 'main', tool, directory=cwd, resume=sid)
first = tabs(win, 'main')
tab_action(win, 'main', tool, directory=cwd, resume=sid)
assert first[0] == tabs(win, 'main')[0]
CHECK
grep -q '^resume 00000000-0000-0000-0000-000000000002' "$HOME/started"
./mozzi tab "$window" main close "$(pane main)"
./mozzi tab "$window" main codex
sleep .5
test -f "$HOME/started"
./mozzi tab "$window" main close "$(pane main)"
server send-keys -t "$(pane stats)" + 'Local task' Enter
sleep .6
grep -q 'Local task' "$HOME/.local/state/mozzi-os/tasks"
name='sample $(touch not-a-command).txt'
echo 'Preview test' > "$HOME/$name"
server send-keys -t "$(pane upload)" Enter
server send-keys -t "$(pane upload)" -l "$HOME/$name"
server send-keys -t "$(pane upload)" Enter
sleep 2
cmp "$HOME/$name" "$HOME/Uploads/$name"
server capture-pane -pt "$(pane preview)" | grep 'Preview test'
test ! -e not-a-command
./mozzi new
for role in nav stats; do
  original=$(server display -pt "$(pane "$role")" "#{pane_width}")
  test "$(server list-panes -t work:1 -f "#{==:#{@role},$role}" -F "#{pane_width}")" = "$original"
done
test "$(server list-panes -t work:1 | wc -l)" -eq 6
./mozzi theme
test "$(server show -v -t work: @work_theme)" = light
./mozzi save "$(pane main)"
test "$(find "$HOME/Documents/tmux" -name '*.txt' | wc -l)" -eq 1
./mozzi --detached
test "$(server list-windows -t work | wc -l)" -eq 2
server kill-server
sleep .2
server -f /dev/null new-session -d -s work -x 120 -y 29 -n Home
before=$(server display -pt work:0 '#{pane_id} #{pane_pid}')
./mozzi --detached
test "$(server display -pt work:1 '#{pane_id} #{pane_pid}')" = "$before"
test "$(server display -pt work:0 '#{@dashboard}')" = 1
echo 'Smoke test passed'
