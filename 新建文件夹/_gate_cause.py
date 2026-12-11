# -*- coding: utf-8 -*-
"""门区失控的因果方向判别（只用 auto/log_*.csv 档案，不占仿真器）。

上一版发现"走廊内 |yaw| 峰"与擦碰强相关（>25° → 91% 擦碰），但**有反向因果风险**：
碰撞本身会弹跳并抬高 yaw。所以必须把窗口切开：
  门柱占 x∈[-100,+100]（GATE_UPPER/LOWER 200×200 @ (0,±175)）。
  W_before = x∈[-300,-100) —— 擦碰**之前**，这里的 yaw 才是"原因"；
  W_post   = x∈[-100,+100] —— 门柱区，擦碰在这里发生；
  W_after  = x∈[100, 250]  —— 出门后。

若 W_before 的 |yaw| 峰 就能分开干净/擦碰 ⇒ 失控在进柱前已发生（引导律/控制器的锅）。
若 W_before 干净、W_post 才炸 ⇒ 是柱前那几帧才起的振（更接近"入柱时机/相位"问题）。

用法：python _gate_cause.py
输出：auto/_gate_cause.txt
"""
import csv
import glob
import io
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto')
lines = []


def P(s=''):
    lines.append(s)


def load(p):
    try:
        with io.open(p, encoding='utf-8-sig', errors='replace') as fh:
            return list(csv.DictReader(fh))
    except Exception:
        return []


def fv(r, k, d=float('nan')):
    try:
        return float(r[k])
    except Exception:
        return d


def nz(v):
    return not (v != v)          # not NaN


files = sorted(glob.glob(os.path.join(OUT, 'log_*.csv')))
recs = []
for p in files:
    rows = load(p)
    if len(rows) < 30:
        continue
    tag = os.path.basename(p)[4:-4]

    def W(a, b):
        return [r for r in rows if a <= fv(r, 'x') < b]

    wb, wp, wa = W(-300, -100), W(-100, 100), W(100, 250)
    if len(wb) < 3 or len(wp) < 3:
        continue

    def ypk(win):
        v = [abs(fv(r, 'yaw_deg')) for r in win if nz(fv(r, 'yaw_deg'))]
        return max(v) if v else float('nan')

    def minclr(win):
        v = [fv(r, 'body_clear') for r in win if nz(fv(r, 'body_clear'))]
        return min(v) if v else float('nan')

    def negf(win):
        v = [fv(r, 'body_clear') for r in win if nz(fv(r, 'body_clear'))]
        return sum(1 for x in v if x < -2.0)

    # 门柱前最后一帧（最接近 x=-100）
    last_b = min(wb, key=lambda r: abs(fv(r, 'x') + 100.0))
    recs.append(dict(tag=tag,
                     yb=fv(last_b, 'y'), yawb=abs(fv(last_b, 'yaw_deg')),
                     ypk_b=ypk(wb), clr_b=minclr(wb), neg_b=negf(wb),
                     ypk_p=ypk(wp), clr_p=minclr(wp), neg_p=negf(wp),
                     ypk_a=ypk(wa), clr_a=minclr(wa), neg_a=negf(wa)))

P('===== 门区因果方向：把窗口切开（档案 %d 局）=====' % len(recs))
P('  W_before=x∈[-300,-100)  W_post=x∈[-100,100]  W_after=x∈[100,250]')
P()


def grp(rs, key):
    v = [r[key] for r in rs if nz(r[key])]
    return st.median(v) if v else float('nan')


clean = [r for r in recs if r['neg_b'] == 0 and r['neg_p'] == 0 and r['neg_a'] == 0]
hit_p = [r for r in recs if r['neg_p'] > 0 or r['neg_a'] > 0]
hit_b = [r for r in recs if r['neg_b'] > 0]
P('  干净局(三段全干净) %d 局' % len(clean))
P('  柱区/出门段擦碰     %d 局' % len(hit_p))
P('  柱前(x<-100)已擦碰  %d 局' % len(hit_b))
P()
P('  指标                        干净局中位    擦碰局中位   倍数')
P('  ' + '-' * 58)
for k, name in [('ypk_b', 'W_before |yaw| 峰'), ('yawb', 'x=-100 处 |yaw|'),
                ('yb', 'x=-100 处 y'), ('clr_b', 'W_before 最小间隙'),
                ('ypk_p', 'W_post |yaw| 峰')]:
    a, b = grp(clean, k), grp(hit_p, k)
    P('  %-26s %10.1f %12.1f %7.2fx' % (name, a, b, (b / a) if a else float('nan')))
P()
P('===== W_before（擦碰前）|yaw| 峰 能否提前分开？ =====')
P('  阈值T   超T局数   其中柱区擦碰   擦碰率   <=T局擦碰率')
for T in (6, 8, 10, 12, 14, 16, 18, 20):
    over = [r for r in recs if nz(r['ypk_b']) and r['ypk_b'] > T]
    under = [r for r in recs if nz(r['ypk_b']) and r['ypk_b'] <= T]
    if not over or not under:
        continue
    ho = sum(1 for r in over if r['neg_p'] > 0 or r['neg_a'] > 0) / len(over)
    hu = sum(1 for r in under if r['neg_p'] > 0 or r['neg_a'] > 0) / len(under)
    P('  %5d°   %7d   %11d   %6.0f%%   %6.0f%%' % (T, len(over),
      sum(1 for r in over if r['neg_p'] > 0 or r['neg_a'] > 0), 100 * ho, 100 * hu))
P()
P('===== x=-100 处（进柱瞬间）|yaw| 阈值扫描 =====')
P('  阈值T   超T局数   其中柱区擦碰   擦碰率   <=T局擦碰率')
for T in (4, 6, 8, 10, 12, 15):
    over = [r for r in recs if nz(r['yawb']) and r['yawb'] > T]
    under = [r for r in recs if nz(r['yawb']) and r['yawb'] <= T]
    if not over or not under:
        continue
    ho = sum(1 for r in over if r['neg_p'] > 0 or r['neg_a'] > 0) / len(over)
    hu = sum(1 for r in under if r['neg_p'] > 0 or r['neg_a'] > 0) / len(under)
    P('  %5d°   %7d   %11d   %6.0f%%   %6.0f%%' % (T, len(over),
      sum(1 for r in over if r['neg_p'] > 0 or r['neg_a'] > 0), 100 * ho, 100 * hu))
P()
P('===== 擦碰局里，"第一帧负间隙"出现在哪一段？ =====')
cnt = dict(before=0, post=0, after=0)
for r in recs:
    if r['neg_p'] == 0 and r['neg_a'] == 0 and r['neg_b'] == 0:
        continue
    if r['neg_b'] > 0:
        cnt['before'] += 1
    elif r['neg_p'] > 0:
        cnt['post'] += 1
    else:
        cnt['after'] += 1
tot = sum(cnt.values()) or 1
P('  W_before %d (%.0f%%)   W_post %d (%.0f%%)   W_after %d (%.0f%%)'
  % (cnt['before'], 100 * cnt['before'] / tot, cnt['post'], 100 * cnt['post'] / tot,
     cnt['after'], 100 * cnt['after'] / tot))

txt = '\n'.join(lines)
try:
    with io.open(os.path.join(OUT, '_gate_cause.txt'), 'w', encoding='utf-8') as fh:
        fh.write(txt + '\n')
except Exception:
    pass
print(txt)
