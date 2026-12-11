"""Parry (Marvelous Mayhem): writes patches/parry.patch.

  python tools/parry.py [OUT]       (OUT defaults to the patch above)

With no OUT it also writes patches/parry/<character>.patch and the parry block of
patches/features.txt (tools/char_table.py): parry.core is the code, and
parry.<character> turns it on for one character (parry = all of them).

Street Fighter III's parry. Tap forward just before a hit lands to parry a mid or
an overhead, tap down to parry a mid or a low; in the air, tap forward. The tap
counts for 10 frames. A parry takes no damage and no chip; the parrying character
holds the guard pose through the freeze with the hyper's flash and a sound, then
is free at once, while the attacker stays frozen 8 frames longer, so light attacks
can be punished. Each hit of a multi-hit move needs its own tap (a parry clears
the taps). A tap that parries nothing locks that direction out for 23 frames, so
mashing forward doesn't parry everything. Unblockable hits can't be parried, and
holding back blocks as usual.

How it works (1ST_READ.BIN):

 1. Tap timers. A byte per character and direction (forward, down) in a table,
    indexed by the character struct's address (char >> 9 is a different value for
    each of the six structs at 0x8C268340 + k*0x5A4; forward at that index, down
    one past it). The per-character frame routine (0x8C047758) calls the move-check gate 0x8C053CF4 through a literal (0x8C04790C)
    that only that call loads, right after the input refresh and before the
    hitstop countdown, so it runs during hitstop too. The literal points at `tick`
    instead, which updates the timers and goes on to the gate: a running timer
    counts down; an idle one (0) starts at 33 on a new press of its direction
    (+0x34E, turned around for facing; forward 0x0800, down 0x1000). A timer above
    23 (its first 10 frames) is a live tap; 23 to 1 is the lockout.
 2. Hit. The hit routine asks whether the defender (r14) is on the ground
    (0x8C0528DA) through a literal (0x8C0560C0) that only that call loads, then
    runs the ground or air guard check. The literal points at `parry.gate`
    instead: for a defender whose byte in parry.chars (by character id, +0x01)
    is 0 it jumps to the game's own call; else to `parry`, which makes the same call and keeps its answer, then parries when:
      - the defender is in a free state: +0x05 == 0 (3 in hitstun), back not held
        (+0x34A & 0x0400; holding back is the game's own guard), and the action
        (+0x1D0) is standing, walking, jumping or crouching (0x00-0x06), the super
        jump (0x0D, 0x0E), or guard (0x12, 0x13; a parry in blockstun);
      - the hit (record at +0x1BC) isn't unguardable (byte 2 & 8);
      - forward is live and the defender is in the air, or the hit isn't a low
        (byte 2 & 15 == 4); or down is live, the defender is on the ground and the
        hit isn't an overhead (byte 2 & 15 == 2; the guard check
        0x8C056920 lets 4 be blocked only crouching or holding down).
    Otherwise it returns the ground answer and the game goes on as before.
 3. Parry. Both timers are cleared; the game's block result (0x8C056B06) puts the
    defender in the guard pose, with the defender's health (+0x420) saved and put
    back, so no chip; the blockstun (+0x1DE) it set is zeroed, which marks the guard
    as a parry (a block always has blockstun through its freeze). Then 8 more frames of hitstop
    (+0x1A0) for the attacker, the hyper's flash (0x8C0FFADC, which Universal Cancel
    also plays) at the defender's own position (+0x34 x, y, z: the feet), the
    sound (0x8C04223A, the routine the hit sounds use, sound 66), and the hit
    routine's own exit
    (0x8C0563FC), as a block leaves it. The defender's freeze press buffer (+0x352,
    which the frame routine ORs each frozen frame's new presses into, and which the
    game itself reads only to chain normals) is cleared, so it collects only the
    presses made during the parry's freeze. Both freeze for the hit's hitstop (set
    before the hit routine gets here).
    Pose: a character with a byte in parry.poses (POSES: Ryu's raised arm, special
    animation 18) shows that animation instead of the guard pose when parrying on
    the ground: set with the game's setter (0x8C034E8C, group 21) and stepped
    (0x8C034DEE) to its last frame, since the game doesn't step animations in
    hitstop; that frame holds through the freeze.
 4. Out of the pose. On the last frozen frame (hitstop == 1) with no blockstun,
    if the defender is still guarding (0x12, 0x13; not hit by something else
    meanwhile), the tick ends the guard and the freeze (hitstop 0, so this frame
    is already free): the attack buttons pressed during the freeze (+0x352 &
    0x0360) are added to this frame's new presses (+0x348, +0x34E), then on the
    ground zero the x velocity and acceleration (no pushback) and set_action(0)
    (standing), in the air the game's end-of-air-move routine (0x8C05176E), and
    the move checks (the gate) run this same frame, so a button pressed during the
    freeze comes out on the first free frame, as in Street Fighter III.

The new code is in unused bytes: blocks of unused library code (nothing on the
disc calls, branches to, loads from or points into them; the release code's block
also never ran in a tripwire play test) and library strings that nothing points at
("pd Ver 1.50", "syHw Ver 1.07", "pdLcd Ver 1.04", "bu Ver 1.47"). The four
version strings are within reach of each other's branches; the other pieces are
joined by jumps.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402
import char_table  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)

FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
OUT = ROOT / 'patches' / 'parry.patch'

TICK_LIT = 0x8C04790C          # frame routine: literal of the move-check gate call
GATE = 0x8C053CF4              # move-check gate (r4 char)
HIT_LIT = 0x8C0560C0           # hit routine: literal of the on-the-ground call
GROUND = 0x8C0528DA            # (r4 char) -> r0 != 0 on the ground
BLOCK = 0x8C056B06             # block result (r4 defender, r5 attacker)
EXIT = 0x8C0563FC              # the hit routine's exit
CHARS = 0x8C268340             # first character struct
TOTAL = 33                     # a tap's timer: live while above LOCK
LOCK = 23
FREE = (1 << 0 | 1 << 1 | 1 << 2 | 1 << 3 | 1 << 4 | 1 << 5 | 1 << 6
        | 1 << 0x0D | 1 << 0x0E | 1 << 0x12 | 1 << 0x13)   # actions that can parry

SET_ACTION = 0x8C0532A8        # (r4 char, r5 action)
AIR_NEUTRAL = 0x8C05176E       # end of an air move: flight / super jump air state (r4 char)
FLASH = 0x8C0FFADC             # the hyper's flash (burst, then two rings): (r4 &x,y,z)
SOUND = 0x8C04223A             # play a sound at a character (r4 char, r5 sound)
STALL = 8                      # the attacker's extra freeze (+0x1A0 hitstop) on a parry
BUTTONS = 0x0360               # the four attack buttons in the press words (+0x348, +0x34E)
SOUND_ID = 66                  # the parry's sound, picked by ear
ANIM = 0x8C034E8C              # set an animation (r4 char, r5 group, r6 index)
ANIM_ADV = 0x8C034DEE          # step the animation one game frame (r4 char)
SPECIALS = 21                  # animation group: special moves
POSES = {0x00: 17}             # parry pose by character id: an animation in SPECIALS
                               # (Ryu's 17, 18 and 19 are the same: a held raised arm)

TICK = (0x8C128928, 0x8C12898E)    # unused library code: the tick
TABLE = (0x8C11E656, 0x8C11E680)   # unused library code: the table
TABLE_SIZE = 16                    # timers at 0, 3, 6, 9, 11, 14 (+1 for down)
STRINGS = {                        # library strings nothing points at
    'P1': (0x8C1C44A4, 0x8C1C44D0),    # "syHw Ver 1.07 ..."
    'P2': (0x8C1C437C, 0x8C1C43A8),    # "pd Ver 1.50 ..."
    'P3': (0x8C1C47E0, 0x8C1C480C),    # "pdLcd Ver 1.04 ..."
    'P4': (0x8C1C484C, 0x8C1C48AC),    # "bu Ver 1.47 ... VMS File System ..."
}
CODE = {                           # unused library code
    'S': (0x8C1237AE, 0x8C1237DA),
    'N': (0x8C125C08, 0x8C125C88),     # tripwire-tested: never ran in a long play session
}
BLOCKS = {**STRINGS, **CODE}


class _Seen(dict):
    """Labels, remembering which ones an instruction looked up."""

    def __getitem__(self, k):
        self.seen.append(k)
        return dict.__getitem__(self, k)


class Frags(Asm):
    """Asm over several separate blocks, each a piece (parry.<block>) the build
    places on its own: org() starts the next one. A .long of a label and a bra to a
    label in another block are left as holes (self.relocs[block]); any other
    PC-relative use of another block's label is an error."""

    def org(self, name):
        self.items.append(('org', name))

    def bra(self, l):
        self.items.append(('br', 'bra', l))

    def bt(self, l):
        self.items.append(('br', 'bt', l))

    def bf(self, l):
        self.items.append(('br', 'bf', l))

    def sym(self, l):
        b = self.block_of[l]
        return Sym('parry.' + b, self.labels[l] - BLOCKS[b][0])

    def build(self):
        self.block_of = {}
        for pass_ in (0, 1):
            pc, out, cur, self.relocs = None, {}, None, {}
            for it in self.items:
                if it[0] == 'org':
                    cur = it[1]
                    pc = BLOCKS[cur][0]
                    out[cur], self.relocs[cur] = bytearray(), []
                elif it[0] == 'label':
                    self.labels[it[1]] = pc
                    self.block_of[it[1]] = cur
                elif it[0] == 'align':
                    while pc % 4:
                        out[cur] += b'\x09\x00'
                        pc += 2
                elif it[0] == 'long':
                    v = it[1]
                    if isinstance(v, str):                 # a label's address
                        v = self.sym(v) if pass_ else 0
                    if isinstance(v, Sym):
                        self.relocs[cur].append((pc - BLOCKS[cur][0], 'abs', v))
                        v = 0
                    out[cur] += struct.pack('<I', v)
                    pc += 4
                elif it[0] == 'br':
                    kind, l, word = it[1], it[2], 0
                    if pass_ and self.block_of[l] != cur:  # to another piece
                        self.relocs[cur].append((pc - BLOCKS[cur][0], kind, self.sym(l)))
                    elif pass_:
                        op, bits = caves.BRANCH[kind]
                        d = (self.labels[l] - pc - 4) // 2
                        assert -(1 << bits - 1) <= d < (1 << bits - 1), (cur, l)
                        word = op | d & ((1 << bits) - 1)
                    out[cur] += struct.pack('<H', word)
                    pc += 2
                else:
                    word = 0
                    if it[0] == 'w':
                        word = it[1]
                    elif pass_:
                        seen = _Seen(self.labels)
                        seen.seen = []
                        word = it[1](pc, seen)
                        far = [k for k in seen.seen if self.block_of.get(k) != cur]
                        assert not far, f'{cur}: PC-relative use of {far} in another block'
                    out[cur] += struct.pack('<H', word)
                    pc += 2
        return {k: bytes(v) for k, v in out.items()}


