# -*- coding: utf-8 -*-
"""_corr.py —— 相关性：x=-350 处 y(俯冲深度) vs 最小间隙/失稳。"""
import io, os, glob
RUNS = r'C:/Users/Administrator/Desktop/最优/runs'
res = []
for f in sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv'))):
    ts = os.path.basename(f).replace('fish_run_log_','').replace('.csv','')
    try:
        with io.open(f, encoding='utf-8', errors='replace') as fh:
            h = fh.readline().strip().split(',')
            I = {k: h.index(k) for k in ['x','y','speed','body_clear']}
            rows = []
            for line in fh:
                p = line.rstrip('\n').split(',')
                if len(p) < len(h): continue
                try: rows.append((float(p[I['x']]), float(p[I['y']]), float(p[I['speed']]), float(p[I['body_clear']])))
                except Exception: pass
        b = min(rows, key=lambda r: abs(r[0]+350))
        y350 = b[1] if abs(b[0]+350) <= 15 else None
        clr = min(r[3] for r in rows)
        spmin = min(r[2] for r in rows if 50 <= r[0] <= 250)
        if y350 is not None:
            res.append((ts, y350, clr, spmin))
    except Exception: pass
res.sort(key=lambda r: r[1])
print('%-16s %8s %8s %8s' % ('ts','y@-350','minClr','spmin'))
for ts, y, c, s in res:
    flag = ' <<<' if c < 0 else (' <<' if c < 8 else '')
    print('%-16s %8.1f %8.1f %8.0f%s' % (ts, y, c, s, flag))
# 分桶
lo = [r for r in res if r[1] <= -8]   # 深俯冲
hi = [r for r in res if r[1] > -8]    # 浅/不俯冲
import statistics as st
print('---')
print('深俯冲(y@-350<=-8) n=%d  clr中位 %.1f  最差 %.1f  <8mm %d' % (
    len(lo), st.median([r[2] for r in lo]), min(r[2] for r in lo), sum(1 for r in lo if r[2]<8)))
print('浅俯冲(y@-350> -8) n=%d  clr中位 %.1f  最差 %.1f  <8mm %d' % (
    len(hi), st.median([r[2] for r in hi]), min(r[2] for r in hi), sum(1 for r in hi if r[2]<8)))
