# -*- coding: utf-8 -*-
"""_diag5.py —— 过门前状态 (y,yaw) vs 是否擦碰：判断可预测性。"""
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

def at_x(r, xt):
    best = None
    for x in r:
        d = abs(float(x["x"]) - xt)
        if best is None or d < best[0]:
            best = (d, x)
    return best[1]

print("  T     coll?  @x-400(y,yaw)  @x-300(y,yaw)  @x-200(y,yaw)  @x-100(y,yaw)  @x0(y,yaw)  @x-300 spd")
for T, f, r in recs:
    coll = any(float(x["body_clear"]) < -1.0 for x in r)
    # 只看门区的碰撞
    gatecoll = any(float(x["body_clear"]) < -1.0 and -300 < float(x["x"]) < 300 for x in r)
    def s(xt):
        x = at_x(r, xt)
        return "%5.0f,%5.0f" % (float(x["y"]), float(x["yaw_deg"]))
    sp = float(at_x(r, -300)["speed"])
    print("  %5.2f  %-5s  %s  %s  %s  %s  %s  %5.0f" %
          (T, "GATE" if gatecoll else ("-" if not coll else "else"), s(-400), s(-300), s(-200), s(-100), s(0), sp))
