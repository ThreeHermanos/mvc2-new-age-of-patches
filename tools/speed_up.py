"""Speed-Up for any character (Marvelous Mayhem): writes its patches.

  python tools/speed_up.py

  patches/speed_up.patch              core: shared code in 1ST_READ (always needed)
  patches/speed_up/<character>.patch  one character: their byte in the speed-up table

  python tools/mvc2.py build speed_up                         # every eligible character
  python tools/mvc2.py build speed_up.ryu speed_up.guile      # just these

Quarter circle back + both kicks (LK+HK) for one bar of meter gives the character
Adamantium Wolverine's speed-up (his Berserker Charge) for DURATION frames: faster
walking, dashing, jumping and attacks. It starts as Wolverine's does, with the
game's hyper start (freeze, darkening, flash, voice), and the character glows as
he does while it lasts. It can't be used again until it runs out. Characters who
fly, or who have a move of their own on quarter circle back + LK+HK, use back,
down, down-back + LK+HK instead; so do characters who get flight from Flight
(tools/flight.py, the same command), when it's built.

Wolverine (who has the move) and Spiral (whose Speed Dance uses the same timers)
are not eligible. Bone Wolverine is: he has no speed-up a player can use (the game
only counts him among the speed-up characters for meter, below). On the ground his speed-up
starts his own Berserker Charge, a complete hyper combo the game never lets him do
(step 5): Wolverine's pose and claw thrust, then the same speed-up. Abyss is not selectable. Rogue is: her stolen
Wolverine speed-up sets the same timer.

How it works (1ST_READ.BIN; the new code, the table and the reader state are
pieces the build places in free space, tools/caves.py):

 1. Speed-up in the engine. Each frame the frame routine (0x8C047758, at
    0x8C0479D8) counts the u16 timers +0x3EA and +0x3EC down and sets +0x200 (sped
    up) while either is above 0; the movement, jump and animation code speed up on
    +0x200. Wolverine's speed-up (S_PL07A.BIN special 7, 0x8CE33E3E) only sets
    +0x200 = 1 and +0x3EA = 480, and calls 0x8C0F047C(character, &timer), the
    glow, which ends with the timer. A play test with the timer set on Guile:
    rise x1.25, gravity x1.5, faster walk and attacks, nothing odd.
 2. Input. The move-check gate 0x8C053CF4 (called by the frame routine every frame
    through a literal, 0x8C04790C, that Parry hooks) starts with 6 instructions
    (+0x254 = 0, r14 = character pushed, r2 = 0x8C2895F1) before the code Flight
    (0x8C053D00) and Air Dash (0x8C053D10) hook. They become a jump to `gate`, which
    does them, then the gate's own tests (bit 4 of 0x8C2895F1 clear, +0x411 == 0),
    and for a picked character (their byte in the speed-up table is QCB or RDP, by
    command(); the table piece starts as zeros) runs the game's command reader
    0x8C054E58 on their command record (REC_QCB or REC_RDP; QCB becomes RDP when
    Flight's hook is at 0x8C053D00, its flight command for the character is
    quarter circle back + LK+HK or holds it (their byte in flight.command 0,
    FLIGHT_QCB or FLIGHT_HCB) and
    the character's byte in Flight's table is
    Flight's MARK: the table's address is read from Flight's gate piece; the
    reader
    compares the direction bits of +0x34A, turned for facing, for equality, so a
    diagonal doesn't count as the direction next to it). Its
    state is the character's 8 bytes in the state piece (by slot, (char >> 9) &
    15). A character whose byte in speed_up.command is set (the setting
    speed_up_command.<character>, tools/speed_up_command.py) reads that record of
    the shared start commands instead (tools/start_commands.py, the piece
    start_commands.records), whatever Flight does. Otherwise, or with no match, it goes
    on to 0x8C053D00.
 3. Start. On a match, if the character is in a state a hyper could come from
    (action +0x1D0 standing, walking, crouching, jumping 0x00-0x06, forward dash
    0x0A, super jump 0x0D-0x0E, a normal 0x14, flight 0x18, air dash 0x1A), isn't
    sped up (+0x200 == 0, +0x3EA == 0) and has a bar (*(+0x40C), the level byte the game's
    hyper checks read): the input is consumed (0x8C055C3A), the other command
    inputs in progress cleared (memset +0x364, 104 bytes, the game's own reset)
    and this frame's new presses (+0x348, +0x34E) cleared, so neither a special
    sharing the motion nor a kick normal comes out of it. Then the hyper start
    0x8C050962(character, &FLASH_AT, 1), which Wolverine's speed-up calls the same
    way (0x8CE33E20): it spends the bar (0x8C056F10), starts the freeze and
    darkening (0x8C0EFDC0), plays the flash at the character plus FLASH_AT and the
    voice, and sets +0x327/+0x328, which the frame routine counts down and clears
    16 frames later (0x8C0479BE). The darkening it starts (0x8C0EFDC0, type 0)
    holds the other side still for 44 frames, counted by an object the character
    owns; objects of a sped-up character run faster, so +0x200 isn't set here
    (the first version did, and the freeze went by in about half the time). The
    freeze count +0x249 = HOLD makes the freeze check keep the freeze (THAW_*, the
    feature speed_up.freeze). +0x3EA = DURATION; this returns into the frame
    routine, which that same frame counts the timer once and sets +0x200
    (0x8C0479D8: no hitstop to skip it). In the freeze the frame routine doesn't
    run (0x8C04761C sends the freezing side's characters to 0x8C0510D8, which
    only steps a held animation, and skips the other side's), so the character
    stays still and the timer waits; when the darkening ends the freeze the
    character acts at once (an earlier version also held the character with hitstop: see HOLD). Then the glow (colour GLOW_COLOR, as
    Wolverine's). It returns without running the move checks that frame. Else
    (hit, block, a special, throw or hyper, no bar) it goes on to 0x8C053D00.
 4. Meter. A sped-up character gains no meter from their attacks, as Wolverine
    doesn't. The game does this only for the four characters with a speed-up of
    their own: the attacker's meter gain 0x8C056DE4 (called by the hit routine
    0x8C056F2E for the attacker, and by the attack start 0x8C05225E and others)
    returns without gaining when +0x200 is set (and +5 <= 1) and the character
    is Wolverine, Rogue, Spiral or Bone Wolverine: +0x414/+0x418 is a 64-bit mask
    with bit <character id> set, tested against 0x480 (ids 07, 0A) and
    0x02020000 (ids 31, 39). The attack start 0x8C05225E also halves the
    attack's meter value +0x410 for them (the defender's gain on a hit reads it,
    0x8C056F76). Only these four characters' files set +0x200, so the test is
    the same as "+0x200 set" in the game as it is; METER_* make it that (tst
    r2,r2 -> clrt: T is already 0 there, and the branch then takes the
    sped-up path), so a character sped up by Speed-Up is treated as Wolverine
    is. Being hit still gains meter (0x8C056F80 calls the gain past
    the test), as for Wolverine.
 5. Bone Wolverine's Berserker Charge. His file (S_PL39A.BIN, special 7,
    sp_charge: sp_atck_jmp[7] 0x8CE33BF4; init 0x8CE33C06, wait 0x8CE33C86, end
    0x8CE33D4E) holds the adamantium Wolverine's Berserker Charge (S_PL07A.BIN
    0x8CE33D00) byte for byte, but nothing sets the move: its command (down,
    down-forward, forward + kick) is never checked. The one difference: his
    calls the hyper start 0x8C050834 (pl_hyper_start), Wolverine's the flash
    0x8C050962 (pl_hyper_flash). pl_hyper_start also opens the window for a
    delayed hyper combo (delay_flag +0x3F9 = 0xFF; the move keeps delay_timer
    +0x3F8 at 2 to its end): pl_delay_hyper_ck 0x8C053D20 runs the partner's
    hyper command checks on the point's input, so the partner can come in with
    a hyper combo of their own (Wolverine's Berserker Barrage X, down,
    down-forward, forward + LP+HP: the point tags out, action 28). Wolverine's
    opens no such window. The hyper background is the chain's count. When
    Bone Wolverine (id BONE) is on the ground (+0x1F9 != 2), `speed_up.go`
    sets the move up as his Weapon X command check does: routine_1 to 3 (+5,
    +6, +7) = 0, pl_sp_type +0x1E9 = 7, act_st_set(N_SUPER), and returns.
    sp_charge then does the rest. It stands him on the ground, sets the attack
    record 0x60, adds the side's hyper count, and plays animation 22/14
    (39 frames, 2 with attack boxes). On the animation's first mark comes the
    hyper start: a bar, the flash at FLASH_AT, the darkening. On the second
    mark come +0x200 = 1, +0x3EA = 480 and the glow. charge_end would then
    start the charge effect pls07_00 type 7 (his group 27 entries 5 then 6)
    while the mark is still there, but it calls pl_char_move first, and the
    marked cel shows for one frame, so the effect never starts: no pls07_00
    object exists during the move, his or Wolverine's (measured in Flycast,
    tests/autotest/test_bonerine_charge.py). At the animation's end he stands
    (pl_stand_ret). The freeze is a hyper's own
    (action 29), so neither the freeze count nor the pause option applies. In
    the air he gets the speed-up above, as everyone does.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import NAMES, Asm, slug  # noqa: E402
import caves  # noqa: E402
import flight  # noqa: E402
from caves import Sym  # noqa: E402

FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
import game_files  # noqa: E402
import start_commands  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)

QCB, RDP = 0x5A, 0x5B           # table values: quarter circle back / back, down, down-back
OWN = (0x07, 0x31)              # Wolverine, Spiral
ABYSS = (0x18, 0x19, 0x1A)
IDS = [i for i in range(0x3B) if i not in OWN + ABYSS]
# Characters who fly or have a move of their own on quarter circle back + LK+HK (a
# 3-step record down, down-back, back with LK+HK all pressed, flag 0x8000, in their
# S_PLxxA.BIN; found by kicks_qcb()) get back, down, down-back + LK+HK instead.
FLYERS = (0x0F, 0x2A, 0x2C, 0x2E, 0x33, 0x34)   # Doom, Storm, Magneto, War Machine, Iron Man, Sentinel

HOOK = 0x8C053CF4              # the gate's first 6 instructions (12 bytes)
HOOK_OLD = bytes.fromhex('76 90 00 e3 e6 2f 43 6e 3d d2 34 0e')
GATE_ON = 0x8C053D00           # the rest of the gate (Flight hooks here)
FLAGS = 0x8C2895F1             # bit 4 set: no move checks (the gate's own test)
READER = 0x8C054E58            # command reader (r4 char, r5 record, r6 state) -> r0
CONSUME = 0x8C055C3A           # after a match (r4 char, r5 state)
MEMSET = 0x8C129728            # (r4 dest, r5 byte, r6 count)
CMDS, CMDS_LEN = 0x364, 104    # command-input states the game itself clears
HYPER_START = 0x8C050962       # hyper start (r4 char, r5 &flash offset x,y, r6 bars):
                               # spends the bars, freeze, darkening, flash, voice
FLASH_AT = (10.0, 145.7142791748047)   # Wolverine's flash offset (S_PL07A.BIN 0x3F4C)
GLOW = 0x8C0F047C              # speed-up glow (r4 char, r5 &timer, r6 colour)
GLOW_COLOR = 2                 # Wolverine's (S_PL07A.BIN 0x8CE33E30)
HOLD = 60                      # freeze cap (frames): the freeze count +0x249 starts here.
                               # The darkening ends the freeze first, at its own 44
                               # (0x8C0EFE6C), and the character acts right away.
# Earlier version (kept in case it's wanted back): the character also got hitstop
# (+0x1A0 = FREEZE, 44 then 20) and the freeze check held the freeze while it ran
# (THAW_NEW was 7a 90 d0 70 4c 00 08 20 16 8b 45 84 08 20 04 8b 72 90 4c 00 fe c9
# 1c 88 0e 89: mov.w 0x1D0,r0 / add #-48,r0 / mov.b @(r0,r4),r0 / tst / bf keep ...).
# The frozen character's frame routine doesn't run in the freeze, so that hitstop
# only counted down after it: the character stood still FREEZE frames after
# everyone else had started again. To bring it back: in code_go write
# +0x1A0 = FREEZE after HYPER_START (mov.w 0x1A0,r0 / mov #FREEZE,r1 /
# mov.b r1,@(r0,r14)) and use that THAW_NEW.
#
# The freeze check (0x8C05107C, every frame while a side is frozen) counts +0x249
# down (lifting the freeze at 0) and otherwise lifts it unless the frozen character
# is in a hyper (action 28/29, substep 0). A hyper's freeze start sets +0x249 = 0,
# so its count runs 255, 254, ...; a freeze without a hyper (Speed-Up, Custom
# Combo) sets it to HOLD (under 64) after HYPER_START. Same 13 instructions:
#   mov r3,r0 / and #0xC0,r0 / tst r0,r0 / bt keep       count under 64: ours
#   mov.b @(5,r4),r0 / tst r0,r0 / bf lift
#   mov.w 0x1D0,r0 / mov.b @(r0,r4),r0 / and #254,r0 / cmp/eq #28,r0 / bt keep / nop
# (r3 = the count after the decrement.) It is its own feature, speed_up.freeze
# (patches/flash_freeze.patch, written here), so other features can use it too.
THAW_AT = 0x8C051094
THAW_OLD = bytes.fromhex('45 84 08 20 09 8b 77 90 4c 00 0c 60 1d 88 13 89 72 90 4c 00 0c 60 1c 88 0e 89')
THAW_NEW = bytes.fromhex('33 60 c0 c9 08 20 17 89 45 84 08 20 05 8b 73 90 4c 00 fe c9 1c 88 0f 89 09 00')
FREEZE_COUNT = 0x249           # the freeze count (see above)
# Options: bytes after the command records in speed_up.data (label speed_up.data:opts),
# 0 unless an option feature sets them.
#   +0 PAUSE: hitstop (+0x1A0) the character gets at the start. The frame routine
#      doesn't run in the freeze, so it counts down after the flash: the character
#      stands still that long while everyone else moves (the earlier behaviour).
#      Feature speed_up_pause sets it to PAUSE_FRAMES.
#   +1 GROUND: non-zero = can't start in the air (+0x1F9 == 2, the game's own air
#      test, 0x8C052930: jumps, super jumps, air normals, flight, air dash).
#      Feature speed_up_ground_only sets it to 1.
OPTS = 0x5C                    # RECORD + both command records
PAUSE_FRAMES = 20
AIR_STATE, AIRBORNE = 0x1F9, 2
OPTIONS = {'speed_up_pause': (0, PAUSE_FRAMES, 'pause after the flash'),
           'speed_up_ground_only': (1, 1, 'ground only')}


def row_options():
    """The options as checkboxes on the Speed-Up row of patch_notes.html:
    [[feature id, label, explanation], ...] (tools/patch_notes.py)."""
    return [['speed_up_pause', 'Pause after the flash',
             f'The character stands still for {PAUSE_FRAMES} frames after the flash while everyone else '
             'can already move. Off: they can act the moment the flash ends.'],
            ['speed_up_ground_only', 'Ground only',
             "Can't be started in the air (jumping, super jumping, flying, air dashing or during an air "
             'attack); there the command does what it would without Speed-Up. Off: it can be started in the air too.']]
# Meter (docstring step 4): `tst r2,r2` (the character mask test) -> `clrt`.
METER_GAIN_AT = 0x8C056E08     # attacker's meter gain 0x8C056DE4: sped up -> no gain
METER_HALF_AT = 0x8C052286     # attack start 0x8C05225E: sped up -> meter value halved
METER_OLD, METER_NEW = bytes.fromhex('28 22'), bytes.fromhex('08 00')
FLIGHT_STATE = 0x560           # Flight's reader state (tools/flight.py BUF)
HITSTOP = 0x1A0                # freeze frames: the frame routine skips the action
                               # and the speed-up timers while it counts down
LEVEL_PTR = 0x40C              # character's pointer to their side's meter level (bars)
SPED, TIMER = 0x200, 0x3EA     # sped-up flag, speed-up timer (u16)
DURATION = 480                 # frames: Wolverine's
# Bone Wolverine's own Berserker Charge (docstring 5)
BONE = 0x39                    # character id
BONE_CHARGE = 7                # pl_sp_type of sp_charge (S_PL39A.BIN sp_atck_jmp[7], 0x8CE33BF4)
SP_TYPE = 0x1E9                # pl_sp_type
ACT_ST_SET = 0x8C0530D8        # act_st_set (r4 char, r5 action)
N_SUPER = 29                   # action: hyper combo
# actions a speed-up may start from (bit per action id, all below 32)
ALLOWED = [0, 1, 2, 3, 4, 5, 6, 0x0A, 0x0D, 0x0E, 0x14, 0x18, 0x1A]
MASK = sum(1 << x for x in ALLOWED)
# Command records, in the format of Storm's flight record (S_PL2AA.BIN 0x2774): 3
# steps (directions of +0x34A: down 0x1000, down-back 0x1400, back 0x0400), then
# LK+HK (0x0060) all pressed (0x8000). Byte 4 is the command's id, which the reader
# compares with +0x448 in one mode; 0x7E is used by no character's records.
REC_QCB = bytes.fromhex('03 00 00 80 7e 00 00 00 00 10 00 14 00 04 60 00')   # down, down-back, back
REC_RDP = bytes.fromhex('03 00 00 80 7e 00 00 00 00 04 00 10 00 14 60 00')   # back, down, down-back
RECORD = (0x3B + 3) & ~3       # QCB record offset in the data piece, after the table; RDP after it
# Flight (tools/flight.py) gives quarter circle back + LK+HK to characters who can't
# fly. Speed-up can't tell at build time whether it's built, so it looks: Flight's
# hook at 0x8C053D00 has these bytes at 0x8C053D04 and its gate's address at
# 0x8C053D0C; FLIGHT_TABLE_AT is where that gate holds the flight table's address.
FLIGHT_SIG_AT, FLIGHT_SIG = 0x8C053D04, 0xD0018B0A    # 0a 8b 01 d0: bf / mov.l
FLIGHT_GATE_AT = 0x8C053D0C


def flight_table_at():
    """Offset in Flight's gate piece of its literal holding the flight table's address."""
    _, labels, _ = flight.code_gate()
    return labels['TABLE'] - flight.CODE1[0]


# A character's flight command (Flight's setting flight_command.<character>): their
# byte in Flight's piece flight.command, whose address is a literal of flight.cmd,
# whose address is a literal of the gate. 0 or FLIGHT_QCB: quarter circle back + LK+HK;
# FLIGHT_HCB, half circle back + LK+HK, holds its motion. With either, Speed-Up's default
# moves to back, down, down-back + LK+HK.
FLIGHT_QCB = start_commands.number(start_commands.QCB, start_commands.KK)
FLIGHT_HCB = start_commands.number(start_commands.HCB, start_commands.KK)
assert FLIGHT_QCB == start_commands.FLIGHT
assert sorted(k for a, b in start_commands.overlaps() for k in (a, b) if FLIGHT_QCB in (a, b)) == [FLIGHT_HCB, FLIGHT_QCB]


def flight_cmd_at():
    """(offset in Flight's gate of its literal holding flight.cmd's address, offset in
    flight.cmd of its literal holding flight.command's address)."""
    _, gl, _ = flight.code_gate()
    _, cl, _ = flight.code_cmd()
    return gl['CMDSUB'] - flight.CODE1[0], cl['CMDTAB'] - 0x8C000000


def kicks_qcb(i):
    """Whether character i has a move on quarter circle back + LK+HK (a record in
    their S_PLxxA.BIN: 3 steps down, down-back, back; LK+HK, all pressed)."""
    d = game_files.read(f'S_PL{i:02X}A.BIN')
    steps = struct.pack('<3H', 0x1000, 0x1400, 0x0400)
    at = d.find(steps)
    while at >= 0:
        st = at - 8
        if st >= 0:
            n, flags = struct.unpack_from('<2H', d, st)
            buttons = struct.unpack_from('<H', d, at + 6)[0]
            if n == 3 and flags & 0x8000 and buttons == 0x0060:
                return True
        at = d.find(steps, at + 1)
    return False


def command(i):
    """The table value of character i: RDP if they fly or have a quarter circle back
    + LK+HK move, else QCB (which becomes RDP at run time if Flight gives them flight)."""
    return RDP if i in FLYERS or kicks_qcb(i) else QCB


def flt(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def mova(a, l):
    def fn(pc, L):
        d = L[l] - ((pc & ~3) + 4)
        assert d % 4 == 0 and 0 <= d // 4 < 256, (l, d)
        return 0xC700 | d // 4
    a.f(fn)


def slot_state(a):
    """r6 = this character's reader state (r4 = character). Uses r0."""
    a.w(0x6643)                # mov r4,r6
    a.w(0x4619)                # shlr8 r6
    a.w(0x4601)                # shlr r6
    a.w(0xE00F)                # mov #15,r0
    a.w(0x2609)                # and r0,r6             (r4 >> 9) & 15
    a.w(0x4608)                # shll2 r6
    a.w(0x4600)                # shll r6               8 bytes an entry
    a.movl(0, 'STATE')         # mov.l STATE,r0
    a.w(0x360C)                # add r0,r6


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))


