# -*- coding: utf-8 -*-
"""_pickscript.py —— 可靠地把仿真器"选择python文件"对话框指到指定脚本。

背景：winctl.send_text 的 SendInput 注入不落到对话框的 Edit 控件（实测 Edit 仍为空，
反而被 Enter 当成"打开选中的文件夹"）。本脚本改走：
  1) 点「选择python文件」按钮（客户区 ~(970,755)）打开对话框；
  2) 枚举对话框子控件拿到文件名 Edit；
  3) 用 WM_CHAR 逐字符直接写入 Edit（不依赖前台焦点），回读校验；
  4) BM_CLICK「打开(&O)」；
  5) 打印结果。
用法：python _pickscript.py "C:\\path\\to\\script.py"
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

u = ctypes.windll.user32
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

WM_CHAR = 0x0102
BM_CLICK = 0x00F5


def find_window(title_part):
    out = []

    def cb(h, l):
        if not u.IsWindowVisible(h):
            return True
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, c, 256)
        if title_part.lower() in b.value.lower():
            out.append((h, b.value, c.value))
        return True

    u.EnumWindows(CB(cb), 0)
    return out


def children_of(top):
    res = []

    def cb(h, l):
        c = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(h, c, 256)
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        res.append((h, c.value, b.value))
        return True

    u.EnumChildWindows(top, CB(cb), 0)
    return res


def click(title_part, x, y):
    h = None
    for hw, t, c in find_window(title_part):
        if 'UnrealWindow' in c:
            h = hw
            break
    if h is None:
        print('!! 未找到仿真器窗口')
        return False
    u.ShowWindow(h, 9)
    u.SetForegroundWindow(h)
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    u.SetCursorPos(r.left + int(x), r.top + int(y))
    time.sleep(0.2)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.08)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    return True


def main():
    path = sys.argv[1]
    # 0) 若已有残留对话框，先关掉（点「取消」）
    old = find_window('请选择文件')
    if old:
        for h, c, t in children_of(old[0][0]):
            if c == 'Button' and t.startswith('取消'):
                u.SendMessageW(h, BM_CLICK, 0, 0)
                break
        time.sleep(1.0)
    # 1) 打开对话框
    click('Fish427', 970, 755)
    dlg = None
    for _ in range(30):
        time.sleep(0.4)
        w = find_window('请选择文件')
        if w:
            dlg = w[0][0]
            break
    if not dlg:
        print('!! 对话框未出现')
        return 1
    print('对话框 hwnd=%d' % dlg)

    # 2) 找文件名 Edit（ComboBox 里的那个，通常是最靠下/最宽的）
    kids = children_of(dlg)
    edits = [(h, t) for h, c, t in kids if c == 'Edit']
    btns = [(h, t) for h, c, t in kids if c == 'Button']
    if not edits:
        print('!! 未找到 Edit 控件')
        return 1
    # 取最后一个 Edit（文件名行）
    edit = edits[-1][0]
    print('Edit hwnd=%d（共 %d 个）' % (edit, len(edits)))

    # 3) Alt+N 聚焦「文件名(N)」→ SendInput 注入 Unicode 路径
    #    （标准资源管理器对话框用 &N 助记符；此时焦点才在文件名 Edit 上）
    VK_MENU, VK_N = 0x12, 0x4E
    u.keybd_event(VK_MENU, 0, 0, 0)
    time.sleep(0.08)
    u.keybd_event(VK_N, 0, 0, 0)
    time.sleep(0.08)
    u.keybd_event(VK_N, 0, 2, 0)
    u.keybd_event(VK_MENU, 0, 2, 0)
    time.sleep(0.4)
    sys.path.insert(0, r'C:\Users\Administrator\Desktop\优代码\新建文件夹')
    import winctl
    winctl.send_text(path, delay=0.015)
    time.sleep(0.4)

    # 回读全部 Edit，任一匹配即算成功
    kids2 = children_of(dlg)
    got = ''
    for h, c, t in kids2:
        if c == 'Edit':
            nn = u.GetWindowTextLengthW(h)
            bb = ctypes.create_unicode_buffer(nn + 2)
            u.GetWindowTextW(h, bb, nn + 2)
            if bb.value.strip():
                got = bb.value.strip()
    print('Edit 回读: %r' % got)
    if got.lower() != path.strip().lower():
        print('!! 回读不一致，中止（不点打开）')
        return 2

    # 4) 点「打开」
    open_btn = None
    for h, t in btns:
        if t.startswith('打开'):
            open_btn = h
            break
    if open_btn is None:
        print('!! 未找到「打开」按钮，按键回车兜底')
        u.SendMessageW(edit, 0x0100, 13, 0)
    else:
        u.SendMessageW(open_btn, BM_CLICK, 0, 0)
        print('已点「打开」')
    time.sleep(2.0)

    # 5) 验证对话框关闭
    left = find_window('请选择文件')
    print('对话框已关闭' if not left else '!! 对话框仍在')
    return 0


if __name__ == '__main__':
    sys.exit(main())
