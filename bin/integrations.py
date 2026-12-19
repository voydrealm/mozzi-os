"""Read-only adapters for optional Mozzi panels."""
from datetime import datetime, timedelta, timezone
import json
import shutil
import subprocess

from activity import HOME, CODEX, rows, usage
from projects import root_folder


def read(*args):
    return subprocess.check_output(args, timeout=4, stdin=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, text=True, errors='replace')


def git_status(window):
    if not shutil.which('git'):
        return ['Git is not installed']
    folder = root_folder(window)
    try:
        raw = read('git', '--no-optional-locks', '-C', folder, '-c', 'core.fsmonitor=false',
                   'status', '--porcelain=v2', '--branch', '-z', '--ignore-submodules=all')
    except subprocess.CalledProcessError:
        return ['No readable repository', 'in the Main tab']
    branch, upstream, delta = '', '', ''
    staged = changed = untracked = conflicts = 0
    files = []
    records = iter(raw.split('\0'))
    for item in records:
        if item.startswith('# branch.head '):
            branch = item[14:]
        elif item.startswith('# branch.upstream '):
            upstream = item[18:]
        elif item.startswith('# branch.ab '):
            delta = item[12:]
        elif item.startswith('? '):
            untracked += 1
            files.append(item)
        elif item.startswith(('1 ', '2 ', 'u ')):
            code = item[2:4]
            if item.startswith('u '):
                conflicts += 1
                path = item.split(' ',10)[-1]
            else:
                staged += code[0] != '.'
                changed += code[1] != '.'
                path = item.split(' ', 9 if item.startswith('2 ') else 8)[-1]
            if item.startswith('2 '):
                next(records, None)
            files.append(code+' '+path)
    lines = ['⑂ '+branch]
    if upstream:
        lines.append(delta+'  '+upstream)
    if not files:
        return lines+['Working tree clean']
    if conflicts:
        lines.append(f'{conflicts} conflicts')
    return lines+[f'{staged} staged · {changed} changed',f'{untracked} untracked']+files


def visible(peer, now):
    if 'tag:ingress' in (peer.get('Tags') or []):
        return False
    seen = peer.get('LastSeen') or ''
    if peer.get('Online') or not seen or seen.startswith('0001-'):
        return True
    return now - datetime.fromisoformat(seen.replace('Z', '+00:00')) <= timedelta(days=30)


def tailscale_status():
    if not shutil.which('tailscale'):
        return ['Tailscale not installed']
    try:
        status = json.loads(read('tailscale','status','--json'))
    except subprocess.CalledProcessError:
        return ['Tailscale unavailable']
    state = status.get('BackendState', 'Unknown')
    if state != 'Running':
        return ['Status · '+state]
    local = status.get('Self') or {}
    now = datetime.now(timezone.utc)
    peers = [peer for peer in (status.get('Peer') or {}).values() if visible(peer, now)]
    peers.sort(key=lambda p: (not p.get('Online'), p.get('HostName','').lower()))
    lines = [f"{sum(bool(p.get('Online')) for p in peers)}/{len(peers)} peers online"]
    dns = local.get('DNSName','').rstrip('.')
    try:
        config = json.loads(read('tailscale','serve','status','--json')) or {}
        for endpoint, web in (config.get('Web') or {}).items():
            host, _, port = endpoint.rpartition(':')
            if host == dns:
                mode = 'Funnel' if (config.get('AllowFunnel') or {}).get(endpoint) else 'Serve'
                for path in web.get('Handlers', {}):
                    lines.append(f'{mode} :{port}{path}')
    except (subprocess.SubprocessError, ValueError):
        lines.append('Serve status unavailable')
    for peer in peers:
        name = peer.get('HostName') or peer.get('DNSName','').split('.')[0]
        lines.append(('● ' if peer.get('Online') else '○ ')+name)
    return lines


def model_status(tool):
    limits, context, age = usage(tool)
    lines = [limits, context, 'Last sample · '+age]
    if tool == 'claude':
        path = HOME/'.cache/claude-statusline.json'
        if not path.is_file():
            return lines+['Waiting for status line']
        data = json.loads(path.read_text())
        model = (data.get('model') or {}).get('display_name')
        if model:
            lines.append(model)
        cost = (data.get('cost') or {}).get('total_cost_usd')
        if isinstance(cost,(int,float)):
            lines.append(f'Session · ${cost:.2f}')
        source = data.get('context_window') or {}
        counts = [source.get('total_'+key+'_tokens') for key in ('input','output')]
    else:
        paths = sorted((CODEX/'sessions').glob('**/*.jsonl'),key=lambda p:p.stat().st_mtime,reverse=True)
        for path in paths[:10]:
            event = next((row['payload'] for row in rows(path,b'"token_count"')
                          if (row.get('payload') or {}).get('type') == 'token_count'), None)
            if not event:
                continue
            source = (event.get('info') or {}).get('total_token_usage') or {}
            counts = [source.get(key+'_tokens') for key in ('input','output')]
            break
        else:
            return lines+['Waiting for session data']
    for name, n in zip(('Input', 'Output'), counts):
        if isinstance(n, int):
            lines.append(f'{name} · {n:,} tokens')
    return lines


def content(role, window):
    if role == 'git':
        return git_status(window)
    if role == 'tailscale':
        return tailscale_status()
    return model_status(role)
