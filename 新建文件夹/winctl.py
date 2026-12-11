# -*- coding: utf-8 -*-
"""
winctl.py —— 窗口截图 / 聚焦 / 点击 / 键盘（纯 ctypes，供无人值守回归用）

用法：
  python winctl.py list                      列出可见顶层窗口
  python winctl.py shot <标题子串> <输出png>   截图（先尝试 PrintWindow，失败则前置+抓屏）
  python winctl.py focus <标题子串>
  python winctl.py click <标题子串> <x> <y>   在窗口客户区坐标 (x,y) 处点击
  python winctl.py text <字符串>              向前台窗口发送文本（Unicode，用于填文件框）
  python winctl.py key <vk十进制>             向前台窗口敲一个键（13=回车，0x09=Tab）

为什么需要 text/key（2026-09-29）：仿真器的"选择 python 文件"弹的是 Windows 文件对话框，
仿真器**不记忆**上次选择（新实例起来是"当前未选择"）⇒ 必须用键盘把完整路径打进文件名框。
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

# ---- SendInput 结构（Unicode 文本注入用）----
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wt.WORD), ('wScan', wt.WORD), ('dwFlags', wt.DWORD),
                ('time', wt.DWORD), ('dwExtraInfo', ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    """⚠️ 必须放在 union 里：INPUT 的大小在 x64 下是 40 字节（=按最大的 MOUSEINPUT 对齐）。
    只放 KEYBDINPUT 会得到 32 字节 ⇒ SendInput 直接返回 0（ERROR_INVALID_PARAMETER）。"""
    _fields_ = [('dx', wt.LONG), ('dy', wt.LONG), ('mouseData', wt.DWORD),
                ('dwFlags', wt.DWORD), ('time', wt.DWORD),
                ('dwExtraInfo', ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [('ki', KEYBDINPUT), ('mi', MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [('type', wt.DWORD), ('u', _INPUTUNION)]


def _send(inp_list):
    n = len(inp_list)
    arr = (INPUT * n)(*inp_list)
    sent = user32.SendInput(n, ctypes.byref(arr), ctypes.sizeof(INPUT))
    return sent == n


def _uni(ch, up=False):
    i = INPUT()
    i.type = INPUT_KEYBOARD
    i.u.ki = KEYBDINPUT(0, ord(ch), KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0), 0, 0)
    return i


def send_text(s, delay=0.012):
    """把字符串逐字符注入到**前台窗口**（Unicode，绕过输入法/键盘布局）。"""
    ok = 0
    for ch in s:
        if _send([_uni(ch, False), _uni(ch, True)]):
            ok += 1
        time.sleep(delay)
    print('已发送文本 %d/%d 字符' % (ok, len(s)))
    return ok == len(s)


def press_vk(vk, delay=0.05):
    """敲一个虚拟键（13=Enter, 9=Tab, 27=Esc）。"""
    down = INPUT()
    down.type = INPUT_KEYBOARD
    down.u.ki = KEYBDINPUT(vk, 0, 0, 0, 0)
    up = INPUT()
    up.type = INPUT_KEYBOARD
    up.u.ki = KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, 0)
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(delay)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))
    print('已按键 vk=%d' % vk)



def list_windows(visible_only=True):
    out = []

    def cb(hwnd, lparam):
        if visible_only and not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            out.append((hwnd, buf.value, cls.value))
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return out


def find(title_part):
    cands = [w for w in list_windows() if title_part.lower() in w[1].lower()]
    if not cands:
        return None
    # 优先非最小化的
    for hwnd, t, c in cands:
        if not user32.IsIconic(hwnd):
            return hwnd
    return cands[0][0]


def rect_of(hwnd):
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def focus(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)          # SW_RESTORE
    user32.ShowWindow(hwnd, 5)              # SW_SHOW
    user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.4)


def grab(title_part, out):
    from PIL import Image, ImageGrab
    hwnd = find(title_part)
    if not hwnd:
        print('未找到窗口: %s' % title_part)
        return None
    l, t, r, b = rect_of(hwnd)
    w, h = r - l, b - t
    # 先试 PrintWindow（可抓被遮挡的窗口）
    hdc = user32.GetWindowDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    ok = user32.PrintWindow(hwnd, mdc, 2)
    gdi32.BitBlt(mdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                    ('biPlanes', wt.WORD), ('biBitCount', wt.WORD),
                    ('biCompression', wt.DWORD), ('biSizeImage', wt.DWORD),
                    ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG),
                    ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]

    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth, bi.biHeight = w, -h
    bi.biPlanes, bi.biBitCount = 1, 32
    buflen = w * h * 4
    buf = ctypes.create_string_buffer(buflen)
    got = gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)
    if got and buflen:
        im = Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1)
        # 判断是否全黑（UE4 用 D3D 时 PrintWindow 常返回黑图）
        ex = im.convert('L').getextrema()
        if ex[1] > 8:
            im.convert('RGB').save(out)
            print('PrintWindow 截图成功 hwnd=%d %dx%d -> %s' % (hwnd, w, h, out))
            return hwnd
    focus(hwnd)
    time.sleep(0.6)
    l, t, r, b = rect_of(hwnd)
    im = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
    im.save(out)
    print('前置+抓屏截图 hwnd=%d %dx%d -> %s' % (hwnd, im.size[0], im.size[1], out))
    return hwnd


def click(title_part, x, y):
    hwnd = find(title_part)
    if not hwnd:
        print('未找到窗口')
        return
    focus(hwnd)
    l, t, r, b = rect_of(hwnd)
    sx, sy = l + int(x), t + int(y)
    user32.SetCursorPos(sx, sy)
    time.sleep(0.15)
    user32.mouse_event(0x0002, 0, 0, 0, 0)      # LEFTDOWN
    time.sleep(0.08)
    user32.mouse_event(0x0004, 0, 0, 0, 0)      # LEFTUP
    print('已点击窗口 (%d,%d) -> 屏幕 (%d,%d)' % (int(x), int(y), sx, sy))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'list'
    if cmd == 'list':
        for hwnd, title, cls in list_windows():
            l, t, r, b = rect_of(hwnd)
            print('%8d  %-28s %-24s %dx%d @(%d,%d)' % (hwnd, title[:28], cls[:24],
                                                       r - l, b - t, l, t))
    elif cmd == 'shot':
        grab(sys.argv[2], sys.argv[3])
    elif cmd == 'focus':
        h = find(sys.argv[2])
        if h:
            focus(h)
            print('已前置', h)
        else:
            print('未找到')
    elif cmd == 'click':
        click(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    elif cmd == 'text':
        send_text(sys.argv[2])
    elif cmd == 'key':
        press_vk(int(sys.argv[2], 0))
