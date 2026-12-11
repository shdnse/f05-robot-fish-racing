# -*- coding: utf-8 -*-
"""
autorun.py —— 无人值守实机回归（点"开始仿真"版）

机制（2026-09-29 实测）：
  仿真器（非调试模式）已选中 test-codex2.py，界面上有一个"开始仿真"按钮。
  点一次 = 跑一局，成绩写入 Scripts/project1.csv（脚本名记为 test-code，按 9 字符截断）。
  窗口客户区固定，"开始仿真"中心约在 (998, 889)。

本脚本：循环 N 次「点开始仿真 -> 轮询成绩表出现新行 -> 归档 runs/ 明细 -> 打印指标」。
       不修改策略文件；策略文件由外部先改好。

用法：python autorun.py [次数] [每局超时秒] [标签]
      python autorun.py 3 60 base
"""
import csv
import io
import math
import os
import shutil
import statistics as st
import sys
import time

import winctl

HERE = os.path.dirname(os.path.abspath(__file__))
SCORE = os.path.join(HERE, 'Scripts', 'project1.csv')   # 默认值，实际用 score_path() 自动发现


def _candidate_tables():
    """列出所有可能被写入的官方成绩表。

    ⚠️ 2026-09-29 事故复盘：用户重开的仿真器是**另一份工程**的 exe
    （Desktop\\FishSim—2\\FishSim—V2\\WindowsNoEditor\\Fish427.exe）。它执行的
    仍然是我们的 test-codex2.py（脚本按 __file__ 写日志，所以 runs/ 一直在长），
    但官方成绩写进了**那份工程的** Scripts/project1.csv。结果我们一直盯着自己的
    成绩表看，一行新数据都没有 ⇒ 整轮白跑、还误判成"仿真器不记成绩"。
    ⇒ 改为自动发现：Desktop 下 1~3 层的 */Scripts/project1.csv 全部纳入候选。
    """
    import glob as _glob
    desk = os.path.join(os.path.expanduser('~'), 'Desktop')
    pats = [os.path.join(HERE, 'Scripts', 'project1.csv')]
    for d in (1, 2, 3):
        pats.append(os.path.join(desk, *(['*'] * d), 'Scripts', 'project1.csv'))
    seen, out = set(), []
    for p in pats:
        for f in _glob.glob(p):
            rp = os.path.realpath(f)
            if rp not in seen:
                seen.add(rp)
                out.append(f)
    return out


def score_path():
    """当前真正在被写入的官方成绩表：优先"最近 30 分钟内被改过"的最新一个。"""
    cands = []
    for p in _candidate_tables():
        try:
            cands.append((os.path.getmtime(p), p))
        except OSError:
            continue
    if not cands:
        return SCORE
    now = time.time()
    fresh = [c for c in cands if now - c[0] < 1800]
    return (max(fresh) if fresh else max(cands))[1]
RUNS = os.path.join(HERE, 'Scripts', 'project1', 'runs')   # ★ 见 _autorun3 顶部说明：脚本必须放在 Scripts/project1/
OUT = os.path.join(HERE, 'auto')
WIN = 'Fish427'
BTN = (998, 889)            # 菜单页 "开始仿真" 客户区坐标
EXIT_BTN = (1858, 66)       # 结果页右上角 "退出仿真" 客户区坐标
NAME_MATCH = 'test-code'    # 我们的脚本在成绩表里的名字


def read_scores():
    p = score_path()
    if not os.path.exists(p):
        return []
    raw = io.open(p, encoding='utf-8-sig', errors='replace').read()
    out = []
    for ln in raw.splitlines():
        parts = [x.strip().lstrip('\ufeff') for x in ln.split(',')]
        if len(parts) >= 2 and parts[0]:
            out.append((parts[0], parts[1]))
    return out


def sec_of(t):
    p = t.split(':')
    if len(p) != 2:
        return None
    try:
        return int(p[0]) * 60 + float(p[1])
    except ValueError:
        return None


