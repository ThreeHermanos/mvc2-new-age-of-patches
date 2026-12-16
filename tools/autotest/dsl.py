"""The test-writing side of tools/autotest: game addresses, inputs and checks.

A test is a function that gets a Script, adds steps (inputs, waits, memory
reads), and registers checks that run on the results once Flycast is done:

    @test('custom_combo', 'starting it costs one bar', features=['custom_combo'],
          p1='ryu+ken+akuma', p2='ryu+ken+akuma')
    def _(s):
        s.meter(0, bars=3)                     # side 1: three bars, infinite off
        s.snap('before', bars=s.bars(0))
        s.p1.motion('63214', 'LP', 'HP')       # half circle back + LP+HP
        s.wait(60)
        s.snap('after', bars=s.bars(0))
        s.check('one bar spent', lambda r: r.eq(r['after.bars'], r['before.bars'] - 1))

Steps run in the emulator (tools/autotest/runner.lua), frame by frame. Values
are Lua expressions over memory, made by the helpers here (Fields, s.bars ...).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Callable

# --- Game addresses (docs/memory-layout.md, web/src/memory/data.ts) ---------
PL_WORK, PL_SIZE = 0x8C268340, 0x5A4     # 6 character structs: P1 1st, P2 1st, P1 2nd ...
VS = 0x8C2895F0                          # vs_sys_work: +0 fight step (4 = fighting)
VS_STOP = VS + 6                         # game stopped (super flash)
# Turbo (s_play.c play_move): every speed_rate screen frames the game runs two logic
# frames on one pad reading (6, 4 or 2 by the speed setting, 0 = none); speed_cnt
# counts down to it. A state load restores both, so tests from one state see the
# same doubled frames; s.sync_speed() lines a test up with them.
SPEED_RATE = VS + 0x30
SPEED_CNT = VS + 0x31
VS_COMBO = VS + 0x4E                     # combo hits on screen
METER_FILL = 0x8C289646                  # u16 per side, 144 a bar
METER_LEVEL = 0x8C28964A                 # u8 per side: bars
GS_PTR = 0x8C26823C                      # *GS_PTR = the game struct; +0xAA infinite gauge
TRAINING = 0x8C212CCC                    # training settings: +13 infinite gauge
GAME_TIMER = 0x8C26825C                  # game frames
BAR = 144

# Character struct fields: name -> (offset, type)
FIELDS = {
    'be': (0x000, 'u8'), 'type': (0x001, 'u8'), 'r0': (0x004, 'u8'), 'r1': (0x005, 'u8'),
    'r2': (0x006, 'u8'), 'r3': (0x007, 'u8'),
    'x': (0x034, 'f32'), 'y': (0x038, 'f32'), 'vx': (0x05C, 'f32'), 'vy': (0x060, 'f32'),
    'visible': (0x12C, 'u8'),
    'atck_flag': (0x19C, 'u8'), 'hitstop': (0x1A0, 'u8'),
    'act': (0x1D0, 'u8'), 'old_act': (0x1D1, 'u8'), 'dir': (0x1D2, 'u8'),
    'jump_atk_cnt': (0x1D6, 'u8'), 'jump_hit_flag': (0x1D7, 'u8'), 'sjump_cnt': (0x1D8, 'u8'),
    'air_jump_cnt': (0x1D9, 'u8'), 'guard_timer': (0x1DE, 'u8'),
    'stun': (0x1E1, 'u8'), 'dizzy_timer': (0x1E4, 's16'), 'down_timer': (0x1E6, 's16'),
    'stance': (0x1F9, 'u8'), 'sjump': (0x1FC, 'u8'), 'wall_flag': (0x1FD, 'u8'),
    'speed_up': (0x200, 'u8'), 'fly': (0x201, 'u8'), 'armor': (0x202, 'u8'),
    'dizzy': (0x233, 'u8'), 'hyper_stop': (0x248, 'u8'), 'team_type': (0x255, 'u8'),
    'combo_cnt': (0x260, 's16'), 'combo_damage': (0x27C, 's16'),
    'held': (0x340, 'u16'), 'lever': (0x34A, 'u16'), 'new': (0x348, 'u16'),
    'speed_up_timer': (0x3EA, 's16'),
    'team_no': (0x411, 'u8'), 'health': (0x420, 's16'), 'red': (0x424, 's16'),
    'entry': (0x4BC, 'u8'),
}

# Game buttons as the game records them (+0x340): universal_cancel.py.
GAME_BITS = {'LP': 0x0200, 'HP': 0x0100, 'LK': 0x0040, 'HK': 0x0020, 'A1': 0x0080, 'A2': 0x0010,
             'START': 0x8000}

# The pad: Dreamcast buttons (Flycast's DC_BTN_*) or trigger axes, per game button,
# as the game's default button layout has them. `run.py --calibrate` checks this
# against the running game. MvC2 has four attack buttons: a medium is a light
# pressed again in a chain (LP, LP = jab, medium punch).
DC = {'C': 0x0001, 'B': 0x0002, 'A': 0x0004, 'START': 0x0008, 'Z': 0x0100, 'Y': 0x0200,
      'X': 0x0400, 'D': 0x0800}
PAD_MAP = {'LP': {'btn': DC['X']}, 'HP': {'btn': DC['Y']}, 'LK': {'btn': DC['A']},
           'HK': {'btn': DC['B']}, 'A1': {'axis': 5}, 'A2': {'axis': 6},
           'START': {'btn': DC['START']}}


def slot_base(slot: int) -> int:
    return PL_WORK + slot * PL_SIZE


def slot_of(side: int, member: int) -> int:
    """side 0/1, member 0 point .. 2 (the starting order)."""
    return member * 2 + side


def read_expr(addr_expr: str, typ: str) -> str:
    fn = {'u8': 'u8', 's8': 's8', 'u16': 'u16', 's16': 's16', 'u32': 'u32', 's32': 's32',
          'f32': 'f32'}[typ]
    return f'{fn}({addr_expr})'


class Char:
    """Fields of one character: a fixed struct (slot) or a side's current point."""

    def __init__(self, slot: int | None = None, side: int | None = None):
        self.slot, self.side = slot, side

    def base(self) -> str:
        if self.slot is not None:
            return f'0x{slot_base(self.slot):08X}'
        return f'PT({self.side})'

    def addr(self, off: int) -> str:
        return f'({self.base()}+0x{off:X})'

    def __getattr__(self, name):
        if name in FIELDS:
            off, typ = FIELDS[name]
            return read_expr(self.addr(off), typ)
        raise AttributeError(name)

    def field(self, off: int, typ: str = 'u8') -> str:
        return read_expr(self.addr(off), typ)


