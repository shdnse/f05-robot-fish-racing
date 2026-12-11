# -*- coding: utf-8 -*-
"""_stab.py —— 按 runs/ 档案做稳定性口径（不依赖可能被覆盖的批日志）。

用法：
  python _stab.py                 # 统计最近 ~2 小时内的 runs（默认全部）
  python _stab.py 20261003_033000 # 只统计文件名时间戳 >= 该值的局
  python _stab.py 20261003_033000 说明文字

口径：
  用时 T = 末帧 t_run
  擦柱 = body_clear 出现负数（任一帧）
  泳层失控 = z 极差 > 30
  过门入口横向 y = 首次 x>=-120 时该帧的 y（灾难唯一前兆；干净局约 10~33mm）
  过门|yaw|峰 = x∈[-150,150] 区间 |yaw_deg| 峰值
"""
import io
import os
import re
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, 'Scripts', 'project1', 'runs')
RE_FN = re.compile(r'fish_run_log_(\d{8}_\d{6})\.csv$')

# 列索引（见表头）
C_T, C_X, C_Y, C_Z, C_YAW, C_CLEAR = 1, 3, 4, 5, 6, 27


def load(p):
    try:
        txt = io.open(p, encoding='utf-8', errors='replace').read()
    except Exception:
        return None
    lines = [l for l in txt.split('\n') if l.strip()]
    if len(lines) < 3:
        return None
    T = ymin = None
    clr_min = None
    neg = 0
    zlo, zhi = None, None
    y_at_entry = None
    yaw_gate = 0.0
    n = 0
    for l in lines[1:]:
        f = l.split(',')
        if len(f) < 29:
            continue
        try:
            t = float(f[C_T]); x = float(f[C_X]); y = float(f[C_Y])
            z = float(f[C_Z]); yaw = float(f[C_YAW]); c = float(f[C_CLEAR])
        except ValueError:
            continue
        n += 1
        T = t
        if clr_min is None or c < clr_min:
            clr_min = c
        if c < 0:
            neg += 1
        if zlo is None or z < zlo:
            zlo = z
        if zhi is None or z > zhi:
            zhi = z
        if y_at_entry is None and x >= -120.0:
            y_at_entry = y
        if -150.0 <= x <= 150.0:
            if abs(yaw) > yaw_gate:
                yaw_gate = abs(yaw)
    if n == 0 or T is None:
        return None
    return dict(T=T, clr=clr_min, neg=neg, zlo=zlo, zhi=zhi,
                yrng=(zhi - zlo), yent=y_at_entry, yawg=yaw_gate, n=n)


def main():
    args = sys.argv[1:]
    since = None
    until = None
    label = ''
    rest = []
    for a in args:
        if a.startswith('--until='):
            until = a.split('=', 1)[1]
        else:
            rest.append(a)
    if rest:
        since = rest[0]
        label = rest[1] if len(rest) > 1 else since
    if not os.path.isdir(RUNS):
        print('找不到 runs 目录: %s' % RUNS)
        return
    rows = []
    for fn in sorted(os.listdir(RUNS)):
        m = RE_FN.search(fn)
        if not m:
            continue
        ts = m.group(1)
        if since and ts < since:
            continue
        if until and ts > until:
            continue
        r = load(os.path.join(RUNS, fn))
        if r is None:
            continue
        r['ts'] = ts
        rows.append(r)
    if not rows:
        print('窗口内无有效局。')
        return
    rows.sort(key=lambda r: r['ts'])
    # 剔除无效局（T<10s：脚本未加载/启动异常/假局），不进分母
    invalid = [r for r in rows if r['T'] < 10.0]
    rows = [r for r in rows if r['T'] >= 10.0]
    if not rows:
        print('窗口内无有效局（全部 T<10s，共 %d）。' % len(invalid))
        return
    if invalid:
        print('  [剔除无效局 %d 个 (T<10s)]: %s' % (
            len(invalid), ', '.join('%s/T=%.2f' % (r['ts'], r['T']) for r in invalid)))
    Ts = [r['T'] for r in rows]
    med = st.median(Ts)
    n = len(rows)
    # 用 t_run 末值近似官方成绩（差异 <0.05s，前序已验）
    finish = [r for r in rows if 13.0 <= r['T'] <= 20.0]
    crash = [r for r in rows if r['neg'] > 0]
    zsp = [r for r in rows if r['yrng'] > 30]
    yent = [r['yent'] for r in rows if r['yent'] is not None]
    yawg = [r['yawg'] for r in rows]

    def pct(c):
        return 100.0 * c / n
    print('===== 稳定性口径 [%s]  窗口=%s  局数=%d =====' % (label, since or 'ALL', n))
    print('  用时T: 最好 %.2f  中位 %.2f  最差 %.2f' % (min(Ts), med, max(Ts)))
    print('  ≤14.60: %d/%d (%.0f%%)   ≤15.00: %d/%d (%.0f%%)   ≤16.00: %d/%d (%.0f%%)' % (
        sum(1 for x in Ts if x <= 14.6), n, pct(sum(1 for x in Ts if x <= 14.6)),
        sum(1 for x in Ts if x <= 15.0), n, pct(sum(1 for x in Ts if x <= 15.0)),
        sum(1 for x in Ts if x <= 16.0), n, pct(sum(1 for x in Ts if x <= 16.0))))
    print('  擦柱(有负帧): %d/%d (%.1f%%)   泳层失控(z极差>30): %d/%d (%.1f%%)' % (
        len(crash), n, pct(len(crash)), len(zsp), n, pct(len(zsp))))
    print('  灾难局(T>16 或有负帧): %d/%d (%.1f%%)' % (
        len([r for r in rows if r['T'] > 16 or r['neg'] > 0]), n,
        pct(len([r for r in rows if r['T'] > 16 or r['neg'] > 0]))))
    print('  稳定性(1-灾难率): %.1f%%' % (100.0 - pct(len([r for r in rows if r['T'] > 16 or r['neg'] > 0]))))
    cl = [r['clr'] for r in rows]
    print('  最小间隙: 最差 %.1f  中位 %.1f  最好 %.1f (mm)' % (min(cl), st.median(cl), max(cl)))
    if yent:
        print('  过门入口 y@x=-120: 中位 %.1f  极差 %.1f  范围 [%.1f, %.1f]' % (
            st.median(yent), max(yent) - min(yent), min(yent), max(yent)))
    if yawg:
        print('  过门|yaw|峰: 中位 %.1f  最大 %.1f (度)' % (st.median(yawg), max(yawg)))
    # 列出离群局
    bad = [r for r in rows if r['T'] > 15.0 or r['neg'] > 0]
    if bad:
        print('  ---- 离群局 ----')
        for r in bad:
            print('    %s  T=%.2f  间隙=%.1f  负帧=%d  过门yaw峰值=%.1f  y@-120=%s' % (
                r['ts'], r['T'], r['clr'], r['neg'], r['yawg'],
                ('%.1f' % r['yent']) if r['yent'] is not None else 'NA'))
    else:
        print('  ---- 无离群局（全部 T≤15.0 且 0 负帧）----')


if __name__ == '__main__':
    main()