def code_gate():
    """From the gate (r4 = character): the gate's own start and tests, the reader."""
    a = Asm(0x8C000000)        # any 4-aligned base: the piece is placed later
    # entered from 0x8C053CF4 (r4 = character, pr = the frame routine)
    a.movw(0, 'K254')          # mov.w 0x254,r0
    a.w(0xE300)                # mov #0,r3
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.movl(2, 'FLAGS')         # mov.l FLAGS,r2
    a.w(0x0E34)                # mov.b r3,@(r0,r14)    the gate's first 6
    a.w(0x6020)                # mov.b @r2,r0
    a.w(0xC804)                # tst #4,r0
    a.bf('orig')               # no move checks now
    a.movw(0, 'K411')          # mov.w 0x411,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1
    a.w(0x2118)                # tst r1,r1
    a.bf('orig')               # input locked
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.movl(1, 'TABLE')         # mov.l TABLE,r1
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x001C)                # mov.b @(r0,r1),r0     QCB, RDP or 0 (not picked)
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')               # not picked
    a.w(0x6303)                # mov r0,r3
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'CMDTAB')        # mov.l CMDTAB,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0     its start command setting
    a.w(0x2008)                # tst r0,r0
    a.bt('dflt')               # none: its default
    a.w(0x6203)                # mov r0,r2
    start_commands.record_of(a, 'CMDREC')   # r5 = that record
    bra(a, 'read')
    a.w(0x0009)                #  nop
    a.label('dflt')
    a.w(0x6033)                # mov r3,r0
    a.movl(5, 'RECRDP')        # mov.l RECRDP,r5
    a.w(0x8800 | RDP)          # cmp/eq #RDP,r0
    a.bt('read')
    a.w(0x8800 | QCB)          # cmp/eq #QCB,r0
    a.bf('orig')
    a.movl(1, 'FSIGAT')        # mov.l 0x8C053D04,r1
    a.w(0x6212)                # mov.l @r1,r2
    a.movl(3, 'FSIG')          # mov.l FLIGHT_SIG,r3
    a.w(0x3230)                # cmp/eq r3,r2
    a.bf('qcb')                # Flight isn't built
    a.w(0x5312)                # mov.l @(8,r1),r3      Flight's gate (0x8C053D0C)
    a.movw(0, 'KFTAB')         # mov.w FLIGHT_TABLE_AT,r0
    a.w(0x023E)                # mov.l @(r0,r3),r2     the flight table
    a.w(0x84E1)                # mov.b @(1,r14),r0
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x002C)                # mov.b @(r0,r2),r0
    a.w(0x8800 | flight.MARK)  # cmp/eq #flight.MARK,r0
    a.bf('qcb')                # no Flight for them
    a.movw(0, 'KFSUB')         # mov.w FLIGHT_CMD_SUB_AT,r0
    a.w(0x033E)                # mov.l @(r0,r3),r3     Flight's flight.cmd
    a.movw(0, 'KFCMD')         # mov.w FLIGHT_CMD_TABLE_AT,r0
    a.w(0x033E)                # mov.l @(r0,r3),r3     flight.command
    a.w(0x84E1)                # mov.b @(1,r14),r0
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x003C)                # mov.b @(r0,r3),r0     their flight command (0: Flight's own)
    a.w(0x2008)                # tst r0,r0
    a.bt('read')               # Flight has quarter circle back + LK+HK
    a.w(0x8800 | FLIGHT_QCB)   # cmp/eq #FLIGHT_QCB,r0
    a.bt('read')               # so does its setting
    a.w(0x8800 | FLIGHT_HCB)   # cmp/eq #FLIGHT_HCB,r0
    a.bt('read')               # half circle back + LK+HK: holds quarter circle back's motion
    a.label('qcb')
    a.movl(5, 'RECQCB')        # mov.l RECQCB,r5
    a.label('read')
    a.w(0x4F22)                # sts.l pr,@-r15
    slot_state(a)
    a.movl(0, 'READER')        # mov.l READER,r0
    a.w(0x400B)                # jsr @r0               half circle back + LK+HK?
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('nomatch')
    a.movl(0, 'START')         # mov.l START,r0
    a.w(0x402B)                # jmp @r0               matched: the start checks
    a.w(0x0009)                #  nop                  (r14 and pr pushed)
    a.label('nomatch')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.label('orig')
    a.movl(2, 'FLAGS')         # mov.l FLAGS,r2        (the rest of the gate uses it)
    a.movl(0, 'GATE_ON')       # mov.l 0x8C053D00,r0
    a.w(0x402B)                # jmp @r0               on to the rest of the gate
    a.w(0x0009)                #  nop
    a.word('K254', 0x254)
    a.word('K411', 0x411)
    a.word('KFTAB', flight_table_at())
    a.word('KFSUB', flight_cmd_at()[0])
    a.word('KFCMD', flight_cmd_at()[1])
    a.long('FLAGS', FLAGS)
    a.long('TABLE', Sym('speed_up.data'))
    a.long('STATE', Sym('speed_up.state'))
    a.long('RECQCB', Sym('speed_up.data:qcb'))
    a.long('RECRDP', Sym('speed_up.data:rdp'))
    a.long('FSIGAT', FLIGHT_SIG_AT)
    a.long('FSIG', FLIGHT_SIG)
    a.long('READER', READER)
    a.long('GATE_ON', GATE_ON)
    a.long('START', Sym('speed_up.start'))
    a.long('CMDTAB', Sym('speed_up.command'))
    a.long('CMDREC', Sym(start_commands.PIECE))
    out = a.build()
    return out, a.relocs


