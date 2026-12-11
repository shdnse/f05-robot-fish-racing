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
    if o: recs.append(o)
recs.sort(key=lambda x: x[1])
recs = recs[:8]  # 最快 8 局
print("用最快 %d 局测 ω / R" % len(recs))

COLS = [(-750.0, 0.0), (750.0, 0.0)]
om = []; rr = []; vit = []
for rows, T in recs:
    prev = None
    for row in rows:
        if row["mode"] != "orbit":
            prev = None; continue
        t = float(row["t_run"]); x = float(row["x"]); y = float(row["y"]); sp = float(row["speed"])
        # 最近柱
        cx, cy = min(COLS, key=lambda c: math.hypot(x - c[0], y - c[1]))
        dx, dy = x - cx, y - cy
        r = math.hypot(dx, dy)
        if prev is not None:
            px, py, pt = prev
            pdx, pdy = px - cx, py - cy
            a1 = math.atan2(pdy, pdx); a2 = math.atan2(dy, dx)
            da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
            dt = t - pt
            if dt > 1e-4 and 120 < r < 320:
                om.append(abs(da) / dt * 180.0 / math.pi)
                rr.append(r)
                vit.append(sp)
        prev = (x, y, t)

om.sort(); rr.sort(); vit.sort()
def pct(a, p): return a[min(len(a)-1, int(len(a)*p))]
print("orbit 有效帧 n=%d" % len(om))
print("  ω(deg/s)  p10=%.0f p50=%.0f p90=%.0f  max=%.0f" % (pct(om,.1), pct(om,.5), pct(om,.9), om[-1]))
print("  R(mm)     p10=%.0f p50=%.0f p90=%.0f" % (pct(rr,.1), pct(rr,.5), pct(rr,.9)))
print("  v(mm/s)   p50=%.0f" % pct(vit,.5))
w = pct(om,.5)*math.pi/180.0
R = pct(rr,.5)
print("  ⇒ ω*R = %.0f mm/s（当前 orbit 均速 368）" % (w*R))
print("  ⇒ 单圈 2π/ω = %.2fs" % (2*math.pi/w))
