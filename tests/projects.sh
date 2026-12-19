#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tests=$PWD/tests
[ -x ./mozzi ] || cd ..
app=$PWD/mozzi
export HOME="$(mktemp -d)" SHELL=/bin/bash
export TMUX_TMPDIR="$HOME"
unset TMUX TMUX_PANE CODEX_HOME CLAUDE_CONFIG_DIR
t(){ tmux -L mozzi-os "$@"; }
trap 't kill-server 2>/dev/null || true; rm -rf "$HOME"' EXIT
python3 "$tests/fixtures.py" "$HOME"
mkdir "$HOME/bin"
cat >"$HOME/bin/tailscale" <<'FAKE'
#!/bin/sh
case "$*" in
  'status --json') echo '{"BackendState":"Running","Self":{"DNSName":"demo.test."},"Peer":{"a":{"HostName":"laptop","Online":true}}}' ;;
  'serve status --json') echo '{"Web":{"demo.test:443":{"Handlers":{"/":{}}}}}' ;;
  *) exit 1 ;;
esac
FAKE
chmod +x "$HOME/bin/tailscale"
export PATH="$HOME/bin:$PATH"
git init -q -b example "$HOME/sample"
cd "$HOME/sample"
touch sample.txt
COLUMNS=160 LINES=48 "$app" --detached
win=$(t display -pt work:0 '#{window_id}')
role(){ t list-panes -t "$1" -f "#{==:#{@role},$2}" -F '#{pane_id}'; }
geometry(){ t list-panes -t "$1" -F '#{?@role,#{@role},terminal} #{pane_left} #{pane_top} #{pane_width} #{pane_height}'; }
for name in git tailscale claude codex; do "$app" panel-add "$win" "$name"; done
sleep 2
t capture-pane -pt "$(role work:0 git)" | grep example
t capture-pane -pt "$(role work:0 tailscale)" | grep 'Serve :443'
t capture-pane -pt "$(role work:0 claude)" | grep '26%'
t capture-pane -pt "$(role work:0 codex)" | grep '25%'
t resize-pane -t "$(role work:0 chats)" -x 23
t split-window -dh -t "$(role work:0 left)"
"$app" save-default
config="$HOME/.local/state/mozzi-os/default-project.json"
test -s "$config"
! grep -E 'sample|laptop|command|/tmp/' "$config"
geometry work:0 > "$HOME/before"
"$app" new
sleep 1
geometry work:1 > "$HOME/after"
diff -u "$HOME/before" "$HOME/after"
geometry work:0 | diff -u "$HOME/before" -
"$app" --detached
"$app" new
geometry work:2 | diff -u "$HOME/before" -
t kill-server
sleep .4
COLUMNS=160 LINES=48 "$app" --detached
"$app" new
geometry work:1 | diff -u "$HOME/before" -
"$app" reset-default
"$app" new
test "$(t list-panes -t work:2|wc -l)" -eq 7
echo 'Project tests passed'
