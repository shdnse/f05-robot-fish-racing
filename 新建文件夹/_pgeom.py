# -*- coding: utf-8 -*-
"""_pgeom.py —— 打印过门后(x>250)到绕障碍3入口的路径几何：x,y,航向,曲率。

用法：python _pgeom.py
只读，不改任何文件。输出 auto/_pgeom.txt
"""
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_pgeom.txt')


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
    pts = G['generate_path']()
    guide = G['PathGuide'](pts, orbit_r=G['ORBIT_R'])
    o = []
    w = o.append
    x0, y0 = -1250.0, 0.0
    w('共 %d 采样点  step=8mm  orbits=%s  corridor=%s'
      % (len(pts), [(k['i0'], k['i1']) for k in guide.orbits], guide.corridor))
    w('OBS_3 corner(650,100) 到柱心(750,0)距离=141.4  PATH circle r=200 -> 名义余量58.6mm')
    w('')
    w('%-6s %-8s %-8s %-8s %-8s %-8s' % ('idx', 'x', 'y', 'hd(deg)', 'r3', 'k(1/mm)'))
    orb3 = [k for k in guide.orbits if k['center'] is G['OBS_3']]
    i0 = orb3[0]['i0'] if orb3 else 10 ** 9
    lo, hi = max(0, i0 - 70), i0 + 12
    for i in range(lo, min(hi, len(pts))):
        x, y = pts[i][0], pts[i][1]
        hd = math.degrees(math.atan2(pts[min(i + 1, len(pts) - 1)][1] - y,
                                     pts[min(i + 1, len(pts) - 1)][0] - x))
        r3 = math.hypot(x - 750.0, y - 0.0)
        # 曲率（三点圆）
        if 0 < i < len(pts) - 1:
            ax, ay = pts[i - 1][0], pts[i - 1][1]
            bx, by = pts[i][0], pts[i][1]
            cx, cy = pts[i + 1][0], pts[i + 1][1]
            a = math.hypot(bx - ax, by - ay)
            b = math.hypot(cx - bx, cy - by)
            c = math.hypot(cx - ax, cy - ay)
            A = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2.0
            k = (4 * A / (a * b * c)) if a * b * c > 1e-9 else 0.0
        else:
            k = 0.0
        flag = ' <== ORBIT3 起点' if i == i0 else ''
        w('%-6d %-8.1f %-8.1f %-8.1f %-8.1f %-8.5f%s'
          % (i, x, y, hd, r3, k, flag))
    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    sys.stdout.write('\n'.join(o))
    sys.stdout.write('\nok -> %s\n' % OUT)


if __name__ == '__main__':
    main()
