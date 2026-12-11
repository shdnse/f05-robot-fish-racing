# -*- coding: utf-8 -*-
"""verify_guide.py —— 在无 DDS 环境下真导入 test-codex2.py，验证本次重构真的生效：
   ① 两个绕柱段各自挂不挂圆周引导；
   ② 引导方向随 CIRCLE_GUIDE_1 / ORBIT_R_GUIDE_1 / GATE_FORCE_SCALE 变化。
用法：python verify_guide.py
"""
import importlib.util
import math
import os
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'test-codex2.py')

# ---- 桩：仿真器 DDS 模块 cue ----
cue = types.ModuleType('cue')


class _FCI(object):
    def __init__(self, *a, **k):
        self.tail_target_angel = 0.0
        self.wing_force_left = 0.0
        self.wing_force_right = 0.0
        self.wing_target_angel_left = -90.0
        self.wing_target_angel_right = -90.0


cue.FishCtrlInfo = _FCI
cue.FishInfo = object
cue.init = lambda *a, **k: None
cue.subscriber = lambda *a, **k: None
cue.publisher = lambda *a, **k: None
sys.modules['cue'] = cue


class _Done(Exception):
    pass


_real_sleep = time.sleep
time.sleep = lambda *a, **k: (_ for _ in ()).throw(_Done())

sys.path.insert(0, HERE)
spec = importlib.util.spec_from_file_location('tcodex', SRC)
M = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(M)
except _Done:
    pass
finally:
    time.sleep = _real_sleep


def dump(tag):
    g = M.PathGuide(M.generate_path(step=8))
    print('--- %s ---' % tag)
    for o in g.orbits:
        print('  orbit center=%s idx %d..%d  circle_guide=%s  R=%s'
              % (o['center'], o['i0'], o['i1'], o['circle_guide'],
                 'ORBIT_R_GUIDE_1' if o['center'] is M.OBS_1 else 'ORBIT_R_GUIDE'))
    # 绕1 中段 / 绕3 中段各取一帧
    for lab, idx, cx, cy in (('绕1中段', 150, M.OBS_1[0], M.OBS_1[1]),
                             ('绕3中段', 560, M.OBS_3[0], M.OBS_3[1])):
        g.idx = idx
        px, py = g.pts[idx]
        r = math.hypot(px - cx, py - cy)
        tx, ty, mode = g.desired_point(px, py)
        d = math.degrees(math.atan2(ty - py, tx - px))
        tang = math.degrees(math.atan2(py - cy, px - cx)) + 90.0
        print('  %s idx=%d r=%.1f mode=%s 引导方向=%.1f° 切线=%.1f° 差=%+.1f°'
              % (lab, idx, r, mode, d, tang, (d - tang + 180) % 360 - 180))
    # 过门段推力
    sc = M.SwimController()
    for md in ('path', 'orbit', 'gate'):
        sc2 = M.SwimController()
        t = None
        for i in range(10):
            t = sc2.step(0.0, 0.0, md, now=i * 0.017, z=340.0)
        print('  mode=%-5s 胸鳍推力=%.2f (GATE_FORCE_SCALE=%.2f)'
              % (md, t[1], M.GATE_FORCE_SCALE))


dump('当前配置')
M.CIRCLE_GUIDE_1 = 0
dump('CIRCLE_GUIDE_1=0（对照）')
