# -*- coding: utf-8 -*-
"""_laporigin.py —— 定位「绕障碍1 多绕」的**物理来源帧**。

口径：与策略计圈器 Diagnostic.update() 相同 —— 以 330mm 邻近门限 + 方位角增量累计。
本脚本对每局：
  1) 复算累计扫掠角 / 等效圈数（绕1、绕3）；
  2) 找出"累计首次达到 1.00 圈"的帧 → 记录 t、x、y、r1、yaw、mode、path_idx；
  3) 找出"绕1 实际结束"帧（离开 r1≈200 圆、path_idx 越过绕1 段）；
  4) 打印 t ∈ [4.0, 6.5] 的逐帧细节，看脱离过程。

用法：python _laporigin.py [局数N]   默认取 runs/ 最新 13 个档案。
只读，不改任何文件。
"""
import glob
import io
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OBS1 = (-750.0, 0.0)
GATE_R = 330.0          # 邻近门限（与策略一致）
STRIDE = 8.0            # 路径步长


def r1_of(x, y):
    return math.hypot(x - OBS1[0], y - OBS1[1])


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 13
    files = sorted(glob.glob(os.path.join(HERE, 'runs', 'fish_run_log_*.csv')))[-n:]
    out = []
    w = out.append
    w('=== 绕障碍1 多绕：物理来源定位（%d 局）===' % len(files))
    w('')
    for path in files:
        rows = []
        with io.open(path, encoding='utf-8') as f:
            hdr = f.readline().rstrip('\n').split(',')
            ci = {k: i for i, k in enumerate(hdr)}
            for line in f:
                p = line.rstrip('\n').split(',')
                if len(p) < len(hdr):
                    continue
                try:
                    rows.append(p)
                except Exception:
                    pass
        if not rows:
            continue

        def g(r, k):
            try:
                return float(r[ci[k]])
            except Exception:
                return 0.0

        tag = os.path.basename(path)[-19:-4]

        # ---- 复算绕1 的扫掠角 ----
        prev = None
        swept = 0.0
        cross1 = None       # 首次达到 1.00 圈
        last_in = None      # 最后一次仍在 r1 圆上
        prev_in = None
        for r in rows:
            x, y = g(r, 'x'), g(r, 'y')
            rr = r1_of(x, y)
            a = math.degrees(math.atan2(y - OBS1[1], x - OBS1[0]))
            if prev is not None and abs(rr - 200.0) < 120.0:
                d = a - prev
                while d > 180:
                    d -= 360
                while d < -180:
                    d += 360
                swept += d
            if abs(rr - 200.0) < 120.0:
                prev = a
                last_in = r
                if prev_in is None:
                    prev_in = r
            else:
                prev = None
            if cross1 is None and abs(swept) >= 360.0:
                cross1 = (r, abs(swept) / 360.0)

        lap1_col = g(rows[-1], 'lap1')
        orbit_end = last_in

        w('--- %s  lap1列=%.3f  复算扫掠=%.1f°(%.3f圈) ---'
          % (tag, lap1_col, swept, abs(swept) / 360.0))
        if cross1 is not None:
            r, cyc = cross1
            w('    ★ 首次达 1.00 圈: t=%.3fs  (%.1f,%.1f)  r1=%.1f  yaw=%.1f  mode=%s  idx=%d  等效%.3f圈'
              % (g(r, 't_run'), g(r, 'x'), g(r, 'y'), r1_of(g(r, 'x'), g(r, 'y')),
                 g(r, 'yaw_deg'), r[ci['mode']], int(g(r, 'path_idx')), cyc))
        if orbit_end is not None:
            w('    ◆ 绕1 段末帧     : t=%.3fs  (%.1f,%.1f)  r1=%.1f  yaw=%.1f  mode=%s  idx=%d  等效%.3f圈'
              % (g(orbit_end, 't_run'), g(orbit_end, 'x'), g(orbit_end, 'y'),
                 r1_of(g(orbit_end, 'x'), g(orbit_end, 'y')),
                 g(orbit_end, 'yaw_deg'), orbit_end[ci['mode']],
                 int(g(orbit_end, 'path_idx')), abs(swept) / 360.0))
            if cross1 is not None:
                dt = g(orbit_end, 't_run') - g(cross1[0], 't_run')
                w('    ⇒ 合规后仍绕 %.3fs' % dt)
        w('')

    io.open(os.path.join(HERE, 'auto', '_laporigin.txt'), 'w', encoding='utf-8').write(
        '\n'.join(out))
    sys.stdout.write('\n'.join(out))
    sys.stdout.write('\nok -> auto/_laporigin.txt\n')


if __name__ == '__main__':
    main()
