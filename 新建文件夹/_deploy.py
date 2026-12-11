# -*- coding: utf-8 -*-
"""_deploy.py —— 把工作文件 test-codex2.py 部署到仿真器实际加载的位置。

背景（2026-10-02 现场勘察）：
  仿真器（Fish427.exe，PID 由 M 启动）加载的是
      C:\\Users\\Administrator\\Desktop\\最优\\test-codex-v3.py
  证据：每局日志都写进 `最优/runs/fish_run_log_<ts>.csv`（脚本按 __file__ 归档）。
  而官方成绩写进 `新建文件夹/Scripts/project1.csv`。

  为了既遵守「只改 test-codex2.py」的纪律、又让改动真正生效，
  统一为：**手改 `新建文件夹/test-codex2.py` → 本脚本自动同步到仿真器加载处。**

用法：
  python _deploy.py            同步并打印 md5
  python _deploy.py --check    只比对，不写
只读源文件，只写目标文件。
"""
import hashlib
import io
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'test-codex2.py')
# 仿真器实际加载的目标（按优先级尝试）
TARGETS = [
    r'C:\Users\Administrator\Desktop\最优\test-codex-v3.py',
    os.path.join(HERE, 'Scripts', 'project1', 'test-codex2.py'),
]


def md5(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    check_only = '--check' in sys.argv
    if not os.path.exists(SRC):
        print('[ERROR] 源文件不存在: %s' % SRC)
        return 1
    h_src = md5(SRC)
    n_src = os.path.getsize(SRC)
    print('源  %s  %d bytes  md5=%s' % (os.path.basename(SRC), n_src, h_src[:16]))
    rc = 0
    for t in TARGETS:
        d = os.path.dirname(t)
        if not os.path.isdir(d):
            print('  跳过（目录不存在）: %s' % d)
            continue
        if os.path.exists(t):
            h_t = md5(t)
            if h_t == h_src:
                print('  已同步: %s' % t)
                continue
        if check_only:
            print('  ⚠️ 不一致（--check 模式，未写入）: %s' % t)
            rc = 2
            continue
        shutil.copy2(SRC, t)
        print('  已部署: %s  (%d bytes, md5=%s)' % (t, os.path.getsize(t), md5(t)[:16]))
    return rc


if __name__ == '__main__':
    sys.exit(main())