def code_start():
    """Matched (r14 = character; r14 and pr pushed): start the speed-up if allowed."""
    a = Asm(0x8C000000)
    a.movl(1, 'OPTS')          # mov.l OPTS,r1
    a.w(0x8411)                # mov.b @(1,r1),r0      option: ground only
    a.w(0x2008)                # tst r0,r0
    a.bt('anywhere')
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x8800 | AIRBORNE)     # cmp/eq #2,r0          in the air
    a.bt('nomatch')
    a.label('anywhere')
    a.movw(0, 'K34A')          # mov.w 0x34A,r0
    a.w(0x00ED)                # mov.w @(r0,r14),r0    held now
    a.w(0xC960)                # and #0x60,r0
    a.w(0x8860)                # cmp/eq #0x60,r0
    a.bf('nomatch')            # both kicks down: the reader also matches when
    #                            both are let go, so a flight's leftover input
    #                            could start this just after the flight
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    action
    a.w(0x600C)                # extu.b r0,r0
    a.w(0xE120)                # mov #32,r1
    a.w(0x3012)                # cmp/hs r1,r0
    a.bt('nomatch')
    a.movl(1, 'MASK')          # mov.l MASK,r1
    a.w(0x600B)                # neg r0,r0
    a.w(0x410D)                # shld r0,r1            MASK >> action
    a.w(0x6013)                # mov r1,r0
    a.w(0xC801)                # tst #1,r0
    a.bt('nomatch')            # hit, block, special, throw, hyper...
    a.movw(0, 'K200')          # mov.w 0x200,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1
    a.w(0x2118)                # tst r1,r1
    a.bf('nomatch')            # sped up already
    a.movw(0, 'KTIMER')        # mov.w 0x3EA,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1
    a.w(0x2118)                # tst r1,r1
    a.bf('nomatch')            # or about to be (in the freeze)
    a.movw(0, 'K40C')          # mov.w 0x40C,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    &meter level
    a.w(0x6210)                # mov.b @r1,r2          bars
    a.w(0x2228)                # tst r2,r2
    a.bt('nomatch')            # no bar
    a.w(0x64E3)                # mov r14,r4
    slot_state(a)
    a.w(0x6563)                # mov r6,r5
    a.movl(0, 'CONSUME')       # mov.l CONSUME,r0
    a.w(0x400B)                # jsr @r0               the input is used up
    a.w(0x64E3)                #  mov r14,r4
    a.movw(4, 'KCMDS')         # mov.w 0x364,r4
    a.w(0x34EC)                # add r14,r4
    a.w(0xE500)                # mov #0,r5
    a.movl(0, 'MEMSET')        # mov.l MEMSET,r0
    a.w(0x400B)                # jsr @r0               other command inputs: start over
    a.w(0xE600 | CMDS_LEN)     #  mov #104,r6
    a.movw(0, 'K348')          # mov.w 0x348,r0
    a.w(0xE100)                # mov #0,r1
    a.w(0x0E15)                # mov.w r1,@(r0,r14)    this frame's new presses: none,
    a.w(0x7006)                # add #6,r0             so the kicks don't start a normal
    a.w(0x0E15)                # mov.w r1,@(r0,r14)
    a.movw(0, 'KFLIGHT')       # mov.w 0x560,r0
    a.w(0x0E16)                # mov.l r1,@(r0,r14)    Flight's command input (tools/flight.py,
    a.w(0x7004)                # add #4,r0             8 bytes): start over, or letting go of
    a.w(0x0E16)                # mov.l r1,@(r0,r14)    the kicks could start a flight next
    a.movl(0, 'GO')            # mov.l GO,r0
    a.w(0x402B)                # jmp @r0               the freeze and the speed-up
    a.w(0x0009)                #  nop
    a.label('nomatch')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.movl(2, 'FLAGS')         # mov.l FLAGS,r2
    a.movl(0, 'GATE_ON')       # mov.l 0x8C053D00,r0
    a.w(0x402B)                # jmp @r0               on to the rest of the gate
    a.w(0x0009)                #  nop
    a.word('K1D0', 0x1D0)
    a.word('K40C', LEVEL_PTR)
    a.word('K200', SPED)
    a.word('KCMDS', CMDS)
    a.word('K348', 0x348)
    a.word('K34A', 0x34A)
    a.word('K1F9', AIR_STATE)
    a.long('OPTS', Sym('speed_up.data:opts'))
    a.word('KFLIGHT', FLIGHT_STATE)
    a.word('KTIMER', TIMER)
    a.long('FLAGS', FLAGS)
    a.long('STATE', Sym('speed_up.state'))
    a.long('GATE_ON', GATE_ON)
    a.long('MASK', MASK)
    a.long('CONSUME', CONSUME)
    a.long('MEMSET', MEMSET)
    a.long('GO', Sym('speed_up.go'))
    out = a.build()
    return out, a.relocs


