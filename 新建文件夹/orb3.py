# -*- coding: utf-8 -*-
"""绕柱段体检：逐帧统计 r / 线速度 / 角速度 / 尾角均值 / 航向误差均值。

用法：python orb3.py auto/log_f61.csv [auto/log_f62.csv ...]
"""
import csv
import io
import math
import statistics as st
import sys


def load(p):
    with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
        return list(csv.DictReader(fh))


def check(path):
    rows = load(path)
    if not rows:
        print(path, '空'); return
    ti = 't_run' if 't_run' in rows[0] else 'elapsed_s'
    P = []
    for r in rows:
        try:
            P.append((float(r['x']), float(r['y']), float(r[ti])))
        except (KeyError, ValueError):
            continue
    if len(P) < 20:
        print(path, '数据不足'); return
    # 角度的 unwrap（绕 750,0）
    unw = []
    acc = 0.0
    prev = None
    for (x, y, t) in P:
        a = math.degrees(math.atan2(y, x - 750.0))
        if prev is not None:
            d = a - prev
            while d > 180: d -= 360
            while d < -180: d += 360
            acc += d
        prev = a
        unw.append(acc)
    # 绕3 区间：r<330 且 x>480 的最长连续段
    runs = []
    cur = []
    for i, (x, y, t) in enumerate(P):
        if math.hypot(x - 750.0, y) < 330.0 and x > 480.0:
            cur.append(i)
        else:
            if cur: runs.append(cur)
            cur = []
    if cur: runs.append(cur)
    if not runs:
        print(path, '无绕3段'); return
    seg = max(runs, key=len)
    i0, i1 = seg[0], seg[-1]
    T = P[i1][2] - P[i0][2]
    deg = abs(unw[i1] - unw[i0])
    rs = [math.hypot(P[i][0] - 750.0, P[i][1]) for i in seg]
    vs = []
    for i in range(i0 + 1, i1 + 1):
        dt = P[i][2] - P[i - 1][2]
        if dt > 1e-6:
            vs.append(math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]) / dt)
    hdr = rows[0].keys()

    def col(name):
        if name not in hdr:
            return []
        out = []
        for i in seg:
            try:
                out.append(float(rows[i][name]))
            except (TypeError, ValueError):
                pass
        return out

    tails, errs = col('tail_cmd'), col('yaw_err_deg')
    # 尾角相对尾摆正弦均值（去掉摆动的正/负半周后，用中位数近似偏置）
    print('%-18s 绕3 %5.2fs %5.0fdeg  r 中%5.1f (%3.0f~%3.0f)  线速中%5.1f  角速%5.1f°/s  '
          '尾角中%6.1f 航向误差中%6.1f'
          % (path.split('/')[-1], T, deg, st.median(rs), min(rs), max(rs),
             st.median(vs) if vs else float('nan'), deg / T if T > 0 else float('nan'),
             st.median(tails) if tails else float('nan'),
             st.median(errs) if errs else float('nan')))


for a in sys.argv[1:]:
    check(a)
