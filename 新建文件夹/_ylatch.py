# -*- coding: utf-8 -*-
"""y_latch 判据跨批次验证：扫描所有 runs 档案，按 y_latch 分层对比 T/clr"""
import csv, glob, os

def g(r, k, d=0.0):
    try:
        return float(r[k])
    except Exception:
        return d

def y_latch_of(rows):
    for r in rows:
        if abs(g(r, 'tgt_y')) > 0.01 and r['mode'] == 'gate':
            return g(r, 'tgt_y')
    return None

dirs = ['runs', 'Scripts/project1/runs', 'auto/archive_oct5']
files = []
for d in dirs:
    files += glob.glob(d + '/fish_run_log_*.csv')
files = sorted(set(files))

recs = []
for f in files:
    try:
        rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
    except Exception:
        continue
    if len(rows) < 100:
        continue
    T = g(rows[-1], 't_run')
    if T < 10:
        continue
    yl = y_latch_of(rows)
    if yl is None:
        continue
    clr = min(g(r, 'body_clear', 999) for r in rows)
    clr_out = min(g(r, 'body_clear', 999) for r in rows if 0 <= g(r, 'x') <= 400)
    y_pk = max(g(r, 'y') for r in rows if -420 <= g(r, 'x') <= 400)
    mt = os.path.getmtime(f)
    recs.append(dict(f=os.path.basename(f), T=T, yl=yl, clr=clr, clro=clr_out, ypk=y_pk, mt=mt))

print('total usable runs:', len(recs))
print()
# 按 y_latch 分层
import time
buckets = [(0, 14), (14, 18), (18, 22), (22, 26), (26, 40)]
print('%-12s %5s %8s %8s %8s %8s' % ('y_latch带', 'n', 'medT', 'minT', 'med clr_out', 'min clr_out'))
print('-' * 60)
for lo, hi in buckets:
    sel = [r for r in recs if lo <= r['yl'] < hi]
    if not sel:
        print('%-12s %5d  --' % ('[%d,%d)' % (lo, hi), 0))
        continue
    Ts = sorted(r['T'] for r in sel)
    cs = sorted(r['clro'] for r in sel)
    print('%-12s %5d %8.2f %8.2f %8.1f %8.1f' % (
        '[%d,%d)' % (lo, hi), len(sel), Ts[len(Ts) // 2], Ts[0], cs[len(cs) // 2], cs[0]))

print()
print('=== 失败局（clr_out<0 或 T>15）逐个列出 ===')
bad = [r for r in recs if r['clro'] < 0 or r['T'] > 15.0]
bad.sort(key=lambda r: r['yl'])
print('%-28s %6s %7s %8s %7s %s' % ('file', 'T', 'y_latch', 'clr_out', 'y_pk', 'mtime'))
for r in bad:
    print('%-28s %6.2f %7.1f %8.1f %7.0f %s' % (
        r['f'][-26:], r['T'], r['yl'], r['clro'], r['ypk'],
        time.strftime('%m-%d %H:%M', time.localtime(r['mt']))))

print()
srt = sorted(recs, key=lambda r: r['yl'])
print('=== 全部按 y_latch 升序（看分离是否干净）===')
print('%-28s %6s %7s %8s' % ('file', 'T', 'y_latch', 'clr_out'))
for r in srt:
    mark = ' ***' if (r['clro'] < 0 or r['T'] > 15.0) else ''
    print('%-28s %6.2f %7.1f %8.1f%s' % (r['f'][-26:], r['T'], r['yl'], r['clro'], mark))