def code_go():
    """Started (r14 = character; r14 and pr pushed): freeze, then the speed-up.
    Bone Wolverine on the ground starts his own Berserker Charge instead (docstring 5)."""
    a = Asm(0x8C000000)
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.w(0x8800 | BONE)         # cmp/eq #BONE,r0
    a.bf('plain')
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    stance
    a.w(0x8800 | AIRBORNE)     # cmp/eq #2,r0
    a.bt('plain')              # in the air: the speed-up as everyone's
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1 = PL_NORM
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    a.movw(0, 'K1E9')          # mov.w 0x1E9,r0
    a.w(0xE100 | BONE_CHARGE)  # mov #7,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_sp_type: sp_charge
    a.movl(1, 'ACTST')         # mov.l act_st_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.w(0x410B)                # jsr @r1               a hyper combo, as his Weapon X
    a.w(0xE500 | N_SUPER)      #  mov #29,r5
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts                   no move checks this frame
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('plain')
    mova(a, 'FLASHAT')         # mova FLASHAT,r0
    a.w(0x6503)                # mov r0,r5             flash offset
    a.w(0xE601)                # mov #1,r6             one bar
    a.movl(0, 'HYPER')         # mov.l HYPER_START,r0
    a.w(0x400B)                # jsr @r0               a bar spent; freeze, flash, voice
    a.w(0x64E3)                #  mov r14,r4
    a.movw(0, 'K249')          # mov.w 0x249,r0
    a.w(0xE100 | HOLD)         # mov #HOLD,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    freeze count: a freeze without a hyper
    a.movl(1, 'OPTS')          # mov.l OPTS,r1
    a.w(0x6110)                # mov.b @r1,r1          option: pause (0 = none)
    a.movw(0, 'K1A0')          # mov.w 0x1A0,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    hitstop: counts down after the flash
    a.movw(0, 'KTIMER')        # mov.w 0x3EA,r0
    a.movw(1, 'KDUR')          # mov.w DURATION,r1
    a.w(0x0E15)                # mov.w r1,@(r0,r14)    for DURATION frames
    a.w(0x6503)                # mov r0,r5
    a.w(0x35EC)                # add r14,r5
    a.movl(3, 'GLOW')          # mov.l GLOW,r3
    a.w(0xE600 | GLOW_COLOR)   # mov #GLOW_COLOR,r6
    a.w(0x430B)                # jsr @r3               the glow, as Wolverine's
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts                   no move checks this frame
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('K249', FREEZE_COUNT)
    a.word('K1A0', HITSTOP)
    a.long('OPTS', Sym('speed_up.data:opts'))
    a.word('KTIMER', TIMER)
    a.word('KDUR', DURATION)
    a.long('HYPER', HYPER_START)
    a.long('FLASHAT', flt(FLASH_AT[0]))
    a.long('FLASHAT1', flt(FLASH_AT[1]))
    a.long('GLOW', GLOW)
    a.word('K1F9', AIR_STATE)
    a.word('K1E9', SP_TYPE)
    a.long('ACTST', ACT_ST_SET)
    out = a.build()
    return out, a.relocs


