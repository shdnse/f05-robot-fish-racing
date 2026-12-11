# -*- coding: utf-8 -*-
"""_gatege.py [N] —— 最新 N 局的过门几何：x=-100 / x=0 处的 (y,yaw) 与最小间隙归属。"""
import csv, glob, math, os, sys

D = r"C:\Users\Administrator\Desktop\最优\runs"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 22
fs = sorted(glob.glob(os.path.join(D, "fish_run_log_2026*.csv")), key=os.path.getmtime)[-N:]
COLS = [(-750.0, 0.0), (0.0, 175.0), (0.0, -175.0), (750.0, 0.0)]


def at(r, xt):
    b = None
    for x in r:
        d = abs(float(x["x"]) - xt)
        if b is None or d < b[0]: b = (d, x)
    return b[1]


print("  文件        T     y@-100 yaw@-100  y@0   yaw@0   最小间隙  位置")
for f in fs:
    with open(f, newline="") as fh:
        r = list(csv.DictReader(fh))
    if len(r) < 50: continue
    T = float(r[-1]["t_run"])
    for row in r:
        if float(row.get("at_finish", 0) or 0) >= 0.5:
            T = float(row["t_run"]); break
    mc = 1e9; mloc = None
    for x in r:
        c = float(x["body_clear"])
        if c < mc:
            mc = c
            xx, yy = float(x["x"]), float(x["y"])
            mloc = min(COLS, key=lambda cc: math.hypot(xx - cc[0], yy - cc[1]))
    a1 = at(r, -100.0); a2 = at(r, 0.0)
    who = {(0.0, 175.0): '上柱', (0.0, -175.0): '下柱', (-750.0, 0.0): '障1', (750.0, 0.0): '障3'}.get(tuple(mloc), '?')
    print("  %-11s %5.2f  %6.0f %7.1f  %5.0f %6.1f  %7.1f  %s" %
          (os.path.basename(f)[14:], T, float(a1["y"]), float(a1["yaw_deg"]),
           float(a2["y"]), float(a2["yaw_deg"]), mc, who))
