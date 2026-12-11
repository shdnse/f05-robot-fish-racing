# -*- coding: utf-8 -*-
import io, sys
f = sys.argv[1]; lo = int(sys.argv[2]); hi = int(sys.argv[3])
with io.open(f, encoding='utf-8', errors='replace') as fh:
    h = fh.readline().strip().split(',')
    K = ['frame','t_run','x','y','z','yaw_deg','roll_deg','speed','mode',
         'd_obs1','d_gateU','d_gateL','d_obs3','body_clear']
    I = {k: h.index(k) for k in K}
    print('%4s %6s %7s %7s %6s %7s %7s %6s %-5s %8s %8s %8s %8s %7s' % tuple(K))
    for line in fh:
        p = line.rstrip('\n').split(',')
        if len(p) < len(h): continue
        try: fr = int(p[I['frame']])
        except Exception: continue
        if not (lo <= fr <= hi): continue
        print('%4s %6s %7s %7s %6s %7s %7s %6s %-5s %8s %8s %8s %8s %7s' % tuple(p[I[k]] for k in K))
