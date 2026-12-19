# Mozzi OS

A mouse-friendly Linux tmux workspace with independent terminal tabs, recent chats, usage panels and reusable project layouts.

## Start

Use Python 3.11+, tmux 3.5a+ and a UTF-8 terminal. Keep the checkout in a directory without spaces.

```sh
git clone https://github.com/voydrealm/mozzi-os.git
cd mozzi-os
./mozzi
```

The launcher runs on the dedicated `mozzi-os` socket. Detach with Ctrl-b d and reconnect with `./mozzi`. Keep the checkout in place while it runs. To try this version alongside an older dashboard, use a separate checkout and run `TMUX_TMPDIR="$(mktemp -d)" ./mozzi`. Keep that directory path to reconnect to the same instance.

## Workspaces

At 114 columns by 26 rows or larger, Home includes two terminal groups, lower terminals, Preview and Upload. Narrower windows use a compact layout. The right column shows system and local CLI usage. Click **Hide** above recent chats to collapse navigation. Click **Chats** to restore it.

- **+ Project** creates a clean workspace. Click **×** on a project to confirm closing its jobs and parked tabs. Home stays open.
- **+ Panel** offers Git, Tailscale, Claude, Codex, Files, Preview and Upload. Press **r** to refresh a usage card or **q** to close it.
- **Save default** records geometry and pane types for future projects. Shells start fresh. Reset from **+ Panel**. Existing projects keep their layouts.
- Click **+** on a tab strip to open a terminal. Double-click a tab to rename it. F5 opens a Main tab, Shift-F5 a Shell tab, and F6 opens the menu.
- **MOZZI OS → File → Save** writes a local transcript to `~/Documents/tmux`. F7 copies the latest tmux buffer. F8 requests a local PNG using wl-paste or xclip. Upload copies local files into `~/Uploads`.
- Double-click a recent chat to resume it using the corresponding installed CLI. Chat actions affect local CLI history. Usage depends on available local Codex logs and Claude status data in `~/.cache/claude-statusline.json`. Git follows the Main tab directory. Tailscale reads local status and Serve routes when installed.

## Personal setup

Copy `config/defaults.toml` to `config/local.toml` and change only the options you want. For example, set `panels = ["git", "tailscale"]`. Other keys are `sidebar`, `usage` and `theme` ("dark" or "light"). Use `./mozzi settings` to reload defaults for new projects. Saved layouts and interactive theme selections take precedence. Local state lives in `~/.local/state/mozzi-os`. Keep credentials outside the checkout.

## Tests

Run `tests/smoke.sh`, `tests/projects.sh`, `python3 tests/mouse.py` and `python3 tests/drag.py`. They use temporary homes and isolated tmux sockets.
