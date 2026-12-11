"""MvC2 TAC (Marvelous Mayhem): writes patches/tac.patch.

  python tools/tac.py [DIR]       (DIR defaults to patches/)

A tag (LP+LK for the first partner, HP+HK for the second, as the game's own)
also works in the air while the opponent is in hitstun (not in a hyper combo, so
mashing one out doesn't tag; never on the ground): the move is cut short and the tag
plays as usual (the point character calls the partner, then leaves; the partner
comes in with their tag attack). A tag
started in the air (a super jump, a jump, flight) stays at that height. The
partner's tag attack comes in as far above its usual height as the opponent is
above the floor, so it lines up with the opponent wherever they are (a juggled
or jumping opponent too).

How the game tags (1ST_READ.BIN):

 - The tag check 0x8C05496C (r4 = point character), which every character's
   move checks call (S_PLxxA.BIN), refuses in the air (+0x1F9 2 or 3), when the
   team or match says no (*(*0x8C2896B0) >= 5; the byte at *0x8C2896B0 + 52 +
   side above 1; +0x1F1 set), and through the "may act" check 0x8C0559DA, which
   refuses during a special (0x15), a tag (0x1C) and other moves. Then LP+LK (the
   game's button check 0x8C055CF6, both new this frame in +0x348) picks partner
   1, HP+HK partner 2; the partner (team row *0x8C2896B0 + 24 + side * 12, a
   pointer per member) must be free (+0x2A0 zero) and alive (+0x420, its health,
   not zero), else the other one is tried (this patch also wants it out of action 0x1C, a team hyper's). The tag: +0x257 = the partner (1 or 2), action 0x1C through
   0x8C0530D8, +6 = +7 = 0, +0x256 = 0 (the tag out).
 - Action 0x1C's tick (0x8C0499EA) runs a sub-type by +0x256 (table 0x8C14E738);
   sub-type 0, the tag out, runs states by +6 (table 0x8C14E768): state 0
   (0x8C049A18) puts the character on the floor (+0x38 = +0x41C, +0x1F9 = 0),
   turns it to face the opponent (0x8C05218A, through the literal 0x8C049A78) and
   plays the call; state 1 counts 16 frames and sets +0x254 = 1; the team loop
   (0x8C04401C) then runs entry 1 of 0x8C14DFC4, 0x8C04406E (r13 = point): the
   partner gets action 0x1C sub-type 9 (its tag attack), x at the screen edge and
   y = its floor + 137.14 (0x8C044120), then turns to face the opponent
   (0x8C05218A, through the literal 0x8C044190). The point's own leaving
   (sub-type 2, 0x8C049AE0) has an airborne version (+0x1F9 == 2).

What this patch does (the new code is pieces the build places in free space,
tools/caves.py):

 - `tick`: the action handler's dispatch (0x8C047BCC, which calls the action's
   tick from the table 0x8C14E5FC by +0x1D0) jumps to it instead (0x8C047C02 and
   its literal 0x8C047C3C), for every character and action; it ends by calling the
   action's tick as the game does. It doesn't run in hitstop or a freeze. For a
   person's character (+0x525 == 0) not being hit itself (+5 == 0), with the
   opponent (+0x20C) in hitstun (+0x05 == 3): only in the air (+0x1F9 == 2), in
   any action but a tag (0x1C) or a hyper combo (action 0x1D begun by the hyper
   start: slot +3, set on its first frame and while +0x327 or +0x328 is on, kept
   until the action changes; specials that use 0x1D too, Cammy's Cannon Drill,
   Ken's roll, can be TAC'd after their first frame); never on the ground.
   Then the tag check's
   own tests but the air and "may act" ones, and the buttons: LP+LK (or HP+HK)
   both held (+0x340) and one of them new this frame (+0x348) or in the hitstop
   just over (+0x352). On a tag it does what the tag check does, marks the tag and
   notes the character's height in its slot (`state`, 8 bytes a character slot,
   (char >> 10) & 7: +0 the tag, 1 from the ground or 3 from the air; +1 placing;
   +2 the partner's recovery mark; +3 in a hyper combo; +4 y), and skips the action's tick this frame.
 - Limits (from a recording of air combos): not while the opponent's last hit
   sends it into a flying screen (its +0x234, set by the air combo ender's hit
   and kept until it lands; 0 for every other hit, the launcher's too). Each
   character once a combo: a byte per side after the slots (`state` +64 + side)
   has a bit per slot brought in by a TAC, and the one who tagged out (so the
   character who started the combo can't be TAC'd back in); it is cleared whenever the opponent
   isn't in hitstun. Calling a partner already brought in does nothing (the
   other partner isn't tried, as it is for a busy or KO'd one). A bar of meter: the side's level (byte at
   0x8C28964A + side) must be 1 or more, and loses 1.
 - `keep`: the tag out's face call (literal 0x8C049A78). An air tag gets its
   height and +0x1F9 = 2 back after state 0 put it on the floor. A tag of this
   patch skips the call's wait: state 0 sets +0x1C = 16, the frames state 1
   counts before the partner comes in; this sets it to 0. It is marked for
   `place`; the game's own tags clear the marks.
 - Recovery: `place` marks the partner (its slot +2). Its tag attack plays out as
   usual; while it is airborne (+0x1F9 == 2) the mark becomes 2, and the first
   frame it is on the ground again, still in the tag action (its landing), it is
   put in standing neutral facing the opponent, so it can act at once.
 - `place`: the partner's face call (literal 0x8C044190). After a tag of this
   patch the partner's y gets the opponent's height above its floor added (the
   point's opponent, +0x20C; nothing when it is on the floor).
 - Speed: while it is in the air in its tag attack, the partner moves TAG_BOOST
   (a quarter) more of its x speed a frame (the tick adds it to its x).

The tick runs after the move checks and not in hitstop or a freeze, so a tag
pressed in hitstop comes out on the first frame after it.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches'
FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
BASE = 0x8C000000              # any 4-aligned base: the pieces are placed later

TICKS = 0x8C14E5FC             # action tick table: a handler per action
NORMAL, SPECIAL, HYPER = 0x14, 0x15, 0x1D   # not a hyper combo: the buttons mashed in one would tag
HOOK = 0x8C047C02              # the action handler's dispatch (0x8C047BCC): by +0x1D0 through TICKS
HOOK_OLD = bytes.fromhex('1190e364ec030cd03c6308433e022b42f66e')
HOOK_NEW = bytes.fromhex('e3640dd02b40f66e')   # mov r14,r4 ; mov.l HOOK_LIT,r0 ; jmp @r0 ; mov.l @r15+,r14
HOOK_LIT = 0x8C047C3C          # its literal: TICKS, then {tac.tick} (only 0x8C047C08 reads it)
SET_IDLE = 0x8C0532A8          # set_action (r4, r5 = 0: standing)
AIR_NEUTRAL = 0x8C05176E       # end of an air move: the air state
AIR_ALLOT = 17                 # air normals allowed (as a jump gives)
KEEP_LIT = 0x8C049A78          # tag out, state 0: its face call
PLACE_LIT = 0x8C044190         # partner coming in: its face call
FACE = 0x8C05218A              # what both hold
SET_ACTION = 0x8C0530D8        # (r4 char, r5 action), as the tag check calls it
TEAM = 0x8C2896B0              # -> team data: +0 phase, +24 rows (side * 12, a pointer per member), +52 + side
GS = 0x8C26823C
TAG_ACTION = 0x1C
LEVEL = 0x8C28964A             # meter level (bars), a byte per side
TAG_BOOST = 0.25               # a TAC partner's tag attack moves this much faster across
LP_LK, HP_HK = 0x0240, 0x0120


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))


def slot(a, n, m):
    """Rn = state + ((Rm >> 10) & 7) * 8. Uses r0."""
    a.w(0x6003 | n << 8 | m << 4)  # mov Rm,Rn
    a.w(0x4019 | n << 8)           # shlr8 Rn
    a.w(0x4009 | n << 8)           # shlr2 Rn
    a.w(0xE007)                    # mov #7,r0
    a.w(0x2009 | n << 8)           # and r0,Rn
    a.w(0x4008 | n << 8)           # shll2 Rn
    a.w(0x4000 | n << 8)           # shll Rn             8 bytes a slot
    a.movl(0, 'STATE')             # mov.l STATE,r0
    a.w(0x300C | n << 8)           # add r0,Rn


def flt(a, n, l):
    """FRn = the float at literal l. Uses r0."""
    a.movl(0, l)               # mov.l l,r0
    a.w(0x405A)                # lds r0,fpul
    a.w(0xF00D | n << 8)       # fsts fpul,FRn


def far(a, cond, l):
    """bt / bf to a label out of a conditional branch's reach: the other branch over a bra."""
    skip = f'_far{len(a.labels)}_{id(a) % 9973}_{cond}_{l}_{far.n}'
    far.n += 1
    (a.bf if cond == 'bt' else a.bt)(skip)
    bra(a, l)
    a.w(0x0009)                #  nop
    a.label(skip)


