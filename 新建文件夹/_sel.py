# -*- coding: utf-8 -*-
"""_sel.py —— 稳健地给仿真器菜单页选好 python 脚本。
用法: python _sel.py [脚本绝对路径]   (默认 最优\test-codex-v3.py)

流程：关掉残留对话框 -> 点"选择python文件" -> 在弹窗里给 Edit 灌路径 -> 点"打开"。
全程用 PostMessage(异步)，不用 SendMessage(会阻塞)。
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

u = ctypes.windll.user32
SIM_TITLE = 'Fish427'
DLG_TITLE = '请选择文件'
WM_SETTEXT = 0x000C
WM_CLOSE = 0x0010
BM_CLICK = 0x00F5
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def wins():
    out = []
    def cb(h, l):
        if not u.IsWindowVisible(h):
            return True
        n = u.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            out.append((h, b.value))
        return True
    u.EnumWindows(CB(cb), 0)
    return out


def kids(h):
    out = []
    def cb(c, l):
        n = u.GetWindowTextLengthW(c)
        b = ctypes.create_unicode_buffer(n + 2)
        u.GetWindowTextW(c, b, n + 1)
        cl = ctypes.create_unicode_buffer(256)
        u.GetClassNameW(c, cl, 256)
        out.append((c, cl.value, b.value))
        return True
    u.EnumChildWindows(h, CB(cb), 0)
    return out


def rect_of(h):
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def click_win(hwnd, x, y):
    u.SetForegroundWindow(hwnd)
    time.sleep(0.25)
    l, t, _, _ = rect_of(hwnd)
    u.SetCursorPos(l + int(x), t + int(y))
    time.sleep(0.15)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.08)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.4)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else r'C:\Users\Administrator\Desktop\最优\test-codex-v3.py'
    print('目标脚本:', path, '存在=', os.path.exists(path))

    # 1) 关掉残留对话框
    for h, t in wins():
        if t.strip() == DLG_TITLE:
            u.PostMessageW(h, WM_CLOSE, 0, 0)
    time.sleep(1.0)

    sim = [h for h, t in wins() if t.strip() == SIM_TITLE]
    if not sim:
        print('!! 找不到仿真器窗口'); return 1
    sim = sim[0]
    # 2) 点"选择python文件"（窗口相对坐标 995,745）
    click_win(sim, 995, 745)
    time.sleep(2.2)

    dlg = [h for h, t in wins() if t.strip() == DLG_TITLE]
    if not dlg:
        print('!! 文件对话框未出现'); return 1
    dlg = dlg[-1]
    ks = kids(dlg)
    by_h = {c: (cl, tx) for c, cl, tx in ks}
    par = {c: u.GetParent(c) for c, cl, tx in ks}
    # 目标链: ComboBoxEx32 -> ComboBox -> Edit
    combo_ex = next((c for c, cl, tx in ks if cl == 'ComboBoxEx32'), None)
    combo = next((c for c, cl, tx in ks
                  if cl == 'ComboBox' and par.get(c) == combo_ex), None)
    edit = next((c for c, cl, tx in ks
                 if cl == 'Edit' and par.get(c) == combo), None)
    btn = next((c for c, cl, tx in ks if cl == 'Button' and '打开' in tx), None)
    print('combo_ex=%s combo=%s edit=%s btn=%s' % (combo_ex, combo, edit, btn))
    if not (combo and edit and btn):
        print('!! 控件链不完整'); return 1

    # 先清空，再用 WM_CHAR 逐字打入（WM_SETTEXT 在这类 shell 组合框上会被忽略）
    u.SendMessageW(edit, WM_SETTEXT, 0, ctypes.c_wchar_p(''))
    time.sleep(0.2)
    u.PostMessageW(edit, 0x0102, 8, 0)              # WM_CHAR 退格清空
    time.sleep(0.2)
    for ch in path:
        u.PostMessageW(edit, 0x0102, ord(ch), 0)    # WM_CHAR
        time.sleep(0.004)
    time.sleep(0.8)
    for name, h in (('Edit', edit), ('ComboBox', combo)):
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 2)
        u.GetWindowTextW(h, b, n + 1)
        print('  %s 回读 = %r' % (name, b.value))

    u.PostMessageW(btn, BM_CLICK, 0, 0)
    time.sleep(2.5)

    left = [t for h, t in wins() if t.strip() == DLG_TITLE]
    print('对话框残留:', len(left))
    return 0 if not left else 2


sys.exit(main())