def nz(expr: str) -> str:
    """1 if the expression is not 0, else 0."""
    return f'(({expr})~=0 and 1 or 0)'


def lua(v) -> str:
    """Python value -> Lua literal."""
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if v is None:
        return 'nil'
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return '"' + v.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    if isinstance(v, (list, tuple)):
        return '{' + ', '.join(lua(x) for x in v) + '}'
    if isinstance(v, dict):
        parts = []
        for k, x in v.items():
            key = k if re.fullmatch(r'[A-Za-z_]\w*', k) and k not in ('until', 'end') else f'[{lua(k)}]'
            parts.append(f'{key} = {lua(x)}')
        return '{' + ', '.join(parts) + '}'
    raise TypeError(type(v))


# --- Inputs -------------------------------------------------------------------
class Pad:
    """One controller (port 1 = side 1). Directions are numpad, 6 = toward the way
    the side's point faces when the input starts."""

    def __init__(self, script: 'Script', port: int):
        self.s, self.port = script, port

    def seq(self, entries, wait=True):
        """entries: [(dir, [buttons], vblanks)]"""
        seq = [{'d': d, 'b': list(b), 'n': n} for d, b, n in entries]
        self.s.steps.append({'op': 'seq', 'port': self.port, 'seq': seq, 'async': not wait})
        return self

    def raw(self, entries, wait=True):
        """A recorded pad: entries [(mask, vblanks)], mask in Flycast's button bits
        (pressed = 1; record_play.lua's b1 column is the inverse), as pressed: absolute
        directions, not turned by the facing."""
        seq = [{'d': 5, 'b': [], 'n': n, 'raw': mask} for mask, n in entries]
        self.s.steps.append({'op': 'seq', 'port': self.port, 'seq': seq, 'async': not wait})
        return self

    def pick(self, cond: str, yes, no, label='pick', wait=True):
        """Play `yes` if the Lua condition holds on this frame, else `no` (both
        [(dir, [buttons], vblanks)]). The choice is logged as a note: 'pick <label> yes'."""
        conv = lambda e: [{'d': d, 'b': list(b), 'n': n} for d, b, n in e]
        self.s.steps.append({'op': 'pick', 'port': self.port, 'cond': cond, 'label': label,
                             'yes': conv(yes), 'no': conv(no), 'async': not wait})
        return self

    def press(self, *buttons, frames=3, d=5):
        return self.seq([(d, buttons, frames)])

    def motion(self, dirs: str, *buttons, step=2, hold=3):
        """A command: each direction for `step` vblanks, the buttons with the last."""
        e = [(int(c), [], step) for c in dirs]
        last = e[-1][0] if e else 5
        e.append((last, list(buttons), hold))
        return self.seq(e)

    def hold(self, d=5, *buttons, track=False):
        """Hold a direction (and buttons) until release() or the next hold. Plain: 6 and
        4 stay as the point faced when the hold began, even after a cross-over.
        track=True: 6 and 4 are toward and away from the other side's point on every
        frame, switching the frame they cross over."""
        step = {'op': 'hold', 'port': self.port, 'dir': d, 'btn': list(buttons)}
        if track:
            step['track'] = True
        self.s.steps.append(step)
        return self

    def guard(self, kind='crouch', track=True):
        """Guard as a player would: hold down-back ('crouch') or back ('stand'), with
        back away from the opponent's point on every frame (track=True), so a
        cross-over is blocked. track=False is a plain hold(1) / hold(4)."""
        return self.hold({'crouch': 1, 'stand': 4}[kind], track=track)

    def release(self):
        self.s.steps.append({'op': 'release', 'port': self.port})
        return self

    def walk_until(self, cond: str, d=6, timeout=300):
        self.hold(d)
        self.s.until(cond, timeout, f'walk until {cond}')
        self.release()
        return self

    def dash(self):
        """Forward dash: double tap forward."""
        return self.seq([(6, [], 2), (5, [], 2), (6, [], 2), (5, [], 1)])

    def jump(self, d=8, frames=3):
        return self.seq([(d, [], frames), (5, [], 1)])

    def super_jump(self, d=8):
        return self.seq([(2, [], 3), (d, [], 3), (5, [], 1)])


