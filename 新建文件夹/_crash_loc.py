# -*- coding: utf-8 -*-
"""_crash_loc.py —— 逐帧定位"擦碰帧"发生在赛道的哪一段。

看 runs/fish_run_log_*.csv 里的 body_clear（瞬时最小间隙），把所有 <0 的帧
按 x 坐标 / mode / 段归类，输出到 auto/_crash_loc.txt。

用法：python _crash_loc.py [起始时间戳，如 20260929_1828]
"""
import csv
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'runs')
OUT = os.path.join(HERE, 'auto', '_crash_loc.txt')

SINCE = sys.argv[1] if len(sys.argv) > 1 else ''


def main():
    fs = sorted(f for f in os.listdir(RUNS)
                if f.startswith('fish_run_log_') and f.endswith('.csv'))
    fs = [f for f in fs if f >= 'fish_run_log_' + SINCE] if SINCE else fs

    o = []
    w = o.append
    w('共 %d 个跑次档案（筛选 since=%r）' % (len(fs), SINCE))
    w('')

    hdr_done = False
    agg = {}            # x 桶 -> 次数
    by_mode = {}
    rows_out = []

    for f in fs:
        p = os.path.join(RUNS, f)
        try:
            with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
                rows = list(csv.DictReader(fh))
        except Exception as e:
            w('!! %s 读取失败 %s' % (f, e))
            continue
        if not rows:
            continue
        if not hdr_done:
            w('列名：%s' % ', '.join(rows[0].keys()))
            w('')
            hdr_done = True

        def num(r, k, d=float('nan')):
            try:
                return float(r[k])
            except (KeyError, TypeError, ValueError):
                return d

        bad = []
        for r in rows:
            c = num(r, 'body_clear')
            if c == c and c < 0:
                bad.append((c, num(r, 'x'), num(r, 'y'), r.get('mode'),
                            num(r, 'path_idx'), num(r, 'yaw_deg'),
                            num(r, 't_run')))
        if not bad:
            continue
        mn = min(bad, key=lambda z: z[0])
        rows_out.append((f, mn, bad))
        for c, x, y, m, idx, yaw, t in bad:
            b = int(x // 100) * 100
            agg[b] = agg.get(b, 0) + 1
            by_mode[m] = by_mode.get(m, 0) + 1

    w('=== 有擦碰(<0)的局 ===')
    w('| 档案 | 最差间隙 | 发生在 x | y | mode | path_idx | yaw | t | 负帧数 |')
    w('|---|---|---|---|---|---|---|---|---|')
    for f, mn, bad in rows_out:
        c, x, y, m, idx, yaw, t = mn
        w('| %s | %.1f | %.0f | %.0f | %s | %s | %.1f | %.2f | %d |'
          % (f[-19:-4], c, x, y, m, idx, yaw, t, len(bad)))
    w('')

    w('=== 所有负帧按 x 区间统计 ===')
    w('')
    w('| x 区间 | 负帧数 |')
    w('|---|---|')
    for b in sorted(agg):
        w('| %d ~ %d | %d |' % (b, b + 100, agg[b]))
    w('')
    w('=== 所有负帧按 mode 统计 ===')
    w('')
    for m, n in sorted(by_mode.items(), key=lambda kv: -kv[1]):
        w('- %s : %d' % (m, n))
    w('')

    w('=== 每个局里"负帧"的 x 轨迹（看集中在哪）===')
    w('')
    for f, mn, bad in rows_out:
        xs = [z[1] for z in bad]
        w('- %s : x = %s' % (f[-19:-4], ' '.join('%.0f' % v for v in xs)))

    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    print('ok ->', OUT)


if __name__ == '__main__':
    main()