def metrics(log_path):
    """逐帧体检。

    ⚠️ 2026-09-29 修正：原版用 `clr_min` 列（**全程累积最小值**，一旦变负就一直负）
    来数"负 N 帧"，会严重虚报碰撞帧数（实测把 2 帧的擦碰报成 553 帧）。
    真实瞬时间隙在 `body_clear` 列 ⇒ 一律用它。
    """
    try:
        with io.open(log_path, encoding='utf-8-sig', errors='replace') as fh:
            rows = list(csv.DictReader(fh))
    except Exception:
        return None
    if not rows:
        return None

    def f(r, k, d=float('nan')):
        try:
            return float(r[k])
        except (KeyError, TypeError, ValueError):
            return d

    zs = [f(r, 'z') for r in rows]
    clr = [f(r, 'body_clear') for r in rows]
    clr = [v for v in clr if v == v]
    rad1 = [math.hypot(f(r, 'x') + 750.0, f(r, 'y')) for r in rows
            if r.get('mode') == 'orbit' and f(r, 'x') < -500]
    rad3 = [math.hypot(f(r, 'x') - 750.0, f(r, 'y')) for r in rows
            if r.get('mode') == 'orbit' and f(r, 'x') > 480]
    spd = [f(r, 'speed') for r in rows if f(r, 'speed') > 50]
    slow = sum(1 for r in rows if f(r, 'speed') < 150)
    # 各 mode 段耗时（找时间去哪了）
    seg = {}
    t0 = f(rows[0], 't_run')
    segs = []
    for i, r in enumerate(rows):
        m = r.get('mode')
        if not segs or segs[-1][0] != m:
            segs.append([m, i, i])
        else:
            segs[-1][2] = i
    for m, a, b in segs:
        seg[m] = seg.get(m, 0.0) + (f(rows[b], 't_run') - f(rows[a], 't_run'))
    # 过门段（-100<=x<=+100）机体偏航 —— 实测这是碰撞的唯一决定因素：
    # 体长 240 在 yaw=20° 时横向展开 120·sin20°+25 = 66mm vs 门缝半宽 75mm ⇒ 只剩 9mm。
    # 干净局过门 |yaw| <= 2~6°；所有碰撞局 |yaw| = 15~22°。
    gy = [abs(f(r, 'yaw_deg')) for r in rows
          if r.get('mode') == 'gate' and -100.0 <= f(r, 'x') <= 100.0]
    ge = [abs(f(r, 'yaw_err_deg')) for r in rows
          if r.get('mode') == 'gate' and -100.0 <= f(r, 'x') <= 100.0]
    return dict(rows=len(rows), zmin=min(zs), zmax=max(zs),
                clr=min(clr) if clr else float('nan'),
                neg=sum(1 for v in clr if v < -2.0),
                r1=st.median(rad1) if rad1 else float('nan'),
                r3=st.median(rad3) if rad3 else float('nan'),
                lap1=abs(f(rows[-1], 'lap1')), lap3=abs(f(rows[-1], 'lap3')),
                gate=f(rows[-1], 'gate_pass'), fin=int(f(rows[-1], 'at_finish', 0)),
                spd=st.median(spd) if spd else float('nan'),
                gate_yaw=max(gy) if gy else float('nan'),
                gate_err=max(ge) if ge else float('nan'),
                mini=min((f(r, 'speed') for r in rows if f(r, 't_run') > 0.5),
                         default=float('nan')),
                t_end=f(rows[-1], 't_run') - t0, seg=seg,
                slow_frac=slow / len(rows))


def newest_log():
    """runs/ 里最新的日志文件 → (路径, 大小, mtime)；没有则 None。"""
    if not os.path.isdir(RUNS):
        return None
    fs = [os.path.join(RUNS, f) for f in os.listdir(RUNS)]
    if not fs:
        return None
    p = max(fs, key=os.path.getmtime)
    try:
        stt = os.stat(p)
        return p, stt.st_size, stt.st_mtime
    except OSError:
        return None


def bailout():
    """卡在结果页时按「退出仿真」回菜单页。"""
    try:
        winctl.click(WIN, EXIT_BTN[0], EXIT_BTN[1])
    except Exception:
        pass


