"""Run Flycast on a Win32 desktop of its own, which the user never sees.

The interactive window station (WinSta0) can hold more than one desktop. Only one,
the input desktop, is ever shown. A process started with STARTUPINFO.lpDesktop =
"WinSta0\\mvc2-autotest" opens its windows on that desktop instead of the user's, so
nothing of Flycast ever appears or flashes on the user's screen or takes the focus.
There's no window to park.

Window messages don't cross desktops, and a thread can only find and post to the
windows of its own desktop. So everything that touches Flycast's windows (finding
them, the key taps, window pictures) runs on one worker thread here that has joined
that desktop (SetThreadDesktop): on_desktop(fn, ...).

subprocess can't set lpDesktop, so launch() calls CreateProcessW itself. It returns
an object with the parts of Popen that flycast.Sandbox uses: pid, poll(), returncode,
kill(), wait().
"""
import ctypes
import os
import queue
import subprocess
import threading
from ctypes import wintypes

NAME = 'mvc2-autotest'
GENERIC_ALL = 0x10000000
INFINITE = 0xFFFFFFFF
WAIT_TIMEOUT = 0x102
STILL_ACTIVE = 259
CREATE_UNICODE_ENVIRONMENT = 0x400
CREATE_NEW_PROCESS_GROUP = 0x200

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
user32.CreateDesktopW.restype = wintypes.HANDLE
user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD,
                                  wintypes.DWORD, ctypes.c_void_p]
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
user32.EnumDesktopWindows.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.LPARAM]


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('lpReserved', wintypes.LPWSTR), ('lpDesktop', wintypes.LPWSTR),
                ('lpTitle', wintypes.LPWSTR), ('dwX', wintypes.DWORD), ('dwY', wintypes.DWORD),
                ('dwXSize', wintypes.DWORD), ('dwYSize', wintypes.DWORD), ('dwXCountChars', wintypes.DWORD),
                ('dwYCountChars', wintypes.DWORD), ('dwFillAttribute', wintypes.DWORD),
                ('dwFlags', wintypes.DWORD), ('wShowWindow', wintypes.WORD), ('cbReserved2', wintypes.WORD),
                ('lpReserved2', ctypes.c_void_p), ('hStdInput', wintypes.HANDLE),
                ('hStdOutput', wintypes.HANDLE), ('hStdError', wintypes.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wintypes.HANDLE), ('hThread', wintypes.HANDLE),
                ('dwProcessId', wintypes.DWORD), ('dwThreadId', wintypes.DWORD)]


_lock = threading.Lock()
_desk = None          # the desktop's handle, kept open for the whole run
_jobs: queue.Queue | None = None


def _worker(ready: threading.Event, err: list):
    if not user32.SetThreadDesktop(_desk):
        err.append(ctypes.get_last_error())
    ready.set()
    while True:
        fn, args, box, done = _jobs.get()
        try:
            box.append((True, fn(*args)))
        except BaseException as e:      # handed back to the caller
            box.append((False, e))
        done.set()


def desktop():
    """Create (or open) the hidden desktop and start the worker thread, once a process."""
    global _desk, _jobs
    with _lock:
        if _desk is None:
            h = user32.CreateDesktopW(NAME, None, None, 0, GENERIC_ALL, None)
            if not h:
                raise OSError(f'CreateDesktop failed ({ctypes.get_last_error()})')
            _desk, _jobs = h, queue.Queue()
            ready, err = threading.Event(), []
            threading.Thread(target=_worker, args=(ready, err), daemon=True, name='hidden-desktop').start()
            ready.wait()
            if err:
                raise OSError(f'SetThreadDesktop failed ({err[0]})')
    return _desk


def on_desktop(fn, *args):
    """Run fn(*args) on the thread that has joined the hidden desktop; return its result."""
    desktop()
    if threading.current_thread().name == 'hidden-desktop':   # already there (a nested call)
        return fn(*args)
    box, done = [], threading.Event()
    _jobs.put((fn, args, box, done))
    done.wait()
    ok, val = box[0]
    if not ok:
        raise val
    return val


def windows(pid: int) -> list[int]:
    """The visible top-level windows of a process on the hidden desktop."""
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user32.EnumDesktopWindows(desktop(), cb, 0)
    # On a desktop of its own the process also shows Windows' input indicator
    # windows ("UAC_InputIndicatorOverlayWnd", "UAC Input Indicator"): the game's
    # window is SDL's (class SDL_app), put it first so keys and pictures go to it.
    def is_sdl(w):
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(w, cls, 64)
        return cls.value == 'SDL_app'
    sdl = [w for w in found if is_sdl(w)]
    return sdl or found


class Proc:
    """What flycast.Sandbox needs of subprocess.Popen, for a process made by launch()."""

    def __init__(self, pi: PROCESS_INFORMATION):
        self._h = pi.hProcess
        self.pid = pi.dwProcessId
        self.returncode = None
        kernel32.CloseHandle(pi.hThread)

    def poll(self):
        if self.returncode is None:
            code = wintypes.DWORD()
            kernel32.GetExitCodeProcess(self._h, ctypes.byref(code))
            if code.value != STILL_ACTIVE or kernel32.WaitForSingleObject(self._h, 0) == 0:
                self.returncode = code.value
        return self.returncode

    def wait(self, timeout=None):
        ms = INFINITE if timeout is None else int(timeout * 1000)
        if kernel32.WaitForSingleObject(self._h, ms) == WAIT_TIMEOUT:
            raise subprocess.TimeoutExpired('flycast', timeout)
        return self.poll()

    def kill(self):
        if self.poll() is None:
            kernel32.TerminateProcess(self._h, 1)

    def __del__(self):
        if getattr(self, '_h', None):
            kernel32.CloseHandle(self._h)
            self._h = None


def launch(args: list[str], cwd, env: dict) -> Proc:
    """Start a program on the hidden desktop (stdout and stderr go nowhere: it inherits no handles)."""
    desktop()
    si = STARTUPINFOW()
    si.cb = ctypes.sizeof(STARTUPINFOW)
    si.lpDesktop = f'WinSta0\\{NAME}'
    pi = PROCESS_INFORMATION()
    cmd = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(a) for a in args]))
    block = ''.join(f'{k}={v}\0' for k, v in sorted(env.items())) + '\0'
    envbuf = ctypes.create_unicode_buffer(block, len(block))
    ok = kernel32.CreateProcessW(None, cmd, None, None, False,
                                 CREATE_UNICODE_ENVIRONMENT | CREATE_NEW_PROCESS_GROUP,
                                 envbuf, str(cwd), ctypes.byref(si), ctypes.byref(pi))
    if not ok:
        raise OSError(f'CreateProcess failed ({ctypes.get_last_error()})')
    return Proc(pi)


if __name__ == '__main__':     # a quick look: what's on the hidden desktop
    import sys
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else os.getpid()
    print(windows(pid))
