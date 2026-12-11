# -*- coding: utf-8 -*-
"""_var.py —— 快局 vs 慢局 特征判别。

对每局算一组特征，然后按 T 排序取最快/最慢各 25%，比较特征中位，
并算每个特征与 T 的 Spearman 相关，找出"什么决定快慢"。

用法：python _var.py [tag前缀...]  默认 gy25b..gy25e
"""
import csv, glob, math, os, statistics as st, sys

AUTO = r'C:\Users\Administrator\Desktop\最优\auto'
PREFIX = sys.argv[1:] or ['gy25b', 'gy25c', 'gy25d', 'gy25e']


def fv(r, k, d=float('nan')):
    try:
        return float(r[k])
    except (KeyError, TypeError, ValueError):
        return d


def feats(rows):
    T = fv(rows[-1], 't_run')
    for r in rows:
        if fv(r, 'at_finish', 0) >= 0.5:
            T = fv(r, 't_run'); break
    if not (T == T) or T > 20:
        return None
    ot = 0.0; ol = 0.0; pt = 0.0; pl = 0.0; gt = 0.0
    r1 = []; r3 = []; vlist = []; beta = 0.0
    prev = None
    for r in rows:
        m = r.get('mode')
        t = fv(r, 't_run'); x = fv(r, 'x'); y = fv(r, 'y'); sp = fv(r, 'speed')
        if prev is not None:
            d = math.hypot(x - prev[0], y - prev[1])
            dt = t - prev[2]
            if m == 'orbit':
                ot += dt; ol += d
                if x < -500:
                    r1.append(math.hypot(x + 750, y))
                elif x > 480:
                    r3.append(math.hypot(x - 750, y))
                if d > 0 and dt > 0:
                    vlist.append(d / dt)
            elif m == 'gate':
                gt += dt
            else:
                pt += dt; pl += d
        prev = (x, y, t)
    clr = [fv(r, 'body_clear') for r in rows]
    clr = [c for c in clr if c == c]
    zs = [fv(r, 'z') for r in rows]
    yaw = [abs(fv(r, 'yaw_deg')) for r in rows
           if r.get('mode') == 'gate' and -100 <= fv(r, 'x') <= 100]
    roll = [abs(fv(r, 'roll_deg')) for r in rows]
    return dict(
        T=T, ot=ot, ol=ol, pt=pt, pl=pl, gt=gt,
        ov=(ol / ot if ot else float('nan')),
        R1=(st.median(r1) if r1 else float('nan')),
        R3=(st.median(r3) if r3 else float('nan')),
        clr=(min(clr) if clr else float('nan')),
        zr=(max(zs) - min(zs)),
        gyaw=(max(yaw) if yaw else float('nan')),
        roll=(max(roll) if roll else float('nan')),
        lap=(fv(rows[-1], 'lap1') + fv(rows[-1], 'lap3')),
    )


recs = []
for pfx in PREFIX:
    for f in glob.glob(os.path.join(AUTO, 'log_%s*.csv' % pfx)):
        rows = list(csv.DictReader(open(f, encoding='utf-8-sig', errors='ignore')))
        if not rows:
            continue
        d = feats(rows)
        if d:
            recs.append((os.path.basename(f), d))

# 去重：gy25b 前缀下若也匹配到 gy25（不会），简单按 (T 舍入, 特征) 去重
seen = set(); uniq = []
for nm, d in recs:
    key = (round(d['T'], 2), round(d['ol']), round(d['pl']))
    if key in seen:
        continue
    seen.add(key); uniq.append((nm, d))
recs = uniq

recs.sort(key=lambda x: x[1]['T'])
N = len(recs)
print('有效局 %d' % N)
if N < 8:
    sys.exit(0)

k = max(3, N // 4)
fast = [d for _, d in recs[:k]]
slow = [d for _, d in recs[-k:]]
print('\n=== 最快 %d 局 vs 最慢 %d 局（中位）===' % (k, k))
keys = ['T', 'pt', 'pl', 'gt', 'ot', 'ol', 'ov', 'R1', 'R3', 'clr', 'zr', 'gyaw', 'roll', 'lap']
print('  %-6s %10s %10s %10s' % ('feat', 'fast', 'slow', 'diff'))
for kk in keys:
    a = st.median([d[kk] for d in fast if d[kk] == d[kk]])
    b = st.median([d[kk] for d in slow if d[kk] == d[kk]])
    print('  %-6s %10.2f %10.2f %10.2f' % (kk, a, b, a - b))

# Spearman 相关（用秩）
def spearman(fk):
    xs = [(d[fk], d['T']) for _, d in recs if d[fk] == d[fk]]
    n = len(xs)
    if n < 5:
        return float('nan')
    def rank(vals):
        order = sorted(range(n), key=lambda i: vals[i])
        rk = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0 + 1
            for m in range(i, j + 1):
                rk[order[m]] = avg
            i = j + 1
        return rk
    rx = rank([a for a, _ in xs]); ry = rank([b for _, b in xs])
    mx = sum(rx) / n; my = sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    den = math.sqrt(sum((rx[i] - mx) ** 2 for i in range(n)) *
                    sum((ry[i] - my) ** 2 for i in range(n)))
    return num / den if den else float('nan')

print('\n=== 与 T 的 Spearman 相关（|ρ| 大 ⇒ 与快慢强相关）===')
cors = [(kk, spearman(kk)) for kk in keys if kk != 'T']
cors.sort(key=lambda x: -abs(x[1]))
for kk, c in cors:
    print('  %-6s ρ=%+.3f' % (kk, c))
