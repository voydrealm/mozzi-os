"""Read local CLI metadata without invoking either CLI or contacting a service."""
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from contextlib import closing

HOME = Path.home()
CODEX = Path(os.environ.get('CODEX_HOME', HOME/'.codex'))
CLAUDE = Path(os.environ.get('CLAUDE_CONFIG_DIR', HOME/'.claude'))
ID = re.compile(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}')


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


def recent():
    # Same two indexes as the Pi sidebar. Never write to a CLI database.
    chats = {}
    try:
        db = CODEX/'state_5.sqlite'
        with closing(sqlite3.connect(db.absolute().as_uri()+'?mode=ro', uri=True, timeout=.15)) as con:
            fields = {row[1] for row in con.execute('pragma table_info(threads)')}
            title = "coalesce(nullif(name,''),title)" if 'name' in fields else 'title'
            for sid, stamp, label, cwd, path in con.execute(
                    f"select id,updated_at,{title},cwd,rollout_path from threads "
                    "where archived=0 and source in ('cli','vscode') order by updated_at desc limit 60"):
                if ID.fullmatch(sid or '') and path and Path(path).is_file():
                    chats[sid] = (stamp or 0, 'codex', label or 'Untitled', cwd, sid)
    except (sqlite3.Error, OSError, TypeError):
        pass
    try:
        files = {p.stem:p for p in (CLAUDE/'projects').glob('*/*.jsonl')}
        for row in rows(CLAUDE/'history.jsonl', b'sessionId'):
            sid = row.get('sessionId')
            title = str(row.get('display') or '').strip()
            if isinstance(sid,str) and ID.fullmatch(sid) and sid in files and title and not title.startswith('/'):
                chats[sid] = (files[sid].stat().st_mtime, 'claude', title, row.get('project'), sid)
    except OSError:
        pass
    return sorted(chats.values(), key=lambda item:item[0], reverse=True)[:60]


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
