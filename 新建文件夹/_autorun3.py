# -*- coding: utf-8 -*-
"""_autorun3.py —— 带"仿真器自愈"的实机回归执行器（单实例强制）。

背景（2026-10-03 查清，推翻早前"长会话退化"误判）：
  `Fish427.exe` 只是 **launcher**，真正的仿真是 **`Fish427-Win64-Shipping.exe`**。
  只杀 launcher ⇒ Shipping 连同窗口残留 ⇒ 多次重启后出现**多个重叠 UnrealWindow**，
  而 `winctl.click('Fish427', …)` 只取第一个 ⇒ 可能点到**陈旧空转窗口** ⇒ 点了没反应，
  日志表现为连续 `无成绩(stalled)`（点"开始仿真"后鱼停在起点、60s 归零）。

本脚本在 `_autorun.py` 基础上加：
  1) **两个镜像名都杀**、循环杀到归零，再单实例启动，并校验窗口数 == 1；
  2) 连续 K 局无成绩 ⇒ 杀干净重启 + `_pick3.py` 重选脚本 → 续跑（成绩表追加，不受影响）。

用法：python _autorun3.py N 超时 tag [每局超时=60] [连续卡死阈值=2]
"""
import ctypes
import ctypes.wintypes
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _autorun as A  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
EXE = os.path.join(HERE, 'Fish427.exe')
# ★★ 2026-10-03 关键：仿真器**只执行位于 `<exe_dir>/Scripts/project1/` 下的脚本**。
#    选别的路径（例如工作区根目录）时，仿真器界面会**照常显示该路径**、也不报错，
#    但运行时脚本根本不被加载（实测：`__file__` 侧的 `fish_run_log.csv` 只写了个表头、
#    一帧数据都没有 ⇒ 鱼原地不动、60s 无成绩）。
#    ⇒ 权威源仍是工作区根的 `test-codex2.py`（遵守"只改 test-codex2.py"），
#      但跑批前**必须同步到 `Scripts/project1/`** 并从那里选。
SCRIPT_SRC = os.path.join(HERE, 'test-codex2.py')
SCRIPT_DIR = os.path.join(HERE, 'Scripts', 'project1')
SCRIPT = os.path.join(SCRIPT_DIR, 'test-codex2.py')
PICK = os.path.join(HERE, '_pick3.py')


def sync_script():
    """工作区根 test-codex2.py → Scripts/project1/test-codex2.py（跑批前必做）。"""
    import shutil
    if not os.path.isdir(SCRIPT_DIR):
        os.makedirs(SCRIPT_DIR)
    shutil.copy2(SCRIPT_SRC, SCRIPT)
    import hashlib
    h = hashlib.md5(open(SCRIPT, 'rb').read()).hexdigest()[:16]
    print('  [同步] %s → Scripts/project1/  md5=%s' % (os.path.basename(SCRIPT_SRC), h))
    return True
u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)


def sim_windows():
    out = []

    def cb(h, l):
        if not u.IsWindowVisible(h):
            return True
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, c, 256)
        if 'UnrealWindow' in c.value:
            out.append(h)
        return True

    u.EnumWindows(CB(cb), 0)
    return out


SIM_IMAGES = ('Fish427.exe', 'Fish427-Win64-Shipping.exe')


def sim_pids():
    """★ 关键：Fish427.exe 只是**启动器**，真正的仿真是 Fish427-Win64-Shipping.exe。
    只杀启动器 ⇒ Shipping 进程连同它的窗口会残留 ⇒ 多次启动后会有多个重叠窗口，
    `winctl.click('Fish427',…)` 取到的可能是**陈旧的空转窗口** ⇒ 点了没反应、
    日志表现为"连续无成绩"（曾误判为'仿真器长会话退化'）。
    ⇒ 两个镜像名都要杀，且必须确认归零后再启动。"""
    pids = []
    for img in SIM_IMAGES:
        r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq %s' % img],
                           capture_output=True, text=True, encoding='gbk', errors='replace')
        for ln in (r.stdout or '').splitlines():
            p = ln.split()
            if len(p) >= 2 and p[0].lower() == img.lower() and p[1].isdigit():
                pids.append(int(p[1]))
    return pids


def kill_sims():
    for _ in range(6):
        ps = sim_pids()
        if not ps:
            break
        for pid in ps:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
        time.sleep(1.5)
    # ★ 2026-10-03：必须等窗口真正销毁，否则残留的"幽灵窗口"会让 launch_sim
    #   永远卡在 `窗口 2 / 进程 1`（进程只剩 1 个，但枚举到 2 个顶层窗口）
    #   ——实测这样会让整批在 recover 里死等。等窗口归零（最多 20s）再启动。
    for _ in range(20):
        if not sim_windows():
            break
        time.sleep(1.0)
    time.sleep(3.0)          # 等窗口销毁 + 端口释放


