# -*- coding: utf-8 -*-
"""_ascan.py —— 扫 PATH_A：找"进柱前对齐距离"最大且**不产生名义侵蚀**的取值。

判据（纯几何，离线可信）：
  * 全程标称最小间隙（鱼完美贴线）必须 >= 33.0mm（= 旧配置的已验证水平）；
  * 进柱前对齐距离 = PATH_A - 100（门柱边缘在 x=-100）；
  * Dubins 必须可解。

用法：python _ascan.py
输出：auto/_ascan.txt
"""
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_ascan.txt')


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


def evaluate(G, A):
    pts_list = [(-1250.0, 0.0, 0.0, 0),
                (-750.0, 0.0, 200.0, G['PATH_CIRCLES1']),
                (-A, G['PATH_R2'], G['PATH_R2'], 0),
                (G['PATH_B'], G['PATH_R3'], G['PATH_R3'], 0),
                (750.0, 0.0, 200.0, G['PATH_CIRCLES3']),
                (1250.0, 0.0, 0.0, 0)]
    d = G['Dubins'](pts_list, 'LRLLRR')
    pts = d.sample_path_points(step=8)
    if not pts:
        return None
    bc = G['body_clearance']
    L = 0.0
    worst = (1e18, 0, 0)
    corner = (1e18, 0, 0)
    for i, p in enumerate(pts):
        if i:
            L += math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1])
        j = min(i + 1, len(pts) - 1)
        yaw = math.atan2(pts[j][1] - p[1], pts[j][0] - p[0])
        c = bc(p[0], p[1], yaw)
        if c < worst[0]:
            worst = (c, p[0], p[1])
        # 障碍1 右上角附近（这是 PATH_A 变大时最先被挤到的区域）
        if -720.0 <= p[0] <= -540.0:
            if c < corner[0]:
                corner = (c, p[0], p[1])
    return L, worst, corner


def main():
    G = load()
    # 加密机体网格（只在本次分析用，不改策略文件）：5x3 -> 11x7，消除离散跳变
    G['BODY_US'] = tuple(-G['BODY_BACK'] + i * (G['BODY_BACK'] + G['BODY_FRONT']) / 10.0
                         for i in range(11))
    G['BODY_VS'] = tuple(-G['BODY_HALF_W'] + i * (2 * G['BODY_HALF_W']) / 6.0
                         for i in range(7))
    o = []
    w = o.append
    w('===== PATH_A 扫描（PATH_B=%.0f R2=%.0f R3=%.0f，机体网格 11x7）====='
      % (G['PATH_B'], G['PATH_R2'], G['PATH_R3']))
    w('  判据：标称最小间隙 >= 33.0mm（旧配置已验证水平）')
    w('')
    w('%8s %10s %11s %11s %13s %8s' %
      ('PATH_A', '对齐距离mm', '总长mm', '标称最小mm', '障碍1角区mm', '结论'))
    w('-' * 70)
    best = None
    for A in range(290, 406, 5):
        r = evaluate(G, float(A))
        if r is None:
            w('%8d %10.0f %11s %11s %13s %8s'
              % (A, A - 100, '—', '—', '—', '无解'))
            continue
        L, (c, wx, wy), (cc, cx2, cy2) = r
        ok = c >= 33.0
        if ok and (best is None or A > best[0]):
            best = (A, L, c)
        w('%8d %10.0f %11.0f %11.1f %13.1f %8s'
          % (A, A - 100, L, c, cc, 'OK' if ok else '✗贴柱'))
    w('')
    if best:
        w('  ⇒ 可用最大值 PATH_A=%d（对齐距离 %dmm，总长 %.0fmm，标称余量 %.1fmm）'
          % (best[0], best[0] - 100, best[1], best[2]))
    else:
        w('  ⇒ 没有满足判据的取值，需放宽判据或同时调整 PATH_R2')

    txt = '\n'.join(o)
    try:
        io.open(OUT, 'w', encoding='utf-8').write(txt + '\n')
    except Exception:
        pass
    print(txt)


if __name__ == '__main__':
    main()
