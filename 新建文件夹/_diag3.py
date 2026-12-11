# -*- coding: utf-8 -*-
"""_diag3.py —— 对照好局/坏局在 obs3 进场段（mode 切换前后）的状态。"""
import os, csv, glob

DIRS = [r"C:\Users\Administrator\Desktop\最优\runs",
        r"C:\Users\Administrator\Desktop\优代码\新建文件夹\runs"]

def load(f):
    with open(f, newline="") as fh:
        return list(csv.DictReader(fh))

recs = []
for d in DIRS:
    for f in glob.glob(os.path.join(d, "fish_run_log_2026100[12]_*.csv")):
        try: r = load(f)
        except Exception: continue
        if len(r) < 50: continue
        T = float(r[-1]["t_run"])
        for row in r:
            if float(row.get("at_finish", 0) or 0) >= 0.5:
                T = float(row["t_run"]); break
        recs.append((T, f, r))
recs.sort(key=lambda x: x[0])

def dump(T, r, tag):
    print("=" * 70)
    print("%s  T=%.2f" % (tag, T))
    print("  t     x      y      z    pitch  roll   mode   idx   clr   spd  wang")
    for x in r:
        ti = float(x["t_run"])
        if 7.5 <= ti <= 12.5:
            print("  %.2f %6.0f %6.0f %6.0f %6.1f %6.1f %-6s %4s %6.1f %4.0f %6.1f" %
                  (ti, float(x["x"]), float(x["y"]), float(x["z"]),
                   float(x["pitch_deg"]), float(x["roll_deg"]), x["mode"], x["path_idx"],
                   float(x["body_clear"]), float(x["speed"]), float(x["wing_angle"])))

dump(recs[0][0], recs[0][2], "好局(最快)")
dump(recs[len(recs)//2][0], recs[len(recs)//2][2], "中位局")
dump(recs[-1][0], recs[-1][2], "坏局(最慢)")
