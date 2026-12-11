# -*- coding: utf-8 -*-
"""_gatetrk.py —— 每局取"过门前 x≈-120 处的横向位置 y"与"门区最小间隙"，看因果。

用法: python _gatetrk.py [glob]
"""
import csv
import glob
import io
import os
import statistics as st
import sys


def one(p):
    try:
        rows = list(csv.DictReader(io.open(p, encoding='utf-8-sig', errors='replace')))
    except Exception:
        return None
    if not rows:
        return None

    def f(r, k, d=float('nan')):
        try:
            return float(r[k])
        except (KeyError, TypeError, ValueError):
            return d

    t0 = f(rows[0], 't_run')
    tend = f(rows[-1], 't_run') - t0
    y_at_m120 = None
    yaw_at_m120 = None
    for r in rows:
        x = f(r, 'x')
        if x >= -120.0:
            y_at_m120 = f(r, 'y')
            yaw_at_m120 = f(r, 'yaw_deg')
            break
    clrs = [f(r, 'body_clear') for r in rows if -130.0 <= f(r, 'x') <= 130.0]
    clrs = [c for c in clrs if c == c]
    return dict(f=os.path.basename(p), t=tend, y120=y_at_m120, yaw120=yaw_at_m120,
                gclr=min(clrs) if clrs else float('nan'))


def main():
    pats = sys.argv[1:] or ['auto/log_lk170*.csv']
    ps = []
    for pat in pats:
        ps.extend(sorted(glob.glob(pat)))
    ps = [p for p in ps if os.path.getsize(p) > 1000]
    rs = [r for r in (one(p) for p in ps) if r and r['y120'] is not None]
    rs.sort(key=lambda r: r['gclr'])
    print('样本 %d 局（按门区最小间隙升序）' % len(rs))
    print('  %-26s %6s %8s %8s %9s' % ('文件', '用时', 'y@-120', 'yaw@-120', '门区minClr'))
    for r in rs[:12]:
        print('  %-26s %6.2f %8.1f %8.1f %9.1f' % (r['f'], r['t'], r['y120'], r['yaw120'], r['gclr']))
    print('  ...')
    for r in rs[-4:]:
        print('  %-26s %6.2f %8.1f %8.1f %9.1f' % (r['f'], r['t'], r['y120'], r['yaw120'], r['gclr']))

    bad = [r for r in rs if r['gclr'] < 2.0]
    ok = [r for r in rs if r['gclr'] >= 2.0]
    print('\n擦柱/贴柱局(minClr<2) %d 局：' % len(bad))
    for r in bad:
        print('  %-26s t%6.2f  y@-120 %6.1f  yaw@-120 %6.1f  minClr %6.1f' % (
            r['f'], r['t'], r['y120'], r['yaw120'], r['gclr']))
    for nm, g in (('擦柱组(y<2)', bad), ('干净组', ok)):
        ys = sorted(r['y120'] for r in g)
        if ys:
            print('  %-12s n=%d  y@-120 中位 %.1f  范围 %.1f~%.1f' % (nm, len(ys), st.median(ys), ys[0], ys[-1]))


main()
