"""Flycast for tools/autotest: a sandboxed copy, launched with a session script.

The tests never touch your own Flycast set-up. The first run copies flycast.exe
into build/autotest/flycast/ (git ignores build/) with an emu.cfg of its own:
its own VMU, save-state and screenshot folders, Lua on, sound muted (Sandbox.volume, for the
sound of a clip), no Discord, no boxart.
Your VMU save for the game is copied in once, so the options and unlocks match
yours; the game's writes go to the copy.

Each session is one Flycast process: it boots the built disc, the Lua runner
(runner.lua, with the session's PLAN in front of it) plays the tests and writes
results.txt, and this module kills the process once the runner says DONE (or the
session runs out of time). Input goes in through Flycast's Lua API, not the OS,
so the mouse and keyboard stay yours; only the window appears.
"""
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNER = HERE / 'runner.lua'

CFG = """[config]
Dreamcast.ContentPath =
Dreamcast.VMUPath = {vmu}
Dreamcast.SavestatePath = {states}
Dreamcast.SavePath = {saves}
Dreamcast.AutoLoadState = no
Dreamcast.AutoSaveState = no
Dreamcast.Region = 1
Dreamcast.Language = 1
Dreamcast.Cable = 3
Dreamcast.Broadcast = 0
PerGameVmu = yes
ForceFreePlay = yes
FastGDRomLoad = yes
Dynarec.Enabled = yes
UseReios = no
LuaFileName = session.lua
DiscordPresence = no
UploadCrashLogs = no
FetchBoxart = no
BoxartDisplayMode = no
aica.Volume = {volume}
rend.vsync = {vsync}
rend.ShowFPS = no
ta.skip = {skip}
rend.Resolution = {height}

[audio]
backend = auto

[input]
device1 = 0
device1.1 = 1
device1.2 = 10
device2 = 0
device2.1 = 10
device2.2 = 10
device3 = 10
device3.1 = 10
device3.2 = 10
device4 = 10
device4.1 = 10
device4.2 = 10
maple_sdl_keyboard = 3
maple_sdl_mouse = 3
maple_sdl_joystick_0 = 3
maple_sdl_joystick_1 = 3
maple_sdl_joystick_2 = 3

[window]
fullscreen = no
maximized = no
width = 640
height = 480
"""
# Real keyboards, mice and pads go to port D, which has nothing plugged in, so
# nothing you touch reaches the game while a test plays (Lua drives ports A and B).

# The sandbox's keyboard map: Flycast hotkeys that Lua can't reach, which run() sends
# to the window itself: Tab, fast-forward (a toggle, while the game boots); F5 and
# F8, save and load a state kept in memory (the fight's start); F6 and F7, save and
# load the state slot on disk (a test's checkpoint); F9, pause (held while a
# screenshot is taken); F10, Flycast's own screenshot (capture()). The runner asks for them with REQ lines: a save from
# inside the Lua callback deadlocks Flycast.
KEYBOARD_MAP = """[digital]
bind0 = 43:btn_fforward
bind1 = 62:btn_quick_save_ram
bind2 = 65:btn_jump_state_ram
bind3 = 63:btn_quick_save
bind4 = 64:btn_jump_state
bind5 = 66:btn_pause
bind6 = 67:btn_screenshot

[emulator]
mapping_name = autotest
version = 3
"""
WM_KEYDOWN, WM_KEYUP, VK_TAB, SC_TAB = 0x0100, 0x0101, 0x09, 0x0F
KEYS = {'save': (0x74, 0x3F), 'load': (0x77, 0x42),       # F5, F8: (virtual key, scan code)
        'cpsave': (0x75, 0x40), 'cpload': (0x76, 0x41),   # F6, F7
        'pause': (0x78, 0x43)}                            # F9


def _windows(pid: int) -> list[int]:
    """The visible top-level windows of a process (Windows only)."""
    if HIDE == 'desktop':
        import hidden_desktop
        return hidden_desktop.windows(pid)
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user32.EnumWindows(cb, 0)
    return found


def ctypes_alive(hwnd: int) -> bool:
    import ctypes
    return bool(ctypes.windll.user32.IsWindow(hwnd))


def _foreground_pid() -> int:
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value


