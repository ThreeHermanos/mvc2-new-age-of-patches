"""Custom Combo shadows' projectiles (Marvelous Mayhem): writes
patches/shadow_projectiles.patch and patches/shadow_projectiles/<character>.patch.

  python tools/shadow_projectiles.py

Part of Custom Combo (tools/custom_combo.py). The shadows repeat the character's
moves, and their hits come back through tools/custom_combo_hits.py, but a
projectile is an object of its own: the shadow went through the motion and
nothing came out. With this, each shadow throws its own.

How the game makes a projectile (1ST_READ.BIN): each one has a creation routine
in the main program (Ryu's Hadouken 0x8C0600A4, r4 = Ryu, r5 = 0 on the ground,
1 in the air) that gets an object from the allocator 0x8C044F12 and sets it up:
its frame routine (+16), its owner (+24), its type. The character's own code
(S_PLxxA-F, six identical copies) calls it through a literal when its animation
raises a flag. The object takes its place, facing and side from the owner on
its first frame (Ryu's: 0x8C0602F0 / 0x8C060372 from the owner's +0x34, +0x38,
+0x50, +0x130 ...), not when it is made. The object lists run in 0x8C045CE0
(0x8C044EF0: @(16,obj)(obj) for each object of a list), which the frame routines
call through the literals 0x8C03E0C0 and 0x8C03E95C, just before the collision
step.

This patch:

 1. Record. The character's literal for a creation routine points at a stub
    (patches/shadow_projectiles/<character>.patch) that loads the routine's
    address and goes to `record`. When the owner (r4) is a character whose
    Custom Combo is on and has shadows (custom_combo.state, custom_combo.shadows),
    `record` keeps the call: the routine, r4-r7, fr4, fr5, the frame counter, and
    which entry of the shadow history (custom_combo_draw.ring) this frame will
    be. Then the call goes on as it was.
 2. Tick. 0x8C03E0C0 / 0x8C03E95C -> `tick`: the object lists, then, unless the
    game is frozen (super flash), each kept call whose shadow k is due (k * the
    character's delay frames after it was made) is made again by `fire`: the
    character's render fields (custom_combo_draw.RANGES: place, facing, scale,
    animation) are swapped for those of that frame of the history (where the
    shadow is drawn now), the routine is called with the same arguments, the
    new object's first frame is run, and the fields are put back. Coming before
    the collision step, the shadow's projectile can hit on that frame like any.
    Dropped: when the character's Custom Combo ends (a hyper ends it), it is out
    of play, the round is over, the history no longer holds that frame, or the
    character wasn't visible then.
 3. Mark. After their first frames, each object the shadow's call took from the
    free list (up to CHAIN, and any those took in their first frame) gets the
    shadow's number k (1 the nearest) in its byte +MARK. The allocator (work_get
    0x8C044F12) clears the whole object (0x1D0 bytes) each time it hands one out,
    so the character's own projectiles and every other object read 0 there. +0x114
    to +0x12B is a field the game never uses (unk_114 in the decompilation, which
    rebuilds 1ST_READ.BIN byte for byte; no code on the disc, 1ST_READ.BIN or any
    S_PLxxA.BIN, loads 0x115-0x117 as an offset). tools/custom_combo_hits.py reads
    it when the projectile hits: shadow k's damage is scaled as its body hits are.
    An object a projectile makes later in its flight isn't marked (full damage).

The projectile's owner stays the character: its hits are the character's (the
combo's damage scaling, meter, the combo counter), with the shadow's own damage
scaling on top (step 3). Only the character's own body hits are
replayed by tools/custom_combo_hits.py, so a projectile's hit isn't doubled.

Characters: find_creators() picks each Custom Combo character's projectile
routines from the code: a routine the character's code refers to, that gets an
object from the allocator, whose code puts an object on a hit list (0x8C045748:
it can hit; dust and flashes don't), and that takes nothing but r4-r7 / fr4 /
fr5. A short routine whose hit-list literal lies past the next routine (Sentinel's
Rocket Punch, 0x8C0A9AB4) counts when the handler it installs is one the
character's other kept routines install (handler_of). Left out: a projectile
tied to its owner (tethered): each frame one of its states ends it unless the
owner is still in the move (owner +0x159, Iron Man's Unibeam at 0x8C0A7E78), and
it takes the owner's place, so a shadow's copy would sit on the character's own
and add nothing. A character's patch is a stub per routine and the literal edits
in its six code copies. Characters with none found: Captain America, Ruby Heart
(theirs hit some other way), Cammy, Colossus.

Not a feature of its own: the patches are part of Custom Combo's (custom_combo.core
and custom_combo.<character>; see custom_combo.write_features()).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm, slug  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402
import char_table  # noqa: E402
import custom_combo  # noqa: E402
from custom_combo_draw import RANGES, ESIZE, RING, RINGB, HDR, CHARS, STRIDE, COUNT, FRAME  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
LOAD = 0x8C010000
OUT = ROOT / 'patches'
NAME = 'shadow_projectiles'

QUEUE = 32                      # kept calls, both players together
ENTRY = 40                      # bytes each: routine, r4, r5, r6, r7, fr4, fr5, frame, history entry, next shadow
OBJLIST = 0x8C045CE0            # the object lists
OBJ_LITS = (0x8C03E0C0, 0x8C03E95C)
GAMEP = 0x8C2896B0              # -> game block: +0 mode (4 = fighting), +6 frozen
CODE_LINK = 0x8CE30000          # S_PLxxA-F link address

ALLOC = 0x8C044F12             # the object allocator
FREE = 0x8C287A54              # -> the first free object; +8 the next
REGISTER = 0x8C045748          # an object enters its side's list of what can hit
CHAIN = 4                      # objects one call may make that get their first frame from the shadow
MARK = 0x117                   # an object's byte: the shadow that threw it (custom_combo_hits reads it)
ARGS = {'r4', 'r5', 'r6', 'r7', 'fr4', 'fr5'}   # what record keeps
# Routines find_creators() would keep but leaves out (none). Jin's 0x8C0B2314 (his
# 214 + LP+HP hyper) is kept: it makes the same object as his 0x8C0B2362, and a
# hyper ends Custom Combo, so the shadows never replay it. Add it here to leave it out.
EXCLUDE = set()


class _Code:
    """1ST_READ.BIN's code, read through game_files: words, and one instruction at a
    time as text in capstone's style ("mov.l r4,@(8,r15)"), which is all
    reads_first() needs. A small decoder of the standard SH-4 set, so this tool
    stays standard-library only (it runs on the player's machine when they build)."""
    BASE = 0x8C010000

    def __init__(self):
        self.data = game_files.read('1ST_READ.BIN')

    def in_bin(self, a):
        return self.BASE <= a < self.BASE + len(self.data)

    def u16(self, a):
        return struct.unpack_from('<H', self.data, a - self.BASE)[0]

    def u32(self, a):
        return struct.unpack_from('<I', self.data, a - self.BASE)[0]

    def dis_one(self, a):
        op = self.u16(a)
        return op, _decode(op, a)


_ZERO = {0x0009: 'nop', 0x000B: 'rts', 0x0008: 'clrt', 0x0018: 'sett', 0x0019: 'div0u',
         0x0028: 'clrmac', 0x001B: 'sleep', 0x002B: 'rte', 0x0048: 'clrs', 0x0058: 'sets'}
_SYS = {0x0: 'mach', 0x1: 'macl', 0x2: 'pr', 0x5: 'fpul', 0x6: 'fpscr'}
_G2 = {0: ('mov.b', 'rm,@rn'), 1: ('mov.w', 'rm,@rn'), 2: ('mov.l', 'rm,@rn'),
       4: ('mov.b', 'rm,@-rn'), 5: ('mov.w', 'rm,@-rn'), 6: ('mov.l', 'rm,@-rn'),
       7: ('div0s', 'rm,rn'), 8: ('tst', 'rm,rn'), 9: ('and', 'rm,rn'), 0xA: ('xor', 'rm,rn'),
       0xB: ('or', 'rm,rn'), 0xC: ('cmp/str', 'rm,rn'), 0xD: ('xtrct', 'rm,rn'),
       0xE: ('mulu.w', 'rm,rn'), 0xF: ('muls.w', 'rm,rn')}
_G3 = {0: 'cmp/eq', 2: 'cmp/hs', 3: 'cmp/ge', 4: 'div1', 5: 'dmulu.l', 6: 'cmp/hi', 7: 'cmp/gt',
       8: 'sub', 0xA: 'subc', 0xB: 'subv', 0xC: 'add', 0xD: 'dmuls.l', 0xE: 'addc', 0xF: 'addv'}
_G4 = {0x00: 'shll', 0x01: 'shlr', 0x04: 'rotl', 0x05: 'rotr', 0x08: 'shll2', 0x18: 'shll8',
       0x28: 'shll16', 0x09: 'shlr2', 0x19: 'shlr8', 0x29: 'shlr16', 0x10: 'dt', 0x11: 'cmp/pz',
       0x15: 'cmp/pl', 0x20: 'shal', 0x21: 'shar', 0x24: 'rotcl', 0x25: 'rotcr'}
_G6 = {0: ('mov.b', '@rm,rn'), 1: ('mov.w', '@rm,rn'), 2: ('mov.l', '@rm,rn'), 3: ('mov', 'rm,rn'),
       4: ('mov.b', '@rm+,rn'), 5: ('mov.w', '@rm+,rn'), 6: ('mov.l', '@rm+,rn'), 7: ('not', 'rm,rn'),
       8: ('swap.b', 'rm,rn'), 9: ('swap.w', 'rm,rn'), 0xA: ('negc', 'rm,rn'), 0xB: ('neg', 'rm,rn'),
       0xC: ('extu.b', 'rm,rn'), 0xD: ('extu.w', 'rm,rn'), 0xE: ('exts.b', 'rm,rn'),
       0xF: ('exts.w', 'rm,rn')}
_GF = {0: ('fadd', 'frm,frn'), 1: ('fsub', 'frm,frn'), 2: ('fmul', 'frm,frn'), 3: ('fdiv', 'frm,frn'),
       4: ('fcmp/eq', 'frm,frn'), 5: ('fcmp/gt', 'frm,frn'), 6: ('fmov', '@(r0,rm),frn'),
       7: ('fmov', 'frm,@(r0,rn)'), 8: ('fmov', '@rm,frn'), 9: ('fmov', '@rm+,frn'),
       0xA: ('fmov', 'frm,@rn'), 0xB: ('fmov', 'frm,@-rn'), 0xC: ('fmov', 'frm,frn'),
       0xE: ('fmac', 'fr0,frm,frn')}
_GFD = {0x0: ('fsts', 'fpul,frn'), 0x1: ('flds', 'frn,fpul'), 0x2: ('float', 'fpul,frn'),
        0x3: ('ftrc', 'frn,fpul'), 0x4: ('fneg', 'frn'), 0x5: ('fabs', 'frn'), 0x6: ('fsqrt', 'frn'),
        0x8: ('fldi0', 'frn'), 0x9: ('fldi1', 'frn')}


def _decode(op, a):
    """One SH-4 instruction at address a as capstone writes it; '.word 0x....' if
    this decoder doesn't know it."""
    top, n, m, lo = op >> 12, (op >> 8) & 15, (op >> 4) & 15, op & 15
    i8 = op & 0xFF
    s8 = i8 - 0x100 if i8 & 0x80 else i8

    def fill(form):
        return form.replace('frm', f'fr{m}').replace('frn', f'fr{n}') \
                   .replace('rm', f'r{m}').replace('rn', f'r{n}')
    t = None
    if top == 0:
        if op in _ZERO:
            t = _ZERO[op]
        elif lo in (4, 5, 6):
            t = f'mov.{"bwl"[lo - 4]} r{m},@(r0,r{n})'
        elif lo == 7:
            t = f'mul.l r{m},r{n}'
        elif lo in (0xC, 0xD, 0xE):
            t = f'mov.{"bwl"[lo - 0xC]} @(r0,r{m}),r{n}'
        elif lo == 0xA and m in _SYS:
            t = f'sts {_SYS[m]},r{n}'
        elif lo == 9 and m == 2:
            t = f'movt r{n}'
        elif lo == 3 and m in (0, 2):
            t = f'{"bsrf" if m == 0 else "braf"} r{n}'
    elif top == 1:
        t = f'mov.l r{m},@({lo * 4},r{n})'
    elif top == 2 and lo in _G2:
        t = '{} {}'.format(_G2[lo][0], fill(_G2[lo][1]))
    elif top == 3 and lo in _G3:
        t = f'{_G3[lo]} r{m},r{n}'
    elif top == 4:
        low = op & 0xFF
        if low in _G4:
            t = f'{_G4[low]} r{n}'
        elif lo == 2 and m in _SYS:
            t = f'sts.l {_SYS[m]},@-r{n}'
        elif lo == 6 and m in _SYS:
            t = f'lds.l @r{n}+,{_SYS[m]}'
        elif lo == 0xA and m in _SYS:
            t = f'lds r{n},{_SYS[m]}'
        elif low == 0x0B:
            t = f'jsr @r{n}'
        elif low == 0x2B:
            t = f'jmp @r{n}'
        elif lo in (0xC, 0xD):
            t = f'{"shad" if lo == 0xC else "shld"} r{m},r{n}'
    elif top == 5:
        t = f'mov.l @({lo * 4},r{m}),r{n}'
    elif top == 6:
        t = '{} {}'.format(_G6[lo][0], fill(_G6[lo][1]))
    elif top == 7:
        t = f'add #{s8},r{n}'
    elif top == 8:
        d4 = op & 15
        if n == 0:
            t = f'mov.b r0,@({d4},r{m})'
        elif n == 1:
            t = f'mov.w r0,@({d4 * 2},r{m})'
        elif n == 4:
            t = f'mov.b @({d4},r{m}),r0'
        elif n == 5:
            t = f'mov.w @({d4 * 2},r{m}),r0'
        elif n == 8:
            t = f'cmp/eq #{s8},r0'
        elif n in (9, 0xB, 0xD, 0xF):
            t = f'{ {9: "bt", 0xB: "bf", 0xD: "bt/s", 0xF: "bf/s"}[n]} {a + 4 + s8 * 2:#x}'
    elif top == 9:
        t = f'mov.w {a + 4 + i8 * 2:#x},r{n}'
    elif top in (0xA, 0xB):
        d = op & 0xFFF
        d = d - 0x1000 if d & 0x800 else d
        t = f'{"bra" if top == 0xA else "bsr"} {a + 4 + d * 2:#x}'
    elif top == 0xC:
        if n == 7:
            t = f'mova {(a & ~3) + 4 + i8 * 4:#x},r0'
        elif n in (8, 9, 0xA, 0xB):
            t = f'{ {8: "tst", 9: "and", 0xA: "xor", 0xB: "or"}[n]} #{i8},r0'
    elif top == 0xD:
        t = f'mov.l {(a & ~3) + 4 + i8 * 4:#x},r{n}'
    elif top == 0xE:
        t = f'mov #{s8},r{n}'
    elif top == 0xF:
        if lo == 0xD and m in _GFD:
            t = '{} {}'.format(_GFD[m][0], _GFD[m][1].replace('frn', f'fr{n}'))
        elif lo in _GF:
            t = '{} {}'.format(_GF[lo][0], fill(_GF[lo][1]))
    return t if t is not None else f'.word 0x{op:04x}'


_code = None


def _sh4():
    global _code
    if _code is None:
        _code = _Code()
    return _code


def is_creator(f):
    """A creation routine: within its first 24 instructions, before an rts, it loads
    the allocator's address."""
    sh4 = _sh4()
    if not (sh4.in_bin(f) and f % 2 == 0):
        return False
    a = f
    for _ in range(24):
        op = sh4.u16(a)
        if op >> 12 == 0xD:
            la = (a & ~3) + 4 + (op & 0xFF) * 4
            if sh4.in_bin(la) and sh4.u32(la) == ALLOC:
                return True
        if op == 0x000B:
            return False
        a += 2
    return False


RMW = ('add', 'addc', 'sub', 'subc', 'and', 'or', 'xor', 'neg', 'not', 'shll', 'shll2', 'shll8',
       'shll16', 'shlr', 'shlr2', 'shlr8', 'shlr16', 'shal', 'shar', 'shad', 'shld', 'rotl', 'rotr',
       'dt', 'fadd', 'fsub', 'fmul', 'fdiv', 'fneg', 'fabs', 'fmac')


def reads_first(f):
    """Registers among r0-r7 / fr4-fr7 the routine reads before writing: its arguments
    (a linear look at the code up to the first jump, call or return)."""
    import re
    sh4 = _sh4()
    regs = {f'r{i}' for i in range(8)} | {f'fr{i}' for i in range(4, 8)}
    used, written, a, stop = set(), set(), f, 0
    for _ in range(48):
        text = sh4.dis_one(a)[1].split(';')[0].strip()
        m = re.match(r'(\S+)\s*(.*)', text)
        ins, ops = m.group(1), m.group(2)
        parts = [x.strip() for x in re.split(r',(?![^()]*\))', ops) if x.strip()]
        dst = parts[-1] if len(parts) > 1 else (parts[0] if ins in RMW or ins.startswith(('cmp', 'tst')) else '')
        srcs = parts[:-1] if len(parts) > 1 else parts
        if '@' in dst or ins in RMW or ins.startswith(('cmp', 'tst')):
            srcs = srcs + [dst]
        for s in srcs:
            for r in re.findall(r'\b(f?r\d+)\b', s):
                if r in regs and r not in written:
                    used.add(r)
        if dst and '@' not in dst and re.fullmatch(r'f?r\d+', dst) and not ins.startswith(('cmp', 'tst')):
            written.add(dst)
        if ins in ('jsr', 'bsr', 'jmp', 'rts', 'bra', 'braf', 'bsrf'):
            stop = 2
        a += 2
        if stop:
            stop -= 1
            if not stop:
                break
    return used


def find_creators():
    """{id: [(routine, literal offsets in S_PLxxA-F)]}: each Custom Combo character's
    projectiles. A routine counts if the code that follows it (to the next creation
    routine) puts an object on a hit list (it can hit), and it takes nothing but
    r4-r7 / fr4 / fr5 (what record keeps; record and the stub use r0-r3)."""
    import custom_combo as cc
    refs = {}
    for i in cc.IDS:
        p = game_files.read(f'S_PL{i:02X}A.BIN')
        for o in range(0, len(p) - 3, 4):
            v = struct.unpack_from('<I', p, o)[0]
            if 0x8C010000 <= v < 0x8C200000 and is_creator(v):
                refs.setdefault(i, {}).setdefault(v, []).append(o)
    sh4 = _sh4()
    every = sorted({r for d in refs.values() for r in d})

    def hits(r):
        j = every.index(r)
        end = min(every[j + 1] if j + 1 < len(every) else r + 0x800, r + 0x1000)
        return any(sh4.in_bin(x) and sh4.u32(x) == REGISTER for x in range(r & ~3, end, 4))

    out = {}
    for i, d in refs.items():
        ok = [r for r in sorted(d) if reads_first(r) <= ARGS]
        keep = {r for r in ok if hits(r)}
        mine = {handler_of(r) for r in keep} - {None}
        keep |= {r for r in ok if handler_of(r) in mine}        # the same object, made by a short routine
        keep = [(r, tuple(d[r])) for r in sorted(keep) if r not in EXCLUDE and not tethered(handler_of(r))]
        if keep:
            out[i] = keep
    return out


def _lit(a):
    """The word a mov.l @(disp,pc) at a loads, else None."""
    sh4 = _sh4()
    op = sh4.u16(a)
    return sh4.u32((a & ~3) + 4 + (op & 0xFF) * 4) if op >> 12 == 0xD else None


def handler_of(r):
    """The handler a creation routine installs: the literal it stores with mov.l rm,@(16,rn)
    in its first 40 instructions (None if not found)."""
    sh4 = _sh4()
    regs, a = {}, r
    for _ in range(40):
        op = sh4.u16(a)
        v = _lit(a)
        if v is not None:
            regs[(op >> 8) & 0xF] = v
        if op >> 12 == 0x1 and op & 0xF == 4 and regs.get((op >> 4) & 0xF) and sh4.in_bin(regs[(op >> 4) & 0xF]):
            return regs[(op >> 4) & 0xF]
        if op == 0x000B:
            return None
        a += 2
    return None


def tethered(h):
    """Whether an object with handler h lives only while its owner is in the move: a state
    reached through the handler's own dispatch tables (literals 0x8C140000-0x8C1FFFFF holding
    code addresses) reads the owner's +0x159 with r5 = the owner (mov.w 0x159,r0;
    mov.b @(r0,r5),r0), as Iron Man's Unibeam does at 0x8C0A7E78."""
    if h is None:
        return False
    sh4 = _sh4()
    seen, todo = set(), [h]
    while todo:
        a0 = todo.pop()
        if a0 in seen or not sh4.in_bin(a0) or len(seen) > 60:
            continue
        seen.add(a0)
        a, last159 = a0, False
        for _ in range(0x200):
            op = sh4.u16(a)
            v = _lit(a)
            if v and 0x8C140000 <= v < 0x8C200000 and v % 4 == 0:
                for k in range(16):
                    t = sh4.u32(v + 4 * k)
                    if not (0x8C010000 <= t < 0x8C100000 and t % 2 == 0):
                        break
                    todo.append(t)
            if op == 0x005C and last159:
                return True
            last159 = (op >> 12 == 0x9 and (op >> 8) & 0xF == 0 and sh4.u16(a + 4 + (op & 0xFF) * 2) == 0x0159) \
                or (last159 and op == 0x0009)
            if op == 0x000B or op & 0xF0FF == 0x402B:
                break
            a += 2
    return False


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))


