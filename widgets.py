"""Mouse-aware local panels. All actions target the dedicated Mozzi server."""
from pathlib import Path
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import termios
import time
import tty
import unicodedata

from desk import ROOT, STATE, tm, info, tabs, tab_action, locked


def clean(value):
    return ''.join(c if c.isprintable() else ' ' for c in str(value))


def fit(text, width):
    size = 0
    for i, c in enumerate(text):
        size += 2 if unicodedata.east_asian_width(c) in 'WF' else 1
        if size > width:
            return text[:i]
    return text


def tasks(change=None):
    with locked():
        path = STATE/'tasks'
        lines = path.read_text().splitlines() if path.exists() else []
        if change:
            if isinstance(change, tuple):
                i, expected = change
                if i < len(lines) and lines[i] == expected:
                    lines[i] = (' ' if expected.startswith('x') else 'x') + expected[1:]
            else:
                lines.insert(0, ' '+clean(change))
            with tempfile.NamedTemporaryFile('w', dir=STATE, delete=False) as f:
                f.writelines(line+'\n' for line in lines)
            os.replace(f.name, path)
        return lines


def upload(path):
    folder = Path.home()/'Uploads'
    folder.mkdir(mode=0o700, exist_ok=True)
    if not path.is_file():
        raise ValueError('Choose a local file')
    for n in range(1000):
        dest = folder/(path.name if not n else f'{path.stem}-{n}{path.suffix}')
        try:
            with path.open('rb') as source, dest.open('xb') as out:
                os.fchmod(out.fileno(), 0o600)
                shutil.copyfileobj(source, out)
            return dest
        except FileExistsError:
            continue
    raise ValueError('Too many copies')