# Where Flycast's window goes (AUTOTEST_WINDOW):
#   desktop (the default): on a Win32 desktop of its own (tools/autotest/
#     hidden_desktop.py), which the user never sees: it never appears, flashes or
#     takes the focus. It renders, takes keys and gives pictures as on screen,
#     with the same timings as on the user's desktop.
#   show: on the user's screen, behind the other windows (to watch or debug).
#   off: the user's desktop, parked in the bottom-right corner after it opens
#     (it shows at mid-screen for a moment first). min: the same, kept minimized.
HIDE = os.environ.get('AUTOTEST_WINDOW', 'desktop')


def _desk(fn):
    """With AUTOTEST_WINDOW=desktop, run fn on the thread that has joined the hidden
    desktop (window messages and pictures don't cross desktops: hidden_desktop.py)."""
    def run(*a):
        if HIDE == 'desktop':
            import hidden_desktop
            return hidden_desktop.on_desktop(fn, *a)
        return fn(*a)
    run.__name__, run.__doc__ = fn.__name__, fn.__doc__
    return run


def _no_focus(hwnd: int):
    """Make a window one that can't take the focus (WS_EX_NOACTIVATE: Flycast calls
    SetForegroundWindow a few seconds after it starts, and Windows lets it once the
    user has been idle a while) and put it behind the others. Hotkeys still reach it
    through its message queue (_tap)."""
    if HIDE == 'desktop':                  # on a desktop the user never sees: nothing to do
        return
    import ctypes
    user32 = ctypes.windll.user32
    GWL_EXSTYLE, WS_EX_NOACTIVATE = -20, 0x08000000
    st = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    if not st & WS_EX_NOACTIVATE:
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, st | WS_EX_NOACTIVATE)
        HWND_BOTTOM, SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 1, 0x1, 0x2, 0x10
        if HIDE in ('off', 'min'):
            _off_screen(hwnd, 4 if HIDE == 'off' else 7)
        else:
            user32.SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)


def _off_screen(hwnd: int, show: int):
    """Set where the window goes when restored to (all but) off the screen, and show it with
    `show` (4 restored there, without activating; 7 minimized)."""
    import ctypes
    from ctypes import wintypes

    class WINDOWPLACEMENT(ctypes.Structure):
        _fields_ = [('length', wintypes.UINT), ('flags', wintypes.UINT), ('showCmd', wintypes.UINT),
                    ('ptMinPosition', wintypes.POINT), ('ptMaxPosition', wintypes.POINT),
                    ('rcNormalPosition', wintypes.RECT)]
    user32 = ctypes.windll.user32
    wp = WINDOWPLACEMENT()
    wp.length = ctypes.sizeof(WINDOWPLACEMENT)
    user32.GetWindowPlacement(hwnd, ctypes.byref(wp))
    r = wp.rcNormalPosition
    w, h = r.right - r.left, r.bottom - r.top
    # Fully off the screen Windows stops drawing it for real (the pictures come out
    # blurred): leave its top-left pixel on screen, in the bottom-right corner, behind
    # every other window.
    x, y = user32.GetSystemMetrics(0) - 1, user32.GetSystemMetrics(1) - 1
    wp.rcNormalPosition = wintypes.RECT(x, y, x + w, y + h)
    wp.showCmd = show
    user32.SetWindowPlacement(hwnd, ctypes.byref(wp))
    HWND_BOTTOM, SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 1, 0x1, 0x2, 0x10
    user32.SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)


@_desk
def _tap(hwnd: int, vk=VK_TAB, sc=SC_TAB):
    """Press and let go of a key in a window, through its message queue (not the OS
    input: the keyboard, the mouse and the focus stay the user's)."""
    import ctypes
    user32 = ctypes.windll.user32
    user32.PostMessageW(hwnd, WM_KEYDOWN, vk, 1 | (sc << 16))
    time.sleep(0.05)
    user32.PostMessageW(hwnd, WM_KEYUP, vk, 1 | (sc << 16) | (1 << 30) | (1 << 31))


def _tap_tab(hwnd: int):
    _tap(hwnd)


