# -*- coding: utf-8 -*-
"""离线：LATCH 上钳位 CLAMP 对门区目标 y / 出缝间隙的影响估计

口径：以 x=-270 附近（LATCH 触发点）的实测 y 作为 y_latch 估计值，
      目标线 ty = clamp(y_latch, -C, +C)；用"鱼会向 ty 收敛"的经验要
      评估 ty 越高，出缝后 x=180 处的间隙越小。
该脚本只做统计对照，不替代实机。
"""
import csv, glob, os

CAND_CLAMP = [12, 16, 20, 25, 30]

def g(r, k):
    try:
        return float(r[k])
    except Exception:
        return 0.0

files = sorted(glob.glob('runs/fish_run_log_20261005_*.csv'), key=os.path.getmtime)
print('%-24s %6s %8s %8s %8s' % ('file', 'T', 'y_latch', 'clr@180', 'y@180'))
print('-' * 62)
recs = []
for f in files:
    rows = list(csv.DictReader(open(f, encoding='utf-8-sig')))
    T = g(rows[-1], 't_run')
    # LATCH 触发点：找 tgt_y 第一次变成非 0 的帧
    y_latch = None
    for r in rows:
        ty = g(r, 'tgt_y')
        if abs(ty) > 0.01 and r['mode'] == 'gate':
            y_latch = ty
            break
    # x≈180 处
    cand = [r for r in rows if abs(g(r, 'x') - 180) < 6]
    c180 = min(g(r, 'body_clear') for r in cand) if cand else None
    y180 = cand[0] and g(cand[0], 'y') if cand else None
    recs.append((f, T, y_latch, c180, y180))
    print('%-24s %6.2f %8.1f %8s %8s' % (
        f[-24:], T, y_latch if y_latch is not None else -1,
        ('%.1f' % c180) if c180 is not None else '-',
        ('%.0f' % y180) if y180 is not None else '-'))

print()
print('=== 模拟：各 CLAMP 上限下，LATCH 目标线 ty 与"是否高于安全线" ===')
print('经验安全线：出缝爬升段(0..400)最小间隙 >= 8mm 视为安全；'
      '从 12 个干净局看 y_latch∈[12.9] 时 clr@180≈27~43')
for C in CAND_CLAMP:
    n_bad = 0
    detail = []
    for f, T, yl, c180, y180 in recs:
        if yl is None:
            continue
        ty = max(-C, min(C, yl))
        # 粗糙经验：残余偏离 = yl - ty（正=入口偏高被削掉的量）
        cut = yl - ty
        detail.append((f[-24:], yl, ty, cut, T))
    print('CLAMP=%2d : 各局 (y_latch -> ty, 削掉量)' % C)
    for nm, yl, ty, cut, T in detail:
        flag = ' <CUT>' if cut > 0.5 else ''
        print('    %-24s yl=%6.1f ty=%6.1f cut=%5.1f T=%6.2f%s' % (nm, yl, ty, cut, T, flag))
