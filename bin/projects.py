"""Shared project templates: geometry and known pane kinds only."""
import json
import os
import re
import tempfile

from desk import BIN, STATE, info, locked, tag, tm, widget

DEFAULT = STATE/'default-project.json'
CARDS = {'git': 'Git', 'tailscale': 'Tailscale', 'claude': 'Claude usage', 'codex': 'Codex usage'}
TOOLS = {'files': 'Files', 'preview': 'Preview', 'upload': 'Upload'}
WIDGETS = {**CARDS, **TOOLS, 'controls':'Navigation', 'chats': 'Recent chats', 'stats': 'Usage',
           'pi_tabs': '', 'shell_tabs': ''}
SHELLS = {'pi': 'Workspace', 'shell': 'Shell', 'left': 'Terminal 1',
          'right': 'Terminal 2', 'terminal': 'Terminal'}
PROVIDERS = {}
if not os.getenv('MOZZI_BIN'):
    from work_profile import COMMANDS as PROVIDERS
    WIDGETS.update(resources='Resources', todo='Tasks')

LEAF = re.compile(r'\d+x\d+,\d+,\d+,(\d+)')


def panes(window):
    for row in tm('list-panes', '-t', window, '-F',
                  '#{pane_id} #{@role} #{pane_height}').splitlines():
        pane, role, height = row.split(' ', 2)
        yield pane, role, int(height)


def root_folder(window):
    for pane, role, _ in panes(window):
        if role == 'pi':
            return info(pane, '#{pane_current_path}')
    return info(window, '#{pane_current_path}')


def valid(template):
    if not isinstance(template, dict) or template.get('version') != 1:
        return False
    roles, geometry = template.get('roles'), template.get('geometry')
    return (isinstance(roles, list) and 1 <= len(roles) <= 64
            and all(isinstance(r, str) and (r in WIDGETS or r in SHELLS) for r in roles)
            and roles.count('pi') == 1
            and all(roles.count(r) <= 1 for r in ('chats','stats','shell','pi_tabs','shell_tabs'))
            and isinstance(geometry, str) and len(geometry) < 16384
            and re.fullmatch(r'[0-9a-f]{4},[0-9x,{}\[\]]+', geometry)
            and len(LEAF.findall(geometry)) == len(roles))


def save_default(window):
    with locked():
        geometry = info(window, '#{window_layout}')
        # Additional shell slots always reopen locally. Never replay SSH or a job.
        mapping = {pane[1:]: role if role in WIDGETS or role in SHELLS else 'terminal'
                   for pane, role, _ in panes(window)}
        roles = [mapping.get(n) for n in LEAF.findall(geometry)]
        template = dict(version=1, roles=roles, geometry=geometry)
        if not valid(template) or len(roles) != len(mapping):
            tm('display-message', 'Layout changed or missing a main workspace. Default unchanged.')
            return
        with tempfile.NamedTemporaryFile('w', dir=STATE, delete=False) as out:
            json.dump(template, out)
        os.replace(out.name, DEFAULT)
    tm('display-message', 'Default saved for new projects')


def load_default():
    try:
        template = json.loads(DEFAULT.read_text())
        # Upgrade the original portable role names without changing geometry.
        if isinstance(template, dict) and isinstance(template.get('roles'), list):
            aliases = {'main':'pi','main_tabs':'pi_tabs','nav':'chats'}
            template['roles'] = [aliases.get(r,r) for r in template['roles'] if isinstance(r,str)]
        if valid(template):
            return template
    except (OSError, ValueError):
        pass
    return None


def restore(window, main, folder, template):
    # tmux assigns layout leaves in pane list order. Allocate empty cells
    # around the new main shell before starting any panel or secondary shell.
    roles = template['roles']
    center = roles.index('pi')
    cells = [main]
    for i in range(len(roles)-1):
        before = i < center
        blank = tm('split-window', '-dhbP' if before else '-dhP',
                   '-t', main, '-l', '2', '-F', '#{pane_id}', '')
        cells.insert(i if before else center+1, blank)
    tm('select-layout', '-t', window, template['geometry'])
    shell = tm('show', '-gv', 'default-shell')
    for pane, role in zip(cells, roles):
        if role in WIDGETS:
            command = ([str(BIN/('work-'+role))] if role in ('controls','chats')
                       else [str(BIN/'work-widget'), role])
            command = PROVIDERS.get(role, command)
            tag(pane, role, WIDGETS[role])
        else:
            command = ['env', '--', shell, '-i']
            tag(pane, role, SHELLS[role])
        if pane != main and not role.endswith('_tabs'):
            tm('respawn-pane', '-t', pane, '-c', folder, *command)
    tm('select-pane', '-t', main)


def add(window, role):
    if role not in CARDS and role not in TOOLS:
        return
    with locked():
        current = list(panes(window))
        existing = next((p for p,r,h in current if r == role), None)
        if existing:
            tm('select-pane', '-t', existing)
            return
        main = next((p for p,r,h in current if r == 'pi'), None)
        if not main:
            tm('display-message', 'Open a dashboard project first')
            return
        if role in TOOLS:
            pane = widget(main, 'v', '40%', role, TOOLS[role])
        else:
            # Keep room for both context readings in Overview.
            candidates = [(h-(12 if r=='stats' else 5), p) for p,r,h in current
                          if r=='stats' or r in CARDS]
            room, parent = max(candidates, default=(0, main))
            if room >= 6:
                pane = widget(parent, 'v', min(12, room-1, max(5, (room+5)//2)), role, CARDS[role])
            elif int(info(main, '#{pane_height}')) >= 12:
                pane = widget(main, 'v', '40%', role, CARDS[role])
            else:
                tm('display-message', 'Not enough space. Enlarge the window or close a panel.')
                return
        tm('select-pane', '-t', pane)


def menu(window, client):
    if not re.fullmatch(r'@\d+', window):
        return
    entries = []
    for key, (role, label) in zip('gtacfpu', {**CARDS, **TOOLS}.items()):
        entries.extend(['  '+label, key, f'run-shell -b "\\"{BIN}/work-spaces\\" panel-add {window} {role}"'])
    entries.extend(['', '  Reset project default', 'r',
                    f'run-shell -b "\\"{BIN}/work-spaces\\" reset-default"'])
    tm('display-menu', '-M', '-c', client, '-T', ' Add panel ', '-b', 'rounded',
       '-x', 'C', '-y', '1', *entries)
