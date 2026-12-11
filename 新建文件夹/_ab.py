# -*- coding: utf-8 -*-
"""_ab.py <sinceHHMMSS> [untilHHMMSS] [label] —— 单批画像（时间/间隙/过门yaw/失速代理）。"""
import io, os, sys, glob, statistics as st
RUNS = r'C:\Users\Administrator\Desktop\最优\runs'
since = sys.argv[1] if len(sys.argv) > 1 else '000000'
until = sys.argv[2] if len(sys.argv) > 2 else '999999'
label = sys.argv[3] if len(sys.argv) > 3 else 'batch'
rows = []
for f in sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv'))):
    ts = os.path.basename(f).replace('fish_run_log_', '').replace('.csv', '')
    hh = ts[9:15] if len(ts) >= 15 else ''
    if not (since <= hh <= until):
        continue
    try:
        with io.open(f, encoding='utf-8', errors='replace') as fh:
            h = fh.readline().strip().split(',')
            I = {k: h.index(k) for k in
                 ['t_run', 'x', 'y', 'z', 'yaw_deg', 'speed', 'body_clear', 'mode']}
            tend = 0.0; clr = 9e9; neg = 0; yawmax = 0.0; spmin = 9e9
            zmin = 9e9; zmax = -9e9; spmin_x = None
            for line in fh:
                p = line.rstrip('\n').split(',')
                if len(p) < len(h):
                    continue
                try:
                    t = float(p[I['t_run']]); x = float(p[I['x']]); y = float(p[I['y']])
                    z = float(p[I['z']]); yaw = float(p[I['yaw_deg']])
                    sp = float(p[I['speed']]); bc = float(p[I['body_clear']])
                except Exception:
                    continue
                tend = t
                if z < zmin: zmin = z
                if z > zmax: zmax = z
                if bc < clr: clr = bc
                if bc < 0: neg += 1
                if -100.0 <= x <= 340.0 and abs(yaw) > yawmax: yawmax = abs(yaw)
                if 50.0 <= x <= 250.0 and sp < spmin:
                    spmin = sp; spmin_x = x
        rows.append((hh, tend, clr, neg, yawmax, spmin, zmax - zmin, spmin_x))
    except Exception as e:
        print('ERR', hh, e)
n = len(rows)
if not n:
    print('无匹配局(%s~%s)' % (since, until)); sys.exit(0)
clr = [r[2] for r in rows]; Ts = [r[1] for r in rows]
yaws = [r[4] for r in rows]; sps = [r[5] for r in rows]
print('=== %s : %d 局 (%s~%s) ===' % (label, n, since, until))
print('  T     : 最好 %.2f  中位 %.2f  最差 %.2f   <15: %d/%d(%.0f%%)' % (
    min(Ts), st.median(Ts), max(Ts),
    sum(1 for x in Ts if x < 15), n, 100*sum(1 for x in Ts if x < 15)/n))
print('  最小间隙: 中位 %.1f  p10 %.1f  最差 %.1f   <5mm: %d(%.0f%%)  碰撞:%d(%.1f%%)'
      % (st.median(clr), sorted(clr)[max(0, int(0.1*n))], min(clr),
         sum(1 for c in clr if c < 5), 100*sum(1 for c in clr if c < 5)/n,
         sum(1 for c in clr if c < 0), 100*sum(1 for c in clr if c < 0)/n))
print('  过门max|yaw|: 中位 %.1f  p90 %.1f  最差 %.1f' % (
    st.median(yaws), sorted(yaws)[min(n-1, int(0.9*n))], max(yaws)))
print('  x50-250最低速: 中位 %.0f  p10 %.0f  最差 %.0f' % (
    st.median(sps), sorted(sps)[max(0, int(0.1*n))], min(sps)))
print('  z漂移>25mm: %d(%.0f%%)' % (sum(1 for r in rows if r[6] > 25),
                                    100*sum(1 for r in rows if r[6] > 25)/n))
# 逐局（只看可疑局）
sus = [r for r in rows if r[2] < 8 or r[4] > 12 or r[5] < 220]
if sus:
    print('  --- 可疑局 ---')
    for hh, tend, c, ng, ym, sp, zr, sx in sus:
        print('    %s T=%.2f clr=%.1f neg=%d yawmx=%.1f spmin=%.0f@x%.0f zr=%.0f'
              % (hh, tend, c, ng, ym, sp, sx if sx else 0, zr))