far.n = 0


def code_tick():
    """The action handler's dispatch (0x8C047C02, r4 = r14 = the character, its r14
    popped): TAC's recovery and tag, else the action's own tick."""
    a = Asm(BASE)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x6E43)                # mov r4,r14
    # A partner brought in by a TAC: its tag attack plays out, and it recovers as it
    # lands (no landing frames). +2 of its slot: 1 brought in, 2 seen in the air.
    slot(a, 1, 14)             # r1 = this character's slot
    a.w(0x8412)                # mov.b @(2,r1),r0      marked by `place`?
    a.w(0x2008)                # tst r0,r0
    a.bt('tag')
    a.w(0x6203)                # mov r0,r2             the mark
    a.movw(0, 'R1D0')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | TAG_ACTION)   # cmp/eq #0x1C,r0       still its tag attack?
    a.bf('unmark')
    a.movw(0, 'R1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x8802)                # cmp/eq #2,r0          in the air?
    a.bf('landed')
    a.w(0xE002)                # mov #2,r0
    a.w(0x8012)                # mov.b r0,@(2,r1)      seen in the air
    a.w(0xE05C)                # mov #92,r0
    a.w(0xF2E6)                # fmov @(r0,r14),fr2    its x speed
    flt(a, 3, 'BOOST')
    a.w(0xF232)                # fmul fr3,fr2
    a.w(0xE034)                # mov #52,r0
    a.w(0xF3E6)                # fmov @(r0,r14),fr3
    a.w(0xF320)                # fadd fr2,fr3
    a.w(0xFE37)                # fmov fr3,@(r0,r14)    TAG_BOOST more of it: crosses faster
    bra(a, 'orig')
    a.w(0x0009)                #  nop
    a.label('landed')
    a.w(0x6023)                # mov r2,r0
    a.w(0x8802)                # cmp/eq #2,r0          has been in the air: it has landed
    far(a, 'bf', 'orig')
    a.w(0xE000)                # mov #0,r0
    a.w(0x8012)                # mov.b r0,@(2,r1)      used
    a.movl(0, 'FACE')          # mov.l FACE,r0
    a.w(0x400B)                # jsr @r0               face the opponent
    a.w(0x64E3)                #  mov r14,r4
    a.w(0xF48D)                # fldi0 fr4
    for off in (92, 96, 104, 108):   # velocity and acceleration
        a.w(0xE000 | off)      # mov #off,r0
        a.w(0xFE47)            # fmov fr4,@(r0,r14)
    a.w(0x64E3)                # mov r14,r4
    a.w(0xE500)                # mov #0,r5             standing: free to act
    a.movl(0, 'IDLE')          # mov.l SET_ACTION,r0
    a.w(0x400B)                # jsr @r0
    a.w(0x0009)                #  nop
    bra(a, 'done')
    a.w(0x0009)                #  nop
    a.label('unmark')
    a.w(0xE000)                # mov #0,r0
    a.w(0x8012)                # mov.b r0,@(2,r1)      its tag attack is over
    # The tag.
    a.label('tag')
    # A hyper combo: +3 of the slot. In action 0x1D, set on its first frame (+6 == 0)
    # and while the hyper start's bytes are on (+0x328 from its 2nd frame, +0x327 after
    # the flash: a recording of Cammy's hypers); kept while the action stays 0x1D,
    # cleared when it changes. Specials that use action 0x1D without the hyper start
    # (Cammy's Cannon Drill, Ken's roll) leave both bytes 0: only their first frame counts.
    slot(a, 1, 14)             # r1 = this character's slot
    a.movw(0, 'R1D0')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | HYPER)        # cmp/eq #0x1D,r0
    a.bf('nohyper')
    a.w(0x84E6)                # mov.b @(6,r14),r0
    a.w(0x2008)                # tst r0,r0
    a.bt('ishyper')            # its first frame
    a.movw(0, 'R327')          # mov.w 0x327,r0
    a.w(0x02EC)                # mov.b @(r0,r14),r2
    a.w(0x7001)                # add #1,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    +0x328
    a.w(0x202B)                # or r2,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('hypered')            # neither: as it was
    a.label('ishyper')
    a.w(0xE001)                # mov #1,r0
    bra(a, 'hypered')
    a.w(0x8013)                #  mov.b r0,@(3,r1)     a hyper combo
    a.label('nohyper')
    a.w(0xE000)                # mov #0,r0
    a.w(0x8013)                # mov.b r0,@(3,r1)      not in action 0x1D
    a.label('hypered')
    # A combo's TACs: the side's mask (state +64 + side) of characters brought in by
    # one, cleared whenever the opponent isn't in hitstun (the combo is over).
    a.movw(0, 'R20C')          # mov.w 0x20C,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    the opponent
    a.w(0x8415)                # mov.b @(5,r1),r0
    a.w(0x8803)                # cmp/eq #3,r0          in hitstun: the combo goes on
    a.bt('incombo')
    a.movl(1, 'STATE')         # mov.l STATE,r1
    a.w(0x7140)                # add #64,r1
    a.w(0x84E2)                # mov.b @(2,r14),r0     side
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x310C)                # add r0,r1
    a.w(0xE000)                # mov #0,r0
    a.w(0x2100)                # mov.b r0,@r1          no TACs yet
    a.label('incombo')
    bra(a, 'pooled')
    a.w(0x0009)                #  nop
    for k, v in (('R1D0', 0x1D0), ('R1F9', 0x1F9), ('R20C', 0x20C), ('R327', 0x327)):
        a.word(k, v)           # the recovery's and the combo mask's (the pool below is far)
    a.label('pooled')
    a.movw(0, 'K525')          # mov.w 0x525,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x2008)                # tst r0,r0
    far(a, 'bf', 'orig')               # the CPU's character
    a.movw(0, 'K1F1')          # mov.w 0x1F1,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x2008)                # tst r0,r0
    far(a, 'bf', 'orig')               # no tag now (the tag check's test)
    a.w(0x84E5)                # mov.b @(5,r14),r0
    a.w(0x2008)                # tst r0,r0
    far(a, 'bf', 'orig')               # being hit or thrown itself
    a.movw(0, 'K20C')          # mov.w 0x20C,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    the opponent
    a.w(0x8415)                # mov.b @(5,r1),r0
    a.w(0x8803)                # cmp/eq #3,r0          in hitstun?
    far(a, 'bf', 'orig')               # no (free, or blocking)
    a.movw(0, 'K234')          # mov.w 0x234,r0
    a.w(0x001C)                # mov.b @(r0,r1),r0     its last hit
    a.w(0x2008)                # tst r0,r0             sends it into a flying screen?
    far(a, 'bf', 'orig')
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x6303)                # mov r0,r3             action
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x8802)                # cmp/eq #2,r0          in the air? (only there: never on
    far(a, 'bf', 'orig')       # the ground, standing, crouching or in a ground move)
    a.w(0x6033)                # mov r3,r0
    a.w(0x8800 | TAG_ACTION)   # cmp/eq #0x1C,r0       in the air: anything but a tag
    far(a, 'bt', 'orig')
    a.w(0x8800 | HYPER)        # cmp/eq #0x1D,r0       or a hyper combo
    a.bf('team')
    slot(a, 1, 14)
    a.w(0x8413)                # mov.b @(3,r1),r0      a hyper (not a special using 0x1D)?
    a.w(0x2008)                # tst r0,r0
    far(a, 'bf', 'orig')
    a.label('team')
    a.movl(1, 'TEAM')          # mov.l TEAM,r1
    a.w(0x6512)                # mov.l @r1,r5          team data
    a.w(0x6050)                # mov.b @r5,r0
    a.w(0x600C)                # extu.b r0,r0
    a.w(0xE105)                # mov #5,r1
    a.w(0x3013)                # cmp/ge r1,r0
    far(a, 'bt', 'orig')               # no tags in this phase
    a.w(0x84E2)                # mov.b @(2,r14),r0     side
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x6703)                # mov r0,r7
    a.w(0x6353)                # mov r5,r3
    a.w(0x7334)                # add #52,r3
    a.w(0x330C)                # add r0,r3
    a.w(0x6230)                # mov.b @r3,r2
    a.w(0xE101)                # mov #1,r1
    a.w(0x3217)                # cmp/gt r1,r2
    far(a, 'bt', 'orig')               # (the tag check's test)
    # Both buttons held, one of them pressed now or in the hitstop just over.
    a.movw(0, 'K340')          # mov.w 0x340,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    held
    a.movw(0, 'K348')          # mov.w 0x348,r0
    a.w(0x02ED)                # mov.w @(r0,r14),r2    new this frame
    a.movw(0, 'K352')          # mov.w 0x352,r0
    a.w(0x03ED)                # mov.w @(r0,r14),r3    new in hitstop
    a.w(0x223B)                # or r3,r2
    a.movw(3, 'KLL')           # mov.w LP+LK,r3
    a.w(0x6013)                # mov r1,r0
    a.w(0x2039)                # and r3,r0
    a.w(0x3030)                # cmp/eq r3,r0          both held?
    a.bf('hh')
    a.w(0x2238)                # tst r3,r2             one of them new?
    a.bf('one')
    a.label('hh')
    a.movw(3, 'KHH')           # mov.w HP+HK,r3
    a.w(0x6013)                # mov r1,r0
    a.w(0x2039)                # and r3,r0
    a.w(0x3030)                # cmp/eq r3,r0
    far(a, 'bf', 'orig')               # no tag pressed
    a.w(0x2238)                # tst r3,r2
    far(a, 'bt', 'orig')
    bra(a, 'row')
    a.w(0xE602)                #  mov #2,r6           partner 2
    a.label('one')
    a.w(0xE601)                # mov #1,r6             partner 1
    a.label('row')
    a.w(0x6073)                # mov r7,r0
    a.w(0x4000)                # shll r0
    a.w(0x307C)                # add r7,r0
    a.w(0x4008)                # shll2 r0              side * 12
    a.w(0x305C)                # add r5,r0
    a.w(0x7018)                # add #24,r0
    a.w(0x6703)                # mov r0,r7             the side's team row
    a.w(0xE302)                # mov #2,r3             the partner pressed, then the other
    a.label('try')
    a.w(0x6063)                # mov r6,r0
    a.w(0x4008)                # shll2 r0
    a.w(0x027E)                # mov.l @(r0,r7),r2     the partner
    a.movw(0, 'K2A0')          # mov.w 0x2A0,r0
    a.w(0x012D)                # mov.w @(r0,r2),r1
    a.w(0x2118)                # tst r1,r1
    a.bf('next')               # busy (the game's tag check refuses this too)
    a.movw(0, 'K420')          # mov.w 0x420,r0
    a.w(0x012D)                # mov.w @(r0,r2),r1     its health
    a.w(0x2118)                # tst r1,r1
    a.bt('next')               # none: KO'd
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x002C)                # mov.b @(r0,r2),r0     its action
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | TAG_ACTION)   # cmp/eq #0x1C,r0
    a.bt('next')               # in a tag or a team hyper combo
    a.w(0x6423)                # mov r2,r4
    a.w(0x4419)                # shlr8 r4
    a.w(0x4409)                # shlr2 r4
    a.w(0xE007)                # mov #7,r0
    a.w(0x2409)                # and r0,r4             its slot
    a.w(0xE001)                # mov #1,r0
    a.w(0x404D)                # shld r4,r0
    a.w(0x6403)                # mov r0,r4             its bit
    a.movl(1, 'STATE')         # mov.l STATE,r1
    a.w(0x7140)                # add #64,r1
    a.w(0x84E2)                # mov.b @(2,r14),r0     side
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x310C)                # add r0,r1             the side's mask
    a.w(0x6010)                # mov.b @r1,r0
    a.w(0x2048)                # tst r4,r0
    a.bt('go')                 # not brought in by a TAC in this combo yet
    bra(a, 'orig')             # it was: no TAC (not the other partner instead)
    a.w(0x0009)                #  nop
    a.label('next')
    a.w(0x6063)                # mov r6,r0
    a.w(0xCA03)                # xor #3,r0
    a.w(0x6603)                # mov r0,r6             the other partner
    a.w(0x4310)                # dt r3
    a.bf('try')
    bra(a, 'orig')             # neither can come in
    a.w(0x0009)                #  nop
    a.label('go')
    a.w(0x84E2)                # mov.b @(2,r14),r0     side
    a.w(0x600C)                # extu.b r0,r0
    a.movl(5, 'LEVEL')         # mov.l LEVEL,r5
    a.w(0x350C)                # add r0,r5             the side's meter level
    a.w(0x6050)                # mov.b @r5,r0
    a.w(0x2008)                # tst r0,r0
    far(a, 'bt', 'orig')       # not a bar
    a.w(0x70FF)                # add #-1,r0
    a.w(0x2500)                # mov.b r0,@r5          a bar spent
    a.w(0x63E3)                # mov r14,r3
    a.w(0x4319)                # shlr8 r3
    a.w(0x4309)                # shlr2 r3
    a.w(0xE007)                # mov #7,r0
    a.w(0x2309)                # and r0,r3             this character's slot
    a.w(0xE001)                # mov #1,r0
    a.w(0x403D)                # shld r3,r0
    a.w(0x240B)                # or r0,r4              its bit too (the combo's starter)
    a.w(0x6010)                # mov.b @r1,r0
    a.w(0x204B)                # or r4,r0
    a.w(0x2100)                # mov.b r0,@r1          both: no TAC to either again this combo
    slot(a, 1, 14)             # r1 = this character's slot
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8802)                # cmp/eq #2,r0          in the air?
    a.w(0x0029)                # movt r0
    a.w(0x300C)                # add r0,r0
    a.w(0x7001)                # add #1,r0
    a.w(0x2100)                # mov.b r0,@r1          +0 the tag: 1 ground, 3 air
    a.w(0xE038)                # mov #56,r0
    a.w(0xF2E6)                # fmov @(r0,r14),fr2    height
    a.w(0x7104)                # add #4,r1
    a.w(0xF12A)                # fmov fr2,@r1          +4 y
    a.movw(0, 'K257')          # mov.w 0x257,r0
    a.w(0x0E64)                # mov.b r6,@(r0,r14)    the partner (as the tag check)
    a.w(0x64E3)                # mov r14,r4
    a.movl(0, 'SETACT')        # mov.l SET_ACTION,r0
    a.w(0x400B)                # jsr @r0               action 0x1C: the tag
    a.w(0xE500 | TAG_ACTION)   #  mov #28,r5
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E7)                # mov.b r0,@(7,r14)
    a.w(0x80E6)                # mov.b r0,@(6,r14)     state 0
    a.w(0x6203)                # mov r0,r2
    a.movw(0, 'K256')          # mov.w 0x256,r0
    a.w(0x0E24)                # mov.b r2,@(r0,r14)    sub-type 0: the tag out
    a.label('done')
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts                   (no action tick this frame)
    a.w(0x0009)                #  nop
    a.label('orig')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x4F26)                # lds.l @r15+,pr
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x034C)                # mov.b @(r0,r4),r3     action
    a.w(0x633C)                # extu.b r3,r3
    a.w(0x4308)                # shll2 r3
    a.movl(0, 'TICKS')         # mov.l TICKS,r0
    a.w(0x023E)                # mov.l @(r0,r3),r2
    a.w(0x422B)                # jmp @r2               its tick, as the game does
    a.w(0x0009)                #  nop
    for k, v in (('K525', 0x525), ('K1F1', 0x1F1), ('K19E', 0x19E), ('K20C', 0x20C), ('K340', 0x340),
                 ('K348', 0x348), ('K352', 0x352), ('KLL', LP_LK), ('KHH', HP_HK), ('K2A0', 0x2A0),
                 ('K420', 0x420), ('K1D0', 0x1D0), ('K1F9', 0x1F9), ('K257', 0x257), ('K256', 0x256),
                 ('K1D6', 0x1D6), ('K234', 0x234)):
        a.word(k, v)
    a.long('TICKS', TICKS)
    a.long('TEAM', TEAM)
    a.long('LEVEL', LEVEL)
    a.long('BOOST', struct.unpack('<I', struct.pack('<f', TAG_BOOST))[0])
    a.long('STATE', Sym('tac.state'))
    a.long('SETACT', SET_ACTION)
    a.long('IDLE', SET_IDLE)
    a.long('FACE', FACE)
    a.long('AIRN', AIR_NEUTRAL)
    out = a.build()
    return out, a.labels, a.relocs


