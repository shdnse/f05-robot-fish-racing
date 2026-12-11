# -*- coding: utf-8 -*-
"""_orbitrisk.py —— 绕柱内圈风险扫描（稳定性核心指标）。

背景：擦柱几乎全部发生在**绕柱段的内圈过冲**（r 从 ~194 掉到 ~142 蹭到柱面），
      而非过门。本工具逐局给出：
        T          用时（末帧 t_run）
        rmin_o1    绕障碍1 段（柱 -750,0）的**最小半径**——越小越贴柱
        rmin_o3    绕障碍3 段（柱  750,0）的最小半径
        minclr     全程 body_clear 最小值（<0 = 擦柱）
        zrng       泳层极差
        crash      是否擦柱
        loc        擦柱发生的位置模式（orbit1 / orbit3 / gate / path）

用法：
  python _orbitrisk.py [since] [--until=TS] [label]
例：
  python _orbitrisk.py 20261001_000000 --until=20261003_112000  基线
"""
import csv, glob, io, math, os, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'Scripts', 'project1', 'runs')
OUT = os.path.join(HERE, 'auto', '_orbitrisk.txt')


def load(f):
    try:
        rows = list(csv.DictReader(io.open(f, encoding='utf-8', errors='replace')))
    except Exception:
        return None
    if len(rows) < 100:
        return None
    T = float(rows[-1]['t_run'])
    if T < 10.0:
        return None
    mc, mcrow = 1e18, None
    for r in rows:
        c = float(r['body_clear'])
        if c < mc:
            mc, mcrow = c, r
    def rmin(cx):
        v = []
        for r in rows:
            if r['mode'] != 'orbit':
                continue
            x, y = float(r['x']), float(r['y'])
            if abs(x - cx) > 400:
                continue
            v.append(math.hypot(x - cx, y))
        return min(v) if v else float('nan')
    zs = [float(r['z']) for r in rows]
    loc = ''
    if mc < 0 and mcrow is not None:
        x, y, m = float(mcrow['x']), float(mcrow['y']), mcrow['mode']
        if m == 'orbit':
            loc = 'orbit1' if x < 0 else 'orbit3'
        else:
            loc = m
    return dict(T=T, r1=rmin(-750), r3=rmin(750), mc=mc, zr= max(zs) - min(zs), loc=loc)


def main():
    args = [a for a in sys.argv[1:]]
    until = None
    rest = []
    for a in args:
        if a.startswith('--until='):
            until = a.split('=', 1)[1]
        else:
            rest.append(a)
    since = rest[0] if rest else None
    label = rest[1] if len(rest) > 1 else (since or 'all')
    files = sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv')))
    recs = []
    for f in files:
        base = os.path.basename(f)
        ts = base[len('fish_run_log_'):-4]
        if since and ts < since:
            continue
        if until and ts > until:
            continue
        d = load(f)
        if d:
            d['ts'] = ts
            recs.append(d)
    recs.sort(key=lambda r: r['ts'])
    if not recs:
        print('窗口内无有效局。')
        return
    o = []
    w = o.append
    w('===== 绕柱内圈风险 [%s]  局数=%d =====' % (label, len(recs)))
    w('  %-14s %6s %8s %8s %8s %6s %8s %s' % ('run', 'T', 'rmin_o1', 'rmin_o3', 'minclr', 'zrng', 'crash', 'loc'))
    for d in recs:
        w('  %-14s %6.2f %8.0f %8.0f %8.1f %6.0f %8s %s' % (
            d['ts'][-6:], d['T'], d['r1'], d['r3'], d['mc'], d['zr'],
            'YES' if d['mc'] < 0 else '', d['loc']))
    Ts = [d['T'] for d in recs]
    crash = [d for d in recs if d['mc'] < 0]
    clean = [d for d in recs if d['mc'] >= 0]
    w('  ---- 汇总 ----')
    w('  T 最好 %.2f 中位 %.2f 最差 %.2f | ≤14.6 %.0f%% ≤15 %.0f%%' % (
        min(Ts), st.median(Ts), max(Ts),
        100.0 * sum(1 for t in Ts if t <= 14.6) / len(Ts),
        100.0 * sum(1 for t in Ts if t <= 15.0) / len(Ts)))
    w('  擦柱 %d/%d = %.1f%% | 干净局 min gap 中位 %.1f | 最差 %.1f' % (
        len(crash), len(recs), 100.0 * len(crash) / len(recs),
        st.median([d['mc'] for d in clean]) if clean else float('nan'),
        min([d['mc'] for d in clean]) if clean else float('nan')))
    if clean:
        w('  干净局 rmin_o1 中位 %.0f (min %.0f) | rmin_o3 中位 %.0f (min %.0f)' % (
            st.median([d['r1'] for d in clean]), min(d['r1'] for d in clean),
            st.median([d['r3'] for d in clean]), min(d['r3'] for d in clean)))
    txt = '\n'.join(o)
    try:
        io.open(OUT, 'w', encoding='utf-8').write(txt + '\n')
    except Exception:
        pass
    print(txt)


if __name__ == '__main__':
    main()
