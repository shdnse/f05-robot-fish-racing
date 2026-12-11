# -*- coding: utf-8 -*-
"""_segcmp.py —— 对比"干净局 vs 擦碰局"在【过门后 -> 绕障碍3入口】这一段的逐帧行为。

关键指标：dy = 鱼当前 y - 路径在鱼当前 x 处的 y（负=鱼在路径下方）。
        spd = 平滑速度；clr = 鱼体最小间隙；r3 = 到障碍3柱心的半径。
用法：python _segcmp.py <档案1> <档案2> ... [t0 t1]
输出：auto/_segcmp.txt
"""
import csv
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'runs')
OUT = os.path.join(HERE, 'auto', '_segcmp.txt')


def load():
    p = os.path.join(HERE, 'test-codex2.py')
    src = io.open(p, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'seg', '__file__': p}
    exec(compile(head, p, 'exec'), G)
    return G


def main():
    G = load()
    from bisect import bisect_left
    raw = G['generate_path']()
    pts = [(float(p[0]), float(p[1])) for p in raw]
    xs = [p[0] for p in pts]

    def path_y_at(x):
        if x < xs[0] or x > xs[-1]:
            return float('nan')
        i = bisect_left(xs, x)
        i = max(1, min(i, len(pts) - 1))
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        if x1 == x0:
            return y1
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0)

    args = sys.argv[1:]
    nums = [a for a in args if a.replace('.', '').isdigit()]
    t0, t1 = (float(nums[0]), float(nums[1])) if len(nums) >= 2 else (8.0, 10.4)
    fs = [a for a in args if a not in nums]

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

        def num(r, k, d=float('nan')):
            try:
                return float(r[k])
            except (KeyError, TypeError, ValueError):
                return d

        mcs = [num(r, 'body_clear') for r in rows]
        valid = [v for v in mcs if v == v]
        mn = min(valid) if valid else float('nan')
        nneg = sum(1 for v in valid if v < 0)
        w('')
        w('===== %s =====  最小间隙=%.1fmm  负帧=%d/%d'
          % (os.path.basename(p), mn, nneg, len(rows)))
        w('   %-6s %-6s %-6s %-7s %-6s %-6s %-6s %-6s %-6s %-6s %-6s %-6s'
          % ('t', 'x', 'y', 'path_y', 'dy', 'yaw', 'des', 'err', 'spd',
             'r3', 'clr', 'mode'))
        dxs = []
        for r in rows:
            t = num(r, 't_run')
            if not (t0 <= t <= t1):
                continue
            x, y = num(r, 'x'), num(r, 'y')
            py = path_y_at(x)
            dy = y - py
            dxs.append(num(r, 'clr'))
            w('   %-6.2f %-6.0f %-6.0f %-7.0f %-6.0f %-6.1f %-6.1f %-6.1f '
              '%-6.0f %-6.0f %-6.1f %-6s'
              % (t, x, y, py, dy, num(r, 'yaw_deg'), num(r, 'des_dir_deg'),
                 num(r, 'yaw_err_deg'), num(r, 'speed'),
                 math.hypot(x - 750.0, y), num(r, 'body_clear'),
                 (r.get('mode') or '-')[:6]))
    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    sys.stdout.write('\n'.join(o) + '\nok -> %s\n' % OUT)


if __name__ == '__main__':
    main()