def code_keep():
    """Tag out, state 0, its face call (r4 = the point character, on the floor now)."""
    a = Asm(BASE)
    slot(a, 1, 4)              # r1 = its slot
    a.w(0x6010)                # mov.b @r1,r0          this patch's tag?
    a.w(0x8011)                # mov.b r0,@(1,r1)      placing = that
    a.w(0xE200)                # mov #0,r2
    a.w(0x2120)                # mov.b r2,@r1          used
    a.w(0x2008)                # tst r0,r0
    a.bt('face')               # the game's own tag: as ever
    a.w(0x6303)                # mov r0,r3
    a.w(0x6023)                # mov r2,r0
    a.w(0x814E)                # mov.w r0,@(28,r4)     the call: no wait (16 frames) before
    a.w(0x6033)                # mov r3,r0             the partner comes in
    a.w(0xC802)                # tst #2,r0
    a.bt('face')               # a tag from the ground
    a.w(0x7104)                # add #4,r1
    a.w(0xF218)                # fmov @r1,fr2          its height
    a.w(0xE038)                # mov #56,r0
    a.w(0xF427)                # fmov fr2,@(r0,r4)     back where it was
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0xE202)                # mov #2,r2
    a.w(0x0424)                # mov.b r2,@(r0,r4)     and in the air
    a.label('face')
    a.movl(0, 'FACE')          # mov.l FACE,r0
    a.w(0x402B)                # jmp @r0
    a.w(0x0009)                #  nop
    a.word('K1F9', 0x1F9)
    a.long('STATE', Sym('tac.state'))
    a.long('FACE', FACE)
    out = a.build()
    return out, a.labels, a.relocs


