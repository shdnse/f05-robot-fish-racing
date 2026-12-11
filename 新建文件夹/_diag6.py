# -*- coding: utf-8 -*-
"""_diag6.py —— 各局在 t=0.5/1.0/1.5/2.0s 的状态，看起点是否确定性。"""
import os, csv, glob

DIRS = [r"C:\Users\Administrator\Desktop\最优\runs",
        r"C:\Users\Administrator\Desktop\优代码\新建文件夹\runs"]

recs = []
for d in DIRS:
    for f in glob.glob(os.path.join(d, "fish_run_log_2026100[12]_*.csv")):
        try:
            with open(f, newline="") as fh: r = list(csv.DictReader(fh))
        except Exception: continue
        if len(r) < 50: continue
        T = float(r[-1]["t_run"])
        for row in r:
            if float(row.get("at_finish", 0) or 0) >= 0.5:
                T = float(row["t_run"]); break
        recs.append((T, f, r))
recs.sort(key=lambda x: x[0])

def at_t(r, tt):
    best = None
    for x in r:
        d = abs(float(x["t_run"]) - tt)
        if best is None or d < best[0]: best = (d, x)
    return best[1]

print("  T      t0.5(x,y)      t1.0(x,y)      t1.5(x,y)     t2.0(x,y)     coll")
for T, f, r in recs:
    coll = any(float(x["body_clear"]) < -1.0 for x in r)
    def s(tt):
        x = at_t(r, tt)
        return "%5.0f,%4.0f" % (float(x["x"]), float(x["y"]))
    print("  %5.2f  %s  %s  %s  %s  %s" % (T, s(0.5), s(1.0), s(1.5), s(2.0), "COLL" if coll else "-"))