CORE = ROOT / 'patches' / 'speed_up.patch'
FLASH_FREEZE = ROOT / 'patches' / 'flash_freeze.patch'
CHARDIR = ROOT / 'patches' / 'speed_up'
FEATURES = ROOT / 'patches' / 'features.txt'
MARK_BEGIN, MARK_END = '# >>> speed_up: written by tools/speed_up.py', '# <<< speed_up'

HEADER = f"""# Speed-Up core. Generated by tools/speed_up.py; edit that, not this file.
#
# Shared code only: on its own it changes nothing. Each speed-up character is a
# separate patch in patches/speed_up/ (feature speed_up.<character>) that needs
# this one; it sets the character's byte in the speed-up table (piece
# speed_up.data): 0x{QCB:02X} for quarter circle back + LK+HK, 0x{RDP:02X} for back, down,
# down-back + LK+HK (characters who fly or have a quarter circle back + LK+HK
# move). For a bar: Wolverine's speed-up for {DURATION} frames, with a hyper's
# freeze. See tools/speed_up.py for how it works."""


def write_features():
    """The speed_up block of features.txt (between the markers, in [mayhem])."""
    L = [MARK_BEGIN,
         '# speed_up = every eligible character; speed_up.<character> = one character',
         '# (any mix). speed_up.core is the shared code they all need.',
         'speed_up: ' + ' '.join('+speed_up.' + slug(i) for i in IDS),
         'speed_up.core: speed_up +speed_up.freeze +' + start_commands.CORE,
         'speed_up.freeze: flash_freeze']
    L += [f'{name}: {name} +speed_up.core' for name in OPTIONS]
    L += ['# Settings: speed_up_command.<character>=1-8, a start command from the shared',
          '# list instead of the default (tools/speed_up_command.py, tools/start_commands.py).',
          'speed_up_command: @speed_up_command +speed_up.core']
    L += [f'speed_up.{slug(i)}: speed_up/{slug(i)} +speed_up.core' for i in IDS]
    L.append(MARK_END)
    s = FEATURES.read_text()
    if MARK_BEGIN in s:
        head, rest = s.split(MARK_BEGIN, 1)
        s = head + '\n'.join(L) + rest.split(MARK_END, 1)[1]
    else:
        anchor = '# <<< short_jump\n'
        assert s.count(anchor) == 1
        s = s.replace(anchor, anchor + '\n'.join(L) + '\n')
    FEATURES.write_text(s)


