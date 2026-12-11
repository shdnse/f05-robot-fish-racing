# -*- coding: utf-8 -*-
"""_diag.py —— 诊断"乱跑局"根因（只读）。
读 最优/runs + 新建文件夹/runs 下的全部日志，算每局 T，标出慢局，并摊开慢局画像。
"""
import os, csv, glob, math, statistics as st

DIRS = [r"C:\Users\Administrator\Desktop\最优\runs",
        r"C:\Users\Administrator\Desktop\优代码\新建文件夹\runs"]

rows = []
for d in DIRS:
    for f in glob.glob(os.path.join(d, "fish_run_log_2026100[12]_*.csv")):
        try:
            with open(f, newline="") as fh:
                r = list(csv.DictReader(fh))
        except Exception:
            continue
        if len(r) < 50:
            continue
        T = float(r[-1]["t_run"])
        for row in r:
            if float(row.get("at_finish", 0) or 0) >= 0.5:
                T = float(row["t_run"]); break
        # 画像
        ys = [abs(float(x["y"])) for x in r]
        zs = [float(x["z"]) for x in r]
        clr = [float(x["body_clear"]) for x in r]
        spd = [float(x["speed"]) for x in r]
        stuck = sum(1 for s in spd if s < 80)
        slow = sum(1 for s in spd if s < 200)
        lap1 = max(float(x.get("lap1", 0) or 0) for x in r)
        lap3 = max(float(x.get("lap3", 0) or 0) for x in r)
        rows.append(dict(f=os.path.basename(f), dir=d.split("\\")[-2], T=T, n=len(r),
                         maxy=max(ys), zmin=min(zs), zmax=max(zs),
                         minclr=min(clr), stuck=stuck, slow=slow,
                         lap1=lap1, lap3=lap3,
                         xend=float(r[-1]["x"]), yend=float(r[-1]["y"])))

rows.sort(key=lambda r: r["T"])
print("总局数 %d" % len(rows))
Ts = [r["T"] for r in rows]
print("T 最好 %.2f  中位 %.2f  最差 %.2f" % (min(Ts), st.median(Ts), max(Ts)))
print("\n分布：")
import collections
buckets = collections.Counter()
for t in Ts:
    if t < 15.0: buckets["<15.0"] += 1
    elif t < 15.5: buckets["15.0-15.5"] += 1
    elif t < 16.0: buckets["15.5-16.0"] += 1
    elif t < 20.0: buckets["16.0-20.0"] += 1
    else: buckets[">=20"] += 1
for k in ["<15.0", "15.0-15.5", "15.5-16.0", "16.0-20.0", ">=20"]:
    print("  %-10s %3d  (%.0f%%)" % (k, buckets[k], 100*buckets[k]/len(rows)))

print("\n慢局（T>15.5）画像：")
print("  T      n帧   最大|y|  z范围      最小间隙  卡顿帧  lap1  lap3  末点")
for r in rows:
    if r["T"] > 15.5:
        print("  %.2f  %5d  %7.0f  %.0f~%.0f  %8.1f  %4d  %.2f  %.2f  (%.0f,%.0f)" %
              (r["T"], r["n"], r["maxy"], r["zmin"], r["zmax"], r["minclr"],
               r["stuck"], r["lap1"], r["lap3"], r["xend"], r["yend"]))

print("\n正常局（最快 8）对照：")
print("  T      n帧   最大|y|  z范围      最小间隙  卡顿帧  lap1  lap3")
for r in rows[:8]:
    print("  %.2f  %5d  %7.0f  %.0f~%.0f  %8.1f  %4d  %.2f  %.2f" %
          (r["T"], r["n"], r["maxy"], r["zmin"], r["zmax"], r["minclr"],
           r["stuck"], r["lap1"], r["lap3"]))