def launch_sim():
    """单实例启动。⚠️ 必须等窗口数稳定为 1（进程/窗口销毁有延迟，
    刚起来就判定会误报 "2 个窗口"），并且多等一会儿等 DDS 就绪。"""
    DETACHED_PROCESS = 0x00000008
    CREATE_NEW_PROCESS_GROUP = 0x00000200
    flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([EXE], cwd=HERE, creationflags=flags,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
    for _ in range(60):
        time.sleep(1.0)
        if sim_windows():
            break
    else:
        return False
    # 等"窗口数==1 且进程数==1"连续两秒成立
    stable = 0
    for _ in range(40):
        time.sleep(1.0)
        nw, np_ = len(sim_windows()), len(sim_pids())
        if nw == 1 and np_ == 1:
            stable += 1
            if stable >= 3:
                print('  [自愈] 单实例就绪（窗口1/进程1），settle 18s')
                time.sleep(18.0)     # 等菜单页 + DDS 完全就绪
                return len(sim_windows()) == 1 and len(sim_pids()) == 1
        else:
            stable = 0
            print('  [自愈] 等待稳定：窗口 %d / 进程 %d' % (nw, np_))
            time.sleep(2.0)
    return False


def pick_script():
    r = subprocess.run([PY, PICK, SCRIPT], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = (r.stdout or '')
    ok = ('结果: 文件对话框剩 0 个, 错误框 0 个' in out)
    print('  [自愈] 选脚本: %s' % ('成功' if ok else '失败'))
    if not ok:
        print(out.strip())
    return ok


def ensure_sim():
    """★ 不要无故杀健康的仿真器。
    实测：把一个**跑得好好的**仿真器杀掉后立刻重启，新实例第一局常常"点了没反应"
    （疑似端口/资源未释放）⇒ 空耗一局才恢复。所以：
      - 若恰好 1 个实例 ⇒ 直接复用，仅重新选中脚本（`_pick3` 会先点"退出仿真"回菜单页）；
      - 否则（0 个或多个重叠窗口）⇒ 杀干净 + 单实例启动 + 选脚本。"""
    n = len(sim_pids())
    if n == 1:
        print('  [自愈] 复用已有单实例仿真器，重新选脚本')
        sync_script()
        return pick_script()
    print('  [自愈] 当前实例数=%d，清理后单实例启动…' % n)
    kill_sims()
    if not launch_sim():
        print('  [自愈] 启动失败'); return False
    return pick_script()


def recover_sim():
    """判异常后的恢复：全清 + 单实例重启 + 选脚本。"""
    kill_sims()
    sync_script()
    if not launch_sim():
        return False
    # 新实例第一局不可靠 ⇒ 多等一会
    time.sleep(6.0)
    return pick_script()


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    timeout = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    tag0 = sys.argv[3] if len(sys.argv) > 3 else 'a3'
    stall_limit = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    # 主动重启周期（0=关闭）。用于检验"新鲜仿真器是否产更干净的局"。
    restart_every = int(sys.argv[5]) if len(sys.argv) > 5 else 0

    if not os.path.isdir(A.OUT):
        os.makedirs(A.OUT)
    print('=== 自愈回归 %d 局（标签 %s）===' % (n, tag0))
    print('  成绩表 → %s' % A.score_path())
    print('  明细日志 → %s' % A.RUNS)
    sync_script()
    ensure_sim()

    res = []
    stalls = 0
    i = 0
    while i < n:
        tag = '%s%d' % (tag0, i + 1)
        r = A.one(tag, timeout)
        res.append(r)
        if r['score']:
            stalls = 0
        else:
            # 单局失败先重试一次；仍失败才计一次"逻辑局失败"
            A.bailout()
            time.sleep(5.0)
            r2 = A.one(tag + 'b', timeout)
            res.append(r2)
            if r2['score']:
                stalls = 0
            else:
                stalls += 1
                if stalls >= stall_limit:
                    print('  [自愈] 连续 %d 局无成绩 ⇒ 重启仿真器' % stalls)
                    if recover_sim():
                        stalls = 0
                        time.sleep(1.0)
                    else:
                        print('  [自愈] 重启失败，中止'); break
        i += 1
        time.sleep(1.5)
        # 主动周期重启：验证"新鲜会话更干净"假设
        if restart_every > 0 and i < n and (i % restart_every == 0):
            print('  [主动重启] 已完成 %d 局 ⇒ 重启仿真器' % i)
            if recover_sim():
                stalls = 0
                time.sleep(1.0)

    ok = [r for r in res if r['score']]
    print()
    print('=== 汇总 ===')
    if ok:
        ss = sorted(r['score'] for r in ok)
        import statistics as st
        print('  有效 %d/%d  最好 %.2f  中位 %.2f  最差 %.2f'
              % (len(ok), len(res), ss[0], st.median(ss), ss[-1]))


if __name__ == '__main__':
    main()
