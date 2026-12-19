"""Populate a disposable home with simulated CLI data for UI tests."""
import json
from pathlib import Path
import sqlite3
import sys
import time

root = Path(sys.argv[1])
(root / '.cache').mkdir(exist_ok=True)
(root / '.cache/claude-statusline.json').write_text(json.dumps({
    'rate_limits': {'five_hour': {'used_percentage': 19}, 'seven_day': {'used_percentage': 36}},
    'context_window': {'used_percentage': 26, 'context_window_size': 200000}
}))
projects = root / '.claude/projects/demo'
projects.mkdir(parents=True)
sid = '00000000-0000-0000-0000-000000000001'
(projects / (sid+'.jsonl')).touch()
(root / '.claude/history.jsonl').write_text(json.dumps({
    'sessionId':sid, 'display':'Review API tests', 'project':str(root)
}))
folder = root / '.codex/sessions'
folder.mkdir(parents=True)
session = folder/'sample.jsonl'
session.write_text(json.dumps({'payload':{
    'type':'token_count', 'rate_limits':{'primary':{'used_percent':12},'secondary':{'used_percent':28}},
    'info':{'last_token_usage':{'total_tokens':68000},'model_context_window':272000}
}}))
with sqlite3.connect(folder.parent/'state_5.sqlite') as db:
    db.execute('create table threads (id,updated_at,title,cwd,rollout_path,archived,source)')
    db.execute('insert into threads values (?,?,?,?,?,0,"cli")',
               (sid[:-1]+'2',int(time.time())-360,'Polish navigation',str(root),str(session)))
