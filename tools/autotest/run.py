"""Automated tests of the patched game in Flycast.

  python tools/autotest/run.py --flycast PATH\\TO\\flycast.exe   (once; remembered)
  python tools/autotest/run.py                  every test
  python tools/autotest/run.py -k custom_combo  tests whose feature or title has this text
  python tools/autotest/run.py --priority       the features not yet play-tested first
  python tools/autotest/run.py --list           list the tests, run nothing
  python tools/autotest/run.py --dry            build the sessions' Lua, run nothing
  python tools/autotest/run.py --file wakeup --video-sample 2 --film "srk vs bait"
                                                every test unfilmed, then a stable 2% of them
                                                and the --film ones filmed (report_video.json)

Every Flycast takes one of the PC's slots (slots.py), so runs from different sessions and
checkouts play side by side. To film a clip with its sound, use film.py.

Each group of tests that needs the same build (features and the six characters)
is one session: build the disc with those features plus Quick Start (straight into
Training with both sides played from the script), boot it in a sandboxed Flycast
(tools/autotest/flycast.py), play the tests through Flycast's Lua (runner.lua),
then check what the game's memory showed. Results: a table on screen and
build/autotest/report.md (+ report.json). The tests are in tests/autotest/.

Needs: your disc in rom/ (as for any build) and a Flycast with Lua (2.x).
Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
ROOT = TOOLS.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(TOOLS))

import dsl  # noqa: E402
import slots  # noqa: E402
import sound  # noqa: E402
from flycast import Sandbox, _unlink  # noqa: E402

WORK = ROOT / 'build' / 'autotest'
DISC_DIR = WORK / 'disc'
SETTINGS = WORK / 'settings.json'
TESTS = ROOT / 'tests' / 'autotest'
NAME = 'Marvel vs. Capcom 2 (USA)'
READY = ('u8(0x8C2895F0)==4 and PT(0)~=0 and PT(1)~=0 '
         'and u8(PT(0)+4)==1 and u8(PT(1)+4)==1')
BOOT_S = 120                 # seconds allowed for boot to the fight


def load_tests(files=None):
    for f in sorted(TESTS.glob('test_*.py')):
        if files and not any(f.stem == f'test_{n}' or f.stem == n for n in files):
            continue
        spec = importlib.util.spec_from_file_location(f'autotest_{f.stem}', f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return dsl.REGISTRY


# --suite: which test files. regression leaves out the wake-up matrices (hours) and probes.
SUITES = {
    'regression': ['framework', 'base', 'quick_start', 'mayhem', 'mayhem_chars', 'variable_cross', 'custom_combo', 'punish'],
    'full': ['framework', 'base', 'quick_start', 'mayhem', 'mayhem_chars', 'variable_cross', 'custom_combo', 'punish', 'framedata',
             'wakeup', 'wakeup_all'],
    # one smoke test per per-character Mayhem id, generated from features.txt
    # (tests/autotest/test_chars_sweep.py): about 900 builds, so on its own
    'chars': ['chars_sweep'],
}


def suite_checks():
    """What a suite checks before any Flycast: [(name, ok, why)].
    1. tools/autotest/coverage.py --check: every Mayhem family, setting kind and
       required character has a test (it rewrites tests/autotest/COVERAGE.md).
    2. Every pair of conflicting features (coverage.conflict_pairs) is refused by
       the build, before it writes anything (build.py --no-generate, a scratch folder)."""
    import coverage
    out = []
    r = subprocess.run([sys.executable, str(HERE / 'coverage.py'), '--check'], cwd=ROOT,
                       capture_output=True, text=True)
    print(r.stdout.strip())
    gaps = [ln.strip()[5:] for ln in r.stdout.splitlines() if ln.strip().startswith('gap:')]
    why = f'{len(gaps)} gap(s): ' + '; '.join(gaps[:5]) + (' ...' if len(gaps) > 5 else '')
    if r.returncode and not gaps:              # it stopped before it could look for gaps
        print(r.stderr.strip())
        why = 'the check stopped: ' + (r.stderr.strip().splitlines() or [f'exit code {r.returncode}'])[-1]
    out.append(('coverage', r.returncode == 0, why))
    scratch = WORK / 'conflict_check'
    pairs = [p for _, ps in coverage.conflict_pairs(coverage.features_data()) for p in ps]
    for a, b in pairs:
        r = subprocess.run([sys.executable, str(HERE / 'build.py'), '--no-generate', str(scratch), a, b],
                           cwd=ROOT, capture_output=True, text=True)
        said = (r.stderr + r.stdout).strip().splitlines()[-1:] or ['']
        ok = r.returncode != 0 and "can't be built together" in said[0]
        out.append((f'conflict {a} + {b}', ok, said[0] if not ok else 'refused'))
    print(f'conflict build checks: {sum(ok for n, ok, _ in out if n.startswith("conflict"))}/{len(pairs)} refused')
    return out


def settings():
    main = slots.MAIN / 'build' / 'autotest' / 'settings.json'      # a worktree uses the main checkout's
    f = SETTINGS if SETTINGS.exists() else main
    return json.loads(f.read_text()) if f.exists() else {}


def find_flycast(arg):
    s = settings()
    exe = arg or os.environ.get('MVC2_FLYCAST') or s.get('flycast')
    if not exe:
        sys.exit('Where is Flycast? Give --flycast PATH\\TO\\flycast.exe once (it is remembered '
                 'in build/autotest/settings.json), or set MVC2_FLYCAST.')
    exe = Path(exe)
    if exe.is_dir():
        exe = exe / 'flycast.exe'
    if not exe.exists():
        sys.exit(f'Flycast not found: {exe}')
    if arg:
        WORK.mkdir(parents=True, exist_ok=True)
        s['flycast'] = str(exe)
        SETTINGS.write_text(json.dumps(s, indent=1))
    return exe


def borrow_disc():
    """A new worktree has no disc or game files (git ignores them): give it the main checkout's,
    as hard links, which take no space and are safe to delete with the worktree."""
    for name in ('rom', 'game'):
        src, dst = slots.MAIN / name, ROOT / name
        if src == dst or not src.exists() or (dst.exists() and any(f.name != 'README.md' for f in dst.iterdir())):
            continue
        for f in src.rglob('*'):
            to = dst / f.relative_to(src)
            if f.is_file() and not to.exists():
                to.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.link(f, to)
                except OSError:            # another drive
                    shutil.copy2(f, to)


_build_lock = threading.Lock()


class _BuildLock:
    """One build at a time, across threads and across run.py processes (other
    sessions' runs too): a build writes the generated patches into patches/."""
    path = ROOT / 'build' / 'autotest_build.lock'

    def __enter__(self):
        _build_lock.acquire()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(self.path, 'a+b')
        while True:
            try:
                if os.name == 'nt':
                    import msvcrt
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except OSError:
                time.sleep(0.5)

    def __exit__(self, *exc):
        try:
            if os.name == 'nt':
                import msvcrt
                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            self.f.close()
            _build_lock.release()


GENERATED = False                          # the generated patches written this run


class _RunLock:
    """One run.py at a time in a checkout: its runs share build/autotest/. A run started by the
    one holding it (a repeat, a recapture, the filmed pass) goes along with it."""

    def __enter__(self):
        self.lock = None
        if os.environ.get('AUTOTEST_RUN_LOCK') != str(ROOT):
            self.lock = slots.FileLock(ROOT / 'build' / 'autotest_run.lock')
            self.lock.wait(1, 'waiting for this checkout\'s other run to finish')
            os.environ['AUTOTEST_RUN_LOCK'] = str(ROOT)
        return self

    def __exit__(self, *exc):
        if self.lock:
            os.environ.pop('AUTOTEST_RUN_LOCK', None)
            self.lock.free()


# the files whose runs film a sample by default (--video-sample's default for them)
SAMPLED = {'wakeup': 2.0, 'wakeup_hit': 2.0, 'wakeup_cancel': 2.0}


def sampled(test_id: str, pct: float) -> bool:
    """a stable pct% of the tests, by their id: the same tests on every run and machine"""
    import zlib
    return zlib.crc32(test_id.encode('utf-8')) % 10000 < pct * 100


BOOT_CACHE = WORK / 'bootcache'
SOURCES = ''        # a digest of everything a build reads (set once a run: source_digest)


def build_tools() -> list:
    """tools/*.py a build can run: mvc2.py and the generators it names (GENERATED, features.txt's
    @name), then every tools module any of them imports or names in a string (importlib),
    followed through. The others (the renderers, the simulators) don't change the disc, so
    editing them keeps the boot cache."""
    import ast
    local = {p.stem: p for p in (ROOT / 'tools').glob('*.py')}
    feats = ROOT / 'patches' / 'features.txt'
    todo = {'mvc2'} | (set(re.findall(r'@(\w+)', feats.read_text(encoding='utf-8'))) if feats.exists() else set())
    seen = set()
    while todo:
        name = todo.pop()
        if name in seen or name not in local:
            continue
        seen.add(name)
        try:
            tree = ast.parse(local[name].read_text(encoding='utf-8'))
        except (SyntaxError, UnicodeDecodeError):
            return sorted(local.values())          # can't follow it: every tool counts
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                todo |= {a.name.split('.')[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                todo.add(n.module.split('.')[0])
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in local:
                todo.add(n.value)
    return sorted(local[n] for n in seen)


def source_digest() -> str:
    """The patches (generated ones included), the build tools (build_tools), the game's files
    and runner.lua: two builds with the same features and characters and the same digest are
    the same disc, saved at the same point of the fight, so a boot of one can stand in for
    the other."""
    h = hashlib.sha1()
    files = sorted((ROOT / 'patches').rglob('*')) + build_tools() + [HERE / 'build.py', HERE / 'runner.lua']
    for f in files:
        if f.is_file():
            h.update(f.relative_to(ROOT).as_posix().encode())
            h.update(f.read_bytes())
    for f in sorted((ROOT / 'game').rglob('*')) if (ROOT / 'game').exists() else []:
        if f.is_file():
            st = f.stat()
            h.update(f'{f.name}{st.st_size}{st.st_mtime_ns}'.encode())
    return h.hexdigest()[:16]


def boot_key(features, p1, p2) -> str:
    return hashlib.sha1(json.dumps([SOURCES, list(features), p1, p2]).encode()).hexdigest()[:16]


def generate(log):
    """Write the generated patches once for the whole run (about 4 s; the same
    every time): the builds then skip that step."""
    global GENERATED
    with _BuildLock():
        t = time.time()
        r = subprocess.run([sys.executable, str(HERE / 'build.py'), '--generate'], cwd=ROOT,
                           capture_output=True, text=True)
    log.write(f'$ generate\n{r.stdout}{r.stderr}\n')
    GENERATED = r.returncode == 0
    print(f'generated the patches ({time.time() - t:.0f}s)' if GENERATED else
          'generating the patches failed: each build does it itself')


def build(features, p1, p2, log, disc_dir=None):
    disc_dir = Path(disc_dir or DISC_DIR)
    disc_dir.parent.mkdir(parents=True, exist_ok=True)
    args = [sys.executable, str(HERE / 'build.py'), *(['--no-generate'] if GENERATED else []),
            str(disc_dir), *features, 'quick_start',
            f'quick_start.p1={p1}', f'quick_start.p2={p2}']
    with _BuildLock():
        t = time.time()
        r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    shown = ' '.join(a for a in args[2:] if a not in (str(disc_dir), '--no-generate'))
    entry = f'$ build {shown}\n{r.stdout}{r.stderr}\n'
    log.append(entry) if isinstance(log, list) else log.write(entry)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or ['build failed']
        return None, tail[0]
    return disc_dir / f'{NAME}.cue', f'{time.time() - t:.0f}s'


def layout_syms(disc_dir=None):
    syms = {}
    lay = (disc_dir or DISC_DIR) / 'layout.txt'
    if lay.exists():
        for ln in lay.read_text().splitlines():
            parts = ln.split()
            if len(parts) >= 3 and '-' in parts[0] and not ln.startswith('#'):
                try:
                    syms[parts[2]] = int(parts[0].split('-')[0], 16)
                except ValueError:
                    pass
    return syms


BOOT_SKIP = int(os.environ.get('AUTOTEST_BOOT_SKIP', '8')) or None   # frame skip while booting


def plan_lua(tests_steps, out, syms=None, preround=False, fast_boot=True, shot_prefix='s', turbo=False,
             video=False, cache_load=False, cache_save=False, sound_dir=None):
    m = {k: v for k, v in dsl.PAD_MAP.items()}
    for k, v in dsl.DC.items():                      # raw pad buttons, for calibration
        m['DC_' + k] = {'btn': v}
    for ax in range(1, 7):
        m[f'AX{ax}'] = {'axis': ax}
    plan = {'out': str(out), 'map': m, 'ready': READY, 'ready_timeout': 60 * BOOT_S,
            'settle': 20, 'reset_zero': reset_zero(syms or {}), 'preround': preround,
            'fast_boot': fast_boot, 'turbo': turbo, 'states': True, 'shot_prefix': shot_prefix,
            'boot_skip': BOOT_SKIP if fast_boot else None, 'video': video,
            'sound': sound_dir and sound_dir.as_posix() + '/', 'boot_cache_load': cache_load, 'boot_cache_save': cache_save,
            'tests': [{'name': name, 'steps': steps} for name, steps in tests_steps]}
    return 'PLAN = ' + dsl.lua(plan)


# Pieces holding a feature's running state, cleared between tests that share a fight:
# piece name -> bytes.
RESET_ZERO = {'custom_combo.state': 128}


def reset_zero(syms):
    return [[syms[n], size] for n, size in RESET_ZERO.items() if n in syms]


def parse(lines):
    """results.txt -> {test name: Results}, session-level messages."""
    res, session, heads = {}, [], {}
    kept = {}               # a kept checkpoint's key -> what its saving test logged before it
    for ln in lines:
        p = ln.split(' ')
        kind = p[0]
        if kind in ('BOOT', 'DONE', 'B'):
            continue
        if kind in ('READY', 'STATE', 'LUAERR'):
            session.append(ln)
            continue
        if len(p) < 2:
            continue
        t = p[1]
        r = res.setdefault(t, dsl.Results())
        if kind == 'V':
            r[f'{p[2]}.{p[3]}'] = dsl.num(p[4]) if len(p) > 4 else None
        elif kind == 'W':
            heads[(t, p[2])] = p[3:]
            r.watches.setdefault(p[2], [])
        elif kind == 'S':
            keys = heads.get((t, p[2]), [])
            vals = [dsl.num(x) for x in p[5:]]
            r.watches.setdefault(p[2], []).append((int(p[3]), int(p[4]), dict(zip(keys, vals))))
        elif kind == 'CP' and len(p) > 7 and p[6] in ('ksave', 'kload'):
            # a kept checkpoint (dsl.checkpoint keep): every test sharing it has what the
            # saving test logged before it, the rows of the game frames before the saved one
            # (not those it played on while the save landed) and its marks, notes and snaps,
            # shifted onto this test's screen frames
            key, vbl, veq, g = p[5], int(p[3]), int(p[7]), int(p[4])
            if p[6] == 'ksave':
                kept[key] = {'rows': {k: [x for x in rows if x[1] < g] for k, rows in r.watches.items()},
                             'marks': dict(r.marks), 'notes': list(r.notes), 'snaps': dict(r), 'veq': veq}
            k = kept.get(key)
            if k is None:
                r.errors.append(f'checkpoint {p[2]} loaded with no saving test before it')
                continue
            d = vbl - k['veq']
            r.watches = {w: [(v + d, gf, row) for v, gf, row in rows] for w, rows in k['rows'].items()}
            r.marks = {m: (v[0] + d,) + tuple(v[1:]) for m, v in k['marks'].items()}
            if p[6] == 'kload':
                r.notes = k['notes'] + r.notes
                for name, v in k['snaps'].items():
                    r.setdefault(name, v)
        elif kind == 'CP':
            # the test is at its checkpoint: drop what its watches logged before it
            # (only the test that saved it played those frames), so every test
            # sharing it has the same rows, from the full row logged here on
            for k in r.watches:
                r.watches[k] = []
        elif kind == 'SHOT':
            r.shots[p[2]] = p[3]
        elif kind == 'CLIP':
            r.clip = {'dir': p[2], 'start_vbl': int(p[3]), 'start_gframe': int(p[4]), 'frames': int(p[5])}
        elif kind == 'VSHOT':
            r.clip_shots[p[2]] = int(p[3])
        elif kind == 'M':
            r.marks[p[2]] = tuple(int(x) for x in p[3:6])
        elif kind == 'E':
            r.errors.append(' '.join(p[2:]))
        elif kind == 'N':
            r.notes.append(' '.join(p[2:]))
        elif kind == 'T':
            r.started = True
        elif kind == 'END':
            r.ended = True
    return res, session


def evaluate(test, script, r):
    """-> (status, detail)"""
    if r is None or not getattr(r, 'started', False):
        return 'ERROR', 'did not run'
    if r.errors:
        return 'ERROR', '; '.join(r.errors)
    failed, details = [], []
    for chk in script.checks:
        r.detail = []
        try:
            ok = bool(chk.fn(r))
        except Exception as e:  # a check that can't be worked out fails
            ok = False
            r.detail.append(f'{type(e).__name__}: {e}')
        d = '; '.join(r.detail)
        details.append(f'{"ok" if ok else "FAIL"} {chk.name}' + (f' ({d})' if d else ''))
        if not ok:
            failed.append(chk.name)
    if not script.checks:
        return 'ERROR', 'no checks'
    return ('FAIL' if failed else 'PASS'), ' | '.join(details)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', action='append', default=[], help='run tests whose id contains this')
    ap.add_argument('--priority', action='store_true', help='only the priority tests')
    ap.add_argument('--file', action='append', default=[],
                    help='only load tests/autotest/test_NAME.py (repeatable): --file base')
    ap.add_argument('--suite', choices=sorted(SUITES),
                    help='regression: the coverage check, the conflict build checks, then base parity, '
                         'Mayhem and framework tests, a pass/fail summary and exit 1 on any failure; '
                         'full: the same with every test file (the wake-up matrices too: hours); '
                         'chars: one smoke test for every per-character feature id (test_chars_sweep.py)')
    ap.add_argument('--repeat', type=int, default=1,
                    help='with --suite: run the tests this many times and fail on any difference in '
                         'results or measured values between the runs (determinism; compare.py)')
    ap.add_argument('--no-suite-checks', action='store_true', help=argparse.SUPPRESS)
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--dry', action='store_true', help='write the session files, run nothing')
    ap.add_argument('--flycast', help='path to flycast.exe (remembered)')
    ap.add_argument('--linger', type=float, default=0,
                    help='seconds to leave the Flycast window up after each session (to watch)')
    ap.add_argument('--jobs', type=int, default=3,
                    help='sessions run at once, each with its own Flycast (default 3)')
    ap.add_argument('--realtime', action='store_true',
                    help='play the tests at normal speed (to watch them); by default they run '
                         'fast-forwarded, frame-exact all the same')
    ap.add_argument('--no-fast-boot', action='store_true',
                    help='boot at normal speed (by default Flycast fast-forwards until the fight is live)')
    ap.add_argument('--no-vsync', action='store_true', help='let Flycast run unthrottled if it can')
    ap.add_argument('--no-boot-cache', action='store_true',
                    help='boot every session (by default a build booted before loads its fight-start state '
                         'from build/autotest/bootcache/ instead)')
    ap.add_argument('--video-sample', type=float, default=None, metavar='PCT',
                    help='run every test unfilmed, then film a stable PCT%% of them and the --film ones '
                         'in a second pass (report_video.json); the default for the wake-up files is '
                         + ', '.join(f'{k} {v:g}' for k, v in SAMPLED.items()) + '; 0: none')
    ap.add_argument('--film', action='append', default=[], metavar='K',
                    help='with --video-sample: also film the tests whose id contains this')
    ap.add_argument('--ids', default=None, help='a JSON list of test ids: run exactly these')
    ap.add_argument('--report-name', default='report', help='write <name>.json and <name>.md (default report)')
    ap.add_argument('--video', action='store_true',
                    help='film every test frame by frame from its first step: '
                         'build/autotest/clips/<feature>/<test>/{original,fixed,side_by_side}.mp4')
    ap.add_argument('--sound', action='store_true',
                    help='record each clip\'s sound too: the tests are played again at normal speed (sound.py), '
                         'and the clip with its sound is sound.mp4. Without --video: for clips already filmed')
    ap.add_argument('--height', type=int, default=480, choices=(480, 960, 1440),
                    help='the height of the pictures and clips (default 480, the game\'s own; 960 is sharper)')
    ap.add_argument('--recapture', action='store_true',
                    help='run again only the tests whose pictures were rejected (build/autotest/recapture.json), '
                         'and merge them into report.json')
    ap.add_argument('--recapture-on-unlock', action='store_true',
                    help='if pictures were rejected while the PC was locked, wait for it to be unlocked '
                         '(up to 12 h) and then do --recapture')
    ap.add_argument('--boot-shots', action='store_true',
                    help='save a picture of the window every 0.1 s until the fight is live (in <job>/boot)')
    ap.add_argument('--isolate', action='store_true', help='one boot per test (slower, no sharing)')
    args = ap.parse_args()
    pre = []
    if args.suite:
        if args.file:
            sys.exit('--suite picks the files itself; leave out --file')
        args.file = SUITES[args.suite]
        started_suite = time.time()
        if not args.list and not args.dry and not args.no_suite_checks:
            borrow_disc()                      # the checks read the game's files
            pre = suite_checks()

    global REPORT_NAME
    REPORT_NAME = args.report_name
    tests = load_tests(args.file)
    sel = [t for t in tests if (not args.k or any(k in t.id for k in args.k))
           and (not args.priority or t.priority)]
    if args.ids:
        want = set(json.loads(Path(args.ids).read_text(encoding='utf-8')))
        sel = [t for t in sel if t.id in want]
    if args.video_sample is None and not args.video and args.file and all(f in SAMPLED for f in args.file):
        args.video_sample = min(SAMPLED[f] for f in args.file)
    film = []
    if args.video_sample and not args.video and not args.dry:
        film = [t.id for t in sel if not t.manual and (sampled(t.id, args.video_sample)
                                                       or any(k in t.id for k in args.film))]
    if args.recapture:
        queued = set(json.loads(RECAPTURE.read_text(encoding='utf-8'))) if RECAPTURE.exists() else set()
        sel = [t for t in sel if t.id in queued]
        print(f'recapture: {len(sel)} queued test(s)')
        if not sel:
            return
        before = json.loads((WORK / 'report.json').read_text(encoding='utf-8')) \
            if (WORK / 'report.json').exists() else []
    if args.list:
        for t in sel:
            kind = 'MANUAL' if t.manual else ('*' if t.priority else ' ')
            print(f'{kind:7} {t.id}   [{" ".join(t.features)}] {t.p1} vs {t.p2}')
        print(f'{len(sel)} tests')
        return

    WORK.mkdir(parents=True, exist_ok=True)
    with (contextlib.nullcontext() if args.dry else _RunLock()):     # --dry starts no Flycast
        _run(args, sel, pre, before if args.recapture else None, started_suite if args.suite else None)
        if film:
            ids = WORK / 'film_ids.json'
            ids.write_text(json.dumps(film), encoding='utf-8')
            again = [sys.executable, __file__, '--video', '--ids', str(ids), '--report-name', 'report_video',
                     '--video-sample', '0'] + sum((['--file', f] for f in args.file), [])
            again += ['--flycast', args.flycast] if args.flycast else []
            print(f'\nfilming {len(film)} of the {len(sel)} tests (--video-sample {args.video_sample:g}'
                  + (f", --film {', '.join(args.film)}" if args.film else '') + '): report_video.json', flush=True)
            subprocess.run(again, cwd=ROOT)


REPORT_NAME = 'report'


def _run(args, sel, pre, before, started_suite):
    if args.video or args.sound:
        os.environ['AUTOTEST_VIDEO'] = '1'      # tests that skip ahead (a checkpoint) play whole
    if not args.dry:
        (WORK / f'{REPORT_NAME}_captures.jsonl').unlink(missing_ok=True)
    rows, pending, shots = [], [], {}
    for t in sel:
        if t.manual:
            rows.append((t, 'MANUAL', t.manual))
    auto = [t for t in sel if not t.manual]
    groups: dict = {}
    for t in auto:
        groups.setdefault(t.build_key(), []).append(t)
    split = {}
    for k, ts in groups.items():           # tests that change the teams get a fight of their own
        for i, t in enumerate(ts):
            split.setdefault((k, i) if (args.isolate or t.isolate) else (k, -1), []).append(t)
    groups = split

    exe = None if args.dry else find_flycast(args.flycast)
    if not args.dry:
        borrow_disc()
    # Sessions run in parallel, each job with a folder, a disc and a Flycast of its
    # own (job 1 keeps WORK and DISC_DIR, so wrappers that set those still work).
    # Each waits for one of the PC's slots before it starts its Flycast (slots.py).
    jobs = 1 if args.dry else max(1, min(args.jobs, len(groups), slots.count()))
    sandboxes = []
    for j in range(jobs):
        root = WORK if j == 0 else WORK / f'job{j + 1}'
        sb = Sandbox(root, exe or Path('flycast.exe'), vsync=not args.no_vsync,
                     fast_boot=not args.no_fast_boot)
        sb.linger_s = args.linger
        sb.turbo = sb.fast_boot and not args.realtime
        sb.disc_dir = DISC_DIR if j == 0 else root / 'disc'
        sb.job = j + 1
        sb.video = args.video and not args.dry
        sb.height = args.height
        if sb.video:
            shutil.rmtree(sb.frames, ignore_errors=True)
        if args.boot_shots:
            sb.boot_shots = root / 'boot'
            shutil.rmtree(sb.boot_shots, ignore_errors=True)
        if not args.dry and sb.shots.exists():
            shutil.rmtree(sb.shots, ignore_errors=True)     # a held picture stays; the rest go
        sandboxes.append(sb)
    free = queue.Queue()
    for sb in sandboxes:
        free.put(sb)
    log = open(WORK / 'session.log', 'w', encoding='utf-8')
    started = time.time()
    if not args.dry and auto:
        generate(log)
        global SOURCES
        SOURCES = source_digest()
        for old in BOOT_CACHE.glob('*') if BOOT_CACHE.exists() else []:
            if old.name != SOURCES:          # states of older sources can't be used again
                shutil.rmtree(old, ignore_errors=True) if old.is_dir() else _unlink(old)

    def session(n, ts):
        """Build, boot and play one session on a free job: (lines to print, log text,
        result rows, (test, script, results, session lines, shots dir) to check)."""
        say, logged, done, pend = [], [], [], []
        sb = free.get()
        try:
            features, p1, p2 = ts[0].build_key()
            label = ' '.join(features) or '(quick_start only)'
            say.append(f'\n[{n}/{len(groups)}] {label}  {p1} vs {p2}: {len(ts)} test(s)'
                       + (f'  [job {sb.job}]' if jobs > 1 else ''))
            if args.dry:
                syms, disc = {}, None
            else:
                disc, msg = build(list(features), p1, p2, logged, sb.disc_dir)
                if disc is None:
                    say.append(f'  build failed: {msg}')
                    return say, logged, [(t, 'ERROR', f'build failed: {msg}') for t in ts], pend
                say.append(f'  built ({msg})')
                syms = layout_syms(sb.disc_dir)
            scripts, steps = [], []
            for i, t in enumerate(ts):
                s = dsl.Script()
                s.syms = syms
                s.neutral(900)
                try:
                    s.original = t.original
                    t.fn(s)
                except Exception as e:
                    done.append((t, 'ERROR', f'test set-up: {type(e).__name__}: {e}'))
                    scripts.append(None)
                    continue
                scripts.append(s)
                steps.append((f't{i}', s.steps))
            # A settled checkpoint no other test here shares saves nothing: its wait alone
            uses = {}
            for _, st in steps:
                for x in st:
                    if x['op'] == 'checkpoint':
                        uses[x['key']] = uses.get(x['key'], 0) + 1
            steps = [(n, [{'op': 'wait', 'n': x['settle']} if x['op'] == 'checkpoint' and 'settle' in x
                          and uses[x['key']] == 1 else x for x in st]) for n, st in steps]
            # Tests sharing a checkpoint run one after another (one state slot on disk)
            def cp_key(st):
                return next((x['key'] for x in st if x['op'] == 'checkpoint'), None)
            first = {}
            for k, (_, st) in enumerate(steps):
                if cp_key(st):
                    first.setdefault(cp_key(st), k)
            order = sorted(range(len(steps)), key=lambda k: (first.get(cp_key(steps[k][1]), k), k))
            steps = [steps[k] for k in order]
            out = sb.dir / 'results.txt'
            preround = any(t.preround for t in ts)
            sb.boot_cache_in = sb.boot_cache_out = None
            if not args.no_boot_cache and not preround and not args.dry and SOURCES:
                # the fight's start from an earlier boot of this same disc, or keep this one's
                cached = BOOT_CACHE / SOURCES / f'{boot_key(features, p1, p2)}.state'
                if cached.exists():
                    sb.boot_cache_in = cached
                else:
                    sb.boot_cache_out = cached
            lua = plan_lua(steps, out, syms, preround, sb.fast_boot, f's{n}',
                           sb.turbo, sb.video, sb.boot_cache_in is not None, sb.boot_cache_out is not None)
            if args.dry:
                p = WORK / f'session{n}.lua'
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(lua, encoding='utf-8')
                say.append(f'  wrote {p}')
                return say, logged, done, pend
            budget = BOOT_S + sum(t.timeout for t in ts) / 60 * 1.5 + 30
            if sb.video:                       # up to about 0.7 s a filmed frame while others capture
                budget += sum(t.timeout for t in ts) * 1.0
            name = f"{', '.join(args.file) or label}: {ts[0].title}" + (f' and {len(ts) - 1} more' if len(ts) > 1 else '')
            if args.sound and not args.video:      # the clips are there: only their sound
                record(sb, disc, steps, out, syms, preround, n, ts, name, say)
                return say, logged, [(t, 'PASS' if SOUND[t.id].get('path') else 'ERROR', SOUND[t.id].get('problem')
                                      or 'sound recorded') for t in ts if t.id in SOUND], pend
            with slots.Slot(('film ' if sb.video else '') + name):
                sb.prepare()
                sb.write_session(lua)
                lines = sb.run(disc, budget)
                if not any(ln.startswith('READY') for ln in lines):
                    say.append('  the fight never started; booting once more')
                    logged.append('\n'.join(lines) + '\n(retry)\n')
                    if sb.boot_cache_in:           # no cache the second time
                        _unlink(sb.boot_cache_in)
                        sb.boot_cache_in = None
                        sb.write_session(lua.replace("boot_cache_load = true", "boot_cache_load = false"))
                    lines = sb.run(disc, budget)
            cache = next((ln.split()[1] for ln in lines if ln.startswith('BOOTCACHE ')), None)
            logged.append('\n'.join(lines) + '\n')
            tl = sb.timeline
            say.append('  timing (s from launch): ' + ', '.join(f'{k} {v}' for k, v in tl.items()
                                                            if k != 'focus')
                       + ('; took the focus' if tl.get('focus') else '')
                       + (f'; boot cache {cache}' if cache else ''))
            res, sess = parse(lines)
            for ln in sess:
                if not ln.startswith('READY'):
                    say.append('  ' + ln)
            caps = read_captures(sb.dir / 'captures.jsonl')
            if (sb.dir / 'captures.jsonl').exists():
                # every session's capture log kept for the run (each picture's time and how
                # long it took), as the sandbox's own is cleared at the next session
                with open(WORK / f'{REPORT_NAME}_captures.jsonl', 'a', encoding='utf-8') as f:
                    f.write((sb.dir / 'captures.jsonl').read_text(encoding='utf-8'))
            for i, t in enumerate(ts):
                r = res.get(f't{i}')
                c = caps.get(f's{n}_t{i}')
                if c:
                    CAPTURES[t.id] = c
                    if c['locked_count']:
                        say.append(f"  PC locked during {c['locked_count']} of {c['count']} pictures of {t.title[:60]}")
                    if c['bad']:
                        say.append(f"  pictures of {t.title[:60]}: {len(c['bad'])} of {c['count']} rejected "
                                   f"({c['bad'][0]['bad']}{', PC locked' if c['locked'] else ''}): needs recapture")
                if sb.video and r is not None and r.clip:
                    clip = make_clip(sb.frames / r.clip['dir'], t, r.clip['frames'])
                    if clip:
                        # A picture taken at vblank v shows the game as it was at v - 1 (the
                        # frame the game had finished drawing): state_vbl is the vblank whose
                        # state frame 1 shows, in the numbering of the watch rows and marks.
                        CLIPS[t.id] = {'path': clip.relative_to(ROOT).as_posix(), 'fps': 60,
                                       'start_vbl': r.clip['start_vbl'], 'state_vbl': r.clip['start_vbl'] - 1,
                                       'start_gframe': r.clip['start_gframe'],
                                       'frames': r.clip['frames'], 'missing': MISSING[t.id],
                                       'shots': {k: v - 1 for k, v in r.clip_shots.items()}}
                        say.append(f'  clip {clip.relative_to(WORK)}')
            if sb.video and args.sound:
                record(sb, disc, steps, out, syms, preround, n, ts, name, say)
            for i, (t, s) in enumerate(zip(ts, scripts)):
                if s is not None:
                    r = res.get(f't{i}')
                    if r is not None and r.shots and sb.shots != WORK / 'shots':
                        # every job's pictures in the run's one folder (their names are the
                        # session's: s<n>_t<i>_<label>), where the report points
                        (WORK / 'shots').mkdir(parents=True, exist_ok=True)
                        for v in r.shots.values():
                            if (sb.shots / v).exists():
                                os.replace(sb.shots / v, WORK / 'shots' / v)
                    pend.append((t, s, r, sess, WORK / 'shots'))
                    if r is not None and r.errors:
                        say.append(f'  ERROR  {t.title}: {"; ".join(r.errors)[:300]}')
            return say, logged, done, pend
        finally:
            free.put(sb)

    def record(sb, disc, steps, out, syms, preround, n, ts, name, say):
        """Play a filmed session again at normal speed and put its sound under its clips; again
        (TAKES times at most) for a play that didn't keep to normal speed or whose sound slipped."""
        left, film = {f't{i}': t for i, t in enumerate(ts)}, sb.video
        cached = sb.boot_cache_in or sb.boot_cache_out
        sb.boot_cache_in, sb.boot_cache_out = (cached if cached and cached.exists() else None), None
        sb.video, sb.turbo, sb.volume = False, False, 100
        sb.recorder = rec = sound.Recorder(sb.root / 'sound')
        try:
            for _ in range(TAKES):
                st = [x for x in steps if x[0] in left]
                if not st:
                    break
                lua = plan_lua(st, out, syms, preround, sb.fast_boot, f's{n}', False, False,
                               sb.boot_cache_in is not None, False, rec.marks)
                with slots.Slot('sound ' + name):
                    sb.prepare()
                    sb.write_session(lua)
                    lines = sb.run(disc, BOOT_S + sum(t.timeout for t in ts) / 60 * 1.5 + 30)
                res = parse(lines)[0]
                for key, t in list(left.items()):
                    clip, r = clip_dir(t) / ('original.mp4' if t.original else 'fixed.mp4'), res.get(key)
                    why = 'no clip to put it under' if not clip.exists() else \
                        'the test did not run' if r is None or not r.clip else \
                        sound.problem(rec, f's{n}_{key}', r.clip['frames']) or \
                        (f"played {r.clip['frames']} frames, the clip has {_frames(clip)}"
                         if r.clip['frames'] != _frames(clip) else None)
                    SOUND[t.id] = {'problem': why}
                    if why:
                        say.append(f'  sound taken again: {why}')
                    if not why:
                        path, loud, late = sound.mux(rec, f's{n}_{key}', clip, r.clip['frames'])
                        SOUND[t.id] = {'path': path.relative_to(ROOT).as_posix(), 'max_db': loud, 'delay_ms': late and round(late * 1000),
                                       **({'problem': 'silent'} if loud < -60 else {})}
                        del left[key]
                        say.append(f'  sound {path.relative_to(WORK)}, ' +
                                   ('its delay could not be measured' if late is None else f'{late * 1000:.0f} ms late, put right') +
                                   (f', {len(rec.cuts[f"s{n}_{key}"])} gap(s) cut out' if rec.cuts.get(f's{n}_{key}') else ''))
            for key, t in left.items():
                say.append(f"  no sound for {t.title}: {SOUND[t.id]['problem']}")
        finally:
            sb.recorder, sb.volume, sb.video, sb.turbo = None, 0, film, sb.fast_boot and not args.realtime

    try:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = [pool.submit(session, n, ts) for n, ts in enumerate(groups.values(), 1)]
            for f in as_completed(futs):
                say, logged, done, pend = f.result()
                print('\n'.join(say))
                log.write(''.join(logged))
                rows += done
                pending += pend
        # Checks run once every session is done, the original game's first: a test may
        # compare with its run there (tests/autotest keep values in a module dict).
        pending.sort(key=lambda x: 0 if x[0].original or x[0].title.startswith('control') else 1)
        for t, s, r, session, shot_dir in pending:
            if r is None and session:
                status, detail = 'ERROR', '; '.join(x for x in session if 'ERR' in x) or 'did not run'
            else:
                status, detail = evaluate(t, s, r)
            rows.append((t, status, detail))
            if r is not None and r.shots:
                shots[t.id] = {k: shot_dir / v for k, v in r.shots.items()}
                SHOTS[t.id] = {k: p.relative_to(ROOT).as_posix() for k, p in shots[t.id].items()}
    finally:
        for sb in sandboxes:
            sb.stop()
        log.close()
    if not args.dry:
        pictures = side_by_side(rows, shots, WORK / 'shots' / 'pairs')
        if args.video:
            for p in pair_clips(rows):
                print(f'side by side: {p.relative_to(WORK)}')
        report(rows, time.time() - started, pictures)
        if args.suite:
            bad = [f'{st} {t.id}' for t, st, _ in rows if st in ('FAIL', 'ERROR')] + \
                [f'FAIL {name}: {why}' for name, ok, why in pre if not ok]
            import compare
            first = WORK / 'report_run1.json'
            if not args.no_suite_checks:       # a repeat run (the child) leaves run 1 alone
                shutil.copyfile(WORK / 'report.json', first)
            for i in range(2, args.repeat + 1 if not args.no_suite_checks else 0):
                again = [sys.executable, __file__, '--suite', args.suite, '--no-suite-checks',
                         '--jobs', str(jobs)] + sum((['-k', k] for k in args.k), [])
                print(f'\nrepeat {i}/{args.repeat}: ' + ' '.join(again[2:]))
                subprocess.run(again, cwd=ROOT)
                shutil.copyfile(WORK / 'report.json', WORK / f'report_run{i}.json')
                d = compare.diff(compare.load(first), compare.load(WORK / f'report_run{i}.json'))
                print(f'repeat {i}: {len(d)} difference(s) from run 1')
                bad += [f'DIFF run {i} {k}: {w}' for k, w in d]
            n = {st: sum(1 for _, s, _ in rows if s == st) for st in ('PASS', 'FAIL', 'ERROR', 'MANUAL')}
            print(f'\nsuite {args.suite}: {len(rows)} tests ({n["PASS"]} PASS, {n["FAIL"]} FAIL, '
                  f'{n["ERROR"]} ERROR, {n["MANUAL"]} MANUAL), {sum(ok for _, ok, _ in pre)}/{len(pre)} '
                  f'build and coverage checks; {(time.time() - started_suite) / 60:.1f} min')
            for b in bad:
                print('  ' + b[:300])
            print('suite ' + ('FAILED' if bad else 'PASSED'))
            sys.exit(1 if bad else 0)
        if args.recapture:
            # the rest of the last full report stays; these tests' entries are replaced
            redone = {t.id for t, _, _ in rows}
            now = json.loads((WORK / 'report.json').read_text(encoding='utf-8'))
            merged = [e for e in before if e.get('id') not in redone] + now
            (WORK / 'report.json').write_text(json.dumps(merged, indent=1), encoding='utf-8')
            still = {t.id for t, _, _ in rows if CAPTURES.get(t.id, {}).get('bad')}
            left = (set(json.loads(RECAPTURE.read_text(encoding='utf-8'))) - redone) | still
            RECAPTURE.write_text(json.dumps(sorted(left), indent=1), encoding='utf-8')
            print(f'recapture: {len(redone) - len(still & redone)} redone, {len(left)} still queued')
        elif args.recapture_on_unlock and any(CAPTURES.get(t.id, {}).get('bad') for t, _, _ in rows):
            from flycast import workstation_locked
            end = time.time() + 12 * 3600
            if workstation_locked():
                print('pictures were rejected while the PC was locked: waiting for it to be unlocked')
            while workstation_locked() and time.time() < end:
                time.sleep(15)
            if not workstation_locked():
                again = [sys.executable, __file__, '--recapture', '--jobs', str(jobs)]
                again += ['--file', args.file] if args.file else []
                again += ['--video'] if args.video else []
                again += ['--flycast', args.flycast] if args.flycast else []
                subprocess.run(again, cwd=ROOT)


SHOTS = {}       # test id -> {s.shot label: its picture, from the repo's root}
CLIPS = {}       # test id -> its clip (report.json 'clip'): path, fps, start_vbl, frames, shots (0-based)
TAKES = 5        # how often a clip's sound is recorded before giving up on it
SOUND = {}       # test id -> its clip with sound (report.json 'sound'): path, max_db, or the problem
MISSING = {}     # test id -> how many of its clip's pictures were not taken
CAPTURES = {}    # test id -> its pictures: count, how, locked, bad (report.json 'captures')
RECAPTURE = WORK / 'recapture.json'


def read_captures(log: Path) -> dict:
    """captures.jsonl (flycast.py) -> per test ('s<n>_t<i>'): how many pictures, how they
    were taken, whether the PC was locked for any, and the rejected ones."""
    out = {}
    if not log.exists():
        return out
    for ln in log.read_text(encoding='utf-8').splitlines():
        try:
            c = json.loads(ln)
        except ValueError:
            continue
        m = re.search(r'(s\d+_t\d+)', c.get('path', ''))
        if not m:
            continue
        d = out.setdefault(m.group(1), {'count': 0, 'how': {}, 'locked': False, 'locked_count': 0, 'bad': []})
        d['count'] += 1
        d['locked_count'] += 1 if c['locked'] else 0
        d['how'][c['how']] = d['how'].get(c['how'], 0) + 1
        d['locked'] = d['locked'] or c['locked']
        if c['bad']:
            d['bad'].append({'file': c['path'], 'bad': c['bad'], 'locked': c['locked']})
    for d in out.values():
        d['bad'] = d['bad'][:20] + ([{'more': len(d['bad']) - 20}] if len(d['bad']) > 20 else [])
    return out


def clip_dir(t):
    """clips/<feature>/<test>/: the original game's twin and the fix share it."""
    title = t.title.split(': ', 1)[-1] if t.original else t.title
    slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:70]
    return WORK / 'clips' / t.feature / slug


def make_clip(frames, t, count=None):
    """The frames of one test (JPEGs, one a game frame) -> an mp4 at 60 frames a
    second: original.mp4 for a run on the original game, fixed.mp4 otherwise. A
    frame that wasn't taken repeats the one before, so frame k stays frame k."""
    if not frames.exists() or not any(frames.glob('*.jpg')):
        return None
    prev, MISSING[t.id] = None, 0
    for k in range(1, (count or 0) + 1):
        f = frames / f'{k:05d}.jpg'
        if f.exists():
            prev = f
        elif prev:
            shutil.copy2(prev, f)
            MISSING[t.id] += 1
    ff = shutil.which('ffmpeg')
    if not ff:
        print('  --video: ffmpeg not found; the frames stay in', frames)
        return None
    out = clip_dir(t) / ('original.mp4' if t.original else 'fixed.mp4')
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '60', '-i', str(frames / '%05d.jpg'),
                        '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                        '-crf', '18', str(out)], capture_output=True, text=True)
    if r.returncode != 0:
        print('  --video: ffmpeg failed:', (r.stderr or '').strip()[-200:])
        return None
    shutil.rmtree(frames, ignore_errors=True)
    return out


def pair_clips(rows):
    """original.mp4 | fixed.mp4 -> side_by_side.mp4, frame for frame from each test's
    first step (the shorter one holds its last frame)."""
    ff, done = shutil.which('ffmpeg'), []
    sides = {}
    for t, st, det in rows:
        if t.id in CLIPS:
            sides.setdefault(clip_dir(t), {})['original' if t.original else 'fixed'] = (t, st, det)
    for d, s in sides.items():
        info = {'feature': next(iter(s.values()))[0].feature,
                'test': (s.get('fixed') or s['original'])[0].title.split(': ', 1)[-1]
                if 'fixed' not in s else s['fixed'][0].title}
        labels = set()
        for side, (t, st, det) in s.items():
            c = CLIPS[t.id]
            info[side] = {'result': st, 'detail': det, 'clip': c['path'], 'start_vbl': c['start_vbl'],
                          'state_vbl': c['state_vbl'],
                          'frames': c['frames'], 'needs_recapture': bool(CAPTURES.get(t.id, {}).get('bad'))}
            labels |= set(c['shots'])
        info['fps'] = 60
        info['shots'] = {k: {side: CLIPS[s[side][0].id]['shots'].get(k) for side in s} for k in sorted(labels)}
        d.mkdir(parents=True, exist_ok=True)
        (d / 'clip.json').write_text(json.dumps(info, indent=1), encoding='utf-8')
    for t, _, _ in rows:
        if t.original or t.manual:
            continue
        d = clip_dir(t)
        a, b = d / 'original.mp4', d / 'fixed.mp4'
        if not (ff and a.exists() and b.exists()):
            continue
        out = d / 'side_by_side.mp4'
        r = subprocess.run([ff, '-y', '-loglevel', 'error', '-i', str(a), '-i', str(b), '-filter_complex',
                            '[0:v]tpad=stop=-1:stop_mode=clone[a];[1:v]tpad=stop=-1:stop_mode=clone[b];'
                            '[a][b]hstack=inputs=2:shortest=1[v]', '-map', '[v]', '-c:v', 'libx264',
                            '-pix_fmt', 'yuv420p', '-crf', '20', '-frames:v',
                            str(max(_frames(a), _frames(b))), str(out)], capture_output=True, text=True)
        if r.returncode == 0:
            done.append(out)
        else:
            print('side by side failed:', (r.stderr or '').strip()[-200:])
    return done


def _frames(mp4):
    probe = shutil.which('ffprobe')
    if not probe:
        return 1200
    r = subprocess.run([probe, '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries',
                        'stream=nb_read_packets', '-of', 'csv=p=0', str(mp4)], capture_output=True, text=True)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return 1200


def side_by_side(rows, shots, out_dir):
    """For each test with a run on the original game, one picture per test: every
    screenshot label a row, the original game's on the left, the fix's on the
    right. -> {test id: path} (both runs get the path)."""
    from PIL import Image, ImageDraw
    by_id = {t.id: t for t, _, _ in rows}
    out = {}
    for t, _, _ in rows:
        if t.original or t.id not in shots:
            continue
        twin = next((o for o in by_id.values() if o.original and o.feature == t.feature
                     and o.title.split(': ', 1)[-1] == t.title), None)
        if twin is None or twin.id not in shots:
            continue
        a, b = shots[twin.id], shots[t.id]
        labels = [k for k in b if k in a and a[k].exists() and b[k].exists()]
        if not labels:
            continue
        ims = [(Image.open(a[k]), Image.open(b[k])) for k in labels]
        w = max(x.width for x, _ in ims)
        h = max(x.height for x, _ in ims)
        bar = 28
        sheet = Image.new('RGB', (2 * w + 10, len(ims) * (h + bar) + bar), 'white')
        d = ImageDraw.Draw(sheet)
        d.text((8, 6), f'{t.feature}: {t.title}', fill='black')
        for i, (k, (x, y)) in enumerate(zip(labels, ims)):
            top = bar + i * (h + bar)
            d.text((8, top + 6), f'{k}  -  {twin.title.split(":")[0]}', fill='black')
            d.text((w + 18, top + 6), f'{k}  -  with {t.feature}', fill='black')
            sheet.paste(x, (0, top + bar))
            sheet.paste(y, (w + 10, top + bar))
        out_dir.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r'[^a-z0-9]+', '-', f'{t.feature} {t.title}'.lower()).strip('-')[:80]
        path = out_dir / f'{slug}.png'
        sheet.save(path)
        out[t.id] = out[twin.id] = path
    return out


def report(rows, secs, pictures=None):
    pictures = pictures or {}
    order = {'FAIL': 0, 'ERROR': 1, 'PASS': 2, 'MANUAL': 3}
    rows.sort(key=lambda x: (x[0].feature, order.get(x[1], 9)))
    counts = {}
    for _, st, _ in rows:
        counts[st] = counts.get(st, 0) + 1
    md = ['# Autotest results', '',
          f'{len(rows)} tests in {secs / 60:.1f} min: ' + ', '.join(f'{v} {k}' for k, v in sorted(counts.items())),
          '', '| Feature | Test | Result | Detail | Pictures |', '|---|---|---|---|---|']
    for t, st, d in rows:
        d = d.replace('|', '/').replace('\n', ' ')
        pic = pictures.get(t.id)
        pic = f'[side by side]({pic.relative_to(WORK).as_posix()})' if pic else ''
        cap = CAPTURES.get(t.id)
        if cap and cap['bad']:
            pic += f" needs recapture ({cap['bad'][0]['bad']}{', PC locked' if cap['locked'] else ''})"
        md.append(f'| {t.feature} | {t.title} | {st} | {d} | {pic} |')
    (WORK / f'{REPORT_NAME}.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    (WORK / f'{REPORT_NAME}.json').write_text(json.dumps(
        [{'feature': t.feature, 'test': t.title, 'id': t.id, 'result': st, 'detail': d,
          'pictures': str(pictures[t.id]) if t.id in pictures else None,
          'clip': CLIPS.get(t.id), 'sound': SOUND.get(t.id), 'shots': SHOTS.get(t.id), 'captures': CAPTURES.get(t.id),
          'needs_recapture': bool(CAPTURES.get(t.id, {}).get('bad'))} for t, st, d in rows],
        indent=1), encoding='utf-8')
    redo = sorted(t.id for t, _, _ in rows if CAPTURES.get(t.id, {}).get('bad'))
    if redo:
        old = json.loads(RECAPTURE.read_text(encoding='utf-8')) if RECAPTURE.exists() else []
        RECAPTURE.write_text(json.dumps(sorted(set(old) | set(redo)), indent=1), encoding='utf-8')
        print(f'{len(redo)} test(s) with rejected pictures queued in {RECAPTURE} '
              '(run.py --recapture redoes them; their checks stand)')
    for t, st, d in rows:
        if st in ('FAIL', 'ERROR'):
            print(f'{st:6} {t.id}\n       {d[:500]}')
    print('\n' + '\n'.join(md[:3]))
    print(f'report: {WORK / (REPORT_NAME + ".md")}')


if __name__ == '__main__':
    main()
