# -*- coding: utf-8 -*-
import io, sys
f = sys.argv[1]; lo = int(sys.argv[2]); hi = int(sys.argv[3])
with io.open(f, encoding='utf-8', errors='replace') as fh:
    h = fh.readline().strip().split(',')
    K = ['frame','t_run','x','y','z','yaw_deg','pitch_deg','roll_deg','speed','mode',
         'tail_cmd','wing_l','wing_r','wing_angle','body_clear','path_idx']
    I = {k: h.index(k) for k in K}
    print('%4s %6s %7s %7s %6s %7s %7s %7s %6s %-6s %7s %6s %6s %7s %7s %5s' % tuple(K))
    for line in fh:
        p = line.rstrip('\n').split(',')
        if len(p) < len(h): continue
        try: fr = int(p[I['frame']])
        except Exception: continue
        if not (lo <= fr <= hi): continue
        print('%4s %6s %7s %7s %6s %7s %7s %7s %6s %-6s %7s %6s %6s %7s %7s %5s' % tuple(p[I[k]] for k in K))
