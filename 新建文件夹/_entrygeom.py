# -*- coding: utf-8 -*-
"""_entrygeom.py —— 搜索能让「绕障碍1」贴合设计的结构方案。

已知：
  * 起点 node0 = (-1250,0,r=0) 无航向约束 ⇒ 出发航向 23.6°（斜线 450mm）
  * node1 = (-750,0,r=200) 的进入角 ARR=113.6°（进入点 y=+183.3）
  * 路径绕 307.5° = 0.854 圈（< 1.00 圈，本身不够）
  * 实机实际绕 1.44 圈 ⇒ 执行多绕 0.586 圈

本脚本枚举「插入对准点」与「改 path 段类型」两类方案，
对每个方案输出：总路径长度、出发航向、进入角/进入点y、绕1 转过角（圈）、总点数。
判据：长度不显著变长 + 绕1 转过角 ≈ 1.02~1.10 圈 + 进入点尽量靠近 y=+200。
只读。
"""
import io, math, os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_entrygeom.txt')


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


def plen(pts):
    return sum(math.hypot(pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1])
               for i in range(len(pts)-1))


def main():
    G = load()
    A, R2, B, R3 = G['PATH_A'], G['PATH_R2'], G['PATH_B'], G['PATH_R3']
    C1, C3 = G['PATH_CIRCLES1'], G['PATH_CIRCLES3']
    tail = [(-A, R2, R2, 0), (B, R3, R3, 0), (750.0, 0.0, 200.0, C3), (1250.0, 0.0, 0.0, 0)]
    o = []
    w = o.append
    w('基线：PATH_A=%s R2=%s B=%s R3=%s  C1=%s C3=%s' % (A, R2, B, R3, C1, C3))
    w('')

    cands = []
    # 0) 基线
    cands.append(('基线 (start r=0)', [(-1250.0, 0.0, 0.0, 0), (-750.0, 0.0, 200.0, C1)] + tail, 'LRLLRR'))
    # 1) 插入对准点：在起点与绕柱圆之间加一个在 y=0 上的点（r=0），强制先直冲
    for dx in (-1000.0, -950.0, -900.0, -870.0):
        cands.append(('插入对准点 x=%.0f (r=0)' % dx,
                      [(-1250.0, 0.0, 0.0, 0), (dx, 0.0, 0.0, 0), (-750.0, 0.0, 200.0, C1)] + tail,
                      'LRLLRR'))
    # 2) 插入对准点并给 path 更多自由度
    for dx in (-900.0, -850.0):
        cands.append(('插入对准点 x=%.0f (r=0) R首' % dx,
                      [(-1250.0, 0.0, 0.0, 0), (dx, 0.0, 0.0, 0), (-750.0, 0.0, 200.0, C1)] + tail,
                      'RRLLRR'))
    # 3) 调整绕柱圆半径（200→220/240）—— 让进入点更高
    for r in (220.0, 240.0):
        cands.append(('绕柱圆 r=%.0f' % r,
                      [(-1250.0, 0.0, 0.0, 0), (-750.0, 0.0, r, C1)] + tail, 'LRLLRR'))
    # 4) 起点圆半径微调
    for r in (60.0, 80.0):
        cands.append(('起点圆 r=%.0f' % r,
                      [(-1250.0, 0.0, r, 0), (-750.0, 0.0, 200.0, C1)] + tail, 'LRLLRR'))
    # 5) 起点圆 + 对准点
    cands.append(('起点圆 r=80 + 对准点 -900',
                  [(-1250.0, 0.0, 80.0, 0), (-900.0, 0.0, 0.0, 0), (-750.0, 0.0, 200.0, C1)] + tail,
                  'LRLLRR'))

    w('%-30s %8s %7s %8s %8s %8s %6s' %
      ('方案', '总长mm', '出发°', '进绕1°', '进入y', '绕1圈', '点数'))
    w('-' * 88)
    for tag, pl, pth in cands:
        try:
            d = G['Dubins'](pl, pth)
            pts = d.sample_path_points(step=8)
        except Exception as e:
            w('%-30s FAIL %s' % (tag, type(e).__name__))
            continue
        if not pts:
            w('%-30s FAIL 空' % tag)
            continue
        c0 = math.degrees(math.atan2(pts[0][4], pts[0][3]))
        p1 = d.points[1]              # 绕柱圆 = 原 node1，插入后索引+1
        # 找绕柱圆（r=200 的那个）
        orb = None
        for pp in d.points:
            if abs(pp.r - 200.0) < 1e-6 or (abs(pp.r - 220.0) < 1e-6) or (abs(pp.r - 240.0) < 1e-6):
                if abs(pp.x - (-750.0)) < 1e-6:
                    orb = pp
                    break
        if orb is None:
            w('%-30s FAIL 找不到绕柱圆' % tag)
            continue
        tot = math.degrees(orb.DEP - orb.ARR) + 360 * C1
        w('%-30s %8.0f %7.1f %8.1f %8.1f %8.3f %6d'
          % (tag, plen(pts), c0, math.degrees(orb.ARR),
             orb.r * math.sin(orb.ARR), tot / 360.0, len(pts)))

    w('')
    w('判据：总长尽量接近基线；绕1圈 从 0.854 提到 1.02~1.10；进入y 尽量接近 +200。')
    txt = '\n'.join(o)
    io.open(OUT, 'w', encoding='utf-8').write(txt)
    print(txt)
    print('\n-> 已写入', OUT)


if __name__ == '__main__':
    main()
