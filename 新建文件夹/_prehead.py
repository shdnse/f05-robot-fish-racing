# -*- coding: utf-8 -*-
"""_prehead.py —— 离线复算「起点→绕障碍1」的 _target_ahead 前瞻方向。

目的：验证 §4.3(a) 的假设 —— 起点 des_dir 偏到 +24° 是 LOOKAHEAD_WIDE=140
      在大曲率起点圆弧上的产物；把 x<-350 区的前瞻改成 100 能否消除。

方法：直接调用策略里的 PathGuide._target_ahead / desired_point，
      在 y=0 的起始位置推演 20 步（模拟鱼沿路径前进），打印 des_dir 与 yaw_err。
只读，不改任何文件。输出 auto/_prehead.txt
"""
import io, math, os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_prehead.txt')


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
    o = []
    w = o.append

    w('常量：LOOKAHEAD_OPEN=%.0f  LOOKAHEAD_WIDE=%.0f  LOOKAHEAD_WIDE_X=%.0f'
      % (G['LOOKAHEAD_OPEN'], G['LOOKAHEAD_WIDE'], G['LOOKAHEAD_WIDE_X']))
    w('采样点 %d 个' % len(pts))
    w('')
    w('=== 路径前 60 个采样点（看起点圆弧的曲率） ===')
    w('%5s %9s %9s %9s %9s' % ('i', 'x', 'y', 'dir_deg', 'd_dir/ds'))
    for i in range(0, min(70, len(pts)), 2):
        x, y = pts[i][0], pts[i][1]
        dg = math.degrees(math.atan2(pts[i][4], pts[i][3]))
        if i + 2 < len(pts):
            dd = math.degrees(math.atan2(pts[i + 2][4], pts[i + 2][3])) - dg
            while dd > 180: dd -= 360
            while dd < -180: dd += 360
        else:
            dd = 0.0
        w('%5d %9.1f %9.1f %9.1f %9.2f' % (i, x, y, dg, dd))

    w('')
    w('=== 模拟：鱼从 (-1250,0) 沿路径前进，每步 8mm（60fps@370mm/s≈6mm） ===')
    guide = G['PathGuide'](pts, orbit_r=G['ORBIT_R'])
    x, y, yaw = -1250.0, 0.0, 0.0
    w('%6s %9s %8s %9s %9s %9s  %s' % ('i', 'x', 'y', 'yaw', 'des_deg', 'err_deg', 'mode'))
    for k in range(60):
        tx, ty, mode = guide.desired_point(x, y)
        des = math.degrees(math.atan2(ty - y, tx - x))
        err = des - yaw
        while err > 180: err -= 360
        while err < -180: err += 360
        if k % 2 == 0:
            w('%6d %9.1f %8.1f %9.1f %9.1f %9.1f  %s'
              % (k, x, y, yaw, des, err, mode))
        # 朝目标方向前进一小步（近似：立即对齐一半误差）
        yaw += 0.5 * err
        x += 6.0 * math.cos(math.radians(yaw))
        y += 6.0 * math.sin(math.radians(yaw))
        guide.update(x, y)

    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    print('\n'.join(o))
    print('\n-> 已写入', OUT)


if __name__ == '__main__':
    main()
