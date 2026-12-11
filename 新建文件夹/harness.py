# -*- coding: utf-8 -*-
"""
harness.py —— 实机批量回归（无人值守）

原理（2026-09-29 实测确认）：
  仿真器开着并处于"外部驱动"状态时，只要有一个新客户端 init()，仿真平台就
  立刻开一局新的并开始以 ~27Hz 发 FishInfo；客户端退出后该局结束。
  test-codex2.py 里加了 FISH_AUTO_EXIT=1：本局一结束（>2.5s 收不到帧）就自动退出。

本脚本：循环 N 次跑 test-codex2.py，每次读 Scripts/project1.csv 取官方成绩，
        并把本次的 runs/fish_run_log_*.csv 归档到 auto/log_<序号>_<用时>.csv，
        最后打印汇总表（用时 / 最低间隙 / z 漂移 / 绕柱半径 / 绕圈 / 过门）。

用法：python harness.py [次数] [每局超时秒]
      python harness.py 5 90
"""
import csv
import io
import math
import os
import shutil
import statistics as st
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SIMPY = os.path.join(HERE, 'Fish427', 'Binaries', 'Win64', 'python.exe')
STRAT = os.path.join(HERE, 'test-codex2.py')
SCORE = os.path.join(HERE, 'Scripts', 'project1.csv')
RUNS = os.path.join(HERE, 'runs')
AUTO = os.path.join(HERE, 'auto')


def read_scores():
    """返回 [(脚本名, 用时字符串), ...]，容忍 BOM。"""
    if not os.path.exists(SCORE):
        return []
    raw = io.open(SCORE, encoding='utf-8-sig', errors='replace').read()
    out = []
    for ln in raw.splitlines():
        parts = [p.strip().lstrip('\ufeff') for p in ln.split(',')]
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
    """从我们的每帧日志算指标。"""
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

    xs = [f(r, 'x') for r in rows]
    zs = [f(r, 'z') for r in rows]
    lat = [f(r, 'lap3') for r in rows]
    clr = [f(r, 'clr_min', f(r, 'body_clear')) for r in rows]
    # 绕1/绕3 实际半径（在绕柱段内取中位）
    rad1 = [math.hypot(f(r, 'x') + 750.0, f(r, 'y')) for r in rows
            if r.get('mode') == 'orbit' and abs(f(r, 'x') + 750.0) < 400]
    rad3 = [math.hypot(f(r, 'x') - 750.0, f(r, 'y')) for r in rows
            if r.get('mode') == 'orbit' and f(r, 'x') > 450]
    spd = [f(r, 'speed') for r in rows if f(r, 'speed') > 50]
    wa = [f(r, 'wing_angle') for r in rows]
    pit = [abs(f(r, 'pitch_deg')) for r in rows]
    return dict(
        rows=len(rows),
        xmax=max(v for v in xs if v == v),
        z0=zs[0], zmin=min(zs), zmax=max(zs),
        clr_min=min(v for v in clr if v == v),
        fall_min=sum(1 for v in clr if v == v and v < 0),
        r1=st.median(rad1) if rad1 else float('nan'),
        r3=st.median(rad3) if rad3 else float('nan'),
        lap1=abs(lat[-1]) if lat else float('nan'),
        lap3=abs(f(rows[-1], 'lap3')),
        gate=f(rows[-1], 'gate_pass'),
        finish=int(f(rows[-1], 'at_finish', 0)),
        spd=st.median(spd) if spd else float('nan'),
        wa_lo=min(wa), wa_hi=max(wa),
        pitch_max=max(pit),
        hi_z=sum(1 for v in zs if v > 600) / len(zs),
    )


def run_once(idx, timeout):
    before = read_scores()
    n_before = len(before)
    # 归档目录清出本次的日志
    log_before = set(os.listdir(RUNS)) if os.path.isdir(RUNS) else set()

    env = dict(os.environ)
    env['FISH_AUTO_EXIT'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'
    out_path = os.path.join(AUTO, 'out_%02d.log' % idx)
    t0 = time.time()
    rc = None
    with io.open(out_path, 'w', encoding='utf-8', errors='replace') as fh:
        try:
            p = subprocess.Popen([SIMPY, '-u', STRAT], cwd=HERE, env=env,
                                 stdout=fh, stderr=subprocess.STDOUT)
        except Exception as exc:
            print('  [启动失败] %s' % exc)
            return None
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            try:
                p.wait(timeout=10)
            except Exception:
                pass
    wall = time.time() - t0

    after = read_scores()
    new = after[n_before:]
    ours = [t for (nm, t) in new if nm.startswith('test-code')]
    score = sec_of(ours[-1]) if ours else None

    # 归档本次日志
    log_new = [f for f in os.listdir(RUNS) if f not in log_before] if os.path.isdir(RUNS) else []
    log_new.sort()
    tag = '%02d' % idx
    log_path = None
    if log_new:
        src = os.path.join(RUNS, log_new[-1])
        dst = os.path.join(AUTO, 'log_%s.csv' % tag)
        try:
            shutil.copy2(src, dst)
            log_path = dst
        except Exception:
            log_path = src
    m = metrics(log_path) if log_path else None

    print('  #%-3d 官方 %s  wall %5.1fs  rc=%s  新成绩行 %s'
          % (idx, ('%.2fs' % score) if score else '无', wall, rc, new if new else '[]'))
    if m:
        print('       间隙min %6.1f (碰柱帧 %d)  z %5.0f~%5.0f  z>600占比 %4.1f%%  '
              'pitch|max| %5.1f°  r1 %.0f r3 %.0f  绕1 %.2f 绕3 %.2f 过门 %d 到终点 %d'
              % (m['clr_min'], m['fall_min'], m['zmin'], m['zmax'], 100 * m['hi_z'],
                 m['pitch_max'], m['r1'], m['r3'], m['lap1'], m['lap3'],
                 int(m['gate']), m['finish']))
    sys.stdout.flush()
    return dict(idx=idx, score=score, wall=wall, m=m, out=out_path)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 90.0
    if not os.path.isdir(AUTO):
        os.makedirs(AUTO)
    print('=== 实机批量回归：%d 局，每局超时 %.0fs ===' % (n, timeout))
    print('策略 %s' % STRAT)
    res = []
    for i in range(1, n + 1):
        r = run_once(i, timeout)
        if r:
            res.append(r)
        time.sleep(1.0)          # 让仿真器收拾上一局
    print()
    print('=== 汇总 ===')
    ok = [r for r in res if r['score']]
    for r in res:
        print('  #%-3d %s' % (r['idx'], ('%.2fs' % r['score']) if r['score'] else '无成绩'))
    if ok:
        ss = sorted(r['score'] for r in ok)
        print('  有效 %d/%d  最好 %.2f  中位 %.2f  最差 %.2f'
              % (len(ok), len(res), ss[0], st.median(ss), ss[-1]))


if __name__ == '__main__':
    main()
