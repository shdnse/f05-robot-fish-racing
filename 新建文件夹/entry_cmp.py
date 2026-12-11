# -*- coding: utf-8 -*-
"""对比参考 trace 与我们的日志在「障碍3 入弯」一窗内的尾角/航向细节。"""
import csv, glob, io, math, os, statistics as st, sys

def load(f):
    return list(csv.DictReader(io.open(f, encoding='utf-8-sig', errors='replace')))

TAILKEY = {'tail_angle': None, 'tail_cmd': None}

def pick(rows, *keys):
    for k in keys:
        if k in rows[0]:
            return k
    return None

def window_report(tag, rows, t0, t1):
    tk = pick(rows, 'tail_angle', 'tail_cmd')
    yk = pick(rows, 'yaw_deg')
    xk = pick(rows, 'x')
    yk2 = pick(rows, 'y')
    tkey = pick(rows, 'elapsed_s', 't_run')
    sel = [(float(r[tkey]), float(r[xk]), float(r[yk2]), float(r[yk]), float(r[tk]))
           for r in rows if t0 <= float(r[tkey]) <= t1]
    if len(sel) < 4:
        print('%s  窗口内数据不足' % tag)
        return
    tails = [s[4] for s in sel]
    yaws = [s[3] for s in sel]
    # 航向变化率（去缠绕）
    rates = []
    for i in range(1, len(yaws)):
        d = yaws[i] - yaws[i - 1]
        while d > 180: d -= 360
        while d < -180: d += 360
        dt = sel[i][0] - sel[i - 1][0]
        if dt > 0.005:
            rates.append(d / dt)
    print('%s  n=%3d  t %.2f->%.2f  tail 均值%7.1f 中位%7.1f  min%6.1f max%6.1f  |tail|中位%6.1f  '
          '航向率中位%7.1f p90%7.1f  yaw %6.1f->%6.1f'
          % (tag, len(sel), sel[0][0], sel[-1][0],
             st.mean(tails), st.median(tails), min(tails), max(tails),
             st.median([abs(v) for v in tails]),
             st.median(rates), sorted(rates)[int(len(rates) * 0.9)],
             yaws[0], yaws[-1]))

print("=== 参考脚本：障碍3 入弯窗 ===")
fs = sorted(glob.glob('Fish427/Binaries/Win64/depth_trace_*.csv'), key=os.path.getmtime)
for f in fs[-2:]:
    rows = load(f)
    window_report(os.path.basename(f)[:24], rows, 8.6, 10.2)
print()
print("=== 我方：障碍3 入弯窗 ===")
for f in ['auto/log_b11.csv', 'auto/log_fix12.csv', 'auto/log_f22.csv']:
    if os.path.exists(f):
        rows = load(f)
        # 我方日志用 t_run，需要先把入弯时间对齐：这里按"第一次 r3<250"定位
        tkey = pick(rows, 'elapsed_s', 't_run')
        t_enter = None
        for r in rows:
            if math.hypot(float(r['x']) - 750.0, float(r['y'])) < 250.0:
                t_enter = float(r[tkey]); break
        if t_enter is None:
            continue
        window_report(os.path.basename(f) + ' (入弯前1.6s)', rows, t_enter - 1.6, t_enter + 0.2)
