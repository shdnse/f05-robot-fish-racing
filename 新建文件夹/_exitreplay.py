# -*- coding: utf-8 -*-
"""_exitreplay.py —— 用实机档案回放，验证「绕1 累计角触发出弯」机制。

对每局档案，逐帧调用 PathGuide.update() + desired_point()，
记录：
  * 累计扫掠角达到 ORBIT1_EXIT_DEG 的帧（触发点）
  * 该帧的 t / x / y / r1 / 圆周引导方向 vs 路径追踪方向（切换连续性）
  * 触发点与"该局实际出弯点"的时间差

用法：python _exitreplay.py [N] [EXIT_DEG]   默认 N=13, EXIT_DEG 读策略常量。
只读，不改任何文件，输出 auto/_exitreplay.txt
"""
import glob
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))


def load(exit_deg=None):
    p = os.path.join(HERE, 'test-codex2.py')
    src = io.open(p, encoding='utf-8').read()
    head = src.split('# ======================== 六、主程序 ========================')[0]
    if exit_deg is not None:
        head = head.replace('ORBIT1_EXIT_DEG = 360.0',
                            'ORBIT1_EXIT_DEG = %r' % float(exit_deg))
    cue = types.ModuleType('cue')
    for n in ('FishInfo', 'FishCtrlInfo', 'Mvector'):
        setattr(cue, n, type(n, (), {}))
    cue.init = cue.publisher = cue.subscriber = (lambda *a, **k: None)
    sys.modules['cue'] = cue
    G = {'__name__': 'geom', '__file__': p}
    exec(compile(head, p, 'exec'), G)
    return G


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 13
    exit_deg = float(sys.argv[2]) if len(sys.argv) > 2 else None
    files = sorted(glob.glob(os.path.join(HERE, 'runs', 'fish_run_log_*.csv')))[-n:]
    G = load(exit_deg)
    pts = G['generate_path']()
    ED = G['ORBIT1_EXIT_DEG']
    OBS_1 = G['OBS_1']          # ⚠️ 必须用策略自己的对象做 `is` 比较，
                                #    自己新建 (-750,0) 元组会因 `is` 判定失败（踩过）。

    out = []
    w = out.append
    w('=== 绕1 累计角触发出弯：实机回放验证（%d 局, ORBIT1_EXIT_DEG=%.0f°）==='
      % (len(files), ED))
    w('')
    w('%-17s %-8s %-17s %-8s %-9s %-9s %-9s' %
      ('局', '官方s', '触发帧(t,xy)', 'r1', '引导向', '路径向', '差'))
    for path in files:
        guide = G['PathGuide'](pts)
        rows = []
        with io.open(path, encoding='utf-8') as f:
            hdr = f.readline().rstrip('\n').split(',')
            ci = {k: i for i, k in enumerate(hdr)}
            for line in f:
                pr = line.rstrip('\n').split(',')
                if len(pr) >= len(hdr):
                    rows.append(pr)

        def g(r, k, d=0.0):
            try:
                return float(r[ci[k]])
            except Exception:
                return d

        official = g(rows[-1], 't_run') if rows else 0.0
        trig = None
        exit_cfg = None
        prev_was_guided = False
        for r in rows:
            x, y = g(r, 'x'), g(r, 'y')
            guide.update(x, y)
            tx, ty, mode = guide.desired_point(x, y)
            d_now = math.degrees(math.atan2(ty - y, tx - x))
            # 判断本帧是否"圆周引导仍在生效"
            orb1 = None
            for o in guide.orbits:
                if o['center'] is OBS_1:
                    orb1 = o
            if orb1 and orb1['i0'] <= guide.idx <= orb1['i1']:
                sw = abs(orb1.get('swept_deg', 0.0))
                guided = sw < ED
                if trig is None and not guided:
                    # 路径追踪单独算（关掉引导）
                    bx, by = guide._target_ahead(x, y)
                    d_path = math.degrees(math.atan2(by - y, bx - x))
                    # 圆周引导方向
                    cx, cy = orb1['center']
                    R = G['ORBIT_R_GUIDE_1']
                    LK = G['ORBIT_LOOKAHEAD']
                    rx, ry = x - cx, y - cy
                    rr = math.hypot(rx, ry)
                    d_c = None
                    if rr > 1e-3 and abs(rr - R) < LK < (rr + R):
                        co = (rr * rr + R * R - LK * LK) / (2.0 * rr * R)
                        ang = (math.atan2(ry, rx)
                               + orb1['sign'] * math.acos(max(-1.0, min(1.0, co))))
                        gx = cx + R * math.cos(ang)
                        gy = cy + R * math.sin(ang)
                        d_c = math.degrees(math.atan2(gy - y, gx - x))
                    trig = (g(r, 't_run'), x, y, math.hypot(x + 750, y),
                            d_now, d_path, d_c)
        if trig is None:
            w('%-17s %-8.2f  (未触发)' % (os.path.basename(path)[-19:-4], official))
            continue
        t, x, y, r1, d_now, d_path, d_c = trig
        dd = ('%.1f' % (d_path - d_c)) if (d_path is not None and d_c is not None) else 'n/a'
        w('%-17s %-8.2f t=%-6.3f %-8s %-8.1f %-9s %-9s %-9s' %
          (os.path.basename(path)[-19:-4], official, t, '(%.0f,%.0f)' % (x, y),
           r1, '%.1f' % (d_c if d_c is not None else float('nan')),
           '%.1f' % (d_path if d_path is not None else float('nan')), dd))
    w('')
    w('读法：')
    w('  "引导向" vs "路径向" 的差 = 切换时的航向跳变。')
    w('  差接近 0 表示放手点连续性完美（圆周切向 == 路径切向）。')
    w('  若差很大，说明放手时机会造成航向突变，需要调节阈值。')
    txt = '\n'.join(out)
    io.open(os.path.join(HERE, 'auto', '_exitreplay.txt'), 'w', encoding='utf-8').write(txt)
    sys.stdout.write(txt + '\nok -> auto/_exitreplay.txt\n')


if __name__ == '__main__':
    main()
