"""Windows 低级鼠标钩子：只监听鼠标侧键和中键，用来绑定技能/功能键。

鼠标按键用假的“扫描码”表示（不会和键盘扫描码冲突）：
1001 = 侧键1（通常是“后退”键），1002 = 侧键2（“前进”键），1003 = 中键。
只读取按下/松开，不拦截、不修改鼠标输入。
"""
import sys
import threading

MOUSE_BUTTONS = {1001: "侧键1", 1002: "侧键2", 1003: "中键"}


def start(callback):
    """callback(event_type, scan, name)，event_type 为 "down" / "up"。返回是否成功。"""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

    class MSLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = LRESULT
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    WH_MOUSE_LL = 14
    WM_MBUTTONDOWN, WM_MBUTTONUP, WM_XBUTTONDOWN, WM_XBUTTONUP = 0x0207, 0x0208, 0x020B, 0x020C
    ok = threading.Event()
    state = {}

    def proc(n_code, w_param, l_param):
        if n_code == 0:
            try:
                if w_param in (WM_XBUTTONDOWN, WM_XBUTTONUP):
                    info = ctypes.cast(l_param, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                    btn = (info.mouseData >> 16) & 0xFFFF  # 1 = 侧键1，2 = 侧键2
                    if btn in (1, 2):
                        scan = 1000 + btn
                        callback("down" if w_param == WM_XBUTTONDOWN else "up", scan, MOUSE_BUTTONS[scan])
                elif w_param in (WM_MBUTTONDOWN, WM_MBUTTONUP):
                    callback("down" if w_param == WM_MBUTTONDOWN else "up", 1003, MOUSE_BUTTONS[1003])
            except Exception:
                pass
        return user32.CallNextHookEx(None, n_code, w_param, l_param)

    def run():
        state["proc"] = HOOKPROC(proc)  # 保持引用，防止被回收
        state["hook"] = user32.SetWindowsHookExW(WH_MOUSE_LL, state["proc"], kernel32.GetModuleHandleW(None), 0)
        ok.set()
        if not state["hook"]:
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    threading.Thread(target=run, daemon=True).start()
    ok.wait(2)
    return bool(state.get("hook"))
