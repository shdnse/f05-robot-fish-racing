# -*- coding: utf-8 -*-
"""test-codex2.py 冒烟检查：抓「用了但没定义」的模块级常量 + 真导入 + 真调用控制器。

背景：2026-09-29 因两次编辑并行写同一文件，丢了 `YAW_PID_DT` 定义却留下调用处，
      `py_compile` 照样通过（NameError 是**运行期**错误），结果整局空跑 60s 被判无效成绩。
      本脚本用于在跑批之前拦住这一类错误。

用法：python smokecheck.py
退出码 0 = 通过；非 0 = 有问题，别去跑批。
"""
import ast
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'test-codex2.py')


def const_check():
    """全大写标识符只要被用到，就必须在文件里被赋值过（任意作用域）。"""
    s = io.open(SRC, encoding='utf-8').read()
    tree = ast.parse(s, SRC)
    defined = set(dir(__builtins__))
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            defined.add(node.id)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                defined.add((a.asname or a.name).split('.')[0])
    used = {}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
                and re.fullmatch(r'[A-Z][A-Z0-9_]{2,}', node.id)
                and node.id not in defined):
            used.setdefault(node.id, node.lineno)
    if used:
        print('[常量检查] FAIL 未定义：')
        for k, ln in sorted(used.items(), key=lambda kv: kv[1]):
            print('    %-22s 首次用于第 %d 行' % (k, ln))
        return False
    print('[常量检查] OK')
    return True


CHILD = r'''
import os, sys, time, types, traceback, importlib.util
p = sys.argv[1]
sys.path.insert(0, os.path.dirname(p))
# ---- 桩：仿真器的 DDS 模块 cue 在外部环境不存在 ----
cue = types.ModuleType("cue")
class _FCI(object):
    def __init__(self, *a, **k):
        self.tail_target_angel = 0.0
        self.wing_force_left = 0.0
        self.wing_force_right = 0.0
        self.wing_target_angel_left = -90.0
        self.wing_target_angel_right = -90.0
cue.FishCtrlInfo = _FCI
cue.FishInfo = object
cue.init = lambda *a, **k: None
cue.subscriber = lambda *a, **k: None
cue.publisher = lambda *a, **k: None
sys.modules["cue"] = cue
# ---- 桩：模块末尾是 while True: time.sleep(...) 保活循环，第一圈就跳出 ----
class _Done(Exception):
    pass
_real_sleep = time.sleep
def _stop(*a, **k):
    raise _Done()
time.sleep = _stop
mod = None
try:
    spec = importlib.util.spec_from_file_location("tcodex", p)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except _Done:
        pass                      # 正常：走到了保活循环并被打桩 sleep 弹出
finally:
    time.sleep = _real_sleep
if mod is None:
    print("IMPORT_FAIL"); sys.exit(3)
# ---- 真调用控制器：这一步才抓得到 NameError ----
try:
    import math
    sc = mod.SwimController()
    last = None
    for i in range(40):
        last = sc.step(0.0, math.radians(30.0), "orbit", now=i * 0.017, z=340.0)
    g = mod.PathGuide(mod.generate_path(step=8))
    dp = g.desired_point(-700.0, 40.0)
    print("IMPORT_OK tail=%.1f des=%s n=%d" % (last[0], dp[2], g.n))
except BaseException:
    traceback.print_exc(); print("CALL_FAIL"); sys.exit(4)
'''


def call_check():
    # 在临时目录里跑，避免冒烟重写工作目录的 fish_run_log.csv / runs/
    # （否则万一在跑批过程中执行，会把当次真日志覆盖掉）
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix='smoke_')
    dst = os.path.join(tmp, 'test-codex2.py')
    shutil.copy2(SRC, dst)
    try:
        r = subprocess.run([sys.executable, '-c', CHILD, dst],
                           capture_output=True, text=True, timeout=120)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = ((r.stdout or '') + (r.stderr or '')).strip()
    keep = [l for l in out.splitlines()
            if l.strip() and 'shell-runtime' not in l and 'dirname' not in l]
    print('[导入/调用] ' + (' | '.join(keep) if keep else '(无输出)'))
    return r.returncode == 0 and 'IMPORT_OK' in out


if __name__ == '__main__':
    ok = const_check()
    ok = call_check() and ok
    print('=== SMOKE %s ===' % ('PASS' if ok else 'FAIL'))
    sys.exit(0 if ok else 1)
