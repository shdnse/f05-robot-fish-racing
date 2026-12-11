# -*- coding: utf-8 -*-
"""_rate.py —— 批次成绩口径速览：≤14.6 / ≤16 / 擦柱 / 泳层失控 / 中位。

用法：python _rate.py _batch_lk170B.log [更多日志...]
"""
import io
import os
import re
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RE_HDR = re.compile(r'\[(\w+)\]\s*官方\s*([\d.]+)s')
RE_CLR = re.compile(r'间隙\s*(-?[\d.]+)\s*\(负\s*(\d+)\s*帧\)\s*z\s*(-?[\d.]+)~\s*(-?[\d.]+)')


def parse(p):
    txt = io.open(p, encoding='utf-8', errors='replace').read()
    rows = []
    cur = None
    for ln in txt.split('\n'):
        m = RE_HDR.search(ln)
        if m:
            if cur:
                rows.append(cur)
            cur = dict(tag=m.group(1), t=float(m.group(2)), clr=None, neg=None, zlo=None, zhi=None)
            continue
        if cur is None:
            continue
        m = RE_CLR.search(ln)
        if m:
            cur['clr'] = float(m.group(1))
            cur['neg'] = int(m.group(2))
            cur['zlo'] = float(m.group(3))
            cur['zhi'] = float(m.group(4))
    if cur:
        rows.append(cur)
    return rows


def main():
    allrows = []
    for lg in sys.argv[1:]:
        p = lg if os.path.isabs(lg) else os.path.join(HERE, lg)
        rows = parse(p)
        allrows.extend(rows)
        ts = sorted(r['t'] for r in rows)
        if not ts:
            print('%s: 无数据' % lg)
            continue
        clr = [r['clr'] for r in rows if r['clr'] is not None]
        zsp = [r for r in rows if r['zlo'] is not None and r['zhi'] - r['zlo'] > 30]
        negs = [r for r in rows if (r['neg'] or 0) > 0]
        print('===== %s =====' % os.path.basename(p))
        print('  有效 %d 局  最好 %.2f  中位 %.2f  最差 %.2f' % (len(rows), ts[0], st.median(ts), ts[-1]))
        print('  ≤14.60: %d/%d (%.0f%%)   ≤15.00: %d/%d (%.0f%%)   ≤16: %d/%d (%.0f%%)' % (
            sum(1 for x in ts if x <= 14.6), len(ts), 100 * sum(1 for x in ts if x <= 14.6) / len(ts),
            sum(1 for x in ts if x <= 15.0), len(ts), 100 * sum(1 for x in ts if x <= 15.0) / len(ts),
            sum(1 for x in ts if x <= 16.0), len(ts), 100 * sum(1 for x in ts if x <= 16.0) / len(ts)))
        print('  擦柱(负帧>0): %d/%d (%.1f%%)   泳层失控(zk极差>30): %d/%d (%.1f%%)   稳定性(1-乱跑): %.1f%%' % (
            len(negs), len(rows), 100 * len(negs) / len(rows),
            len(zsp), len(rows), 100 * len(zsp) / len(rows),
            100 * (1 - len(zsp) / len(rows))))
        if clr:
            print('  最小间隙: 最差 %.1f  中位 %.1f  最好 %.1f' % (min(clr), st.median(clr), max(clr)))
        print()
    if len(sys.argv) > 2:
        ts = sorted(r['t'] for r in allrows)
        print('===== 合计 %d 局 ===== 中位 %.2f  最差 %.2f  ≤14.6 %.0f%%  ≤16 %.0f%%' % (
            len(ts), st.median(ts), ts[-1],
            100 * sum(1 for x in ts if x <= 14.6) / len(ts),
            100 * sum(1 for x in ts if x <= 16.0) / len(ts)))


if __name__ == '__main__':
    main()
