# -*- coding: utf-8 -*-
import subprocess, sys
def run(args):
    r = subprocess.run(args, capture_output=True, text=True, encoding='gbk', errors='replace')
    return (r.stdout or '') + (r.stderr or '')
out = run(['tasklist', '/FO', 'CSV', '/NH'])
lines = [l for l in out.splitlines() if l.strip()]
print('total procs:', len(lines))
hits = [l for l in lines if ('python' in l.lower() or 'Fish427' in l or 'fish' in l.lower())]
print('hits:', len(hits))
for l in hits:
    print(l[:200])
