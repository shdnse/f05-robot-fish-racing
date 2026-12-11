# -*- coding: utf-8 -*-
"""_blendscan.py —— 离线预演「只改 ORBIT_BLEND_OUT」对绕1 出弯几何的影响。

原理：绕1 段的 `desired_point()` 是
    d = 路径追踪方向 d_path  ⊕  w * (圆周引导方向 d_c - d_path)
其中 w = smoothstep(w_in) * smoothstep(w_out)，
    w_in  = clamp((idx - i0 - BLEND_IN)/10, 0, 1)
    w_out = clamp((i1 - idx - BLEND_OUT)/10, 0, 1)

鱼大致沿 d 前进 ⇒ 用「沿 d 前进 + 同时把 idx 向前推」的**纯运动学积分**，
可以估计出"在给定 BLEND_OUT 下，鱼从 idx=i0 到出弯会扫过多大方位角"。
这不能替代实机，但能**筛选方向与量级**（离线只用来否决，不用来批准）。

用法：python _blendscan.py
只读，不改任何文件，输出 auto/_blendscan.txt
"""
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
OBS1 = (-750.0, 0.0)


def load(blend_out):
    p = os.path.join(HERE, 'test-codex2.py')
    src = io.open(p, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    head = head.replace('ORBIT_BLEND_OUT = 20.0', 'ORBIT_BLEND_OUT = %r' % float(blend_out))
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'geom', '__file__': p}
    exec(compile(head, p, 'exec'), G)
    return G


def norm(a):
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


def simulate(blend_out, step=8.0, sub=2.0):
    """从绕1 段入口 idx=i0 开始，按引导律积分到 idx>i1+40 或绕满 2 圈。"""
    G = load(blend_out)
    pts = G['generate_path']()
    guide = G['PathGuide'](pts)
    orb = None
    for o in guide.orbits:
        if o['center'] is G['OBS_1']:
            orb = o
    i0, i1 = orb['i0'], orb['i1']
    cx, cy = orb['center']
    sign = orb['sign']
    R = G['ORBIT_R_GUIDE_1']
    LK = G['ORBIT_LOOKAHEAD']

    # 初始：鱼在 idx=i0 的路径点上
    x, y = pts[i0][0], pts[i0][1]
    guide.idx = i0
    swept = 0.0
    prev_az = math.atan2(y - cy, x - cx)
    dist = 0.0
    maxr = 0.0
    n_iter = 0
    while guide.idx < i1 + 40 and swept > -2 * 2 * math.pi and n_iter < 20000:
        n_iter += 1
        # 引导目标
        tx, ty, mode = guide.desired_point(x, y)
        d = math.atan2(ty - y, tx - x)
        # 前进
        x += sub * math.cos(d)
        y += sub * math.sin(d)
        dist += sub
        # 推进 idx
        guide.update(x, y)
        az = math.atan2(y - cy, x - cx)
        swept += norm(az - prev_az)
        prev_az = az
        maxr = max(maxr, math.hypot(x - cx, y - cy))
        if guide.idx >= i1:
            # 已越过绕1 段，再走一点看它怎么出弯
            if dist > 0 and guide.idx >= i1 + 20:
                break
    return dict(
        blend_out=blend_out,
        laps=abs(swept) / (2 * math.pi),
        arc=abs(swept) * 200.0,
        end_xy=(x, y),
        end_idx=guide.idx,
        end_az=math.degrees(math.atan2(y - cy, x - cx)),
        maxr=maxr,
    )


def main():
    out = []
    w = out.append
    w('=== ORBIT_BLEND_OUT 离线预演（只改这一个，BLEND_IN 保持 5）===')
    w('物理基础: 路径绕1 段 idx55..240 = 1.171 圈；鱼实测 idx≈192 已合规 1.00 圈；')
    w('          当前 BLEND_OUT=20 强迫鱼走满到 idx240 => 多绕约 0.17 圈(≈213mm)。')
    w('')
    w('%-10s %-10s %-10s %-12s %-10s %-10s' %
      ('BLEND_OUT', '积分圈数', '弧长mm', '结束idx', '结束方位', '最大r1'))
    for bo in (0, 10, 20, 28, 34, 40, 48, 56, 64):
        r = simulate(bo)
        w('%-10.0f %-10.3f %-10.0f %-12d %-10.1f %-10.1f' %
          (r['blend_out'], r['laps'], r['arc'], r['end_idx'],
           r['end_az'], r['maxr']))
    w('')
    w('读法：积分圈数 ≈ 鱼实际会扫过的圈数（判罚口径）。')
    w('      目标是把 1.171 → 1.00~1.05，同时"最大r1"不要冲高（外扩表示失控）。')
    txt = '\n'.join(out)
    io.open(os.path.join(HERE, 'auto', '_blendscan.txt'), 'w', encoding='utf-8').write(txt)
    sys.stdout.write(txt + '\nok -> auto/_blendscan.txt\n')


if __name__ == '__main__':
    main()
