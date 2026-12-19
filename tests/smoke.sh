#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
[ -x ./mozzi ] || cd ..
export HOME="$(mktemp -d)" SHELL=/bin/bash
export TMUX_TMPDIR="$HOME"
unset TMUX TMUX_PANE CODEX_HOME CLAUDE_CONFIG_DIR
t(){ tmux -L mozzi-os "$@"; }
trap 't kill-server 2>/dev/null || true; rm -rf "$HOME"' EXIT
mkdir "$HOME/app"
cp -R bin config mozzi tmux.conf portable.conf "$HOME/app/"
cd "$HOME/app"
printf 'theme="light"\nsidebar=false\npanels=["git"]\n' >config/local.toml
COLUMNS=120 LINES=29 ./mozzi --detached
roles(){ t list-panes -t "$1" -F '#{@role}'; }
roles work:0 | grep '^git$'
! roles work:0 | grep '^chats$'
test "$(t show -vt work: @work_theme)" = light
./mozzi theme
test "$(t show -vt work: @work_theme)" = dark
./mozzi new
roles work:1 | grep '^git$'
for slot in pi shell; do
    t list-panes -t work:1 -F '#{@role} #{pane_height}' | grep "^${slot}_tabs 1$"
done
./mozzi settings
test "$(t list-windows -t work | wc -l)" -eq 2
echo 'Profile smoke tests passed'
