# -*- coding: utf-8 -*-
"""_startgeom.py —— 离线搜索「起点航向约束」的最优解。

问题：points_list[0] = (-1250, 0, r=0, 无航向约束)
      ⇒ Dubins 'LRLLRR' 自动选出一条 23.6° 斜线作为第一段，
      ⇒ 鱼带 +23.6° 入场相位进绕柱段 ⇒ 绕1 多转 93° ≈ 0.89~1.17s。

假设：把 node0 从「无约束点」改成「有航向约束的小圆」或直接指定出发航向，
      可以让鱼沿 y=0 直冲，入绕柱段时航向≈切向，从而消除多转。

本脚本枚举候选，对每个候选复算：
  (a) 总路径长度
  (b) 入绕柱段时的航向（node1 的 ARR）
  (c) 起点→绕柱段之间的最大横向偏移 |y|
  (d) 绕1 段的理论转过角（应为 360° 才干净）
只读，不改任何文件。
"""
import io, math, os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_startgeom.txt')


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


def build(G, pl, path='LRLLRR'):
    d = G['Dubins'](pl, path)
    pts = d.sample_path_points(step=8)
    return d, pts


def analyze(G, pl, tag, path='LRLLRR'):
    """返回 (总长, node1.ARR_deg, node0出发航向, 起点段max|y|, 绕1段弧长, 绕1转角度)"""
    try:
        d, pts = build(G, pl, path)
    except Exception as e:
        return None, f'FAIL {type(e).__name__}: {e}'
    if not pts:
        return None, 'FAIL 空路径'
    total = 0.0
    for i in range(len(pts) - 1):
        total += math.hypot(pts[i+1][0]-pts[i][0], pts[i+1][1]-pts[i][1])
    # 路径开头到绕柱段起点（第一段的最大 |y|）
    # node1 是绕柱圆，ARR 是进入角
    c0 = math.degrees(math.atan2(pts[0][4], pts[0][3]))
    arr1 = math.degrees(d.points[1].ARR) if len(d.points) > 1 else float('nan')
    # 绕1 段：从路径起点到第一个 y 回到接近 0 且 x 最大处… 简化：node1 圆覆盖的角度范围
    if len(d.points) > 1 and d.points[1].r > 0:
        ad = d.points[1].DEP - d.points[1].ARR
        turn1 = math.degrees(ad + 2*math.pi*d.points[1].circles*(1 if ad >= 0 else -1))
        arc1 = abs(math.radians(turn1)) * d.points[1].r
    else:
        turn1, arc1 = float('nan'), float('nan')
    # 起点段 max|y|：取前 60 点
    m = max(abs(pts[i][1]) for i in range(min(60, len(pts))))
    return dict(total=total, c0=c0, arr1=arr1, turn1=turn1, arc1=arc1,
                maxy=m, n=len(pts)), None


def main():
    G = load()
    A, R2, B, R3 = G['PATH_A'], G['PATH_R2'], G['PATH_B'], G['PATH_R3']
    C1, C3 = G['PATH_CIRCLES1'], G['PATH_CIRCLES3']
    SX, SY = G['START']
    o = []
    w = o.append
    w('基线几何：START=%s  PATH_A=%s PATH_R2=%s PATH_B=%s PATH_R3=%s' % (str((SX, SY)), A, R2, B, R3))
    w('')

    base = [(-1250.0, 0.0, 0.0, 0), (-750.0, 0.0, 200.0, C1),
            (-A, R2, R2, 0), (B, R3, R3, 0),
            (750.0, 0.0, 200.0, C3), (1250.0, 0.0, 0.0, 0)]

    cands = [('基线（node0 无约束）', base, 'LRLLRR')]
    # 候选 A：给 node0 一个 r 很小的圆，强制出发航向沿 +x
    #   要让出发航向 = 0°，圆心应在起点"右侧"r 处 ⇒ 圆心 (SX, -r) 走 R 弧
    r0 = 120.0
    cands.append(('node0=(-1250,0,r=120) 左转弧', 
                  [(-1250.0, 0.0, r0, 0)] + base[1:], 'LRLLRR'))
    cands.append(('node0=(-1250,0,r=120) 右转弧',
                  [(-1250.0, 0.0, r0, 0)] + base[1:], 'RLRRRR'))
    cands.append(('node0=(-1250,0,r=200) 左转弧',
                  [(-1250.0, 0.0, 200.0, 0)] + base[1:], 'LRLLRR'))
    cands.append(('node0=(-1250,0,r=200) 右转弧',
                  [(-1250.0, 0.0, 200.0, 0)] + base[1:], 'RLRRRR'))
    cands.append(('node0=(-1250,0,r=300) 右转弧',
                  [(-1250.0, 0.0, 300.0, 0)] + base[1:], 'RLRRRR'))
    cands.append(('node0=起点不动 但改 path 首字母 R',
                  base, 'RRLLRR'))
    cands.append(('node0 无约束 + path LL 变体',
                  base, 'LRLRLR'))

    w('%-34s %8s %8s %8s %9s %8s %6s' %
      ('候选', '总长mm', '出发°', '入绕1°', '绕1转过°', '绕1弧mm', '起maxY'))
    w('-' * 92)
    for tag, pl, pth in cands:
        res, err = analyze(G, pl, tag, pth)
        if err:
            w('%-34s %s' % (tag, err))
        else:
            w('%-34s %8.0f %8.1f %8.1f %9.1f %8.0f %6.0f'
              % (tag, res['total'], res['c0'], res['arr1'], res['turn1'], res['arc1'], res['maxy']))

    w('')
    w('判读标准：')
    w('  * 出发角应接近 0°（沿 y=0 直冲），起maxY 越小越好')
    w('  * 入绕1 角 ARR 应≈ 180°（正对柱心）或至少让"绕1转过"≈360°')
    w('  * 绕1 转过角 = 360° 时无浪费；基线若 >360° 则浪费 = (转过-360)/360*2πr/v')
    txt = '\n'.join(o)
    io.open(OUT, 'w', encoding='utf-8').write(txt)
    print(txt)
    print('\n-> 已写入', OUT)


if __name__ == '__main__':
    main()
