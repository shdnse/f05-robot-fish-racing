# -*- coding: utf-8 -*-
"""_sel2.py —— 带诊断的脚本选择：先关残余对话框，再点按钮、灌路径、读错误文本。

用法: python _sel2.py <脚本绝对路径>
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time

u = ctypes.windll.user32
DLG = '请选择文件'
CB = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
WM_SETTEXT = 0x000C
WM_CLOSE = 0x0010
WM_CHAR = 0x0102
BM_CLICK = 0x00F5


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
        r = wt.RECT()
        u.GetWindowRect(c, ctypes.byref(r))
        out.append((c, cl.value, b.value, (r.left, r.top, r.right, r.bottom)))
        return True
    u.EnumChildWindows(h, CB(cb), 0)
    return out


def rect_of(h):
    r = wt.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def click_win(hwnd, x, y):
    u.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    l, t, _, _ = rect_of(hwnd)
    u.SetCursorPos(l + int(x), t + int(y))
    time.sleep(0.15)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.08)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.5)


def close_all_dialogs():
    for h, t in wins():
        if t.strip() == DLG:
            u.PostMessageW(h, WM_CLOSE, 0, 0)
    time.sleep(1.2)


def main():
    path = sys.argv[1]
    print('目标:', path, os.path.exists(path))
    close_all_dialogs()
    left = [t for h, t in wins() if t.strip() == DLG]
    print('关闭后残留对话框:', len(left))

    sim = [h for h, t in wins() if t.strip() == 'Fish427']
    if not sim:
        print('!! 无仿真器窗口'); return 1
    click_win(sim[0], 995, 745)
    time.sleep(3.0)

    dlg = [h for h, t in wins() if t.strip() == DLG]
    if not dlg:
        print('!! 对话框未出现'); return 1
    # 取最大的那个 = 文件对话框
    dlg.sort(key=lambda h: (rect_of(h)[2] - rect_of(h)[0]) * (rect_of(h)[3] - rect_of(h)[1]))
    big = dlg[-1]
    small = dlg[:-1]
    print('对话框数=%d 大=%d 小=%s' % (len(dlg), big, small))
    for h in small:
        u.PostMessageW(h, WM_CLOSE, 0, 0)
    time.sleep(0.6)

    ks = kids(big)
    print('--- 文件对话框控件 ---')
    for c, cl, tx, rc in ks:
        if cl in ('Edit', 'ComboBox', 'ComboBoxEx32', 'Button', 'ToolbarWindow32'):
            print('  %-16s hwnd=%-10d %-30r %s' % (cl, c, tx[:30], rc))

    par = {c: u.GetParent(c) for c, cl, tx, rc in ks}
    combo_ex = next((c for c, cl, tx, rc in ks if cl == 'ComboBoxEx32'), None)
    combo = next((c for c, cl, tx, rc in ks if cl == 'ComboBox' and par.get(c) == combo_ex), None)
    edit = next((c for c, cl, tx, rc in ks if cl == 'Edit' and par.get(c) == combo), None)
    btn = next((c for c, cl, tx, rc in ks if cl == 'Button' and '打开' in tx), None)
    print('combo_ex=%s combo=%s edit=%s btn=%s' % (combo_ex, combo, edit, btn))
    if not (edit and btn):
        print('!! 控件不全'); return 1

    u.SendMessageW(edit, WM_SETTEXT, 0, ctypes.c_wchar_p(path))
    time.sleep(0.5)
    n = u.GetWindowTextLengthW(edit)
    b = ctypes.create_unicode_buffer(n + 2)
    u.GetWindowTextW(edit, b, n + 1)
    print('  灌入后回读 = %r' % b.value)
    if not b.value:
        # 退回 WM_CHAR 逐字
        for ch in path:
            u.PostMessageW(edit, WM_CHAR, ord(ch), 0)
            time.sleep(0.006)
        time.sleep(0.6)
        n = u.GetWindowTextLengthW(edit)
        b = ctypes.create_unicode_buffer(n + 2)
        u.GetWindowTextW(edit, b, n + 1)
        print('  WM_CHAR 后回读 = %r' % b.value)

    u.PostMessageW(btn, BM_CLICK, 0, 0)
    time.sleep(3.0)

    rest = [h for h, t in wins() if t.strip() == DLG]
    print('提交后对话框数:', len(rest))
    for h in rest:
        rc = rect_of(h)
        # 读该对话框里的 Static 文本
        txt = [tx for c, cl, tx, r2 in kids(h) if cl == 'Static' and tx]
        print('  残留 hwnd=%d size=%dx%d text=%s' % (h, rc[2] - rc[0], rc[3] - rc[1], txt[:2]))
    return 0


sys.exit(main())
