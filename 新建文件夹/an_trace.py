# -*- coding: utf-8 -*-
"""分析一份 trace：绕障碍1/3 的圈数、关键时间点、计时终点位置。"""
import csv, sys, math, glob, os

def analyze(f, verbose=True):
    rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
    return rows

def unwrap_series(rows, cx, cy):
    prev = None; unw = 0.0; out = []
    for r in rows:
        x = float(r['x']); y = float(r['y'])
        ang = math.degrees(math.atan2(y - cy, x - cx))
        if prev is not None:
            d = ang - prev
            while d > 180: d -= 360
            while d < -180: d += 360
            unw += d
        prev = ang
        out.append((float(r['elapsed_s']), x, y, ang, unw))
    return out

def report(f):
    rows = analyze(f)
    t = [float(r['elapsed_s']) for r in rows]
    u1 = unwrap_series(rows, -750.0, 0.0)
    u3 = unwrap_series(rows, 750.0, 0.0)
    print("== %s  rows=%d  t_end=%.2f" % (os.path.basename(f), len(rows), t[-1]))
    # 绕1：角度跨度（只统计 r<400 的部分）
    def span(u, cx, cy, rmax=400.0):
        vals = []
        for (tt, x, y, ang, unw) in u:
            if math.hypot(x - cx, y - cy) < rmax:
                vals.append(unw)
        if not vals: return 0.0, 0.0, 0.0
        return vals[-1] - vals[0], min(vals), max(vals)
    s1, _, _ = span(u1, -750.0, 0.0)
    s3, _, _ = span(u3, 750.0, 0.0)
    print("   绕1 角度跨度 %.0f deg (%.2f 圈)" % (s1, s1 / 360.0))
    print("   绕3 角度跨度 %.0f deg (%.2f 圈)" % (s3, s3 / 360.0))
    last = rows[-1]
    print("   末帧 x=%.1f y=%.1f yaw=%.1f" % (float(last['x']), float(last['y']), float(last['yaw_deg'])))
    # 过门时间（|y|<75 且 x 过 0）
    for i in range(1, len(rows)):
        x0 = float(rows[i-1]['x']); x1 = float(rows[i]['x'])
        if x0 < 0 <= x1:
            print("   过门 x=0 于 t=%.2f, y=%.1f" % (float(rows[i]['elapsed_s']), float(rows[i]['y'])))
    # 里程
    dist = 0.0
    for i in range(1, len(rows)):
        dist += math.hypot(float(rows[i]['x'])-float(rows[i-1]['x']),
                           float(rows[i]['y'])-float(rows[i-1]['y']))
    print("   轨迹总长 %.0f mm, 平均速度 %.0f mm/s" % (dist, dist / (t[-1]-t[0])))
    return rows

if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else 'latest'
    if arg == 'latest':
        fs = sorted(glob.glob('Fish427/Binaries/Win64/depth_trace_*.csv'), key=os.path.getmtime)
        report(fs[-1])
    else:
        for f in sorted(glob.glob(arg)):
            report(f)
