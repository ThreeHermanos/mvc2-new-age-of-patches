"""Quick Start (a testing convenience): writes patches/quick_start.patch, and as the
generator of the feature `quick_start` puts the team in it.

  python tools/mvc2.py build quick_start quick_start.p1=magneto+storm+sentinel quick_start.p2=cable+cyclops+captain_commando
      quick_start.mode=versus             (or training, the default)
  python tools/quick_start.py [DIR]       (writes the patch; DIR defaults to patches/)

The game boots straight into a fight, both sides played by people, with the six
characters given already chosen. quick_start.mode picks which: `training` (the
training menu's 2P control on HUMAN: the second controller plays side 2) or
`versus`, the VERSUS of the mode menu with its settings as it starts them (the
options' round time, damage and speed, turbo unless the options fix it, normal
handicaps) on a stage the game's own RANDOM picks. The characters: p1 = side 1's point, then its two assists; p2 =
side 2's. Exactly three a side, joined by '+'; a character may end in :a, :b or :g
for its assist type (alpha, the default, beta, gamma). Colours are the LP colour,
by the game's own colour choice (team_color_set), which moves a mirror match's
character to the next free colour. Training's stage is its own; Versus's RANDOM is
one of the first eight.
Built without p1 and p2 it stops with a message (`build all` leaves it out).

It skips the logo, the intro, the title, the mode menu and the picking. The memory
card check at power on still runs (it loads the options and what is unlocked), and
so does the character select, already chosen: it is what reads the fight's files.
Once: after leaving the fight, or a soft reset, the game goes on as usual (after a
Versus fight, that is Versus's own character select).
It needs Quicker Training (quick_training): its `human` hook makes the game start
with two people (2P control HUMAN) when both sides are in.

How it works (1ST_READ.BIN; tools/caves.py places the pieces):

 - The attract's steps are a table at 0x8C14D1E0 (Sys->r_no_1). At power on the
   memory card check (8) and 9 run, then the set-up (0) and the logo (1,
   0x8C036106). `boot` takes the logo's entry: the first time (and only when a
   team is set) it stops the attract's file reads (load_stop 0x8C027ADA), loads
   the menu sounds as the title does (ex_sound_load 0x8C041D54), sets the mode
   (Sys+0x4C = 2 Training, 1 Versus) and runs the mode menu's decide (home_menu_decide
   0x8C012464) with Start pressed on the first pad (sw_work 0x8C2681DC +4, put
   back after): the training rules, the six player works and the game status, as
   choosing TRAINING or VERSUS does. Then both sides are in, as the training menu's 2P:
   HUMAN does (entry_side = new_side = join_side = 3, play_side = 0; both sides'
   entry state 1, pl_work +0x4BC), and the game task starts (Sys->r_no_0 = 2,
   r_no_1 = 0) as home_game_start does. Otherwise the logo, as before.
 - The select's side steps are a table at 0x8C14D9E8 (pl_work +4); step 3 is
   sel_pl_member_set (0x8C03B16A), the next member to choose. When the side's
   pick_flag (sel_w 0x8C28C410 +2 + side) has the three characters, it takes the
   whole team (the way a player who stays in keeps theirs when someone joins).
   `team` takes step 3's entry: while `boot` has armed it, it writes the side's
   members' characters (+1 pl_type, +0x52C load_type) and assist types (+0x4C9),
   sets pick_flag to 0x77 and the speed as chosen (sel_w +0x32), picks the colours
   (team_color_set 0x8C03D744), and asks for the team's pictures
   (fight_load_start(13 + side), 0x8C027B64), and the effects' textures
   (fight_load_start(2)) once both teams are set, as the picking does; then the
   step as usual.
 - Versus chooses its stage before the characters: the select's step 2, whose own
   steps are a table at 0x8C14D9DC, the first (0x8C03AC3A) both players' cursors.
   `stage` takes its entry: while armed, it presses LP for side 1 (sel_sw_on
   0x8C28C474), and the cursor starts on RANDOM (sel_w +0x4F = 0), so the game draws
   the stage. Every boot takes the same path, so the random numbers would give the
   same stage each time: the console's clock (0x8C178414, seconds) is added to their
   seed (0x8C16BC2C) first. Then the step's wait is over at once (Sys+8, 60 frames -> 1). The
   speed is asked when a team is picked by hand, so `stage` sets it (Sys+0x89): the
   options' (Sys+0x49) or, when they leave it to the players, 1, turbo, where the
   select's own choice starts. Training never comes here.
 - Shorter waits, in every select and start demo of a build with this feature:
   the select's opening hold (0x8C03A72A, 100 frames -> 1) and its pause before
   leaving (0x8C03BAD0, 20 -> 1); the start demo moves on as soon as the fight's
   files are read (0x8C0403DC, 300 -> 61: it waits for them at 60) and fades
   out in 10 frames, not 60 (0x8C0404E0).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm, NAMES, slug  # noqa: E402
from caves import Sym  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches'
FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000

GS = 0x8C26823C                # Sys
SW = 0x8C2681DC                # sw_work[0]: +4 pressed this frame (u16)
KEY_START = 0x8000
PLW = 0x8C268340               # pl_work[0]; 0x5A4 apart
PLW_SIZE = 0x5A4
ENTRY = 0x4BC                  # pl_work +0x4BC entry_routine_1 (1 playing)
SELW = 0x8C28C410              # sel_w: +2 pick_flag[2], +0x32 speed_flag
ATTRACT_LOGO_ENTRY = 0x8C14D1E4
ATTRACT_LOGO = 0x8C036106
MEMBER_ENTRY = 0x8C14D9F4
MEMBER_SET = 0x8C03B16A
STAGE_ENTRY = 0x8C14D9DC       # the versus's stage step: its first routine
STAGE_INIT = 0x8C03AC3A
SEL_SW = 0x8C28C474            # sel_sw_on[0]: side 1's new presses in the select (u16)
KEY_LP = 0x0200
CLOCK = 0x8C178414             # the library's read of the console's clock -> seconds
SEED = 0x8C16BC2C              # the word nlRand (0x8C11E730) steps
LOAD_STOP = 0x8C027ADA
EX_SOUND = 0x8C041D54
DECIDE = 0x8C012464
TEAM_COLOR = 0x8C03D744
FIGHT_LOAD = 0x8C027B64
MODES = {'training': 2, 'versus': 1}     # Sys+0x4C home_mode; the first is the default

# Shorter waits: (address, original, new, note)
WAITS = [
    (0x8C03A72A, b'\x64\xe0', b'\x01\xe0', "select: the opening's hold, 100 frames -> 1"),
    (0x8C03BAD0, b'\x14\xe0', b'\x01\xe0', 'select: the pause before leaving, 20 frames -> 1'),
    (0x8C0403DC, b'\x2c\x01', b'\x3d\x00', 'start demo: 300 frames -> 61 (it still waits for the files at 60)'),
    (0x8C0404E0, b'\x3c\xe0', b'\x0a\xe0', "start demo: the fade out, 60 frames -> 10"),
]

DATA = 'quick_start.data'          # 6 characters (0xFF unset), 6 assist types, mode, done, armed
UNSET = b'\xff' * 6 + bytes(6) + bytes([MODES['training']])
MODE, DONE, ARMED = 12, 13, 14
ABYSS = (0x18, 0x19, 0x1A)
BY_SLUG = {slug(i): i for i in range(len(NAMES)) if i not in ABYSS}
TYPES = {'a': 0, 'alpha': 0, 'b': 1, 'beta': 1, 'g': 2, 'gamma': 2}
NEEDS_SETTINGS = True              # mvc2.py build all leaves it out when no team is given


def code_boot():
    a = Asm(0x8C000000)
    a.movl(1, 'DATA')          # mov.l DATA,r1
    a.w(0x8410 | DONE)         # mov.b @(12,r1),r0     done already?
    a.w(0x2008)                # tst r0,r0
    a.bf('pass')
    a.w(0x6010)                # mov.b @r1,r0          side 1's point: 0xFF no team set
    a.w(0x88FF)                # cmp/eq #-1,r0
    a.bt('pass')
    a.w(0xE001)                # mov #1,r0
    a.w(0x8010 | DONE)         # mov.b r0,@(12,r1)     once
    a.w(0x8010 | ARMED)        # mov.b r0,@(13,r1)     the select takes the teams
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2F86)                # mov.l r8,@-r15
    a.w(0x2F96)                # mov.l r9,@-r15
    a.movl(0, 'LOAD_STOP')
    a.w(0x400B)                # jsr @r0               stop the attract's file reads
    a.w(0x0009)
    a.movl(0, 'EX_SOUND')
    a.w(0x400B)                # jsr @r0               the menu sounds, as the title loads them
    a.w(0x0009)
    a.movl(8, 'GS')            # mov.l GS,r8
    a.w(0x6882)                # mov.l @r8,r8          Sys
    a.movl(1, 'DATA')
    a.w(0x8410 | MODE)         # mov.b @(12,r1),r0
    a.w(0x6103)                # mov r0,r1
    a.w(0xE04C)                # mov #0x4C,r0
    a.w(0x0814)                # mov.b r1,@(r0,r8)     home_mode = the mode given
    a.movl(1, 'SW')            # mov.l SW,r1
    a.w(0x8512)                # mov.w @(4,r1),r0      pad 1's new presses
    a.w(0x6903)                # mov r0,r9             kept
    a.movw(2, 'KSTART')        # mov.w 0x8000,r2
    a.w(0x202B)                # or r2,r0
    a.w(0x8112)                # mov.w r0,@(4,r1)      Start, this once
    a.movl(0, 'DECIDE')
    a.w(0x400B)                # jsr @r0               the mode menu decides it
    a.w(0x0009)
    a.movl(1, 'SW')
    a.w(0x6093)                # mov r9,r0
    a.w(0x8112)                # mov.w r0,@(4,r1)      pad 1 as it was
    a.w(0xE103)                # mov #3,r1
    a.w(0xE018)                # mov #0x18,r0
    a.w(0x0814)                # mov.b r1,@(r0,r8)     entry_side = 3
    a.movw(0, 'K84')           # mov.w 0x84,r0
    a.w(0xE200)                # mov #0,r2
    a.w(0x0824)                # mov.b r2,@(r0,r8)     play_side = 0
    a.w(0x7001)                # add #1,r0
    a.w(0x0814)                # mov.b r1,@(r0,r8)     new_side = 3
    a.w(0x7007)                # add #7,r0
    a.w(0x0814)                # mov.b r1,@(r0,r8)     join_side = 3
    a.movl(2, 'ENTRY1')        # mov.l &pl_work[0].entry_routine_1,r2
    a.w(0xE001)                # mov #1,r0
    a.w(0x2200)                # mov.b r0,@r2          side 1 playing
    a.movw(3, 'KPLW')          # mov.w 0x5A4,r3
    a.w(0x323C)                # add r3,r2
    a.w(0x2200)                # mov.b r0,@r2          side 2 playing
    a.w(0xE002)                # mov #2,r0
    a.w(0x2800)                # mov.b r0,@r8          r_no_0 = 2: the game
    a.w(0xE000)                # mov #0,r0
    a.w(0x8081)                # mov.b r0,@(1,r8)      r_no_1 = 0: its set-up
    a.w(0x69F6)                # mov.l @r15+,r9
    a.w(0x68F6)                # mov.l @r15+,r8
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)
    a.label('pass')
    a.movl(0, 'LOGO')
    a.w(0x402B)                # jmp @r0               the logo, as before
    a.w(0x0009)
    a.word('KSTART', KEY_START)
    a.word('K84', 0x84)
    a.word('KPLW', PLW_SIZE)
    a.long('DATA', Sym(DATA))
    a.long('LOAD_STOP', LOAD_STOP)
    a.long('EX_SOUND', EX_SOUND)
    a.long('GS', GS)
    a.long('SW', SW)
    a.long('DECIDE', DECIDE)
    a.long('ENTRY1', PLW + ENTRY)
    a.long('LOGO', ATTRACT_LOGO)
    return a.build(), a.relocs


def code_team():
    """r4 = the side's pl_work (pl_work[0] or [1])."""
    a = Asm(0x8C000000)
    a.movl(1, 'DATA')          # mov.l DATA,r1
    a.w(0x8410 | ARMED)        # mov.b @(13,r1),r0
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')               # not armed: the step as usual
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2F86)                # mov.l r8,@-r15
    a.w(0x2F96)                # mov.l r9,@-r15
    a.w(0x2FA6)                # mov.l r10,@-r15
    a.w(0x2FB6)                # mov.l r11,@-r15
    a.w(0x6843)                # mov r4,r8             the side's work
    a.movw(0, 'K524')          # mov.w 0x524,r0
    a.w(0x098C)                # mov.b @(r0,r8),r9     side: 0 or 1
    a.w(0x6293)                # mov r9,r2
    a.w(0x329C)                # add r9,r2
    a.w(0x329C)                # add r9,r2             3 * side
    a.movl(10, 'DATA')         # mov.l DATA,r10
    a.w(0x3A2C)                # add r2,r10            the side's characters
    a.movl(11, 'PLW')          # mov.l PLW,r11
    a.w(0x2998)                # tst r9,r9
    a.bt('s0')
    a.movw(3, 'KPLW')          # mov.w 0x5A4,r3
    a.w(0x3B3C)                # add r3,r11            pl_work[1]
    a.label('s0')
    a.w(0xE203)                # mov #3,r2
    a.label('loop')
    a.w(0x65A0)                # mov.b @r10,r5         character
    a.w(0x6053)                # mov r5,r0
    a.w(0x80B1)                # mov.b r0,@(1,r11)     pl_type
    a.movw(0, 'K52C')          # mov.w 0x52C,r0
    a.w(0x0B54)                # mov.b r5,@(r0,r11)    load_type
    a.w(0x84A6)                # mov.b @(6,r10),r0     assist type
    a.w(0x6503)                # mov r0,r5
    a.movw(0, 'K4C9')          # mov.w 0x4C9,r0
    a.w(0x0B54)                # mov.b r5,@(r0,r11)    pl_personal
    a.w(0x7A01)                # add #1,r10
    a.movw(3, 'KPLW2')         # mov.w 0xB48,r3
    a.w(0x3B3C)                # add r3,r11            the side's next member
    a.w(0x4210)                # dt r2
    a.bf('loop')
    a.movl(1, 'SELW')          # mov.l SELW,r1
    a.w(0x6093)                # mov r9,r0
    a.w(0x7002)                # add #2,r0
    a.w(0xE277)                # mov #0x77,r2
    a.w(0x0124)                # mov.b r2,@(r0,r1)     pick_flag[side] = 0x77: the whole team
    a.w(0xE032)                # mov #0x32,r0
    a.w(0xE201)                # mov #1,r2
    a.w(0x0124)                # mov.b r2,@(r0,r1)     speed_flag: the speed as chosen
    a.movl(0, 'TEAM_COLOR')
    a.w(0x400B)                # jsr @r0               the colours (LP, a mirror's moved on)
    a.w(0x6493)                #  mov r9,r4
    a.w(0x6493)                # mov r9,r4
    a.w(0x740D)                # add #13,r4
    a.movl(0, 'FIGHT_LOAD')
    a.w(0x400B)                # jsr @r0               the team's pictures
    a.w(0x0009)
    a.movl(1, 'SELW')
    a.w(0x8412)                # mov.b @(2,r1),r0
    a.w(0x8877)                # cmp/eq #0x77,r0
    a.bf('done')
    a.w(0x8413)                # mov.b @(3,r1),r0
    a.w(0x8877)                # cmp/eq #0x77,r0
    a.bf('done')
    a.movl(0, 'FIGHT_LOAD')
    a.w(0x400B)                # jsr @r0               both teams set: the effects' textures
    a.w(0xE402)                #  mov #2,r4
    a.movl(1, 'DATA')
    a.w(0xE000)                # mov #0,r0
    a.w(0x8010 | ARMED)        # mov.b r0,@(13,r1)     done: later selects as usual
    a.label('done')
    a.w(0x6483)                # mov r8,r4
    a.w(0x6BF6)                # mov.l @r15+,r11
    a.w(0x6AF6)                # mov.l @r15+,r10
    a.w(0x69F6)                # mov.l @r15+,r9
    a.w(0x68F6)                # mov.l @r15+,r8
    a.w(0x4F26)                # lds.l @r15+,pr
    a.label('orig')
    a.movl(0, 'MEMBER')
    a.w(0x402B)                # jmp @r0               sel_pl_member_set
    a.w(0x0009)
    a.word('K524', 0x524)
    a.word('K52C', 0x52C)
    a.word('K4C9', 0x4C9)
    a.word('KPLW', PLW_SIZE)
    a.word('KPLW2', 2 * PLW_SIZE)
    a.long('DATA', Sym(DATA))
    a.long('PLW', PLW)
    a.long('SELW', SELW)
    a.long('TEAM_COLOR', TEAM_COLOR)
    a.long('FIGHT_LOAD', FIGHT_LOAD)
    a.long('MEMBER', MEMBER_SET)
    return a.build(), a.relocs


