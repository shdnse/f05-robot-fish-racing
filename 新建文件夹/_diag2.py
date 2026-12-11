# -*- coding: utf-8 -*-
"""_diag2.py —— 摊开最差局的 z/pitch 时间线，定位 z 漂移起点。"""
import os, csv, glob, math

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
recs.sort(key=lambda x: -x[0])
worst = recs[:3]
for T, f, r in worst:
    print("=" * 78)
    print("局 %s  T=%.2f  帧=%d" % (os.path.basename(f), T, len(r)))
    print("  t     x     y     z    pitch  roll  mode   path_idx  clr    spd   wingL wingR")
    for i in range(0, len(r), max(1, len(r)//38)):
        x = r[i]
        print("  %.2f %6.0f %6.0f %6.0f %6.1f %6.1f %-6s %5s %6.1f %5.0f %5.0f %5.0f" %
              (float(x["t_run"]), float(x["x"]), float(x["y"]), float(x["z"]),
               float(x["pitch_deg"]), float(x["roll_deg"]), x["mode"], x["path_idx"],
               float(x["body_clear"]), float(x["speed"]),
               float(x["wing_l"]), float(x["wing_r"])))
    print()
