# -*- coding: utf-8 -*-
"""过门走廊「入口状态 vs 擦碰」相关性分析（只用 auto/log_*.csv 档案，不占仿真器）。

M 的问题：是不是要改「鱼穿过间隙的那段路程」？
本脚本给出量化依据：把每局的「进走廊瞬间的 y / yaw」和「走廊内擦碰帧数」对上，
看擦碰到底是不是由入口状态（偏航/偏位）决定的 —— 若是，则"加一段对齐直线"能救；
若入口状态干净也照样擦，那就是走廊内的闭环震荡，得改控制器。

用法：python _gate_entry.py
输出：auto/_gate_entry.txt （同时打印）
"""
import csv
import glob
import io
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'auto')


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


def bad(v):
    return v != v   # NaN


lines = []


def P(s=''):
    lines.append(s)


files = sorted(glob.glob(os.path.join(OUT, 'log_*.csv')))
P('===== 过门走廊入口状态 vs 擦碰（档案 %d 局）=====' % len(files))
P('窗口定义：x ∈ [-150, +250]（走廊含门缝前后）；擦碰帧 = body_clear < -2mm')
P()
P('  tag        入口x   入口y   入口yaw  |yaw|峰  最小间隙  负帧   zkv    判定')
P('  ' + '-' * 76)

recs = []
for p in files:
    rows = load(p)
    if len(rows) < 30:
        continue
    tag = os.path.basename(p)[4:-4]
    win = [r for r in rows if -150.0 <= fv(r, 'x') <= 250.0]
    if not win:
        continue
    # 入口 = mode 首次为 'gate' 的那一帧；没有就是 x>=-150 的第一帧
    ent = next((r for r in rows if r.get('mode') == 'gate'), None)
    if ent is None:
        ent = next((r for r in rows if fv(r, 'x') >= -150.0), None)
    if ent is None:
        continue
    ey, eyaw = fv(ent, 'y'), abs(fv(ent, 'yaw_deg'))
    gys = [abs(fv(r, 'yaw_deg')) for r in win if not bad(fv(r, 'yaw_deg'))]
    cls = [fv(r, 'body_clear') for r in win if not bad(fv(r, 'body_clear'))]
    if not cls:
        continue
    neg = sum(1 for v in cls if v < -2.0)
    ypk = max(gys) if gys else float('nan')
    zs = [fv(r, 'z') for r in win if not bad(fv(r, 'z'))]
    zkv = (max(zs) - min(zs)) if zs else float('nan')
    recs.append(dict(tag=tag, ey=ey, eyaw=eyaw, ypk=ypk,
                     clr=min(cls), neg=neg, zkv=zkv,
                     hit=neg > 0))
    P('  %-10s %6.1f %7.1f %7.1f %8.1f %9.1f %5d %6.0f  %s'
      % (tag, fv(ent, 'x'), ey, eyaw, ypk, min(cls), neg, zkv,
         '擦碰' if neg > 0 else '干净'))

P()
if recs:
    clean = [r for r in recs if not r['hit']]
    hit = [r for r in recs if r['hit']]

    def med(rs, k):
        v = [r[k] for r in rs if not bad(r[k])]
        return st.median(v) if v else float('nan')

    P('===== 分组对比 =====')
    P('  干净局 %2d 局：入口|yaw| 中位 %5.1f°  走廊|yaw|峰 中位 %5.1f°  入口y 中位 %6.1f'
      % (len(clean), med(clean, 'eyaw'), med(clean, 'ypk'), med(clean, 'ey')))
    P('  擦碰局 %2d 局：入口|yaw| 中位 %5.1f°  走廊|yaw|峰 中位 %5.1f°  入口y 中位 %6.1f'
      % (len(hit), med(hit, 'eyaw'), med(hit, 'ypk'), med(hit, 'ey')))
    P()
    # 入口偏航阈值扫描：|入口yaw| 超过 T 的局里，擦碰比例
    P('===== 入口|yaw| 阈值扫描（能否提前判定？）=====')
    P('  阈值T   超过T的局数   其中擦碰   擦碰率   <=T的局中擦碰率')
    for T in (4, 6, 8, 10, 12, 15, 20):
        over = [r for r in recs if r['eyaw'] > T]
        under = [r for r in recs if r['eyaw'] <= T]
        if not over:
            continue
        ho = sum(1 for r in over if r['hit']) / len(over)
        hu = (sum(1 for r in under if r['hit']) / len(under)) if under else float('nan')
        P('  %5d°   %8d      %8d   %6.0f%%   %6.0f%%'
          % (T, len(over), sum(1 for r in over if r['hit']),
             100 * ho, 100 * hu))
    P()
    # 走廊内 |yaw| 峰 与 擦碰 的关系
    P('===== 走廊内 |yaw| 峰 阈值扫描 =====')
    P('  阈值T   超过T的局数   其中擦碰   擦碰率')
    for T in (10, 12, 15, 18, 20, 25):
        over = [r for r in recs if r['ypk'] > T]
        if not over:
            continue
        P('  %5d°   %8d      %8d   %6.0f%%'
          % (T, len(over), sum(1 for r in over if r['hit']),
             100 * sum(1 for r in over if r['hit']) / len(over)))

txt = '\n'.join(lines)
try:
    with io.open(os.path.join(OUT, '_gate_entry.txt'), 'w', encoding='utf-8') as fh:
        fh.write(txt + '\n')
except Exception:
    pass
print(txt)
