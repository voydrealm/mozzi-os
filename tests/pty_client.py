"""Attach a real tmux client on a pty, render its output to a text grid, send mouse clicks."""
import os, pty, re, select, struct, fcntl, termios, time, subprocess

class Client:
    def __init__(self, sb, cols, rows):
        self.sb, self.cols, self.rows = sb, cols, rows
        self.grid = [[' '] * cols for _ in range(rows)]
        self.cx = self.cy = 0; self.last = ' '
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            env = dict(sb.env, TERM='xterm-256color'); env.pop('TMUX', None)
            os.execvpe('tmux', ['tmux', '-L', sb.sock, '-f', '/dev/null', 'attach', '-t', 'work'], env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))
        self.pending = ''
        self.pump(1.0)

    def pump(self, seconds=0.6):
        end = time.time() + seconds
        while time.time() < end:
            r, _, _ = select.select([self.fd], [], [], 0.1)
            if r:
                try: data = os.read(self.fd, 65536)
                except OSError: return
                self.feed(data.decode('utf-8', 'replace'))

    def feed(self, text):
        text = self.pending + text; self.pending = ''
        i = 0
        while i < len(text):
            ch = text[i]
            if ch == '\x1b':
                m = re.compile(r'\x1b\[([0-9;?<>=]*)([ -/]*)([@-~])').match(text, i)
                if m:
                    p, final = m.group(1), m.group(3)
                    if final in 'Hf':
                        a = (p.split(';') + ['1', '1'])[:2]
                        self.cy = int(a[0] or 1) - 1; self.cx = int(a[1] or 1) - 1
                    elif final == 'K':
                        for x in range(self.cx, self.cols): self.grid[self.cy][x] = ' '
                    elif final == 'J':
                        self.grid = [[' '] * self.cols for _ in range(self.rows)]
                    elif final == 'C': self.cx += int(p or 1)
                    elif final == 'b':
                        for _ in range(int(p or 1)):
                            if self.cx < self.cols: self.grid[self.cy][self.cx] = self.last
                            self.cx += 1
                    elif final == 'd': self.cy = int(p or 1) - 1
                    elif final == 'G': self.cx = int(p or 1) - 1
                    elif final == 'A': self.cy = max(0, self.cy - int(p or 1))
                    elif final == 'B': self.cy = min(self.rows - 1, self.cy + int(p or 1))
                    elif final == 'X':
                        for x in range(self.cx, min(self.cols, self.cx + int(p or 1))): self.grid[self.cy][x] = ' '
                    i = m.end(); continue
                m = re.compile(r'\x1b[\]P][^\x07\x1b]*(\x07|\x1b\\)').match(text, i)
                if m: i = m.end(); continue
                if i + 1 < len(text) and text[i + 1] in '()': i += 3; continue
                if i + 1 >= len(text): self.pending = text[i:]; return
                i += 2; continue
            if ch == '\r': self.cx = 0
            elif ch == '\n': self.cy = min(self.rows - 1, self.cy + 1)
            elif ch >= ' ':
                if 0 <= self.cy < self.rows and 0 <= self.cx < self.cols:
                    self.grid[self.cy][self.cx] = ch; self.last = ch
                self.cx += 2 if ch in '＋' else 1
            i += 1

    def text(self, y):
        return ''.join(self.grid[y])

    def find(self, needle):
        for y in range(self.rows):
            x = self.text(y).find(needle)
            if x >= 0: return x, y
        return None

    def click(self, x, y):
        """x, y are 0-based screen cells."""
        for kind in ('M', 'm'):
            os.write(self.fd, f'\x1b[<0;{x + 1};{y + 1}{kind}'.encode())
            time.sleep(0.05)
        self.pump(0.8)

    def key(self, data):
        os.write(self.fd, data.encode()); self.pump(0.5)

    def close(self):
        try: os.close(self.fd)
        except OSError: pass
        try: os.kill(self.pid, 9); os.waitpid(self.pid, 0)
        except OSError: pass
