# -*- coding: utf-8 -*-
"""把"进走廊→穿门柱"这段的逐帧 yaw / y / 间隙 摊开，看震荡到底从哪一帧起。

用法：python _yawseq.py G4801 G48015 KD051
输出：auto/_yawseq.txt
"""
import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto')
tags = sys.argv[1:] or ['G4801', 'G48015']
lines = []


def P(s=''):
    lines.append(s)


def fv(r, k, d=float('nan')):
    try:
        return float(r[k])
    except Exception:
        return d


for tag in tags:
    p = os.path.join(OUT, 'log_%s.csv' % tag)
    if not os.path.exists(p):
        P('!! 缺档案 %s' % p)
        continue
    with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
        rows = list(csv.DictReader(fh))
    P('===== %s =====' % tag)
    P('   t_run    x       y      z    yaw   yaw_err  mode   clr')
    prev_mode = None
    for r in rows:
        x = fv(r, 'x')
        if not (-340.0 <= x <= 180.0):
            continue
        m = r.get('mode')
        mark = ''
        if m != prev_mode:
            mark = '  <== mode %s->%s' % (prev_mode, m)
            prev_mode = m
        cl = fv(r, 'body_clear')
        warn = '  **' if cl < -2.0 else ('  !' if cl < 12.0 else '')
        P('  %5.2f %7.1f %6.1f %5.0f %6.1f %7.1f   %-5s %6.1f%s%s'
          % (fv(r, 't_run'), x, fv(r, 'y'), fv(r, 'z'), fv(r, 'yaw_deg'),
             fv(r, 'yaw_err_deg'), m, cl, warn, mark))
    P()

txt = '\n'.join(lines)
try:
    with io.open(os.path.join(OUT, '_yawseq.txt'), 'w', encoding='utf-8') as fh:
        fh.write(txt + '\n')
except Exception:
    pass
print(txt)
