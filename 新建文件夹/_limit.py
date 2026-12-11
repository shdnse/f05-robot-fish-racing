import os, csv, glob, math, statistics as st

RUNS = "runs"
files = sorted(glob.glob(os.path.join(RUNS, "fish_run_log_20261002_*.csv")))

def load(f):
    with open(f, newline="") as fh:
        r = list(csv.DictReader(fh))
    if not r: return None
    T = float(r[-1]["t_run"])
    for row in r:
        if float(row.get("at_finish", 0)) >= 0.5:
            T = float(row["t_run"]); break
    return r, T

recs = []
for f in files:
    o = load(f)
    if o: recs.append((f, o[0], o[1]))

# 逐局分段
def seg(rows):
    L = 0.0; seg_t = {}; seg_l = {}
    prev = None; a4 = None
    for row in rows:
        t = float(row["t_run"]); x = float(row["x"]); y = float(row["y"]); sp = float(row["speed"]); m = row["mode"]
        if prev is not None:
            d = math.hypot(x - prev[0], y - prev[1]); L += d
            seg_l[m] = seg_l.get(m, 0.0) + d
        seg_t[m] = seg_t.get(m, 0.0) + (t - prev[2] if prev else 0.0)
        prev = (x, y, t)
        if a4 is None and sp >= 400: a4 = t
    return L, seg_t, seg_l, a4

data = []
for f, r, T in recs:
    L, stt, sl, a4 = seg(r)
    data.append(dict(f=f, T=T, L=L, t=stt, l=sl, a4=a4))

data.sort(key=lambda d: d["T"])
print("最快 8 局：")
print("  T     总长  path(t/mm)  gate(t/mm)  orbit(t/mm)  t400")
for d in data[:8]:
    def g(k):
        return (d["t"].get(k, 0), d["l"].get(k, 0))
    p, gt, o = g("path"), g("gate"), g("orbit")
    print("  %.2f  %4.0f  %.2f/%4.0f  %.2f/%3.0f  %.2f/%4.0f  %.2f" %
          (d["T"], d["L"], p[0], p[1], gt[0], gt[1], o[0], o[1], d["a4"] or -1))

fast = data[:8]
print("\n最快 8 局的 分段中位：")
for k in ["path", "gate", "orbit"]:
    tt = [d["t"].get(k, 0) for d in fast]; ll = [d["l"].get(k, 0) for d in fast]
    print("  %-5s t=%.2f  l=%.0f  v=%.1f" % (k, st.median(tt), st.median(ll), st.median(ll)/st.median(tt)))
print("  起步到400mm/s t400 中位 %.2f (最快 %.2f)" % (st.median([d['a4'] for d in fast if d['a4']]), min([d['a4'] for d in fast if d['a4']])))
print("  总长中位 %.0f" % st.median([d["L"] for d in fast]))

# 全局各段最快
print("\n各段全局极限（单段最小用时）：")
for k in ["path", "gate", "orbit"]:
    tt = [d["t"].get(k, 0) for d in data if d["t"].get(k, 0) > 0]
    print("  %-5s min t=%.2f  中位=%.2f" % (k, min(tt), st.median(tt)))
