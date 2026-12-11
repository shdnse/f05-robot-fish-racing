# -*- coding: utf-8 -*-
"""_recent.py [N] —— 只分析 最优/runs 里最新的 N 局（默认20）。"""
import csv, glob, os, sys

D = r"C:\Users\Administrator\Desktop\最优\runs"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
fs = sorted(glob.glob(os.path.join(D, "fish_run_log_2026*.csv")),
            key=os.path.getmtime)[-N:]
print("分析最新 %d 局" % len(fs))
print("  文件              T     最小间隙 负帧  首碰(t,x,y,yaw)   z范围")
for f in fs:
    with open(f, newline="") as fh:
        r = list(csv.DictReader(fh))
    if len(r) < 50: continue
    T = float(r[-1]["t_run"])
    for row in r:
        if float(row.get("at_finish", 0) or 0) >= 0.5:
            T = float(row["t_run"]); break
    clr = [float(x["body_clear"]) for x in r]
    zs = [float(x["z"]) for x in r]
    neg = sum(1 for c in clr if c < 0)
    fc = next((x for x in r if float(x["body_clear"]) < -1.0), None)
    if fc:
        cs = "%.2f x%.0f y%.0f yaw%.0f" % (float(fc["t_run"]), float(fc["x"]),
                                            float(fc["y"]), float(fc["yaw_deg"]))
    else:
        cs = "-"
    print("  %-18s %5.2f  %7.1f %4d  %-20s %.0f~%.0f" %
          (os.path.basename(f)[14:], T, min(clr), neg, cs, min(zs), max(zs)))
