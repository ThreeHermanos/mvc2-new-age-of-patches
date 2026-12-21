"""The patcher window: locate your original disc, paste the build command from
the patch notes page, press PATCH!. The patched game goes to build/ beside the
program, exactly as `build` makes it on the command line: the window runs the
same code (mvc2.build_selection reads the pasted command, mvc2.cmd_build builds).

  python tools/mvc2.py window        (the executable opens it when double-clicked)

The last disc and command are kept in build/.patcher.json, the last build's
whole output in build/patcher-log.txt.
Standard library only, like mvc2.py: tkinter, and ctypes on Windows.
"""
import contextlib
import io
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, font as tkfont

import game_files
import mvc2

TITLE = 'MvC2 New Age of Patches'
SITE = 'threehermanos.com/mvc2-new-age-of-patches'
STATE = mvc2.BUILD / '.patcher.json'
LOG = mvc2.BUILD / 'patcher-log.txt'

BG, PANEL, EDGE = '#000010', '#0a0a24', '#2c2c70'
TEXT, DIM, ACCENT = '#e8e8ff', '#8888bb', '#ffcc33'
OK, BAD = '#66ee88', '#ff6666'
GO, GO_HI, OFF = '#1f9d3a', '#2bbf4b', '#2a2a44'
ICON_N = '11 11 19 15 13 11 11'        # an N, 5x7 pixels (rows of 5 bits)
ICON_ROWS = ['#ffff66', '#ffdd44', '#ffbb33', '#ff9922', '#ff7711', '#ee5500', '#cc3300']


