# -*- coding: utf-8 -*-
"""_o3entry.py —— 绕3 jitter 的入口判据：每局 orbit3 入口状态 vs 后续摆动幅度。

假设：慢局 = orbit3 入口相位/航向不良 → 径向摆动不放荡。
输出每局：入口 yaw/yaw_err/tail/speed/r、入口前 0.5s 的 yaw_err 峰、
          入口后 1.5s 的最大 r、以及全段 r_std（判快慢）。
用法：python _o3entry.py auto/log_lk170c*.csv
"""
import csv
import glob
import io
import math
import statistics as st
import sys


def load(p):
    with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
        return list(csv.DictReader(fh))


def f(r, k, d=float('nan')):
    try:
        return float(r[k])
    except Exception:
        return d


def analyze(p):
    rows = load(p)
    if not rows:
        return None
    t0 = f(rows[0], 't_run')
    t_end = f(rows[-1], 't_run') - t0
    # orbit3 起始
    i0 = None
    for i, r in enumerate(rows):
        if r.get('mode') == 'orbit' and f(r, 'x') > 480:
            i0 = i
            break
    if i0 is None or i0 < 5:
        return None
    o3 = [r for r in rows if rows.index(r) >= i0 and r.get('mode') == 'orbit']
    if len(o3) < 30:
        return None
    rad_all = [math.hypot(f(r, 'x') - 750.0, f(r, 'y')) for r in o3]
    rstd = st.pstdev(rad_all)
    # 入口后 1.5s
    te = f(o3[0], 't_run')
    win = [r for r in o3 if f(r, 't_run') - te <= 1.5]
    rmax = max(math.hypot(f(r, 'x') - 750.0, f(r, 'y')) for r in win) if win else float('nan')
    rmin = min(math.hypot(f(r, 'x') - 750.0, f(r, 'y')) for r in win) if win else float('nan')
    ye = [abs(f(r, 'yaw_err_deg')) for r in win]
    # 入口前 0.5s 的 yaw_err 峰（过渡段姿态）
    pre = [abs(f(r, 'yaw_err_deg')) for r in rows[max(0, i0 - 30):i0]]
    e0 = o3[0]
    return dict(tag=p.split('/')[-1].replace('log_', '').replace('.csv', ''),
                T=t_end, rstd=rstd, rmax=rmax, rmin=rmin,
                yaw0=f(e0, 'yaw_deg'), ye0=f(e0, 'yaw_err_deg'),
                tail0=f(e0, 'tail_cmd'), spd0=f(e0, 'speed'),
                r0=math.hypot(f(e0, 'x') - 750.0, f(e0, 'y')),
                yemax=max(ye) if ye else float('nan'),
                yepre=max(pre) if pre else float('nan'))


def main():
    fs = []
    for pat in (sys.argv[1:] or ['auto/log_lk170c*.csv']):
        fs.extend(glob.glob(pat))
    res = [analyze(p) for p in sorted(set(fs))]
    res = [r for r in res if r]
    res.sort(key=lambda r: r['T'])
    print('%-12s %6s %6s %7s %7s %6s %6s %6s %7s %7s %7s' % (
        'tag', 'T', 'rstd', 'rmax1.5', 'rmin1.5', 'r0', 'yaw0', 'ye0', 'yemax1.5', 'yepre', 'tail0'))
    print('-' * 108)
    for r in res:
        mark = ' SLOW' if r['rstd'] > 6 else ''
        print('%-12s %6.2f %6.2f %7.1f %7.1f %6.1f %6.1f %6.1f %7.1f %7.1f %7.1f%s' % (
            r['tag'], r['T'], r['rstd'], r['rmax'], r['rmin'], r['r0'],
            r['yaw0'], r['ye0'], r['yemax'], r['yepre'], r['tail0'], mark))


if __name__ == '__main__':
    main()
