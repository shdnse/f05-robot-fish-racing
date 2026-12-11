# -*- coding: utf-8 -*-
"""_orbit3jit.py —— 绕障碍3（S5）抖动诊断：逐局拆 orbit3 段，量化半径/速度/角速度抖动。

用法：python _orbit3jit.py auto/log_lk170c*.csv
"""
import csv
import glob
import io
import math
import os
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
    fin = int(f(rows[-1], 'at_finish', 0))
    clr = [f(r, 'body_clear') for r in rows if f(r, 'body_clear') == f(r, 'body_clear')]
    # 绕3 段：mode==orbit 且 x>480（柱3 在 x=750）
    o3 = [r for r in rows if r.get('mode') == 'orbit' and f(r, 'x') > 480]
    if len(o3) < 10:
        return dict(tag=os.path.basename(p), t_end=t_end, fin=fin,
                    clr=min(clr) if clr else None, n3=len(o3))
    # 用柱心 (750,0) 算半径、半径对角度的微分（抖动）
    rad = [math.hypot(f(r, 'x') - 750.0, f(r, 'y')) for r in o3]
    spd = [f(r, 'speed') for r in o3]
    ang = [math.atan2(f(r, 'y'), f(r, 'x') - 750.0) for r in o3]
    # 解缠角度
    unw = [ang[0]]
    for a in ang[1:]:
        d = a - unw[-1]
        while d > math.pi:
            d -= 2 * math.pi
        while d < -math.pi:
            d += 2 * math.pi
        unw.append(unw[-1] + d)
    sweep = abs(unw[-1] - unw[0])
    dur = f(o3[-1], 't_run') - f(o3[0], 't_run')
    omega = math.degrees(sweep) / dur if dur > 0 else float('nan')
    # 半径抖动：相邻帧半径差的标准差（消除缓慢漂移，只留高频抖动）
    drad = [rad[i + 1] - rad[i] for i in range(len(rad) - 1)]
    # 角速度抖动：逐帧 domega
    dom = []
    for i in range(1, len(unw)):
        dt = f(o3[i], 't_run') - f(o3[i - 1], 't_run')
        if dt > 1e-4:
            dom.append(math.degrees(unw[i] - unw[i - 1]) / dt)
    return dict(tag=os.path.basename(p), t_end=t_end, fin=fin,
                clr=min(clr) if clr else None, n3=len(o3),
                r_mean=st.mean(rad), r_std=st.pstdev(rad),
                r_jit=st.pstdev(drad) if len(drad) > 2 else float('nan'),
                v_mean=st.mean(spd), v_std=st.pstdev(spd),
                sweep=math.degrees(sweep), dur=dur, omega=omega,
                omega_std=st.pstdev(dom) if len(dom) > 2 else float('nan'))


def main():
    pats = sys.argv[1:] or ['auto/log_lk170c*.csv']
    fs = []
    for pat in pats:
        fs.extend(glob.glob(pat))
    fs = sorted(set(fs))
    res = [analyze(p) for p in fs]
    res = [r for r in res if r and r.get('r_mean')]
    res.sort(key=lambda r: r['t_end'])
    print('%-20s %6s %4s %6s %6s %6s %6s %6s %6s %6s %7s' % (
        'tag', 'T', 'fin', 'clr', 'r_mean', 'r_std', 'r_jit', 'v_mean', 'v_std', 'sweep', 'omega'))
    print('-' * 110)
    for r in res:
        print('%-20s %6.2f %4d %6.1f %6.1f %6.2f %6.3f %6.1f %6.1f %6.1f %7.1f' % (
            r['tag'], r['t_end'], r['fin'], r['clr'], r['r_mean'], r['r_std'], r['r_jit'],
            r['v_mean'], r['v_std'], r['sweep'], r['omega']))
    # 快/慢分组
    if len(res) >= 6:
        ts = sorted(r['t_end'] for r in res)
        med = st.median(ts)
        fast = [r for r in res if r['t_end'] <= med]
        slow = [r for r in res if r['t_end'] > med]
        print()
        print('=== 快局(<=中位 %.2f, n=%d) vs 慢局(n=%d) ===' % (med, len(fast), len(slow)))
        for nm, g in (('fast', fast), ('slow', slow)):
            print('  %-5s T %.2f~%.2f  r_std %.2f  r_jit %.3f  v_std %.2f  omega %.1f±%.1f  sweep %.1f'
                  % (nm, min(x['t_end'] for x in g), max(x['t_end'] for x in g),
                     st.mean(x['r_std'] for x in g), st.mean(x['r_jit'] for x in g),
                     st.mean(x['v_std'] for x in g),
                     st.mean(x['omega'] for x in g), st.mean(x['omega_std'] for x in g),
                     st.mean(x['sweep'] for x in g)))


if __name__ == '__main__':
    main()
