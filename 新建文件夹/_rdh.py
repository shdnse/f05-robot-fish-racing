import csv, glob, os, statistics, sys

def rep(d):
    if not os.path.isdir('auto/%s' % d):
        print('%-16s <none>' % d); return
    T = []; R2 = []; sat = 0; tot = 0
    for p in glob.glob('auto/%s/*.csv' % d):
        last = None; mx = 0.0
        with open(p, encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                try:
                    last = float(r['t_run'])
                    v = abs(float(r['roll_deg'])); x = float(r['x'])
                    dl = abs(float(r['wing_l']) - float(r['wing_r']))
                except: continue
                tot += 1
                if dl >= 11.99: sat += 1
                if 400 <= x <= 1100: mx = max(mx, v)
        if last: T.append(last); R2.append(mx)
    if not T: print('%-16s <empty>' % d); return
    T.sort(); n = len(T)
    print('%-16s n=%3d med %.2f best %.2f worst %.2f  <=14.6 %.1f%%  <=15.0 %.1f%%  <=15.5 %.1f%%'
          % (d, n, statistics.median(T), T[0], T[-1],
             100.0*sum(1 for t in T if t <= 14.6)/n,
             100.0*sum(1 for t in T if t <= 15.0)/n,
             100.0*sum(1 for t in T if t <= 15.5)/n))
    print('   绕3 roll max med %.2f max %.2f  | 饱和(MAX12) %.1f%%' % (
        statistics.median(R2), max(R2), 100.0*sat/tot if tot else 0))

for d in (sys.argv[1:] or []):
    rep(d)
