from types import SimpleNamespace
from pty_client import Client
from pathlib import Path
import os, subprocess as sp, tempfile, time
with tempfile.TemporaryDirectory() as d:
    env=dict(os.environ, HOME=d, TMUX_TMPDIR=d, COLUMNS='120', LINES='29', SHELL='/bin/bash', CODEX_HOME=d,CLAUDE_CONFIG_DIR=d)
    env.pop('TMUX',None)
    def tm(*cmd):
        return sp.check_output(['tmux','-L','mozzi-os',*cmd],env=env,text=True).strip()
    sp.run(['./mozzi','--detached'],env=env,check=True)
    c=Client(SimpleNamespace(env=env,sock='mozzi-os'),120,29)
    try:
        c.pump(1)
        print(c.text(0),flush=True)
        c.click(c.text(0).index('+ Panel')+2,0)
        assert c.find('Git'),[c.text(i) for i in range(6)]
        c.click(*c.find('Git'))
        c.pump(1)
        assert 'git' in tm('list-panes','-F','#{@role}')
        c.click(c.text(0).index('Save default')+1,0)
        c.pump(1)
        assert Path(d,'.local/state/mozzi-os/default-project.json').exists()
        c.click(c.text(0).index('+ Project'),0)
        c.pump(2)
        assert 'git' in tm('list-panes','-t','work:1','-F','#{@role}')
        print('Panel buttons passed')
    finally:
        c.close()
        tm('kill-server')
        time.sleep(.4)