@_desk
def _capture(hwnd: int, path: Path) -> bool:
    """Save the window's picture (its client area) as a PNG. PrintWindow with
    PW_RENDERFULLCONTENT asks the window to draw itself, so other windows on top
    don't get in the picture."""
    import ctypes
    from ctypes import wintypes
    from PIL import Image
    user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
    if user32.IsIconic(hwnd):                  # minimized: no picture; restore it off screen
        _off_screen(hwnd, 4)
        time.sleep(0.15)
        try:
            return _capture(hwnd, path)
        finally:
            user32.ShowWindow(hwnd, 7)
    # real pixels, not the scaled size Windows reports to programs that aren't DPI-aware
    user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    old_ctx = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))   # PER_MONITOR_AWARE_V2
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    w, h = rc.right - rc.left, rc.bottom - rc.top
    if w <= 0 or h <= 0:
        return False
    hdc = user32.GetDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    old = gdi32.SelectObject(mem, bmp)
    try:
        ok = user32.PrintWindow(hwnd, mem, 1 | 2)          # PW_CLIENTONLY | PW_RENDERFULLCONTENT

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG), ('biHeight', wintypes.LONG),
                        ('biPlanes', wintypes.WORD), ('biBitCount', wintypes.WORD),
                        ('biCompression', wintypes.DWORD), ('biSizeImage', wintypes.DWORD),
                        ('biXPelsPerMeter', wintypes.LONG), ('biYPelsPerMeter', wintypes.LONG),
                        ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD)]
        bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
        if not ok:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        im = Image.frombuffer('RGB', (w, h), buf, 'raw', 'BGRX', 0, 1)
        im.save(path, quality=90) if path.suffix == '.jpg' else im.save(path)
        return True
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, hdc)
        if old_ctx:
            user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(old_ctx))


# --- Pictures that survive a locked PC -------------------------------------------
# Flycast's own screenshot (btn_screenshot, F10 in the sandbox's map) reads the
# emulator's last rendered frame without the overlay or the fast-forward mark, and
# needs no desktop: it doesn't depend on where the window is, or on the screen being
# unlocked. Flycast saves it in the Screenshots folder of the Windows profile it runs
# in, as 'Flycast-<date> <time>.png', to the second. So each sandbox runs with a
# profile folder of its own (USERPROFILE, <sandbox>/home): its pictures are the only
# ones there, and any number of Flycasts film side by side. AUTOTEST_CAPTURE=window
# uses the window's picture instead (PrintWindow, which needs the desktop).
CAPTURE = os.environ.get('AUTOTEST_CAPTURE', 'frame')
F10 = (0x79, 0x44)


def _screenshots_dir() -> Path | None:
    """The Screenshots folder Windows gives this process (where a Flycast it starts would save)."""
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [('a', wintypes.DWORD), ('b', wintypes.WORD), ('c', wintypes.WORD), ('d', ctypes.c_ubyte * 8)]
    fid = GUID(0xB7BEDE81, 0xDF94, 0x4682, (ctypes.c_ubyte * 8)(0xA7, 0xD8, 0x57, 0xA5, 0x26, 0x20, 0xB8, 0x6F))
    p = ctypes.c_wchar_p()
    try:
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(p)) == 0:
            out = Path(p.value)
            ctypes.windll.ole32.CoTaskMemFree(p)
            return out
    except (AttributeError, OSError):
        pass
    return None


def private_shots(home: Path) -> Path:
    """Make `home` a profile folder with a Screenshots folder of its own, and check that Windows
    gives that one to a program run with it (it doesn't if the user has moved Pictures by hand)."""
    shots = home / 'Pictures' / 'Screenshots'
    shots.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, '-c', 'import flycast; print(flycast._screenshots_dir())'], cwd=HERE,
                       env=dict(os.environ, USERPROFILE=str(home)), capture_output=True, text=True)
    got = r.stdout.strip()
    if os.path.normcase(got) != os.path.normcase(str(shots)):
        raise SystemExit(f'Flycast would save its pictures in {got or "an unknown folder"}, not in the sandbox\'s '
                         f'own {shots}. Set AUTOTEST_CAPTURE=window to film the windows instead.')
    return shots


FB_WAIT = float(os.environ.get('AUTOTEST_FB_WAIT', '0.6'))
FB_WAIT_ROW = .25           # the same, once several in a row were late: the next will be too
FB_LATE = float(os.environ.get('AUTOTEST_FB_LATE', '30'))   # how long a late picture is waited for
FB_NEWEST = os.environ.get('AUTOTEST_FB_NEWEST', '1') != '0'


