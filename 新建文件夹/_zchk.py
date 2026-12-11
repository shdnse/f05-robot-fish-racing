# -*- coding: utf-8 -*-
"""_zchk.py —— 统计跑次档案里的泳层(z)极差与最小间隙，判断 z 失控是否是新现象。

用法：python _zchk.py [起始时间戳] [结束时间戳]
输出：auto/_zchk.txt
"""
import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'runs')
OUT = os.path.join(HERE, 'auto', '_zchk.txt')

SINCE = sys.argv[1] if len(sys.argv) > 1 else ''
UNTIL = sys.argv[2] if len(sys.argv) > 2 else ''


def main():
    fs = sorted(f for f in os.listdir(RUNS)
                if f.startswith('fish_run_log_') and f.endswith('.csv'))
    if SINCE:
        fs = [f for f in fs if f >= 'fish_run_log_' + SINCE]
    if UNTIL:
        fs = [f for f in fs if f <= 'fish_run_log_' + UNTIL]

    o = []
    w = o.append
    w('%-22s %-8s %-8s %-9s %-8s %-8s %-7s' % (
        'archive', 'z_lo', 'z_hi', 'z_span', 'min_clr', 'neg', 'T_end'))
    nz = 0
    nneg = 0
    n = 0
    for f in fs:
        p = os.path.join(RUNS, f)
        try:
            with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
                rows = list(csv.DictReader(fh))
        except Exception:
            continue
        if not rows:
            continue

        def num(r, k, d=float('nan')):
            try:
                return float(r[k])
            except (KeyError, TypeError, ValueError):
                return d
        zs = [num(r, 'z') for r in rows]
        zs = [v for v in zs if v == v]
        cl = [num(r, 'body_clear') for r in rows]
        cl = [v for v in cl if v == v]
        if not zs or not cl:
            continue
        n += 1
        span = max(zs) - min(zs)
        neg = sum(1 for v in cl if v < 0)
        if span > 60.0:
            nz += 1
        if neg > 0:
            nneg += 1
        w('%-22s %-8.0f %-8.0f %-9.0f %-8.1f %-8d %-7.2f' % (
            f[-19:-4], min(zs), max(zs), span, min(cl), neg,
            num(rows[-1], 't_run')))
    w('')
    w('共 %d 局；z 极差>60mm 的局: %d (%.0f%%)；有负帧的局: %d (%.0f%%)'
      % (n, nz, 100.0 * nz / max(1, n), nneg, 100.0 * nneg / max(1, n)))
    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    sys.stdout.write('\n'.join(o) + '\nok -> %s\n' % OUT)


if __name__ == '__main__':
    main()
