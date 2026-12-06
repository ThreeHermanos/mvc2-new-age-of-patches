"""Universal Cancel (Marvelous Mayhem): writes patches/universal_cancel.patch and
patches/universal_cancel_pp.patch.

  python tools/universal_cancel.py [DIR]       (DIR defaults to patches/)

universal_cancel_pp is the same with LP+HP as a second cancel button (step 6); the
two touch the same bytes, so only one can be built.

Pressing LP+HK during a normal, special or hyper move cancels it for half a bar of
meter: on the ground the character goes straight to standing idle (or dashes
forward, if forward is held); in the air
they go to the super jump's air state (or back into flight, if flying).

Buttons (+0x340 held, +0x348/+0x34E new this frame, recorded on a pad): LP 0x0200,
HP 0x0100, LK 0x0040, HK 0x0020, assists 0x0080/0x0010, directions 0x3C00. No
move's command record or button check uses LP+HK (0x0220).

How it works (1ST_READ.BIN; the new code is in unused library code, three
blocks nothing on the disc calls, branches to, loads from or points into, and
which a RAM snapshot of a match shows unchanged):

 1. Hook. The per-character frame routine (0x8C047758) refreshes the character's
    input fields by calling 0x8C04FC20 through a literal (0x8C0477F4) that only
    that call loads. It points at `cancel` instead, which calls 0x8C04FC20 and then
    checks for a cancel. This runs before the move checks (0x8C053CF4, which
    Flight and Magic ROM hook) and before the action tick, every frame the
    character reads input (+0x411 == 0).
 2. Check. LP and HK held and neither HP nor LK, at least one of them new this
    frame, and neither held two frames ago (+0x344; the input refresh keeps three
    frames of history at +0x342/+0x344/+0x346), so the two land at most a frame
    apart; and the current action (+0x1D0) is a normal (0x14), a special (0x15)
    or a hyper (0x1D). Throws, dashes, hit and block states are left alone. The
    button rules keep mashing (hypers that add hits, jab strings) from cancelling:
    a recording of mashing had HP or LK down with LP+HK, or LP and HK two frames
    apart, every time it cancelled; deliberate presses are one or the other.
 3. Meter. Half a bar: the fill (u16 at 0x8C289646 + 2*side, 144 a bar) loses 72,
    borrowing a level (byte at 0x8C28964A + side) when the fill is short. With
    less than half a bar in all, nothing happens. side = +0x02.
 4. Cancel. LP and HK are cleared from this frame's new presses (+0x348, +0x34E),
    so the move checks later in the frame don't start a new normal with them, and
    set in last frame's held (+0x34C), because the special-move matcher's button
    step (0x8C054F92) fires on held ^ last held (+0x34A ^ +0x34C), not on new
    presses: after a quarter circle (down-forward held into the cancel) it would
    otherwise start the special on top of the dash. The refresh rewrites +0x34C
    every frame. The character's command inputs in progress are cleared too
    (memset +0x364, 104 bytes: the game's own reset, as at 0x8C04F3A4), because the
    matcher fires on a release as well: a recording had a quarter circle done
    before the cancel come out as a hyper or a fireball when the buttons were let
    go a few frames after it. (Both done in the flash block, which runs first; the
    cancel block is full.)
    Ground (+0x1F9 != 2): with forward held (+0x34A & 0x0800; the input refresh
    turns +0x34A around for facing, +0x340 stays raw), zero velocity and set_action(0x0A), the forward
    dash, as the dash input (0x8C053F4E) starts it; otherwise turn to face the
    opponent (0x8C05218A), zero velocity, set_action(0) (standing idle). Air: unless flying (+0x201), +0x1FC = 2 (super
    jump); +0x1D6 = 17 (air-normal allowance, its landing value); then the game's
    own end-of-air-move routine 0x8C05176E, which goes to flight (action 0x18) when
    +0x201 is set, else to the super jump's air state (action 0x0E). So Flight,
    Storm and Magneto stay flying, and Magic ROM's air dash is available at once.
 5. Flash. Before the cancel, the hyper's flash (0x8C0FFADC, which the hyper start
    at 0x8C050A18 calls with its position) plays 100 units above the character's
    feet: a burst, then two rings 15 frames apart (objects 0x8C0FFA2A, 0x8C0FF83C,
    0x8C0FF93E). It's only the picture: the hyper's darkening and freeze come from
    another object (0x8C0EFDC0), and its handler doesn't wait for a freeze
    (its gate, *(0x8C26823C)+0x8D, is 0 in a match).
 6. LP+HP (universal_cancel_pp only). LP+HP is the button pair of most hypers (a
    motion plus both punches) and of the dash, so it is checked a frame late: the
    move checks of the frame the punches land run first and start a hyper if one
    was input. Right after the input refresh, `cancel` jumps to `pp` (CODE4), which
    looks at the frame before: LP and HP held and no kick (+0x342), not both held
    the frame before that (+0x344), neither held the frame before that (+0x346).
    A table (TABLE, unused library code; a byte per character at (char >> 9) & 15) keeps the action
    each frame at this point, so `pp` knows the action before last frame's move
    checks and the action after them:
      before a normal or special, now a normal or special -> cancel
      before a normal or special, now a hyper             -> the punches started
                                                             it: no cancel
      before a hyper, now a normal, special or hyper      -> cancel
    Anything else (a dash, a throw, hit) is left alone. A cancel goes to `move`
    (meter, flash, cancel) with r2 = LP+HP, which the flash keeps across its call
    and the cancel clears from the presses as it does LP+HK. Otherwise it goes on
    to the LP+HK check. The cancel lands a frame after the press, and the press
    may start a normal or special on that frame, which is then cancelled.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402

PP = False                     # set by main(): also cancel with LP+HP (the _pp patch)

ROOT = Path(__file__).resolve().parent.parent
FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
OUT = ROOT / 'patches'           # universal_cancel.patch, universal_cancel_pp.patch

HOOK_LIT = 0x8C0477F4          # literal of the frame routine's input-refresh call
INPUT = 0x8C04FC20             # input refresh (r4 char)
FACE = 0x8C05218A              # turn to face the opponent (r4 char)
SET_ACTION = 0x8C0532A8        # (r4 char, r5 action)
AIR_NEUTRAL = 0x8C05176E       # end of an air move: flight / super jump / jump air
LEVEL = 0x8C28964A             # meter level, byte per side
FILL = 0x8C289646              # meter fill, u16 per side, 144 a level
BUTTONS = 0x0220               # LP + HK
ATTACKS = 0x0360               # LP, HP, LK, HK
HALF = 72                      # half a level of fill
NORMAL, SPECIAL, HYPER = 0x14, 0x15, 0x1D   # actions that can be cancelled
FORWARD = 0x0800               # forward in +0x34A (held, turned around for facing); back 0x0400
DASH = 0x0A                    # forward dash action (the dash input's own set_action)
AIR_ALLOT = 17                 # +0x1D6 on landing
FLASH = 0x8C0FFADC             # the hyper's flash (burst, then two rings): (r4 &x,y,z)
RISE = 100                     # flash this far above the character's feet (+0x34 x,y,z)

# Unused library code (see the docstring).
CODE1 = (0x8C121350, 0x8C1213F0)   # check and meter
CODE2 = (0x8C123864, 0x8C1238F2)   # cancel
CODE3 = (0x8C11FC34, 0x8C11FC90)   # flash
CODE4 = (0x8C126B98, 0x8C126C12)   # LP+HP check (_pp only)
TABLE = (0x8C11E2C0, 0x8C11E2D0)   # _pp: last frame's action, a byte per character (unused library code)
MEMSET = 0x8C129728                # (r4 dest, r5 byte, r6 count)
CMDS, CMDS_LEN = 0x364, 104        # command-input states the game itself clears (as at 0x8C04F3A4)
PUNCHES = 0x0300                   # LP + HP


def code_check():
    a = Asm(CODE1[0])
    a.label('cancel')                # r4 = character (the caller's delay slot)
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.w(0x2FE6)                      # mov.l r14,@-r15
    a.movl(0, 'INPUT')               # mov.l INPUT,r0
    a.w(0x400B)                      # jsr @r0               the input refresh
    a.w(0x6E43)                      # mov r4,r14
    if PP:
        a.movl(0, 'PPCHK')           # mov.l CODE4,r0
        a.w(0x402B)                  # jmp @r0               LP+HP check, back to lphk
        a.w(0x0009)                  # nop
    a.label('lphk')
    a.movw(0, 'K340')                # mov.w 0x340,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    held
    a.movw(2, 'KBTN')                # mov.w 0x0220,r2       LP+HK
    a.movw(3, 'KATK')                # mov.w 0x0360,r3       LP HP LK HK
    a.w(0x2139)                      # and r3,r1
    a.w(0x3120)                      # cmp/eq r2,r1
    a.bf('exit')                     # not both held, or HP/LK held too (mashing)
    a.movw(0, 'K34E')                # mov.w 0x34E,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    new this frame
    a.w(0x2128)                      # tst r2,r1
    a.bt('exit')                     # neither is new
    a.movw(0, 'K344')                # mov.w 0x344,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    held two frames ago
    a.w(0x2128)                      # tst r2,r1
    a.bf('exit')                     # pressed more than a frame apart (mashing)
    a.movw(0, 'K1D0')                # mov.w 0x1D0,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0    action
    a.w(0x600C)                      # extu.b r0,r0
    a.w(0x8800 | NORMAL)             # cmp/eq #0x14,r0
    a.bt('move')
    a.w(0x8800 | SPECIAL)            # cmp/eq #0x15,r0
    a.bt('move')
    a.w(0x8800 | HYPER)              # cmp/eq #0x1D,r0
    a.bf('exit')
    a.label('move')
    a.w(0x84E2)                      # mov.b @(2,r14),r0     side
    a.w(0x600C)                      # extu.b r0,r0
    a.movl(3, 'LEVEL')               # mov.l LEVEL,r3
    a.w(0x330C)                      # add r0,r3             &level
    a.movl(4, 'FILL')                # mov.l FILL,r4
    a.w(0x4000)                      # shll r0
    a.w(0x340C)                      # add r0,r4             &fill
    a.w(0x6141)                      # mov.w @r4,r1
    a.w(0x611D)                      # extu.w r1,r1
    a.w(0xE600 | HALF)               # mov #72,r6
    a.w(0x3162)                      # cmp/hs r6,r1          fill >= 72
    a.bt('fromfill')
    a.w(0x6530)                      # mov.b @r3,r5
    a.w(0x2558)                      # tst r5,r5
    a.bt('exit')                     # less than half a bar in all
    a.w(0x75FF)                      # add #-1,r5
    a.w(0x2350)                      # mov.b r5,@r3          one level less
    a.f(lambda pc, L: 0xA000 | (((L['store'] - pc - 4) // 2) & 0xFFF))   # bra store
    a.w(0x7100 | HALF)               # add #72,r1            fill + 144 - 72
    a.label('fromfill')
    a.w(0x3168)                      # sub r6,r1
    a.label('store')
    a.w(0x2411)                      # mov.w r1,@r4
    a.movl(0, 'NEXT')                # mov.l CODE3,r0
    a.w(0x402B)                      # jmp @r0               flash, then the cancel
    a.w(0x0009)                      # nop
    a.label('exit')
    a.w(0x6EF6)                      # mov.l @r15+,r14
    a.w(0x4F26)                      # lds.l @r15+,pr
    a.w(0x000B)                      # rts
    a.w(0x0009)                      # nop
    a.word('K340', 0x340)
    a.word('K34E', 0x34E)
    a.word('K1D0', 0x1D0)
    a.word('KBTN', BUTTONS)
    a.word('KATK', ATTACKS)
    a.word('K344', 0x344)
    a.long('INPUT', INPUT)
    a.long('LEVEL', LEVEL)
    a.long('FILL', FILL)
    a.long('NEXT', CODE3[0])
    if PP:
        a.long('PPCHK', CODE4[0])
    code = a.build()
    assert CODE1[0] + len(code) <= CODE1[1], f'check: {len(code)} bytes'
    return code, a.labels


def code_flash():
    a = Asm(CODE3[0])
    if PP:
        a.w(0x2F26)                  # mov.l r2,@-r15        the cancel's buttons
    a.w(0x7FF4)                      # add #-12,r15          x, y, z on the stack
    a.w(0xE034)                      # mov #52,r0
    a.w(0xF3E6)                      # fmov.s @(r0,r14),fr3  x
    a.w(0xFF3A)                      # fmov.s fr3,@r15
    a.w(0xE038)                      # mov #56,r0
    a.w(0xF3E6)                      # fmov.s @(r0,r14),fr3  y
    a.w(0xE100 | RISE)               # mov #RISE,r1
    a.w(0x415A)                      # lds r1,fpul
    a.w(0xF42D)                      # float fpul,fr4
    a.w(0xF340)                      # fadd fr4,fr3
    a.w(0xE004)                      # mov #4,r0
    a.w(0xFF37)                      # fmov.s fr3,@(r0,r15)
    a.w(0xE03C)                      # mov #60,r0
    a.w(0xF3E6)                      # fmov.s @(r0,r14),fr3  z
    a.w(0xE008)                      # mov #8,r0
    a.w(0xFF37)                      # fmov.s fr3,@(r0,r15)
    a.movl(0, 'FLASH')               # mov.l FLASH,r0
    a.w(0x400B)                      # jsr @r0
    a.w(0x64F3)                      # mov r15,r4
    a.w(0x7F0C)                      # add #12,r15
    a.w(0x64E3)                      # mov r14,r4
    a.movw(0, 'KCMDS')               # mov.w 0x364,r0
    a.w(0x340C)                      # add r0,r4
    a.w(0xE500)                      # mov #0,r5
    a.movl(0, 'MEMSET')              # mov.l MEMSET,r0
    a.w(0x400B)                      # jsr @r0               no command input in progress
    a.w(0xE600 | CMDS_LEN)           # mov #104,r6
    if PP:
        a.w(0x62F6)                  # mov.l @r15+,r2        the cancel's buttons
    else:
        a.movw(2, 'KBTN')            # mov.w 0x0220,r2       LP+HK again
    a.movw(0, 'K34C')                # mov.w 0x34C,r0        last frame's held
    a.w(0x01ED)                      # mov.w @(r0,r14),r1
    a.w(0x212B)                      # or r2,r1
    a.w(0x0E15)                      # mov.w r1,@(r0,r14)    LP/HK not a change this frame
    a.movl(0, 'CANCEL')              # mov.l CODE2,r0
    a.w(0x402B)                      # jmp @r0               r2 = LP+HK, r14 = character
    a.w(0x0009)                      # nop
    if not PP:
        a.word('KBTN', BUTTONS)
    a.word('KCMDS', CMDS)
    a.word('K34C', 0x34C)
    a.long('FLASH', FLASH)
    a.long('CANCEL', CODE2[0])
    a.long('MEMSET', MEMSET)
    code = a.build()
    assert CODE3[0] + len(code) <= CODE3[1], f'flash: {len(code)} bytes'
    return code


def code_pp(L1):
    """LP+HP, a frame late: pressed last frame, and no hyper started from it."""
    a = Asm(CODE4[0])
    a.w(0x61E3)                      # mov r14,r1
    a.w(0x4119)                      # shlr8 r1
    a.w(0x4101)                      # shlr r1               char >> 9
    a.w(0xE00F)                      # mov #15,r0
    a.w(0x2019)                      # and r1,r0             1, 4, 7, 10, 12, 15
    a.movl(3, 'TABLE')               # mov.l TABLE,r3
    a.w(0x330C)                      # add r0,r3
    a.w(0x6530)                      # mov.b @r3,r5          last frame's action
    a.movw(0, 'K1D0')                # mov.w 0x1D0,r0
    a.w(0x06EC)                      # mov.b @(r0,r14),r6    this frame's action
    a.w(0x2360)                      # mov.b r6,@r3          kept for next frame
    a.movw(0, 'K342')                # mov.w 0x342,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    held last frame
    a.movw(7, 'KATK')                # mov.w 0x0360,r7       LP HP LK HK
    a.w(0x2179)                      # and r7,r1
    a.movw(2, 'KPP')                 # mov.w 0x0300,r2       LP+HP
    a.w(0x3120)                      # cmp/eq r2,r1
    a.bf('back')                     # not both, or a kick too (mashing)
    a.w(0x7002)                      # add #2,r0             0x344
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    held two frames ago
    a.w(0x2129)                      # and r2,r1
    a.w(0x3120)                      # cmp/eq r2,r1
    a.bt('back')                     # both already held: not new last frame
    a.w(0x7002)                      # add #2,r0             0x346
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    held three frames ago
    a.w(0x2128)                      # tst r2,r1
    a.bf('back')                     # pressed more than a frame apart (mashing)
    a.w(0x6053)                      # mov r5,r0             last frame's action
    a.w(0x8800 | HYPER)              # cmp/eq #0x1D,r0
    a.bt('prevh')
    a.w(0x8800 | NORMAL)             # cmp/eq #0x14,r0
    a.bt('cur')
    a.w(0x8800 | SPECIAL)            # cmp/eq #0x15,r0
    a.bf('back')
    a.label('cur')                   # was a normal or special: still one now
    a.w(0x6063)                      # mov r6,r0
    a.label('curcmp')
    a.w(0x8800 | NORMAL)             # cmp/eq #0x14,r0
    a.bt('go')
    a.w(0x8800 | SPECIAL)            # cmp/eq #0x15,r0
    a.bt('go')                       # a hyper now: it started from the punches
    a.label('back')
    a.movl(0, 'LPHK')                # mov.l lphk,r0
    a.w(0x402B)                      # jmp @r0               the LP+HK check
    a.w(0x0009)                      # nop
    a.label('prevh')                 # was a hyper: a normal, special or hyper now
    a.w(0x6063)                      # mov r6,r0
    a.w(0x8800 | HYPER)              # cmp/eq #0x1D,r0
    a.bf('curcmp')
    a.label('go')
    a.movl(0, 'MOVE')                # mov.l move,r0
    a.w(0x402B)                      # jmp @r0               meter, flash, cancel (r2 = LP+HP)
    a.w(0x0009)                      # nop
    a.word('K1D0', 0x1D0)
    a.word('K342', 0x342)
    a.word('KATK', ATTACKS)
    a.word('KPP', PUNCHES)
    a.long('TABLE', TABLE[0])
    a.long('LPHK', L1['lphk'])
    a.long('MOVE', L1['move'])
    code = a.build()
    assert CODE4[0] + len(code) <= CODE4[1], f'pp: {len(code)} bytes'
    return code


def code_cancel():
    a = Asm(CODE2[0])
    a.w(0x6227)                      # not r2,r2
    a.movw(0, 'K348')                # mov.w 0x348,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1
    a.w(0x2129)                      # and r2,r1
    a.w(0x0E15)                      # mov.w r1,@(r0,r14)    LP/HK no longer new
    a.movw(0, 'K34E')                # mov.w 0x34E,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1
    a.w(0x2129)                      # and r2,r1
    a.w(0x0E15)                      # mov.w r1,@(r0,r14)
    a.movw(0, 'K1F9')                # mov.w 0x1F9,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0
    a.w(0x8802)                      # cmp/eq #2,r0          airborne
    a.bt('air')
    a.movw(0, 'K34A')                # mov.w 0x34A,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    held, facing-relative
    a.movw(3, 'KFWD')                # mov.w 0x0800,r3       forward (facing-relative)
    a.w(0x2138)                      # tst r3,r1
    a.f(lambda pc, L: 0x8F00 | a._d8(L['still'] - pc - 4))   # bf/s still: forward held
    a.w(0xE500 | DASH)               # mov #10,r5            forward dash (both paths)
    a.movl(0, 'FACE')                # mov.l FACE,r0
    a.w(0x400B)                      # jsr @r0
    a.w(0x64E3)                      # mov r14,r4
    a.w(0xE500)                      # mov #0,r5             standing idle
    a.label('still')
    a.w(0xF48D)                      # fldi0 fr4
    for off in (92, 96, 104, 108):   # velocity and acceleration
        a.w(0xE000 | off)            # mov #off,r0
        a.w(0xFE47)                  # fmov fr4,@(r0,r14)
    a.movl(0, 'SET_ACTION')          # mov.l SET_ACTION,r0
    a.f(lambda pc, L: 0xA000 | (((L['call'] - pc - 4) // 2) & 0xFFF))    # bra call
    a.w(0x0009)                      # nop
    a.label('air')
    a.movw(0, 'K201')                # mov.w 0x201,r0
    a.w(0x01EC)                      # mov.b @(r0,r14),r1
    a.w(0x2118)                      # tst r1,r1
    a.bf('fly')                      # flying: no super jump flag
    a.movw(0, 'K1FC')                # mov.w 0x1FC,r0
    a.w(0xE102)                      # mov #2,r1
    a.w(0x0E14)                      # mov.b r1,@(r0,r14)    super jump
    a.label('fly')
    a.movw(0, 'K1D6')                # mov.w 0x1D6,r0
    a.w(0xE100 | AIR_ALLOT)          # mov #17,r1
    a.w(0x0E14)                      # mov.b r1,@(r0,r14)    air normals again
    a.movl(0, 'AIR')                 # mov.l AIR_NEUTRAL,r0
    a.label('call')
    a.w(0x400B)                      # jsr @r0
    a.w(0x64E3)                      # mov r14,r4
    a.w(0x6EF6)                      # mov.l @r15+,r14
    a.w(0x4F26)                      # lds.l @r15+,pr
    a.w(0x000B)                      # rts
    a.w(0x0009)                      # nop
    a.word('K348', 0x348)
    a.word('K34E', 0x34E)
    a.word('K34A', 0x34A)
    a.word('KFWD', FORWARD)
    a.word('K1F9', 0x1F9)
    a.word('K201', 0x201)
    a.word('K1FC', 0x1FC)
    a.word('K1D6', 0x1D6)
    a.long('FACE', FACE)
    a.long('SET_ACTION', SET_ACTION)
    a.long('AIR', AIR_NEUTRAL)
    code = a.build()
    assert CODE2[0] + len(code) <= CODE2[1], f'cancel: {len(code)} bytes'
    return code


def hx(b):
    return ' '.join(f'{x:02x}' for x in b)


def lines(d, addr, new, note):
    """16 bytes a line; the note goes on the first."""
    out = []
    for k in range(0, len(new), 16):
        a, chunk = addr + k, new[k:k + 16]
        old = d[a - LOAD:a - LOAD + len(chunk)]
        out.append(f'{a:08X}  {hx(old)} -> {hx(chunk)}' + (f'   # {note}' if k == 0 else ''))
    return out


HEADER = """# Universal Cancel (Marvelous Mayhem). Generated by tools/universal_cancel.py;
# edit that, not this file.
#
# LP+HK during a normal, special or hyper move cancels it for half a bar: standing idle
# on the ground (a forward dash with forward held), the super jump's air state in
# the air (flight stays flight), with the hyper's flash.
# See tools/universal_cancel.py for how it works."""