# --- Results ------------------------------------------------------------------
class Results(dict):
    """Snaps as 'name.key' -> value; watches as name -> list of (vbl, gframe, {key: v})."""

    def __init__(self):
        super().__init__()
        self.watches: dict[str, list] = {}
        self.marks: dict[str, tuple] = {}
        self.errors: list[str] = []
        self.notes: list[str] = []
        self.detail: list[str] = []
        self.shots: dict[str, str] = {}             # s.shot label -> PNG file name
        self.clip: dict | None = None               # --video: CLIP line (dir, start_vbl, start_gframe, frames)
        self.clip_shots: dict[str, int] = {}        # --video: s.shot label -> clip frame (1-based)

    def series(self, watch: str, key: str):
        """[(vbl, gframe, value)] each time `key` changed (or any key of the watch did)."""
        return [(v, g, d[key]) for v, g, d in self.watches.get(watch, [])]

    def values(self, watch: str, key: str):
        out, last = [], object()
        for _, _, d in self.watches.get(watch, []):
            if d[key] != last:
                out.append(d[key])
                last = d[key]
        return out

    def drops(self, watch: str, key: str):
        """The decreases of a numeric value, in order (e.g. damage per hit)."""
        vals = [x for x in self.values(watch, key) if isinstance(x, (int, float))]
        return [a - b for a, b in zip(vals, vals[1:]) if b < a]

    def __missing__(self, key):
        return None

    def col(self, watch: str, key: str):
        """[(vbl, value)] for every logged row of a watch."""
        return [(v, d.get(key)) for v, _, d in self.watches.get(watch, [])]

    def first(self, watch: str, key: str, pred, after=None):
        """The vbl of the first row whose `key` satisfies pred (after vbl `after`)."""
        for v, x in self.col(watch, key):
            if (after is None or v >= after) and x is not None and pred(x):
                return v
        return None

    def peaks(self, watch: str, key: str, floor=1.0):
        """Local maxima of a value above `floor` (e.g. the tops of jumps)."""
        vals = [x for _, x in self.col(watch, key) if isinstance(x, (int, float))]
        out = []
        for i in range(1, len(vals) - 1):
            if vals[i] > floor and vals[i] >= vals[i - 1] and vals[i] > vals[i + 1]:
                out.append(vals[i])
        return out

    def max_step(self, watch: str, key: str):
        """Largest change of a value between two screen frames."""
        rows = [(v, x) for v, x in self.col(watch, key) if isinstance(x, (int, float))]
        best = 0.0
        for (v1, a), (v2, b) in zip(rows, rows[1:]):
            if v2 > v1:
                best = max(best, abs(b - a) / (v2 - v1))
        return best

    def say(self, msg):
        self.detail.append(msg)
        return True

    # Comparisons that also say what was expected and what was seen.
    def _r(self, ok, what, expected, seen):
        self.detail.append(f'{what}: expected {expected}, saw {seen}')
        return bool(ok)

    def eq(self, seen, expected, what='value'):
        return self._r(seen is not None and seen == expected, what, expected, seen)

    def ne(self, seen, other, what='value'):
        return self._r(seen is not None and seen != other, what, f'not {other}', seen)

    def ge(self, seen, low, what='value'):
        return self._r(seen is not None and seen >= low, what, f'>= {low}', seen)

    def le(self, seen, high, what='value'):
        return self._r(seen is not None and seen <= high, what, f'<= {high}', seen)

    def between(self, seen, low, high, what='value'):
        return self._r(seen is not None and low <= seen <= high, what, f'{low}..{high}', seen)

    def true(self, cond, what, expected, seen):
        return self._r(cond, what, expected, seen)


