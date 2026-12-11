"""Universal Cancel (Marvelous Mayhem): writes patches/universal_cancel.patch and
patches/universal_cancel_pp.patch.

  python tools/universal_cancel.py [DIR]       (DIR defaults to patches/)

With no DIR it also writes patches/universal_cancel/<character>.patch and the
universal_cancel block of patches/features.txt (tools/char_table.py):
universal_cancel.core is the code, universal_cancel.<character> turns it on for
one character (universal_cancel = all of them), and universal_cancel_pp is an
option: LP+HP as a second cancel button (step 6). Both are bytes of the piece
universal_cancel.chars (a byte per character id, then OPT_PP), read as the game
runs.

Pressing LP+HK during a normal, special or hyper move cancels it for half a bar of
meter: on the ground the character goes straight to standing idle (or dashes
forward, if forward is held); in the air
they go to the super jump's air state (or back into flight, if flying).
Pressing LP+HK in a hyper's flash (the freeze before it starts, a DHC partner's
too) cancels the hyper the same way, for half a bar on top of the hyper's own
bar(s), once the freeze is over: the flash and freeze play out in full, and the
character's first frame after it is the cancel (steps 7 and 8). Between a
hyper's start and its flash (hypers whose flash comes a few frames in) LP+HK
does nothing.

Buttons (+0x340 held, +0x348/+0x34E new this frame, recorded on a pad): LP 0x0200,
HP 0x0100, LK 0x0040, HK 0x0020, assists 0x0080/0x0010, directions 0x3C00. No
move's command record or button check uses LP+HK (0x0220).

How it works (1ST_READ.BIN; the new code is in unused library code, three
blocks nothing on the disc calls, branches to, loads from or points into, and
which a RAM snapshot of a match shows unchanged):

 1. Hook. The per-character frame routine (0x8C047758) refreshes the character's
    input fields by calling 0x8C04FC20 through a literal (0x8C0477F4) that only
    that call loads. It points at `cancel` instead (since step 8, at `entry`,
    which first skips the rest for a character whose byte in universal_cancel.chars
    is 0), which calls 0x8C04FC20 and then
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
 6. LP+HP (the universal_cancel_pp option: universal_cancel.chars+OPT_PP = 1).
    LP+HP is the button pair of most hypers (a
    motion plus both punches) and of the dash, so it is checked a frame late: the
    move checks of the frame the punches land run first and start a hyper if one
    was input. Right after the input refresh, `entry` jumps to `pp` (CODE4), which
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
 7. In the flash (pieces `inflash` and `hist`, placed by the build). A hyper's
    freeze stops every character's frame routine (the in-match step 0x8C045CE0
    skips the character tasks while 0x8C2895F6, the freeze bits, is set), so
    neither the hook of step 1 nor the input refresh runs, and +0x340.. keep the
    buttons of the frame the hyper started. The hyper starts (0x8C050962, and the
    other starts 0x8C050AAA, 0x8C050B64, 0x8C050EA4) create the darkening object
    0x8C0EFDC0 (+0x18 its character, +0x20 its type, +0x1C a u16 count), whose
    types 0, 4, 5 and 6 share one state table (0x8C15FF38): state 0 (0x8C0EFE6C)
    sets the count to 44; state 1 (0x8C0EFE78) runs every frame of the flash,
    counts down while 0x8C2895F6 is set, and at -1 gives the other side 10
    frames of hitstop (+0x1A0) and ends the freeze (0x8C050FE0: clears the
    character's bit in +0x248, restores the other side's palettes). Entry 1 of
    the table (0x8C15FF3C) points at `inflash`, which then goes on to state 1.
    A DHC partner's flash is a type 1 darkening (0x8C050C8C, from the tag-in at
    0x8C044746; a recording had the partner's +0x255 = 6): its state 1
    (0x8C0EFF6E, table entry 0x8C15FF4C) first waits, frozen, while the partner
    runs in (action 0x1C, its +0x3F0 set), then counts 20 frames and ends the
    freeze as type 0's does. Entry 1 of its table points at `inflash1`, the same
    code going on to 0x8C0EFF6E. The press counts in action 0x1C as well as 0x1D.
    Input: the pad, which the main loop reads every frame, freeze or not
    (0x8C0366FC -> 0x8C011D8C), into the side's character structs: +0x4DC held,
    +0x4DE held last frame (raw, as +0x340). The step 2 rules on it: LP and HK
    held and neither HP nor LK, one of them new, neither held two frames ago;
    two frames ago is kept by `inflash` (hist, a u16 per side, written every
    frame of a flash); on the flash's first frame (the character's FLASHED bit
    still clear, step 8) it is set to +0x340, the buttons of the frame the hyper
    started, so a punch still held from the hyper's own command doesn't count. Also: something frozen this frame
    (0x8C2895F6), the character's own freeze bit set (+0x248 bit side), the
    action a hyper (0x1D, or 0x1C for a DHC partner running in), not a team hyper combo (types 4 and 5: its partners
    are in action 0x1C, and cancelling the point would leave them on screen),
    and half a bar (checked first, as `move` does).
    The press is only noted: bit 2 (PENDING) of the character's byte in
    `flag` (a byte per character at (char >> 9) & 15). The flash runs on and
    ends as usual (the other side's 10 frames of hitstop, the freeze end).
    `inflash` also sets bit 1 (FLASHED) on every frame of the character's flash,
    team hyper combos included.
 8. After the flash. The hook of step 1 points at `entry` (placed by the build),
    which calls the input refresh and then reads the character's flag byte:
      action 0x1C                -> nothing (a DHC partner running in: its flags
                                    are kept for when it gets to the hyper)
      action not a hyper (0x1D)  -> byte = 0, the usual checks (`pp` or `lphk`)
      a hyper, PENDING set       -> byte = FLASHED, then `move` with r2 = LP+HK
                                    (half a bar, the flash, the cancel). This is
                                    the character's first frame after the
                                    freeze: the hook runs before the action tick,
                                    so nothing of the hyper itself has run.
      a hyper, FLASHED set       -> the usual checks (a hyper can be cancelled)
      a hyper, no flash yet      -> nothing: no cancel before the flash
      a hyper, its freeze on     -> nothing yet (checked first): a DHC partner
                                    runs its frame routine in its own flash's
                                    freeze (it runs in, then goes to 0x1D), so
                                    the cancel waits for its freeze bit (+0x248)
                                    to clear, and no LP+HK cancels mid-flash
    The first frame of the flash sees the buttons of the frame the hyper started
    (+0x340, step 7), so LP+HK held into the hyper's command doesn't count either.
    The hyper's bar(s) stay spent. Darkenings of other types (2, 3: not hypers)
    never set FLASHED.
    (The freeze check 0x8C05107C, which speed_up.freeze edits at
    0x8C051094..0x8C0510AD, is not touched: it only runs for the side's point
    character, *(0x8C289608) / *(0x8C289614).)
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402
import char_table  # noqa: E402

OPT_PP = 0x3C                  # universal_cancel.chars + this: 1 = also LP+HP (universal_cancel_pp)

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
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
CODE4 = (0x8C126B98, 0x8C126C12)   # LP+HP check
TABLE = (0x8C11E2C0, 0x8C11E2D0)   # LP+HP: last frame's action, a byte per character (unused library code)
MEMSET = 0x8C129728                # (r4 dest, r5 byte, r6 count)
CMDS, CMDS_LEN = 0x364, 104        # command-input states the game itself clears (as at 0x8C04F3A4)
PUNCHES = 0x0300                   # LP + HP
# In the flash (step 7)
DARK_STATE1 = 0x8C15FF3C           # darkening (types 0, 4, 5, 6) state table entry 1: its every-frame run
DARK_RUN = 0x8C0EFE78              # what it holds: count down, then end the freeze (0x8C050FE0)
DARK_TYPE = 0x20                   # darkening +0x20: type (hyper 0 or 6, team hyper 4 and 5)
DARK1_STATE1 = 0x8C15FF4C          # type 1 (a DHC partner's flash, 0x8C050C8C): state table entry 1
DARK1_RUN = 0x8C0EFF6E             # what it holds: wait for the partner to run in (action 0x1C), then
#                                    count 20 and end the freeze, as type 0's
TAG_HYPER = 0x1C                   # the DHC partner running in, frozen (also team hyper partners)
TEAM_TYPES = (4, 5)                # team hyper combo (partners, point): not cancelled
FROZEN = 0x8C2895F6                # freeze bits this frame (the freeze driver 0x8C045DE0)
FLASHED, PENDING = 1, 2            # universal_cancel.flag bits (step 8)


def code_check():
    a = Asm(CODE1[0])
    a.label('cancel')                # r4 = character (the caller's delay slot)
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.w(0x2FE6)                      # mov.l r14,@-r15
    a.movl(0, 'INPUT')               # mov.l INPUT,r0
    a.w(0x400B)                      # jsr @r0               the input refresh
    a.w(0x6E43)                      # mov r4,r14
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
    a.long('NEXT', Sym('universal_cancel.flash'))
    code = a.build()
    return code, a.labels, a.relocs


def code_flash():
    a = Asm(CODE3[0])
    a.w(0x2F26)                      # mov.l r2,@-r15        the cancel's buttons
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
    a.w(0x62F6)                      # mov.l @r15+,r2        the cancel's buttons
    a.movw(0, 'K34C')                # mov.w 0x34C,r0        last frame's held
    a.w(0x01ED)                      # mov.w @(r0,r14),r1
    a.w(0x212B)                      # or r2,r1
    a.w(0x0E15)                      # mov.w r1,@(r0,r14)    LP/HK not a change this frame
    a.movl(0, 'CANCEL')              # mov.l CODE2,r0
    a.w(0x402B)                      # jmp @r0               r2 = LP+HK, r14 = character
    a.w(0x0009)                      # nop
    a.word('KCMDS', CMDS)
    a.word('K34C', 0x34C)
    a.long('FLASH', FLASH)
    a.long('CANCEL', Sym('universal_cancel.cancel'))
    a.long('MEMSET', MEMSET)
    code = a.build()
    return code, a.relocs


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
    a.long('TABLE', Sym('universal_cancel.table'))
    a.long('LPHK', Sym('universal_cancel.check:lphk'))
    a.long('MOVE', Sym('universal_cancel.check:move'))
    code = a.build()
    return code, a.relocs


def slot(a):
    """r3 = &flag of the character in r14 (a byte per character at (char >> 9) & 15); r0, r1 used."""
    a.w(0x61E3)                      # mov r14,r1
    a.w(0x4119)                      # shlr8 r1
    a.w(0x4101)                      # shlr r1
    a.w(0xE00F)                      # mov #15,r0
    a.w(0x2019)                      # and r1,r0             1, 4, 7, 10, 12, 15
    a.movl(3, 'FLAG')                # mov.l FLAG,r3
    a.w(0x330C)                      # add r0,r3


def code_entry():
    """The frame routine's hook (step 8): input refresh, then a cancel noted in the
    flash, or no cancel in a hyper before its flash, or the usual checks."""
    a = Asm(0x8C000000)              # any base: the build places the piece
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.w(0x2FE6)                      # mov.l r14,@-r15
    a.movl(0, 'INPUT')               # mov.l INPUT,r0
    a.w(0x400B)                      # jsr @r0               the input refresh
    a.w(0x6E43)                      #  mov r4,r14
    a.w(0x84E1)                      # mov.b @(1,r14),r0     character id
    a.w(0x600C)                      # extu.b r0,r0
    a.movl(1, 'CHARS')               # mov.l CHARS,r1
    a.w(0x001C)                      # mov.b @(r0,r1),r0
    a.w(0x2008)                      # tst r0,r0
    a.bt('none')                     # not a character with the cancel
    slot(a)                          # r3 = &flag
    a.movw(0, 'K1D0')                # mov.w 0x1D0,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0    action
    a.w(0x600C)                      # extu.b r0,r0
    a.w(0x8800 | HYPER)              # cmp/eq #0x1D,r0
    a.bt('hyper')
    a.w(0x8800 | TAG_HYPER)          # cmp/eq #0x1C,r0       a DHC partner running in (or a team
    a.bt('none')                     #                       hyper's partner): flags kept, no cancel
    a.w(0xE100)                      # mov #0,r1
    a.f(lambda pc, L: 0xA000 | (((L['usual'] - pc - 4) // 2) & 0xFFF))   # bra usual
    a.w(0x2310)                      #  mov.b r1,@r3         no hyper: no flash, nothing noted
    a.label('hyper')
    a.w(0x84E2)                      # mov.b @(2,r14),r0     side
    a.w(0x600C)                      # extu.b r0,r0
    a.w(0xE101)                      # mov #1,r1
    a.w(0x410C)                      # shad r0,r1            1 << side
    a.movw(0, 'K248')                # mov.w 0x248,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0    freeze bits
    a.w(0x2018)                      # tst r1,r0
    a.bf('none')                     # its flash's freeze is on (a DHC partner runs in it): wait
    a.w(0x6030)                      # mov.b @r3,r0
    a.w(0xC800 | PENDING)            # tst #PENDING,r0
    a.bt('nopend')
    a.w(0xE100 | FLASHED)            # mov #FLASHED,r1
    a.w(0x2310)                      # mov.b r1,@r3          taken
    a.movw(2, 'KBTN')                # mov.w 0x0220,r2       the cancel's buttons
    a.movl(0, 'MOVE')                # mov.l move,r0
    a.w(0x402B)                      # jmp @r0               meter, flash, cancel
    a.w(0x0009)                      #  nop
    a.label('nopend')
    a.w(0xC800 | FLASHED)            # tst #FLASHED,r0
    a.bf('usual')
    a.label('none')
    a.w(0x6EF6)                      # mov.l @r15+,r14       a hyper before its flash:
    a.w(0x4F26)                      # lds.l @r15+,pr        no cancel
    a.w(0x000B)                      # rts
    a.w(0x0009)                      #  nop
    a.label('usual')
    a.movl(1, 'OPT')                 # mov.l OPT,r1
    a.w(0x6110)                      # mov.b @r1,r1          LP+HP too?
    a.w(0x2118)                      # tst r1,r1
    a.movl(0, 'LPHK')                # mov.l lphk,r0
    a.bt('go')
    a.movl(0, 'PP')                  # mov.l pp,r0
    a.label('go')
    a.w(0x402B)                      # jmp @r0               the usual checks
    a.w(0x0009)                      #  nop
    a.word('K1D0', 0x1D0)
    a.word('KBTN', BUTTONS)
    a.word('K248', 0x248)
    a.long('INPUT', INPUT)
    a.long('FLAG', Sym('universal_cancel.flag'))
    a.long('MOVE', Sym('universal_cancel.check:move'))
    a.long('CHARS', Sym('universal_cancel.chars'))
    a.long('OPT', Sym('universal_cancel.chars', OPT_PP))
    a.long('LPHK', Sym('universal_cancel.check:lphk'))
    a.long('PP', Sym('universal_cancel.pp'))
    code = a.build()
    return code, a.relocs


def code_inflash(run):
    """LP+HK in a hyper's flash (step 7): run by the darkening each frame of the flash,
    then on to its own frame (run)."""
    a = Asm(0x8C000000)              # any base: the build places the piece
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.w(0x2FE6)                      # mov.l r14,@-r15
    a.w(0x2FD6)                      # mov.l r13,@-r15
    a.w(0x6D43)                      # mov r4,r13            the darkening
    a.w(0x5E46)                      # mov.l @(24,r4),r14    its character
    a.w(0x2EE8)                      # tst r14,r14
    a.bt('out')
    slot(a)                          # r3 = &flag (this character)
    a.w(0x6030)                      # mov.b @r3,r0
    a.w(0xC800 | FLASHED)            # tst #FLASHED,r0
    a.bf('seen')
    a.w(0xE000 | FLASHED)            # mov #FLASHED,r0       the flash's first frame: this hyper
    a.w(0x2300)                      # mov.b r0,@r3          has had its flash (nothing noted yet)
    a.w(0x84E2)                      # mov.b @(2,r14),r0     side
    a.w(0x600C)                      # extu.b r0,r0
    a.w(0x4000)                      # shll r0
    a.movl(1, 'HIST')                # mov.l HIST,r1
    a.w(0x310C)                      # add r0,r1
    a.movw(0, 'K340')                # mov.w 0x340,r0
    a.w(0x00ED)                      # mov.w @(r0,r14),r0    held when the hyper started
    a.w(0x2101)                      # mov.w r0,@r1          as "two frames ago"
    a.label('seen')
    a.w(0xE000 | DARK_TYPE)          # mov #32,r0
    a.w(0x00DC)                      # mov.b @(r0,r13),r0    darkening type
    a.w(0x600C)                      # extu.b r0,r0
    for t in TEAM_TYPES:
        a.w(0x8800 | t)              # cmp/eq #t,r0          team hyper: left alone
        a.bt('out')
    a.movl(1, 'FROZEN')              # mov.l 0x8C2895F6,r1
    a.w(0x6010)                      # mov.b @r1,r0
    a.w(0x2008)                      # tst r0,r0
    a.bt('out')                      # nothing frozen this frame
    a.w(0x84E2)                      # mov.b @(2,r14),r0     side
    a.w(0x600C)                      # extu.b r0,r0
    a.w(0x6503)                      # mov r0,r5             side, kept
    a.w(0xE101)                      # mov #1,r1
    a.w(0x410C)                      # shad r0,r1            1 << side
    a.movw(0, 'K248')                # mov.w 0x248,r0
    a.w(0x02EC)                      # mov.b @(r0,r14),r2    freeze bits
    a.w(0x2218)                      # tst r1,r2
    a.bt('out')                      # this character's freeze is over
    a.movl(6, 'HIST')                # mov.l HIST,r6
    a.w(0x6053)                      # mov r5,r0
    a.w(0x4000)                      # shll r0
    a.w(0x360C)                      # add r0,r6             &held two frames ago (by side)
    a.movw(0, 'K4DC')                # mov.w 0x4DC,r0
    a.w(0x02ED)                      # mov.w @(r0,r14),r2    pad: held
    a.w(0x7002)                      # add #2,r0
    a.w(0x03ED)                      # mov.w @(r0,r14),r3    pad: held last frame
    a.w(0x6761)                      # mov.w @r6,r7          held two frames ago
    a.w(0x2631)                      # mov.w r3,@r6          kept for next frame
    a.movw(4, 'KBTN')                # mov.w 0x0220,r4       LP+HK
    a.movw(1, 'KATK')                # mov.w 0x0360,r1       LP HP LK HK
    a.w(0x2129)                      # and r2,r1
    a.w(0x3140)                      # cmp/eq r4,r1
    a.bf('out')                      # not both held, or HP/LK held too (mashing)
    a.w(0x6137)                      # not r3,r1
    a.w(0x2129)                      # and r2,r1             new this frame
    a.w(0x2148)                      # tst r4,r1
    a.bt('out')                      # neither is new
    a.w(0x2748)                      # tst r4,r7
    a.bf('out')                      # pressed more than a frame apart (mashing)
    a.movw(0, 'K1D0')                # mov.w 0x1D0,r0
    a.w(0x00EC)                      # mov.b @(r0,r14),r0    action
    a.w(0x600C)                      # extu.b r0,r0
    a.w(0x8800 | HYPER)              # cmp/eq #0x1D,r0
    a.bt('inhyper')
    a.w(0x8800 | TAG_HYPER)          # cmp/eq #0x1C,r0       a DHC partner running in
    a.bf('out')
    a.label('inhyper')
    a.movl(1, 'LEVEL')               # mov.l LEVEL,r1        half a bar? (as `move` checks)
    a.w(0x6053)                      # mov r5,r0
    a.w(0x011C)                      # mov.b @(r0,r1),r1     level
    a.w(0x2118)                      # tst r1,r1
    a.bf('go')
    a.movl(1, 'FILL')                # mov.l FILL,r1
    a.w(0x4000)                      # shll r0
    a.w(0x011D)                      # mov.w @(r0,r1),r1     fill
    a.w(0x611D)                      # extu.w r1,r1
    a.w(0xE200 | HALF)               # mov #72,r2
    a.w(0x3122)                      # cmp/hs r2,r1
    a.bf('out')                      # less than half a bar in all
    a.label('go')
    slot(a)                          # r3 = &flag
    a.w(0x6030)                      # mov.b @r3,r0
    a.w(0xCB00 | PENDING)            # or #PENDING,r0
    a.w(0x2300)                      # mov.b r0,@r3          cancel when the freeze is over
    a.label('out')
    a.w(0x64D3)                      # mov r13,r4
    a.w(0x6DF6)                      # mov.l @r15+,r13
    a.w(0x6EF6)                      # mov.l @r15+,r14
    a.w(0x4F26)                      # lds.l @r15+,pr
    a.movl(0, 'DARK')                # mov.l DARK_RUN,r0
    a.w(0x402B)                      # jmp @r0               the darkening's own frame
    a.w(0x0009)                      # nop
    a.word('K248', 0x248)
    a.word('K4DC', 0x4DC)
    a.word('K340', 0x340)
    a.word('KBTN', BUTTONS)
    a.word('KATK', ATTACKS)
    a.word('K1D0', 0x1D0)
    a.long('FROZEN', FROZEN)
    a.long('HIST', Sym('universal_cancel.hist'))
    a.long('LEVEL', LEVEL)
    a.long('FILL', FILL)
    a.long('DARK', run)
    a.long('FLAG', Sym('universal_cancel.flag'))
    code = a.build()
    return code, a.relocs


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
    return code, a.relocs


HEADER = """# Universal Cancel (Marvelous Mayhem), core. Generated by tools/universal_cancel.py;
# edit that, not this file.
#
# LP+HK during a normal, special or hyper move cancels it for half a bar: standing idle
# on the ground (a forward dash with forward held), the super jump's air state in
# the air (flight stays flight), with the hyper's flash. LP+HK in a hyper's flash
# (a DHC's too) cancels the hyper once the freeze is over, before it starts.
#
# On its own it changes nothing: each character is a patch in
# patches/universal_cancel/ (universal_cancel.<character>) that sets the
# character's byte in the table (piece universal_cancel.chars), and
# universal_cancel_pp.patch adds LP+HP. See tools/universal_cancel.py for how it works."""

