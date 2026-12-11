# -*- coding: utf-8 -*-
"""opt_log_report.py —— 解析 auto/optimizer_log2.txt（UTF-8），出调参汇总。

用法：
    python opt_log_report.py            # 只统计最后一个会话
    python opt_log_report.py all        # 统计整个日志（含 v5/v6/v7）
    python opt_log_report.py v7         # 统计含 'v7' 的会话
输出：auto/opt_summary.txt（UTF-8）
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOGF = os.path.join(HERE, 'auto', 'optimizer_log2.txt')
OUT = os.path.join(HERE, 'auto', 'opt_summary.txt')

RE_SESS = re.compile(r'^===== optimizer2 (v\d+) 启动 (\d{4}-\d{2}-\d{2}) (\d\d:\d\d:\d\d)')
#   [base] 最优 15.58 中位 15.87 最差 16.43 撞柱 3/6  最差间隙 -10.7  score 35.824  [...]
RE_RES = re.compile(r'最优\s*([\d.]+)\s+中位\s*([\d.]+)\s+最差\s*([\d.]+)\s+'
                    r'撞柱\s*(\d+)/(\d+)(?:\s+最差间隙\s*(-?[\d.]+))?\s+score\s*([\d.]+)')
RE_CAND = re.compile(r'^\[([A-Za-z0-9_]+)\s*\]\s*(\{.*\}|.*)$')
RE_GAP = re.compile(r'^\s*间隙\s+((?:-?[\d.]+\s*)+)$')
RE_ACCEPT = re.compile(r'接受（score\s*([\d.]+)→([\d.]+)')
RE_REJ_SCORE = re.compile(r'↓\s*拒绝（score')
RE_REJ_HIT = re.compile(r'稳定性护栏')
RE_REJ_MED = re.compile(r'时间护栏')
RE_BEST = re.compile(r'历史最好单局刷新\s*([\d.]+)s')


def load():
    return io.open(LOGF, encoding='utf-8', errors='replace').read().split('\n')


def parse(lines, beg, end):
    cands, accepts, best_single = [], [], None
    pend = None
    for ln in lines[beg:end]:
        m = RE_RES.search(ln)
        if m and pend:
            mn, med, mx, h, n, gap, sc = m.groups()
            gaps = []
            cands.append(dict(label=pend[0], params=pend[1], mn=float(mn),
                              med=float(med), mx=float(mx), hits=int(h),
                              n=int(n), gap=float(gap) if gap else float('nan'),
                              score=float(sc)))
            if pend[0] == 'base':
                cands[-1]['is_base'] = True
            pend = None
            continue
        m = RE_BEST.search(ln)
        if m:
            v = float(m.group(1))
            if best_single is None or v < best_single:
                best_single = v
        m = RE_ACCEPT.search(ln)
        if m:
            accepts.append((cands[-1] if cands else None, float(m.group(1)),
                            float(m.group(2))))
            continue
        m = RE_GAP.match(ln)
        if m and cands:
            try:
                cands[-1]['gaps'] = [float(x) for x in m.group(1).split()]
            except ValueError:
                pass
            continue
        m = RE_CAND.match(ln)
        if m:
            lab, body = m.group(1), m.group(2).strip()
            if '不存在' in ln:
                pend = None
                continue
            params = {}
            if body.startswith('{'):
                params = {k: float(v) for k, v in
                          re.findall(r"'([A-Z_0-9]+)':\s*(-?[\d.]+)", body)}
            pend = (lab, params)
    return cands, accepts, best_single


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    lines = load()
    sess = [(i, m.group(1), m.group(2) + ' ' + m.group(3))
            for i, ln in enumerate(lines) for m in [RE_SESS.match(ln)] if m]
    if arg == 'all' or not sess:
        beg, end, tag = 0, len(lines), '整份日志'
    else:
        keys = [s for s in sess if (arg or '') in (s[1] if arg else '')] or [sess[-1]]
        s = keys[-1]
        beg = s[0]
        nxt = [x[0] for x in sess if x[0] > s[0]]
        end = nxt[0] if nxt else len(lines)
        tag = '%s @%s' % (s[1], s[2])

    cands, accepts, best_single = parse(lines, beg, end)
    for c in cands:
        c.setdefault('gaps', [])

    o = []
    w = o.append
    w('# 调参汇总 — %s' % tag)
    w('')

    base = [c for c in cands if c.get('is_base')]
    if base:
        w('## 基线重测（每次启动都会重测当前配置 —— 顺便就是**同一配置的重复性检验**）')
        w('')
        w('| # | 最优 | 中位 | 最差 | 撞柱 | 最差间隙 | 间隙明细 | score |')
        w('|---|---|---|---|---|---|---|---|')
        for i, b in enumerate(base, 1):
            w('| %d | %.2f | %.2f | %.2f | %d/%d | %.1f | %s | %.3f |'
              % (i, b['mn'], b['med'], b['mx'], b['hits'], b['n'], b['gap'],
                 ' '.join('%.1f' % g for g in b['gaps']), b['score']))
        w('')

    w('## 被接受的候选链（时间序）')
    w('')
    if accepts:
        w('| # | 候选 | 参数 | 最优 | 中位 | 最差 | 撞柱 | 最差间隙 | score |')
        w('|---|---|---|---|---|---|---|---|---|')
        for i, (c, old, new) in enumerate(accepts, 1):
            if c is None:
                continue
            ps = ' '.join('%s=%g' % (k, v) for k, v in sorted(c['params'].items()))
            w('| %d | %s | %s | %.2f | %.2f | %.2f | %d/%d | %.1f | %.3f |'
              % (i, c['label'], ps or '—', c['mn'], c['med'], c['mx'],
                 c['hits'], c['n'], c['gap'], c['score']))
    else:
        w('（本会话无接受）')
    w('')

    tot = sum(c['n'] for c in cands)
    hit = sum(c['hits'] for c in cands)
    w('## 全局统计')
    w('')
    w('- 候选次数：**%d**（共 **%d** 局实机跑次）' % (len(cands), tot))
    w('- 累计撞柱局数：**%d** ⇒ **单局撞柱率 ≈ %.1f%%**'
      % (hit, 100.0 * hit / tot if tot else 0))
    if best_single:
        w('- 日志中历史最好单局：**%.2fs**' % best_single)
    dist = {}
    for c in cands:
        dist[c['hits']] = dist.get(c['hits'], 0) + 1
    w('- 撞柱数分布（6 局中撞几局）：%s'
      % '｜'.join('%d局:%d次' % (k, v) for k, v in sorted(dist.items())))
    w('')

    zero = [c for c in cands if c['hits'] == 0]
    low = [c for c in cands if c['hits'] <= 1]
    w('## 稳定性候选（撞柱 ≤1 局）')
    w('')
    w('| 候选 | 参数 | 最优 | 中位 | 最差 | 撞柱 | 最差间隙 | 间隙明细 | score |')
    w('|---|---|---|---|---|---|---|---|---|')
    for c in sorted(low, key=lambda c: (-c['hits'], c['gap'] * -1)):
        ps = ' '.join('%s=%g' % (k, v) for k, v in sorted(c['params'].items()))
        w('| %s | %s | %.2f | %.2f | %.2f | %d/%d | %.1f | %s | %.3f |'
          % (c['label'], ps or '—', c['mn'], c['med'], c['mx'], c['hits'], c['n'],
             c['gap'], ' '.join('%.1f' % g for g in c['gaps']), c['score']))
    w('')
    w('> 注："最差间隙"是 6 局里最小的那个 `body_clear`（负=擦/撞柱）。')
    w('')

    w('## 中位最快的 15 个候选')
    w('')
    w('| 候选 | 参数 | 中位 | 最优 | 撞柱 | 最差间隙 | score |')
    w('|---|---|---|---|---|---|---|')
    for c in sorted(cands, key=lambda c: c['med'])[:15]:
        ps = ' '.join('%s=%g' % (k, v) for k, v in sorted(c['params'].items()))
        w('| %s | %s | %.2f | %.2f | %d/%d | %.1f | %.3f |'
          % (c['label'], ps or '—', c['med'], c['mn'], c['hits'], c['n'],
             c['gap'], c['score']))
    w('')

    io.open(OUT, 'w', encoding='utf-8').write('\n'.join(o))
    print('OK -> %s (%d 行, 候选 %d 个)' % (OUT, len(o), len(cands)))


if __name__ == '__main__':
    main()
