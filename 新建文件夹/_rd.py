#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_rd.py — ROLL_DAMP 批次总账：T 分布 + roll 抑制 + 差动饱和率"""
import csv, glob, statistics, sys, os

def load_times(d):
    T = []
    for p in glob.glob('auto/%s/*.csv' % d):
        last = None
        with open(p, encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                try: last = float(r['t_run'])
                except: pass
        if last: T.append(last)
    return sorted(T)

def roll_profile(d):
    R2 = []; sat = 0; tot = 0; diffs = []
    for p in glob.glob('auto/%s/*.csv' % d):
        mx = 0.0; n = 0
        with open(p, encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                try:
                    v = abs(float(r['roll_deg'])); x = float(r['x'])
                    dl = abs(float(r['wing_l']) - float(r['wing_r']))
                except: continue
                tot += 1
                diffs.append(dl)
                if dl >= 5.99: sat += 1
                if 500 <= x <= 1050: mx = max(mx, v)
        R2.append(mx)
    return R2, (100.0*sat/tot if tot else 0), (statistics.median(diffs) if diffs else 0)

def o3min(d):
    v = []
    for p in glob.glob('auto/%s/*.csv' % d):
        sp = []
        with open(p, encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                try:
                    if float(r['x']) > 500 and float(r['lap3']) < 1.0:
                        sp.append(float(r['speed']))
                except: pass
        if sp: v.append(min(sp))
    return sorted(v)

def rep(d):
    if not os.path.isdir('auto/%s' % d):
        print('%-18s <无此目录>' % d); return
    T = load_times(d)
    if not T:
        print('%-18s <空>' % d); return
    n = len(T)
    R2, sat, dm = roll_profile(d)
    o3 = o3min(d)
    print('%-18s n=%3d  med %5.2f  best %5.2f  worst %5.2f' % (d, n, statistics.median(T), T[0], T[-1]))
    line = '   '
    for th in (14.6, 15.0, 15.5, 16.0):
        line += '<=%.1f %5.1f%%  ' % (th, 100.0*sum(1 for t in T if t <= th)/n)
    print(line)
    if R2:
        print('   绕3|roll|max med %.3f max %.2f | 差动中位 %.2f 饱和率 %.1f%%' % (
            statistics.median(R2), max(R2), dm, sat))
    if o3:
        print('   绕3圈1 spmin med %.0f min %.0f  <265 %d/%d' % (
            statistics.median(o3), o3[0], sum(1 for x in o3 if x < 265), len(o3)))

if __name__ == '__main__':
    for d in (sys.argv[1:] or ['archive_cl20c', 'archive_rd2f']):
        rep(d)
