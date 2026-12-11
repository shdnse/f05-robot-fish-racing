# -*- coding: utf-8 -*-
import subprocess
def run(args):
    r = subprocess.run(args, capture_output=True, text=True, encoding='gbk', errors='replace')
    return (r.stdout or ''), (r.stderr or '')

so, se = run(['wmic', 'process', 'where', "name='python.exe'", 'get', 'ProcessId,CommandLine', '/format:list'])
print('--- python cmdlines (wmic) ---')
print('stdout len', len(so), 'stderr len', len(se))
print(so[:1500])
if se.strip():
    print('ERR:', se[:300])

so2, se2 = run(['tasklist', '/FI', 'IMAGENAME eq python.exe', '/FO', 'CSV', '/NH'])
print('--- tasklist filter ---')
print(so2[:500])
if se2.strip():
    print('ERR2:', se2[:300])
