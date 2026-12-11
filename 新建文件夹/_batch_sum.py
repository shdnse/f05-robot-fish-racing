# -*- coding: utf-8 -*-
"""_batch_sum.py —— 汇总 autorun2.py 的批次日志（每局的间隙/分段/过门对齐）。

用法：python _batch_sum.py _batch_g480.log [更多日志...]
输出：auto/_batch_sum.txt（同时打印）

它解析 autorun2 每局打印的两行：
  [tag] 官方 15.33s  用   16s
       间隙   25.0 (负 0 帧)  z  338~ 340  r1 203 r3 205  绕1 1.44 绕3 1.93 过门 1 终点 0  巡速 376  慢帧  2%
       分段 path 3.48 orbit 10.48 gate 1.27  总 15.32s   过门|yaw|峰 5.2° yaw_err峰 3.8°  最低速 271
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto', '_batch_sum.txt')

RE_HDR = re.compile(r'\[(\w+)\]\s*官方\s*([\d.]+)s')
RE_CLR = re.compile(r'间隙\s*(-?[\d.]+)\s*\(负\s*(\d+)\s*帧\)\s*z\s*(-?[\d.]+)~\s*(-?[\d.]+)'
                    r'.*?r1\s*(-?[\d.]+)\s*r3\s*(-?[\d.]+)')
RE_SEG = re.compile(r'分段\s*path\s*([\d.]+)\s*orbit\s*([\d.]+)\s*gate\s*([\d.]+)\s*总\s*([\d.]+)s'
                    r'.*?过门\|yaw\|峰\s*([\d.]+)°\s*yaw_err峰\s*([\d.]+)°')


def main():
    logs = sys.argv[1:] or ['_batch_g480.log']
    o = []
    w = o.append
    for lg in logs:
        p = lg if os.path.isabs(lg) else os.path.join(HERE, lg)
        if not os.path.exists(p):
            w('!! 找不到 %s' % lg)
            continue
        rows = []
        cur = None
        lines = None
        for enc in ('utf-8', 'gbk'):
            try:
                txt = io.open(p, encoding=enc, errors='strict').read()
            except (UnicodeDecodeError, LookupError):
                continue
            if '间隙' in txt:
                lines = txt.split('\n')
                break
        if lines is None:
            lines = io.open(p, encoding='utf-8', errors='replace').read().split('\n')
        for ln in lines:
            m = RE_HDR.search(ln)
            if m:
                if cur:
                    rows.append(cur)
                cur = dict(tag=m.group(1), t=float(m.group(2)), clr=None, neg=None,
                           r1=None, r3=None, seg=None, gyaw=None, gerr=None,
                           zlo=None, zhi=None)
                continue
            if cur is None:
                continue
            m = RE_CLR.search(ln)
            if m:
                cur['clr'] = float(m.group(1))
                cur['neg'] = int(m.group(2))
                cur['zlo'] = float(m.group(3))
                cur['zhi'] = float(m.group(4))
                cur['r1'] = float(m.group(5))
                cur['r3'] = float(m.group(6))
                continue
            m = RE_SEG.search(ln)
            if m:
                cur['seg'] = [float(m.group(i)) for i in range(1, 5)]
                cur['gyaw'] = float(m.group(5))
                cur['gerr'] = float(m.group(6))
        if cur:
            rows.append(cur)

        ok = [r for r in rows if r['t'] is not None]
        w('===== %s =====' % os.path.basename(p))
        w('有效 %d 局' % len(ok))
        if not ok:
            continue
        ts = sorted(r['t'] for r in ok)
        clrs = sorted(r['clr'] for r in ok if r['clr'] is not None)
        negs = [r for r in ok if (r['neg'] or 0) > 0]
        w('  最好 %.2fs   中位 %.2fs   最差 %.2fs   <16s: %d/%d (%.0f%%)'
          % (ts[0], ts[len(ts) // 2], ts[-1],
             sum(1 for x in ts if x < 16.0), len(ts),
             100.0 * sum(1 for x in ts if x < 16.0) / len(ts)))
        w('  有擦柱(负帧>0)的局: %d/%d (%.0f%%)'
          % (len(negs), len(ok), 100.0 * len(negs) / len(ok)))
        zdex = [r for r in ok if r['zlo'] is not None and r['zhi'] - r['zlo'] > 30.0]
        if zdex:
            w('  ⚠️ 泳层失控局(zk 极差>30): %d/%d  -> %s'
              % (len(zdex), len(ok), ' '.join(r['tag'] for r in zdex)))
        if clrs:
            w('  最小间隙: 最差 %.1f  中位 %.1f  最好 %.1f mm'
              % (clrs[0], clrs[len(clrs) // 2], clrs[-1]))
        w('  每局最小间隙: %s' % ' '.join('%.0f' % r['clr'] for r in ok
                                          if r['clr'] is not None))
        if clrs:
            w('  间隙>=12mm(SAFE_GAP) 的局: %d/%d'
              % (sum(1 for c in clrs if c >= 12.0), len(clrs)))
        w('')
        w('  %-8s %-7s %-7s %-6s %-13s %-6s %-6s %-6s %-6s %-6s %-6s'
          % ('tag', '官方T', '间隙', '负帧', 'zk范围', 'r1', 'r3', 'p', 'o', 'g', 'gyaw'))
        for r in sorted(ok, key=lambda z: z['t']):
            seg = r['seg'] or [float('nan')] * 4
            zr = ('%.0f~%.0f' % (r['zlo'], r['zhi'])
                  if r['zlo'] is not None else '-')
            w('  %-8s %-7.2f %-7.1f %-6s %-13s %-6s %-6s %-6.2f %-6.2f %-6.2f %-6s'
              % (r['tag'], r['t'], r['clr'] if r['clr'] is not None else -999,
                 r['neg'], zr, r['r1'], r['r3'], seg[0], seg[1], seg[2],
                 r['gyaw']))
        w('')
    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    sys.stdout.write('\n'.join(o) + '\nok -> %s\n' % OUT)


if __name__ == '__main__':
    main()
