# -*- coding: utf-8 -*-
"""_gt.py <log> [xlo] [xhi] —— dump 过门段：frame,t,x,y,yaw,path_idx,tgt_x,tgt_y,mode,clr"""
import io, sys
f = sys.argv[1]
xlo = float(sys.argv[2]) if len(sys.argv) > 2 else -160.0
xhi = float(sys.argv[3]) if len(sys.argv) > 3 else 360.0
with io.open(f, encoding='utf-8', errors='replace') as fh:
    h = fh.readline().strip().split(',')
    I = {k: h.index(k) for k in ['frame','t_run','x','y','z','yaw_deg','path_idx','tgt_x','tgt_y','mode','body_clear']}
    print('%5s %7s %8s %8s %7s %7s %9s %9s %6s %7s %s' % ('frm','t','x','y','yaw','idx','tgt_x','tgt_y','z','clr','mode'))
    for line in fh:
        p = line.rstrip('\n').split(',')
        if len(p) < len(h): continue
        x = float(p[I['x']])
        if not (xlo <= x <= xhi): continue
        print('%5s %7s %8.1f %8.1f %7.2f %7s %9.1f %9.1f %6s %7.2f %s' % (
            p[I['frame']], p[I['t_run']], x, float(p[I['y']]), float(p[I['yaw_deg']]),
            p[I['path_idx']], float(p[I['tgt_x']]), float(p[I['tgt_y']]),
            p[I['z']], float(p[I['body_clear']]), p[I['mode']]))
