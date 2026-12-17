# Mozzi OS

A mouse-friendly tmux workspace with a Home dashboard, project tabs and a dropdown for everyday terminal actions. Runs locally with Python's standard library and tmux. No accounts or SSH configuration needed.

## Start

Use a UTF-8 terminal on Linux with Python 3.9+ and tmux 3.5a or newer.

```sh
git clone https://github.com/voydrealm/mozzi-os.git
cd mozzi-os
./mozzi
```

The launcher creates a dedicated tmux server on the `mozzi-os` socket using the included `mozzi.conf`. It leaves your ordinary tmux server and configuration alone. Keep the checkout in place while the workspace runs.

Home opens in your current directory. At 100 columns and 22 rows or larger it includes a live system load and disk panel. The lower shell appears at 16 rows or more. These choices are made on first launch.

## Work in tabs

Click **+ Workspace** to open a pair of shells in the focused pane's directory. Click a tab to switch. Press **Ctrl-b** then **,** to rename the current project. Keep Home at window zero.

Click **MOZZI OS** or press **F6** and select an action with the mouse, arrows or a shortcut.

| Key | Action |
| --- | --- |
| h | Return Home |
| n | Create a project |
| v / r | Split below / right |
| s | Save the focused pane's scrollback to a new file in `~/Documents/tmux` |
| t | Switch between light and dark across tabs |
| Esc | Dismiss the menu |

Saved transcripts may contain sensitive terminal output. Review them before sharing.

**Ctrl-b** then **d** detaches and leaves your programs running. Run `./mozzi` again to reattach. Use `exit` to finish an individual shell. To end the entire workspace, first save your work and stop your jobs, then run `tmux -L mozzi-os kill-server`. That command ends every process attached to this server.

## Test

Run `./tests/smoke.sh` to create a temporary Home, open a project, toggle themes, save a transcript and check reattachment. The test uses a temporary home directory and socket directory and cleans them up on exit.

This portable edition focuses on local shells and the workspace UI. Device connections, account dashboards and agent orchestration are outside its scope.
