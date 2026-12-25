"""Оголошення функцій Windows для ctypes. Лише сигнатури, жодної логіки."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W

LRESULT, WPARAM, LPARAM, ULONG_PTR = C.c_ssize_t, C.c_size_t, C.c_ssize_t, C.c_size_t
HOOKPROC = C.WINFUNCTYPE(LRESULT, C.c_int, WPARAM, LPARAM)
WNDPROC = C.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, WPARAM, LPARAM)

user32 = C.WinDLL("user32", use_last_error=True)
kernel32 = C.WinDLL("kernel32", use_last_error=True)
shell32 = C.WinDLL("shell32", use_last_error=True)


class KBDLLHOOKSTRUCT(C.Structure):
    _fields_ = [("vkCode", W.DWORD), ("scanCode", W.DWORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(C.Structure):
    _fields_ = [("wVk", W.WORD), ("wScan", W.WORD), ("dwFlags", W.DWORD),
                ("time", W.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(C.Structure):       # потрібна, щоб INPUT мала правильний розмір
    _fields_ = [("dx", W.LONG), ("dy", W.LONG), ("mouseData", W.DWORD), ("dwFlags", W.DWORD),
                ("time", W.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(C.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(C.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", W.DWORD), ("u", _INPUTUNION)]


class GUITHREADINFO(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("flags", W.DWORD), ("hwndActive", W.HWND),
                ("hwndFocus", W.HWND), ("hwndCapture", W.HWND), ("hwndMenuOwner", W.HWND),
                ("hwndMoveSize", W.HWND), ("hwndCaret", W.HWND), ("rcCaret", W.RECT)]


class WNDCLASSW(C.Structure):
    _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", C.c_int),
                ("cbWndExtra", C.c_int), ("hInstance", W.HINSTANCE), ("hIcon", W.HICON),
                ("hCursor", W.HANDLE), ("hbrBackground", W.HBRUSH),
                ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]


class GUID(C.Structure):
    _fields_ = [("a", W.DWORD), ("b", W.WORD), ("c", W.WORD), ("d", C.c_ubyte * 8)]


class NOTIFYICONDATAW(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT),
                ("uCallbackMessage", W.UINT), ("hIcon", W.HICON), ("szTip", W.WCHAR * 128),
                ("dwState", W.DWORD), ("dwStateMask", W.DWORD), ("szInfo", W.WCHAR * 256),
                ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", W.HICON)]


def _sig(dll, name, res, *args):
    f = dll[name]           # кожному оголошенню свій об'єкт: getattr дав би спільний, і чужий опис його зламав би
    f.restype, f.argtypes = res, args
    return f


SetWindowsHookEx = _sig(user32, "SetWindowsHookExW", W.HHOOK, C.c_int, HOOKPROC, W.HINSTANCE, W.DWORD)
UnhookWindowsHookEx = _sig(user32, "UnhookWindowsHookEx", W.BOOL, W.HHOOK)
CallNextHookEx = _sig(user32, "CallNextHookEx", LRESULT, W.HHOOK, C.c_int, WPARAM, LPARAM)
SendInput = _sig(user32, "SendInput", W.UINT, W.UINT, C.POINTER(INPUT), C.c_int)
GetAsyncKeyState = _sig(user32, "GetAsyncKeyState", C.c_short, C.c_int)
GetKeyState = _sig(user32, "GetKeyState", C.c_short, C.c_int)
GetMessage = _sig(user32, "GetMessageW", C.c_int, C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
PeekMessage = _sig(user32, "PeekMessageW", W.BOOL, C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT, W.UINT)
TranslateMessage = _sig(user32, "TranslateMessage", W.BOOL, C.POINTER(W.MSG))
DispatchMessage = _sig(user32, "DispatchMessageW", LRESULT, C.POINTER(W.MSG))
PostMessage = _sig(user32, "PostMessageW", W.BOOL, W.HWND, W.UINT, WPARAM, LPARAM)
PostThreadMessage = _sig(user32, "PostThreadMessageW", W.BOOL, W.DWORD, W.UINT, WPARAM, LPARAM)
PostQuitMessage = _sig(user32, "PostQuitMessage", None, C.c_int)
SetTimer = _sig(user32, "SetTimer", ULONG_PTR, W.HWND, ULONG_PTR, W.UINT, C.c_void_p)
GetForegroundWindow = _sig(user32, "GetForegroundWindow", W.HWND)
SetForegroundWindow = _sig(user32, "SetForegroundWindow", W.BOOL, W.HWND)
GetGUIThreadInfo = _sig(user32, "GetGUIThreadInfo", W.BOOL, W.DWORD, C.POINTER(GUITHREADINFO))
GetWindowThreadProcessId = _sig(user32, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
GetKeyboardLayout = _sig(user32, "GetKeyboardLayout", W.HKL, W.DWORD)
GetKeyboardLayoutList = _sig(user32, "GetKeyboardLayoutList", C.c_int, C.c_int, C.POINTER(W.HKL))
ToUnicodeEx = _sig(user32, "ToUnicodeEx", C.c_int, W.UINT, W.UINT, C.POINTER(C.c_ubyte), W.LPWSTR,
                   C.c_int, W.UINT, W.HKL)
MapVirtualKeyEx = _sig(user32, "MapVirtualKeyExW", W.UINT, W.UINT, W.UINT, W.HKL)
SendMessageTimeout = _sig(user32, "SendMessageTimeoutW", LRESULT, W.HWND, W.UINT, WPARAM, LPARAM, W.UINT,
                          W.UINT, C.POINTER(ULONG_PTR))
GetWindowLong = _sig(user32, "GetWindowLongW", W.LONG, W.HWND, C.c_int)
GetClassName = _sig(user32, "GetClassNameW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
RegisterClass = _sig(user32, "RegisterClassW", W.ATOM, C.POINTER(WNDCLASSW))
CreateWindowEx = _sig(user32, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD,
                      C.c_int, C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p)
DestroyWindow = _sig(user32, "DestroyWindow", W.BOOL, W.HWND)
DefWindowProc = _sig(user32, "DefWindowProcW", LRESULT, W.HWND, W.UINT, WPARAM, LPARAM)
RegisterWindowMessage = _sig(user32, "RegisterWindowMessageW", W.UINT, W.LPCWSTR)
LoadImage = _sig(user32, "LoadImageW", W.HANDLE, W.HINSTANCE, W.LPCWSTR, W.UINT, C.c_int, C.c_int, W.UINT)
GetSystemMetrics = _sig(user32, "GetSystemMetrics", C.c_int, C.c_int)
CreatePopupMenu = _sig(user32, "CreatePopupMenu", W.HMENU)
AppendMenu = _sig(user32, "AppendMenuW", W.BOOL, W.HMENU, W.UINT, ULONG_PTR, W.LPCWSTR)
TrackPopupMenu = _sig(user32, "TrackPopupMenu", W.UINT, W.HMENU, W.UINT, C.c_int, C.c_int, C.c_int,
                      W.HWND, C.c_void_p)
DestroyMenu = _sig(user32, "DestroyMenu", W.BOOL, W.HMENU)
GetCursorPos = _sig(user32, "GetCursorPos", W.BOOL, C.POINTER(W.POINT))
MessageBox = _sig(user32, "MessageBoxW", C.c_int, W.HWND, W.LPCWSTR, W.LPCWSTR, W.UINT)
GetModuleHandle = _sig(kernel32, "GetModuleHandleW", W.HMODULE, W.LPCWSTR)
GetCurrentThreadId = _sig(kernel32, "GetCurrentThreadId", W.DWORD)
CreateMutex = _sig(kernel32, "CreateMutexW", W.HANDLE, C.c_void_p, W.BOOL, W.LPCWSTR)
OpenProcess = _sig(kernel32, "OpenProcess", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
CloseHandle = _sig(kernel32, "CloseHandle", W.BOOL, W.HANDLE)
QueryFullProcessImageName = _sig(kernel32, "QueryFullProcessImageNameW", W.BOOL, W.HANDLE, W.DWORD,
                                 W.LPWSTR, C.POINTER(W.DWORD))
NotifyIcon = _sig(shell32, "Shell_NotifyIconW", W.BOOL, W.DWORD, C.POINTER(NOTIFYICONDATAW))
QueryUserNotificationState = _sig(shell32, "SHQueryUserNotificationState", C.c_long, C.POINTER(C.c_int))