def _fb_new(folder: Path, before: dict) -> list:
    """The Flycast pictures new since `before`, newest first. The newest is this tap's: an
    older new one is the late picture of a tap that gave up waiting, and taking it would
    leave every picture after it one behind."""
    out = []
    for f in folder.glob('Flycast-*.png'):
        try:
            m = f.stat().st_mtime_ns
        except OSError:
            continue
        if before.get(f.name) != m:
            out.append((m, f))
    if FB_NEWEST:
        out.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in out]


def _unlink(f: Path, wait: float = 3.0) -> bool:
    """Delete f if it exists. A file another process still holds (WinError 32: a
    Flycast that hasn't let go yet, a virus scanner) is retried for `wait` seconds,
    then left in place with a warning, so one held file can't abort a batch."""
    end = time.time() + wait
    while True:
        try:
            f.unlink(missing_ok=True)
            return True
        except OSError as e:
            if time.time() >= end:
                print(f'  warning: could not delete {f.name} ({e.strerror or e}); left in place', flush=True)
                return False
            time.sleep(0.1)


def _folder(root: Path) -> Path:
    """Where this sandbox's Flycast lives: root/flycast, or root/flycast2 and on when a Flycast
    that won't close still holds that one's files. A run there would read that one's old results."""
    for n in range(1, 10):
        d = root / ('flycast' if n == 1 else f'flycast{n}')
        try:
            for f in ('results.txt', 'go.txt', 'ack.txt'):
                (d / f).unlink(missing_ok=True)
            return d
        except OSError:
            continue
    raise RuntimeError(f'every Flycast folder in {root} is held by a Flycast that has not closed')


_job, _job_lock = None, threading.Lock()


def _close_with_us(pid: int):
    """Have Windows close this program (a Flycast, its sound recorder) when our process ends, however it ends: a run that is
    killed must not leave its Flycast behind, holding the sandbox's files."""
    global _job
    if os.name != 'nt':
        return
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = k.OpenProcess.restype = ctypes.c_void_p
    k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    with _job_lock:
        if _job is None:
            _job = k.CreateJobObjectW(None, None)
            info = (ctypes.c_byte * 144)()                     # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 64 bit
            ctypes.c_uint32.from_buffer(info, 16).value = 0x2000        # LimitFlags: KILL_ON_JOB_CLOSE
            k.SetInformationJobObject(_job, 9, info, 144)
    h = k.OpenProcess(0x0101, False, pid)                      # PROCESS_SET_QUOTA | PROCESS_TERMINATE
    if h:
        k.AssignProcessToJobObject(_job, h)
        k.CloseHandle(h)


SAVERS = 3                  # pictures saved at a time, for all of a run's Flycasts
SETTLE, SETTLE_LATE = .005, .04   # seconds a frame stays held after its picture, and around a late one
SAVE_AHEAD = 24             # taken pictures one Flycast may have waiting to be saved
_pool, _pool_lock = None, threading.Lock()


def _savers() -> ThreadPoolExecutor:
    global _pool
    with _pool_lock:
        _pool = _pool or ThreadPoolExecutor(SAVERS, thread_name_prefix='picture')
        return _pool


def _fb_save(f: Path, path: Path) -> bool:
    from PIL import Image
    try:
        im = Image.open(f)
        im.load()                              # whole (a half-written PNG raises)
    except Exception:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == '.png':
        im.close()
        shutil.move(str(f), str(path))
    else:
        im.convert('RGB').save(path, quality=90)
        im.close()
        _unlink(f)
    return True


def _whole(f: Path) -> bool:
    """The PNG is written to its end (its last chunk is there)."""
    try:
        with open(f, 'rb') as h:
            h.seek(-12, os.SEEK_END)
            return h.read(12)[4:8] == b'IEND'
    except OSError:                            # not there, still held, or under 12 bytes
        return False


def _fb_take(f: Path, path: Path) -> Path | None:
    """Move Flycast's finished picture out of its folder, beside where it goes. None: not finished."""
    if not _whole(f):
        return None
    raw = path.with_name(path.stem + '.raw.png')
    try:
        raw.parent.mkdir(parents=True, exist_ok=True)
        os.replace(f, raw)
        return raw
    except OSError:                            # Flycast has not let go of it yet
        return None