def slot(a, n, m):
    """Rn = ((Rm >> 10) & 7) * 8: the Custom Combo state offset of character Rm. Uses r0."""
    a.w(0x6003 | n << 8 | m << 4)  # mov Rm,Rn
    a.w(0x4019 | n << 8)           # shlr8 Rn
    a.w(0x4009 | n << 8)           # shlr2 Rn
    a.w(0xE007)                    # mov #7,r0
    a.w(0x2009 | n << 8)           # and r0,Rn
    a.w(0x4008 | n << 8)           # shll2 Rn
    a.w(0x4000 | n << 8)           # shll Rn


def code_record():
    """From a stub, r0 = the creation routine, r4-r7 / fr4 / fr5 its arguments, pr
    the caller's: keep the call if the shadows will repeat it, then go on to the
    routine. Uses r0-r3 only."""
    a = Asm(0x8C000000)
    a.w(0x2F06)                # mov.l r0,@-r15        the routine
    a.movl(1, 'CHARS')         # mov.l CHARS,r1
    a.w(0xE200 | COUNT)        # mov #6,r2
    a.movw(3, 'KSTRIDE')       # mov.w 0x5A4,r3
    a.label('who')
    a.w(0x3140)                # cmp/eq r4,r1
    a.bt('char')
    a.w(0x4210)                # dt r2
    a.f(lambda pc, L: 0x8F00 | Asm._d8(L['who'] - pc - 4))   # bf/s who
    a.w(0x313C)                #  add r3,r1
    bra(a, 'go')               # the owner isn't a character
    a.w(0x0009)                #  nop
    a.label('char')
    slot(a, 1, 4)              # r1 = its Custom Combo state offset
    a.movl(0, 'STATE')         # mov.l STATE,r0
    a.w(0x001D)                # mov.w @(r0,r1),r0     time left
    a.w(0x2008)                # tst r0,r0
    a.bt('go')                 # Custom Combo is off
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x300C)                # add r0,r0             2 bytes a character
    a.movl(1, 'SHAD')          # mov.l SHAD,r1
    a.w(0x310C)                # add r0,r1
    a.w(0x6010)                # mov.b @r1,r0          setting: shadows
    a.w(0x2008)                # tst r0,r0
    a.bt('go')                 # none
    a.movl(2, 'QUEUE')         # mov.l QUEUE,r2
    a.movl(3, 'QEND')          # mov.l QEND,r3
    a.label('find')
    a.w(0x6022)                # mov.l @r2,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('found')
    a.w(0x7200 | ENTRY)        # add #ENTRY,r2
    a.w(0x3232)                # cmp/hs r3,r2
    a.bf('find')
    bra(a, 'go')               # full: this one isn't repeated
    a.w(0x0009)                #  nop
    a.label('found')
    a.w(0x60F2)                # mov.l @r15,r0
    a.w(0x2202)                # mov.l r0,@r2          routine
    a.w(0x1241)                # mov.l r4,@(4,r2)
    a.w(0x1252)                # mov.l r5,@(8,r2)
    a.w(0x1263)                # mov.l r6,@(12,r2)
    a.w(0x1274)                # mov.l r7,@(16,r2)
    a.w(0x6123)                # mov r2,r1
    a.w(0x7114)                # add #20,r1
    a.w(0xF14A)                # fmov.s fr4,@r1
    a.w(0x7104)                # add #4,r1
    a.w(0xF15A)                # fmov.s fr5,@r1
    a.movl(1, 'FRAME')         # mov.l FRAME,r1
    a.w(0x6112)                # mov.l @r1,r1
    a.w(0x1217)                # mov.l r1,@(28,r2)     the frame it was made
    a.movl(1, 'RING')          # mov.l RING,r1
    a.w(0x5111)                # mov.l @(4,r1),r1      the history's last entry (last frame)
    a.w(0x7100 | ESIZE)        # add #ESIZE,r1         this frame's, kept after the objects ran
    a.movw(0, 'KRINGB')        # mov.w RINGB,r0
    a.w(0x3102)                # cmp/hs r0,r1
    a.bf('inring')
    a.w(0xE100)                # mov #0,r1
    a.label('inring')
    a.w(0x1218)                # mov.l r1,@(32,r2)     its history entry
    a.w(0xE001)                # mov #1,r0
    a.w(0x1209)                # mov.l r0,@(36,r2)     next: shadow 1
    a.label('go')
    a.w(0x60F6)                # mov.l @r15+,r0
    a.w(0x402B)                # jmp @r0               the routine, as it was
    a.w(0x0009)                #  nop
    a.word('KSTRIDE', STRIDE)
    a.word('KRINGB', RINGB)
    a.long('CHARS', CHARS)
    a.long('STATE', Sym('custom_combo.state'))
    a.long('SHAD', Sym('custom_combo.shadows'))
    a.long('QUEUE', Sym(f'{NAME}.queue'))
    a.long('QEND', Sym(f'{NAME}.queue', QUEUE * ENTRY))
    a.long('FRAME', FRAME)
    a.long('RING', Sym('custom_combo_draw.ring'))
    return a.build(), a.relocs


