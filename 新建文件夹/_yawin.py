# -*- coding: utf-8 -*-
"""第三判据验证：进走廊首帧的 |yaw| 与竖向速度 dy 是否能分离 OK/BAD"""
import csv, glob, os

def g(r, k, d=0.0):
    try:
        return float(r[k])
    except Exception:
        return d

recs = []
for d in ['auto/archive_cl20', 'auto/archive_cl820', 'auto/archive_cl1014', 'auto/archive_oct5']:
    for f in sorted(glob.glob(d + '/*.csv')):
        try:
            rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
        except Exception:
            continue
        if len(rows) < 100:
            continue
        T = g(rows[-1], 't_run')
        if T < 10:
            continue
        # 进走廊首帧
        gi = None
        for i, r in enumerate(rows):
            if r['mode'] == 'gate':
                gi = i
                break
        if gi is None or gi < 4:
            continue
        yaw_in = g(rows[gi], 'yaw_deg')
        y_in = g(rows[gi], 'y')
        x_in = g(rows[gi], 'x')
        # dy: 前 4 帧的平均竖向速度
        dy = (g(rows[gi], 'y') - g(rows[gi - 4], 'y')) / 4.0
        clr = min(g(r, 'body_clear', 999) for r in rows)
        clro = min(g(r, 'body_clear', 999) for r in rows if 0 <= g(r, 'x') <= 400)
        recs.append(dict(f=os.path.basename(f), T=T, yaw=yaw_in, yin=y_in,
                         xin=x_in, dy=dy, clr=clr, clro=clro))

# 去重
seen = {}
for r in recs:
    seen[r['f']] = r
recs = list(seen.values())

print('unique:', len(recs))
ok = [r for r in recs if r['clro'] >= 8 and r['T'] <= 15]
bad = [r for r in recs if not (r['clro'] >= 8 and r['T'] <= 15)]
print('OK=%d  BAD=%d' % (len(ok), len(bad)))
print()

def stat(name, arr):
    if not arr:
        return
    v = sorted(arr)
    n = len(v)
    print('  %-12s n=%3d  min=%7.2f  p25=%7.2f  med=%7.2f  p75=%7.2f  max=%7.2f' % (
        name, n, v[0], v[n // 4], v[n // 2], v[3 * n // 4], v[-1]))

for grp, d in [('OK', ok), ('BAD', bad)]:
    print(grp)
    stat('yaw_in', [abs(r['yaw']) for r in d])
    stat('y_in', [r['yin'] for r in d])
    stat('dy_4f', [r['dy'] for r in d])
    stat('x_in', [r['xin'] for r in d])
    print()

print('=== BAD 局逐个 ===')
print('%-26s %7s %8s %8s %8s %8s %8s' % ('file', 'T', 'yaw_in', 'y_in', 'dy', 'clro', 'x_in'))
for r in sorted(bad, key=lambda r: abs(r['yaw'])):
    print('%-26s %7.2f %8.1f %8.1f %8.2f %8.1f %8.0f' % (
        r['f'][-24:], r['T'], r['yaw'], r['yin'], r['dy'], r['clro'], r['xin']))

print()
print('=== |yaw_in| 分层：失败率 ===')
for lo, hi in [(0, 3), (3, 5), (5, 7), (7, 10), (10, 20)]:
    sel = [r for r in recs if lo <= abs(r['yaw']) < hi]
    if not sel:
        continue
    nb = sum(1 for r in sel if not (r['clro'] >= 8 and r['T'] <= 15))
    print('  |yaw_in| in [%2d,%2d): n=%3d  fail=%d (%.0f%%)' % (lo, hi, len(sel), nb, 100.0 * nb / len(sel)))
