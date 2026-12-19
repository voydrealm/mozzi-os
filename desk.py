"""Window-local tab groups and responsive dashboard layout."""
import fcntl
import os
import shutil
from pathlib import Path
import re
import subprocess
from contextlib import contextmanager

ROOT = Path(__file__).resolve().with_name('mozzi')
SERVER = ['tmux', '-L', 'mozzi-os', '-f', str(ROOT.with_name('mozzi.conf'))]
STATE = Path.home()/'.local/state/mozzi-os'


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
    return split(parent, direction, size, role, title, str(ROOT), 'widget', role)


def layout(window, main, home):
    width, height = map(int, info(window, '#{window_width} #{window_height}').split())
    tm('set', '-wt', window, '@dashboard', '1')
    tag(main, 'main', 'Workspace')
    if width >= 64 and height >= 12:
        sizes = {}
        if not home:
            for line in tm('list-panes', '-t', '=work:0', '-F', '#{@role} #{pane_width}').splitlines():
                role, _, size = line.partition(' ')
                sizes[role] = int(size)
        left = sizes.get('nav') or int(info('=work:0', '#{@nav_width}') or 0) or min(31, width//6)
        right = sizes.get('stats', min(38, width//5))
        widget(main, 'hb', max(16, min(left, width//4)), 'nav', 'Recent chats')
        widget(main, 'h', max(20, min(right, width//3)), 'stats', 'Usage')
    hosts = [(main, 'main')]
    if home and width >= 114 and height >= 26:
        lower = split(main, 'v', max(6, height//4), 'left', 'Terminal 1')
        split(lower, 'h', '50%', 'right', 'Terminal 2')
        shell = split(main, 'h', min(44, max(26, width//4)), 'shell', 'Shell')
        upper = int(info(shell, '#{pane_height}'))
        widget(shell, 'v', max(4, upper//4), 'upload', 'Upload')
        widget(shell, 'v', max(5, upper//3), 'preview', 'Preview')
        hosts.append((shell, 'shell'))
    elif height >= 16:
        hosts.append((split(main, 'v', '36%', 'shell', 'Shell'), 'shell'))
    if height >= 16:
        for pane, role in hosts:
            number_tab(pane, role, 1)
            strip = widget(pane, 'vb', 2, role+'_tabs', '')
            tm('set', '-pt', strip, 'pane-border-format', '')
            pin_strip(window, strip, role)
    tm('select-pane', '-t', main)


def park(window, role):
    return 'mozzi-' + role + '-' + window[1:]


def number_tab(pane, role, number):
    tm('set', '-pt', pane, '@tab', str(number), ';',
       'set', '-pt', pane, 'remain-on-exit', 'on')
    tag(pane, role, 'Workspace' if role == 'main' else 'Shell')


def tabs(window, role):
    # The pane ID follows its process even while it is detached.
    group = park(window, role)
    rows = tm('list-panes', '-aF',
              '#S #{window_id} #{pane_id} #{@role} #{@tab} #{pane_dead} #{pane_current_command}|#{@name}')
    active, items = None, {}
    for row in rows.splitlines():
        fields, _, name = row.partition('|')
        session, win, pane, kind, n, dead, cmd = fields.split(' ', 6)
        if kind != role or not n.isdigit():
            continue
        if session == 'work' and win == window:
            active = pane
        elif session != group:
            continue
        items[pane] = (int(n), name, dead == '1', cmd)
    return active, dict(sorted(items.items(), key=lambda pair: pair[1][0]))


def tab_action(window, role, action, target='', directory=None, resume=None):
    if role not in ('main', 'shell') or not re.fullmatch(r'@\d+', window):
        return
    with locked():
        current, items = tabs(window, role)
        if not current:
            return
        group = park(window, role)
        if action in ('new', 'claude', 'codex'):
            command = []
            if action != 'new':
                program = shutil.which(action)
                if not program:
                    return
                command = ['env', '--', program]
                if resume:
                    from activity import ID
                    if not ID.fullmatch(resume):
                        return
                    for p in items:
                        if info(p, '#{@chat}') == resume and not items[p][2]:
                            if p != current:
                                tm('swap-pane', '-d', '-s', p, '-t', current)
                            tm('select-pane', '-t', p)
                            return
                    command += ['resume' if action == 'codex' else '--resume', resume]
            size = info(current, '#{pane_width} #{pane_height}').split()
            create = (['new-session', '-s', group, '-x', size[0], '-y', size[1]]
                      if len(items) == 1 else ['new-window', '-t', group+':'])
            target = tm(*create, '-dP', '-F', '#{pane_id}', '-c',
                        directory or info(current, '#{pane_current_path}'), *command)
            number_tab(target, role, max(t[0] for t in items.values())+1)
            if command:
                tm('set', '-pt', target, '@name', action.title())
                if resume:
                    tm('set', '-pt', target, '@chat', resume)
        elif action == 'close':
            if target != current or len(items) == 1:
                return
            target = next(p for p in items if p != current)
        elif action != 'select' or target not in items:
            return
        if target != current:
            tm('swap-pane', '-d', '-s', target, '-t', current)
            if action == 'close':
                tm('kill-pane', '-t', current)
        if target in items and items[target][2]:
            tm('respawn-pane', '-t', target)
        tm('select-pane', '-t', target)


def close_project(window, client, token=None):
    import hashlib
    with locked():
        if not re.fullmatch(r'@\d+', window):
            return
        active, index = info('=work:', '#{window_id} #{window_index}').split()
        if active != window or index == '0':
            return
        parks = {park(window, role) for role in ('main', 'shell')}
        rows = tm('list-panes', '-aF', '#S #{window_id} #{pane_id}').splitlines()
        members = [r for r in rows if r.startswith('work '+window+' ') or r.split()[0] in parks]
        key = hashlib.sha256(str(sorted(members)).encode()).hexdigest()
        if token is None:
            tm('confirm-before', '-b', '-t', client, '-p',
               'Close project and stop all jobs, including parked tabs? (y/n)',
               f'run-shell -b "\\"$MOZZI_LAUNCHER\\" close {window} #{{q:client_name}} {key}"')
        elif token == key:
            tm('kill-window', '-t', window)
            for group in parks:
                if any(r.startswith(group+' ') for r in rows):
                    tm('kill-session', '-t', '='+group)
        else:
            tm('display-message', '-c', client, 'Tabs changed. Close cancelled.')


def pin_strip(window, strip, role):
    number = 93 if role == 'main' else 94
    changed = '#{P:#{?#{&&:#{==:#{pane_id},' + strip + '},#{!=:#{pane_height},1}},x,}}'
    tm('set-hook', '-wt', window, f'window-layout-changed[{number}]',
       f'if-shell -F "{changed}" "resize-pane -t {strip} -y 1"')
    if info(strip, '#{pane_height}') != '1':
        tm('resize-pane', '-t', strip, '-y', '1')


def apply_settings():
    tm('source-file', str(ROOT.with_name('mozzi.conf')))
    for row in tm('list-panes', '-s', '-t', '=work', '-F',
                  '#{window_id} #{pane_id} #{@role}').splitlines():
        window, pane, role = row.split(' ', 2)
        if role in ('main_tabs', 'shell_tabs'):
            pin_strip(window, pane, role[:-5])
    tm('set', '-t', '=work:', '@mozzi_defaults', '4')


def toggle_chats(window):
    if not re.fullmatch(r'@\d+', window):
        return
    with locked():
        roles = {}
        for row in tm('list-panes', '-t', window, '-F', '#{pane_id} #{@role}').splitlines():
            pane, role = row.split(' ',1)
            roles[role] = pane
        if 'nav' in roles:
            tm('set', '-wt', window, '@hide_chats', '1')
        elif 'main' in roles:
            width = int(info(window, '#{window_width}'))
            size = int(info(window, '#{@nav_width}') or min(31, width//6))
            tm('set', '-wt', window, '@hide_chats', '0')
            widget(roles['main'], 'hbf', min(max(16,size),width//3), 'nav', 'Recent chats')
