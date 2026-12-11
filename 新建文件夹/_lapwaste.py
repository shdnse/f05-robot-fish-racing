# -*- coding: utf-8 -*-
"""_lapwaste.py —— 精确量化「绕障碍1 合规后仍继续绕」浪费的时长。

口径：完全复刻策略 Diagnostic 的计圈公式（330mm 邻近门限 + 方位角增量累计），
逐帧累计 |lap1|，记录 **首次达到 1.00 圈的时刻** 与 **离开绕1 段（到柱心≥330mm）的时刻**，
两者之差 = 纯浪费。

同时给出：达 1.00 圈时的 x/y、以及出口段画出的额外弧长。
只读 runs/ 档案。
"""
import csv, glob, os, math, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'runs')
OBS1 = (-750.0, 0.0)


def main():
    fs = sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_2026*.csv')))[-16:]
    print(f"{'档案':<20}{'达1.00圈@t':>11}{'离开@t':>9}{'浪费s':>8}"
          f"{'达标记时x':>10}{'达标记时r':>10}{'extra圈':>9}")
    W = []
    for f in fs:
        r = list(csv.DictReader(open(f, encoding='utf-8', errors='ignore')))
        if not r:
            continue
        if max(float(x['t_run']) for x in r) > 20:
            continue
        prev = None
        cum = 0.0
        t_hit = None
        x_hit = r_hit = None
        t_end = None
        cum_end = 0.0
        for x in r:
            px, py = float(x['x']) - OBS1[0], float(x['y']) - OBS1[1]
            rr = math.hypot(px, py)
            if rr >= 330.0:
                prev = None
                continue
            a = math.atan2(py, px)
            if prev is not None:
                da = (a - prev + math.pi) % (2 * math.pi) - math.pi
                cum += da / (2 * math.pi)
                if abs(cum) >= 1.0 and t_hit is None:
                    t_hit = float(x['t_run'])
                    x_hit = float(x['x'])
                    r_hit = rr
            prev = a
            t_end = float(x['t_run'])
            cum_end = abs(cum)
        if t_hit and t_end and t_end > t_hit:
            W.append(t_end - t_hit)
            print(f"{os.path.basename(f)[15:]:<20}{t_hit:>11.2f}{t_end:>9.2f}{t_end-t_hit:>8.2f}"
                  f"{x_hit:>10.0f}{r_hit:>10.0f}{cum_end-1.0:>9.3f}")
    if W:
        print('-' * 77)
        print(f"★ 绕1 达成合规 1.00 圈后，中位还要多跑 {st.median(W):.2f}s 才离开绕1 段"
              f"（n={len(W)}）")
        print(f"   最好 {min(W):.2f}s   最差 {max(W):.2f}s")
        print()
        print(f"   若这段能被压掉一半，中位可省 ≈{st.median(W)/2:.2f}s")


if __name__ == '__main__':
    main()
