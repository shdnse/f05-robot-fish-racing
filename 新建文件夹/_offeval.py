# -*- coding: utf-8 -*-
"""_offeval.py —— 离线筛选：用真实策略代码驱动一个可调悲观度的物理仿真。

为什么需要：实机跑次昂贵。先用它把"明显更差/明显危险"的几何方案筛掉，
再上实机验证（最终结论只认实机）。

悲观度校准：实机实测"急转时速度从 347 掉到 ~160-200mm/s" => TURN_SLOW≈0.55
（tune_fish.py 原值 0.15 太乐观，正是它当年漏判了这段掉速）。

用法： python _offeval.py
输出： auto/_offeval.txt
"""
import io
import math
import os
import random
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_offeval.txt')
STRAT = os.path.join(HERE, 'test-codex2.py')

DT = 1.0 / 60.0
V_BASE = 347.0
OMEGA_MAX = 190.0
OMEGA_PER_DEG = OMEGA_MAX / 64.0
TAU_V = 0.35
TAU_W = 0.10
TURN_SLOW = 0.55          # 悲观标定（实机急转掉速）
MAX_T = 40.0


class _Clock:
    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def time(self):
        return self.t

    def sleep(self, s):
        pass


def load(ov):
    src = io.open(STRAT, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'off', '__file__': STRAT}
    exec(compile(head, STRAT, 'exec'), G)
    tail = src.split('def avoid_walls')[1]
    tail = 'def avoid_walls' + tail.split('def lcb(')[0]
    exec(compile(tail, STRAT, 'exec'), G)
    G.update(ov)
    return G


def run(G, x0, y0, yaw0, v_scale, turn_slow=TURN_SLOW):
    quiet = io.StringIO()
    old = sys.stdout
    sys.stdout = quiet
    try:
        pts = G['generate_path']()
        G['guide'] = G['PathGuide'](pts, orbit_r=G['ORBIT_R'])
        G['swim'] = G['SwimController']()
        G['depth'] = G['DepthController']()
        clock = _Clock()
        G['time'] = clock
    finally:
        sys.stdout = old
    bc = G['body_clearance']
    compute = G['compute_control']
    swim = G['swim']
    tail_limit = G['TAIL_LIMIT']

    x, y, yaw, z, v, om, t = x0, y0, yaw0, 340.0, V_BASE * 0.5, 0.0, 0.0
    min_clr, min_at = 1e9, None
    entry = None
    first_neg_t = None
    while t < MAX_T:
        clock.t = t
        tail, wl, wr, wang, mode, info = compute(
            x, y, z, yaw, 0.0, (math.cos(yaw), math.sin(yaw), 0.0))
        v_t = V_BASE * v_scale
        v_t *= (1.0 - turn_slow * min(1.0, abs(om) / math.radians(OMEGA_MAX)))
        v += (DT / TAU_V) * (v_t - v)
        corr = max(-tail_limit * 0.8, min(tail_limit * 0.8, swim.pid.output))
        om_t = math.radians(OMEGA_PER_DEG * corr)
        om_t = max(-math.radians(OMEGA_MAX), min(math.radians(OMEGA_MAX), om_t))
        om += (DT / TAU_W) * (om_t - om)
        yaw += om * DT
        x += v * math.cos(yaw) * DT
        y += v * math.sin(yaw) * DT
        c = bc(x, y, yaw)
        if c < min_clr:
            min_clr, min_at = c, (x, y, mode)
        if c < 0 and first_neg_t is None:
            first_neg_t = t
        if entry is None and mode == 'orbit' and x > 400:
            entry = (t, x, y, math.degrees(yaw), v)
        if x >= 1180.0 or abs(x) > 1600 or abs(y) > 1100:
            break
        t += DT
    return dict(T=t, min_clr=min_clr, min_at=min_at, entry=entry,
                first_neg=first_neg_t)


def main():
    cands = [
        ('BASE(310,155)', {'PATH_B': 310.0, 'PATH_R3': 155.0}),
        ('B=230,R3=200', {'PATH_B': 230.0, 'PATH_R3': 200.0}),
        ('B=220,R3=240', {'PATH_B': 220.0, 'PATH_R3': 240.0}),
        ('B=200,R3=280', {'PATH_B': 200.0, 'PATH_R3': 280.0}),
        ('B=180,R3=400', {'PATH_B': 180.0, 'PATH_R3': 400.0}),
        ('B=160,R3=480', {'PATH_B': 160.0, 'PATH_R3': 480.0}),
        ('B=160,R3=600', {'PATH_B': 160.0, 'PATH_R3': 600.0}),
    ]
    # 初始扰动：模拟"过门出口状态"的批次差异
    seeds = []
    for dy in (-14.0, -7.0, 0.0, 7.0, 14.0):
        for dya in (-4.0, 0.0, 4.0):
            seeds.append((dy, dya))

    o = []
    w = o.append
    w('每个方案 %d 种初始扰动（起点 y 偏移 / 初始航向偏移）' % len(seeds))
    w('%-16s %-9s %-7s %-9s %-9s %-9s %-9s' % (
        'config', '最差间隙', '撞次', '入轨t中位', '入轨y中位', '入轨y最小', '完赛T最大'))
    for tag, ov in cands:
        G = load(ov)
        worst, nhit, Ts, ts, eys = 1e9, 0, [], [], []
        for dy, dya in seeds:
            r = run(G, -1250.0, dy, math.radians(dya), 1.0)
            worst = min(worst, r['min_clr'])
            if r['min_clr'] < 0:
                nhit += 1
            Ts.append(r['T'])
            if r['entry']:
                ts.append(r['entry'][0])
                eys.append(r['entry'][2])

        def med(a):
            if not a:
                return float('nan')
            b = sorted(a)
            return b[len(b) // 2]
        w('%-16s %-9.1f %-7d %-9.2f %-9.1f %-9.1f %-9.2f'
          % (tag, worst, nhit, med(ts), med(eys),
             min(eys) if eys else float('nan'), max(Ts) if Ts else 0))
    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    sys.stdout.write('\n'.join(o) + '\nok -> %s\n' % OUT)


if __name__ == '__main__':
    main()
