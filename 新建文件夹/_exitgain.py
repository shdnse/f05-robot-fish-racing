# -*- coding: utf-8 -*-
"""_exitgain.py —— 估计「绕1 累计角触发出弯」能省多少。

方法（半经验，仅用于比较方向与量级）：
  1) 从 13 局实机档案里，取**每局触发帧**的 (t, idx, x, y, swept)；
  2) 取**每局实际出弯帧**（最后一次 r1≈200 圆上的帧）的 (t, idx, swept)；
  3) 触发帧已达标（swept>=360），出弯帧的 swept 表明鱼实际多绕了多少。

  再用实机标定的"绕1 平均角速度"换算：
     ω = (swept_end - swept_trig) / (t_end - t_trig)   [deg/s]
  如果机制能让鱼在触发后立刻停止绕圈（理想情形），
  则理论节省 = (swept_end - swept_trig)/360 * 每圈耗时。
  实际节省取一个保守折扣（因为放手后鱼仍需走完出弯的径向偏移）。

用法：python _exitgain.py [N]     默认 N=13
只读，不改任何文件，输出 auto/_exitgain.txt
"""
import glob
import io
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OBS1 = (-750.0, 0.0)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 13
    files = sorted(glob.glob(os.path.join(HERE, 'runs', 'fish_run_log_*.csv')))[-n:]
    out = []
    w = out.append
    w('=== 绕1 触发出弯：可省时长估计（%d 局）===' % len(files))
    w('')
    w('%-17s %-7s %-9s %-9s %-9s %-9s %-9s %-9s' %
      ('局', '官方s', '触发t', '出弯t', '多绕角°', '多绕圈', '多绕s', '可省s'))
    saves = []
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
        prev = None
        swept = 0.0
        trig = None
        last = None
        for r in rows:
            x, y = g(r, 'x'), g(r, 'y')
            rr = math.hypot(x + 750.0, y)
            a = math.degrees(math.atan2(y, x + 750.0))
            if abs(rr - 200.0) < 120.0:
                if prev is not None:
                    d = a - prev
                    while d > 180:
                        d -= 360
                    while d < -180:
                        d += 360
                    swept += d
                prev = a
                last = (g(r, 't_run'), abs(swept), rr)
                if trig is None and abs(swept) >= 360.0:
                    trig = (g(r, 't_run'), abs(swept))
            else:
                prev = None
        if trig is None or last is None or official <= 0:
            w('%-17s %-7.2f  (不适用)' % (os.path.basename(path)[-19:-4], official))
            continue
        t_trig, sw_trig = trig
        t_end, sw_end, _ = last
        extra_deg = sw_end - sw_trig
        extra_lap = extra_deg / 360.0
        dt = t_end - t_trig
        # 每圈耗时（用本局绕1 段的实测角速度换算）
        lap_time = (360.0 / extra_deg) * dt if extra_deg > 1e-6 else 0.0
        # 保守折扣：假设机制只能吃掉多绕角里的 60%（剩余 40% 是不可避免的径向展开）
        save = 0.60 * dt
        saves.append(save)
        w('%-17s %-7.2f %-9.3f %-9.3f %-9.1f %-9.3f %-9.3f %-9.3f' %
          (os.path.basename(path)[-19:-4], official, t_trig, t_end,
           extra_deg, extra_lap, dt, save))
    w('')
    if saves:
        saves.sort()
        mid = saves[len(saves) // 2]
        w('可省时长：中位 %.3fs  最好 %.3fs  最差 %.3fs  （折扣 60%%，保守）'
          % (mid, saves[0], saves[-1]))
        w('⇒ 若机制见效，当前中位 15.28s 预期降到 %.2fs' % (15.28 - mid))
    txt = '\n'.join(out)
    io.open(os.path.join(HERE, 'auto', '_exitgain.txt'), 'w', encoding='utf-8').write(txt)
    sys.stdout.write(txt + '\nok -> auto/_exitgain.txt\n')


if __name__ == '__main__':
    main()
