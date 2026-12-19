"""Drive an attached tmux client using terminal mouse sequences."""
import fcntl
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import tempfile
import termios
import time


def tm(*args):
    return subprocess.check_output(['tmux','-L','mozzi-os',*args], text=True).strip()


def wait(seconds=.45):
    until = time.monotonic()+seconds
    while time.monotonic()<until:
        if select.select([fd],[],[],.04)[0]:
            os.read(fd,65536)


def event(x,y,button=0,end=False):
    os.write(fd, f'\033[<{button};{x+1};{y+1}{"m" if end else "M"}'.encode())
    wait(.06)


def drag(x,y,dx=5,dy=0):
    event(x,y)
    event(x+1,y,32)
    event(x+dx,y+dy,32)
    wait(.2)
    mode = tm('display','-pt','%0','#{pane_in_mode}')
    event(x+dx,y+dy,end=True)
    wait()
    return mode


def check():
    wait(1)
    tm('send-keys','-t','%0', 'clear && echo MozziSelection', 'Enter')
    wait()
    x,y,width = map(int,tm('display','-pt','%0','#{pane_left} #{pane_top} #{pane_width}').split())
    y += 1  # status bar
    assert tm('capture-pane','-pt','%0').startswith('MozziSelection')
    tm('set-buffer','sentinel')
    assert drag(x+1,y+5)=='0', 'blank line selected'
    assert drag(x+26,y)=='0', 'trailing whitespace selected'
    assert tm('show-buffer')=='sentinel'
    assert drag(x+1,y)=='1', 'text did not select'
    assert 'ozzi' in tm('show-buffer'), tm('show-buffer')
    assert tm('display','-pt','%0','#{pane_in_mode}')=='0'
    os.write(fd,b'\033[18~')  # F7
    wait()
    assert 'ozzi' in tm('show-buffer')
    for _ in range(2):
        event(x+2,y+6)
        event(x+2,y+6,end=True)
    wait()
    assert tm('display','-pt','%0','#{pane_in_mode}')=='0'
    for _ in range(2):
        event(x+2,y)
        event(x+2,y,end=True)
    wait(.7)
    assert tm('show-buffer')=='MozziSelection', tm('show-buffer')
    drag(x+10,y-1,1,4)
    assert int(tm('display','-pt','%0','#{pane_top}'))+1 == y, 'tab border moved'
    drag(x+width,y+5,4)
    assert int(tm('display','-pt','%0','#{pane_width}'))!=width, 'border did not resize'
    for kind in ('pi_tabs','shell_tabs'):
        assert tm('list-panes','-t','work:0','-f','#{==:#{@role},'+kind+'}',
                  '-F','#{pane_height}')=='1'
    strip = tm('list-panes','-t','work:0','-f','#{==:#{@role},pi_tabs}','-F','#{pane_id}')
    sx,sy = map(int,tm('display','-pt',strip,'#{pane_left} #{pane_top}').split())
    for _ in range(2):
        os.write(fd, f'\x1b[<0;{sx+4};{sy+2}M\x1b[<0;{sx+4};{sy+2}m'.encode())
        time.sleep(.1)
    wait(2)
    os.write(fd,b'Testing\r')
    wait(2)
    assert 'Testing' in tm('capture-pane','-pt',strip), tm('display','-pt',strip,'#{@rename_hit}')
    event(16,2)
    event(16,2,end=True)
    wait(1)
    assert 'chats' not in tm('list-panes','-F','#{@role}').split()
    event(17,0)
    event(17,0,end=True)
    wait(1.5)
    assert 'chats' in tm('list-panes','-F','#{@role}').split()
    print('Mouse checks passed')


if __name__ == '__main__':
    os.chdir(Path(__file__).resolve().parents[1])
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(HOME=tmp,TMUX_TMPDIR=tmp,SHELL='/bin/bash',
                          TERM='xterm-256color',COLUMNS='120',LINES='29')
        os.environ.pop('TMUX',None)
        os.environ.pop('CODEX_HOME', None)
        os.environ.pop('CLAUDE_CONFIG_DIR', None)
        subprocess.run(['./mozzi','--detached'],check=True)
        pid,fd=pty.fork()
        if pid==0:
            os.execvp('tmux',['tmux','-L','mozzi-os','attach','-t','work'])
        try:
            fcntl.ioctl(fd,termios.TIOCSWINSZ,struct.pack('HHHH',29,120,0,0))
            check()
        finally:
            os.close(fd)
            tm('kill-server')
            os.waitpid(pid,0)
            time.sleep(.5)  # shells finish writing history