PP_PATCH = """# Universal Cancel option: LP+HP as a second cancel button. Generated by
# tools/universal_cancel.py; edit that, not this file. Needs patches/universal_cancel.patch
# (the build adds it). LP+HP is checked a frame late, so a hyper started by the
# punches (most hypers are a motion plus both punches) comes out instead of the
# cancel. See step 6 in tools/universal_cancel.py."""


def row_options():
    """Universal Cancel's options on patch_notes.html (tools/patch_notes.py ROW_OPTIONS)."""
    return [['universal_cancel_pp', 'LP+HP too',
             'LP+HP also cancels, a frame later than LP+HK, so a hyper started with both punches '
             'comes out instead of the cancel.']]


def write(d, out):
    check, labels, r1 = code_check()
    cancel, r2 = code_cancel()
    flash, r3 = code_flash()
    inflash, r5 = code_inflash(DARK_RUN)
    inflash1, r7 = code_inflash(DARK1_RUN)
    entry, r6 = code_entry()
    punches, r4 = code_pp(labels)
    assert labels['cancel'] == CODE1[0]
    L = HEADER.splitlines() + ['', 'file ' + FILE]
    L.append(caves.edit_line(HOOK_LIT, d[HOOK_LIT - LOAD:HOOK_LIT - LOAD + 4], '{universal_cancel.entry}',
                             'frame routine: input refresh -> refresh + cancel check'))
    L.append(caves.edit_line(DARK_STATE1, d[DARK_STATE1 - LOAD:DARK_STATE1 - LOAD + 4],
                             '{universal_cancel.inflash}', "hyper's darkening, each frame -> cancel check first"))
    L.append(caves.edit_line(DARK1_STATE1, d[DARK1_STATE1 - LOAD:DARK1_STATE1 - LOAD + 4],
                             '{universal_cancel.inflash1}', "DHC partner's darkening, each frame -> cancel check first"))
    L += ['', '# The code: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('universal_cancel.check', check, r1, at=CODE1[0], note='cancel check and meter',
                           labels={f'universal_cancel.check:{k}': labels[k] - CODE1[0]
                                   for k in ('lphk', 'move')})
    L += caves.piece_lines('universal_cancel.cancel', cancel, r2, at=CODE2[0], note='cancel')
    L += caves.piece_lines('universal_cancel.flash', flash, r3, at=CODE3[0], note='flash')
    L += caves.piece_lines('universal_cancel.inflash', inflash, r5, note="cancel in a hyper's flash")
    L += caves.piece_lines('universal_cancel.inflash1', inflash1, r7, note="cancel in a DHC partner's flash")
    L += caves.piece_lines('universal_cancel.hist', bytes(4), note='pad held two frames ago, a u16 per side')
    L += caves.piece_lines('universal_cancel.entry', entry, r6, note='hook: input refresh, then the checks')
    L += caves.piece_lines('universal_cancel.flag', bytes(16),
                           note='a byte per character: 1 = flash seen, 2 = cancel noted in the flash')
    L += caves.piece_lines('universal_cancel.table', bytes(TABLE[1] - TABLE[0]), at=TABLE[0],
                           note="last frame's action, a byte per character")
    L += caves.piece_lines('universal_cancel.pp', punches, r4, at=CODE4[0], note='LP+HP check')
    L += caves.piece_lines('universal_cancel.chars', bytes(char_table.SIZE + 4),
                           labels={'universal_cancel.chars:opt_pp': OPT_PP},
                           note='a byte per character id: 1 = has the cancel; then the LP+HP option')
    out.write_text('\n'.join(L) + '\n')
    (out.parent / 'universal_cancel_pp.patch').write_text('\n'.join(
        PP_PATCH.splitlines() + ['', 'file ' + FILE,
                                 caves.edit_line(f'universal_cancel.chars+{OPT_PP:02X}', b'\0', '01',
                                                 'option: LP+HP too'), '']))
    print(f'wrote {out}: check {len(check)}, cancel {len(cancel)}, flash {len(flash)}, '
          f'in flash {len(inflash)}, entry {len(entry)}, table {TABLE[1] - TABLE[0]}, '
          f'LP+HP {len(punches)} bytes, and universal_cancel_pp.patch')


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    assert struct.unpack_from('<I', d, HOOK_LIT - LOAD)[0] == INPUT
    assert struct.unpack_from('<I', d, DARK_STATE1 - LOAD)[0] == DARK_RUN
    assert struct.unpack_from('<I', d, DARK1_STATE1 - LOAD)[0] == DARK1_RUN
    write(d, outdir / 'universal_cancel.patch')
    if len(sys.argv) == 1:
        char_table.char_patches('universal_cancel', 'universal_cancel.chars', 'Universal Cancel',
                                'universal_cancel')
        char_table.write_features('universal_cancel', 'universal_cancel', 'universal_cancel',
                                  extra=['universal_cancel_pp: universal_cancel_pp +universal_cancel.core'],
                                  old=['universal_cancel: universal_cancel',
                                       'universal_cancel_pp: universal_cancel_pp !universal_cancel'])


if __name__ == '__main__':
    main()
