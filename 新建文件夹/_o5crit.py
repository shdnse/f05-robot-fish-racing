# -*- coding: utf-8 -*-
"""新判据验证：门区 y 峰值 / 出门擦碰深度 / z 俯冲 vs T"""
import csv, glob, os

def g(r, k):
    try:
        return float(r[k])
    except Exception:
        return 0.0

files = sorted(glob.glob('runs/fish_run_log_20261005_*.csv'), key=os.path.getmtime)
rows_all = []
print('%-22s %6s %6s %7s %7s %7s %7s %7s %7s %7s' % (
    'file', 'T', 'Tclr', 'y_pk', 'yaw_pk', 'zmin', 'zrng', 'rstd', 'rollpk', 'lap3'))
print('-' * 100)
for f in files:
    rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
    T = g(rows[-1], 't_run')
    Tclr = g(rows[-1], 'body_clear')
    y_pk = max(g(r, 'y') for r in rows if -420 <= g(r, 'x') <= 400)
    yaw_pk = max(abs(g(r, 'yaw_deg')) for r in rows if -420 <= g(r, 'x') <= 400)
    zmin = min(g(r, 'z') for r in rows)
    zmax = max(g(r, 'z') for r in rows)
    rollpk = max(abs(g(r, 'roll_deg')) for r in rows)
    rs = [((g(r, 'x') - 750) ** 2 + g(r, 'y') ** 2) ** 0.5
          for r in rows if r['mode'] == 'orbit' and g(r, 'x') > 300]
    rstd = 0.0
    if len(rs) > 10:
        mu = sum(rs) / len(rs)
        rstd = (sum((v - mu) ** 2 for v in rs) / len(rs)) ** 0.5
    lap3 = g(rows[-1], 'lap3')
    # 出门后擦碰深度：x in [0,400] 的最小 body_clear
    clr_out = min(g(r, 'body_clear') for r in rows if 0 <= g(r, 'x') <= 400)
    mark = ' ***' if T > 15.0 else ''
    print('%-22s %6.2f %6.1f %7.0f %7.1f %7.1f %7.0f %7.1f %7.1f %7.2f%s' % (
        f[-24:], T, clr_out, y_pk, yaw_pk, zmin, zmax - zmin, rstd, rollpk, lap3, mark))

# 相关性检验
print()
print('=== 相关性：出门区(x=0..400)最小间隙 vs T ===')
recs = []
for f in files:
    rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
    T = g(rows[-1], 't_run')
    clr_out = min(g(r, 'body_clear') for r in rows if 0 <= g(r, 'x') <= 400)
    zrng = max(g(r, 'z') for r in rows) - min(g(r, 'z') for r in rows)
    y_pk = max(g(r, 'y') for r in rows if -420 <= g(r, 'x') <= 400)
    recs.append((clr_out, T, zrng, y_pk, f[-24:]))
recs.sort()
for c, T, z, yp, nm in recs:
    print('  clr_out=%7.1f  T=%6.2f  zrng=%6.0f  y_pk=%5.0f  %s' % (c, T, z, yp, nm))
