# -*- coding: utf-8 -*-
"""打印航线的关键区间：绕1/绕3 的索引范围、过门区间，以及某段索引的坐标。"""
import math
import sys
from path_calc import load_G

G = load_G()
pts = G['generate_path']()
R = G['ORBIT_R']
guide = G['PathGuide'](pts)
n = len(pts)
print("samples=%d  orbits=%s  corridor=%s" % (n, [(o['i0'], o['i1']) for o in guide.orbits], guide.corridor))

lo = int(sys.argv[1]) if len(sys.argv) > 1 else 380
hi = int(sys.argv[2]) if len(sys.argv) > 2 else 440
step = int(sys.argv[3]) if len(sys.argv) > 3 else 2
print(" idx    x       y      r1     r3     ang3   dir_deg")
for i in range(max(0, lo), min(n, hi + 1), step):
    x, y = pts[i][0], pts[i][1]
    r1 = math.hypot(x + 750.0, y)
    r3 = math.hypot(x - 750.0, y)
    ang3 = math.degrees(math.atan2(y, x - 750.0))
    d = math.degrees(math.atan2(pts[i][4], pts[i][3])) if len(pts[i]) > 4 else 0.0
    print("%4d %8.1f %7.1f %7.1f %7.1f %7.1f %7.1f" % (i, x, y, r1, r3, ang3, d))
