# -*- coding: utf-8 -*-
"""_cmp.py <log1> <log2> ... —— 对比各局在 x=-150/-100/0/50/100/150/200/250/300 处的 y / yaw / clr。"""
import io, sys
XS = [-150, -100, -50, 0, 50, 100, 150, 200, 250, 300, 350]
def sample(f):
    d = {}
    with io.open(f, encoding='utf-8', errors='replace') as fh:
        h = fh.readline().strip().split(',')
        I = {k: h.index(k) for k in ['x','y','yaw_deg','body_clear','mode']}
        rows = []
        for line in fh:
            p = line.rstrip('\n').split(',')
            if len(p) < len(h): continue
            try:
                rows.append((float(p[I['x']]), float(p[I['y']]), float(p[I['yaw_deg']]),
                             float(p[I['body_clear']]), p[I['mode']]))
            except Exception: pass
    for xt in XS:
        # 找 x 最接近 xt 的那帧
        best = min(rows, key=lambda r: abs(r[0]-xt))
        d[xt] = best if abs(best[0]-xt) <= 8 else None
    return d
for f in sys.argv[1:]:
    name = f.split('20261002_')[-1].replace('.csv','')
    d = sample(f)
    print('== %s ==' % name)
    print('  x:   ' + ' '.join('%7d' % x for x in XS))
    print('  y:   ' + ' '.join('%7.1f' % (d[x][1] if d[x] else float('nan')) for x in XS))
    print('  yaw: ' + ' '.join('%7.1f' % (d[x][2] if d[x] else float('nan')) for x in XS))
    print('  clr: ' + ' '.join('%7.1f' % (d[x][3] if d[x] else float('nan')) for x in XS))
