#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_final2.py — 2026-10-05 全部实机数据统一分析
数据源（权威）：
  ① Scripts/project1.csv —— 官方成绩表（Oct 5, 2026）
  ② auto/archive_*     —— runs/ 逐帧档案（按批次分目录）
"""
import re, csv, glob, os, statistics

BASE = os.path.dirname(os.path.abspath(__file__))

def load_official(day='Oct 5, 2026'):
    T = []
    p = os.path.join(BASE, 'Scripts', 'project1.csv')
    for line in open(p, encoding='utf-8-sig', errors='replace'):
        line = line.replace('\ufeff', '').strip()
        if day not in line:
            continue
        parts = line.split(',')
        m = re.match(r'(\d+):(\d+\.\d+)', parts[1].strip())
        if not m:
            continue
        T.append(int(m.group(1)) * 60 + float(m.group(2)))
    return sorted(T)

def load_arch(d):
    T = []
    for p in glob.glob(os.path.join(BASE, 'auto', d, '*.csv')):
        last = None
        with open(p, encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                try:
                    last = float(r['t_run'])
                except Exception:
                    pass
        if last:
            T.append(last)
    return sorted(T)

def rate(T, th):
    return 100.0 * sum(1 for t in T if t <= th) / len(T) if T else 0.0

def report(lab, T):
    if not T:
        print('%-22s <empty>' % lab); return
    n = len(T)
    print('%-22s n=%4d  best %5.2f  med %5.2f  worst %5.2f' % (lab, n, T[0], statistics.median(T), T[-1]))
    print('     ' + '  '.join('<=%.1f %5.1f%%' % (th, rate(T, th))
                              for th in (14.6, 15.0, 15.5, 16.0, 18.0, 20.0)))

def yaw0(T_dir):
    r = []
    for p in glob.glob(os.path.join(BASE, 'auto', T_dir, '*.csv')):
        vs = []
        with open(p, encoding='utf-8-sig') as f:
            for x in csv.DictReader(f):
                try:
                    t = float(x['t_run'])
                    if 0.8 <= t <= 1.2:
                        vs.append(float(x['yaw_deg']))
                except Exception:
                    pass
        if len(vs) >= 5:
            r.append(statistics.median(vs))
    return r

if __name__ == '__main__':
    print('=' * 78)
    print('【一】官方成绩表 Oct 5, 2026（全部实机，含所有实验）')
    print('=' * 78)
    report('OFFICIAL Oct5', load_official())
    print()
    print('=' * 78)
    print('【二】各实验批次（runs 档案）')
    print('=' * 78)
    for d in ('archive_cl20c', 'archive_rd2', 'archive_rdp1', 'archive_rdh',
              'archive_rd1a', 'archive_rd2f', 'archive_freshr', 'archive_ctrl0',
              'archive_rd5n', 'archive_rd5a'):
        report(d, load_arch(d))
    print()
    print('=' * 78)
    print('【三】起步 yaw0（t∈[0.8,1.2] 中位）—— 批质量代理指标')
    print('=' * 78)
    for d in ('archive_cl20c', 'archive_rd2', 'archive_rdp1', 'archive_rdh',
              'archive_freshr', 'archive_ctrl0'):
        y = yaw0(d)
        if y:
            print('%-22s n=%3d  yaw0 med %.2f  std %.3f  >21: %d(%.1f%%)'
                  % (d, len(y), statistics.median(y), statistics.pstdev(y),
                     sum(1 for v in y if v > 21), 100.0 * sum(1 for v in y if v > 21) / len(y)))
