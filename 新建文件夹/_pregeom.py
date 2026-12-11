# -*- coding: utf-8 -*-
"""_pregeom.py —— 离线扫描 PATH_A：过门直线段（两过渡圆公切线 y=0）到底从哪开始？

背景：过门直线段 = 过渡圆A(圆心(-PATH_A, PATH_R2), r=PATH_R2) 与
      过渡圆B(圆心( PATH_B, PATH_R3), r=PATH_R3) 的内公切线 y=0。
      切点 x = -PATH_A 与 +PATH_B ⇒ 直线段长度 = PATH_A + PATH_B。
      门柱占 x∈[-100,100]，所以"进柱前的对齐距离" = PATH_A + (-100) 的绝对值
      ≈ PATH_A - 100（自 x=-PATH_A 起算到 x=-100）。
      → 想给鱼更多摆正姿态的距离，就要**加大 PATH_A**。

本脚本离线跑 generate_path()（不碰仿真器/DDS），对每个 PATH_A 报告：
  * Dubins 是否求解成功（RAT）
  * 总路径长度（时间代价代理）
  * 直线段（|y|<=1.5 且 |航向|<=2°）的 x 范围与长度
  * 绕障碍1出口航向（决定进过门段时的残余偏航）

用法：python _pregeom.py
输出：auto/_pregeom.txt
"""
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_pregeom.txt')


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


def analyze(pts, n_tail=400):
    """返回 (总长, 直线段(x_lo,x_hi,长), 直线段起点航向)"""
    L = 0.0
    for i in range(1, len(pts)):
        L += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
    straight = []
    for i in range(1, len(pts)):
        x, y = pts[i][0], pts[i][1]
        hd = math.degrees(math.atan2(pts[i][1] - pts[i - 1][1],
                                     pts[i][0] - pts[i - 1][0]))
        if abs(y) <= 1.5 and abs(hd) <= 2.0:
            straight.append(x)
    if straight:
        return L, (min(straight), max(straight), max(straight) - min(straight))
    return L, None


def main():
    G = load()
    o = []
    w = o.append
    base_A = G['PATH_A']
    w('当前 PATH_A=%.0f  PATH_B=%.0f  PATH_R2=%.0f  PATH_R3=%.0f'
      % (base_A, G['PATH_B'], G['PATH_R2'], G['PATH_R3']))
    w('门柱占 x∈[-100,100]；"进柱前对齐距离" = 直线段左端到 x=-100')
    w('')
    w('%8s %6s %10s %10s %10s %10s %9s' %
      ('PATH_A', 'RAT', '总长mm', '直线x_lo', '直线x_hi', '直线长mm', '对齐距离mm'))
    w('-' * 76)
    for A in (290.0, 320.0, 360.0, 400.0, 440.0, 480.0, 560.0):
        G['PATH_A'] = A
        # 重新构造节点（照抄 generate_path 的 points_list，改 PATH_A）
        pts_list = [(-1250.0, 0.0, 0.0, 0),
                    (-750.0, 0.0, 200.0, G['PATH_CIRCLES1']),
                    (-A, G['PATH_R2'], G['PATH_R2'], 0),
                    (G['PATH_B'], G['PATH_R3'], G['PATH_R3'], 0),
                    (750.0, 0.0, 200.0, G['PATH_CIRCLES3']),
                    (1250.0, 0.0, 0.0, 0)]
        d = G['Dubins'](pts_list, 'LRLLRR')
        try:
            pts = d.sample_path_points(step=8)
        except Exception as e:
            w('%8.0f 求解失败: %s' % (A, e))
            continue
        if not pts:
            w('%8.0f 无解（Dubins RAT=False）' % A)
            continue
        L, st = analyze(pts)
        if st:
            w('%8.0f %6s %10.0f %10.1f %10.1f %10.1f %9.0f'
              % (A, 'OK', L, st[0], st[1], st[2], abs(st[0] + 100.0)))
        else:
            w('%8.0f %6s %10.0f       —— 无 y=0 直线段 ——' % (A, 'OK', L))
    G['PATH_A'] = base_A

    txt = '\n'.join(o)
    try:
        io.open(OUT, 'w', encoding='utf-8').write(txt + '\n')
    except Exception:
        pass
    print(txt)


if __name__ == '__main__':
    main()
