# -*- coding: utf-8 -*-
"""_nomclr.py —— 标称余量复核：假设鱼**完美贴线**（位置=路径点、航向=路径切向），
沿全程算一遍机体对四根柱的最小有符号间隙。

用途：任何改动 PATH_A / PATH_B / 半径后，先用它确认没有产生新的"贴柱点"。
（这是唯一可信的离线检查手段：几何不变则余量可离线算；动力学不做结论。）

用法：python _nomclr.py            # 当前配置
      python _nomclr.py 290        # 临时把 PATH_A 改成 290 对照
输出：auto/_nomclr.txt
"""
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_nomclr.txt')


def load(path=None):
    p = path or os.path.join(HERE, 'test-codex2.py')
    src = io.open(p, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'geom', '__file__': p}
    exec(compile(head, p, 'exec'), G)
    return G


def main():
    G = load()
    if len(sys.argv) > 1:
        G['PATH_A'] = float(sys.argv[1])
    if len(sys.argv) > 2:
        G['ORBIT_R'] = float(sys.argv[2])
    A = G['PATH_A']
    OR_ = G['ORBIT_R']
    pts_list = [(-1250.0, 0.0, 0.0, 0),
                (-750.0, 0.0, OR_, G['PATH_CIRCLES1']),
                (-A, G['PATH_R2'], G['PATH_R2'], 0),
                (G['PATH_B'], G['PATH_R3'], G['PATH_R3'], 0),
                (750.0, 0.0, OR_, G['PATH_CIRCLES3']),
                (1250.0, 0.0, 0.0, 0)]
    d = G['Dubins'](pts_list, 'LRLLRR')
    pts = d.sample_path_points(step=8)
    bc = G['body_clearance']

    worst = (1e18, None, None)
    rows = []
    for i, p in enumerate(pts):
        x, y = p[0], p[1]
        j = min(i + 1, len(pts) - 1)
        yaw = math.atan2(pts[j][1] - y, pts[j][0] - x)   # body_clearance 要**弧度**
        c = bc(x, y, yaw)
        rows.append((x, y, c))
        if c < worst[0]:
            worst = (c, x, y)

    # 分段统计：绕1 / 过门走廊 / 绕3
    def segmin(a, b):
        v = [(c, x, y) for (x, y, c) in rows if a <= x <= b]
        return min(v) if v else (float('nan'), float('nan'), float('nan'))

    o = []
    w = o.append
    w('===== 标称余量（完美贴线）PATH_A=%.0f PATH_B=%.0f R2=%.0f R3=%.0f ====='
      % (A, G['PATH_B'], G['PATH_R2'], G['PATH_R3']))
    w('  全程最小间隙 %.1f mm @ (%.0f, %.0f)' % worst)
    for name, a, b in [('绕障碍1区 x∈[-1000,-500]', -1000, -500),
                       ('进柱前 x∈[-450,-100]', -450, -100),
                       ('门柱区 x∈[-100,100]', -100, 100),
                       ('过门后 x∈[100,600]', 100, 600),
                       ('绕障碍3区 x∈[600,900]', 600, 900)]:
        c, x, y = segmin(a, b)
        w('  %-24s 最小 %7.1f mm @ (%.0f, %.0f)' % (name, c, x, y))
    w('')
    w('  ★ 对照（同法算 PATH_A=290）：')
    G['PATH_A'] = 290.0
    pts2 = G['Dubins']([(-1250.0, 0.0, 0.0, 0),
                        (-750.0, 0.0, OR_, G['PATH_CIRCLES1']),
                        (-290.0, G['PATH_R2'], G['PATH_R2'], 0),
                        (G['PATH_B'], G['PATH_R3'], G['PATH_R3'], 0),
                        (750.0, 0.0, OR_, G['PATH_CIRCLES3']),
                        (1250.0, 0.0, 0.0, 0)], 'LRLLRR').sample_path_points(step=8)
    worst2 = (1e18, None, None)
    for i, p in enumerate(pts2):
        j = min(i + 1, len(pts2) - 1)
        yaw = math.atan2(pts2[j][1] - p[1], pts2[j][0] - p[0])   # 弧度
        c = bc(p[0], p[1], yaw)
        if c < worst2[0]:
            worst2 = (c, p[0], p[1])
    w('     PATH_A=290 全程最小间隙 %.1f mm @ (%.0f, %.0f)' % worst2)

    txt = '\n'.join(o)
    try:
        io.open(OUT, 'w', encoding='utf-8').write(txt + '\n')
    except Exception:
        pass
    print(txt)


if __name__ == '__main__':
    main()
