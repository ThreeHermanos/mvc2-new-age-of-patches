"""The Flycast slots every run shares: how many Flycasts run at once on this PC, and whose turn it is.

  python tools/autotest/slots.py            who is running and who is waiting
  python tools/autotest/slots.py --set 4    how many run at once (remembered)

Every checkout of the repo (each worktree, each AI session's own copy) uses one pool,
build/flycast_slots/ in the main checkout. A run takes a slot for each Flycast it starts and gives
it back when that Flycast closes, so a long run and a single clip share the PC. When a slot frees
up it goes to the waiting run that has the fewest Flycasts going, then to the one that has waited
longest. The slots are OS file locks: a run that dies gives its slots back.

    with slots.Slot('kos: struck before rogue'):
        ...                      # start one Flycast, wait for it, close it
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT = 3
POLL_S = 0.4
AT = 1 << 30          # the byte the locks are on: past the file's text, so others can still read it


class FileLock:
    """An OS lock on one byte of a file, held until free() or the process ends."""

    def __init__(self, path: Path, at=AT, shared=False):
        self.path, self.at, self.shared, self.f = path, at, shared, None

    def take(self) -> bool:
        """Take it if nobody has it; never waits."""
        if self.f:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.path, 'r+b' if self.path.exists() else 'a+b')
        if self._lock(f):
            self.f = f
            return True
        f.close()
        return False

    def wait(self, every=0.05, said=None):
        told = False
        while not self.take():
            if said and not told:
                print(said, flush=True)
                told = True
            time.sleep(every)
        return self

    def free(self):
        f, self.f = self.f, None
        if f:
            f.close()                    # closing the file lets go of the lock

    def write(self, info: dict):
        self.f.seek(0)
        self.f.truncate()
        self.f.write(json.dumps(info).encode('utf-8'))
        self.f.flush()

    def _lock(self, f) -> bool:
        if os.name != 'nt':
            import fcntl
            try:
                fcntl.flock(f, (fcntl.LOCK_SH if self.shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
                return True
            except OSError:
                return False
        import ctypes
        import msvcrt
        from ctypes import wintypes

        class OVERLAPPED(ctypes.Structure):
            _fields_ = [('Internal', ctypes.c_void_p), ('InternalHigh', ctypes.c_void_p),
                        ('Offset', wintypes.DWORD), ('OffsetHigh', wintypes.DWORD), ('hEvent', wintypes.HANDLE)]
        ov = OVERLAPPED(None, None, self.at, 0, None)
        FAIL_IMMEDIATELY, EXCLUSIVE = 1, 2
        return bool(ctypes.windll.kernel32.LockFileEx(
            wintypes.HANDLE(msvcrt.get_osfhandle(f.fileno())),
            FAIL_IMMEDIATELY | (0 if self.shared else EXCLUSIVE), 0, 1, 0, ctypes.byref(ov)))

    __enter__ = wait

    def __exit__(self, *exc):
        self.free()


def main_checkout() -> Path:
    """The checkout all the others share a pool with: the main one of this repo's worktrees, or
    the one this copy sits inside (build/autotest/<name>/)."""
    try:
        r = subprocess.run(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], cwd=ROOT,
                           capture_output=True, text=True)
        d = Path(r.stdout.strip())
        if r.returncode == 0 and d.name == '.git':
            return d.parent
    except OSError:
        pass
    p = ROOT
    while p.parent.name == 'autotest' and p.parent.parent.name == 'build':
        p = p.parent.parent.parent
    return p


MAIN = main_checkout()
POOL = MAIN / 'build' / 'flycast_slots'
RUN_ID = os.environ.setdefault('AUTOTEST_RUN_ID', f'{ROOT.as_posix()} {os.getpid()}')   # a run's own child runs share it
_n = itertools.count()
_mine = threading.Lock()      # this process's threads, one at a time at the pool


def count() -> int:
    n = os.environ.get('MVC2_FLYCAST_SLOTS')
    if not n:
        try:
            n = json.loads((POOL / 'settings.json').read_text(encoding='utf-8'))['slots']
        except (OSError, ValueError, KeyError):
            n = DEFAULT
    return max(1, int(n))


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _held(p: Path) -> bool:
    """Is somebody holding this file's lock?"""
    if not p.exists():
        return False
    lock = FileLock(p)
    if lock.take():
        lock.free()
        return False
    return True


def running() -> list[dict]:
    return [dict(_read(p), slot=int(p.stem[4:])) for p in sorted(POOL.glob('slot*.json')) if _held(p)]


def waiting() -> list[dict]:
    """The tickets in line, next first. Tickets whose run died are removed."""
    busy, out = {}, []
    for r in running():
        busy[r.get('run')] = busy.get(r.get('run'), 0) + 1
    for p in POOL.glob('wait_*.json'):
        if _held(p):
            t = _read(p)
            out.append(dict(t, ticket=p.name, going=busy.get(t.get('run'), 0)))
        else:
            try:
                p.unlink()
            except OSError:
                pass
    return sorted(out, key=lambda t: (t['going'], t.get('since', 0)))


class Slot:
    """One Flycast's place on this PC: waits for its turn, and gives the place back at the end."""

    def __init__(self, label=''):
        self.label = label

    def __enter__(self):
        t0 = time.time()
        info = {'run': RUN_ID, 'pid': os.getpid(), 'where': ROOT.name, 'label': self.label, 'since': t0}
        POOL.mkdir(parents=True, exist_ok=True)
        ticket = FileLock(POOL / f'wait_{os.getpid()}_{next(_n)}.json')
        ticket.take()
        ticket.write(info)
        # a run of an older copy of these tools holds this file alone while it drives Flycast:
        # sharing it keeps the two kinds of run apart
        self.old = FileLock(MAIN / 'build' / 'autotest_flycast.lock', at=0, shared=True)
        told = False
        try:
            while True:
                with _mine, FileLock(POOL / 'turn.lock'):
                    line = waiting()
                    if line and line[0]['ticket'] == ticket.path.name and self.old.take():
                        for i in range(1, count() + 1):
                            self.lock = FileLock(POOL / f'slot{i}.json')
                            if self.lock.take():
                                self.lock.write(dict(info, since=time.time(), waited=round(time.time() - t0, 1)))
                                self.n = i
                                return self
                        self.old.free()
                if not told and time.time() - t0 > 2:
                    place = next((i for i, t in enumerate(line, 1) if t['ticket'] == ticket.path.name), 0)
                    print(f'  waiting for one of {count()} Flycast slots, place {place} in line: {self.label}', flush=True)
                    told = True
                time.sleep(POLL_S)
        finally:
            ticket.free()
            try:
                ticket.path.unlink()
            except OSError:
                pass

    def __exit__(self, *exc):
        self.lock.free()
        self.old.free()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--set', type=int, metavar='N', help='how many Flycasts run at once')
    a = ap.parse_args()
    if a.set:
        POOL.mkdir(parents=True, exist_ok=True)
        (POOL / 'settings.json').write_text(json.dumps({'slots': max(1, a.set)}), encoding='utf-8')
    now, run, line = time.time(), running(), waiting()
    print(f'{len(run)} of {count()} slots in use, {len(line)} waiting')
    for r in run:
        print(f"  slot {r['slot']}: {r.get('where')}: {r.get('label')} ({now - r.get('since', now):.0f} s)")
    for t in line:
        print(f"  waiting: {t.get('where')}: {t.get('label')} ({now - t.get('since', now):.0f} s)")


if __name__ == '__main__':
    main()
