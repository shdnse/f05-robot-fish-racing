# -*- coding: utf-8 -*-
"""_score_report.py —— 读官方成绩表，统计我方脚本(test-code)的成绩分布。"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, HERE)
import autorun2 as A

OUT = os.path.join(HERE, 'auto', '_scores_out.txt')
o = []
w = o.append

p = A.score_path()
w('score table: %s' % p)

rows = []
for ln in io.open(p, encoding='utf-8-sig', errors='replace'):
    ln = ln.strip().lstrip('\ufeff')
    if not ln:
        continue
    parts = [x.strip() for x in ln.split(',')]
    if len(parts) >= 4:
        rows.append(parts)
w('total rows: %d' % len(rows))


def sec(t):
    try:
        m, s = t.split(':')
        return int(m) * 60 + float(s)
    except Exception:
        return None


ours = [r for r in rows if r[0] == 'test-code']
w('rows with name "test-code": %d' % len(ours))
vals = sorted((sec(r[1]), r) for r in ours if sec(r[1]) is not None)

w('')
w('--- best 15 official times (test-code) ---')
for v, r in vals[:15]:
    w('  %6.2fs   %s  %s %s' % (v, r[0], r[2], r[3]))

w('')
w('--- count by bucket ---')
buckets = [(0, 16), (16, 16.5), (16.5, 17), (17, 18), (18, 20), (20, 9999)]
for lo, hi in buckets:
    n = sum(1 for v, _ in vals if lo <= v < hi)
    w('  [%g, %g): %d' % (lo, hi, n))

w('')
w('--- last 25 recorded rows (any script) ---')
for r in rows[-25:]:
    w('  %-10s %-9s %s %s' % (r[0], r[1], r[2], r[3]))

w('')
w('--- per-script stats ---')
cnt = {}
for r in rows:
    cnt.setdefault(r[0], []).append(r)
w('| 脚本 | 跑次 | 最好 | 中位 | <16s 占比 |')
w('|---|---|---|---|---|')
for name, rs in sorted(cnt.items(), key=lambda kv: -len(kv[1])):
    vs = sorted(sec(r[1]) for r in rs if sec(r[1]) is not None)
    if not vs:
        continue
    med = vs[len(vs) // 2]
    frac = 100.0 * sum(1 for v in vs if v < 16) / len(vs)
    w('| %s | %d | %.2f | %.2f | %.1f%% |' % (name, len(vs), vs[0], med, frac))

io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
print('ok')
