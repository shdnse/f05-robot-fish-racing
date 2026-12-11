# -*- coding: utf-8 -*-
"""_geo_grid.py —— 扫描过门后过渡几何 (PATH_B, PATH_R3)，输出爬升段特征。

推导（内公切线，node3=过渡圆2、node4=绕障3圆）：
  接入角 ARR = 90° + beta，故切点 = (750-200*sin b, 200*cos b)
  初始转弯弧从 (PATH_B,0) 起，弧长 = R3*beta，弧末 = (PATH_B+R3*sin b, R3-R3*cos b)
  beta 近似只由 PATH_B 决定：beta >= asin(200/(750-PATH_B))
用法： python _geo_grid.py
输出： auto/_geo_grid.txt
"""
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_geo_grid.txt')


def load(ov):
    p = os.path.join(HERE, 'test-codex2.py')
    src = io.open(p, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'grid', '__file__': p}
    exec(compile(head, p, 'exec'), G)
    G.update(ov)
    return G


def summarize(ov):
    G = load(ov)
    pts = G['generate_path']()
    if not pts:
        return None
    bc = G['body_clearance']
    n = len(pts)
    hd = []
    for i in range(n):
        j = min(i + 1, n - 1)
        hd.append(math.atan2(pts[j][1] - pts[i][1], pts[j][0] - pts[i][0]))

    m, mi = 1e9, 0
    for i in range(n):
        c = bc(pts[i][0], pts[i][1], hd[i])
        if c < m:
            m, mi = c, i

    i0 = None
    for i in range(n):
        if abs(math.hypot(pts[i][0] - 750.0, pts[i][1]) - 200.0) < 1.0 and pts[i][0] > 500:
            i0 = i
            break
    if i0 is None:
        return None
    xe, ye = pts[i0][0], pts[i0][1]
    beta = math.degrees(hd[i0])
    b = float(ov.get('PATH_B', 310.0))
    r3 = float(ov.get('PATH_R3', 155.0))
    arc = r3 * math.radians(beta)
    ax = b + r3 * math.sin(math.radians(beta))
    ay = r3 - r3 * math.cos(math.radians(beta))
    sl = math.hypot(xe - ax, ye - ay)
    return dict(beta=beta, b=b, r3=r3, arc=arc, ax=ax, ay=ay,
                xe=xe, ye=ye, sl=sl,
                climb_ang=math.degrees(math.atan2(ye - ay, xe - ax)),
                min_clear=m, min_clear_at=(pts[mi][0], pts[mi][1]), n=n)


def main():
    cands = [
        ('BASE(310,155)', 310.0, 155.0),
        ('B=180,R3=400', 180.0, 400.0),
        ('B=170,R3=420', 170.0, 420.0),
        ('B=170,R3=480', 170.0, 480.0),
        ('B=180,R3=480', 180.0, 480.0),
        ('B=160,R3=480', 160.0, 480.0),
        ('B=170,R3=560', 170.0, 560.0),
    ]
    o = []
    w = o.append
    w('%-16s %-6s %-6s %-7s %-7s %-7s %-7s %-7s %-7s %-7s %-7s %-7s'
      % ('config', 'beta', 'arc', 'arc_endX', 'arc_endY', 'x_entry', 'y_entry',
         'climbL', 'climbAng', 'avgAng', 'nom_clr', 'n'))
    for tag, b, r3 in cands:
        r = summarize({'PATH_B': b, 'PATH_R3': r3})
        if r is None:
            w('%-16s  <无解>' % tag)
            continue
        avg = math.degrees(math.atan2(r['ye'], r['xe'] - r['b']))
        w('%-16s %-6.1f %-6.0f %-7.0f %-7.1f %-7.0f %-7.1f %-7.0f %-7.1f %-7.1f %-7.1f %-7d'
          % (tag, r['beta'], r['arc'], r['ax'], r['ay'], r['xe'], r['ye'],
             r['sl'], r['climb_ang'], avg, r['min_clear'], r['n'])
          + '  min@(%.0f,%.0f)' % r['min_clear_at'])
    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    sys.stdout.write('\n'.join(o) + '\nok -> %s\n' % OUT)


if __name__ == '__main__':
    main()
