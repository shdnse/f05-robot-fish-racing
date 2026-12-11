# -*- coding: utf-8 -*-
"""细粒度打印一份 trace 的轨迹（默认最新），用于判断绕柱方向/圈数/终点。"""
import csv, sys, math, glob, os

def load(f):
    return list(csv.DictReader(open(f, encoding='utf-8-sig')))

def main():
    if len(sys.argv) > 1:
        f = sys.argv[1]
    else:
        f = sorted(glob.glob('Fish427/Binaries/Win64/depth_trace_*.csv'),
                   key=os.path.getmtime)[-1]
    step = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    rows = load(f)
    print("file", os.path.basename(f), "rows", len(rows))
    print("   t      x       y      r1     r3    ang3   yaw   cgw")
    prev_ang = None; unw = 0.0
    for i, r in enumerate(rows):
        x = float(r['x']); y = float(r['y'])
        r3 = math.hypot(x - 750.0, y)
        ang3 = math.degrees(math.atan2(y, x - 750.0))
        if prev_ang is not None:
            d = ang3 - prev_ang
            while d > 180: d -= 360
            while d < -180: d += 360
            unwd = d
        else:
            unwd = 0.0
        prev_ang = ang3
        r1 = math.hypot(x + 750.0, y)
        if i % step == 0 or i == len(rows) - 1:
            print("%6.2f %8.1f %7.1f %6.1f %6.1f %7.1f %6.1f %5.2f"
                  % (float(r['elapsed_s']), x, y, r1, r3, ang3,
                     float(r['yaw_deg']), float(r['circle_guide_weight'])))

if __name__ == '__main__':
    main()
