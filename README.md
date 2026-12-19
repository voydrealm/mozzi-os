<h1 align="center">⌂ &nbsp; Mozzi OS</h1>

<p align="center">A mouse-friendly tmux dashboard for Linux. Keep terminals, files, tasks and system activity in one workspace.</p>

[![Home in dark mode with navigation, two tab groups, preview, upload, two lower shells and system overview](docs/home.png)](docs/home.png)

*Public build at 144 × 39. Screenshots use a temporary home directory and fictional chat titles, model usage and network totals.*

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
| Navigation | Switch projects, resume a recent local chat, open files or jump to a running tab. Click **Hide** to collapse the sidebar and **‹ Chats** to restore it. |
| Main and Shell | Click **+** for another terminal in that group. Click a tab to switch back. Double-click a tab to rename it. |
| Preview and Upload | Click the prompt, paste a local path and press Enter. Upload copies the file into `~/Uploads` and preserves existing files. Preview reads text files and supports PNG and JPEG when ImageMagick’s `convert` is installed. |
| Bottom row | Use two independent local shells for logs, tests or other commands. |
| Overview | Watch CPU, RAM, disk and network counters. Click **+ Add** to enter a task, then click a task to toggle completion. Tasks live in `~/.local/state/mozzi-os/tasks`. |

Click **Files** to browse the current workspace. Click a folder to enter it, use **←** to go up, and press **s** to open a Shell tab there. Press **q** in a file tool to close it. When connected over SSH, paths refer to files on the Linux host.

Click **CLAUDE +** or **CODEX +** to open an installed CLI in a new Main tab. Each CLI handles its own authentication. Mozzi OS itself needs no account.

Recent Chats reads your local Codex thread index and Claude history. Selecting a conversation resumes it in its project directory. Chat titles are visible on screen, so hide the sidebar before sharing your screen.

The right column shows the latest local readings for each CLI across projects. The 5-hour and 7-day values show reported usage. Context shows the share of the model window used, estimated for Codex from the last reported turn. Codex data comes from local session logs. Claude requires a status-line integration that writes `~/.cache/claude-statusline.json`. A dash means the CLI has not reported that figure.

Both sidebars appear at 64 × 12 or larger. Each project starts with fresh terminals and the Home sidebar widths, adjusted to fit. Tab strips stay one row high.

## Project workspaces

Click **+ Project** to open a project in the current Main tab’s directory. Projects have their own Main and Shell tabs. Press **Ctrl-b** then **,** to rename a project.

![Project in light mode with stacked tab groups and both sidebars](docs/project-light.png)

Switch projects using the top bar or the left sidebar. Inactive tabs keep running in detached tmux sessions. The active tab’s **×** confirms before stopping that tab. The project’s **×** confirms before closing all its jobs, including parked tabs. Home stays at window 0.

## Add panels and save a layout

Click **+ Panel** in the top bar, or press **F6** then **a**. Pick a panel to add it or focus the existing one. In a status panel, use **↑ / ↓** to scroll, **r** to refresh and **q** to close it.

| Panel | Local data source |
| --- | --- |
| Git | Branch, upstream differences, staged and unstaged changes, conflicts and untracked files from the Main tab’s working tree. No fetch or push. |
| Tailscale | Peer availability and local Serve or Funnel routes from the Tailscale CLI. No remote logins or connection probes. |
| Claude usage | Last reported quota, context, model, session cost and token counts when available. |
| Codex usage | Last reported quota, estimated context and session input and output tokens. |

The picker also opens Files, Preview and Upload. Each integration works independently. Missing tools or readings leave the other panels usable.

Resize the dividers and click **Save default** or press **F6** then **d**. Future projects use those pane kinds, positions and proportions, including hidden chats and manual shell splits. Existing projects stay as they are. Shells start fresh. Running jobs, chat selections, open files and credentials are excluded.

The layout lives in `~/.local/state/mozzi-os/default-project.json` on this host. Use **+ Panel → Reset project default** to return to the standard layout. If the saved geometry cannot fit, Mozzi opens a standard project and keeps the saved layout for larger windows.

## Shortcuts

Press **F5** for a Main tab, **Shift+F5** for a Shell tab, or **F6** for the menu. You can also click **MOZZI OS**.

![F6 menu over the public dashboard](docs/home-dark.png)

| Menu key | Action |
| --- | --- |
| `h` / `n` | Home / new project |
| `c` | Show or hide recent chats |
| `a` / `d` | Add panel / save default layout |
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

Run `./tests/projects.sh` to check integrations and saved layouts using a temporary Git repository, a stub Tailscale CLI and simulated model readings. Run `python3 tests/mouse.py` to check selection, dragging and tab renaming. Run `./tests/smoke.sh` to exercise startup, tabs, local uploads, preview, tasks, a simulated CLI, project creation, themes, transcript saving, reattachment and migration on disposable sockets.