def code_tick():
    a = Asm(TICK[0])
    table = TABLE[0]
    assert TABLE[0] + TABLE_SIZE <= TABLE[1]
    a.label('tick')                  # r4 = character (the caller's delay slot)
    a.w(0x6243)                      # mov r4,r2
    a.w(0x4219)                      # shlr8 r2
    a.w(0x4201)                      # shlr r2
    a.movl(1, 'TBL')                 # mov.l TABLE-(CHARS>>9),r1
    a.w(0x321C)                      # add r1,r2             r2 = forward timer, down at +1
    a.movw(0, 'K34E')                # mov.w 0x34E,r0
    a.w(0x004D)                      # mov.w @(r0,r4),r0     new this frame (facing)
    a.w(0x4019)                      # shlr8 r0              forward 0x08, down 0x10
    for bit, done in ((0x08, 'fwd'), (0x10, 'down')):
        if bit == 0x10:
            a.w(0x7201)              # add #1,r2
        a.w(0x6120)                  # mov.b @r2,r1          timer
        a.w(0x2118)                  # tst r1,r1
        a.f(lambda pc, L, d=done: 0x8F00 | Asm._d8(L[d] - pc - 4))   # bf/s done
        a.w(0x71FF)                  # add #-1,r1            running: count down
        a.w(0xE100)                  # mov #0,r1             idle
        a.w(0xC800 | bit)            # tst #bit,r0
        a.bt(done)                   # no new press
        a.w(0xE100 | TOTAL)          # mov #33,r1            a tap
        a.label(done)
        a.w(0x2210)                  # mov.b r1,@r2
    a.movw(0, 'K1A0')                # mov.w 0x1A0,r0
    a.w(0x004C)                      # mov.b @(r0,r4),r0     hitstop
    a.w(0x8801)                      # cmp/eq #1,r0
    a.bf('gate')                     # not a freeze's last frame
    a.movw(0, 'K1DE')                # mov.w 0x1DE,r0
    a.w(0x004C)                      # mov.b @(r0,r4),r0     blockstun
    a.w(0x2008)                      # tst r0,r0
    a.bf('gate')                     # a block (or none): leave it
    a.movl(1, 'TO_N')                # mov.l N,r1
    a.w(0x412B)                      # jmp @r1               the freeze's last frame: out of it
    a.w(0x0009)                      # nop
    a.label('gate')
    a.movl(1, 'GATE')                # mov.l GATE,r1
    a.w(0x412B)                      # jmp @r1               on to the move checks
    a.w(0x0009)                      # nop
    a.word('K34E', 0x34E)
    a.word('K1A0', 0x1A0)
    a.word('K1DE', 0x1DE)
    a.long('TBL', Sym('parry.table', -(CHARS >> 9)))
    a.long('GATE', GATE)
    a.long('TO_N', Sym('parry.N'))
    code = a.build()
    for k in range(6):
        i = ((CHARS + k * 0x5A4) >> 9) - (CHARS >> 9)
        assert 0 <= i and i + 1 < TABLE_SIZE
    assert a.labels['tick'] == TICK[0]
    return code, a.relocs