def _fb_capture(hwnd: int, path: Path, folder: Path, hold: float = FB_WAIT):
    """Flycast's own screenshot of the frame the emulator is held on, moved beside path as it is
    (_fb_save turns it into path later, with the game running on).
    Returns (the file, None), or (None, finish) when none came in hold seconds. On some
    frames Flycast's window thread is itself waiting for the held frame's picture
    (the window capture then blocks too), and the screenshot is saved as soon as the
    frame is let go: it is that frame's picture. The caller lets the frame go, then
    calls finish(), which waits for that file and returns it."""
    before = {f.name: f.stat().st_mtime_ns for f in folder.glob('Flycast-*.png')}
    _tap(hwnd, *F10)

    def wait(seconds, pause):
        end = time.time() + seconds
        while time.time() < end:
            time.sleep(pause)
            got = _fb_new(folder, before)
            raw = got and _fb_take(got[0], path)
            if raw:
                return raw
        return None
    raw = wait(hold, .003)
    return (raw, None) if raw else (None, lambda: wait(FB_LATE, .005))


def workstation_locked() -> bool:
    """Is the PC locked (the secure desktop in front, not the user's)?"""
    import ctypes
    user32 = ctypes.windll.user32
    user32.OpenInputDesktop.restype = ctypes.c_void_p
    h = user32.OpenInputDesktop(0, False, 0x0100)        # DESKTOP_SWITCHDESKTOP
    if not h:
        return True                                      # no access: the Winlogon desktop
    try:
        name = ctypes.create_unicode_buffer(256)
        n = ctypes.c_ulong()
        user32.GetUserObjectInformationW(ctypes.c_void_p(h), 2, name, ctypes.sizeof(name), ctypes.byref(n))
        return name.value.lower() != 'default'
    finally:
        user32.CloseDesktop(ctypes.c_void_p(h))


def frame_quality(path: Path, window=False) -> str | None:
    """None if the picture looks like a game frame; else why not: black, one flat
    colour, or (a window's picture only) smeared, the blur of a window that wasn't
    drawn at its size. Flycast's own screenshots come from its renderer and can't be
    smeared, and a game frame's edges vary (a super's dark flash): not tested there.
    Game frames on the test stage measure 24-29 (Pillow FIND_EDGES mean at 320x240);
    one drawn at a quarter of its size and stretched back, 13."""
    from PIL import Image, ImageFilter, ImageStat
    try:
        im = Image.open(path).convert('L').resize((320, 240))
    except Exception as e:
        return f'unreadable ({e})'
    st = ImageStat.Stat(im)
    if st.mean[0] < 6 and st.stddev[0] < 6:
        return 'black'
    if st.stddev[0] < 3:
        return 'flat'
    edges = ImageStat.Stat(im.filter(ImageFilter.FIND_EDGES)).mean[0]
    if window and edges < SHARP_MIN:
        return f'smeared (edge energy {edges:.1f})'
    return None


SHARP_MIN = float(os.environ.get('AUTOTEST_SHARP_MIN', '15'))


def capture(hwnd: int, path: Path, folder: Path | None, hold: float = FB_WAIT) -> tuple[dict, object]:
    """One picture of the held frame: Flycast's own (folder: where this one saves them), or the
    window's (AUTOTEST_CAPTURE=window). Returns what happened, for the session's capture log, and
    what is left to do once the frame is let go (None: nothing): it finishes the record."""
    rec = {'path': f'{path.parent.name}/{path.name}', 'how': None, 'locked': workstation_locked(), 'bad': None}
    t0 = time.time()
    held = lambda: round((time.time() - t0) * 1000)                         # noqa: E731
    if CAPTURE != 'frame':
        rec['how'] = 'window' if _capture(hwnd, path) else None
        rec['bad'] = frame_quality(path, True) if rec['how'] else 'not taken'
        rec['ms'] = held()
        return rec, None
    raw, finish = _fb_capture(hwnd, path, folder, hold)
    rec['ms'] = held()

    def save():
        got, how = (raw, 'frame') if raw else (finish(), 'frame after release')
        if not raw:
            rec['ms'] = held()
        rec['how'] = how if got and _fb_save(got, path) else None
        rec['bad'] = frame_quality(path) if rec['how'] else 'not taken'
        return rec
    # a late picture must be in before the next one is asked for: it can't wait its turn
    save.late = not raw
    return rec, save


