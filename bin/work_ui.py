"""Shared wall-clock schedule and incremental terminal renderer."""
import os
import re
import select
import subprocess
import sys
import time

PERIOD = 3

def next_tick():
    return (int(time.time()) // PERIOD + 1) * PERIOD

def wait_until(deadline):
    time.sleep(max(0, deadline - time.time()))

ESCAPES = re.compile(r'\033(?:\[[0-9;]*m|\]8;;.*?\033\\)')

class Screen:
    def __init__(self):
        self.previous = []
        self.size = None

    def draw(self, lines):
        size = os.get_terminal_size()
        frame = lines[:size.lines]
        old = self.previous if self.size == size else []
        changes = []
        for i in range(max(len(old), len(frame)) if old else size.lines):
            line = frame[i] if i < len(frame) else ''
            if i < len(old) and line == old[i]:
                continue
            clear_tail = '\033[K' if len(ESCAPES.sub('',line)) < size.columns else ''
            changes.append(f'\033[{i+1};1H{line}\033[0m{clear_tail}')
        self.previous, self.size = frame, size
        if changes:
            sys.stdout.write('\033[?25l\033[?7l' + ''.join(changes) + '\033[H\033[?7h')
            sys.stdout.flush()


# -- shared dropdown rules ------------------------------------------------------------
# Every menu in Mozzi OS follows the same interaction: click or arrow/shortcut key to
# choose, Esc or an outside click to dismiss, destructive actions in red, and the menu
# never leaves its container.  Two renderers share them: tmux's native display-menu for
# menus over the whole window, and inline_menu for menus drawn inside a sidebar pane.

TITLE_STYLE = '\033[1;97;48;5;25m'
ITEM_STYLE = '\033[48;5;153;38;5;17m'
DANGER_STYLE = '\033[48;5;153;38;5;160m'


def inline_menu(screen, title, choices, y, still_valid=None):
    """Draw choices [(key, label, verb, danger)] below `title` inside this pane.
    Returns the chosen verb, or None when dismissed (Esc, outside click, resize,
    focus loss).  The previous frame is always restored."""
    w, h = os.get_terminal_size()
    if h < len(choices) + 1:
        return None
    top = max(0, min(y, h - len(choices) - 1))
    original = screen.previous[:]
    frame = original + [''] * (h - len(original))
    frame[top] = TITLE_STYLE + f' {title}   Esc ×'[:w].ljust(w) + '\033[0m'
    def draw(selected):
        for i, (key, label, verb, danger) in enumerate(choices):
            style = DANGER_STYLE if danger else ITEM_STYLE
            if i == selected:
                style += '\033[1;7m'
            frame[top + 1 + i] = style + f'  {key}   {label}'[:w].ljust(w) + '\033[0m'
        screen.draw(frame)

    selected = 0
    draw(selected)
    if still_valid is None and os.environ.get('TMUX_PANE'):
        def still_valid():
            pane = os.environ['TMUX_PANE']
            return subprocess.run(['tmux', 'display', '-pt', pane, '#{pane_active}'],
                                  capture_output=True).stdout.strip() == b'1'
    chosen, data = None, b''
    try:
        while True:
            if not select.select([0], [], [], .15)[0]:
                if os.get_terminal_size() != (w, h) or (still_valid and not still_valid()):
                    return None
                continue
            data += os.read(0, 1024)
            while data[:3] in (b'\033[A', b'\033[B', b'\033OA', b'\033OB'):
                selected = (selected + (1 if data[2] == ord('B') else -1)) % len(choices)
                draw(selected)
                data = data[3:]
            if not data:
                continue
            if data in (b'\r', b'\n'):
                return choices[selected][2]
            if data.startswith(b'\033[<'):
                match = re.match(rb'\033\[<(\d+);(\d+);(\d+)([Mm])', data)
                if not match:
                    if len(data) > 64:
                        return None
                    continue
                if match[1] != b'0' or match[4] != b'M':
                    data = data[match.end():]       # releases and other buttons
                    if data:
                        continue
                    continue
                index = int(match[3]) - top - 2
                chosen = choices[index][2] if 0 <= index < len(choices) else None
            else:
                chosen = next((v for k, _, v, _ in choices if data.lower() == k.encode()), None)
            return chosen
    finally:
        screen.draw(original)


def tmux_dropdown(client, title, entries, x, y):
    """Native tmux dropdown with the shared look.  entries: (label, key, command, flags)
    with flags in '', 'check', 'danger', 'dim', 'sub'; None is a separator.  The menu
    is clamped inside the client and flips above the pointer when it would overflow."""
    args, width = [], len(title) + 2
    for entry in entries:
        if entry is None:
            args.append('')
            continue
        label, key, command, flags = entry
        text = ('\u2713 ' if 'check' in flags else '  ') + label + (' \u203a' if 'sub' in flags else '')
        if 'dim' in flags:
            text = '-' + text
        elif 'danger' in flags:
            text = '#[fg=red]' + text
        width = max(width, len(label) + 6)
        args += [text, key, command or '']
    height = len(entries) + 2
    try:
        cw, ch = (int(v) for v in subprocess.check_output(
            ['tmux', 'display', '-p', '-c', client, '#{client_width} #{client_height}'],
            text=True).split())
        x = max(0, min(x, cw - width - 2))
        if y + height > ch:
            y = max(0, y - height - 1)
        y = max(0, min(y, ch - height))
    except (subprocess.CalledProcessError, ValueError):
        x, y = max(0, x), max(0, y)
    subprocess.run(['tmux', 'display-menu', '-M', '-c', client, '-x', str(x), '-y', str(y),
                    '-b', 'rounded', '-T', f' {title} ', '--', *args], check=True)