def code_gate():
    """The hit routine's hook: the parry check for a character whose byte is set in
    the table (piece parry.chars, by character id), else the game's own call."""
    a = Asm(0x8C000000)              # any 4-aligned base: the piece is placed later
    a.w(0x8441)                      # mov.b @(1,r4),r0      defender's character id
    a.w(0x600C)                      # extu.b r0,r0
    a.movl(1, 'CHT')                 # mov.l CHT,r1
    a.w(0x001C)                      # mov.b @(r0,r1),r0
    a.w(0x2008)                      # tst r0,r0
    a.bf('on')
    a.movl(0, 'GROUND')              # mov.l GROUND,r0
    a.w(0x402B)                      # jmp @r0               no parry: the game's own call
    a.w(0x0009)                      #  nop
    a.label('on')
    a.movl(0, 'P1')                  # mov.l P1,r0
    a.w(0x402B)                      # jmp @r0               the parry check
    a.w(0x0009)                      #  nop
    a.long('CHT', Sym('parry.chars'))
    a.long('GROUND', GROUND)
    a.long('P1', Sym('parry.P1'))
    return a.build(), a.relocs


def code_pose():
    """After the flash and sound (r14 = defender): a character with a parry pose
    (piece parry.poses, a byte per character id: an animation in the special-move
    group, 0 = none) on the ground shows it instead of the guard pose. The game
    doesn't step animations in hitstop, so the pose is stepped to its last frame
    here, which it holds through the freeze. Then the hit routine's exit."""
    a = Asm(0x8C000000)              # any 4-aligned base: the piece is placed later
    a.w(0x84E1)                      # mov.b @(1,r14),r0     character id
    a.w(0x600C)                      # extu.b r0,r0
    a.movl(1, 'POSES')               # mov.l POSES,r1
    a.w(0x061C)                      # mov.b @(r0,r1),r6     its pose
    a.w(0x2668)                      # tst r6,r6
    a.bt('done')                     # none: the guard pose
    a.movw(0, 'K1F9')                # mov.w 0x1F9,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0
    a.w(0x8802)                      # cmp/eq #2,r0
    a.bt('done')                     # in the air: the air guard pose
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.w(0x64E3)                      # mov r14,r4
    a.movl(0, 'ANIM')                # mov.l ANIM,r0
    a.w(0x400B)                      # jsr @r0               set the pose
    a.w(0xE500 | SPECIALS)           # mov #21,r5
    a.label('step')
    a.movw(0, 'K143')                # mov.w 0x143,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0    the frame's flags
    a.w(0xC880)                      # tst #0x80,r0          its last frame?
    a.bf('held')
    a.movl(0, 'ADV')                 # mov.l ANIM_ADV,r0
    a.w(0x400B)                      # jsr @r0
    a.w(0x64E3)                      # mov r14,r4
    a.f(lambda pc, L: 0xA000 | ((L['step'] - pc - 4) // 2) & 0xFFF)   # bra step
    a.w(0x0009)                      # nop
    a.label('held')
    a.w(0x4F26)                      # lds.l @r15+,pr
    a.label('done')
    a.movl(0, 'EXIT')                # mov.l EXIT,r0
    a.w(0x402B)                      # jmp @r0               the hit routine's exit
    a.w(0x0009)                      # nop
    a.word('K1F9', 0x1F9)
    a.word('K143', 0x143)
    a.long('POSES', Sym('parry.poses'))
    a.long('ANIM', ANIM)
    a.long('ADV', ANIM_ADV)
    a.long('EXIT', EXIT)
    return a.build(), a.relocs


def code_parry():
    a = Frags(0)
    a.org('P1')
    a.label('parry')                 # r4 = r14 = defender, r13 = attacker
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.movl(0, 'GROUND')              # mov.l GROUND,r0
    a.w(0x400B)                      # jsr @r0               on the ground?
    a.w(0x0009)                      # nop
    a.w(0x4F26)                      # lds.l @r15+,pr
    a.w(0x670C)                      # extu.b r0,r7          r7 = answer (0 = air)
    a.w(0x84E5)                      # mov.b @(5,r14),r0
    a.w(0x2008)                      # tst r0,r0
    a.bf('out1')                     # in hitstun etc.
    a.movw(0, 'K34A')                # mov.w 0x34A,r0
    a.w(0x00ED)                      # mov.w @(r0,r14),r0    held (facing)
    a.w(0x4019)                      # shlr8 r0
    a.w(0xC804)                      # tst #4,r0             back
    a.bf('out1')                     # holding back: the game's own guard
    a.bra('P2')
    a.w(0x0009)                      # nop
    a.label('out1')
    a.w(0x000B)                      # rts
    a.w(0x6073)                      # mov r7,r0
    a.word('K34A', 0x34A)
    a.long('GROUND', GROUND)

    a.org('P2')
    a.label('P2')
    a.movw(0, 'K1D0')                # mov.w 0x1D0,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0    action
    a.w(0x600C)                      # extu.b r0,r0
    a.w(0xE11F)                      # mov #31,r1
    a.w(0x3016)                      # cmp/hi r1,r0
    a.bt('out2')
    a.w(0x600B)                      # neg r0,r0
    a.movl(1, 'FREE')                # mov.l FREE,r1
    a.w(0x410D)                      # shld r0,r1            FREE >> action
    a.w(0x6013)                      # mov r1,r0
    a.w(0xC801)                      # tst #1,r0
    a.bt('out2')                     # not a free action
    a.bra('P3')
    a.w(0x0009)                      # nop
    a.label('out2')
    a.w(0x000B)                      # rts
    a.w(0x6073)                      # mov r7,r0
    a.word('K1D0', 0x1D0)
    a.long('FREE', FREE)

    a.org('P3')
    a.label('P3')
    a.movw(0, 'K1BC')                # mov.w 0x1BC,r0
    a.w(0x01EE)                      # mov.l @(r0,r14),r1    the hit's record
    a.w(0x8412)                      # mov.b @(2,r1),r0
    a.w(0xC808)                      # tst #8,r0
    a.bf('out')                      # unguardable
    a.w(0xC90F)                      # and #15,r0
    a.w(0x6603)                      # mov r0,r6             height: 2 overhead, 4 low
    a.w(0x62E3)                      # mov r14,r2
    a.w(0x4219)                      # shlr8 r2
    a.w(0x4201)                      # shlr r2
    a.movl(1, 'TBL')                 # mov.l TABLE-(CHARS>>9),r1
    a.w(0x321C)                      # add r1,r2             forward timer, down at +1
    a.bra('P4')
    a.w(0xE300 | LOCK)               # mov #23,r3            live: above this
    a.word('K1BC', 0x1BC)
    a.long('TBL', Sym('parry.table', -(CHARS >> 9)))

    a.org('P4')
    a.label('P4')
    a.w(0x6120)                      # mov.b @r2,r1          forward
    a.w(0x3137)                      # cmp/gt r3,r1
    a.bf('down')
    a.w(0x2778)                      # tst r7,r7
    a.bt('yes')                      # air: forward parries anything
    a.w(0x6063)                      # mov r6,r0
    a.w(0x8804)                      # cmp/eq #4,r0
    a.bf('yes')                      # ground: anything but a low
    a.label('down')
    a.w(0x8421)                      # mov.b @(1,r2),r0      down
    a.w(0x3037)                      # cmp/gt r3,r0
    a.bf('out')
    a.w(0x2778)                      # tst r7,r7
    a.bt('out')                      # down is for the ground
    a.w(0x6063)                      # mov r6,r0
    a.w(0x8802)                      # cmp/eq #2,r0
    a.bt('out')                      # not an overhead
    a.label('yes')
    a.w(0xE000)                      # mov #0,r0
    a.w(0x2200)                      # mov.b r0,@r2
    a.w(0x8021)                      # mov.b r0,@(1,r2)      the next tap counts at once
    a.movw(0, 'K420')                # mov.w 0x420,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    health
    a.w(0x2F16)                      # mov.l r1,@-r15
    a.w(0x64E3)                      # mov r14,r4
    a.movl(0, 'BLOCK')               # mov.l BLOCK,r0
    a.w(0x400B)                      # jsr @r0               the block result
    a.w(0x65D3)                      # mov r13,r5
    a.w(0x61F6)                      # mov.l @r15+,r1
    a.movw(0, 'K420')                # mov.w 0x420,r0
    a.w(0x0E15)                      # mov.w r1,@(r0,r14)    no chip
    a.w(0xE100)                      # mov #0,r1
    a.movw(0, 'P_K1DE')              # mov.w 0x1DE,r0
    a.w(0x0E14)                      # mov.b r1,@(r0,r14)    no blockstun: marks the parry
    a.movw(0, 'P_K352')              # mov.w 0x352,r0
    a.w(0x0E15)                      # mov.w r1,@(r0,r14)    freeze buffer: only this freeze's presses
    a.movl(0, 'TO_S')                # mov.l S,r0
    a.w(0x402B)                      # jmp @r0               on to the parry's own effects
    a.w(0x0009)                      # nop
    a.label('out')
    a.w(0x000B)                      # rts
    a.w(0x6073)                      # mov r7,r0
    a.word('K420', 0x420)
    a.word('P_K1DE', 0x1DE)
    a.word('P_K352', 0x352)
    a.long('BLOCK', BLOCK)
    a.long('TO_S', 'S')

    a.org('N')                       # from the tick (r4 = character) on a parry's
    a.label('N')                     # last frozen frame: out of the guard pose
    a.movw(0, 'N_K1D0')              # mov.w 0x1D0,r0
    a.w(0x004C)                      # mov.b @(r0,r4),r0     action
    a.w(0xC9FE)                      # and #0xFE,r0
    a.w(0x8812)                      # cmp/eq #0x12,r0       still guarding (0x12, 0x13)?
    a.bf('go')                       # hit meanwhile: leave it be
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.w(0x2F46)                      # mov.l r4,@-r15
    a.w(0xE100)                      # mov #0,r1
    a.movw(0, 'N_K1A0')              # mov.w 0x1A0,r0
    a.w(0x0414)                      # mov.b r1,@(r0,r4)     the freeze ends now
    a.movw(0, 'N_K352')              # mov.w 0x352,r0
    a.w(0x014D)                      # mov.w @(r0,r4),r1     presses during the freeze
    a.movw(2, 'N_BTN')               # mov.w BUTTONS,r2
    a.w(0x2129)                      # and r2,r1             attack buttons only
    for off in ('N_K348', 'N_K34E'): # as new presses this frame (both press words)
        a.movw(0, off)               # mov.w off,r0
        a.w(0x024D)                  # mov.w @(r0,r4),r2
        a.w(0x221B)                  # or r1,r2
        a.w(0x0425)                  # mov.w r2,@(r0,r4)
    a.movw(0, 'K1F9')                # mov.w 0x1F9,r0
    a.w(0x004C)                      # mov.b @(r0,r4),r0
    a.w(0x8802)                      # cmp/eq #2,r0          in the air
    a.movl(1, 'AIR')                 # mov.l AIR_NEUTRAL,r1
    a.f(lambda pc, L: 0x8D00 | Asm._d8(L['call'] - pc - 4))   # bt/s call
    a.w(0xE500)                      # mov #0,r5             standing (crouches if down is held)
    a.w(0xF48D)                      # fldi0 fr4
    for off in (92, 104):            # ground: no pushback (x velocity, x acceleration)
        a.w(0xE000 | off)            # mov #off,r0
        a.w(0xF447)                  # fmov fr4,@(r0,r4)
    a.movl(1, 'SET_ACTION')          # mov.l SET_ACTION,r1
    a.label('call')
    a.w(0x410B)                      # jsr @r1
    a.w(0x0009)                      # nop
    a.w(0x64F6)                      # mov.l @r15+,r4
    a.w(0x4F26)                      # lds.l @r15+,pr        then the move checks this same frame
    a.label('go')
    a.movl(0, 'GATE')                # mov.l GATE,r0
    a.w(0x402B)                      # jmp @r0
    a.w(0x0009)                      # nop
    a.word('N_K1D0', 0x1D0)
    a.word('N_K1A0', 0x1A0)
    a.word('N_K352', 0x352)
    a.word('N_BTN', BUTTONS)
    a.word('N_K348', 0x348)
    a.word('N_K34E', 0x34E)
    a.word('K1F9', 0x1F9)
    a.long('AIR', AIR_NEUTRAL)
    a.long('SET_ACTION', SET_ACTION)
    a.long('GATE', GATE)

    a.org('S')                       # the attacker stays frozen longer; flash; sound
    a.label('S')
    a.movw(0, 'K1A0')                # mov.w 0x1A0,r0
    a.w(0x01DC)                      # mov.b @(r0,r13),r1    the attacker's hitstop
    a.w(0x7100 | STALL)              # add #8,r1
    a.w(0x0D14)                      # mov.b r1,@(r0,r13)
    a.w(0x64E3)                      # mov r14,r4
    a.movl(0, 'FLASH')               # mov.l FLASH,r0
    a.w(0x400B)                      # jsr @r0               the hyper's flash
    a.w(0x7434)                      # add #52,r4            at the defender's x, y, z (+0x34)
    a.w(0x64E3)                      # mov r14,r4
    a.movl(0, 'SOUND')               # mov.l SOUND,r0
    a.w(0x400B)                      # jsr @r0               the sound
    a.w(0xE500 | SOUND_ID)           # mov #66,r5
    a.movl(0, 'EXIT')                # mov.l POSE,r0
    a.w(0x402B)                      # jmp @r0               the pose, then the hit routine's exit
    a.w(0x0009)                      # nop
    a.long('FLASH', FLASH)
    a.long('SOUND', SOUND)
    a.long('EXIT', Sym('parry.pose'))
    a.word('K1A0', 0x1A0)
    return a


HEADER = """# Parry (Marvelous Mayhem). Generated by tools/parry.py; edit that, not this file.
#
# Street Fighter III's parry: tap forward just before a hit to parry a mid or an
# overhead, down for a mid or a low, forward in the air. No damage, no chip; the
# guard pose, a flash and a sound through the freeze, then the parrying character
# is free while the attacker stays frozen 8 frames longer. Ryu shows his raised-arm
# pose (special animation 18) instead of the guard pose on the ground.
#
# The core (feature parry.core): only characters whose byte is set in the table
# (piece parry.chars) parry; each is a patch in patches/parry/ (parry.<character>).
# See tools/parry.py for how it works."""


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    assert struct.unpack_from('<I', d, TICK_LIT - LOAD)[0] == GATE
    assert struct.unpack_from('<I', d, HIT_LIT - LOAD)[0] == GROUND
    tick, tick_relocs = code_tick()
    gate, gate_relocs = code_gate()
    pose, pose_relocs = code_pose()
    poses = bytearray(char_table.SIZE)
    for i, n in POSES.items():
        poses[i] = n
    a = code_parry()
    frags = a.build()
    assert a.labels['parry'] == BLOCKS['P1'][0]
    for k, b in frags.items():
        s, e = BLOCKS[k]
        if k in STRINGS:
            assert all(c >= 0x20 or c in (0, 10) for c in d[s - LOAD:e - LOAD]), k
    L = HEADER.splitlines() + ['', 'file ' + FILE]
    L.append(caves.edit_line(TICK_LIT, d[TICK_LIT - LOAD:TICK_LIT - LOAD + 4], '{parry.tick}',
                             'frame routine: move-check gate -> tap timers, then the gate'))
    L.append(caves.edit_line(HIT_LIT, d[HIT_LIT - LOAD:HIT_LIT - LOAD + 4], '{parry.gate}',
                             'hit routine: on the ground? -> the same, then the parry check'))
    L += ['', '# The code and the tap timers: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('parry.tick', tick, tick_relocs, at=TICK[0], note='tap timers, then the gate')
    L += caves.piece_lines('parry.table', bytes(TABLE_SIZE), at=TABLE[0],
                           note='tap timers: a forward and a down byte per character')
    L += caves.piece_lines('parry.gate', gate, gate_relocs, note='the parry for the characters who have it')
    L += caves.piece_lines('parry.chars', bytes(char_table.SIZE),
                           note='a byte per character id: 1 = can parry')
    L += caves.piece_lines('parry.pose', pose, pose_relocs, note='the parry pose, then the hit routine exit')
    L += caves.piece_lines('parry.poses', bytes(poses),
                           note='parry pose by character id: a special-move animation, 0 = guard pose')
    notes = {'P1': 'parry: ground call, hitstun and back checks',
             'P2': 'parry: free action check',
             'P3': 'parry: unguardable, height, timers',
             'P4': 'parry: tap checks and the parry',
             'N': 'parry: out of the guard pose, buffered presses, move checks',
             'S': 'parry: attacker frozen longer, flash, sound, then the pose'}
    for k, b in frags.items():
        L += caves.piece_lines('parry.' + k, b, a.relocs[k], at=BLOCKS[k][0], note=notes[k])
    out.write_text('\n'.join(L) + '\n')
    if len(sys.argv) == 1:
        char_table.char_patches('parry', 'parry.chars', 'Parry', 'parry')
        char_table.write_features('parry', 'parry', 'parry', old=['parry: parry'])
    print(f'wrote {out}: gate {len(gate)}, pose {len(pose)}, tick {len(tick)}, table {TABLE_SIZE}, '
          + ', '.join(f'{k} {len(b)}' for k, b in frags.items()) + ' bytes')


if __name__ == '__main__':
    main()