class Sandbox:
    def __init__(self, root: Path, source_exe: Path, vsync=True, fast_boot=True):
        self.root = root
        self.dir = _folder(root)
        self.exe = self.dir / 'flycast.exe'
        self.source = source_exe
        self.vsync = vsync
        self.fast_boot = fast_boot and os.name == 'nt'   # fast-forward until the round is live
        self.turbo = self.fast_boot          # and keep it on for the tests (--realtime: off)
        self.proc: subprocess.Popen | None = None
        self.linger_s = 0                    # seconds to leave the window up after DONE
        self.stall_s = 150                   # boot is ~20 s; a test writes lines all along
        self.shots = root / 'shots'          # screenshots asked for by the tests (s.shot)
        self.boot_cache_in: Path | None = None    # a cached fight-start state to load instead of booting
        self.boot_cache_out: Path | None = None   # where to keep this boot's fight-start state
        self.video = False                   # --video: every test frame captured (frames/)
        self.frames = root / 'frames'
        self.skip = int(os.environ.get('AUTOTEST_SKIP', '8'))   # frames not drawn per one drawn, in turbo
        self.height = 480                    # the pictures' height (480 is the game's own; 960 twice that)
        self.volume = 0                      # 0-100: a sandbox is muted unless its sound is recorded
        self.recorder = None                 # sound.Recorder: records this Flycast's sound, the tests wait for it
        self.home = self.dir / 'home'        # its Windows profile folder: Flycast's screenshots land in it
        self.fb_dir: Path | None = None
        self._saving: deque = deque()        # pictures being saved in the background (_keep)
        self._log_lock = threading.Lock()
        self._late_row = 0                   # how many pictures in a row came late
        self.timeline: dict = {}             # seconds from launch: window, lua, ready, done; focus
        self.boot_shots: Path | None = None  # set: a picture of the window every 0.1 s until READY

    def prepare(self):
        d = self.dir
        (d / 'data').mkdir(parents=True, exist_ok=True)
        for sub in ('vmu', 'states', 'saves'):
            (d / sub).mkdir(exist_ok=True)
        src_dir = self.source.parent
        if not self.exe.exists() or self.exe.stat().st_size != self.source.stat().st_size \
                or self.exe.stat().st_mtime < self.source.stat().st_mtime:
            shutil.copy2(self.source, self.exe)
        for f in (src_dir / 'data').glob('dc_*.bin'):       # BIOS / flash / nvmem, if any
            if f.name != 'dc_nvmem.bin' or not (d / 'data' / f.name).exists():
                shutil.copy2(f, d / 'data' / f.name)
        for f in src_dir.glob('*vmu_save_A1.bin'):          # the game's save: options, unlocks
            dst = d / 'vmu' / f.name
            if not dst.exists():
                shutil.copy2(f, dst)
        if os.name == 'nt' and CAPTURE == 'frame':
            if self.fb_dir is None:
                self.fb_dir = private_shots(self.home)
            for f in self.fb_dir.glob('Flycast-*.png'):     # late pictures of an earlier session
                _unlink(f)
        (d / 'mappings').mkdir(exist_ok=True)
        (d / 'mappings' / 'SDL_Keyboard.cfg').write_text(KEYBOARD_MAP)
        (d / 'emu.cfg').write_text(CFG.format(vmu=d / 'vmu', states=d / 'states',
                                              saves=d / 'saves',
                                              vsync='yes' if self.vsync else 'no',
                                              skip=self.skip if self.fast_boot else 0,
                                              height=self.height, volume=self.volume))

    def write_session(self, plan_lua: str):
        (self.dir / 'session.lua').write_text(plan_lua + '\n' + RUNNER.read_text(),
                                              encoding='utf-8')

    def results_path(self) -> Path:
        return self.dir / 'results.txt'

    def run(self, disc: Path, timeout_s: float, on_line=None) -> list[str]:
        """Boot `disc`, wait for the runner's DONE (or the timeout), stop Flycast."""
        res = self.results_path()
        go = self.dir / 'go.txt'
        ack = self.dir / 'ack.txt'
        for f in (res, go, ack):
            _unlink(f)
        flags, extra = 0, {}
        env = dict(os.environ, USERPROFILE=str(self.home)) if self.fb_dir else dict(os.environ)
        if os.name == 'nt':
            flags = subprocess.CREATE_NEW_PROCESS_GROUP
            # Open the window without taking the focus (the user keeps typing where they
            # were): SDL's own hint, and the show command Windows gives the first window.
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 7 if HIDE == 'min' else 4   # SW_SHOWMINNOACTIVE, SW_SHOWNOACTIVATE
            extra = {'startupinfo': si,
                     'env': dict(env, SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN='1')}
        states = self.dir / 'states'
        _unlink(self.dir / 'captures.jsonl')   # this session's pictures only
        for f in list(states.glob('*.state')) + list(states.glob('*.state.tmp')):
            _unlink(f)                       # Flycast's disk slot: empty, or the cached boot
        if self.boot_cache_in and self.boot_cache_in.exists():
            shutil.copy2(self.boot_cache_in, states / f'{disc.stem}.state')
        t0 = time.time()
        self.timeline = {}
        tl = self.timeline
        if HIDE == 'desktop':                # its own desktop: never on the user's screen
            import hidden_desktop
            self.proc = hidden_desktop.launch([self.exe, disc], self.dir, env)
        else:
            self.proc = subprocess.Popen([str(self.exe), str(disc)], cwd=self.dir,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                         creationflags=flags, **extra)
        _close_with_us(self.proc.pid)
        if self.recorder:
            self.recorder.start(self.proc.pid)
            _close_with_us(self.recorder.p.pid)
        end = time.time() + timeout_s
        shot_n, checked = 0, 0.0
        scanned = complete = 0               # lines handled; whole lines in the file
        wins_cache: list[int] = []
        seen, grew = 0, time.time()
        lines: list[str] = []
        ffwd = None                          # the window, while fast-forward is on
        tapped, retried = None, False        # (time, vbl) of the Tab, and whether it was sent again
        done_req = 0                         # the last REQ (hotkey request) answered
        try:
            while time.time() < end:
                time.sleep(0.002 if self.video else 0.03)
                if os.name == 'nt' and ('ready' not in tl or time.time() - checked > 0.5):
                    checked = time.time()        # Flycast opens windows as it goes: check them all
                    wins = _windows(self.proc.pid)
                    if wins and 'window' not in tl:
                        tl['window'] = round(time.time() - t0, 2)
                    for w in wins:
                        _no_focus(w)
                    if wins and _foreground_pid() == self.proc.pid:
                        tl['focus'] = True       # it took the focus anyway
                if self.boot_shots and 'window' in tl and 'ready' not in tl:
                    wins = _windows(self.proc.pid)
                    if wins:
                        self.boot_shots.mkdir(parents=True, exist_ok=True)
                        _capture(wins[0], self.boot_shots / f'{shot_n:04d}_{time.time() - t0:05.2f}.png')
                        shot_n += 1
                new, scanned = lines[scanned:complete], max(scanned, complete)   # whole lines not yet seen
                for key, pre in (('lua', ''), ('ready', 'READY'), ('done', 'DONE')):
                    if key not in tl and any(ln.startswith(pre) for ln in new):
                        tl[key] = round(time.time() - t0, 2)
                for ln in new:
                    if ln == 'BOOTCACHE saved' and self.boot_cache_out:
                        self._keep_boot_state(states, t0)
                    if ln.startswith('REQ '):
                        parts = ln.split()
                        n, key = parts[1], parts[2]
                        if int(n) <= done_req:
                            continue
                        if not wins_cache or not ctypes_alive(wins_cache[0]):
                            wins_cache = _windows(self.proc.pid)
                        wins, later = wins_cache, None
                        hold = FB_WAIT if self._late_row < 3 else FB_WAIT_ROW
                        if key == 'shot' and wins and len(parts) > 3:
                            # the runner holds the emulator until the ack: the frame on screen is its
                            later = (*capture(wins[0], self.shots / f'{parts[3]}.png', self.fb_dir, hold), 'shot')
                        elif key == 'frame' and wins and len(parts) > 3:
                            later = (*capture(wins[0], self.frames / f'{parts[3]}.jpg', self.fb_dir, hold), 'frame')
                        elif key in KEYS and wins:
                            _tap(wins[0], *KEYS[key])     # the runner waits on the game, not on this
                        if later:
                            self._settle(late=later[1] is not None and later[1].late)
                        ack.write_text(n)
                        done_req = int(n)
                        if later:                         # the frame is let go: save its picture
                            self._keep(*later)
                if self.fast_boot and not go.exists():
                    beats = [int(ln.split()[1]) for ln in lines if ln.startswith('B ')]
                    vbl = beats[-1] if beats else 0
                    if tapped is None and lines:      # the Lua runner is up
                        wins = _windows(self.proc.pid)
                        if wins:
                            ffwd = wins[0]
                            _tap_tab(ffwd)
                            tapped = (time.time(), vbl)
                    elif tapped and not retried and time.time() - tapped[0] > 3 \
                            and not any(ln.startswith('READY') for ln in lines):
                        # fast-forward with frame skip runs ~300 vblanks a second; at 60
                        # the Tab was lost (sent before the window took keys): send it again
                        retried = True
                        if (vbl - tapped[1]) / (time.time() - tapped[0]) < 100:
                            _tap_tab(ffwd)
                            tapped = (time.time(), vbl)
                if any(ln.startswith('FFWAIT') for ln in lines) and not go.exists() \
                        and (not self.recorder or self.recorder.up()):
                    if ffwd is not None and not self.turbo:
                        _tap_tab(ffwd)           # back to normal speed for the tests
                    go.write_text('go')
                if res.exists():
                    text = res.read_text(encoding='utf-8', errors='replace')
                    lines = text.splitlines()
                    complete = len(lines) if text.endswith('\n') else len(lines) - 1
                    if on_line:
                        for ln in lines[seen:]:
                            on_line(ln)
                    if len(lines) != seen:
                        grew = time.time()
                    seen = len(lines)
                    if lines and lines[-1].strip() == 'DONE':
                        if self.linger_s:
                            time.sleep(self.linger_s)
                        break
                if time.time() - grew > self.stall_s:
                    lines.append('LUAERR no progress for %ds (Flycast stuck, or the Lua '
                                 'script did not load)' % self.stall_s)
                    break
                if self.proc.poll() is not None:
                    lines.append('LUAERR flycast exited (code %s)' % self.proc.returncode)
                    break
            else:
                lines.append('LUAERR session timed out after %ds' % timeout_s)
        finally:
            self.stop()
            if self.recorder:
                self.recorder.stop()
            while self._saving:                            # every picture is a file before run.py reads them
                self._saving.popleft().result()
        if lines and lines[-1].strip() == 'DONE' and 'done' not in tl:
            tl['done'] = round(time.time() - t0, 2)
        if res.exists():                     # anything written after the last poll
            final = res.read_text(encoding='utf-8', errors='replace').splitlines()
            if len(final) > len([ln for ln in lines if not ln.startswith('LUAERR session')]):
                lines = final + [ln for ln in lines if ln.startswith('LUAERR')]
        return lines

    def _settle(self, late: bool):
        """A moment between a picture and the next frame, for Flycast's window thread to get back to
        waiting for a frame."""
        end = time.perf_counter() + (SETTLE_LATE if late or self._late_row else SETTLE)
        self._late_row = self._late_row + 1 if late else 0
        while time.perf_counter() < end:                   # sleep() would round it up to 16 ms
            pass

    def _keep(self, rec: dict, save, kind: str):
        """Save a taken picture as its file and check it, in the background: the game plays on
        meanwhile. run() waits for all of them before it returns."""
        rec['t'] = round(time.time(), 3)
        if save is None or save.late:
            self._log_capture(save() if save else rec, kind)
            return
        while len(self._saving) >= SAVE_AHEAD:             # the PC can't keep up: let it
            self._saving.popleft().result()
        self._saving.append(_savers().submit(lambda: self._log_capture(save(), kind)))

    def _log_capture(self, rec: dict, kind: str):
        """One line a picture in captures.jsonl: how it was taken, whether the PC was
        locked, and whether it looks like a game frame (run.py reports the bad ones).
        ms: how long the game was held for it."""
        rec['kind'] = kind
        with self._log_lock, open(self.dir / 'captures.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec) + '\n')

    def _keep_boot_state(self, states: Path, since: float):
        """Copy the disk slot Flycast just wrote to the boot cache (once it's whole)."""
        end = time.time() + 3
        while time.time() < end:
            got = [f for f in states.glob('*.state') if f.stat().st_mtime >= since - 1]
            if got and not list(states.glob('*.state.tmp')):
                tmp = self.boot_cache_out.with_suffix('.tmp')
                tmp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(got[0], tmp)
                os.replace(tmp, self.boot_cache_out)
                return
            time.sleep(0.05)

    def stop(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            p.kill()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                pass