def main():
    d = game_files.read('1ST_READ.BIN')
    assert d[HOOK - LOAD:HOOK - LOAD + 12] == HOOK_OLD
    assert struct.unpack_from('<I', d, 0x8C04790C - LOAD)[0] == HOOK
    assert d[THAW_AT - LOAD:THAW_AT - LOAD + len(THAW_OLD)] == THAW_OLD
    for at in (METER_GAIN_AT, METER_HALF_AT):
        assert d[at - LOAD:at - LOAD + 2] == METER_OLD
        # the mask test: 0x480 / 0x02020000 against +0x414 / +0x418, just before
        assert struct.unpack_from('<H', d, at - LOAD + 2)[0] in (0x8B01, 0x8902)
    g, rg = code_gate()
    c, rc = code_start()
    o, ro = code_go()
    data = bytes(RECORD) + REC_QCB + REC_RDP + bytes(4)  # the table (zeros), the records, the options
    assert len(bytes(RECORD) + REC_QCB + REC_RDP) == OPTS
    # mov.l @(1,PC),r0 / jmp @r0 / nop / nop / .long gate
    hook = '01 d0 2b 40 09 00 09 00 {speed_up.gate}'
    L = HEADER.splitlines() + ['', 'file ' + FILE,
                               caves.edit_line(HOOK, HOOK_OLD, hook,
                                               "move-check gate's first 6 instructions -> speed-up check"),
                               '', "# Meter: sped up (+0x200), no meter from attacks, as Wolverine (the game's test",
                               '# is also on the character: Wolverine, Rogue, Spiral, Bone Wolverine).',
                               caves.edit_line(METER_GAIN_AT, METER_OLD, METER_NEW.hex(' '),
                                               'meter gain 0x8C056DE4: tst r2,r2 -> clrt, sped up: no gain'),
                               caves.edit_line(METER_HALF_AT, METER_OLD, METER_NEW.hex(' '),
                                               'attack start 0x8C05225E: tst r2,r2 -> clrt, sped up: meter value halved'),
                               '', '# The code, the table and the reader state: pieces the build places '
                               'in free space (tools/caves.py).']
    L += caves.piece_lines('speed_up.gate', g, rg, note='speed-up command check')
    L += caves.piece_lines('speed_up.start', c, rc, note='speed-up start: state, bar, input used up')
    L += caves.piece_lines('speed_up.go', o, ro, note='speed-up start: hyper freeze, freeze count, timer, glow')
    L += caves.piece_lines('speed_up.data', data, labels={'speed_up.data:qcb': RECORD,
                                                                 'speed_up.data:rdp': RECORD + len(REC_QCB),
                                                                 'speed_up.data:opts': OPTS},
                           note='speed-up table (a byte per character id: 0, QCB or RDP), then the '
                                'command records (quarter circle back, back-down-down-back; + LK+HK)')
    L += caves.piece_lines('speed_up.state', bytes(128),
                           note='command reader state, 8 bytes per character slot')
    L += caves.piece_lines('speed_up.command', bytes(0x3C),
                           note='a byte a character id: its start command (tools/start_commands.py), 0 = its default')
    CORE.write_text('\n'.join(L) + '\n')
    FLASH_FREEZE.write_text('\n'.join([
        "# A hyper's freeze without a hyper (Speed-Up, Custom Combo). Generated by",
        '# tools/speed_up.py; edit that, not this file. A feature that calls the hyper',
        '# start (0x8C050962) for its flash then sets the freeze count +0x249 under 64',
        '# (speed_up.HOLD); the freeze check then keeps the other side frozen until the',
        '# darkening ends it (or the count runs out). See THAW_* in tools/speed_up.py.',
        '', 'file ' + FILE,
        caves.edit_line(THAW_AT, THAW_OLD, THAW_NEW.hex(' '),
                        'freeze check: a freeze count under 64 keeps the freeze'), '']))

    CHARDIR.mkdir(exist_ok=True)
    for f in CHARDIR.glob('*.patch'):
        f.unlink()
    for i in IDS:
        v = command(i)
        how = ('back, down, down-back + LK+HK' if v == RDP else
               'quarter circle back + LK+HK (back, down, down-back with Flight)')
        (CHARDIR / f'{slug(i)}.patch').write_text(
            f'# Speed-Up: {NAMES[i]}, {how}. Generated by tools/speed_up.py; edit that, not this file.\n'
            '# Needs patches/speed_up.patch (the build adds it).\n'
            f'file {FILE}\n' + caves.edit_line(f'speed_up.data+{i:02X}', b'\0', f'{v:02x}',
                                               f'speed-up table entry {i:02X}') + '\n')
    for name, (off, val, what) in OPTIONS.items():
        (ROOT / 'patches' / f'{name}.patch').write_bytes((
            f'# Speed-Up option: {what}. Generated by tools/speed_up.py; edit that, not this file.\n'
            '# Needs patches/speed_up.patch (the build adds it). See OPTIONS in tools/speed_up.py.\n'
            f'file {FILE}\n' + caves.edit_line(f'speed_up.data+{OPTS + off:02X}', b'\0', f'{val:02x}',
                                                  f'option: {what}') + '\n').encode())
    write_features()
    print(f'wrote {CORE.name} ({len(g) + len(c) + len(o)} bytes of code) and {len(IDS)} character patches in patches/speed_up/')


if __name__ == '__main__':
    main()
