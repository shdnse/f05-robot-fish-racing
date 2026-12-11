# -*- coding: utf-8 -*-
"""_minloc.py <sinceHHMMSS> [untilHHMMSS] —— 对所有 run log 报最小 body_clear 帧的位置与归属。"""
import io, os, sys, glob, statistics as st
RUNS = r'C:/Users/Administrator/Desktop/最优/runs'
since = sys.argv[1] if len(sys.argv) > 1 else '214400'
until = sys.argv[2] if len(sys.argv) > 2 else '999999'
rows = []
for f in sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv'))):
    ts = os.path.basename(f).replace('fish_run_log_', '').replace('.csv', '')
    hh = ts[9:15] if len(ts) >= 15 else ''
    if not (since <= hh <= until): continue
    try:
        with io.open(f, encoding='utf-8', errors='replace') as fh:
            h = fh.readline().strip().split(',')
            I = {k: h.index(k) for k in ['t_run','x','y','z','yaw_deg','body_clear','mode']}
            best = None; tend = 0.0; zmin = 9e9; zmax = -9e9
            for line in fh:
                p = line.rstrip('\n').split(',')
                if len(p) < len(h): continue
                try:
                    t = float(p[I['t_run']]); x = float(p[I['x']]); y = float(p[I['y']])
                    z = float(p[I['z']]); yaw = float(p[I['yaw_deg']]); bc = float(p[I['body_clear']])
                except Exception: continue
                tend = t
                if z < zmin: zmin = z
                if z > zmax: zmax = z
                if best is None or bc < best[0]:
                    best = (bc, t, x, y, z, yaw, p[I['mode']])
        rows.append((hh, tend, best, zmin, zmax, (zmax-zmin)))
    except Exception as e:
        print('ERR', hh, e)
def band(x):
    if x < -120: return 'pre-gate'
    if x <= 340: return 'GATE-TRAVERSAL'
    return 'post'
print('%-8s %6s %7s %8s %8s %7s %-9s %-9s %s' % ('hhmmss','t_end','minClr','x','y','yaw','z','band','zrange'))
for hh, tend, b, z0, z1, zr in rows:
    bc, t, x, y, z, yaw, mode = b
    flag = ''
    if bc < 0: flag = '  <<< 碰撞'
    elif bc < 5: flag = '  << 近擦'
    print('%-8s %6.2f %7.1f %8.1f %8.1f %7.1f %5d~%-4d %-9s %s%s' % (hh, tend, bc, x, y, yaw, z0, z1, band(x), zr, flag))
n = len(rows)
clr = [r[2][0] for r in rows]
print('---')
print('局数 %d  最小间隙: 中位 %.1f  p10 %.1f  最差 %.1f' % (n, st.median(clr), sorted(clr)[max(0,int(0.1*n))], min(clr)))
print('碰撞 %d (%.1f%%)  <5mm %d (%.1f%%)  <10mm %d (%.1f%%)' % (
    sum(1 for c in clr if c<0), 100*sum(1 for c in clr if c<0)/n,
    sum(1 for c in clr if c<5), 100*sum(1 for c in clr if c<5)/n,
    sum(1 for c in clr if c<10), 100*sum(1 for c in clr if c<10)/n))
print('z漂移(>25mm) %d (%.1f%%)' % (sum(1 for r in rows if r[5]>25), 100*sum(1 for r in rows if r[5]>25)/n))