def code_tick():
    """Entry from the frame routine instead of 0x8C045CE0: the object lists, then the
    shadows' projectiles that are due."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(0, 'OBJLIST')       # mov.l OBJLIST,r0
    a.w(0x400B)                # jsr @r0               the objects, as they were
    a.w(0x0009)                #  nop
    a.movl(1, 'GAMEP')         # mov.l GAMEP,r1
    a.w(0x6112)                # mov.l @r1,r1          game block
    a.w(0x8416)                # mov.b @(6,r1),r0      frozen (super flash)
    a.w(0x2008)                # tst r0,r0
    a.bf('out')                # wait
    for r in range(8, 15):
        a.w(0x2F06 | r << 4)   # mov.l rN,@-r15        r8..r14
    a.w(0x6010)                # mov.b @r1,r0          mode
    a.w(0x6C0C)                # extu.b r0,r12
    a.movl(14, 'QUEUE')        # mov.l QUEUE,r14
    a.movl(13, 'QEND')         # mov.l QEND,r13
    a.label('loop')
    a.w(0x60E2)                # mov.l @r14,r0         routine
    a.w(0x2008)                # tst r0,r0
    a.bt('next')               # free
    a.w(0x60C3)                # mov r12,r0
    a.w(0x8804)                # cmp/eq #4,r0
    a.bf('drop')               # not fighting: round over
    a.w(0x54E1)                # mov.l @(4,r14),r4     owner
    a.w(0x6040)                # mov.b @r4,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('drop')               # out of play (tagged out)
    slot(a, 1, 4)              # r1 = its Custom Combo state offset
    a.movl(0, 'STATE')         # mov.l STATE,r0
    a.w(0x001D)                # mov.w @(r0,r1),r0     time left
    a.w(0x2008)                # tst r0,r0
    a.bt('drop')               # Custom Combo over: the shadows are gone
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x300C)                # add r0,r0
    a.movl(1, 'SHAD')          # mov.l SHAD,r1
    a.w(0x310C)                # add r0,r1
    a.w(0x6810)                # mov.b @r1,r8          setting: shadows
    a.w(0x688C)                # extu.b r8,r8
    a.w(0x8411)                # mov.b @(1,r1),r0      setting: frames between them
    a.w(0x690C)                # extu.b r0,r9
    a.w(0x5AE9)                # mov.l @(36,r14),r10   next shadow k
    a.w(0x3A86)                # cmp/hi r8,r10
    a.bt('drop')               # every shadow has thrown it
    a.w(0x2A9E)                # mulu.w r9,r10
    a.w(0x011A)                # sts macl,r1           k * delay
    a.movl(2, 'FRAME')         # mov.l FRAME,r2
    a.w(0x6222)                # mov.l @r2,r2
    a.w(0x53E7)                # mov.l @(28,r14),r3    the frame it was made
    a.w(0x3238)                # sub r3,r2             frames since
    a.w(0x3216)                # cmp/hi r1,r2
    a.bt('late')
    a.w(0x3210)                # cmp/eq r1,r2
    a.bf('next')               # not yet
    a.label('late')
    a.w(0xE300 | RING)         # mov #RING,r3
    a.w(0x3236)                # cmp/hi r3,r2
    a.bt('drop')               # the history no longer holds that frame
    a.bsr('fire')              # shadow k throws it
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x7A01)                # add #1,r10
    a.w(0x1EA9)                # mov.l r10,@(36,r14)   next shadow
    a.w(0x3A86)                # cmp/hi r8,r10
    a.bf('next')
    a.label('drop')
    a.w(0xE000)                # mov #0,r0
    a.w(0x2E02)                # mov.l r0,@r14         free
    a.label('next')
    a.w(0x7E00 | ENTRY)        # add #ENTRY,r14
    a.w(0x3ED2)                # cmp/hs r13,r14
    a.bf('loop')
    for r in range(14, 7, -1):
        a.w(0x60F6 | r << 8)   # mov.l @r15+,rN
    a.label('out')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop

    # fire(r4 = a kept call, r10 = which shadow): the owner as the shadow is now, the
    # call again, the first frame of each object it made (up to CHAIN), the objects
    # marked with the shadow, the owner put back. Keeps r8-r14.
    a.label('fire')
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x2FC6)                # mov.l r12,@-r15
    a.w(0x2FB6)                # mov.l r11,@-r15
    a.w(0x2F96)                # mov.l r9,@-r15
    a.w(0x2F86)                # mov.l r8,@-r15
    a.w(0x6E43)                # mov r4,r14            the call
    a.w(0x5DE1)                # mov.l @(4,r14),r13    owner
    a.movl(1, 'CHARS')         # mov.l CHARS,r1
    a.movl(12, 'RINGS')        # mov.l RINGS,r12       its history:
    a.movw(2, 'KRINGB')        # mov.w RINGB,r2
    a.movw(3, 'KSTRIDE')       # mov.w 0x5A4,r3
    a.label('which')
    a.w(0x31D0)                # cmp/eq r13,r1
    a.bt('mine')
    a.w(0x313C)                # add r3,r1
    bra(a, 'which')
    a.w(0x3C2C)                #  add r2,r12
    a.label('mine')
    a.w(0x50E8)                # mov.l @(32,r14),r0
    a.w(0x3C0C)                # add r0,r12            that frame's entry
    a.w(0x60C0)                # mov.b @r12,r0         visible then
    a.w(0x2008)                # tst r0,r0
    a.bf('seen')
    bra(a, 'fret')             # the shadow wasn't drawn then
    a.w(0x0009)                #  nop
    a.label('seen')
    a.w(0x7F00 | (-(ESIZE + 4 * CHAIN) & 0xFF))  # add #-(ESIZE + 4 * CHAIN),r15
    a.w(0x6BF3)                # mov r15,r11           the owner's own fields, then the free list, kept here
    a.w(0x61C3)                # mov r12,r1
    a.w(0x62B3)                # mov r11,r2
    for off, n in RANGES:      # swap in the shadow's
        if off < 0x80:
            a.w(0xE300 | off)  # mov #off,r3
        else:
            a.movw(3, f'K{off:X}')
        a.w(0x33DC)            # add r13,r3
        for _ in range(n):
            a.w(0x6032)        # mov.l @r3,r0
            a.w(0x2202)        # mov.l r0,@r2
            a.w(0x7204)        # add #4,r2
            a.w(0x6016)        # mov.l @r1+,r0
            a.w(0x2302)        # mov.l r0,@r3
            a.w(0x7304)        # add #4,r3
    # The objects the allocator will hand out next, in order (the free list).
    a.w(0x62B3)                # mov r11,r2
    a.w(0x7200 | ESIZE)        # add #ESIZE,r2         after the fields
    a.movl(1, 'FREE')          # mov.l FREE,r1
    a.w(0x6112)                # mov.l @r1,r1
    a.w(0xE300 | CHAIN)        # mov #CHAIN,r3
    a.label('chain')
    a.w(0x2212)                # mov.l r1,@r2
    a.w(0x2118)                # tst r1,r1
    a.bt('chained')            # the list ends
    a.w(0x7204)                # add #4,r2
    a.w(0x4310)                # dt r3
    a.f(lambda pc, L: 0x8F00 | Asm._d8(L['chain'] - pc - 4))   # bf/s chain
    a.w(0x5112)                #  mov.l @(8,r1),r1
    a.label('chained')
    a.w(0x61E3)                # mov r14,r1
    a.w(0x7114)                # add #20,r1
    a.w(0xF419)                # fmov.s @r1+,fr4
    a.w(0xF518)                # fmov.s @r1,fr5
    a.w(0x60E2)                # mov.l @r14,r0         the routine
    a.w(0x54E1)                # mov.l @(4,r14),r4
    a.w(0x55E2)                # mov.l @(8,r14),r5
    a.w(0x56E3)                # mov.l @(12,r14),r6
    a.w(0x400B)                # jsr @r0               the projectile, made again
    a.w(0x57E4)                #  mov.l @(16,r14),r7
    # Each object it took gets its first frame now, while the owner is the shadow.
    a.movl(1, 'FREE')          # mov.l FREE,r1
    a.w(0x6C12)                # mov.l @r1,r12         the first one it didn't take
    a.w(0x69B3)                # mov r11,r9
    a.w(0x7900 | ESIZE)        # add #ESIZE,r9
    a.w(0xE800 | CHAIN)        # mov #CHAIN,r8
    a.label('first')
    a.w(0x6496)                # mov.l @r9+,r4
    a.w(0x2448)                # tst r4,r4
    a.bt('back')               # the list ended
    a.w(0x34C0)                # cmp/eq r12,r4
    a.bt('back')               # not taken: the call made no more
    a.w(0x5044)                # mov.l @(16,r4),r0     its frame routine
    a.w(0x2008)                # tst r0,r0
    a.bt('nofn')
    a.w(0x400B)                # jsr @r0               its first frame, from the shadow
    a.w(0x0009)                #  nop
    a.label('nofn')
    a.w(0x4810)                # dt r8
    a.bf('first')
    a.label('back')
    # Each object it took (and those took in their first frame): shadow k's (r10).
    a.movl(1, 'FREE')          # mov.l FREE,r1
    a.w(0x6C12)                # mov.l @r1,r12         the first one still free
    a.w(0x69B3)                # mov r11,r9
    a.w(0x7900 | ESIZE)        # add #ESIZE,r9
    a.w(0xE800 | CHAIN)        # mov #CHAIN,r8
    a.movw(0, 'KMARK')         # mov.w MARK,r0
    a.label('mark')
    a.w(0x6496)                # mov.l @r9+,r4
    a.w(0x2448)                # tst r4,r4
    a.bt('marked')             # the list ended
    a.w(0x34C0)                # cmp/eq r12,r4
    a.bt('marked')             # not taken
    a.w(0x04A4)                # mov.b r10,@(r0,r4)    the shadow that threw it
    a.w(0x4810)                # dt r8
    a.bf('mark')
    a.label('marked')
    a.w(0x62B3)                # mov r11,r2
    for off, n in RANGES:      # the owner's own fields back
        if off < 0x80:
            a.w(0xE300 | off)  # mov #off,r3
        else:
            a.movw(3, f'K{off:X}')
        a.w(0x33DC)            # add r13,r3
        for _ in range(n):
            a.w(0x6026)        # mov.l @r2+,r0
            a.w(0x2302)        # mov.l r0,@r3
            a.w(0x7304)        # add #4,r3
    a.w(0x7F00 | (ESIZE + 4 * CHAIN))  # add #ESIZE + 4 * CHAIN,r15
    a.label('fret')
    a.w(0x68F6)                # mov.l @r15+,r8
    a.w(0x69F6)                # mov.l @r15+,r9
    a.w(0x6BF6)                # mov.l @r15+,r11
    a.w(0x6CF6)                # mov.l @r15+,r12
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('KRINGB', RINGB)
    a.word('KSTRIDE', STRIDE)
    a.word('KMARK', MARK)
    for off, _ in RANGES:
        if off >= 0x80:
            a.word(f'K{off:X}', off)
    a.long('OBJLIST', OBJLIST)
    a.long('GAMEP', GAMEP)
    a.long('QUEUE', Sym(f'{NAME}.queue'))
    a.long('QEND', Sym(f'{NAME}.queue', QUEUE * ENTRY))
    a.long('STATE', Sym('custom_combo.state'))
    a.long('SHAD', Sym('custom_combo.shadows'))
    a.long('FRAME', FRAME)
    a.long('CHARS', CHARS)
    a.long('RINGS', Sym('custom_combo_draw.ring', HDR))
    a.long('FREE', FREE)
    return a.build(), a.relocs


def code_stub(routine):
    """A character's literal for `routine` points here: r0 = routine, on to record."""
    a = Asm(0x8C000000)
    a.movl(0, 'R')             # mov.l R,r0
    a.movl(1, 'REC')           # mov.l REC,r1
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)                #  nop
    a.long('R', routine)
    a.long('REC', Sym(f'{NAME}.record'))
    return a.build(), a.relocs


