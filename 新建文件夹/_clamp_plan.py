# -*- coding: utf-8 -*-
"""离线评估：双向 clamp [LO,HI] 对 94 局 y_latch 的覆盖率与风险

口径：y_latch 是 LATCH 锁定的目标线。假设"目标线被压/抬后，出缝间隙随目标线单调"，
      用 94 局实测 (y_latch, clr_out) 拟合一个单调关系，估计改后 clr。
纯统计，不替代实机。
"""
import csv, glob, os

def g(r, k, d=0.0):
    try:
        return float(r[k])
    except Exception:
        return d

def y_latch_of(rows):
    for r in rows:
        if abs(g(r, 'tgt_y')) > 0.01 and r['mode'] == 'gate':
            return g(r, 'tgt_y')
    return None

dirs = ['runs', 'Scripts/project1/runs', 'auto/archive_oct5']
files = sorted(set(sum([glob.glob(d + '/fish_run_log_*.csv') for d in dirs], [])))

recs = []
for f in files:
    try:
        rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
    except Exception:
        continue
    if len(rows) < 100:
        continue
    T = g(rows[-1], 't_run')
    if T < 10:
        continue
    yl = y_latch_of(rows)
    if yl is None:
        continue
    clro = min(g(r, 'body_clear', 999) for r in rows if 0 <= g(r, 'x') <= 400)
    # 去重（同名文件两份）
    recs.append(dict(f=os.path.basename(f), T=T, yl=yl, clro=clro))
# 去重
seen = {}
for r in recs:
    seen[r['f']] = r
recs = list(seen.values())

print('unique runs:', len(recs))
bad = [r for r in recs if r['clro'] < 0]
print('fail(clr_out<0): %d = %.1f%%' % (len(bad), 100.0 * len(bad) / len(recs)))
print()
print('失败局按 y_latch:')
for r in sorted(bad, key=lambda r: r['yl']):
    print('   yl=%6.1f  clro=%7.1f  T=%6.2f' % (r['yl'], r['clro'], r['T']))
print()

# 分层看"若 clamp 到 [LO,HI] 会动的局"
for LO, HI in [(8, 20), (10, 18), (12, 16), (8, 16)]:
    moved_hi = [r for r in recs if r['yl'] > HI]
    moved_lo = [r for r in recs if r['yl'] < LO and r['yl'] > -900]
    untouched = [r for r in recs if LO <= r['yl'] <= HI]
    nbad_in = sum(1 for r in moved_hi + moved_lo if r['clro'] < 0)
    print('CLAMP [%d,%d]: 高侧动 %d 局(其中失败 %d) / 低侧动 %d 局 / 不动 %d 局' % (
        LO, HI, len(moved_hi), sum(1 for r in moved_hi if r['clro'] < 0),
        len(moved_lo), len(untouched)))
    if moved_hi:
        print('      高侧 yl 分布:', ['%.1f' % r['yl'] for r in sorted(moved_hi, key=lambda r: r['yl'])])
    if moved_lo:
        print('      低侧 yl 分布:', ['%.1f' % r['yl'] for r in sorted(moved_lo, key=lambda r: r['yl'])])
