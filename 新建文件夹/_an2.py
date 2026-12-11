# -*- coding: utf-8 -*-
"""按 mode 统计耗时/路径长/平均速度 + 关键事件分段。只读。"""
import csv, os, sys, math, glob, statistics as st

CAND = [r"C:\Users\Administrator\Desktop\最优\runs",
        r"C:\Users\Administrator\Desktop\优代码\新建文件夹\runs"]

def pick_dir():
    for d in CAND:
        if os.path.isdir(d) and glob.glob(os.path.join(d, "fish_run_log_*.csv")):
            return d
    return None

def f(row, k, d=0.0):
    try:
        return float(row.get(k, "") or 0.0)
    except Exception:
        return d

def analyze(fp):
    rows = list(csv.DictReader(open(fp, encoding="utf-8-sig")))
    if len(rows) < 40:
        return None
    t = [f(r, "t_run") for r in rows]
    T = t[-1]
    xs = [f(r, "x") for r in rows]
    ys = [f(r, "y") for r in rows]
    sp = [f(r, "speed") for r in rows]
    bc = [f(r, "body_clear") for r in rows]
    zs = [f(r, "z") for r in rows]
    modes = [r["mode"] for r in rows]
    # 路径长 & 各 mode 耗时/长度
    per = {}
    Ltot = 0.0
    for i in range(1, len(rows)):
        d = math.hypot(xs[i] - xs[i-1], ys[i] - ys[i-1])
        Ltot += d
        m = modes[i]
        p = per.setdefault(m, {"t": 0.0, "L": 0.0, "n": 0})
        dt = t[i] - t[i-1]
        p["t"] += dt; p["L"] += d; p["n"] += 1
    # 事件计时
    def idx(pred, start=0):
        for i in range(start, len(rows)):
            if pred(rows[i]):
                return i
        return None
    ev = {}
    i_l1 = idx(lambda r: abs(f(r, "lap1")) >= 0.95)
    i_x0 = idx(lambda r: f(r, "x") > 0)
    i_gate = idx(lambda r: f(r, "gate_pass") >= 1)
    i_r3 = idx(lambda r: f(r, "d_obs3") < 330)
    i_l3 = idx(lambda r: abs(f(r, "lap3")) >= 1.90)
    ev["到绕1达标"] = t[i_l1] if i_l1 else None
    ev["到x>0"] = t[i_x0] if i_x0 else None
    ev["到过门"] = t[i_gate] if i_gate else None
    ev["到进绕3"] = t[i_r3] if i_r3 else None
    ev["到绕3达标"] = t[i_l3] if i_l3 else None
    segs = {}
    def sub(a, b):
        ia, ib = ev.get(a), ev.get(b)
        return (ib - ia) if (ia is not None and ib is not None) else None
    segs["起步→绕1达标"] = ev["到绕1达标"]
    segs["绕1达标→过门"] = sub("到绕1达标", "到过门")
    segs["过门→进绕3"] = sub("到过门", "到进绕3")
    segs["绕3全程"] = sub("到进绕3", "到绕3达标")
    return dict(file=os.path.basename(fp), T=T, L=Ltot, vavg=Ltot/T,
                sp50=st.median(sp), spmax=max(sp), bcmin=min(bc),
                zmin=min(zs), zmax=max(zs),
                lap1=abs(f(rows[-1], "lap1")), lap3=abs(f(rows[-1], "lap3")),
                per=per, ev=ev, segs=segs, modes=modes, xs=xs, xend=xs[-1])

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    d = pick_dir(); print("dir:", d)
    fs = sorted(glob.glob(os.path.join(d, "fish_run_log_*.csv")))[-n:]
    res = [a for a in (analyze(fp) for fp in fs) if a]
    if not res: print("no data"); return
    print("%-20s %6s %6s %6s %6s %6s %6s %6s" % (
        "file", "T", "L", "vavg", "sp50", "spmax", "bcmin", "xend"))
    for a in res:
        print("%-20s %6.2f %6.0f %6.1f %6.1f %6.1f %6.1f %6.0f" % (
            a["file"][-19:], a["T"], a["L"], a["vavg"], a["sp50"], a["spmax"], a["bcmin"], a["xend"]))
    Ts = sorted(a["T"] for a in res)
    print("\n中位 %.2f 最好 %.2f 最差 %.2f | vavg中位 %.1f | L中位 %.0f" % (
        st.median(Ts), Ts[0], Ts[-1],
        st.median([a["vavg"] for a in res]), st.median([a["L"] for a in res])))
    print("\n=== 分段（中位） ===")
    for k in ["起步→绕1达标", "绕1达标→过门", "过门→进绕3", "绕3全程"]:
        vs = [a["segs"][k] for a in res if a["segs"].get(k) is not None]
        if vs: print("  %-14s %5.2f  (%5.2f~%5.2f, n=%d)" % (k, st.median(vs), min(vs), max(vs), len(vs)))
    print("\n=== 按 mode 用时/长度/速度（中位） ===")
    for m in ["path", "gate", "orbit"]:
        tt = [a["per"].get(m, {}).get("t", 0) for a in res]
        LL = [a["per"].get(m, {}).get("L", 0) for a in res]
        vv = [a["per"][m]["L"]/a["per"][m]["t"] for a in res if a["per"].get(m, {}).get("t", 0) > 0.2]
        print("  %-6s t=%5.2f  L=%6.0f  v=%5.1f" % (
            m, st.median(tt), st.median(LL), st.median(vv) if vv else 0))

main()
