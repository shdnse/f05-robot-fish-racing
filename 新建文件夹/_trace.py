# -*- coding: utf-8 -*-
"""_trace.py —— 摊开某局的逐帧轨迹（用于对比"擦碰局 vs 干净局"）。

用法：python _trace.py <档案名> [t0] [t1]
"""
import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'runs')
OUT = os.path.join(HERE, 'auto', '_trace.txt')

COLS = ['t_run', 'x', 'y', 'mode', 'path_idx', 'yaw_deg', 'des_dir_deg',
        'yaw_err_deg', 'speed', 'tgt_x', 'tgt_y', 'd_obs3', 'body_clear',
        'lap3', 'tail_cmd']


def main():
    fs = sys.argv[1:]
    t0 = 8.0
    t1 = 10.6
    nums = [a for a in fs if a.replace('.', '').isdigit()]
    if nums:
        t0, t1 = float(nums[0]), float(nums[1])
        fs = [a for a in fs if a not in nums]

    o = []
    w = o.append
    for f in fs:
        p = os.path.join(RUNS, f)
        if not os.path.exists(p):
            cand = [x for x in os.listdir(RUNS) if f in x]
            if not cand:
                w('没找到 %s' % f)
                continue
            p = os.path.join(RUNS, cand[0])
        with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
            rows = list(csv.DictReader(fh))
        w('')
        w('===== %s （共 %d 帧）=====' % (os.path.basename(p), len(rows)))

        def num(r, k, d=float('nan')):
            try:
                return float(r[k])
            except (KeyError, TypeError, ValueError):
                return d

        # 找 mode 切换点
        prev = None
        for r in rows:
            m = r.get('mode')
            if m != prev:
                w('   >> mode ↑ %-6s @ t=%.2f x=%.0f y=%.0f idx=%s'
                  % (m, num(r, 't_run'), num(r, 'x'), num(r, 'y'),
                     r.get('path_idx')))
                prev = m
        w('')
        w('   %-6s %-6s %-6s %-6s %-6s %-6s %-7s %-6s %-6s %-6s %-7s %-6s %-6s'
          % ('t', 'x', 'y', 'mode', 'idx', 'yaw', 'des', 'err', 'spd',
             'tgt_x', 'tgt_y', 'd_o3', 'clr'))
        for r in rows:
            t = num(r, 't_run')
            if not (t0 <= t <= t1):
                continue
            w('   %-6.2f %-6.0f %-6.0f %-6s %-6.0f %-6.1f %-7.1f %-6.1f %-6.0f '
              '%-6.0f %-7.0f %-6.0f %-6.1f'
              % (t, num(r, 'x'), num(r, 'y'), r.get('mode') or '-',
                 num(r, 'path_idx'), num(r, 'yaw_deg'), num(r, 'des_dir_deg'),
                 num(r, 'yaw_err_deg'), num(r, 'speed'), num(r, 'tgt_x'),
                 num(r, 'tgt_y'), num(r, 'd_obs3'), num(r, 'body_clear')))

    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    print('ok ->', OUT)


if __name__ == '__main__':
    main()
