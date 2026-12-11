# -*- coding: utf-8 -*-
"""_exitverify.py —— 闭环验证「绕1 触发出弯推进 idx」是否真能让鱼离开圆周。

做法（半闭环）：
  * 用实机档案**真实回放**到触发帧（t≈4.5s, idx≈192, 已累计 360°）；
  * 从触发帧开始，改用**纯引导积分**（沿 desired_point 方向以 347mm/s 前进,
    并用 update() 推进 idx），模拟"如果当时就放手"会怎样；
  * 对比两个终点：
      A) 放手（新机制）  —— 从触发点积分到 idx>=i1+40
      B) 不放手（基线）  —— 直接读实机档案的后续真实轨迹
  * 输出两者的"多绕角 / 多耗时"。

局限：积分模型不能复现鱼的惯性/侧滑 ⇒ 只用于**判断"放手后鱼是否朝出弯方向走"**
      （即方向对不对），**不用来批准参数**（沿用铁律：离线只否决、不批准）。

用法：python _exitverify.py [N]
只读，不改任何文件，输出 auto/_exitverify.txt
"""
import glob
import io
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    p = os.path.join(HERE, 'test-codex2.py')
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
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    files = sorted(glob.glob(os.path.join(HERE, 'runs', 'fish_run_log_*.csv')))[-n:]
    G = load()
    pts = G['generate_path']()
    OBS1 = G['OBS_1']
    ED = G['ORBIT1_EXIT_DEG']
    V = 347.0                       # 实机标定航速 mm/s
    DT = 0.016                      # 控制周期

    out = []
    w = out.append
    w('=== 绕1 触发出弯：闭环方向验证（%d 局, EXIT_DEG=%.0f）===' % (len(files), ED))
    w('')
    for path in files:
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
        tag = os.path.basename(path)[-19:-4]
        if official <= 3.0:
            w('--- %s  官方 %.2fs (无效局，跳过)' % (tag, official))
            continue

        # ---- 1) 真实回放到触发帧 ----
        guide = G['PathGuide'](pts)
        trig_i = None
        for i, r in enumerate(rows):
            guide.update(g(r, 'x'), g(r, 'y'))
            orb1 = [o for o in guide.orbits if o['center'] is OBS1][0]
            if (orb1['i0'] <= guide.idx <= orb1['i1']
                    and abs(orb1.get('swept_deg', 0.0)) >= ED):
                trig_i = i
                break
        if trig_i is None:
            w('--- %s  官方 %.2fs  (未触发)' % (tag, official))
            continue

        # ---- 2) 基线：实机后续轨迹（不放手）----
        base_end = None
        for r in rows[trig_i:]:
            x, y = g(r, 'x'), g(r, 'y')
            if math.hypot(x + 750, y) < 200.0 + 120.0:
                base_end = (g(r, 't_run'), x, y)
        # ---- 3) 放手：闭环积分 ----
        x0, y0 = g(rows[trig_i], 'x'), g(rows[trig_i], 'y')
        t0 = g(rows[trig_i], 't_run')
        guide2 = G['PathGuide'](pts)
        # 先把 idx 回放到触发点
        for k in range(trig_i + 1):
            guide2.update(g(rows[k], 'x'), g(rows[k], 'y'))
        x, y, t = x0, y0, t0
        swept = 0.0
        prev_az = math.atan2(y, x + 750)
        n_it = 0
        while n_it < 6000:
            n_it += 1
            tx, ty, mode = guide2.desired_point(x, y)
            d = math.atan2(ty - y, tx - x)
            x += V * DT * math.cos(d)
            y += V * DT * math.sin(d)
            t += DT
            guide2.update(x, y)
            az = math.atan2(y, x + 750)
            da = az - prev_az
            while da > math.pi:
                da -= 2 * math.pi
            while da < -math.pi:
                da += 2 * math.pi
            swept += da
            prev_az = az
            if guide2.idx >= guide2.orbits[0]['i1'] + 30 and abs(y) < 80 and x > -700:
                break
        w('--- %s  官方 %.2fs' % (tag, official))
        w('    触发点   t=%.3f  (%.0f,%.0f)  r1=%.1f'
          % (t0, x0, y0, math.hypot(x0 + 750, y0)))
        if base_end:
            w('    基线出弯 t=%.3f  (%.0f,%.0f)   多耗 %.3fs'
              % (base_end[0], base_end[1], base_end[2], base_end[0] - t0))
        w('    放手积分 t=%.3f  (%.0f,%.0f)   多耗 %.3fs   离圆 r1=%.1f  swept后=%.0f°'
          % (t, x, y, t - t0, math.hypot(x + 750, y), math.degrees(swept)))
        w('')

    txt = '\n'.join(out)
    io.open(os.path.join(HERE, 'auto', '_exitverify.txt'), 'w', encoding='utf-8').write(txt)
    sys.stdout.write(txt + '\nok -> auto/_exitverify.txt\n')


if __name__ == '__main__':
    main()