class Panel:
    def __init__(self, role):
        self.role = role
        self.pane = os.environ['TMUX_PANE']
        self.win = info(self.pane, '#{window_id}')
        self.edit = self.note = ''
        self.value = ''
        self.pos = self.offset = 0
        self.folder = Path.cwd()
        self.cache = None
        self.last = []
        self.last_cpu = (0, 0)
        self.refresh_at = 0
        self.chat_page = 0

    def line(self, text='', fn=None, style='plain'):
        self.lines.append(self.paint(style) + fit(' '+clean(text), self.w-1))
        if fn:
            self.hits[len(self.lines)] = fn

    def paint(self, style):
        return '\033[0m\033[' + self.colors[style] + 'm'

    def prompt(self, kind):
        self.edit, self.value = kind, ''

    def enter(self):
        value = self.value.strip()
        kind, self.edit = self.edit, ''
        if not value:
            return
        if kind == 'Task':
            tasks(value)
        elif kind == 'Rename':
            tm('set', '-pt', self.rename, '@name', clean(value)[:24])
        else:
            path = Path(value.strip('"')).expanduser().resolve()
            if kind == 'Upload':
                path = upload(path)
                self.note = 'Saved · '+path.name
            self.preview(path)

    def preview(self, path):
        if not path.is_file():
            raise ValueError('File unavailable')
        tm('set', '-wt', self.win, '@preview', str(path))

    def tabstrip(self):
        role = self.role[:-5]
        current, items = tabs(self.win, role)
        if not current:
            self.line('Group closed')
            return
        def action(verb, target=''):
            tab_action(self.win, role, verb, target)
        def close():
            tm('confirm-before', '-b', '-p', 'Close this tab and stop its jobs? (y/n)',
               f'run-shell -b "\\"$MOZZI_LAUNCHER\\" tab {self.win} {role} close {current}"')
        def rename():
            self.rename = current
            self.prompt('Rename')
        text, x = '', 0
        def chip(label, fn, style='plain'):
            nonlocal text, x
            text += self.paint(style) + label
            for _ in range(sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in label)):
                x += 1
                self.buttons[x] = fn
        names = {}
        for pane, (n, name, dead, cmd) in items.items():
            title = name or ('Main' if role == 'main' and n == 1 else 'Shell')
            dot = '○' if dead else ('●' if cmd in ('bash','zsh','sh','fish','dash') else '◆')
            names[pane] = ' '+dot+' '+str(n)+' '+clean(title)+' '
        many = len(names) > 1
        compact = sum(map(len, names.values()))+8 > self.w
        ids = list(items)
        if compact and many:
            chip(' ‹ ', lambda: action('select', ids[ids.index(current)-1]), 'accent')
        for p, name in names.items():
            if compact and p != current:
                continue
            selected = p == current
            chip(fit(name, self.w-13 if compact and many else self.w-4),
                 lambda p=p: action('select', p), 'active' if selected else 'muted')
            if selected and many:
                chip(' × ', close, 'active')
        if compact and many:
            chip(' › ', lambda: action('select', ids[(ids.index(current)+1)%len(ids)]), 'accent')
        chip(' + ', lambda: action('new'), 'accent')
        self.lines.append(text)
        self.keys = {'+': lambda: action('new'), 'r': rename}

    def hide(self):
        tm('set', '-wt', self.win, '@nav_width', str(self.w), ';',
           'set', '-wt', self.win, '@hide_chats', '1')
        sys.exit(0)

    def resume(self, chat):
        _, tool, title, cwd, sid = chat
        if not shutil.which(tool):
            self.note = tool.title()+' unavailable'
            return
        if not cwd or not Path(cwd).is_dir():
            self.note = 'Folder unavailable'
            return
        tab_action(self.win, 'main', tool, directory=cwd, resume=sid)

    def nav(self):
        from activity import recent
        if info(self.win, '#{@hide_chats}') == '1':
            self.hide()
        self.line('PROJECTS'+' ‹ Hide'.rjust(max(7,self.w-11)), self.hide, 'accent')
        self.line('＋ New project', lambda: subprocess.run([ROOT,'new']))
        windows = tm('list-windows','-t','=work','-F','#{window_id} #{window_index} #{window_name}')
        entries = windows.splitlines()
        limit = max(2, self.h//5)
        if self.offset >= len(entries):
            self.offset = 0
        for row in entries[self.offset:self.offset+limit]:
            win, index, name = row.split(' ',2)
            self.line(('● ' if win == self.win else '  ')+('Home' if index=='0' else name),
                      lambda w=win: tm('select-window','-t',w),
                      'active' if win == self.win else 'plain')
        if len(entries)>limit:
            self.line('More  ›', lambda: setattr(self,'offset',0 if self.offset+limit >= len(entries) else self.offset+limit))
        if self.h >= 20:
            self.line()
            self.line('▤ Files',lambda: self.add('files'))
            self.line('↑ Upload',lambda: self.add('upload'))
            self.line('▧ Preview',lambda: self.add('preview'))
            self.line('◐ Switch theme',lambda: subprocess.run([ROOT,'theme']))
        if time.monotonic() >= self.refresh_at:
            self.chats = recent()
            self.refresh_at = time.monotonic()+6
        self.line()
        self.line('RECENT CHATS',style='accent')
        if self.note:
            self.line(self.note,style='warn')
        count = max(1,(self.h-len(self.lines)-4)//2)
        if self.chat_page >= len(self.chats):
            self.chat_page = 0
        for chat in self.chats[self.chat_page:self.chat_page+count]:
            stamp, tool, title, _, _ = chat
            age = max(0,int(time.time()-stamp))
            elapsed = 'now' if age<60 else f'{age//60}m' if age<3600 else f'{age//3600}h' if age<86400 else f'{age//86400}d'
            def choose(chat=chat):
                self.resume(chat)
            self.line(title,choose)
            self.line(f'{tool.title()} · {elapsed}',choose,'muted')
        if not self.chats:
            self.line('No local chats',style='muted')
        if len(self.chats)>count:
            start = self.chat_page+count
            self.line('More chats ›' if start<len(self.chats) else '‹ First chats',
                      lambda:setattr(self,'chat_page',start))
        self.line()
        self.line('OPEN TABS',style='accent')
        for role in ('main','shell'):
            current, items = tabs(self.win, role)
            for pane,(n,name,dead,cmd) in items.items():
                title = name or ('Exited' if dead else cmd)
                self.line(f'{role.title()} {n} · {title}',
                          lambda p=pane,r=role: tab_action(self.win,r,'select',p),
                          'accent' if pane == current else 'plain')
        if self.h > len(self.lines)+2:
            self.line()
            self.line('TRANSCRIPTS',style='accent')
            files = sorted((Path.home()/'Documents/tmux').glob('workspace-*.txt'),reverse=True)
            for path in files[:self.h-len(self.lines)]:
                self.line(path.name[10:25],lambda p=path:self.preview(p))
            if not files:
                self.line('F6 · Save transcript',style='muted')

    def add(self, role):
        rows = tm('list-panes','-t',self.win,'-F','#{pane_id} #{@role}').splitlines()
        for row in rows:
            if row.endswith(' '+role):
                tm('select-pane','-t',row.split()[0])
                return
        main = next(row.split()[0] for row in rows if row.endswith(' main'))
        from desk import widget
        widget(main,'v','40%',role,role.title())

    def stats(self):
        self.line('SYSTEM', style='accent')
        cpu = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        total, idle = sum(cpu), sum(cpu[3:5])
        prev, old = self.last_cpu
        self.last_cpu = total, idle
        mem = {k:int(v.split()[0]) for k,v in
               (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())}
        disk = shutil.disk_usage(Path.home())
        for label, ratio in [('CPU',1-(idle-old)/max(1,total-prev)),
                             ('RAM',1-mem['MemAvailable']/mem['MemTotal']),
                             ('Disk',disk.used/disk.total)]:
            width = max(3,self.w-13)
            fill = round(width*ratio)
            self.line(f'{label:4} '+ '━'*fill + '┄'*(width-fill)+f' {ratio:3.0%}',
                      style='warn' if ratio>.85 else 'plain')
        if self.h >= 16:
            self.line(f'{disk.free/2**30:.1f} GiB free',style='muted')
            self.line()
        from activity import usage
        if time.monotonic() >= self.refresh_at:
            self.metrics = {tool:usage(tool) for tool in ('claude','codex')}
            self.refresh_at = time.monotonic()+8
        for tool, (limits, context, age) in self.metrics.items():
            available = shutil.which(tool)
            title = tool.upper()+('  +' if available else '')
            self.line(title+' · '+age,
                      (lambda name=tool:tab_action(self.win,'main',name)) if available else None, 'accent')
            self.line(limits)
            self.line(context)
            if self.h >= 24:
                self.line()
        if self.h < 20:
            return
        self.line('NETWORK',style='accent')
        interfaces = sorted(Path('/sys/class/net').glob('*/operstate'))
        links = [s for s in interfaces if s.parent.name != 'lo']
        up = sum(s.read_text().strip() == 'up' for s in links)
        self.line(f'{up} of {len(links)} links up')
        counters = [s.parent/'statistics' for s in links]
        for name, counter in [('Received', 'rx_bytes'), ('Sent', 'tx_bytes')]:
            total = sum(int((base/counter).read_text()) for base in counters)
            self.line(f'{name:9} {total/2**30:.2f} GiB',style='muted')
        self.line()
        self.line('TASKS     + Add',lambda: self.prompt('Task'),'accent')
        self.keys['+'] = lambda: self.prompt('Task')
        todo = tasks()
        if not todo:
            self.line('Click + Add to begin',style='muted')
        count = max(1,self.h-len(self.lines)-1)
        for i in range(self.offset,min(len(todo),self.offset+count)):
            item = todo[i]
            done = item.startswith('x')
            self.line(('✓ ' if done else '○ ')+item[1:],lambda i=i,t=item:tasks((i,t)),
                      'muted' if done else 'plain')
        if self.h >= len(self.lines)+6:
            self.line()
            self.line('SHORTCUTS', style='accent')
            self.line('F5   Main tab', style='muted')
            self.line('F6   Menu', style='muted')
            self.line('⇧F5  Shell tab', style='muted')
            self.line('^B D Detach', style='muted')
        if len(todo)>count:
            self.line('More  ›',lambda:setattr(self,'offset',(self.offset+count)%len(todo)))

    def card(self):
        from integrations import content
        if time.monotonic() >= self.refresh_at:
            try:
                self.data = content(self.role, self.win)
            except (ValueError, TypeError, KeyError, AttributeError, OSError, subprocess.SubprocessError):
                self.data = ['Unavailable · retrying']
            self.refresh_at = time.monotonic() + (5 if self.role == 'git' else 15)
        count = max(1, self.h-1)
        self.pos = max(0, min(self.pos, len(self.data)-count))
        for n, line in enumerate(self.data[self.pos:self.pos+count]):
            self.line(line, style='accent' if n == 0 else 'plain')
        if self.h > 1:
            self.line('↑↓ Scroll · r Refresh · q Close' if len(self.data)>count else
                      'r Refresh · q Close', style='muted')
        self.keys['r'] = lambda: setattr(self, 'refresh_at', 0)

    def media(self):
        if self.role == 'upload':
            self.line('↑ Copy to ~/Uploads', lambda:self.prompt('Upload'),'accent')
            self.line(self.note or 'Enter · Paste path',style='muted')
            folder = Path.home()/'Uploads'
            for path in sorted(folder.glob('*'))[:max(0,self.h-2)]:
                self.line(path.name,lambda p=path:self.preview(p))
            self.keys['\r'] = lambda:self.prompt('Upload')
            return
        raw = info(self.win,'#{@preview}')
        self.line('▧ Open local file',lambda:self.prompt('Preview'),'accent')
        self.keys['\r'] = lambda:self.prompt('Preview')
        if not raw:
            self.line('Enter · Paste a path',style='muted')
            return
        path = Path(raw)
        self.line(path.name)
        key = (raw,self.w,self.h,path.stat().st_mtime_ns)
        if self.cache != key:
            self.picture = []
            if not path.is_file() or path.stat().st_size > 100 * 1024**2:
                raise ValueError('Preview unavailable')
            with path.open('rb') as f:
                head = f.read(4096)
                fmt = 'png' if head.startswith(b'\x89PNG') else 'jpeg' if head.startswith(b'\xff\xd8') else ''
                if fmt and shutil.which('convert'):
                    f.seek(0)
                    width, height = max(1,self.w-2),max(1,self.h-2)
                    data = subprocess.check_output(['convert','-limit','memory','64MiB',
                        '-limit','disk','0',fmt+':-','-thumbnail',f'{width}x{height*2}',
                        '-gravity','center','-background','#191e28','-extent',f'{width}x{height*2}',
                        '-depth','8','rgb:-'],stdin=f,timeout=4,stderr=subprocess.DEVNULL)
                    for row in range(height):
                        line = ' '
                        for x in range(width):
                            i = (row*2*width+x)*3
                            j = i+width*3
                            line += '\033[38;2;%d;%d;%d;48;2;%d;%dm▀' % tuple(data[i:i+3]+data[j:j+3])
                        self.picture.append(line)
                else:
                    body = head.decode('utf8','replace').splitlines() if not fmt and b'\0' not in head else ['Preview unavailable']
                    self.picture = [' '+fit(clean(s),self.w-2) for s in body[:self.h-2]]
            self.cache = key
        self.lines.extend(self.picture)

    def files(self):
        self.line('‹ '+str(self.folder),lambda:self.cd(self.folder.parent),'accent')
        paths = sorted((p for p in self.folder.iterdir() if not p.name.startswith('.')),
                       key=lambda p:(not p.is_dir(),p.name.lower()))
        self.pos = min(max(0,self.pos),max(0,len(paths)-1))
        start = max(0,self.pos-self.h+3)
        for i,path in enumerate(paths[start:start+self.h-2],start):
            self.line(('▸ ' if path.is_dir() else '  ')+path.name,
                      lambda p=path:self.open(p),'active' if i==self.pos else 'plain')
        self.line('s · Shell here   ← · Up',style='muted')
        self.keys = {'s':lambda:tab_action(self.win,'shell','new',directory=str(self.folder)),
                     '\033[D':lambda:self.cd(self.folder.parent)}
        if paths:
            self.keys['\r']=lambda:self.open(paths[self.pos])

    def cd(self,path):
        self.folder,self.pos=path,0

    def open(self,path):
        if path.is_dir():
            self.cd(path)
        else:
            self.preview(path)
            self.add('preview')

    def draw(self):
        self.w,self.h = os.get_terminal_size()
        flags = info(self.pane, '#{window_active} #{@work_theme}')
        if flags.startswith('0 '):
            return
        dark = flags.endswith(' dark')
        self.colors = dict(plain='39', muted='38;5;'+('146' if dark else '60'),
                           active='1;38;5;'+('17;48;5;80' if dark else '231;48;5;30'),
                           accent='1;38;5;'+('80' if dark else '30'),warn='38;5;203')
        self.lines,self.hits,self.buttons,self.keys=[],{},{},{}
        try:
            if self.edit:
                self.line(self.edit+' › '+self.value+'▏',style='accent')
            elif self.role.endswith('_tabs'):
                self.tabstrip()
            elif self.role in ('git','tailscale','claude','codex'):
                self.card()
            elif self.role in ('preview','upload'):
                self.media()
            else:
                getattr(self,self.role)()
        except (OSError,ValueError,subprocess.SubprocessError):
            self.line('Unavailable',style='muted')
        frame = (self.lines+['']*self.h)[:self.h]
        if (frame,self.w,dark)!=self.last:
            print('\033[?25l\033[?7l'+''.join(f'\033[{i};1H\033[0m\033[K'+line
                  for i,line in enumerate(frame,1))+'\033[0m\033[?7h',end='',flush=True)
            self.last=(frame,self.w,dark)

    def handle(self,key):
        mouse = re.fullmatch(r'\033\[<(\d+);(\d+);(\d+)([Mm])',key)
        if mouse:
            b,x,y = map(int,mouse.groups()[:3])
            if mouse[4]=='M' and b==0:
                fn=self.buttons.get(x) or self.hits.get(y)
                if fn:
                    fn()
            return
        if self.edit:
            if key in ('\r','\n'):
                self.enter()
            elif key in ('\033','\x03'):
                self.edit=''
            elif key in ('\x7f','\b'):
                self.value=self.value[:-1]
            elif key.isprintable() and len(self.value)<4096:
                self.value+=key
        elif key in self.keys:
            self.keys[key]()
        elif key in ('\033[A','\033[B'):
            self.pos+=1 if key.endswith('B') else -1
        elif key=='q' and self.role in ('files','preview','upload','git','tailscale','claude','codex'):
            sys.exit(0)

    def run(self):
        old=termios.tcgetattr(0)
        try:
            tty.setraw(0)
            print('\033[?1049h\033[?1000h\033[?1006h\033[?2004h',end='',flush=True)
            while True:
                self.draw()
                if select.select([0],[],[],1.5)[0]:
                    data=os.read(0,65536).decode('utf8','replace')
                    if not data:
                        break
                    for key in re.findall(r'\033\[<\d+;\d+;\d+[Mm]|\033\[[ABCD]|\033\[20[01]~|.',data,re.S):
                        try:
                            if key=='\033[200~' and self.role in ('upload','preview') and not self.edit:
                                self.prompt(self.role.title())
                            else:
                                self.handle(key)
                        except (OSError,ValueError,subprocess.SubprocessError):
                            self.note='Action unavailable'
        finally:
            termios.tcsetattr(0,termios.TCSADRAIN,old)


if __name__=='__main__':
    Panel(sys.argv[1]).run()