def code_stage():
    """The versus's stage step: both players' cursors."""
    a = Asm(0x8C000000)
    a.movl(1, 'DATA')          # mov.l DATA,r1
    a.w(0x8410 | ARMED)        # mov.b @(14,r1),r0
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')               # not armed: the step as usual
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(2, 'GS')            # mov.l GS,r2
    a.w(0x6222)                # mov.l @r2,r2          Sys
    a.w(0xE049)                # mov #0x49,r0
    a.w(0x012C)                # mov.b @(r0,r2),r1     the options' speed
    a.w(0x2118)                # tst r1,r1
    a.bf('speed')
    a.w(0xE101)                # mov #1,r1             the players' to pick: turbo
    a.label('speed')
    a.movw(0, 'K89')           # mov.w 0x89,r0
    a.w(0x0214)                # mov.b r1,@(r0,r2)     game_speed
    a.movl(3, 'CLOCK')         # mov.l CLOCK,r3
    a.w(0x430B)                # jsr @r3               the console's clock, in seconds
    a.w(0x0009)
    a.movl(1, 'SEED')          # mov.l SEED,r1
    a.w(0x6212)                # mov.l @r1,r2
    a.w(0x320C)                # add r0,r2
    a.w(0x2122)                # mov.l r2,@r1          a stage of its own each boot
    a.movl(1, 'SEL_SW')        # mov.l SEL_SW,r1
    a.movw(0, 'KLP')           # mov.w 0x200,r0
    a.movl(3, 'STAGE')         # mov.l STAGE,r3
    a.w(0x430B)                # jsr @r3               the step, side 1 pressing LP on RANDOM
    a.w(0x2101)                #  mov.w r0,@r1
    a.movl(2, 'GS')
    a.w(0x6222)                # mov.l @r2,r2
    a.w(0xE001)                # mov #1,r0
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x8124)                #  mov.w r0,@(8,r2)     cnt_0: the step's wait, 60 frames -> 1
    a.label('orig')
    a.movl(3, 'STAGE')
    a.w(0x432B)                # jmp @r3
    a.w(0x0009)
    a.word('K89', 0x89)
    a.word('KLP', KEY_LP)
    a.long('DATA', Sym(DATA))
    a.long('GS', GS)
    a.long('CLOCK', CLOCK)
    a.long('SEED', SEED)
    a.long('SEL_SW', SEL_SW)
    a.long('STAGE', STAGE_INIT)
    return a.build(), a.relocs


