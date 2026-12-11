# -*- coding: utf-8 -*-
"""_dive.py —— 各局俯冲深度：x=-350/-300/-250/-200 处 y 及门区最低 y。"""
import io, os, glob, statistics as st
RUNS = r'C:/Users/Administrator/Desktop/最优/runs'
XS = [-400, -350, -300, -250, -200]
res = []
for f in sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv'))):
    ts = os.path.basename(f).replace('fish_run_log_','').replace('.csv','')
    if ts[9:15] < '224000':   # 只看 lg70 之前(基线)剩余的
        try:
            with io.open(f, encoding='utf-8', errors='replace') as fh:
                h = fh.readline().strip().split(',')
                I = {k: h.index(k) for k in ['x','y','yaw_deg','speed']}
                rows = []
                for line in fh:
                    p = line.rstrip('\n').split(',')
                    if len(p) < len(h): continue
                    try: rows.append((float(p[I['x']]), float(p[I['y']]), float(p[I['yaw_deg']]), float(p[I['speed']])))
                    except Exception: pass
            got = {}
            for xt in XS:
                b = min(rows, key=lambda r: abs(r[0]-xt))
                got[xt] = b if abs(b[0]-xt) <= 12 else None
            # 门区最低 y (x in -200..200)
            gz = [r[1] for r in rows if -200 <= r[0] <= 200]
            res.append((ts, got, min(gz) if gz else 0.0))
        except Exception as e:
            print('ERR', ts, e)
print('n=%d' % len(res))
print('%-16s %s %s' % ('ts', ' '.join('%7d'%x for x in XS), '  门区minY'))
for ts, got, gz in res:
    print('%-16s %s %8.1f' % (ts, ' '.join('%7.1f'%(got[x][1] if got[x] else float('nan')) for x in XS), gz))
ys = [min(r[1][x][1] for x in XS if r[1][x]) for r in res]
print('俯冲最低 y: 中位 %.1f 最差 %.1f' % (st.median(ys), min(ys)))