def num(s: str):
    if s in ('nil', 'err'):
        return None
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return s


# --- Script -------------------------------------------------------------------
@dataclass
class Check:
    name: str
    fn: Callable


class Script:
    def __init__(self):
        self.steps: list[dict] = []
        self.checks: list[Check] = []
        self.p1, self.p2 = Pad(self, 1), Pad(self, 2)
        self.c = [Char(slot=i) for i in range(6)]          # fixed structs
        self.pt = [Char(side=0), Char(side=1)]             # each side's point
        self.syms: dict[str, int] = {}                     # build layout (piece -> address)
        self.original = False                              # running on the original game

    # memory expressions
    def bars(self, side: int) -> str:
        return f'u8(0x{METER_LEVEL + side:08X})'

    def fill(self, side: int) -> str:
        return f'u16(0x{METER_FILL + side * 2:08X})'

    def sym(self, name: str) -> int:
        if name not in self.syms:
            raise KeyError(f'piece {name} is not in this build\'s layout.txt')
        return self.syms[name]

    def dist(self) -> str:
        return f'math.abs({self.pt[0].x}-{self.pt[1].x})'

    # steps
    def wait(self, n: int):
        self.steps.append({'op': 'wait', 'n': n})

    def wait_game(self, n: int):
        self.steps.append({'op': 'wait_game', 'n': n})

    def until(self, cond: str, timeout=600, label=None):
        self.steps.append({'op': 'until', 'cond': cond, 'timeout': timeout, 'label': label or cond})

    def poke(self, addr: int, size, value):
        self.steps.append({'op': 'poke', 'addr': addr, 'size': size, 'value': value})

    def pin(self, addr: int, size, value):
        self.steps.append({'op': 'pin', 'addr': addr, 'size': size, 'value': value})

    def unpin(self, addr: int):
        self.steps.append({'op': 'unpin', 'addr': addr})

    def snap(self, name: str, **exprs):
        self.steps.append({'op': 'snap', 'name': name, 'exprs': [[k, v] for k, v in exprs.items()]})

    def watch(self, name: str, **exprs):
        self.steps.append({'op': 'watch', 'name': name, 'exprs': [[k, v] for k, v in exprs.items()]})

    def unwatch(self, name: str):
        self.steps.append({'op': 'unwatch', 'name': name})

    def mark(self, name: str):
        self.steps.append({'op': 'mark', 'name': name})

    def note(self, text: str):
        self.steps.append({'op': 'note', 'text': text})

    def touch(self, path: str):
        """Write a file on this frame (its vblank inside): a marker for a tool watching the game
        in real time (record_sound.py, the game's sound for a clip)."""
        self.steps.append({'op': 'touch', 'path': str(path).replace('\\', '/')})

    def shot(self, label: str):
        """A screenshot of the game now (Flycast is paused for it, so it is a few
        frames after this step). Labels are words: [A-Za-z0-9_-]. A test that also
        runs on the original game gets the two side by side in the report."""
        if not re.fullmatch(r'[A-Za-z0-9_-]+', label):
            raise ValueError(f'shot label {label!r}: letters, digits, _ and - only')
        self.steps.append({'op': 'shot', 'label': label})

    def punish(self, pad, candidates, left: str | None = None, fallback=None, dist: str | None = None,
               name: str = 'choice', wait: bool = True, lag: int = 0):
        """Choose the follow-up at run time, on the frame this step runs, and start it
        that same frame (README: "Choosing the follow-up at run time").

        candidates: [{'name', 'seq': [(dir, [buttons], vblanks)], 'startup': frames,
          'reach': distance, or {'stand': d, 'crouch': d, 'air': d} (into the other
              side's hurt box in that stance; a stance left out: no reach there),
          'beats': guards it gets through: ['stand'] for a low, ['crouch'] for an
              overhead, ['stand', 'crouch'] for a throw, ['any']; default none (a mid),
          'approach': None, {'kind': 'dash', 'seq': [...], 'frames': n, 'dist': d}
              (its inputs, the frames from them to the move's first press, the
              distance it covers by then), or {'kind': 'walk', 'speed': d per frame,
              'timeout': frames} (forward until the move reaches, then the move)}]
        Distances are in the units of `dist` (default s.dist(): the two points).
        left: a Lua expression for the frames from this one to the other side's first
          free frame, or None for no limit (a guard held in one stance). Expressions
          can use VBL() and MARKS.<mark>.
        lag: the frames a press takes to reach the game (2 with the turbo off).
        The runner reads the other side's guard (action 0x12) and stance (+0x1F9),
        keeps the candidates that reach, get through that guard and are active in
        time (lag + approach frames + startup <= left), and takes the soonest active,
        then one without an approach, then the longer reach. If none fits, the steps
        `fallback(s)` adds run instead. Results: r['<name>.index'] (1-based, 0 = the
        fallback), .dist, .left, .guard, .frames; the log has every verdict."""
        def seq(entries):
            return [{'d': d, 'b': list(b), 'n': n} for d, b, n in entries]

        def reach(v):
            return {k: float(x) for k, x in v.items()} if isinstance(v, dict) else float(v)

        cands = []
        for c in candidates:
            ap = c.get('approach')
            if ap:
                ap = dict(ap)
                if 'seq' in ap:
                    ap['seq'] = seq(ap['seq'])
            cands.append({'name': c['name'], 'startup': int(c['startup']), 'reach': reach(c['reach']),
                          'seq': seq(c['seq']), 'beats': list(c.get('beats') or []), 'approach': ap})
        fb = []
        if fallback:
            outer, self.steps = self.steps, fb
            try:
                fallback(self)
            finally:
                self.steps = outer
        port = pad.port if hasattr(pad, 'port') else int(pad)
        other = self.pt[1] if port == 1 else self.pt[0]
        self.steps.append({'op': 'punish', 'port': port, 'cands': cands, 'left': left,
                           'dist': dist or self.dist(), 'fallback': fb, 'name': name,
                           'async': not wait, 'lag': int(lag),
                           'opp_act': other.act, 'opp_stance': other.field(0x1F9)})

    def clip_start(self):
        """--video: film from here (by default a test is filmed from its first step,
        or from its checkpoint). The clip's frame k is the screen at vblank
        start_vbl + k - 1 (report.json gives start_vbl)."""
        self.steps.append({'op': 'clip_start'})

    def clip_stop(self):
        """--video: stop filming here (by default the clip runs to the test's end)."""
        self.steps.append({'op': 'clip_stop'})

    def sync_speed(self, timeout=10):
        """Wait for the screen frame just after a doubled (turbo) frame, so the
        screen frames after this line up with the game's frames the same way every
        time. Does nothing when the game runs at normal speed."""
        self.until(f'u8(0x{SPEED_RATE:08X})==0 or u8(0x{SPEED_CNT:08X})==u8(0x{SPEED_RATE:08X})',
                   timeout, 'just after a turbo frame')

    def checkpoint(self, name: str = 'checkpoint', keep: bool = False, settle: int | None = None):
        """Save the game here once; later tests skip to it. The first test in a
        session to reach a checkpoint saves a state there (Flycast's state slot on
        disk; the fight's start stays in the memory slot) and loads it straight back,
        so it carries on from the saved frame like the others. Every later test in
        the session whose steps up to here are the same loads that state instead of
        playing them. The steps before it that set up the runner (watch, unwatch,
        pin, unpin, hold, release) are set up again; inputs, waits and pokes are in
        the state. Snaps and marks can't come before a checkpoint (only the saving
        test would log them). The game runs on for a few frames while Flycast saves
        (the key goes through the window), so put it where that doesn't matter: a
        character lying down, say, not mid-combo. run.py runs the tests that share a
        checkpoint one after another.

        keep: every test sharing it gets what the saving test logged before it, as if it had
        played those frames itself: watch rows, marks and notes (run.py shifts them onto the
        loading test's screen frames), so its log runs from its first frame. Marks may then
        come before it (snaps still can't). A test may have more than one checkpoint: one that
        loads skips to the last of its own that is saved.

        settle: the game frames from this step to where every test carries on, the saving
        one too (the save lands a frame or two after the step). Nothing may play on either
        port (a sequence) here, and the inputs held stay as they are until then; a test
        without the checkpoint waits the same frames (s.wait(settle))."""
        bad = [st['op'] for st in self.steps if st['op'] in (('snap',) if keep else ('snap', 'mark'))]
        if bad:
            raise ValueError(f'{bad[0]} before a checkpoint: only the test that saves it would log it')
        key = hashlib.sha1(json.dumps([name, keep, settle, self.steps], sort_keys=True).encode()).hexdigest()[:12]
        step = {'op': 'checkpoint', 'name': name, 'key': key}
        if keep:
            step['keep'] = True
        if settle is not None:
            step['settle'] = int(settle)
        self.steps.append(step)

    def check(self, name: str, fn: Callable):
        self.checks.append(Check(name, fn))

    # common set-ups
    def neutral(self, timeout=600):
        """Both points standing and free to act, the game not stopped."""
        self.until(f'u8(0x{VS:08X})==4 and u8(0x{VS_STOP:08X})==0 and '
                   f'{self.pt[0].act}<=1 and {self.pt[1].act}<=1 and '
                   f'{self.pt[0].hitstop}==0 and {self.pt[1].hitstop}==0', timeout, 'neutral')

    def meter(self, side: int, bars: int, fill: int = 0, infinite=False):
        """Set a side's meter and turn Training's infinite gauge off (or on)."""
        self.poke(TRAINING + 13, 8, 1 if infinite else 0)
        self.steps.append({'op': 'poke_gs', 'off': 0xAA, 'value': 1 if infinite else 0})
        self.poke(METER_LEVEL + side, 8, bars)
        self.poke(METER_FILL + side * 2, 16, fill)

    def close_in(self, gap=60.0, timeout=300, port=1):
        """Walk a side's point toward the other until they are `gap` apart, or as close
        as the push boxes allow (two Ryus: 80)."""
        self.steps.append({'op': 'approach', 'port': port, 'gap': gap, 'timeout': timeout})

    def place(self, x1: float, x2: float):
        """Put the two points at x1, x2 (on the ground)."""
        self.poke_f(self.pt_addr(0, 0x34), x1)
        self.poke_f(self.pt_addr(1, 0x34), x2)

    def pt_addr(self, side, off):
        return ('PT', side, off)

    def poke_f(self, addr, value):
        if isinstance(addr, tuple):
            _, side, off = addr
            self.steps.append({'op': 'poke_pt', 'side': side, 'off': off, 'size': 'f', 'value': value})
        else:
            self.poke(addr, 'f', value)

    def health(self, side: int, value: int = 144):
        self.steps.append({'op': 'poke_pt', 'side': side, 'off': 0x420, 'size': 16, 'value': value})
        self.steps.append({'op': 'poke_pt', 'side': side, 'off': 0x424, 'size': 16, 'value': value})


