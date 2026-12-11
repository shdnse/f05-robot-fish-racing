# -*- coding: utf-8 -*-
"""_diag4.py —— 因果排序：碰撞 / 滚转 / 俯仰 / z漂移 谁先出现。"""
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

print("  T     | 首碰(t,x,y,clr,yaw)              首|roll|>1   首|z-340|>5  d_obs2@碰  d_obs3@碰")
for T, f, r in recs:
    f_coll = None; f_r1 = f_z5 = None
    for x in r:
        t = float(x["t_run"]); clr = float(x["body_clear"])
        ro = abs(float(x["roll_deg"])); dz = abs(float(x["z"]) - 340.0)
        if f_coll is None and clr < -1.0:
            f_coll = (t, float(x["x"]), float(x["y"]), clr,
                      float(x["yaw_deg"]), float(x["d_gateU"]), float(x["d_gateL"]),
                      float(x["d_obs1"]), float(x["d_obs3"]))
        if f_r1 is None and ro > 1.0: f_r1 = t
        if f_z5 is None and dz > 5.0: f_z5 = t
    if f_coll:
        cs = "%.2f x%.0f y%.0f clr%.1f yaw%.0f gU%.0f gL%.0f o1%.0f o3%.0f" % f_coll
    else:
        cs = "-"
    fs = lambda v: ("%.2f" % v) if v is not None else "-"
    print("  %5.2f | %-44s %-11s %s" % (T, cs, fs(f_r1), fs(f_z5)))
