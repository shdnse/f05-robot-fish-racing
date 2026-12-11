# -*- coding: utf-8 -*-
"""快速分析最近 N 局 runs 档案：总时长/速度/分段/绕圈/最小间隙。只读。"""
import csv, os, sys, math, glob, statistics as st

CAND = [r"C:\Users\Administrator\Desktop\最优\runs",
        r"C:\Users\Administrator\Desktop\优代码\新建文件夹\runs"]

def pick_dir():
    for d in CAND:
        if os.path.isdir(d):
            fs = glob.glob(os.path.join(d, "fish_run_log_*.csv"))
            if fs:
                return d
    return None

def load(fp):
    rows = []
    with open(fp, "r", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        for row in r:
            rows.append(row)
    return rows

def f(row, k, d=0.0):
    try:
        return float(row.get(k, "") or 0.0)
    except Exception:
        return d

def analyze(fp):
    rows = load(fp)
    if len(rows) < 20:
        return None
    t = [f(r, "t_run") for r in rows]
    T = t[-1]
    xs = [f(r, "x") for r in rows]
    ys = [f(r, "y") for r in rows]
    sp = [f(r, "speed") for r in rows]
    bc = [f(r, "body_clear") for r in rows]
    lap1 = [f(r, "lap1") for r in rows]
    lap3 = [f(r, "lap3") for r in rows]
    zs = [f(r, "z") for r in rows]
    # 分段：按事件
    def first_idx(pred):
        for i, r in enumerate(rows):
            if pred(r):
                return i
        return None
    # A 起步: 到 r1<330 之前；B 绕1: 到 lap1>=0.95；C 出弯: 到 x>-420
    # 简化用关键点
    i_r1 = first_idx(lambda r: f(r, "d_obs1") < 330)
    i_l1 = first_idx(lambda r: f(r, "lap1") >= 0.95)
    i_x420 = first_idx(lambda r: f(r, "x") > -420)
    i_gate = first_idx(lambda r: f(r, "x") > 100)
    i_r3 = first_idx(lambda r: f(r, "d_obs3") < 330)
    i_l3 = first_idx(lambda r: f(r, "lap3") >= 1.95)
    seg = {}
    def dt(i, j):
        if i is None or j is None:
            return None
        return t[j] - t[i]
    seg["A_起步"] = (t[i_r1] if i_r1 else 0) - t[0]
    seg["B_绕1"] = dt(i_r1, i_l1)
    seg["C_出弯"] = dt(i_l1, i_x420)
    seg["D_E_门"] = dt(i_x420, i_gate)
    seg["F_G_绕3"] = dt(i_gate, i_l3)
    seg["H_收尾"] = (T - t[i_l3]) if i_l3 else None
    return dict(
        file=os.path.basename(fp), T=T, n=len(rows),
        sp50=st.median(sp), sp90=sorted(sp)[int(len(sp)*0.9)],
        spmax=max(sp), zmin=min(zs), zmax=max(zs),
        bcmin=min(bc), lap1=max(lap1), lap3=max(lap3),
        seg=seg, xend=xs[-1],
        # 绕圈段线速
    )

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    d = pick_dir()
    print("dir:", d)
    fs = sorted(glob.glob(os.path.join(d, "fish_run_log_*.csv")))[-n:]
    res = []
    for fp in fs:
        a = analyze(fp)
        if a:
            res.append(a)
    if not res:
        print("no data"); return
    print("%-28s %6s %5s %6s %6s %5s %6s %5s %5s %5s" % (
        "file", "T", "n", "sp50", "sp90", "zmin", "zmax", "bcmin", "lap1", "lap3"))
    for a in res:
        print("%-28s %6.2f %5d %6.1f %6.1f %5.0f %6.0f %6.1f %5.2f %5.2f" % (
            a["file"][-24:], a["T"], a["n"], a["sp50"], a["sp90"],
            a["zmin"], a["zmax"], a["bcmin"], a["lap1"], a["lap3"]))
    Ts = sorted(a["T"] for a in res)
    print("\n中位 %.2f  最好 %.2f  最差 %.2f  <15.0:%d/%d  <15.5:%d/%d" % (
        st.median(Ts), Ts[0], Ts[-1],
        sum(1 for x in Ts if x < 15.0), len(Ts),
        sum(1 for x in Ts if x < 15.5), len(Ts)))
    print("\n=== 分段中位 ===")
    keys = ["A_起步", "B_绕1", "C_出弯", "D_E_门", "F_G_绕3", "H_收尾"]
    for k in keys:
        vs = [a["seg"][k] for a in res if a["seg"].get(k) is not None]
        if vs:
            print("  %-8s 中位 %5.2f  区间 %5.2f~%5.2f  (n=%d)" % (
                k, st.median(vs), min(vs), max(vs), len(vs)))

main()
