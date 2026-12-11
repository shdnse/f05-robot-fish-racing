# -*- coding: utf-8 -*-
"""
metrics.py —— 一次跑 vs 参考脚本的同口径体检报告。

输出：
  进弯1   起点 -> 距(-750,0) 首次 <250
  绕1     绕1 连续区间（d<330）时长 / 半径 min-中位 / 角度扫过
  过门    跨 x=0 时刻与 y
  绕3     绕3 连续区间（d<330）时长 / 半径 min-中位 / 角度扫过
  卡死    速度 <100mm/s 的连续帧总时长（磨柱特征）
  末帧    结束时刻 x,y（官方计时终点）
用法：python metrics.py <log.csv> [more...]     # 我方日志或参考 trace 均可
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


def series(rows):
    ti = 'elapsed_s' if ('elapsed_s' in rows[0] and rows[0]['elapsed_s']) else 't_run'
    P = []
    for r in rows:
        try:
            P.append((float(r['x']), float(r['y']), float(r[ti])))
        except (KeyError, ValueError):
            continue
    return P


def unwrap(P, cx, cy):
    prev = None
    unw = 0.0
    out = []
    for (x, y, t) in P:
        a = math.degrees(math.atan2(y - cy, x - cx))
        if prev is not None:
            d = a - prev
            while d > 180: d -= 360
            while d < -180: d += 360
            unw += d
        prev = a
        out.append(unw)
    return out


def ring(P, c, rmax=330.0):
    """返回落在 r<rmax 内的最长连续区间（索引）。"""
    runs = []
    cur = []
    for i, (x, y, t) in enumerate(P):
        if math.hypot(x - c[0], y - c[1]) < rmax:
            cur.append(i)
        else:
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return max(runs, key=len) if runs else []


def report(path):
    rows = load(path)
    P = series(rows)
    if len(P) < 20:
        print('%-34s 数据不足' % os.path.basename(path))
        return
    n = len(P)
    t_end = P[-1][2]
    # 分段速度
    vel = []
    for i in range(1, n):
        dt = P[i][2] - P[i - 1][2]
        if dt > 0.005:
            vel.append(math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]) / dt)
    v_med = st.median(vel) if vel else float('nan')
    # 卡死：连续 <100mm/s 的累计时长
    stall = 0.0
    run_t = 0.0
    for i in range(1, n):
        dt = P[i][2] - P[i - 1][2]
        if dt <= 0:
            continue
        v = math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]) / dt
        if v < 100.0:
            run_t += dt
        else:
            if run_t >= 0.3:
                stall += run_t
            run_t = 0.0
    if run_t >= 0.3:
        stall += run_t
    # 进弯1
    i1entry = next((i for i, (x, y, t) in enumerate(P)
                    if math.hypot(x + 750.0, y) < 250.0), None)
    r1seg = ring(P, (-750.0, 0.0))
    r3seg = ring(P, (750.0, 0.0))
    u1 = unwrap(P, -750.0, 0.0)
    u3 = unwrap(P, 750.0, 0.0)

    def rstats(seg):
        if not seg:
            return (float('nan'),) * 3
        rs = [math.hypot(P[i][0] - c[0], P[i][1] - c[1])
              for i in seg for c in [(-750.0, 0.0) if seg is r1seg else (750.0, 0.0)]]
        return min(rs), st.median(rs), max(rs)

    def dstats(seg, u):
        if not seg:
            return float('nan'), float('nan')
        return P[seg[-1]][2] - P[seg[0]][2], u[seg[-1]] - u[seg[0]]

    d1, a1 = dstats(r1seg, u1)
    d3, a3 = dstats(r3seg, u3)
    r1min = min([math.hypot(P[i][0] + 750.0, P[i][1]) for i in r1seg]) if r1seg else float('nan')
    r1med = st.median([math.hypot(P[i][0] + 750.0, P[i][1]) for i in r1seg]) if r1seg else float('nan')
    r3min = min([math.hypot(P[i][0] - 750.0, P[i][1]) for i in r3seg]) if r3seg else float('nan')
    r3med = st.median([math.hypot(P[i][0] - 750.0, P[i][1]) for i in r3seg]) if r3seg else float('nan')
    # 过门
    gate_t = gate_y = float('nan')
    for i in range(1, n):
        if P[i - 1][0] < 0 <= P[i][0]:
            gate_t, gate_y = P[i][2], P[i][1]
            break
    print('%-30s 总%6.2fs 进弯1 %4.2f 绕1 %5.2fs(r%3.0f-%3.0f %4.0fdeg) '
          '过门%5.2f(y%5.1f) 绕3 %5.2fs(r%3.0f-%3.0f %4.0fdeg) '
          '巡速%3.0f 卡死%4.1fs 末(%5.0f,%5.0f)'
          % (os.path.basename(path), t_end,
             P[i1entry][2] if i1entry is not None else float('nan'),
             d1, r1min, r1med, abs(a1),
             gate_t, gate_y,
             d3, r3min, r3med, abs(a3),
             v_med, stall, P[-1][0], P[-1][1]))


def main():
    args = sys.argv[1:] or ['ref']
    if 'ref' in args:
        fs = sorted(glob.glob('Fish427/Binaries/Win64/depth_trace_*.csv'))
        best = []
        for f in fs:
            rows = load(f)
            if not rows:
                continue
            t_end = float(rows[-1]['elapsed_s'])
            if 5 < t_end < 60:
                best.append((t_end, f))
        best.sort()
        print('=== 参考脚本 test.py 最快的 5 次 ===')
        for _, f in best[:5]:
            report(f)
    for a in args:
        if a == 'ref':
            continue
        for f in sorted(glob.glob(a)):
            report(f)


if __name__ == '__main__':
    main()
