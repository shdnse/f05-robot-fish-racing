# -*- coding: utf-8 -*-
"""_peek.py <log> —— 打印 body_clear 最小附近 ±15 帧，及 z/roll/pitch 轨迹极值。"""
import io, sys
f = sys.argv[1]
rows = []
with io.open(f, encoding='utf-8', errors='replace') as fh:
    h = fh.readline().strip().split(',')
    I = {k: h.index(k) for k in ['frame','t_run','x','y','z','yaw_deg','pitch_deg','roll_deg','speed','mode','body_clear']}
    for line in fh:
        p = line.rstrip('\n').split(',')
        if len(p) < len(h): continue
        try:
            rows.append({k: p[i] for k, i in I.items()})
        except Exception: pass
# 最小 body_clear
mn = min(rows, key=lambda r: float(r['body_clear']))
mi = rows.index(mn)
print('min body_clear=%.1f at frame %s t=%s  x=%s y=%s z=%s yaw=%s pitch=%s roll=%s mode=%s' % (
    float(mn['body_clear']), mn['frame'], mn['t_run'], mn['x'], mn['y'], mn['z'], mn['yaw_deg'], mn['pitch_deg'], mn['roll_deg'], mn['mode']))
print('--- 最小间隙附近 ±12 帧 ---')
print('%5s %7s %9s %9s %7s %7s %7s %7s %7s %6s %s' % ('frm','t','x','y','z','yaw','pitch','roll','spd','clr','mode'))
for r in rows[max(0,mi-12):mi+13]:
    print('%5s %7s %9s %9s %7s %7s %7s %7s %7s %6s %s' % (
        r['frame'], r['t_run'], r['x'], r['y'], r['z'], r['yaw_deg'], r['pitch_deg'], r['roll_deg'], r['speed'], r['body_clear'], r['mode']))
# 极值
import statistics as st
for k in ['z','pitch_deg','roll_deg']:
    vs = [float(r[k]) for r in rows]
    print('%s: min %.2f max %.2f' % (k, min(vs), max(vs)))