def team(key, text):
    """'magneto+storm:b+sentinel' -> ([ids], [assist types])."""
    usage = (f'quick_start.{key}={text}: expected three characters joined by +, point first, '
             'each optionally ending in :a, :b or :g (its assist type), e.g. '
             f'quick_start.{key}=magneto+storm:b+sentinel')
    parts = text.lower().split('+')
    if len(parts) != 3:
        sys.exit(usage)
    ids, types = [], []
    for p in parts:
        name, _, t = p.strip().partition(':')
        if name not in BY_SLUG:
            sys.exit(f'quick_start.{key}: "{name}" is not a character; one of: ' + ', '.join(sorted(BY_SLUG)))
        if t and t not in TYPES:
            sys.exit(f'quick_start.{key}: "{p}": the assist type is :a, :b or :g')
        ids.append(BY_SLUG[name])
        types.append(TYPES.get(t, 0))
    return ids, types


def edits(params):
    """{'p1': team, 'p2': team, 'mode': ...} -> the patch entry that writes them."""
    unknown = sorted(set(params) - {'p1', 'p2', 'mode'})
    if unknown or not {'p1', 'p2'} <= set(params):
        sys.exit('quick_start needs the six characters, three a side: quick_start.p1=A+B+C '
                 'quick_start.p2=D+E+F (point first; e.g. quick_start.p1=magneto+storm+sentinel '
                 'quick_start.p2=cable+cyclops+captain_commando), and takes quick_start.mode='
                 + ' or '.join(MODES)
                 + (f'; unknown setting(s): {", ".join(unknown)}' if unknown else ''))
    c1, t1 = team('p1', params['p1'])
    c2, t2 = team('p2', params['p2'])
    mode = params.get('mode', 'training').lower()
    if mode not in MODES:
        sys.exit(f'quick_start.mode={mode}: expected ' + ' or '.join(MODES))
    names = lambda cs, ts: '+'.join(slug(c) + ('', ':b', ':g')[t] for c, t in zip(cs, ts))
    return [(FILE, Sym(DATA), UNSET, bytes(c1 + c2 + t1 + t2 + [MODES[mode]]),
             f'quick_start: {names(c1, t1)} vs {names(c2, t2)}, {mode}')]


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {'p1': 'magneto+storm:b+sentinel:g', 'p2': 'cable:g+cyclops:b+captain_commando', 'mode': 'versus'}