HEADER = f"""# Custom Combo shadows' projectiles (Marvelous Mayhem). Generated by
# tools/{NAME}.py; edit that, not this file.
#
# While Custom Combo is on, a projectile the character throws is thrown again by
# each shadow, from where that shadow is, when it goes through the motion. The
# shared code; each character's patch (patches/{NAME}/) points its code at it.
# Part of custom_combo.core. See tools/{NAME}.py."""


def drop_old_block():
    """features.txt once had a shadow_projectiles block of its own: take it out."""
    s = char_table.FEATURES.read_text()
    begin, end = f'# >>> {NAME}: written by tools/{NAME}.py', f'# <<< {NAME}'
    if begin in s:
        head, rest = s.split(begin, 1)
        char_table.FEATURES.write_text(head.rstrip('\n') + '\n' + rest.split(end, 1)[1].lstrip('\n'))


def main():
    d = game_files.read('1ST_READ.BIN')

    def lit(addr):
        return d[addr - LOAD:addr - LOAD + 4]

    for addr in OBJ_LITS:
        assert struct.unpack('<I', lit(addr))[0] == OBJLIST, hex(addr)
    assert ESIZE < 128 and RING < 128 and ENTRY < 128
    pieces = [(f'{NAME}.record', code_record(), 'a character calls a projectile routine: keep the call for its shadows'),
              (f'{NAME}.tick', code_tick(), 'the object lists, then the shadows\' projectiles that are due')]
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    for addr in OBJ_LITS:
        L.append(caves.edit_line(addr, lit(addr), f'{{{NAME}.tick}}', 'object lists -> tick: them, then the shadows\' projectiles'))
    L += ['', '# The code and data: pieces the build places in free space (tools/caves.py).']
    for name, (code, relocs), note in pieces:
        L += caves.piece_lines(name, code, relocs, note=note)
    L += caves.piece_lines(f'{NAME}.queue', bytes(QUEUE * ENTRY),
                           note=f'kept calls, {ENTRY} bytes each: routine, r4-r7, fr4, fr5, frame, '
                                'history entry, next shadow')
    (OUT / f'{NAME}.patch').write_text('\n'.join(L) + '\n')

    cdir = OUT / NAME
    cdir.mkdir(exist_ok=True)
    for f in cdir.glob('*.patch'):
        f.unlink()
    creators = find_creators()
    for i, rs in creators.items():
        nm, sl = char_table.NAMES[i], slug(i)
        P = [f"# Custom Combo shadows' projectiles: {nm}. Generated by tools/{NAME}.py; edit that, not this file.",
             f'# Part of custom_combo.{sl} (with custom_combo.core).', 'file /1ST_READ.BIN']
        for r, offs in rs:
            code, relocs = code_stub(r)
            P += caves.piece_lines(f'{NAME}.{sl}_{r:08X}', code, relocs,
                                   note=f'{nm}: the routine {r:08X} ({len(offs)} call(s)) through record')
        for s in 'ABCDEF':
            p = game_files.read(f'S_PL{i:02X}{s}.BIN')
            P.append(f'file /S_PL{i:02X}{s}.BIN')
            for r, offs in rs:
                for o in offs:
                    old = p[o:o + 4]
                    assert struct.unpack('<I', old)[0] == r, (nm, s, hex(o))
                    P.append(caves.edit_line(o, old, f'{{{NAME}.{sl}_{r:08X}}}', f'{r:08X} -> record, then it'))
        (cdir / f'{sl}.patch').write_text('\n'.join(P) + '\n')

    custom_combo.write_features()   # its patches go in Custom Combo's features
    drop_old_block()
    sizes = ', '.join(f'{n.split(".")[1]} {len(c)}' for n, (c, _), _ in pieces)
    print(f'wrote {OUT / NAME}.patch: {sizes} bytes of code, queue {QUEUE * ENTRY}; '
          f'{len(creators)} character(s), {sum(len(v) for v in creators.values())} routines, '
          f'{sum(len(o) for v in creators.values() for _, o in v)} calls')


if __name__ == '__main__':
    main()
