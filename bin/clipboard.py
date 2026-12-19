"""Explicit clipboard actions for the public tmux server."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import uuid

from desk import info, tm


def notice(client, message):
    tm('display-message', '-c', client, '-d', '3500', message)


def paste_image(pane, client):
    def current():
        return info('=work:', '#{pane_id} #{pane_in_mode} #{pane_current_command}')

    before = current()
    if before not in {pane+' 0 '+cmd for cmd in ('bash','zsh','fish','sh','nu','codex','claude')}:
        notice(client, 'Select a local shell or agent prompt first')
        return
    if os.getenv('WAYLAND_DISPLAY') and shutil.which('wl-paste'):
        command = ['wl-paste', '--no-newline', '--type', 'image/png']
    elif os.getenv('DISPLAY') and shutil.which('xclip'):
        command = ['xclip', '-selection', 'clipboard', '-t', 'image/png', '-o']
    else:
        notice(client, 'No Linux desktop clipboard. Use Upload with a path on this host.')
        return
    folder = Path.home()/'Uploads'
    folder.mkdir(mode=0o700, exist_ok=True)
    try:
        with tempfile.TemporaryFile() as src:
            subprocess.run(command, stdout=src, stderr=subprocess.DEVNULL, check=True, timeout=6)
            size = src.tell()
            src.seek(0)
            if size > 100*1024**2 or src.read(8) != b'\x89PNG\r\n\x1a\n':
                raise ValueError
            src.seek(0)
            with tempfile.NamedTemporaryFile(dir=folder, prefix='clipboard-', suffix='.png',
                                             delete=False) as dest:
                shutil.copyfileobj(src, dest)
    except (ValueError, OSError, subprocess.SubprocessError):
        notice(client, 'No PNG available on the Linux clipboard')
        return
    if current() != before:
        notice(client, 'Prompt changed. Image saved in ~/Uploads without pasting.')
        return
    name = 'image-'+uuid.uuid4().hex
    tm('set-buffer', '-b', name, '--', shlex.quote(dest.name), ';',
       'paste-buffer', '-dp', '-b', name, '-t', pane)
