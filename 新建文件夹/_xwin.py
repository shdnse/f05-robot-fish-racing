# -*- coding: utf-8 -*-
"""_xwin.py —— 按 x 位置切窗，量化「绕1 柱顶 → 出口 → 爬升」各段耗时。

切窗（x 单调递增）：
  W1: x=-945 -> -640   绕1 柱顶到路径出口（这段就是"多绕 0.17 圈"的物理载体）
  W2: x=-640 -> -300   出弯爬升
  W3: x=-300 -> 0      过门走廊

用法：python _xwin.py [N]     默认最近 10 局
只读，输出 auto/_xwin.txt
"""
import glob
import io
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    fs = sorted(glob.glob(os.path.join(HERE, 'runs', 'fish_run_log_*.csv')))[-n:]
    out = []
    w = out.append
    w('%-20s %-8s %-8s %-8s %-9s %-9s %-9s' %
      ('档案', '官方', 't@-945', 't@-640', 'W1', 'W2', 'W3'))
    acc = [[], [], []]
    for p in fs:
        rows = []
        with io.open(p, encoding='utf-8') as f:
            hdr = f.readline().rstrip('\n').split(',')
            ci = {k: i for i, k in enumerate(hdr)}
            for line in f:
                pr = line.rstrip('\n').split(',')
                if len(pr) >= len(hdr):
                    rows.append(pr)
        if not rows:
            continue
        official = float(rows[-1][ci['t_run']])

        def tAtX(xt):
            for r in rows:
                try:
                    if float(r[ci['x']]) >= xt:
                        return float(r[ci['t_run']])
                except Exception:
                    pass
            return None

        t1, t2, t3, t4 = (tAtX(-945), tAtX(-640), tAtX(-300), tAtX(0))
        tag = os.path.basename(p)[-19:-4]
        if None in (t1, t2, t3, t4):
            w('%-20s %-8.2f n/a' % (tag, official))
            continue
        w1, w2, w3 = t2 - t1, t3 - t2, t4 - t3
        acc[0].append(w1)
        acc[1].append(w2)
        acc[2].append(w3)
        w('%-20s %-8.2f %-8.3f %-8.3f %-9.3f %-9.3f %-9.3f'
          % (tag, official, t1, t2, w1, w2, w3))
    w('')
    for i, name in enumerate(('W1 -945→-640 绕1柱顶到出口',
                              'W2 -640→-300 出弯爬升',
                              'W3 -300→0   过门走廊')):
        if acc[i]:
            w('%s : 中位 %.3fs  最好 %.3fs  最差 %.3fs  极差 %.3fs'
              % (name, st.median(acc[i]), min(acc[i]), max(acc[i]),
                 max(acc[i]) - min(acc[i])))
    txt = '\n'.join(out)
    io.open(os.path.join(HERE, 'auto', '_xwin.txt'), 'w', encoding='utf-8').write(txt)
    sys.stdout.write(txt + '\nok -> auto/_xwin.txt\n')


if __name__ == '__main__':
    main()