def row_modes():
    """The page's choice of where the game starts: [[value, label], ...], the default first."""
    return [[m, m.capitalize()] for m in MODES]


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    word = lambda a: d[a - LOAD:a - LOAD + 4]
    u32 = lambda a: struct.unpack('<I', word(a))[0]
    assert u32(ATTRACT_LOGO_ENTRY) == ATTRACT_LOGO
    assert u32(MEMBER_ENTRY) == MEMBER_SET
    assert u32(STAGE_ENTRY) == STAGE_INIT
    for a, old, new, note in WAITS:
        assert d[a - LOAD:a - LOAD + len(old)] == old, hex(a)
    b, rb = code_boot()
    t, rt = code_team()
    s, rs = code_stage()
    L = ['# Quick Start (a testing convenience). Generated by tools/quick_start.py; edit that, not this file.',
         '#',
         '# The game boots straight into Training or Versus (quick_start.mode), both sides',
         '# played by people, with the six characters given to the build (quick_start.p1=A+B+C',
         '# quick_start.p2=D+E+F) already chosen. Needs quick_training. See tools/quick_start.py for how it works.',
         '', 'file ' + FILE,
         caves.edit_line(ATTRACT_LOGO_ENTRY, word(ATTRACT_LOGO_ENTRY), '{quick_start.boot}',
                         'attract: the logo -> once, straight into the fight'),
         caves.edit_line(MEMBER_ENTRY, word(MEMBER_ENTRY), '{quick_start.team}',
                         "select: a side's next member -> the team given, then the step"),
         caves.edit_line(STAGE_ENTRY, word(STAGE_ENTRY), '{quick_start.stage}',
                         "select: the versus's stage -> once, RANDOM taken at once"),
         '', '# Shorter waits.']
    for a, old, new, note in WAITS:
        L.append(f'{a:08X}  {old.hex(" ")} -> {new.hex(" ")}   # {note}')
    L += ['', '# The code: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('quick_start.boot', b, rb, note='once at power on: into the mode, both sides in')
    L += caves.piece_lines('quick_start.team', t, rt, note="the select takes each side's team")
    L += caves.piece_lines('quick_start.stage', s, rs, note="the versus's stage: RANDOM, and the speed")
    L += caves.piece_lines(DATA, UNSET + bytes(2),
                           note='6 characters (FF: none), 6 assist types, mode, done, armed (the build writes the team and mode)')
    out = outdir / 'quick_start.patch'
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out}: {len(b) + len(t) + len(s) + len(UNSET) + 2} bytes of code and data')


if __name__ == '__main__':
    main()
