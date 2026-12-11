# -*- coding: utf-8 -*-
"""
path_calc.py —— 航线几何账（只用来选方向，结论一律以实机为准）

口径（由 177 份参考 trace 反推）：
  * 官方计时在「绕完障碍3 第 2 圈」时结束，之后的终点直线不计时。
    => 计时路程 = 起点 -> 绕1 -> 过门 -> 绕3 完成 的路径长度。
  * 实机平均速度 ≈ 348 mm/s。
  * 过门必须落在 y≈0（两过渡圆半径相等时公切线恰好 y=0）。
"""
import math
import os
import sys
import types
import io

HERE = os.path.dirname(os.path.abspath(__file__))
STRAT = os.path.join(HERE, 'test-codex2.py')
V_MMS = 348.0


def load_G(overrides=None):
    src = open(STRAT, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'calc', '__file__': STRAT}
    old = sys.stdout
    sys.stdout = io.StringIO()
    try:
        exec(compile(head, STRAT, 'exec'), G)
    finally:
        sys.stdout = old
    if overrides:
        G.update(overrides)
    return G


def analyze(G):
    pts = G['generate_path']()
    if not pts:
        return None
    R = G['ORBIT_R']
    n = len(pts)
    # 逐点分段长
    seg = [math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
           for i in range(1, n)]
    cum = [0.0]
    for s in seg:
        cum.append(cum[-1] + s)
    # 绕1/绕3 区间（落在理想圆上的点）
    on1 = [abs(math.hypot(p[0] + 750.0, p[1]) - R) < 8.0 for p in pts]
    on3 = [abs(math.hypot(p[0] - 750.0, p[1]) - R) < 8.0 for p in pts]
    def last_true(lst):
        for i in range(len(lst) - 1, -1, -1):
            if lst[i]:
                return i
        return None
    i3end = last_true(on3)
    len1 = sum(seg[i - 1] for i in range(1, n) if on1[i])
    len3 = sum(seg[i - 1] for i in range(1, n) if on3[i])
    # 过门处 |y| 最大值（x 在 (-100,100) 内）
    gy = [abs(p[1]) for p in pts if -80 < p[0] < 80]
    return dict(tot=cum[-1], timed=cum[i3end] if i3end else None,
                l1=len1, l3=len3, gy=max(gy) if gy else None,
                n=n, tail=cum[-1] - (cum[i3end] if i3end else 0))


def report(tag, G):
    a = analyze(G)
    if a is None or a['timed'] is None:
        print('%-40s  Dubins 失败' % tag)
        return None
    print('%-40s 计时长 %6.0f (绕1 %5.0f 绕3 %6.0f) 门内|y|max %4.1f  -> %5.2fs'
          % (tag, a['timed'], a['l1'], a['l3'], a['gy'], a['timed'] / V_MMS))
    return a['timed']


def main():
    print('口径：计时长 = 起点到绕完障碍3第2圈；速度 348mm/s')
    print()
    print('--- 基准 ---')
    report('基准 R=200 A=300 R2=200 B=350 R3=160', load_G())
    print()
    print('--- A. 收理想绕柱圆（过渡不变）---')
    for r in (195, 190, 185, 180, 175, 170, 165, 160):
        report('R=%g' % r, load_G({'ORBIT_R': float(r)}))
    print()
    print('--- B. 收绕柱圆 + 过渡圆相等(R2=R3) ---')
    for r, a, rr, b in [(200, 300, 200, 350), (190, 300, 190, 350), (190, 280, 180, 330),
                        (185, 280, 180, 330), (180, 280, 175, 330), (180, 260, 170, 310),
                        (175, 280, 175, 330), (175, 260, 170, 310), (170, 260, 165, 310),
                        (170, 250, 160, 300), (165, 250, 160, 300), (160, 250, 155, 300)]:
        report('R=%g A=%g R2=R3=%g B=%g' % (r, a, rr, b),
               load_G({'ORBIT_R': float(r), 'PATH_A': float(a),
                       'PATH_R2': float(rr), 'PATH_R3': float(rr),
                       'PATH_B': float(b)}))


if __name__ == '__main__':
    main()