def icon_png(n):
    """The program's icon, n x n pixels (n a multiple of 16), as PNG bytes: a pixel
    N over a bar. tools/release.py makes the .exe's icon of it."""
    import struct
    import zlib
    grid = [[BG] * 16 for _ in range(16)]
    for y, h in enumerate(ICON_N.split()):
        for x in range(5):
            if int(h, 16) >> (4 - x) & 1:
                for dx in (0, 1):
                    for dy in (0, 1):
                        grid[1 + y * 2 + dy][3 + x * 2 + dx] = ICON_ROWS[y]
    grid[15] = [GO_HI] * 16
    k = n // 16
    raw = b''.join(b'\0' + b''.join(bytes.fromhex(grid[y // k][x // k][1:]) for x in range(n))
                   for y in range(n))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', n, n, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def short(path, n=64):
    """A path cut in the middle to n characters."""
    s = str(path)
    return s if len(s) <= n else s[:n * 2 // 5] + '...' + s[-(n - n * 2 // 5 - 3):]


class CommandError(Exception):
    pass


PROGRAM = re.compile(r'(python3?|py|&|.*mvc2(-nap)?(\.exe|\.py)?)$', re.I)
FEATURE_TOKEN = re.compile(r'^[A-Za-z0-9_.,=+:\-]+$')   # ':' for an assist type (cable:b)


def command_args(text):
    """The build arguments in a pasted command: everything after "build" in the
    command the site's Copy button gives ("./mvc2-nap build ...", or the Python
    one), or just the feature names on their own. Raises CommandError."""
    text = re.sub(r'[`\\^]\s*\n', ' ', text)          # line continuations
    toks = [t.strip('"\'') for t in text.split()]
    toks = [t for t in toks if t]
    if 'build' in toks:
        i = toks.index('build')
        if not all(PROGRAM.match(t) for t in toks[:i]):
            raise CommandError(f'"{" ".join(toks[:i])}" before "build": paste the command '
                               'exactly as the site\'s Copy button gives it')
        toks = toks[i + 1:]
    elif toks and PROGRAM.match(toks[0]) and toks[0] != '&':
        other = toks[1] if len(toks) > 1 else ''
        raise CommandError('only a build command can be pasted here'
                           + (f' ("{other}" is another command)' if other else ''))
    for t in toks:
        if not FEATURE_TOKEN.match(t):
            raise CommandError(f'"{t}" is not a feature name: copy the command again from the site')
    return toks


def check_command(text, F):
    """A pasted command -> (build arguments, chosen features), read by the same
    code as `build`. Raises CommandError with the reason."""
    args = command_args(text)
    try:
        chosen, _, _ = mvc2.build_selection(args, F, log=lambda *a: None)
    except SystemExit as e:
        raise CommandError(str(e.code).split('\n')[0])
    return args, chosen


def check_disc(path):
    """Use the disc this .cue names; a list of problems (empty: it looks right)."""
    path = Path(path)
    try:
        if path.resolve().parent == mvc2.BUILD.resolve():
            return ['that is the patched copy in build/: choose your original disc']
        mvc2.use_disc(path)
    except game_files.DiscError as e:
        return [str(e)]
    except OSError as e:
        return [f'{path.name}: {e.strerror}']
    return [p.strip() for p in mvc2.disc_problems()]


def space_problem():
    """Not enough room beside the patcher for build/? -> the message, or None."""
    import shutil
    need = sum(mvc2.TRACK_SIZES)
    need -= sum(p.stat().st_size for p in mvc2.out_tracks() if p.exists())
    try:
        free = shutil.disk_usage(mvc2.ROOT).free
    except OSError:
        return None
    if free < need + (50 << 20):
        return (f'not enough free disk space beside the patcher: the patched game needs '
                f'{need / 1e9:.1f} GB, {free / 1e9:.1f} GB is free')
    return None


class LogWriter(io.TextIOBase):
    """stdout/stderr of the build: whole lines to the window's queue and the log file."""

    def __init__(self, q, file):
        self.q, self.file, self.part = q, file, ''

    def write(self, s):
        self.file.write(s)
        self.part += s
        *lines, self.part = self.part.split('\n')
        for line in lines:
            self.q.put(('line', line))
        return len(s)

    def flush(self):
        self.file.flush()


def run_build(args, cue, q):
    """The build, on a worker thread: messages to q ('line', 'phase', 'done', 'error')."""
    try:
        mvc2.BUILD.mkdir(exist_ok=True)
        with open(LOG, 'w', encoding='utf-8') as f:
            w = LogWriter(q, f)
            try:
                with contextlib.redirect_stdout(w), contextlib.redirect_stderr(w):
                    print(f'disc: {cue}')
                    print(f'command: build {" ".join(args)}'.rstrip())
                    mvc2.use_disc(cue)
                    mvc2.cmd_build(args)
            except SystemExit as e:
                if e.code not in (None, 0):
                    f.write(f'\n{e.code}\n')
                    q.put(('error', str(e.code)))
                    return
            except Exception:
                tb = traceback.format_exc()
                f.write(tb)
                q.put(('error', 'something went wrong inside the patcher:\n'
                       + tb.strip().splitlines()[-1]))
                return
        q.put(('done', None))
    except OSError as e:
        q.put(('error', f'can\'t write in {mvc2.BUILD}: {e.strerror}'))


class App:
    COLS = 78                                  # the window's width, in characters

    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.busy = False
        self.args = None
        self.disc_ok = False
        self.F = None
        self.cmd_job = None
        self.state = self.load_state()
        S = self.S = max(1.0, root.winfo_fpixels('1i') / 96)
        mono = next((f for f in ('Consolas', 'DejaVu Sans Mono', 'Menlo', 'Courier New')
                     if f in tkfont.families()), 'TkFixedFont')
        self.f = tkfont.Font(family=mono, size=10)
        self.fb = tkfont.Font(family=mono, size=10, weight='bold')

        root.title(f'{TITLE} - patcher')
        root.configure(bg=BG)
        root.resizable(False, False)
        self.set_icon()
        body = tk.Frame(root, bg=BG, padx=int(18 * S), pady=int(8 * S))
        body.pack(fill='both')

        row = self.step(body, 1, 'Locate your original disc (.cue)')
        self.browse_btn = self.button(row, 'Browse...', self.browse)
        self.browse_btn.pack(side='right')
        self.disc_var = tk.StringVar()
        self.disc_box = tk.Label(body, textvariable=self.disc_var, font=self.f, bg=PANEL, fg=TEXT,
                                 anchor='w', width=self.COLS, padx=8, pady=5, highlightthickness=1,
                                 highlightbackground=EDGE, cursor='hand2')
        self.disc_box.pack(fill='x')
        self.disc_box.bind('<Button-1>', lambda e: self.browse())
        self.disc_msg = self.message(body)

        row = self.step(body, 2, f'Paste the command from {SITE}')
        self.button(row, 'Paste', self.paste).pack(side='right')
        self.cmd = tk.Text(body, height=4, width=self.COLS, wrap='word', font=self.f, bg=PANEL,
                           fg=TEXT, insertbackground=TEXT, selectbackground='#3a3aa0', relief='flat',
                           bd=0, padx=8, pady=6, highlightthickness=1, highlightbackground=EDGE,
                           highlightcolor=ACCENT)
        self.cmd.pack(fill='x')
        self.cmd.insert('1.0', self.state.get('command', ''))
        self.cmd.bind('<<Modified>>', self.on_command_edit)
        self.cmd_msg = self.message(body)

        row = self.step(body, 3, 'Patch')
        self.open_btn = self.button(row, 'Open folder', self.open_folder)
        self.open_btn.pack(side='right')
        self.patch_btn = tk.Button(row, text='PATCH!', command=self.patch, font=self.fb, fg='#ffffff',
                                   activebackground=GO_HI, activeforeground='#ffffff',
                                   disabledforeground='#666688', relief='flat', bd=0, cursor='hand2',
                                   padx=18, pady=2, highlightthickness=0)
        self.patch_btn.pack(side='right', padx=(0, int(8 * S)))
        self.status = self.message(body)
        tk.Frame(body, bg=BG, height=int(6 * S)).pack()

        disc = self.state.get('disc')
        if not (disc and Path(disc).exists()):
            disc = str(mvc2.CUE) if mvc2.CUE.exists() else ''
        self.disc = disc
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.load_features()
        self.validate_disc()
        self.validate_command()
        self.poll()

    # ---- state ----
    def load_state(self):
        try:
            return json.loads(STATE.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}

    def save_state(self):
        try:
            mvc2.BUILD.mkdir(exist_ok=True)
            STATE.write_text(json.dumps(self.state, indent=1), encoding='utf-8')
        except OSError:
            pass

    # ---- the look ----
    def set_icon(self):
        import base64
        self.icons = [tk.PhotoImage(data=base64.b64encode(icon_png(n))) for n in (32, 16)]
        self.root.iconphoto(True, *self.icons)

    def step(self, parent, n, text):
        row = tk.Frame(parent, bg=BG)
        row.pack(fill='x', pady=(int(12 * self.S), int(5 * self.S)))
        tk.Label(row, text=f'{n}', bg=ACCENT, fg=BG, font=self.fb, padx=6).pack(side='left')
        tk.Label(row, text=' ' + text, bg=BG, fg=TEXT, font=self.fb).pack(side='left')
        return row

    def button(self, parent, text, cmd):
        return tk.Button(parent, text=text, command=cmd, font=self.fb, bg='#262670', fg='#ffffff',
                         activebackground='#3a3aa0', activeforeground='#ffffff',
                         disabledforeground='#666688', relief='flat', bd=0, cursor='hand2',
                         padx=10, pady=2, highlightthickness=0)

    def message(self, parent):
        """A line for errors and progress: shown only while it has something to say. An
        error has a Copy button beside it that puts its text on the clipboard."""
        before = parent.pack_slaves()[-1]
        m = tk.Frame(parent, bg=BG)
        m.copy = self.button(m, 'Copy', lambda: self.copy(m))
        m.text = tk.Label(m, font=self.f, bg=BG, anchor='w', justify='left',
                          wraplength=int((self.COLS - 8) * self.f.measure('0')))
        m.text.pack(side='left', fill='x', expand=True)
        m.after_widget = before
        return m

    def say(self, m, text, color=BAD):
        if text:
            m.text.configure(text=text, fg=color)
            if color == BAD:
                m.copy.configure(text='Copy')
                m.copy.pack(side='right', anchor='n', padx=(int(8 * self.S), 0))
            else:
                m.copy.pack_forget()
            if not m.winfo_ismapped():
                m.pack(fill='x', pady=(int(4 * self.S), 0), after=m.after_widget)
        else:
            m.pack_forget()

    def copy(self, m):
        """The message's text to the clipboard."""
        self.root.clipboard_clear()
        self.root.clipboard_append(m.text.cget('text'))
        self.root.update()                     # keep it on the clipboard after the window closes
        m.copy.configure(text='Copied')
        self.root.after(1500, lambda: m.copy.configure(text='Copy'))

    # ---- reading what the player gives ----
    def load_features(self):
        try:
            self.F = mvc2.load_features(files=False)
        except (SystemExit, OSError) as e:
            self.F = None
            self.say(self.status, str(e.code) if isinstance(e, SystemExit) else (
                f'the patches folder is missing beside the patcher ({mvc2.PATCHES}). '
                'Unzip the whole download (right-click the zip, Extract All) and start the '
                'patcher from the unzipped folder.'))

    def browse(self):
        if self.busy:
            return
        start = Path(self.disc).parent if self.disc else mvc2.ROM
        path = filedialog.askopenfilename(
            parent=self.root, title='Locate your original Marvel vs. Capcom 2 disc (.cue)',
            initialdir=str(start) if start.exists() else None,
            filetypes=[('Redump disc (.cue)', '*.cue'), ('All files', '*.*')])
        if path:
            self.disc = str(Path(path))
            self.validate_disc()

    def validate_disc(self):
        self.disc_var.set(short(self.disc, self.COLS - 4) if self.disc else '')
        bad = check_disc(self.disc) if self.disc else []
        self.disc_ok = bool(self.disc) and not bad
        self.say(self.disc_msg, '; '.join(bad))
        if self.disc_ok:
            self.state['disc'] = self.disc
            self.save_state()
        self.update_patch_button()

    def paste(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            text = ''
        self.cmd.delete('1.0', 'end')
        self.cmd.insert('1.0', text.strip())

    def on_command_edit(self, _=None):
        self.cmd.edit_modified(False)
        if self.cmd_job:
            self.root.after_cancel(self.cmd_job)
        self.cmd_job = self.root.after(250, self.validate_command)

    def validate_command(self):
        self.cmd_job = None
        text = self.cmd.get('1.0', 'end').strip()
        self.args = None
        err = ''
        if self.F is not None and text:
            try:
                self.args, _ = check_command(text, self.F)
            except CommandError as e:
                err = str(e)
        self.say(self.cmd_msg, err)
        self.update_patch_button()

    def update_patch_button(self):
        ready = self.args is not None and self.disc_ok and not self.busy
        self.patch_btn.configure(state='normal' if ready else 'disabled', bg=GO if ready else OFF)

    # ---- the build ----
    def patch(self):
        if self.busy or self.args is None or not self.disc_ok:
            return
        room = space_problem()
        if room:
            self.say(self.status, room)
            return
        self.state['command'] = self.cmd.get('1.0', 'end').strip()
        self.save_state()
        self.busy = True
        self.update_patch_button()
        self.browse_btn.configure(state='disabled')
        feats, _, _, _, _, gens = self.F
        chosen = check_command(self.state['command'], self.F)[1]
        self.total = sum(len(feats[f]) for f in chosen) + sum(1 for f in chosen if f in gens)
        self.applied = 0
        self.say(self.status, 'Patching...', TEXT)
        self.started = time.time()
        threading.Thread(target=run_build, args=(list(self.args), self.disc, self.q), daemon=True).start()

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == 'line':
                    self.on_line(val)
                elif kind == 'done':
                    self.finish(True)
                elif kind == 'error':
                    self.finish(False, val)
        except queue.Empty:
            pass
        self.root.after(40, self.poll)

    def on_line(self, line):
        pct = None
        if line.startswith('generated '):
            pct = 15
        elif line.startswith('applied '):
            self.applied += 1
            pct = 15 + 75 * min(1, self.applied / max(1, self.total))
        elif line.startswith('wrote '):
            pct = 95
        if pct is not None:
            self.say(self.status, f'Patching... {pct:.0f}%', TEXT)

    def finish(self, ok, err=None):
        self.busy = False
        self.browse_btn.configure(state='normal')
        if ok:
            self.say(self.status, f'Done in {time.time() - self.started:.0f} s: '
                                  f'build/{game_files.NAME}.cue', OK)
        else:
            self.say(self.status, f'Stopped: {err}' + (f'\n(whole log: {LOG})' if LOG.exists() else ''))
        self.update_patch_button()

    def open_folder(self):
        target = mvc2.BUILD if mvc2.BUILD.exists() else mvc2.ROOT
        if sys.platform == 'win32':
            os.startfile(target)
        else:
            subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(target)])

    def close(self):
        if self.busy:
            self.say(self.status, 'Wait for the patch to finish before closing.')
            return
        self.root.destroy()


def without_console():
    """Double-clicked on Windows, the executable gets a console of its own, which
    is no use beside the window, and Windows Terminal only minimizes it (where
    tools/release.py's --hide-console hides it in the old console). So start the
    window again, in a console with no window (it carries the command "window",
    so it doesn't do this again), and return True: this process ends, and its
    console closes with it. From a terminal (more processes share the console),
    return False and stay."""
    if sys.platform != 'win32' or not game_files.FROZEN:
        return False
    import ctypes
    n = ctypes.windll.kernel32.GetConsoleProcessList((ctypes.c_uint * 8)(), 8)
    if not 0 < n <= 2:                 # 2: the executable's launcher and its Python
        return False
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1')   # a new instance, not a child
    CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP = 0x08000000, 0x200
    subprocess.Popen([sys.executable, 'window'], env=env, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP)
    return True


def main(clicked=False):
    """The window. clicked: the executable started with no command (double-clicked)."""
    if clicked and without_console():
        return
    for name in ('stdout', 'stderr'):            # no console: somewhere to print to
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w'))
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)    # sharp text on scaled displays
        except (AttributeError, OSError):
            pass
    try:
        root = tk.Tk()
    except tk.TclError as e:                     # no display (a Linux terminal over ssh)
        sys.exit(f'the patcher window can\'t open ({e}); use a command instead:\n\n' + mvc2.usage())
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()
