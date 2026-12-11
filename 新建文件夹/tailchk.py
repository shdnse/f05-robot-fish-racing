# -*- coding: utf-8 -*-
"""通用：从任意日志（tail_cmd 或 tail_angle）反算尾摆频率/幅度/均值。"""
import csv, io, math, sys, statistics as st

def load(f):
    return list(csv.DictReader(io.open(f, encoding='utf-8-sig', errors='replace')))

def check(path, t0=0.0, t1=1e9):
    rows = load(path)
    key = 'tail_cmd' if 'tail_cmd' in rows[0] else 'tail_angle'
    tkey = 't_run' if 't_run' in rows[0] else 'elapsed_s'
    sel = [(float(r[tkey]), float(r[key])) for r in rows
           if t0 <= float(r[tkey]) <= t1]
    if len(sel) < 20:
        print(path, '数据不足'); return
    ts = [s[0] for s in sel]; ta = [s[1] for s in sel]
    dts = [ts[i] - ts[i-1] for i in range(1, len(ts)) if ts[i] - ts[i-1] > 1e-6]
    mu = st.mean(ta)
    z = sum(1 for i in range(1, len(ta)) if (ta[i-1]-mu) < 0 <= (ta[i]-mu))
    span = ts[-1] - ts[0]
    slopes = sorted(abs(ta[i]-ta[i-1])/(ts[i]-ts[i-1])
                    for i in range(1, len(ta)) if ts[i]-ts[i-1] > 1e-6)
    print('%-26s n=%4d 尾角 均值%7.1f 幅度(p90|去均值|)%6.1f 向上过零%4d => %5.2f Hz  '
          '|斜率|p50 %6.1f p90 %6.1f  dt中位 %.4f'
          % (path.split('/')[-1], len(sel), mu,
             sorted(abs(v-mu) for v in ta)[int(len(ta)*0.9)], z, z/span,
             slopes[len(slopes)//2], slopes[int(len(slopes)*0.9)],
             sorted(dts)[len(dts)//2]))

for f in sys.argv[1:]:
    check(f)
