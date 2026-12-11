# -*- coding: utf-8 -*-
"""从参考 trace 的 tail_angle 序列估计真实的尾摆频率（含混叠检查）。"""
import csv, glob, io, math, os, sys

def load(f):
    return list(csv.DictReader(io.open(f, encoding='utf-8-sig', errors='replace')))

fs = sorted(glob.glob('Fish427/Binaries/Win64/depth_trace_*.csv'), key=os.path.getmtime)
for f in fs[-3:]:
    rows = load(f)
    t = [float(r['elapsed_s']) for r in rows]
    ta = [float(r['tail_angle']) for r in rows]
    dt = [t[i] - t[i - 1] for i in range(1, len(t)) if t[i] - t[i - 1] > 1e-6]
    dtm = sorted(dt)[len(dt) // 2]
    # 每帧 tail 变化率
    slope = [abs(ta[i] - ta[i - 1]) / dt[i - 1]
             for i in range(1, len(ta)) if dt[i - 1] > 1e-6]
    slope.sort()
    # 零穿越计数（去均值后）
    mu = sum(ta) / len(ta)
    z = 0
    for i in range(1, len(ta)):
        if (ta[i - 1] - mu) < 0 <= (ta[i] - mu):
            z += 1
    span = t[-1] - t[0]
    print("%s  n=%d  dt_med=%.4fs  tail mean%7.1f  |slope| p50 %6.1f p90 %6.1f deg/s  向上过零 %d 次 -> %.2f Hz"
          % (os.path.basename(f), len(rows), dtm, mu,
             slope[len(slope) // 2], slope[int(len(slope) * 0.9)], z, z / span))
    print("    tail 前 14 帧:", ' '.join('%.0f' % v for v in ta[:14]))
