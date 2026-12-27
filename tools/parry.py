"""Parry (Marvelous Mayhem): writes patches/parry.patch.

  python tools/parry.py [OUT]       (OUT defaults to the patch above)

With no OUT it also writes patches/parry/<character>.patch and the parry block of
patches/features.txt (tools/char_table.py): parry.core is the code, and
parry.<character> turns it on for one character (parry = all of them).

Street Fighter III's parry. Tap forward just before a hit lands to parry a mid or
an overhead, tap down to parry a mid or a low; in the air, tap forward. The tap has
to start with the stick at neutral, go exactly forward or down, and be let go within 7
frames with no other direction after it, so no part of a motion parries. The tap
counts for 10 frames, or in blockstun (Street Fighter III's red parry) for its first 4
against a normal and 3 against a special or a hyper. A parry takes no damage and no chip. A hit mark shows where the
attack met the body, with a ring, a glow and a sound, on the frame of the contact.
Whatever the hit, the parrying character freezes for 15 frames while its guard goes up
(a forward tap: the pose of a variable counter call), then is free at once; the pose stays a moment longer, and any
input ends it. The attacker stays frozen 8 frames longer and shakes, so light attacks
can be punished. Each hit of a multi-hit move needs its own tap (a parry clears
the taps). A tap that parries nothing locks that direction out for 23 frames, so
mashing forward doesn't parry everything. Unblockable hits can't be parried, and
holding back blocks as usual.

How it works (1ST_READ.BIN):

 1. Tap timers. A byte per character and direction (forward, down) in a table,
    indexed by the character struct's address (char >> 9 is a different value for
    each of the six structs at 0x8C268340 + k*0x5A4; forward at that index, down
    one past it; 16 further on, the pose and shake bytes of 4, and 32, the stance). The per-character frame routine (0x8C047758) calls the move-check gate 0x8C053CF4 through a literal (0x8C04790C)
    that only that call loads, right after the input refresh and before the
    hitstop countdown, so it runs during hitstop too. The literal points at `tick`
    instead, which updates the timers and goes on to the gate: a running timer
    counts down one a game frame (on a frame where the action changes the game runs the
    frame routine twice, and the second run, told by move_again_flag 0x8C2895F5,
    leaves the timers alone). An idle one (0) starts at 33 when its direction is the only one
    held (+0x34A, turned around for facing; forward 0x0800, down 0x1000) and none was the frame
    before (+0x34C). A timer above 23 (its first 10 frames) is a live tap; 23 to 1 is the lockout.
    A live one drops to 23 when another direction is pressed, or the same one again, or it is
    still held 7 frames after the press. 3rd Strike's rule (check_10 in its decompilation,
    CMD_MAIN.c), where the limit is 6: one more here makes up for turbo.
 2. Hit. The hit routine asks which guard check the defender (r14) gets
    (0x8C0528DA: not whether it is on the ground, a super jump gets the ordinary one) through a literal (0x8C0560C0) that only that call loads, then
    runs that check. The literal points at `parry.gate`
    instead: for a defender whose byte in parry.chars (by character id, +0x01)
    is 0 it jumps to the game's own call; else to `parry`, which makes the same call and keeps its answer, then parries when:
      - the defender is in a free state: +0x05 == 0 (3 in hitstun), back not held
        (+0x34A & 0x0400; holding back is the game's own guard), and the action
        (+0x1D0) is standing, walking, jumping, crouching or standing back up (0x00-0x07: a
        down tap that was let go is still in 7 when the hit lands), the super
        jump (0x0D, 0x0E), or guard (0x12, 0x13; a parry in blockstun);
      - the hit (record at +0x1BC) isn't unguardable (byte 2 & 8);
      - forward is live and the defender is in the air (+0x1F9 == 2), or the hit isn't a low
        (byte 2 & 15 == 4); or down is live, the defender is on the ground and the
        hit isn't an overhead (byte 2 & 15 == 2; the guard check
        0x8C056920 lets 4 be blocked only crouching or holding down);
      - in blockstun (action 0x12 or 0x13 with the guard timer, +0x1DE, running) the tap is
        fresh: above 29 against a normal, 30 against a special or a hyper (byte 2 & 0x30),
        in place of 23 (`parry.red`). 3rd Strike's guard parry has 3 and 2 frames
        against 10. One more here makes up for turbo's 5 game frames in 4 screen frames (make_red_blocking_time and defense_ground in its
        decompilation, HITCHECK.c). A tap that is too old is blocked, as with no tap.
    Otherwise it returns the game's answer and the game goes on as before.
 3. Parry. The game's block result (0x8C056B06) puts the
    defender in the guard pose, with the defender's health (+0x420) saved and put
    back, so no chip; the blockstun (+0x1DE) it set is zeroed, which marks the guard
    as a parry (a block always has blockstun through its freeze). The defender's freeze
    press buffer (+0x352, which the frame routine ORs each frozen frame's new presses
    into, and which the game itself reads only to chain normals) is cleared, so it
    collects only the presses made during the parry's freeze. Then `parry.hit`:
      - Freeze: hitstop (+0x1A0) is 15 for the defender and 23 for the attacker (r13, and
        its owner at the defender's +0x1B8 when the attack is an object its owner holds,
        +0x19C & 1), in place of the hit's own. A projectile freezes for the same 15 and
        its owner doesn't.
      - Contact: the heavy hit's mark (0x8C0FD966) where the two boxes meet (0x8C0579CC),
        and the last two parts of the hyper's flash, the growing ring (0x8C0FF8C8) and the
        glow (0x8C0FF9C4), 100 units above the defender's feet. The flash itself
        (0x8C0FFADC) flies 13 sparks in for 15 frames before those two.
      - The sound (0x8C04223A, the routine the hit sounds use, sound 66).
      - Nothing else can hit or throw the defender during the freeze: the game's own
        can't-be-hit timer (+0x1ED) is set to 1, stands still in hitstop and runs out on
        the first free frame. So a fast multi-hit move lands its next hit after the freeze.
      - Both timers are cleared. Only one tap is ever live, so the down timer tells which it was.
      - In the air (`parry.block`, around the block result): the block's push is undone, so the flight
        goes on with the speeds it had (+0x5C to +0x6C), and a fall becomes a hop, up at 30% of the
        speed it fell at. 3rd Strike's rule (remake_mvxy_PoSB in its decompilation, PLS02.c).
      - Pose: on the ground, for down the crouching guard going up (group 5, 4), for forward the
        pose of a variable counter call (group 24, 1), which everyone has but Marrow: she shows the
        standing guard going up (group 5, 0). Its first 2 frames are skipped, so it shows at once.
    It leaves by the hit routine's own exit (0x8C0563FC), as a block does.
 4. Each frame (`parry.frame`, from the tick; not on a frame's second run):
      - Freeze: the game doesn't step animations in hitstop, so this steps the parrying
        character's, to its last frame (+0x143 & 0x80).
      - Out of it: on the last frozen frame (hitstop == 1) with no blockstun, if the
        defender is still guarding (0x12, 0x13; not hit by something else meanwhile), the
        freeze ends (hitstop 0, so this frame is already free): the attack buttons pressed
        during the freeze (+0x352 & 0x0360) are added to this frame's new presses (+0x348,
        +0x34E), then on the ground zero the x velocity and acceleration (no pushback) and
        set_action(0) (standing), in the air the game's end-of-air-move routine
        (0x8C05176E), and the move checks (the gate) run this same frame, so a button
        pressed during the freeze comes out on the first free frame, as in Street Fighter III.
      - After it: standing with another animation on it for up to 12 frames. The guard going
        down (group 5, 2), or the parry pose, held, with its first frames for the last 2. The
        pose shows over the stance's own hurt boxes (frame_box, +0x1C0): some are low: Ryu's
        boxes would duck Proton Cannon and Shoryu Reppa's third hit. Standing takes every
        input as usual and the new action sets its own animation, so nothing is delayed.
        When the byte that counts it runs out, the stance's own animation comes back
        (set_action(0) here would drop a character that floats as it stands).
      - Shake: a character marked as a parried attacker moves 5/3 of a unit a frame, two
        frames one way and two the other, as the game shakes one that was hit
        (dm_ko_shake), for the last 20 frames of its freeze, and ends where it started.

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
from sh4asm import assemble  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)

FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
OUT = ROOT / 'patches' / 'parry.patch'

TICK_LIT = 0x8C04790C          # frame routine: literal of the move-check gate call
GATE = 0x8C053CF4              # move-check gate (r4 char)
HIT_LIT = 0x8C0560C0           # hit routine: literal of the on-the-ground call
GROUND = 0x8C0528DA            # (r4 char) -> r0 != 0 if the ordinary guard check applies: on the ground, and
                               # in a super jump and some other air states. Not where the character is
BLOCK = 0x8C056B06             # block result (r4 defender, r5 attacker)
EXIT = 0x8C0563FC              # the hit routine's exit
CHARS = 0x8C268340             # first character struct
AGAIN = 0x8C2895F5             # move_again_flag: a new action sets it, and the frame routine runs once more
TOTAL = 33                     # a tap's timer: live while above LOCK
LOCK = 23
HOLD = 7                       # a tap held this long is no tap
RED, RED_SPECIAL = 4, 3        # the live frames of a tap in blockstun (10 out of it): against a normal, a special or hyper
FREE = (1 << 0 | 1 << 1 | 1 << 2 | 1 << 3 | 1 << 4 | 1 << 5 | 1 << 6 | 1 << 7
        | 1 << 0x0D | 1 << 0x0E | 1 << 0x12 | 1 << 0x13)   # actions that can parry

SET_ACTION = 0x8C0532A8        # (r4 char, r5 action)
AIR_NEUTRAL = 0x8C05176E       # end of an air move: flight / super jump air state (r4 char)
HIT_POS = 0x8C0579CC           # where the attack's box meets the body's (r4 defender, r5 attacker, r6 -> x, y, z)
MARK = 0x8C0FD966              # place a hit mark (r4 &x,y,z, r5 facing, r6 mark, r7 vector)
MARK_NO = 2                    # the heavy hit's mark
RING = 0x8C0FF8C8              # the hyper flash's growing ring (r4 &x,y,z)
GLOW = 0x8C0FF9C4              # and its glow (r4 &x,y,z)
RISE = 100                     # the ring and glow this far above the character's feet
SOUND = 0x8C04223A             # play a sound at a character (r4 char, r5 sound)
SOUND_ID = 66                  # the parry's sound, picked by ear
NO_HIT = 0x1ED                 # catch_ng_timer: can't be hit or thrown while it runs; stands still in hitstop
HOP = 30                       # percent of the falling speed that an air parry sends the character back up with
FREEZE = 15                    # the parrying character's freeze, whatever the hit's own (+0x1A0 hitstop)
STALL = 8                      # the attacker's is this much longer
SHAKE = 20                     # the attacker shakes for the last this many frames of it (a multiple of 4, so
                               # it ends where it started)
SHAKE_BY = 5 / 3               # units a frame, two one way and two the other
BUTTONS = 0x0360               # the four attack buttons in the press words (+0x348, +0x34E)
ANIM = 0x8C034E8C              # set an animation (r4 char, r5 group, r6 index)
ANIM_QUIET = 0x8C034F54        # the same without the sound its frame asks for (and r7 the frame to start on)
GUARDS = 5                     # animation group: guard (0 raise, 2 lower; 4 and 6 crouching)
TEAM = 24                      # animation group: calls and tags
CALL = 1                       # the pose of a variable counter call in it: every forward parry's
MARROW = 0x16                  # the one character without that pose (character id)
SKIP = 2                       # frames of a pose or guard skipped at the contact, so it shows at once
REST = 12                      # the pose or lowering guard stays this long after the freeze (any input ends it)
DROP = 2                       # and its first frames, the arm on its way, show for the last of them

TICK = (0x8C12891C, 0x8C12898E)    # unused library code: the tick
STATE = 16                         # a character's other two bytes, this far past its timers: the frames
                                   # left of its pose after a parry's freeze, and (+1) that it shakes
STANCE = 32                        # and its stance's animation (group 0), to go back to
TABLE_SIZE = 48                    # timers at 0, 3, 6, 9, 11, 14 (+1 for down)
STRINGS = {                        # library strings nothing points at
    'P1': (0x8C1C44A4, 0x8C1C44D0),    # "syHw Ver 1.07 ..."
    'P2': (0x8C1C437C, 0x8C1C43A8),    # "pd Ver 1.50 ..."
    'P3': (0x8C1C47E0, 0x8C1C480C),    # "pdLcd Ver 1.04 ..."
    'P4': (0x8C1C484C, 0x8C1C48AC),    # "bu Ver 1.47 ... VMS File System ..."
}
BLOCKS = STRINGS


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
    """The tap timers (r4 = character; the caller's delay slot). A tap is Street Fighter III's: from the
    stick at neutral, exactly forward or exactly down, let go in time and with nothing pressed after it."""
    def one(name, bit):
        """r2 = the timer's address, r3 = the directions held, r5 = held the frame before, r6 = newly held"""
        return f'''
        mov.b   @r2,r1
        tst     r1,r1
        bf      {name}_run
        tst     r5,r5               ! idle: a tap starts from neutral
        bf      {name}_set
        mov     r3,r0
        cmp/eq  #{bit},r0           ! and is this direction alone
        bf      {name}_set
        bra     {name}_set
        mov     #{TOTAL},r1
    {name}_run:
        add     #-1,r1              ! running: count down
        mov     #{LOCK},r0
        cmp/gt  r0,r1
        bf      {name}_set          ! in the lockout already
        tst     r6,r6
        bf      {name}_end          ! another direction, or this one again
        tst     r3,r3
        bt      {name}_set          ! let go
        mov     #{TOTAL - HOLD},r0
        cmp/gt  r0,r1
        bt      {name}_set          ! held, not for too long yet
    {name}_end:
        mov     #{LOCK},r1          ! it is no tap: on to the lockout
    {name}_set:
        mov.b   r1,@r2
        '''
    code, relocs = assemble(f'''
        mov.l   =0x{AGAIN:X},r1
        mov.b   @r1,r0
        tst     r0,r0
        bf      gate                ! the frame's second run: the timers have counted
        mov     r4,r2
        shlr8   r2
        shlr    r2
        mov.l   ={{parry.table-0x{CHARS >> 9:X}}},r1
        add     r1,r2               ! the forward timer, down at +1
        mov.w   =0x34C,r0
        mov.w   @(r0,r4),r0         ! held the frame before, turned by the facing
        shlr8   r0
        and     #0x3C,r0            ! back 0x04, forward 0x08, down 0x10, up 0x20
        mov     r0,r5
        mov.w   =0x34A,r0
        mov.w   @(r0,r4),r0         ! held
        shlr8   r0
        and     #0x3C,r0
        mov     r0,r3
        not     r5,r6
        and     r3,r6
        {one('fwd', 0x08)}
        add     #1,r2
        {one('down', 0x10)}
        mov.l   ={{parry.frame}},r1
        jmp     @r1                 ! the freeze, the pose and the shake
        nop
    gate:
        mov.l   =0x{GATE:X},r1
        jmp     @r1                 ! on to the move checks
        nop
    ''')
    for k in range(6):
        i = ((CHARS + k * 0x5A4) >> 9) - (CHARS >> 9)
        assert 0 <= i and i + 1 < STATE
    return code, relocs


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


CONSTS = {k: v for k, v in globals().items() if k.isupper() and isinstance(v, int)}


def code_hit():
    """The parry's own effects, from the block result (r14 = defender, r13 = attacker, which may
    be a projectile): the freezes, the mark where the attack met the body, the ring and glow, the
    sound, and the pose. Then the hit routine's exit, which takes pr from its own stack."""
    return assemble(f'''
        add     #-12,r15
        mov.w   =0x1A0,r0
        mov     #FREEZE,r1
        mov.b   r1,@(r0,r14)        ! the parrying character's freeze
        bsr     attacker            ! r1 = the attack's freeze: a projectile's is the same
        mov     r13,r4
        mov.w   =0x19C,r0
        mov.b   @(r0,r13),r0
        tst     #1,r0               ! an attack that is an object held by its owner:
        bt      placed
        mov.w   =0x1B8,r0
        bsr     attacker
        mov.l   @(r0,r14),r4        ! the owner freezes with it
        mov.w   =0x1A0,r0
        mov.b   r1,@(r0,r4)
    placed:
        mov.w   =0x1A0,r0
        mov.b   r1,@(r0,r13)
        mov.w   =NO_HIT,r0
        mov     #1,r1
        mov.b   r1,@(r0,r14)        ! nothing hits or throws the character through the freeze
        mov     r14,r4
        mov     r13,r5
        mov.l   =HIT_POS,r0
        jsr     @r0
        mov     r15,r6
        mov     r15,r4
        mov.w   =0x130,r0
        mov.w   @(r0,r14),r5        ! facing
        mov     #MARK_NO,r6
        mov.l   =MARK,r0
        jsr     @r0
        mov     #0,r7
        mov     #0x34,r0            ! the ring and glow: RISE above the feet
        fmov.s  @(r0,r14),fr3
        fmov.s  fr3,@r15
        mov     #0x38,r0
        fmov.s  @(r0,r14),fr3
        mov     #RISE,r1
        lds     r1,fpul
        float   fpul,fr4
        fadd    fr4,fr3
        mov     #4,r0
        fmov.s  fr3,@(r0,r15)
        mov.l   =RING,r0
        jsr     @r0
        mov     r15,r4
        mov.l   =GLOW,r0
        jsr     @r0
        mov     r15,r4
        mov     r14,r4
        mov.l   =SOUND,r0
        jsr     @r0
        mov     #SOUND_ID,r5
        add     #12,r15
        mov     r14,r2
        shlr8   r2
        shlr    r2
        mov.l   =TIMERS,r0
        add     r0,r2
        mov.b   @(1,r2),r0          ! only one tap is ever live: was it down?
        mov     #{LOCK},r1
        cmp/gt  r1,r0
        movt    r7
        mov     #0,r0               ! the next tap counts at once
        mov.b   r0,@r2
        mov.b   r0,@(1,r2)
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bt      done                ! in the air: the air guard as it is
        mov     #4,r6               ! down: the crouching guard going up
        tst     r7,r7
        bf/s    show
        mov     #GUARDS,r5
        mov     #0,r6               ! forward: the guard going up
        mov.b   @(1,r14),r0         ! character id
        cmp/eq  #MARROW,r0
        bt      show
        mov     #CALL,r6            ! or the pose of a variable counter call
        mov     #TEAM,r5
    show:
        mov     r14,r4
        mov.l   ={{parry.show}},r0
        jsr     @r0
        mov     #SKIP,r7
    done:
        mov.l   =EXIT,r0
        jmp     @r0
        nop

    attacker:                       ! r4, if it is a character, freezes for longer (r1) and shakes
        mov.l   =CHARS,r2
        mov     r4,r0
        sub     r2,r0
        mov.w   =0x21D8,r2          ! six characters of 0x5A4
        cmp/hs  r2,r0
        bt      no
        mov     r4,r2
        shlr8   r2
        shlr    r2
        mov.l   =STATES,r0
        add     r0,r2
        mov     #1,r0
        mov.b   r0,@(1,r2)
        mov     #{FREEZE + STALL},r1
    no: rts
        nop
        .long   STATES, {{parry.table{STATE - (CHARS >> 9):+#x}}}
        .long   TIMERS, {{parry.table{-(CHARS >> 9):+#x}}}
    ''', consts=CONSTS)


def code_red():
    """The parry check, between P3 and P4 (r14 = defender, r3 = the timer a live tap is above): in
    blockstun a tap is live only for its first frames, as Street Fighter III's guard parry. Leaves
    r5 = 0 for a defender in the air."""
    return assemble(f'''
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        add     #-2,r0
        mov     r0,r5
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        and     #0xFE,r0
        cmp/eq  #0x12,r0            ! guarding
        bf      go
        mov.w   =0x1DE,r0
        mov.b   @(r0,r14),r0
        tst     r0,r0
        bt      go                  ! with no blockstun left (or none: held back near an attack)
        mov.w   =0x1BC,r0
        mov.l   @(r0,r14),r1        ! the hit's record
        mov.b   @(2,r1),r0
        tst     #0x30,r0            ! a special or a hyper?
        bt/s    go
        mov     #{TOTAL - RED},r3
        mov     #{TOTAL - RED_SPECIAL},r3
    go: mov.l   ={{parry.P4}},r0
        jmp     @r0
        nop
    ''', consts=CONSTS)


def code_block():
    """The game's block result (r4 = r14 = defender, r5 = attacker), and in the air none of its push: the
    flight goes on as it was, a fall turned into a small hop, as Street Fighter III's (remake_mvxy_PoSB)."""
    return assemble(f'''
        sts.l   pr,@-r15
        add     #-20,r15
        mov     r14,r2              ! its speeds and accelerations, +0x5C to +0x6C
        add     #0x5C,r2
        mov     r15,r1
        mov     #5,r3
    save:
        mov.l   @r2+,r0
        mov.l   r0,@r1
        dt      r3
        bf/s    save
        add     #4,r1
        mov.l   =BLOCK,r0
        jsr     @r0
        nop
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bf      blocked             ! on the ground
        mov     r14,r2
        add     #0x5C,r2
        mov     r15,r1
        mov     #5,r3
    back:
        mov.l   @r1+,r0
        mov.l   r0,@r2
        dt      r3
        bf/s    back
        add     #4,r2
        mov     #0x60,r0
        fmov.s  @(r0,r14),fr3
        fldi0   fr4
        fcmp/gt fr3,fr4             ! falling?
        bf      blocked
        mov.l   =HOP,r1
        lds     r1,fpul
        fsts    fpul,fr4
        fmul    fr4,fr3
        fmov.s  fr3,@(r0,r14)
    blocked:
        add     #20,r15
        lds.l   @r15+,pr
        rts
        nop
        .align
        .long   HOP, {struct.unpack('<I', struct.pack('<f', -HOP / 100))[0]:#x}
    ''', consts={k: v for k, v in CONSTS.items() if k != 'HOP'})


def code_show():
    """Set animation r5/r6 on character r4 and step it r7 frames, or to its last one."""
    return assemble(f'''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov     r7,r13
        mov.l   =ANIM_QUIET,r0
        jsr     @r0
        mov     #0,r7
    step:
        tst     r13,r13
        bt      shown
        mov.w   =0x143,r0
        mov.b   @(r0,r14),r0
        tst     #0x80,r0            ! its last frame?
        bf      shown
        add     #-1,r13
        mov.l   ={{parry.step}},r0
        jsr     @r0
        mov     r14,r4
        bra     step
        nop
    shown:
        lds.l   @r15+,pr
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    ''', consts=CONSTS)


def code_step():
    """Character r4's animation one frame on, without the sound the new frame asks for: the game's own step
    (0x8C034DEE) plays it, and a few of these poses shout. Never called on an animation's last frame."""
    return assemble('''
        mov.w   =0x142,r0
        mov.b   @(r0,r4),r1         ! what is left of this frame
        add     #-1,r1
        tst     r1,r1
        bf/s    stepped
        mov.b   r1,@(r0,r4)
    next:
        mov.w   =0x154,r0
        mov.l   @(r0,r4),r2
        add     #20,r2              ! the next frame's record
        mov.l   r2,@(r0,r4)
        mov.w   =0x140,r1
        add     r4,r1
        mov     #5,r3
    copy:
        mov.l   @r2+,r0
        mov.l   r0,@r1
        dt      r3
        bf/s    copy
        add     #4,r1
        mov.w   =0x142,r0
        mov.b   @(r0,r4),r0
        tst     r0,r0
        bt      next                ! a frame of no length (Gambit's has two)
        add     #-20,r2
        mov.w   @(18,r2),r0         ! its boxes
        extu.w  r0,r0
        shll2   r0
        shll2   r0
        mov.w   =0x16C,r1
        add     r4,r1
        mov.l   @r1,r1
        add     r1,r0
        mov.w   =0x1C0,r1
        add     r4,r1
        mov.l   r0,@r1
    stepped:
        rts
        nop
    ''', consts=CONSTS)


def code_frame():
    """Each character's game frame, after the timers (r4 = character): the attacker's shake, the
    pose after a freeze, and a parry's freeze. Then the move checks (the gate)."""
    sym = f'{{parry.table{STATE - (CHARS >> 9):+#x}}}'
    dot = struct.unpack('<I', struct.pack('<f', SHAKE_BY))[0]
    return assemble(f'''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov     r4,r13
        shlr8   r13
        shlr    r13
        mov.l   =STATES,r0
        add     r0,r13              ! r13 = its two bytes
        mov.w   =0x1A0,r0
        mov.b   @(r0,r14),r12       ! r12 = hitstop

        mov.b   @(1,r13),r0         ! shaking?
        tst     r0,r0
        bt      rest
        tst     r12,r12
        bf      quake
        mov     #0,r0               ! the freeze is over
        bra     rest
        mov.b   r0,@(1,r13)
    quake:
        mov     #SHAKE,r1
        cmp/gt  r1,r12
        bt      rest
        mov.l   =DOT,r1
        lds     r1,fpul
        fsts    fpul,fr4
        mov     r12,r0
        tst     #2,r0
        bf      right
        fneg    fr4
    right:
        mov     #0x34,r0
        fmov.s  @(r0,r14),fr3
        fadd    fr4,fr3
        fmov.s  fr3,@(r0,r14)

    rest:                           ! the pose after a freeze
        mov.b   @r13,r0
        tst     r0,r0
        bt      freeze
        tst     r12,r12
        bf      drop                ! frozen again
        mov     r0,r1
        mov.b   @(5,r14),r0
        tst     r0,r0
        bf      drop                ! hit
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        tst     r0,r0
        bf      drop                ! doing something else
        add     #-1,r1
        tst     r1,r1
        bt/s    stand
        mov.b   r1,@r13
        bsr     own
        nop
        bf      lower
        mov     r1,r0
        cmp/eq  #DROP,r0
        bf      go
        bsr     wear                ! the arm on its way down
        mov     #2,r7
        bra     go
        nop
    lower:                          ! the guard's last picture: standing in 2 frames
        mov     #2,r2
        cmp/gt  r2,r1
        bf      go
        mov.w   =0x143,r0
        mov.b   @(r0,r14),r0
        tst     #0x80,r0
        bt      go
        bra     go
        mov.b   r2,@r13
    stand:                          ! the stance's animation back, the action as it is (a new one
        mov     #{STANCE - STATE},r0         ! would drop a character that floats)
        mov.b   @(r0,r13),r6
        mov     r14,r4
        mov.l   =ANIM,r0
        jsr     @r0
        mov     #0,r5
        bra     go
        nop
    drop:
        mov     #0,r0
        mov.b   r0,@r13
        .align

    freeze:
        tst     r12,r12
        bt      go                  ! not frozen
        mov.w   =0x1DE,r0
        mov.b   @(r0,r14),r0        ! blockstun
        tst     r0,r0
        bf      go                  ! a block
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        and     #0xFE,r0
        cmp/eq  #0x12,r0            ! guarding, so a parry
        bf      go
        mov     r12,r0
        cmp/eq  #1,r0
        bt      free
        mov.w   =0x143,r0           ! frozen: the animation plays on, to its last frame
        mov.b   @(r0,r14),r0
        tst     #0x80,r0
        bf      go
        mov.l   ={{parry.step}},r0
        jsr     @r0
        mov     r14,r4
        bra     go
        nop

    free:                           ! the freeze's last frame: out of it, with its presses
        mov.w   =0x1A0,r0
        mov     #0,r1
        mov.b   r1,@(r0,r14)
        mov.w   =0x352,r0
        mov.w   @(r0,r14),r1        ! presses during the freeze
        mov.w   =BUTTONS,r2
        and     r2,r1
        mov.w   =0x348,r0           ! as new presses this frame (both press words)
        mov.w   @(r0,r14),r2
        or      r1,r2
        mov.w   r2,@(r0,r14)
        mov.w   =0x34E,r0
        mov.w   @(r0,r14),r2
        or      r1,r2
        mov.w   r2,@(r0,r14)
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bf      ground
        mov.l   =AIR_NEUTRAL,r0
        jsr     @r0
        mov     r14,r4
        bra     go
        nop
    ground:
        bsr     own
        nop
        movt    r12                 ! r12 = 1: the counter call's pose
        fldi0   fr4
        mov     #0x5C,r0            ! no pushback
        fmov.s  fr4,@(r0,r14)
        mov     #0x68,r0
        fmov.s  fr4,@(r0,r14)
        mov     r14,r4
        mov.l   =SET_ACTION,r0
        jsr     @r0
        mov     #0,r5               ! standing, free to do anything
        mov.w   =0x158,r0
        mov.b   @(r0,r14),r1        ! the stance's animation, for later
        mov     #{STANCE - STATE},r0
        mov.b   r1,@(r0,r13)
        mov     #REST,r1
        tst     r12,r12             ! and the pose stays on it:
        bt/s    guard
        mov.b   r1,@r13
        bsr     wear                ! the counter call's, held where the freeze left it
        mov     #{SKIP + FREEZE},r7
        bra     go
        nop
    guard:                          ! or the guard going down
        mov     r14,r4
        mov     #GUARDS,r5
        mov     #2,r6
        mov.l   ={{parry.show}},r0
        jsr     @r0
        mov     #0,r7

    go: mov     r14,r4
        mov.l   =GATE,r0
        lds.l   @r15+,pr
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        jmp     @r0                 ! the move checks, this same frame
        mov.l   @r15+,r14

    own:                            ! T = this shows the counter call's pose, not a guard (0, 2 or 4)
        mov.w   =0x158,r0
        mov.b   @(r0,r14),r0
        rts
        cmp/eq  #CALL,r0

    wear:                           ! that pose, r7 frames in, over the stance's boxes (frame_box, +0x1C0)
        sts.l   pr,@-r15
        mov.w   =0x1C0,r0
        mov.l   @(r0,r14),r1
        mov.l   r1,@-r15
        mov     r14,r4
        mov     #CALL,r6
        mov.l   ={{parry.show}},r0
        jsr     @r0
        mov     #TEAM,r5
        mov.l   @r15+,r1
        mov.w   =0x1C0,r0
        mov.l   r1,@(r0,r14)
        mov.w   =0x142,r0           ! and this frame stays: the next one would bring its own
        mov     #100,r1
        mov.b   r1,@(r0,r14)
        lds.l   @r15+,pr
        rts
        nop
        .long   STATES, {sym}
        .long   DOT, {dot:#x}
    ''', consts=CONSTS)


def code_parry():
    a = Frags(0)
    a.org('P1')
    a.label('parry')                 # r4 = r14 = defender, r13 = attacker
    a.w(0x4F22)                      # sts.l pr,@-r15
    a.movl(0, 'GROUND')              # mov.l GROUND,r0
    a.w(0x400B)                      # jsr @r0               the game's own question
    a.w(0x0009)                      # nop
    a.w(0x4F26)                      # lds.l @r15+,pr
    a.w(0x670C)                      # extu.b r0,r7          r7 = its answer, given back if no parry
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
    a.movl(0, 'RED')                 # mov.l parry.red,r0
    a.w(0x402B)                      # jmp @r0               a tap in blockstun is live for less
    a.w(0xE300 | LOCK)               # mov #23,r3            live: above this
    a.word('K1BC', 0x1BC)
    a.long('RED', Sym('parry.red'))
    a.long('TBL', Sym('parry.table', -(CHARS >> 9)))

    a.org('P4')
    a.label('P4')
    a.w(0x6120)                      # mov.b @r2,r1          forward
    a.w(0x3137)                      # cmp/gt r3,r1
    a.bf('down')
    a.w(0x2558)                      # tst r5,r5             0 in the air
    a.bt('yes')                      # air: forward parries anything
    a.w(0x6063)                      # mov r6,r0
    a.w(0x8804)                      # cmp/eq #4,r0
    a.bf('yes')                      # ground: anything but a low
    a.label('down')
    a.w(0x8421)                      # mov.b @(1,r2),r0      down
    a.w(0x3037)                      # cmp/gt r3,r0
    a.bf('out')
    a.w(0x2558)                      # tst r5,r5             0 in the air
    a.bt('out')                      # down is for the ground
    a.w(0x6063)                      # mov r6,r0
    a.w(0x8802)                      # cmp/eq #2,r0
    a.bt('out')                      # not an overhead
    a.label('yes')
    a.movw(0, 'K420')                # mov.w 0x420,r0
    a.w(0x01ED)                      # mov.w @(r0,r14),r1    health
    a.w(0x2F16)                      # mov.l r1,@-r15
    a.w(0x64E3)                      # mov r14,r4
    a.movl(0, 'BLOCK')               # mov.l parry.block,r0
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
    a.movl(0, 'TO_S')                # mov.l parry.hit,r0
    a.w(0x402B)                      # jmp @r0               on to the parry's own effects
    a.w(0x0009)                      # nop
    a.label('out')
    a.w(0x000B)                      # rts
    a.w(0x6073)                      # mov r7,r0
    a.word('K420', 0x420)
    a.word('P_K1DE', 0x1DE)
    a.word('P_K352', 0x352)
    a.long('BLOCK', Sym('parry.block'))
    a.long('TO_S', Sym('parry.hit'))
    return a


HEADER = """# Parry (Marvelous Mayhem). Generated by tools/parry.py; edit that, not this file.
#
# Street Fighter III's parry: tap forward just before a hit to parry a mid or an
# overhead, down for a mid or a low, forward in the air. The tap starts at neutral and
# is let go, as in 3rd Strike: no part of a motion parries. No damage, no chip; a hit
# mark, a ring, a glow and a sound at the contact, a 15-frame freeze with the guard
# going up, then the parrying character is free while the attacker stays frozen 8
# frames longer, shaking. In blockstun the tap has 4 frames instead of 10, or 3
# against a special or a hyper. A forward parry on the ground shows the pose of a
# variable counter call (Marrow has none: her guard). A down parry shows the crouching guard.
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
    pieces = {'hit': (code_hit(), 'the parry: freezes, mark, ring and glow, sound, pose'),
              'red': (code_red(), 'a tap in blockstun: live for 4 frames, 3 against a special or hyper'),
              'block': (code_block(), 'the block result, with the hop of an air parry in place of its push'),
              'show': (code_show(), 'set an animation and step it, silently'),
              'step': (code_step(), 'step an animation, silently'),
              'frame': (code_frame(), 'each frame: the shake, the pose, the way out of the freeze')}
    a = code_parry()
    frags = a.build()
    assert a.labels['parry'] == BLOCKS['P1'][0]
    for k, b in frags.items():
        s, e = BLOCKS[k]
        if True:
            assert all(c >= 0x20 or c in (0, 10) for c in d[s - LOAD:e - LOAD]), k
    L = HEADER.splitlines() + ['', 'file ' + FILE]
    L.append(caves.edit_line(TICK_LIT, d[TICK_LIT - LOAD:TICK_LIT - LOAD + 4], '{parry.tick}',
                             'frame routine: move-check gate -> tap timers, then the gate'))
    L.append(caves.edit_line(HIT_LIT, d[HIT_LIT - LOAD:HIT_LIT - LOAD + 4], '{parry.gate}',
                             'hit routine: on the ground? -> the same, then the parry check'))
    L += ['', '# The code and the tap timers: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('parry.tick', tick, tick_relocs, at=TICK[0], note='tap timers, then the gate')
    L += caves.piece_lines('parry.table', bytes(TABLE_SIZE),
                           note='a byte per character: forward timer, down timer; pose frames left, shaking; stance')
    L += caves.piece_lines('parry.gate', gate, gate_relocs, note='the parry for the characters who have it')
    L += caves.piece_lines('parry.chars', bytes(char_table.SIZE),
                           note='a byte per character id: 1 = can parry')
    for k, ((b, relocs), note) in pieces.items():
        L += caves.piece_lines('parry.' + k, b, relocs, note=note)
    notes = {'P1': 'parry: ground call, hitstun and back checks',
             'P2': 'parry: free action check',
             'P3': 'parry: unguardable, height, timers',
             'P4': 'parry: tap checks and the block result'}
    for k, b in frags.items():
        L += caves.piece_lines('parry.' + k, b, a.relocs[k], at=BLOCKS[k][0], note=notes[k])
    out.write_text('\n'.join(L) + '\n')
    if len(sys.argv) == 1:
        char_table.char_patches('parry', 'parry.chars', 'Parry', 'parry')
        char_table.write_features('parry', 'parry', 'parry', old=['parry: parry'])
    print(f'wrote {out}: gate {len(gate)}, tick {len(tick)}, table {TABLE_SIZE}, '
          + ', '.join(f'{k} {len(b)}' for k, b in [*frags.items(), *((k, v[0][0]) for k, v in pieces.items())])
          + ' bytes')


if __name__ == '__main__':
    main()
