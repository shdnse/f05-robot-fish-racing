# -*- coding: utf-8 -*-
"""_gatestat.py —— 跨批次统计每局的"过门 |yaw| 峰 / roll 峰 / z 极差 / 用时"，找灾难前兆。

用法: python _gatestat.py auto/log_lk170*.csv
"""
import csv
import glob
import io
import math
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
    gy = [abs(f(r, 'yaw_deg')) for r in rows
          if r.get('mode') == 'gate' and -100.0 <= f(r, 'x') <= 100.0]
    roll_all = [abs(f(r, 'roll_deg')) for r in rows]
    zs = [f(r, 'z') for r in rows]
    # roll 首次越过 5° 的时刻
    t_roll5 = None
    for r in rows:
        if abs(f(r, 'roll_deg')) > 5.0:
            t_roll5 = f(r, 't_run') - t0
            break
    spd_min = min((f(r, 'speed') for r in rows if f(r, 't_run') - t0 > 0.5), default=float('nan'))
    # 最早一次 speed<150 的时刻（失速起点）
    t_stall = None
    for r in rows:
        if f(r, 't_run') - t0 > 1.0 and f(r, 'speed') < 150:
            t_stall = f(r, 't_run') - t0
            break
    return dict(f=os.path.basename(p), t=tend,
                gy=max(gy) if gy else float('nan'),
                roll=max(roll_all), zr=max(zs) - min(zs),
                t_roll5=t_roll5, t_stall=t_stall, smin=spd_min)


def main():
    pats = sys.argv[1:] or ['auto/log_lk170*.csv']
    ps = []
    for pat in pats:
        ps.extend(sorted(glob.glob(pat)))
    ps = [p for p in ps if os.path.getsize(p) > 1000]
    rs = [r for r in (one(p) for p in ps) if r]
    print('样本 %d 局' % len(rs))
    ts = sorted(r['t'] for r in rs)
    print('  用时 最好 %.2f 中位 %.2f 最差 %.2f' % (ts[0], st.median(ts), ts[-1]))
    bad = [r for r in rs if r['t'] > 15.0]
    good = [r for r in rs if r['t'] <= 15.0]
    print('  快局(<=15) %d   慢局(>15) %d' % (len(good), len(bad)))

    def agg(name, key, rows_):
        v = [r[key] for r in rows_ if r[key] == r[key]]
        if not v:
            return
        v.sort()
        print('  %-22s %s  中位 %.1f  p90 %.1f  最大 %.1f' % (
            name, 'n=%d' % len(v), st.median(v), v[int(0.9 * (len(v) - 1))], v[-1]))

    for nm, rows_ in (('== 全部 ==', rs), ('== 快局 ==', good), ('== 慢局(>15) ==', bad)):
        print(nm)
        agg('过门|yaw|峰(°)', 'gy', rows_)
        agg('|roll|峰(°)', 'roll', rows_)
        agg('z 极差(mm)', 'zr', rows_)
        agg('最低速', 'smin', rows_)
        ts5 = [r['t_roll5'] for r in rows_ if r['t_roll5'] is not None]
        if ts5:
            ts5.sort()
            print('  %-22s n=%d 中位 %.2fs' % ('roll>5° 首现时刻', len(ts5), st.median(ts5)))
        tss = [r['t_stall'] for r in rows_ if r['t_stall'] is not None]
        if tss:
            tss.sort()
            print('  %-22s n=%d 中位 %.2fs' % ('speed<150 首现时刻', len(tss), st.median(tss)))
    # 慢局明细
    print('\n慢局明细 (t, 门yaw峰, |roll|峰, z极差, roll>5 时刻, 失速时刻, 最低速):')
    for r in sorted(bad, key=lambda x: -x['t'])[:15]:
        print('  %-24s %6.2f  yaw %5.1f  roll %5.1f  zr %6.1f  t5 %s  stall %s  smin %5.0f' % (
            r['f'], r['t'], r['gy'], r['roll'], r['zr'],
            ('%.2f' % r['t_roll5']) if r['t_roll5'] is not None else '  -',
            ('%.2f' % r['t_stall']) if r['t_stall'] is not None else '  -', r['smin']))


main()