HEADER_PP = """# Universal Cancel, LP+HK or LP+HP (Marvelous Mayhem). Generated by
# tools/universal_cancel.py; edit that, not this file.
#
# Universal Cancel with LP+HP as a second button. LP+HP is checked a frame late,
# so a hyper started by the punches (most hypers are a motion plus both punches)
# comes out instead of the cancel. See tools/universal_cancel.py for how it works."""


def write(d, out, pp):
    global PP
    PP = pp
    check, labels = code_check()
    cancel = code_cancel()
    flash = code_flash()
    L = (HEADER_PP if pp else HEADER).splitlines() + ['', 'file ' + FILE]
    L += lines(d, HOOK_LIT, struct.pack('<I', labels['cancel']),
               'frame routine: input refresh -> refresh + cancel check')
    L += lines(d, CODE1[0], check, 'cancel check and meter (unused library code)')
    L += lines(d, CODE2[0], cancel, 'cancel (unused library code)')
    L += lines(d, CODE3[0], flash, 'flash (unused library code)')
    sizes = (f'check {len(check)} of {CODE1[1] - CODE1[0]} bytes, '
             f'cancel {len(cancel)} of {CODE2[1] - CODE2[0]} bytes, '
             f'flash {len(flash)} of {CODE3[1] - CODE3[0]} bytes')
    if pp:
        L += lines(d, TABLE[0], bytes(TABLE[1] - TABLE[0]), "last frame's action, by character (unused library code)")
        punches = code_pp(labels)
        L += lines(d, CODE4[0], punches, 'LP+HP check (unused library code)')
        sizes += f', LP+HP {len(punches)} of {CODE4[1] - CODE4[0]} bytes'
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out}: {sizes}')


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = (ROOT / 'game' / '1ST_READ.BIN').read_bytes()
    assert struct.unpack_from('<I', d, HOOK_LIT - LOAD)[0] == INPUT
    write(d, outdir / 'universal_cancel.patch', False)
    write(d, outdir / 'universal_cancel_pp.patch', True)


if __name__ == '__main__':
    main()
