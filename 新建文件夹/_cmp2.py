# -*- coding: utf-8 -*-
"""_cmp2.py —— 两局并排逐帧对比（指定 x 区间）
用法: python _cmp2.py <A.csv> <B.csv> x0 x1 [step]
"""
import csv, io, sys

def trace(fp, x0, x1, step):
    rows = [r for r in csv.DictReader(io.open(fp, encoding='utf-8', errors='ignore')) if r.get('t_run')]
    out = []
    for r in rows:
        x = float(r['x'])
        if x0 <= x <= x1:
            out.append((float(r['t_run']), x, float(r['y']), float(r['z']),
                        float(r['speed']), float(r['yaw_deg']), float(r['roll_deg']), r.get('mode')))
    return out[::step]

def main():
    A, B = sys.argv[1], sys.argv[2]
    x0, x1 = float(sys.argv[3]), float(sys.argv[4])
    step = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    ta, tb = trace(A, x0, x1, step), trace(B, x0, x1, step)
    print('%-42s | %s' % (A.split('_')[-1], B.split('_')[-1]))
    print('%-42s | %s' % ('t     x     y     z   sp  yaw  roll mode', 't     x     y     z   sp  yaw  roll mode'))
    n = max(len(ta), len(tb))
    for i in range(n):
        sa = ('%5.2f %5.0f %6.1f %4.0f %5.0f %5.1f %5.1f %-7s' % ta[i][:8]) if i < len(ta) else ' ' * 42
        sb = ('%5.2f %5.0f %6.1f %4.0f %5.0f %5.1f %5.1f %-7s' % tb[i][:8]) if i < len(tb) else ''
        print('%s | %s' % (sa, sb))

if __name__ == '__main__':
    main()
