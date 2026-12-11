# -*- coding: utf-8 -*-
"""
seg_compare.py —— 把一次跑按"参考脚本 test.py 的口径"拆段计时，便于对账。

口径（与参考 trace 分析一致，采样 0.05s 量化为"帧数"）：
  进弯1     : 起点 -> 绕1 入口（dist<(750,0)... 即 dist to (-750,0) 首次 <250）
  绕1       : 绕1 入口 -> 绕1 出口（dist 首次回到 >250 之后 x>-560）
  绕3开始   : 起点 -> 绕3 入口（dist to (750,0) 首次 <250）
  绕3       : 绕3 入口 -> 绕3 出口
  巡速      : 相邻帧 ≥0.005s 的速度中位
用法：python seg_compare.py <我们的日志csv> [更多csv...]
      python seg_compare.py ref            # 顺便打印参考 trace 的中位口径值
"""
import csv
import glob
import io
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REF_DIR = os.path.join(HERE, 'Fish427', 'Binaries', 'Win64')


def load(p):
    with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
        return list(csv.DictReader(fh))


def seg(rows):
    P = []
    for r in rows:
        try:
            P.append((float(r['x']), float(r['y']), float(r['elapsed_s'] if 'elapsed_s' in r and r['elapsed_s'] else r['t_run'])))
        except (KeyError, ValueError):
            continue
    if len(P) < 20:
        return None
    n = len(P)
    dt_med = st.median([P[i][2] - P[i - 1][2] for i in range(1, n)
                        if P[i][2] - P[i - 1][2] > 0.001] or [0.05])

    def d(i, c):
        return math.hypot(P[i][0] - c[0], P[i][1] - c[1])

    def window(center, x_after=None):
        idx = [i for i in range(n) if d(i, center) < 250.0]
        if not idx:
            return None, None, []
        seg_i = [idx[0]]
        for i in idx[1:]:
            if i - seg_i[-1] <= 4:
                seg_i.append(i)
            else:
                break
        return seg_i[0], seg_i[-1], seg_i

    i1a, i1b, s1 = window((-750.0, 0.0))
    i3a, i3b, s3 = window((750.0, 0.0))
    r1 = st.median([d(i, (-750.0, 0.0)) for i in s1]) if s1 else float('nan')
    r3 = st.median([d(i, (750.0, 0.0)) for i in s3]) if s3 else float('nan')
    vel = []
    path = 0.0
    for i in range(1, n):
        ddt = P[i][2] - P[i - 1][2]
        dl = math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])
        path += dl
        if ddt > 0.005:
            vel.append(dl / ddt)
    stop = i3b if i3b is not None else n - 1
    timed_len = sum(math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])
                    for i in range(1, stop + 1))
    return dict(
        t_end=P[-1][2],
        t_orbit1=P[i1a][2] if i1a is not None else float('nan'),
        dur_orbit1=(P[i1b][2] - P[i1a][2]) if i1a is not None else float('nan'),
        r1=r1,
        t_orbit3=P[i3a][2] if i3a is not None else float('nan'),
        dur_orbit3=(P[i3b][2] - P[i3a][2]) if i3a is not None else float('nan'),
        r3=r3,
        v_med=st.median(vel) if vel else float('nan'),
        path=path, timed=timed_len,
        dt_med=dt_med, n=n,
    )


def show(tag, m):
    if not m:
        print('%-42s 数据不足' % tag)
        return
    print('%-42s 总%6.2fs  进弯1 %5.2fs  绕1 %5.2fs(r%3.0f)  '
          '绕3开始%5.2fs 绕3 %5.2fs(r%3.0f)  巡速%3.0f  计时路程%5.0f'
          % (tag, m['t_end'], m['t_orbit1'], m['dur_orbit1'], m['r1'],
             m['t_orbit3'], m['dur_orbit3'], m['r3'], m['v_med'], m['timed']))


def main():
    args = sys.argv[1:]
    if not args:
        args = ['ref']
    if 'ref' in args:
        files = sorted(glob.glob(os.path.join(REF_DIR, 'depth_trace_*.csv')))
        ms = []
        for f in files:
            rows = load(f)
            if not rows:
                continue
            m = seg(rows)
            if m and m['t_end'] < 60 and 400 < m['timed'] < 12000:
                ms.append(m)
        ms.sort(key=lambda m: m['t_end'])
        print('=== 参考脚本 test.py 最快的 6 次（同口径）===')
        for m in ms[:6]:
            show('ref %.1fs' % m['t_end'], m)
        if ms:
            good = [m for m in ms if m['t_end'] <= 17.6]
            print()
            print('参考 (<=17.6s, n=%d) 中位：进弯1 %.2fs  绕1 %.2fs  r1 %.0f  '
                  '绕3开始 %.2fs  绕3 %.2fs  r3 %.0f  巡速 %.0f  计时路程 %.0f'
                  % (len(good),
                     st.median([m['t_orbit1'] for m in good]),
                     st.median([m['dur_orbit1'] for m in good]),
                     st.median([m['r1'] for m in good]),
                     st.median([m['t_orbit3'] for m in good]),
                     st.median([m['dur_orbit3'] for m in good]),
                     st.median([m['r3'] for m in good]),
                     st.median([m['v_med'] for m in good]),
                     st.median([m['timed'] for m in good])))
    for a in args:
        if a == 'ref':
            continue
        for f in sorted(glob.glob(a)):
            m = seg(load(f))
            show(os.path.basename(f), m)
            if m:
                print('    帧数 %d  采样间隔 %.3fs  全程路程 %.0f'
                      % (m['n'], m['dt_med'], m['path']))


if __name__ == '__main__':
    main()