# --- Registry -----------------------------------------------------------------
@dataclass
class Test:
    feature: str
    title: str
    fn: Callable | None
    features: list[str]
    p1: str = 'ryu+ken+akuma'
    p2: str = 'ryu+ken+akuma'
    manual: str | None = None            # reason it can't run automatically
    priority: bool = False
    timeout: int = 1800                  # vblanks for the whole test
    isolate: bool = False                # a boot of its own (it changes the teams, say)
    preround: bool = False               # hold forward on side 1 during the round intro
    original: bool = False               # the twin run on the original game (no features)
    tags: list[str] = field(default_factory=list)

    @property
    def id(self):
        return f'{self.feature}::{self.title}'

    def build_key(self):
        return (tuple(sorted(self.features)), self.p1, self.p2)


REGISTRY: list[Test] = []


def test(feature, title, features=None, p1='ryu+ken+akuma', p2='ryu+ken+akuma', manual=None,
         priority=False, timeout=1800, isolate=False, preround=False, original=False):
    """A test. With original=True the same script also runs without the feature:
    the build drops the features named after it (feature, feature.<x>,
    feature.<x>=N) and keeps the rest (Flight, say, for a Flight option). With
    nothing left that is the original game (quick_start only, to boot into the
    fight): "original: <title>"; else "without <feature>: <title>". The script
    sees s.original and checks there that the old behaviour (the bug, for a fix)
    is still there, so the test is shown to tell the two apart."""
    def deco(fn):
        feats = list(features if features is not None else [feature])
        if original and not manual:
            base = [f for f in feats if f.split('=')[0].split('.')[0] != feature]
            label = 'original: ' if not base else f'without {feature}: '
            REGISTRY.append(Test(feature, label + title, fn, base, p1, p2, None, priority,
                                 timeout, isolate=isolate or preround, preround=preround,
                                 original=True))
        REGISTRY.append(Test(feature, title, None if manual else fn, feats,
                             p1, p2, manual, priority, timeout, isolate=isolate or preround,
                             preround=preround))
        return fn
    return deco


def manual(feature, title, reason, features=None):
    REGISTRY.append(Test(feature, title, None, list(features or [feature]), manual=reason))