def code_place():
    """The partner coming in, its face call (r4 = partner, r13 = the point)."""
    a = Asm(BASE)
    slot(a, 1, 13)             # r1 = the point's slot
    a.w(0x8411)                # mov.b @(1,r1),r0      after this patch's tag?
    a.w(0x2008)                # tst r0,r0
    a.bt('face')
    a.w(0xE000)                # mov #0,r0
    a.w(0x8011)                # mov.b r0,@(1,r1)      used
    slot(a, 2, 4)              # r2 = the partner's slot
    a.w(0xE001)                # mov #1,r0
    a.w(0x8022)                # mov.b r0,@(2,r2)      it recovers as its tag attack lands
    a.movw(0, 'K20C')          # mov.w 0x20C,r0
    a.w(0x02DE)                # mov.l @(r0,r13),r2    the opponent
    a.w(0xE038)                # mov #56,r0
    a.w(0xF226)                # fmov @(r0,r2),fr2     its y
    a.movw(0, 'K41C')          # mov.w 0x41C,r0
    a.w(0xF326)                # fmov @(r0,r2),fr3     its floor
    a.w(0xF231)                # fsub fr3,fr2          above the floor
    a.w(0xF38D)                # fldi0 fr3
    a.w(0xF235)                # fcmp/gt fr3,fr2
    a.bf('face')               # on the floor: the usual height
    a.w(0xE038)                # mov #56,r0
    a.w(0xF346)                # fmov @(r0,r4),fr3     the partner's y
    a.w(0xF320)                # fadd fr2,fr3
    a.w(0xF437)                # fmov fr3,@(r0,r4)     that much higher
    a.label('face')
    a.movl(0, 'FACE')          # mov.l FACE,r0
    a.w(0x402B)                # jmp @r0
    a.w(0x0009)                #  nop
    a.word('K20C', 0x20C)
    a.word('K41C', 0x41C)
    a.long('STATE', Sym('tac.state'))
    a.long('FACE', FACE)
    out = a.build()
    return out, a.labels, a.relocs


