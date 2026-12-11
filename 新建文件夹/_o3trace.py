# -*- coding: utf-8 -*-
"""_o3trace.py —— 绕3段逐帧轨迹对比（快局 vs 慢局），看抖动是入口暂态还是持续极限环。

用法：python _o3trace.py <fast.csv> <slow.csv>
"""
import csv
import io
import math
import sys


def load(p):
    with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
        return list(csv.DictReader(fh))


def f(r, k, d=float('nan')):
    try:
        return float(r[k])
    except Exception:
        return d


def trace(p, label):
    rows = load(p)
    o3 = [r for r in rows if r.get('mode') == 'orbit' and f(r, 'x') > 480]
    if not o3:
        print('%s: 无 orbit3' % label)
        return
    t0 = f(o3[0], 't_run')
    print('=== %s  (%s)  n=%d ===' % (label, p.split('/')[-1], len(o3)))
    print('%6s %6s %7s %7s %7s %7s %7s %7s' % (
        'dt', 'x', 'y', 'r', 'phi°', 'v', 'yaw', 'yawerr'))
    prev = None
    for i, r in enumerate(o3):
        x, y = f(r, 'x'), f(r, 'y')
        rad = math.hypot(x - 750.0, y)
        phi = math.degrees(math.atan2(y, x - 750.0))
        # 每 0.15s 打一行
        t = f(r, 't_run') - t0
        if prev is not None and t - prev < 0.15 and i < len(o3) - 1:
            continue
        prev = t
        print('%6.2f %6.0f %7.1f %7.1f %7.1f %7.1f %7.1f %7.1f' % (
            t, x, y, rad, phi, f(r, 'speed'), f(r, 'yaw_deg'), f(r, 'yaw_err_deg')))
    print()


if __name__ == '__main__':
    trace(sys.argv[1], 'FAST')
    if len(sys.argv) > 2:
        trace(sys.argv[2], 'SLOW')
