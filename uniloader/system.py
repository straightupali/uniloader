"""OS helpers: open files, show in folder, start with Windows, restart, shut down, taskbar progress."""
import ctypes
import os
import struct
import subprocess
import sys
import time
import uuid
from pathlib import Path

from .paths import APP_DIR, FROZEN

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "Uniloader"


def open_path(p):
    p = str(p)
    if os.name == "nt":
        os.startfile(p)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", p])


def reveal(p):
    p = Path(p)
    if os.name == "nt" and p.exists():
        subprocess.Popen(["explorer", f"/select,{p}"])
    elif sys.platform == "darwin" and p.exists():
        subprocess.Popen(["open", "-R", str(p)])
    else:
        open_path(p.parent if p.suffix else p)


def launch_command(extra=()):
    if FROZEN:
        return [sys.executable, *extra]
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    return [str(pyw if pyw.exists() else exe), str(APP_DIR / "ytdl.py"), *extra]


def restart():
    flags = getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(launch_command(["--restart"]), creationflags=flags, close_fds=True)


def shutdown_pc():
    """Turn the PC off (a few seconds later, so the app can close first)."""
    subprocess.Popen(["shutdown", "/s", "/t", "5"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def keep_awake(on):
    """Stop Windows from going to sleep while downloads run or are scheduled."""
    if os.name == "nt":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)


def clipboard_number():
    """Changes whenever the clipboard does (cheaper than reading it). None if unknown."""
    return ctypes.windll.user32.GetClipboardSequenceNumber() if os.name == "nt" else None


def _file_list(paths):
    """Windows' DROPFILES: a 20-byte header (names start at 20, wide text), then the names."""
    names = "".join(os.path.abspath(p) + "\0" for p in paths) + "\0"
    return struct.pack("<IiiII", 20, 0, 0, 0, 1) + names.encode("utf-16-le")


def copy_files(paths, hwnd):
    """Copy the files themselves, like Ctrl+C in Explorer: they paste into chats, emails and folders."""
    from ctypes import c_size_t, c_uint, c_void_p
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    kernel.GlobalAlloc.restype = kernel.GlobalLock.restype = user.SetClipboardData.restype = c_void_p
    kernel.GlobalAlloc.argtypes = [c_uint, c_size_t]
    kernel.GlobalLock.argtypes = kernel.GlobalUnlock.argtypes = kernel.GlobalFree.argtypes = [c_void_p]
    user.OpenClipboard.argtypes, user.SetClipboardData.argtypes = [c_void_p], [c_uint, c_void_p]
    data = _file_list(paths)
    for _ in range(10):  # another program may be using the clipboard for a moment
        if user.OpenClipboard(hwnd):
            break
        time.sleep(0.03)
    else:
        raise OSError("another program is using the clipboard, try again")
    try:
        mem = kernel.GlobalAlloc(2, len(data))  # movable, as the clipboard wants it
        ctypes.memmove(kernel.GlobalLock(mem), data, len(data))
        kernel.GlobalUnlock(mem)
        user.EmptyClipboard()
        if not user.SetClipboardData(15, mem):  # 15 = a list of files; Windows owns the memory from here
            kernel.GlobalFree(mem)
            raise OSError("Windows refused it")
    finally:
        user.CloseClipboard()


class TaskbarProgress:
    """The progress bar on the app's taskbar button (Windows' ITaskbarList3)."""

    def __init__(self, hwnd):
        self.hwnd, self.obj, self.last = ctypes.c_void_p(hwnd), None, None
        try:
            guid = lambda text: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)
            obj = ctypes.c_void_p()
            ctypes.windll.ole32.CoInitialize(None)
            if ctypes.windll.ole32.CoCreateInstance(
                    guid("56FDF344-FD6D-11D0-958A-006097C9A090"), None, 1,
                    guid("EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF"), ctypes.byref(obj)) == 0:
                self.obj = obj
                self._call(3)  # HrInit
        except (AttributeError, OSError):
            pass  # not Windows

    def _call(self, index, *args):
        table = ctypes.cast(self.obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *(type(a) for a in args))(table[index])(self.obj, *args)

    def set(self, fraction):
        """0.0-1.0, or None to hide the bar."""
        value = None if fraction is None else int(fraction * 100)
        if self.obj is None or value == self.last:
            return
        self.last = value
        if value is None:
            self._call(10, self.hwnd, ctypes.c_int(0))  # SetProgressState: none
        else:
            self._call(9, self.hwnd, ctypes.c_ulonglong(value), ctypes.c_ulonglong(100))  # SetProgressValue


# ---------- start with Windows ----------
def autostart_supported():
    return os.name == "nt"


def autostart_enabled():
    if not autostart_supported():
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            cmd = " ".join(f'"{c}"' for c in launch_command(["--tray"]))
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except OSError:
                pass
