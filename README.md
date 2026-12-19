<h1 align="center">⌂ &nbsp; Mozzi OS</h1>

<p align="center">A mouse-friendly tmux dashboard for Linux. Keep terminals, files, tasks and system activity in one workspace.</p>

[![Home in dark mode with navigation, two tab groups, preview, upload, two lower shells and system overview](docs/home.png)](docs/home.png)

*Public build at 144 × 39. Screenshots use a temporary home directory and sample storage and network totals.*

## Quick start

Use a UTF-8 terminal with Python 3.9+ and tmux 3.5a or newer. Open a terminal at least **114 columns wide and 26 rows tall** for the full Home layout.

```sh
git clone https://github.com/voydrealm/mozzi-os.git
cd mozzi-os
./mozzi
```

The launcher uses a dedicated `mozzi-os` tmux socket and the included `mozzi.conf`. Keep the checkout in place while it runs. The first launch after upgrading the old portable edition moves your existing Home window to **Previous Home** with its processes intact.

## Home

| Area | How to use it |
| --- | --- |
| Navigation | Switch workspaces, open file tools, toggle the theme, jump to a running tab or preview a saved transcript. |
| Main and Shell | Click **+** for another terminal in that group. Click a tab to switch back. Double-click a tab to rename it. |
| Preview and Upload | Click the prompt, paste a local path and press Enter. Upload copies the file into `~/Uploads` and preserves existing files. Preview reads text files and supports PNG and JPEG when ImageMagick’s `convert` is installed. |
| Bottom row | Use two independent local shells for logs, tests or other commands. |
| Overview | Watch CPU, RAM, disk and network counters. Click **+ Add** to enter a task, then click a task to toggle completion. Tasks live in `~/.local/state/mozzi-os/tasks`. |

Click **Files** to browse the current workspace. Click a folder to enter it, use **←** to go up, and press **s** to open a Shell tab there. Press **q** in a file tool to close it. When connected over SSH, paths refer to files on the Linux host.

If Claude or Codex is installed on the host, its **Start** button opens the CLI in a new Main tab. Each CLI handles its own authentication. Mozzi OS itself needs no account.

The layout adapts at creation. Navigation appears at 80 × 17, Overview at 105 × 21, and the full Home layout at 114 × 26. Narrower terminals prioritize shell space.

## Project workspaces

Click **+ Workspace** to open a project in the focused pane’s directory. Projects have their own Main and Shell tabs. Press **Ctrl-b** then **,** to rename a project.

![Project in light mode with stacked tab groups and both sidebars](docs/project-light.png)

Switch workspaces using the top bar or the left sidebar. Inactive tabs keep running in detached tmux sessions. The active tab’s **×** confirms before stopping that tab. The project’s **×** confirms before closing all its jobs, including parked tabs. Home stays at window 0.

## Shortcuts

Press **F5** for a Main tab, **Shift+F5** for a Shell tab, or **F6** for the menu. You can also click **MOZZI OS**.

![F6 menu over the public dashboard](docs/home-dark.png)

| Menu key | Action |
| --- | --- |
| `h` / `n` | Home / new workspace |
| `m` / `b` | Main tab / Shell tab |
| `f` / `p` / `u` | File explorer / preview / upload |
| `v` / `r` | Split below / to the right |
| `s` | Save focused scrollback in `~/Documents/tmux/` |
| `t` | Toggle light and dark themes |
| `Esc` | Dismiss the menu |

Drag a border to resize a pane. Dragging over empty terminal space leaves copy mode off. Double-click a word or triple-click a line to copy it. Terminal applications with their own mouse support keep receiving mouse events.

- **F7** sends the latest tmux text buffer to the attached terminal using OSC 52. Clipboard support depends on your terminal.
- **F8** saves a PNG from the Linux desktop clipboard to `~/Uploads` and pastes its path at a supported shell or agent prompt. This requires `wl-paste` or `xclip` and access to that desktop. Over SSH it cannot read your Windows clipboard.

Review transcripts before sharing. They may contain sensitive terminal output.

## Leave and return

Press **Ctrl-b** then **d** to detach. Run `./mozzi` again to reattach. If you exit a tab’s shell, click its tab to start it again.

To end the entire workspace, save your work and stop your jobs first. Running `tmux -L mozzi-os kill-server` ends all sessions on that socket.

## Test

Run `python3 tests/mouse.py` to check selection, dragging and tab renaming. Run `./tests/smoke.sh` to exercise startup, tabs, local uploads, preview, tasks, a simulated CLI, project creation, themes, transcript saving, reattachment and migration on disposable sockets.
