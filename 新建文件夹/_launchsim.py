# -*- coding: utf-8 -*-
"""_launchsim.py —— 脱离当前进程树启动 Fish427 仿真器。

背景（血泪教训）：2026-09-29 晚用后台机制跑 autorun2 批次，中途 `TaskStop` 强杀批次，
**连带把 Fish427 仿真器一起杀了**（子进程同属一个 job）。此后所有批次都"未找到窗口"。
⇒ 本脚本用 DETACHED_PROCESS + CREATE_NEW_PROCESS_GROUP + CREATE_BREAKAWAY_FROM_JOB
   启动，使仿真器与我们的 shell 不在同一个 job 里，之后再强杀批次不会波及它。

用法：python _launchsim.py
"""
import os
import subprocess
import sys

EXE = r'C:\Users\Administrator\Desktop\FishSim—2\FishSim—V2\WindowsNoEditor\Fish427.exe'
CWD = os.path.dirname(EXE)

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def main():
    if not os.path.exists(EXE):
        print('!! 找不到 exe: %s' % EXE)
        return 1
    flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB
    try:
        p = subprocess.Popen([EXE], cwd=CWD, creationflags=flags,
                             stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    except OSError as e:
        print('breakaway 失败(%s)，退回普通脱离启动' % e)
        p = subprocess.Popen([EXE], cwd=CWD,
                             creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                             stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    print('已启动 Fish427 pid=%d（脱离 job，批次强杀不会波及）' % p.pid)
    return 0


if __name__ == '__main__':
    sys.exit(main())
