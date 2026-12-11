# -*- coding: utf-8 -*-
"""_budget.py —— 时间预算 + 绕柱 ω 实测（当前 runs 目录）。

用法: python _budget.py [局数=12]
输出:
  每局: T, 分段耗时(path/orbit/gate), 路径长, 绕1/绕3 各自 圈数·耗时·平均ω·平均v·平均r
  汇总: 中位/最好, 各段占比, ω 的 p50/p90, v 的 p50, r 的 p50
"""
import os, csv, glob, math, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'Scripts', 'project1', 'runs')
COLS = [(-750.0, 0.0), (750.0, 0.0)]
MAXR = 340.0     # 只统计半径 < 340 的帧（真绕柱弧段）
MINR = 110.0


def load(p):
    with open(p, newline='', encoding='utf-8', errors='replace') as fh:
        return list(csv.DictReader(fh))


def num(r, k, d=None):
    try:
        return float(r[k])
    except Exception:
        return d


def analyze(rows):
    T = num(rows[-1], 't_run', 0.0)
    segt = {}
    segl = {}
    prev = None
    orb = {'1': {'dt': 0.0, 'dang': 0.0, 'v': [], 'r': [], 'dist': 0.0},
           '3': {'dt': 0.0, 'dang': 0.0, 'v': [], 'r': [], 'dist': 0.0}}
    prevang = {}
    prev_t = {}
    zr = [num(r, 'z', 0.0) for r in rows]
    for r in rows:
        t = num(r, 't_run'); x = num(r, 'x'); y = num(r, 'y'); v = num(r, 'speed', 0.0)
        m = r.get('mode', '')
        if None in (t, x, y):
            continue
        if prev is not None:
            d = math.hypot(x - prev[0], y - prev[1])
            segl[m] = segl.get(m, 0.0) + d
            segt[m] = segt.get(m, 0.0) + (t - prev[2])
        prev = (x, y, t)
        if m == 'orbit':
            i = 0 if math.hypot(x - COLS[0][0], y - COLS[0][1]) < math.hypot(x - COLS[1][0], y - COLS[1][1]) else 1
            key = '1' if i == 0 else '3'
            cx, cy = COLS[i]
            dx, dy = x - cx, y - cy
            rr = math.hypot(dx, dy)
            a = math.atan2(dy, dx)
            pa = prevang.get(key)
            if pa is not None and MINR < rr < MAXR:
                da = (a - pa + math.pi) % (2 * math.pi) - math.pi
                orb[key]['dang'] += abs(da)
                orb[key]['dt'] += (t - prev_t.get(key, t))
                orb[key]['v'].append(v)
                orb[key]['r'].append(rr)
            prevang[key] = a
            prev_t[key] = t
    # 圈数/lap
    lap1 = num(rows[-1], 'lap1', 0.0) or 0.0
    lap3 = num(rows[-1], 'lap3', 0.0) or 0.0
    out = dict(T=T, segt=segt, segl=segl, orb=orb, lap1=abs(lap1), lap3=abs(lap3),
               zrange=(max(zr) - min(zr)) if zr else 0.0)
    for k in ('1', '3'):
        o = orb[k]
        o['omega'] = (math.degrees(o['dang']) / o['dt']) if o['dt'] > 1e-6 else 0.0
        o['rmed'] = st.median(o['r']) if o['r'] else 0.0
        o['vmed'] = st.median(o['v']) if o['v'] else 0.0
        o['laps'] = math.degrees(o['dang']) / 360.0
    return out


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    files = sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv')))[-n:]
    recs = []
    for p in files:
        rows = load(p)
        if len(rows) < 50:
            continue
        a = analyze(rows)
        if a['T'] < 10:
            continue
        recs.append((os.path.basename(p)[-22:-4], a))
    if not recs:
        print('无有效局'); return
    print('%-20s %6s %6s %6s %6s | %-22s | %-22s' % (
        'run', 'T', 'path', 'orbit', 'gate', '绕1: 圈/ω/v/r', '绕3: 圈/ω/v/r'))
    for nm, a in recs:
        s = a['segt']; o1 = a['orb']['1']; o3 = a['orb']['3']
        print('%-20s %6.2f %6.2f %6.2f %6.2f | %4.2f %5.1f %4.0f %4.0f | %4.2f %5.1f %4.0f %4.0f' % (
            nm, a['T'], s.get('path', 0), s.get('orbit', 0), s.get('gate', 0),
            o1['laps'], o1['omega'], o1['vmed'], o1['rmed'],
            o3['laps'], o3['omega'], o3['vmed'], o3['rmed']))
    Ts = [a['T'] for _, a in recs]
    print()
    print('局数 %d  最好 %.2f  中位 %.2f  最差 %.2f' % (len(Ts), min(Ts), st.median(Ts), max(Ts)))
    for seg in ('path', 'orbit', 'gate'):
        vals = [a['segt'].get(seg, 0.0) for _, a in recs]
        print('  %-6s 中位 %.2f  占全局 %.0f%%' % (seg, st.median(vals), 100 * st.median(vals) / st.median(Ts)))
    for k, lab in (('1', '绕1'), ('3', '绕3')):
        oms = [a['orb'][k]['omega'] for _, a in recs if a['orb'][k]['omega'] > 0]
        vs = [a['orb'][k]['vmed'] for _, a in recs if a['orb'][k]['vmed'] > 0]
        rs = [a['orb'][k]['rmed'] for _, a in recs if a['orb'][k]['rmed'] > 0]
        lap = [a['orb'][k]['laps'] for _, a in recs]
        if oms:
            print('  %s ω: p50 %.1f  p90 %.1f °/s | v p50 %.0f | r p50 %.0f | 实测圈数 中位 %.2f' % (
                lab, st.median(oms), sorted(oms)[int(0.9 * (len(oms) - 1))],
                st.median(vs), st.median(rs), st.median(lap)))


if __name__ == '__main__':
    main()
