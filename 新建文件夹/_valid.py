#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_valid.py — 按"真正完赛"过滤后的批次统计
完赛判据：lap3 >= 1.9（绕障碍3两圈完成）。排除仿真器早退/异常局。
"""
import csv, glob, os, statistics, sys

BASE = os.path.dirname(os.path.abspath(__file__))

def run_info(p):
    rows = []
    with open(p, encoding='utf-8-sig') as f:
        for x in csv.DictReader(f):
            rows.append(x)
    if len(rows) < 300:
        return None
    try:
        lastx = float(rows[-1]['x'])
        t = float(rows[-1]['t_run'])
    except Exception:
        return None
    return lastx, t

def report(d):
    T = []; inv = 0; early = 0
    for p in glob.glob(os.path.join(BASE, 'auto', d, '*.csv')):
        info = run_info(p)
        if info is None:
            inv += 1; continue
        lastx, t = info
        # 有效完赛：末帧 x 落在"绕3 完成、终点前一瞬"的窗口
        if not (480.0 <= lastx <= 640.0):
            early += 1
            continue
        T.append(t)
    T.sort()
    if not T:
        print('%-18s <no valid>' % d); return
    n = len(T)
    print('%-18s 有效%3d 早退%2d 太短%d | med %5.2f best %5.2f worst %5.2f | '
          '<=14.6 %5.1f%% <=15.0 %5.1f%% <=15.5 %5.1f%% <=16 %5.1f%%'
          % (d, n, early, inv, statistics.median(T), T[0], T[-1],
             100.0*sum(1 for t in T if t <= 14.6)/n,
             100.0*sum(1 for t in T if t <= 15.0)/n,
             100.0*sum(1 for t in T if t <= 15.5)/n,
             100.0*sum(1 for t in T if t <= 16.0)/n))

if __name__ == '__main__':
    for d in (sys.argv[1:] or sorted(os.path.basename(x) for x in glob.glob(os.path.join(BASE, 'auto', 'archive_*')))):
        report(d)