HEADER = """# MvC2 TAC (Marvelous Mayhem). Generated by tools/tac.py; edit that, not this file.
#
# A tag (LP+LK or HP+HK) in the air while the opponent is in hitstun, for a bar: the
# partner's tag attack comes in faster, at the opponent's height, and recovers
# on landing. Once a character a combo; not in a flying screen or a hyper combo. See
# tools/tac.py for how it works."""


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    word = lambda a: d[a - LOAD:a - LOAD + 4]
    u32 = lambda a: struct.unpack('<I', word(a))[0]
    assert d[HOOK - LOAD:HOOK - LOAD + len(HOOK_OLD)] == HOOK_OLD and u32(HOOK_LIT) == TICKS
    assert u32(KEEP_LIT) == FACE and u32(PLACE_LIT) == FACE
    tick, tl, tr = code_tick()
    keep, _, kr = code_keep()
    place, _, pr = code_place()
    L = HEADER.splitlines() + ['', 'file ' + FILE]
    L.append(f'{HOOK:08X}  {HOOK_OLD[:len(HOOK_NEW)].hex(" ")} -> {HOOK_NEW.hex(" ")}'
             '   # action dispatch -> its literal (tac.tick)')
    L.append(caves.edit_line(HOOK_LIT, word(HOOK_LIT), '{tac.tick}', 'was the action tick table: TAC first'))
    L.append(caves.edit_line(KEEP_LIT, word(KEEP_LIT), '{tac.keep}', 'tag out: face call -> keep an air height'))
    L.append(caves.edit_line(PLACE_LIT, word(PLACE_LIT), '{tac.place}', 'partner in: face call -> the opponent height'))
    L += ['', '# The code and data: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('tac.tick', tick, tr,
                           note="every action tick: a TAC partner's recovery, a tag, else the action's tick")
    L += caves.piece_lines('tac.keep', keep, kr, note='tag out from the air: keep its height')
    L += caves.piece_lines('tac.place', place, pr, note="after a tag of this patch: the partner as high as the opponent is")
    L += caves.piece_lines('tac.state', bytes(72), note='8 bytes a character slot: tag (1 ground, 3 air), placing, recovery mark, hyper, y; then a byte per side: the slots TAC\'d in this combo')
    out = outdir / 'tac.patch'
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out}: tick {len(tick)}, keep {len(keep)}, place {len(place)} bytes of code')


if __name__ == '__main__':
    main()
