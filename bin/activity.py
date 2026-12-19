"""Read local CLI metadata without invoking either CLI or contacting a service."""
import json
import os
from pathlib import Path
import time

HOME = Path.home()
CODEX = Path(os.environ.get('CODEX_HOME', HOME/'.codex'))


def tail(path, size=1024*1024):
    with path.open('rb') as stream:
        stream.seek(max(0, os.fstat(stream.fileno()).st_size-size))
        yield from reversed(stream.read().splitlines())


def rows(path, key):
    for line in tail(path):
        if key in line:
            try:
                row = json.loads(line)
                if isinstance(row, dict):
                    yield row
            except (ValueError, UnicodeError):
                continue


def codex_usage():
    sessions = CODEX/'sessions'
    paths = sorted(sessions.glob('**/*.jsonl'),key=lambda p:p.stat().st_mtime,reverse=True)
    for path in paths[:10]:
        for row in rows(path,b'"token_count"'):
            data = row.get('payload') or {}
            if data.get('type') != 'token_count':
                continue
            info = data.get('info') or {}
            used = (info.get('last_token_usage') or {}).get('total_tokens')
            cap = info.get('model_context_window')
            limits = data.get('rate_limits') or {}
            if not info and not limits:
                continue
            return (limits.get('primary') or {}).get('used_percent'), \
                   (limits.get('secondary') or {}).get('used_percent'), \
                   100*used/cap if used is not None and cap else None, cap, path.stat().st_mtime


def claude_usage():
    path = HOME/'.cache/claude-statusline.json'
    data = json.loads(path.read_text())
    limits = data.get('rate_limits') or {}
    context = data.get('context_window') or {}
    return ((limits.get('five_hour') or {}).get('used_percentage'),
            (limits.get('seven_day') or {}).get('used_percentage'),
            context.get('used_percentage'), context.get('context_window_size'),
            data.get('_saved_at') or path.stat().st_mtime)


def usage(tool):
    try:
        result = (codex_usage if tool == 'codex' else claude_usage)()
        if result:
            short, week, context, cap, stamp = result
            def pct(n):
                return '—' if n is None else f'{n:.0f}%'
            age = max(0, int(time.time()-stamp))
            age = 'now' if age<60 else f'{age//60}m' if age<3600 else f'{age//3600}h'
            scale = f' / {cap/1000:.0f}k' if cap else ''
            return (f'5h {pct(short)}  7d {pct(week)}',
                    f'Context {pct(context)}{scale}', age)
    except (ValueError, TypeError, AttributeError, OSError, ArithmeticError):
        pass
    return '5h —  7d —', 'Context —', 'no data'