def one(tag, timeout):
    n0 = len(read_scores())
    log_before = set(os.listdir(RUNS)) if os.path.isdir(RUNS) else set()
    # 先退回菜单页（若停在"仿真结束"结果页，点右上角"退出仿真"），再开始新一局
    bailout()
    time.sleep(2.5)
    winctl.click(WIN, BTN[0], BTN[1])
    t0 = time.time()
    score = None
    why = 'timeout'
    while time.time() - t0 < timeout:
        time.sleep(0.8)
        sc = read_scores()
        if len(sc) > n0:
            new = [t for (nm, t) in sc[n0:] if nm.startswith(NAME_MATCH)]
            if new:
                score = sec_of(new[-1])
                why = 'ok' if score else 'invalid'
                break
        # 早退：只有"本局确实开始过"（runs/ 里出现了**新日志**）且它 20s 没再增长 ⇒ 才判卡死。
        #   ⚠️ 2026-10-03 修正（重要）：原版不看"是否出现新日志"，于是**新仿真器第一局**
        #   （点"开始仿真"后有 ~11s 场景加载才开始写日志、成绩在 t0+27s 附近才落表）
        #   会被误判为 stalled ⇒ 大量"无成绩"其实是**检测假阴性**，不是真没跑。
        nl = newest_log()
        if nl and os.path.basename(nl[0]) not in log_before:
            if (time.time() - nl[2] > 20.0) and (time.time() - t0 > 30.0):
                why = 'stalled'
                break
    # 归档明细
    log_new = [f for f in os.listdir(RUNS) if f not in log_before] if os.path.isdir(RUNS) else []
    log_new.sort()
    lp = None
    if log_new:
        src = os.path.join(RUNS, log_new[-1])
        lp = os.path.join(OUT, 'log_%s.csv' % tag)
        try:
            shutil.copy2(src, lp)
        except Exception:
            lp = src
    m = metrics(lp) if lp else None
    line = '  [%s] 官方 %s  用 %4.0fs%s' % (
        tag, ('%.2fs' % score) if score else '无成绩', time.time() - t0,
        '' if why == 'ok' else ' (%s)' % why)
    print(line)
    if m:
        print('       间隙 %6.1f (负 %d 帧)  z %4.0f~%4.0f  r1 %3.0f r3 %3.0f  '
              '绕1 %.2f 绕3 %.2f 过门 %d 终点 %d  巡速 %3.0f  慢帧 %2.0f%%'
              % (m['clr'], m['neg'], m['zmin'], m['zmax'], m['r1'], m['r3'],
                 m['lap1'], m['lap3'], int(m['gate']), m['fin'], m['spd'],
                 100 * m['slow_frac']))
        sg = m['seg']
        print('       分段 path %.2f orbit %.2f gate %.2f  总 %.2fs   过门|yaw|峰 %.1f° yaw_err峰 %.1f°  最低速 %.0f'
              % (sg.get('path', 0.0), sg.get('orbit', 0.0), sg.get('gate', 0.0),
                 m['t_end'], m['gate_yaw'], m['gate_err'], m['mini']))
    sys.stdout.flush()
    return dict(tag=tag, score=score, m=m, why=why)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0
    tag0 = sys.argv[3] if len(sys.argv) > 3 else 'r'
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    print('=== 实机回归 %d 局（标签 %s）===' % (n, tag0))
    print('  成绩表 → %s' % score_path())
    res = []
    for i in range(n):
        tag = '%s%d' % (tag0, i + 1)
        r = one(tag, timeout)
        if not r['score']:
            # 一局没出成绩通常是仿真器停在结果页 / 点击没生效 ⇒ 回菜单页重试一次
            bailout()
            time.sleep(6.0)
            print('  [%s] 无成绩(%s)，重试一次' % (tag, r['why']))
            r2 = one(tag + 'b', timeout)
            if r2['score']:
                r = r2
        res.append(r)
        time.sleep(2.0)
    ok = [r for r in res if r['score']]
    print()
    print('=== 汇总 ===')
    if ok:
        ss = sorted(r['score'] for r in ok)
        print('  有效 %d/%d  最好 %.2f  中位 %.2f  最差 %.2f'
              % (len(ok), len(res), ss[0], st.median(ss), ss[-1]))
    else:
        print('  无有效成绩')


if __name__ == '__main__':
    main()
