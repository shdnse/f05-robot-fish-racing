# -*- coding: utf-8 -*-
"""_final.py —— 汇总所有 _batch_gy25*.log 的稳定性总账（官方秒口径）。
输出：总局数、T 分布、乱跑(螺旋/慢)率、碰撞率、分段用时、按批次趋势。
"""
import io, os, re, glob, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.path.join(HERE, '_batch_gy25*.log')))
files += sorted(glob.glob(os.path.join(HERE, '_batch_lg70.log')))

def parse(fn):
    txt = io.open(fn, encoding='utf-8', errors='replace').read()
    games = []
    T = None
    for line in txt.splitlines():
        m = re.search(r'官方\s+([\d.]+)s', line)
        if m:
            T = float(m.group(1)); continue
        m = re.search(r'间隙\s+(-?[\d.]+)\s*\(负\s*(\d+)\s*帧\).*?z\s+(\d+)~\s*(\d+)', line)
        if m and T is not None:
            games.append(dict(T=T, clr=float(m.group(1)), neg=int(m.group(2)),
                              z0=int(m.group(3)), z1=int(m.group(4)),
                              seg=None, spiral=False))
            T = None
        m = re.search(r'分段\s+path\s+([\d.]+)\s+orbit\s+([\d.]+)\s+gate\s+([\d.]+)\s+总\s+([\d.]+)', line)
        if m and games:
            games[-1]['seg'] = (float(m.group(1)), float(m.group(2)), float(m.group(3)))
            games[-1]['spiral'] = ((games[-1]['z1'] - games[-1]['z0']) > 100) or (games[-1]['T'] > 16.0)
    return games

allg = []
print('%-22s %4s %7s %7s %7s %7s %8s %8s %8s' % (
    'batch', 'n', 'best', 'median', 'worst', '<15%', 'coll%', 'spiral%', 'orbitMed'))
for fn in files:
    g = parse(fn)
    if not g:
        continue
    Ts = [x['T'] for x in g]
    coll = sum(1 for x in g if x['neg'] > 0)
    sp = sum(1 for x in g if x['spiral'])
    orb = [x['seg'][1] for x in g if x['seg']]
    print('%-22s %4d %7.2f %7.2f %7.2f %7.0f%% %7.1f%% %7.1f%% %8.2f' % (
        os.path.basename(fn)[:22], len(g), min(Ts), st.median(Ts), max(Ts),
        100*sum(1 for t in Ts if t < 15.0)/len(Ts), 100*coll/len(g), 100*sp/len(g),
        st.median(orb) if orb else 0))
    for x in g:
        x['batch'] = os.path.basename(fn)
    allg += g

n = len(allg)
Ts = [x['T'] for x in allg]
coll = [x for x in allg if x['neg'] > 0]
sp = [x for x in allg if x['spiral']]
slow = [x for x in allg if x['T'] > 15.5]
clrs = [x['clr'] for x in allg]
print('\n=== 总账 %d 局 ===' % n)
print('T: 最好 %.2f 中位 %.2f 最差 %.2f    <15.0s %d/%d=%.1f%%   <15.5s %d/%d=%.1f%%' % (
    min(Ts), st.median(Ts), max(Ts),
    sum(1 for t in Ts if t < 15.0), n, 100*sum(1 for t in Ts if t < 15.0)/n,
    sum(1 for t in Ts if t < 15.5), n, 100*sum(1 for t in Ts if t < 15.5)/n))
print('最小间隙: 中位 %.1f  p10 %.1f  最差 %.1f    <5mm %d(%.1f%%)  <0 %d(%.1f%%)' % (
    st.median(clrs), sorted(clrs)[max(0, int(0.1*n))], min(clrs),
    sum(1 for c in clrs if c < 5), 100*sum(1 for c in clrs if c < 5)/n,
    len(coll), 100*len(coll)/n))
print('★ 乱跑(螺旋/慢 T>16): %d/%d = %.2f%%   ⇒ 稳定性 %.2f%%' % (
    len(sp), n, 100*len(sp)/n, 100*(1-len(sp)/n)))
print('★ 碰撞(负帧>0): %d/%d = %.2f%%' % (len(coll), n, 100*len(coll)/n))
print('  >15.5s(含未螺旋): %d/%d = %.2f%%' % (len(slow), n, 100*len(slow)/n))
print('\n--- 失败局明细 ---')
for x in allg:
    if x['neg'] > 0 or x['spiral']:
        seg = x['seg']
        print('  %-18s T=%6.2f clr=%7.1f neg=%2d z=%4d~%-4d spiral=%s  seg=%s' % (
            x['batch'][:18], x['T'], x['clr'], x['neg'], x['z0'], x['z1'], x['spiral'],
            ('%.2f/%.2f/%.2f' % seg) if seg else '-'))
