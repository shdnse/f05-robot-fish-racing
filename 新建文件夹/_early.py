# -*- coding: utf-8 -*-
"""_early.py <runs_dir> <since_HHMMSS> —— 对 since 之后的 run log 直接算稳定性（不依赖批日志缓冲）。
输出每局：t_end / 最小 body_clear / 负帧 / z 范围 / at_finish / 末 x。
"""
import io, os, sys, glob, statistics as st

RUNS = sys.argv[1] if len(sys.argv) > 1 else r'C:\Users\Administrator\Desktop\最优\runs'
SINCE = sys.argv[2] if len(sys.argv) > 2 else '222300'  # 只看晚于此的局

# 列索引（据 header）
# frame,t_run,wall,x,y,z,yaw_deg,pitch_deg,roll_deg,...,body_clear,clr_min,lap1,lap3,gate_pass,at_finish
def idxcols(h):
    c = h.strip().split(',')
    return c

rows = []
files = sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv')))
for f in files:
    base = os.path.basename(f)
    ts = base.replace('fish_run_log_', '').replace('.csv', '')
    hhmmss = ts[9:15] if len(ts) >= 15 else ''  # 20261002_223201 -> 223201
    if hhmmss < SINCE:
        continue
    try:
        with io.open(f, encoding='utf-8', errors='replace') as fh:
            head = fh.readline()
            cols = idxcols(head)
            i_t = cols.index('t_run'); i_z = cols.index('z')
            i_x = cols.index('x'); i_bc = cols.index('body_clear')
            i_af = cols.index('at_finish')
            t_end = 0.0; zmin = 9e9; zmax = -9e9; bcmin = 9e9; neg = 0; af = 0; xend = 0.0
            for line in fh:
                p = line.rstrip('\n').split(',')
                if len(p) <= i_af:
                    continue
                try:
                    t = float(p[i_t]); z = float(p[i_z]); x = float(p[i_x])
                    bc = float(p[i_bc]); a = int(float(p[i_af]))
                except Exception:
                    continue
                t_end = t
                if z < zmin: zmin = z
                if z > zmax: zmax = z
                if bc < bcmin: bcmin = bc
                if bc < 0: neg += 1
                if a > af: af = a
                xend = x
        rows.append((base, t_end, bcmin, neg, zmin, zmax, af, xend))
    except Exception as e:
        print('ERR', base, e)

if not rows:
    print('无匹配局（since=%s）' % SINCE); sys.exit(0)

print('扫到 %d 局（since %s）' % (len(rows), SINCE))
print('%-30s %7s %8s %5s %10s %6s %8s' % ('log', 't_end', 'minClr', 'neg', 'zRange', 'fin', 'x_end'))
coll = 0
for b, t, cl, ng, z0, z1, af, xe in rows:
    flag = ''
    if ng > 0: flag = '  <== 擦碰'; coll += 1
    if (z1 - z0) > 25: flag += ' [z漂]'
    print('%-30s %7.2f %8.1f %5d %10s %6d %8.1f%s' %
          (b[-19:], t, cl, ng, '%d~%d' % (z0, z1), af, xe, flag))

n = len(rows)
Ts = [r[1] for r in rows]
print('---')
print('擦碰局 %d/%d = %.1f%%' % (coll, n, 100.0 * coll / n))
print('t_end: 最好 %.2f 中位 %.2f 最差 %.2f' % (min(Ts), st.median(Ts), max(Ts)))
print('最小间隙: 中位 %.1f 最差 %.1f' % (st.median([r[2] for r in rows]), min(r[2] for r in rows)))
