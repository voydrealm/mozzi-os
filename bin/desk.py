"""Helpers shared by the portable launcher and Pi project tools."""
import fcntl
import os
from pathlib import Path
import subprocess
from contextlib import contextmanager

BIN = Path(os.environ.get('MOZZI_BIN', Path.home()/'bin'))
STATE = Path(os.environ.get('MOZZI_STATE', Path.home()/'.local/state/work'))
SERVER = ['tmux']

def tm(*args):
    return subprocess.check_output(SERVER + list(args), text=True).rstrip('\n')


def info(target, fmt):
    return tm('display', '-pt', target, fmt)


@contextmanager
def locked():
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE/'layout.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def tag(pane, role, title):
    tm('set', '-pt', pane, '@role', role, ';', 'set', '-pt', pane, '@workspace_label', title)


def split(target, direction, size, role, title, *command):
    pane = tm('split-window', '-dP'+direction, '-F', '#{pane_id}', '-t', target,
              '-c', '#{pane_current_path}', '-l', str(size), *command)
    tag(pane, role, title)
    return pane


def widget(parent, direction, size, role, title):
    return split(parent, direction, size, role, title, str(BIN/'work-widget'), role)
