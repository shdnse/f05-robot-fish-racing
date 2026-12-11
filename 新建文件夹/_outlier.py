# -*- coding: utf-8 -*-
"""_outlier.py —— 离群局归因：把崩溃局与干净局的「走廊剖面」逐站位对比，
找出**第一个发散的 x 站位**（离群局从此处开始偏离干净局的 y/yaw 包络）。

背景（2026-10-03）：
  过门/走廊段的失败不是余量不够，而是**进场下冲激发欠阻尼横向振荡**——
  鱼以 yaw≈-6.5°（俯冲）进走廊，若某局俯冲更深则会反摆到 +20°，
  此时 y 又高 ⇒ 尾尖(在 pivot 后 135mm，偏航 θ 横扫 135·sinθ+25)撞上门柱内沿(y=75)。
  判据不是 y 也不是 yaw 单独，而是「走廊内 |yaw| 峰值」——干净局 ~8-14°，崩溃局 >20°。

用法：
  python _outlier.py [since] [--until=TS]
例：
  python _outlier.py 20261003_115000 --until=20261003_130000
"""
import csv, glob, io, math, os, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'Scripts', 'project1', 'runs')
OUT = os.path.join(HERE, 'auto', '_outlier.txt')

# 走廊逐站位（x, mm）——盖住门前对齐段 + 门柱区 + 出门段
STATIONS = [-280, -240, -200, -160, -120, -80, -40, 0, 40, 80, 120]


def load(f):
    try:
        rows = list(csv.DictReader(io.open(f, encoding='utf-8', errors='replace')))
    except Exception:
        return None
    if len(rows) < 100:
        return None
    T = float(rows[-1]['t_run'])
    if T < 10.0:
        return None
    mc = min(float(r['body_clear']) for r in rows)
    # 走廊剖面：mode=='gate' 的帧，按 x 就近取站位
    prof = {}
    for r in rows:
        if r['mode'] != 'gate':
            continue
        x, y, yw = float(r['x']), float(r['y']), float(r['yaw_deg'])
        for s in STATIONS:
            if abs(x - s) <= 4.0:
                # 同一站位多帧取 |yaw| 最大者（危险侧）
                if s not in prof or abs(yw) > abs(prof[s][1]):
                    prof[s] = (y, yw)
    g = [r for r in rows if r['mode'] == 'gate']
    yawpk = max((abs(float(r['yaw_deg'])) for r in g), default=float('nan'))
    ymax = max((float(r['y']) for r in g), default=float('nan'))
    ymin = min((float(r['y']) for r in g), default=float('nan'))
    return dict(ts=os.path.basename(f)[len('fish_run_log_'):-4], T=T, mc=mc,
                prof=prof, yawpk=yawpk, ymax=ymax, ymin=ymin,
                ey=(float(g[0]['y']) if g else float('nan')),
                eyaw=(float(g[0]['yaw_deg']) if g else float('nan')))


def main():
    args = sys.argv[1:]
    since = until = None
    rest = []
    for a in args:
        if a.startswith('--until='):
            until = a.split('=', 1)[1]
        else:
            rest.append(a)
    if rest:
        since = rest[0]
    files = sorted(glob.glob(os.path.join(RUNS, 'fish_run_log_*.csv')))
    recs = []
    for f in files:
        ts = os.path.basename(f)[len('fish_run_log_'):-4]
        if since and ts < since:
            continue
        if until and ts > until:
            continue
        d = load(f)
        if d:
            recs.append(d)
    recs.sort(key=lambda r: r['ts'])
    if not recs:
        print('窗口内无有效局。')
        return
    clean = [r for r in recs if r['mc'] >= 0]
    bad = [r for r in recs if r['mc'] < 0]
    o = []
    w = o.append
    w('===== 离群归因 [%s..%s]  局数=%d  干净=%d  擦柱=%d ====='
      % (since or 'ALL', until or 'now', len(recs), len(clean), len(bad)))
    if not bad:
        w('  本窗口零擦柱。')
    # 干净局包络
    w('  -- 干净局走廊包络（每站位取 |yaw| 最大帧）--')
    w('  %6s %16s %16s' % ('x', 'y [min..max]', '|yaw| [med..max]'))
    for s in STATIONS:
        ys = [r['prof'][s][0] for r in clean if s in r['prof']]
        ws = [abs(r['prof'][s][1]) for r in clean if s in r['prof']]
        if not ys:
            w('  %6d %16s %16s' % (s, '-', '-'))
            continue
        w('  %6d %7.1f..%-7.1f %7.1f..%-7.1f'
          % (s, min(ys), max(ys), st.median(ws), max(ws)))
    if clean:
        w('  -- 干净局汇总 --')
        w('  yawpk 中位 %.1f 最大 %.1f | ymax 中位 %.1f 最大 %.1f'
          % (st.median([r['yawpk'] for r in clean]), max(r['yawpk'] for r in clean),
             st.median([r['ymax'] for r in clean]), max(r['ymax'] for r in clean)))
    for r in bad:
        w('  -- 离群 %s  T=%.2f  间隙=%.1f  进场 y=%.1f yaw=%.1f  yawpk=%.1f  y[%.1f, %.1f]'
          % (r['ts'], r['T'], r['mc'], r['ey'], r['eyaw'], r['yawpk'], r['ymin'], r['ymax']))
        # 找第一个越过干净包络的站位
        first = None
        for s in STATIONS:
            if s not in r['prof']:
                continue
            y, yw = r['prof'][s]
            ys = [q['prof'][s][0] for q in clean if s in q['prof']]
            ws = [abs(q['prof'][s][1]) for q in clean if s in q['prof']]
            if ys and (y < min(ys) - 6 or y > max(ys) + 6
                       or abs(yw) > max(ws) + 4):
                first = s
                break
        w('     首个发散站位 x=%s' % (first if first is not None else '无(全程在包络内)'))
        w('     逐站位 y / yaw:')
        line = []
        for s in STATIONS:
            if s in r['prof']:
                line.append('%d:%.0f/%.0f' % (s, r['prof'][s][0], r['prof'][s][1]))
            else:
                line.append('%d:-' % s)
        w('       ' + '  '.join(line))
    txt = '\n'.join(o)
    try:
        io.open(OUT, 'w', encoding='utf-8').write(txt + '\n')
    except Exception:
        pass
    print(txt)


if __name__ == '__main__':
    main()
