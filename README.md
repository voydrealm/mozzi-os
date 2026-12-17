<h1 align="center">⌂ &nbsp; Mozzi OS</h1>

<p align="center"><strong>A tmux workspace for Linux, with a Home dashboard and a tab for every project.</strong></p>

<p align="center">
  <a href="#pi-workspace">Pi workspace</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#open-a-project">Project tabs</a> ·
  <a href="#menu-shortcuts">Shortcuts</a> ·
  <a href="#leave-and-return">Session controls</a>
</p>

## Pi workspace

[![Full Mozzi OS dashboard with a vertical chat sidebar, central workspace, preview and upload panes, two bottom terminals and a right status column](docs/pi-home.png)](docs/pi-home.png)

*Full Raspberry Pi setup with demo data. Click the screenshot to see all 15 panes at full size.*

| Area | What’s on screen |
| --- | --- |
| Left sidebar | Workspace controls and a vertical chat list |
| Center | Agent tabs above the main workspace |
| Beside the workspace | A tabbed shell, image preview and upload area |
| Bottom row | Two side-by-side terminals |
| Right sidebar | System resources, Claude and Codex usage, network status and tasks |

### Pane controls

The Pi edition’s **F6** menu lets you add a shell, file explorer, image preview or upload pane to either row.

[![Pi workspace with the F6 pane picker open for the top and bottom rows](docs/pi-menu.png)](docs/pi-menu.png)

Both screenshots use local shells in place of remote devices and placeholders for the right-hand status panels. No accounts are connected.

## Portable edition

The public launcher opens a smaller layout with local shells, a system monitor and project tabs. The Pi sidebars and pane picker shown above are not included.

## Quick start

Use a UTF-8 terminal with **Python 3.9+** and **tmux 3.5a or newer**. Python’s standard library is enough.

```sh
git clone https://github.com/voydrealm/mozzi-os.git
cd mozzi-os
./mozzi
```

Mozzi OS runs on its own `mozzi-os` tmux socket using the included `mozzi.conf`. Your usual tmux server and configuration stay untouched. Keep the checkout in place while the workspace runs.

Home opens in the directory where you launch Mozzi OS. On first launch, a terminal at least 16 rows tall gets a lower shell. At 100 columns by 22 rows or larger, Home also shows system load and free disk space.

![Empty Home dashboard in dark mode with two shells and a system monitor](docs/home.png)

## Open a project

Click **+ Workspace** to open two shells in the focused pane’s directory. Try running a development server in one and tests in the other.

![An empty project tab in light mode with two stacked shells](docs/project-light.png)

Click a tab to switch projects. Press **Ctrl-b** then **,** to rename the current project. Keep Home at window 0.

## Menu shortcuts

Click **MOZZI OS** or press **F6**. Choose an action with the mouse, use the arrow keys and **Enter**, or press a shortcut while the menu is open.

![Home with the F6 menu open](docs/home-dark.png)

| Key | Action |
| --- | --- |
| `h` | Return to Home |
| `n` | Open a new workspace |
| `v` / `r` | Split below / to the right |
| `s` | Save the focused pane’s scrollback to a new file in `~/Documents/tmux/` |
| `t` | Toggle light and dark themes across all tabs |
| `Esc` | Close the menu |

Review transcripts before sharing. They may contain sensitive terminal output.

## Leave and return

- **Detach** with **Ctrl-b** then **d**. Your programs keep running. Run `./mozzi` again to reattach.
- **Close one shell** by typing `exit`.
- **Stop the entire workspace** with `tmux -L mozzi-os kill-server`. Save your work and stop your jobs first. This closes every tab and pane on the Mozzi OS server.

## Test

Run `./tests/smoke.sh` to check Home, project creation, theme switching, transcript saving, and reattachment. The test uses temporary home and socket directories and removes them on exit.
