"""Flight for characters who can't fly (Marvelous Mayhem): writes its patches.

  python tools/flight.py

  patches/flight.patch              core: shared code in 1ST_READ (always needed)
  patches/flight/<character>.patch  one character: their byte in the flight table

  python tools/mvc2.py build flight                       # every eligible character
  python tools/mvc2.py build flight.ryu flight.guile      # just these

Quarter circle back + both kicks (Storm's and Magneto's flight command) starts
flight; the same command again ends it. Flight runs out after DURATION frames
(Magneto's 600; the feature flight_time, tools/flight_time.py, sets another
length) and ends as Magneto's does (step 6), unless the command is repeated or
the character is hit first. Air normals during flight are unlimited.
The flying animation is the character's neutral falling loop (group 1, index 10,
what the game's fall action plays); the takeoff plays the jump (group 1, index
0). These characters have no flight animations (group 26).

The six characters who already fly (Doom, Storm, Magneto, War Machine, Iron Man,
Sentinel: NATIVE) can be picked too, to fly with ours instead of their own:
flight.<character> on its own gives them their own numbers (takeoff, speed, time:
OWN_TAKEOFF, the speed table, OWN_TIME), so it only matters with a setting changed
(patch_notes.html leaves them out otherwise). `flight` alone is the others. Their
own flight command is the same quarter circle back + LK+HK, so step 1 takes it
before their move chain does. They keep their looks: their takeoff animation (group
26 index 0) and their hover (group 26 index 1, what the action 0x18 start sets),
and the flight tick's group 26 movement animations (step 3 swaps those only for the
others). Their own code tests +0x201 for zero only, so MARK reads as flying to it
(their flight specials work). Their own flight timer (NATIVE: Doom +0x2AE, War
Machine and Iron Man +0x2A8, Magneto +0x2AA, Sentinel +0x2A4, words; Storm +0x2B4,
a long), which their frame routine counts down while +0x201 != 0 and which would
end our flight, is set to HOLD at our start and every frame in `land` (step 6).
Their moves aren't ended by step 5: their own flight doesn't need it.
Dhalsim and M. Bison are left out: their own code uses the flying flag (+0x201)
for their own moves. Abyss is not selectable.

How it works (1ST_READ.BIN; the new code and the flight table are pieces the
build places in free space, tools/caves.py; the @addresses in the patch are where
they were play-tested):

 1. Input. The gate 0x8C053CF4 (only caller of each character's move-check chain,
    table entry 1) is entered every frame a character may start a special. Its
    flag test is tightened (a redundant extu.b dropped) to make room for a jump to
    `gate` after it; `gate` does the gate's own +0x411 test, then, for a picked
    character (their byte in the flight table is MARK; the table piece starts as
    zeros), runs the game's command reader 0x8C054E58 on a copy of Storm's
    flight command record (qcb, then LK+HK together), or on the start command the
    character's byte in flight.command picks (the setting flight_command.<character>,
    tools/flight_command.py; the record from the shared start commands,
    tools/start_commands.py; the piece flight.cmd picks it), with its state in +0x560
    (8 bytes no code refers to). It is skipped while +0x201 holds another flight's
    value. On a match it consumes the input (0x8C055C3A), clears the character's
    other command inputs in progress (memset +0x364, 104 bytes: the game's own
    reset, as at 0x8C04F3A4) so a special sharing the motion (Ryu's qcb+K) can't
    complete from the same input a frame later, clears this frame's new presses
    (+0x348, +0x34E) so the air-normal check in the flight/jump tick (0x8C0518A0,
    later in the same frame) doesn't turn the kicks into j.HK, and:
      +0x201 == 0     -> +0x201 = MARK, set_action(0x18)   (start flight)
      +0x201 == MARK  -> flight end 0x8C05AC74 (+0x201 = 0, velocity 0, straight
                         into the fall, cancelling an attack in progress)
    It returns without running the chain that frame. Otherwise it goes on to
    0x8C053D10 (the chain call; Magic ROM's own hook there is untouched).
 2. Flight start. The action-start table entry for action 0x18 (0x8C14EADC) points
    at `init`: with +0x201 == MARK it does what the flight start does (+0x1F9 = 2,
    +0x1D3..+0x1D5 = 0, velocity 0) plus +0x1D6 = 0xFF (full air-attack allotment:
    the character's own code needs it to start an air normal and counts it down)
    and sets the falling loop (NATIVE: their hover, group 26 index 1, as the
    original does); anything else goes to the original 0x8C0536C4.
    It also clears +0x1FC (jump type: set by a super jump), as Sentinel's and Iron
    Man's flight starts do: the flying-screen check (0x8C058BCC) needs it on the
    attacker, and the fall after flight (0x8C05176E) would otherwise be a super
    jump's fall, so attacks in flight or after it don't cause flying screen.
    Flight is restarted after every attack in flight, so the allotment never
    runs out.
 3. Flight movement animation. The two calls in the flight tick load the animation
    setter from one literal (0x8C05AD6C) only they use; it points at `anim`, which
    swaps group 26 for the falling loop when +0x201 == MARK (not for NATIVE).
    A character whose byte in the piece flight.rules has RULE_KEEP_JUMP (1) set
    (Anakaris, step 8) keeps his jump (group 1, 0) when it is already playing: the
    call does nothing, so a change of direction or a turn doesn't restart it.
 4. Takeoff (Sentinel's flight start, S_PL34A.BIN special 4: rise at 6.43 a frame,
    slowing by 0.536, 16 frames after its first, an attack allowed once 8 have
    passed). The start path in step 1 goes through `start`: set_action(0x18), the
    jump animation (NATIVE: their takeoff, group 26 index 0), then rise speed
    (+0x60) and slowdown (+0x6C). `init` zeroes both every time flight
    (re)starts and the flight tick never writes +0x6C, so a nonzero +0x6C with
    +0x201 == MARK means "taking off". The action 0x18 tick's only path (the
    trampoline 0x8C049756) loads the flight tick from a literal (0x8C0497D0) only it
    uses; it points at `tick`: while taking off it moves the character up, slows
    the rise and advances the (jump) animation, as Sentinel's takeoff does; when
    the rise speed passes END (17th frame), or past EARLY (9th frame on) with any
    new press (+0x34E), it zeroes both (NATIVE: and sets their hover, as their
    own takeoff does when it ends) and runs the flight tick. Iron Man's takeoff
    (special 5) ends with his own flight-start animation, which these characters
    don't have. RISE, SLOW, END and EARLY come from the character's takeoff record
    (piece flight.takeoff, 16 bytes a character id, Sentinel's by default;
    tools/flight_takeoff.py changes them: a longer or shorter takeoff, one no press
    ends, or none, a zero slowdown, which also skips the jump animation).
 7. Speed. The flight tick (every flyer's) moved Sentinel 800 a frame and everyone
    else 600 (0x8C05AC22, passed to 0x8C05B278). It reads a u16 per character id
    from the piece flight.speed (the same values) instead; tools/flight_speed.py
    changes a Flight character's.
 5. Moves that rise or fall. The frame routine calls 0x8C0506F8 right after the
    action tick through a literal (0x8C047918) only that call loads; it points at
    `land`: in our flight, a special (0x15), throw (0x1C) or hyper (0x1D) that has
    set a vertical speed (+0x60) or acceleration (+0x6C) ends the flight
    (+0x201 = 0), so an uppercut falls and lands after it, and a move that drops to
    the ground (Zangief's piledriver) reaches it. Flight holds a flying character
    above a minimum height, so such a move used to wait for the ground forever.
    Flight zeroes both at its start; fireballs and hurricane kicks don't set them
    and stay in flight. Normals (0x14) that rise or fall: a per-character switch,
    RULE_NORMALS_END (2) in the character's byte of the piece flight.rules (one
    byte per character id). With it set, a normal that has set either ends the
    flight the same way (Anakaris's down + LK, down + HK and forward + HK); with it
    clear, normals never end flight. It is set for Anakaris only (step 8).
    Switching it on for another character is one byte: in tools/flight.py, add the
    character's id to NORMALS_END. These air normals set vertical speed or gravity
    (s_plXX.c), so they are the ones it would end flight on: every air normal of
    Tron (jump_atck_ck and jump_atck set gravity) and, through her float
    (pl2a_float, every frame of her jump moves), likely Storm's; Hulk's j.HP and
    Cable's j.HP (a rise at an animation mark); Doom's j.HK; and the down + button
    dives of Zangief (down + LP), Morrigan, Wolverine, Rogue, Hayato, Chun-Li (a
    bounce on hit), Shuma-Gorath, War Machine, Iron Man, Thanos, Jin and Bone
    Wolverine (down + HK; several only above a height). Storm's and Magneto's own
    flight (+0x201 not MARK) is untouched.
 6. Timer, as Magneto's (S_PL2CA.BIN). His flight start (0x8CE31704) sets +0x2AA
    = 600; his frame routine (function table entry 0, called just before the call
    `land` replaces) counts it down while +0x201 != 0 and +5 == 0, and at 0 waits
    a frame at a time while in a special (0x15) or hyper (0x1D), else does what
    the flight end 0x8C05AC74 does (+0x201 = 0, velocity 0, gravity, straight into
    the fall, cutting off an air normal). Other flyers set theirs in their flight
    starts too: Doom, Iron Man, War Machine 480, Storm and Sentinel 900 (Storm's
    only clears +0x201, and her flight tick ends the flight). Ours: the flight
    command's start path in step 1 goes through `stamp`, which sets TIMER (+0x568,
    a word no code on the disc refers to) = the character's u16 in the piece
    flight.time (OWN_TIME, else DURATION; tools/flight_time.py) before `start`. In `land`,
    while +0x201 == MARK and +5 == 0, TIMER counts down; at 0 a special, throw or
    hyper (GROUNDING; Magneto's list has no throw, but cutting one off could leave
    the opponent caught) keeps TIMER at 1 until it ends, and anything else calls
    the flight end, then the original 0x8C0506F8. A play test against Magneto's
    timer counted the same (both drop ~1.25 per screen frame at the game speed
    used) and ended the same.
 8. Anakaris (flight.anakaris only; his code is S_PL04A.BIN to S_PL04F.BIN, one
    copy per player slot, loaded 0x8000 apart from 0x0CE30000; s_pl04.c):
    - His byte in flight.rules is RULE_KEEP_JUMP | RULE_NORMALS_END (3): his
      normals that rise or fall end flight (step 5), and his leg loop (below).
    - Level normals. jump_punch_move (+0x1084) and jump_kick_nml (+0x10BA) set his
      gravity (+0x6C) to -0.804 (-DOT_Y(0.375), the float at +0x1114) when it is 0,
      which in his jumps it never is, so in our flight each normal sank. Each
      loads that float with mova; the three instructions after it (+0x1098,
      +0x10CE) become mov.l @r0,r0 / jsr @r0 / mov r14,r4, and the float becomes
      the address of `flight.anakaris_grav`, which sets the same gravity unless he
      is in our flight (+0x201 == MARK). Out of our flight nothing changes.
    - The super jump's normals against a far or airborne opponent. pl04_atck_set's table
      entry 1 (+0x3834, attack type 1: a normal jump, and our flight) is
      jump_atck_ck (+0x0AD0); it points at `flight.anakaris_set` instead. In our
      flight, he uses his normal jump's set only against an opponent (+0x20C) on
      the ground (+0x1F9 != 2) and close: within 186.67 sideways (DOT_X(112)), as
      Dhalsim's close normals (s_pl25.c near_range, his jump kicks' range, read
      by the shared pl_far_ck 0x8C05145E, which compares only x). Against one
      airborne, or on the ground farther away, as the attack starts, it sets
      sjump_flag (+0x1FC) = 2, calls jump_atck_ck in his copy
      (0x0CE30000 + work_no +0x1A4 * 0x8000 + 0xAD0), then puts sjump_flag back to
      0. jump_punch and jump_kick read sjump_flag only to pick the move: the super
      jump's kicks (group 20, 8 to 10, pl04_at_sjump_lk/mk/hk) and the super-jump
      chain tables (+0x3F4) for all six. The opponent is read at each attack's
      start, a chained one too. Nothing else sees the flag: the attack runs as
      any normal in flight (type 1, jump_move), so no flying screen. The super
      jump's HK (20/10) reaches farther, so from afar it zones a grounded opponent:
      against a standing Ryu it hits 320 apart (misses at 370), the normal jump's
      (12/2) 220 (misses at 270). Elsewhere
      (a jump, a super jump, the ground) the call goes straight to jump_atck_ck.
    - Level specials and hypers. Every one of his air specials and hypers (Coffin
      Dance, Royal Judgement, Cobra Blow, Mummy Drop, Pharaoh Magic, Pharaoh
      Cobra Throw, Coffin Fall) starts by zeroing his speed and setting the same
      -0.804 gravity, a slow sink and nothing more, which step 5 took for vertical
      motion. pl04_tbl[8] (+0x37E0, pl04_sp_atck +0x1A94, their every frame) points
      at `flight.anakaris_sp`: it calls pl04_sp_atck in his copy, then in our
      flight, still in a special (0x15) or hyper (0x1D), zeroes vertical speed and
      gravity, so he stays level and flight goes on. A throw (Mummy Drop's catch,
      action 0x1C) is left alone and ends flight as before.
    - His flying look: his jump's leg loop. Flight shows group 1, 10 (the fall),
      which for him is one still picture (138, held). His jump (group 1, 0: 27
      frames, then that still picture) pumps his legs short, long, short twice,
      before and after a flip; frames 17 to 26 (pictures 128 to 138, 3 game frames
      each) start and end on the same short pose. pl04_tbl[0] (+0x37C0) is
      pl04_main (+0x068E), empty and run every frame; it points at
      `flight.anakaris_main` instead: in our flight (action 0x18, not taking off:
      gravity 0), when his animation is group 1, 10, or group 1, 0 at the end of
      its last frame (26, a CG_END record that loops to itself, which group 1, 9
      and 10 point at too), it calls pl_char_set2(him, 1, 0, 17), so frames 17 to
      26 loop. The takeoff's jump plays on into it at its own speed. His byte in
      flight.rules has RULE_KEEP_JUMP (step 3), so the flight's movement animations (a change of
      direction, a turn) leave the loop where it is; only a flight start (after an
      attack) sets the fall, and with it frame 17. From frame 17
      on, the loop runs at half speed: every other frame (flight's time left,
      +0x568, is odd) it adds 1 to cg_ctr (+0x142, the frames left on the picture,
      which pl_char_move counts down by 1 a frame) while that is at most 3 (each of
      these frames' own hold), so each picture shows 6 game frames, not 3: the
      loop takes 60, not 30. Frame 26 ends the same way: the restart comes on an
      even frame with cg_ctr at 1, the frame its own hold would end.
MARK is 0x5A: Storm sets 1, Magneto 0xFF, Mega Man and Roll 1 (Beat Plane).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import NAMES, Asm, slug  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402

FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
import game_files  # noqa: E402
import start_commands  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)

MARK = 0x5A
BUF = 0x560                    # reader state in the character struct
FLYERS = (0x0F, 0x2A, 0x2C, 0x2E, 0x33, 0x34)   # Doom, Storm, Magneto, War Machine, Iron Man, Sentinel
OWN_FLAG = (0x25, 0x26)        # Dhalsim, M. Bison
ABYSS = (0x18, 0x19, 0x1A)
IDS = [i for i in range(0x3B) if i not in OWN_FLAG + ABYSS]
NEW_IDS = [i for i in IDS if i not in FLYERS]    # `flight`: the characters who can't fly
BY_SLUG = {slug(i): i for i in IDS}
# The flyers' own flight timers (their flight starts and frame routines, S_PLxxA.BIN):
# the character-struct offset, +1 for a long (Storm's). Piece flight.native, a u16 a
# character id (0: not a flyer).
NATIVE = {0x0F: 0x2AE, 0x2A: 0x2B4 + 1, 0x2C: 0x2AA, 0x2E: 0x2A8, 0x33: 0x2A8, 0x34: 0x2A4}
HOLD = 0x7FFF                  # their timer while in ours: never runs out
HOVER = 1                      # group 26 index 1: the hover the action 0x18 start sets
# Their own flight, the defaults of their settings: flight time (their flight starts)
# and takeoff (kind, length; tools/flight_takeoff.py: only Sentinel's takes a press).
OWN_TIME = {0x0F: 480, 0x2E: 480, 0x33: 480, 0x2C: 600, 0x2A: 900, 0x34: 900}
OWN_TAKEOFF = {0x33: ('hold', 10), 0x2E: ('hold', 13), 0x0F: ('hold', 14), 0x34: ('cancel', 16),
               0x2C: ('hold', 24), 0x2A: ('hold', 36)}

READER = 0x8C054E58            # command reader (r4 char, r5 record, r6 state) -> r0
CONSUME = 0x8C055C3A           # after a match (r4 char, r5 state)
SET_ACTION = 0x8C0532A8        # (r4 char, r5 action)
MEMSET = 0x8C129728            # (r4 dest, r5 byte, r6 count)
CMDS, CMDS_LEN = 0x364, 104    # command-input states the game itself clears
ANIM = 0x8C034E8C              # animation setter (r4 char, r5 group, r6 index)
FALL = 10                      # group 1 index 10: neutral falling loop (the fall action's)
FLIGHT_INIT = 0x8C0536C4       # original action 0x18 start
FLY_END = 0x8C05AC74           # flight end: +0x201 = 0, velocity 0, into the fall
INIT_ENTRY = 0x8C14EADC        # action-start table, entry 0x18
ANIM_LIT = 0x8C05AD6C          # flight tick's animation-setter literal
GATE = 0x8C053D00              # gate: flag test, then +0x411 test, then the chain call
GATE_ON = 0x8C053D10           # the chain call (Magic ROM hooks here; left alone)
GATE_EXIT = 0x8C053D1C         # the gate's rts
TICK_LIT = 0x8C0497D0          # action 0x18 trampoline's literal: the flight tick
FLIGHT_TICK = 0x8C05AB54
ANIM_ADV = 0x8C034DEE          # animation advance (r4 char)
LAND_LIT = 0x8C047918          # frame routine: literal of its call after the action tick
LAND_ORIG = 0x8C0506F8         # what that call runs (r4 char)
GROUNDING = (0x15, 0x1C, 0x1D) # special, throw, hyper: these end flight once they move vertically
NORMAL = 0x14                  # a normal that moves vertically ends it too (a dive or drill kick)
TIMER = 0x568                  # flight time left (word; no code on the disc refers to it)
DURATION = 600                 # frames: Magneto's (S_PL2CA.BIN 0x171E; Storm and Sentinel 900)
RISE, SLOW = 6.4285712242126465, -0.5357142686843872   # Sentinel's (S_PL34A.BIN 0x1F4C)
END, EARLY = -2.4, 1.9         # rise speed after frame 17 / from frame 9 on
TAKEOFF_FRAMES = 16            # Sentinel's takeoff: 16 frames after its first
# Takeoff kinds (tools/flight_takeoff.py): Sentinel's (a press from about halfway
# ends it), one no press cuts short, none at all.
KINDS = {'cancel': "Sentinel's: a button ends it from about halfway",
         'hold': 'no button ends it', 'instant': 'none: flying at once'}
# Flight speed: the flight tick (0x8C05AC22) gave 800 to Sentinel (0x34) and 600 to
# every other flyer, the distance moved a frame (0x8C05B278). It reads a u16 per
# character id from the piece flight.speed instead (tools/flight_speed.py).
SPEED_AT = 0x8C05AC22
SPEED_OLD = bytes.fromhex('0c 60 34 88 02 8b 15 95 01 a0 09 00 13 95')
SPEED, SENTINEL_SPEED, SENTINEL = 600, 800, 0x34


def own_time(i):
    return OWN_TIME.get(i, DURATION)


def own_takeoff(i):
    return OWN_TAKEOFF.get(i, ('cancel', TAKEOFF_FRAMES))


def own_speed(i):
    return SENTINEL_SPEED if i == SENTINEL else SPEED

# Where each piece was first placed and play-tested (the build keeps them there
# when that space is free; tools/caves.py). Unused library code.
CODE1 = (0x8C11FBA0, 0x8C11FC0E)   # gate
CODE2 = (0x8C11F600, 0x8C11F658)   # init, anim
CODE3 = (0x8C11D320, 0x8C11D378)   # gate, part 2
CODE4 = (0x8C11D470, 0x8C11D4AA)   # takeoff start
CODE5 = (0x8C125A60, 0x8C125AC8)   # takeoff tick
CODE6 = (0x8C11FAF0, 0x8C11FB64)   # flight timer, vertical-motion check (never ran in a tripwire play test)
CODE7 = (0x8C11F7B0, 0x8C11F7CA)   # flight start: set the timer (never ran in a tripwire play test)
ANA = 0x04                         # Anakaris (step 8)
RULE_KEEP_JUMP = 1                 # flight.rules bits: keep the jump (group 1, 0) through flight's animations
RULE_NORMALS_END = 2               # a normal that sets vertical speed or gravity ends flight (step 5)
KEEP_JUMP = {ANA}                  # the characters with each bit set
NORMALS_END = {ANA}
ANA_FILES = [f'S_PL04{s}.BIN' for s in 'ABCDEF']   # his code, one copy per slot
ANA_SLOT0, ANA_SLOT = 0x0CE30000, 0x8000
ANA_ATCK_CK = 0x0AD0               # jump_atck_ck
ANA_SET_ENTRY = 0x3834             # pl04_atck_set's table, entry 1 (attack type 1)
FAR_CK = 0x8C05145E                # pl_far_ck(pl, range in fr4): 1 if the opponent is more than range away sideways
ANA_NEAR = 112 * 1.6666666         # DOT_X(112), 186.67: Dhalsim's close range for his jump kicks (s_pl25.c near_range)
ANA_SP = 0x1A94                    # pl04_sp_atck: his specials' and hypers' every frame
ANA_SP_ENTRY = 0x37E0              # pl04_tbl[8], which points at it
ANA_MAIN, ANA_MAIN_ENTRY = 0x068E, 0x37C0   # pl04_main (empty: rts) and pl04_tbl[0], every frame
ANA_LOOP = 17                      # his jump (group 1, 0) from this frame on: legs short, long, short
ANA_LAST = 26                      # its last frame (CG_END, looping to itself: the held picture)
ANA_HOLD = 3                       # each of frames 17 to 26 holds 3 game frames; in flight twice that
CHAR_DATA = 0x14                   # an animation frame record
CG_CTR = 0x142                     # frames left on the animation's current frame
CHAR_SET2 = 0x8C034F54             # pl_char_set2(char, group, number, frame)
ANA_GRAV_LIT = 0x1114              # -DOT_Y(0.375), loaded by mova in the two routines below
ANA_GRAV_SITES = (0x1098, 0x10CE)  # jump_punch_move, jump_kick_nml: after their mova
ANA_GRAV_OLD = bytes.fromhex('08f26ce027fe')   # fmov @r0,fr2 / mov #108,r0 / fmov fr2,@(r0,r14)
ANA_GRAV_NEW = struct.pack('<3H', 0x6002, 0x400B, 0x64E3)   # mov.l @r0,r0 / jsr @r0 / mov r14,r4
ANA_GRAV = 0xBF4DB6DB              # -0.8035714
DATA = (0x8C11EA20, 0x8C11EA72)    # table (one byte per id), command record
TABLE = DATA[0]
RECORD = (DATA[0] + 0x3B + 3) & ~3
# Storm's flight command (S_PL2AA.BIN 0x2774): 3 steps down, down-back, back,
# then LK+HK (0x0060) all pressed (flag 0x8000).
REC_BYTES = bytes.fromhex('03 00 00 80 03 00 00 00 00 10 00 14 00 04 60 00')


def takeoff_record(kind='cancel', frames=TAKEOFF_FRAMES):
    """A character's takeoff record (piece flight.takeoff, 16 bytes a character id):
    rise speed, slowdown, END, EARLY (floats). Sentinel's numbers scaled by
    k = 16 / frames (speeds by k, the slowdown by k*k) reach the same height in
    `frames`; 'hold' puts EARLY at END, so no press ends the takeoff; 'instant'
    is all zeros (no takeoff: the start sees a zero slowdown)."""
    if kind == 'instant':
        return bytes(16)
    k = TAKEOFF_FRAMES / frames
    early = END * k if kind == 'hold' else EARLY * k
    return struct.pack('<4f', RISE * k, SLOW * k * k, END * k, early)


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))


def native(a, ch=4):
    """r0 = the character's u16 in flight.native (0: not a flyer). Uses r1."""
    a.w(0x8401 | ch << 4)     # mov.b @(1,Rch),r0     character id
    a.w(0x600C)               # extu.b r0,r0
    a.w(0x300C)               # add r0,r0
    a.movl(1, 'NAT')          # mov.l NAT,r1
    a.w(0x001D)               # mov.w @(r0,r1),r0


def hold(a, label):
    """Their own timer (r0 = flight.native entry, not 0) = HOLD. Uses r0, r2."""
    a.movw(2, 'KHOLD')        # mov.w HOLD,r2
    a.w(0xC801)               # tst #1,r0             odd: a long
    a.bt(label + 'w')
    a.w(0x70FF)               # add #-1,r0
    a.w(0x0426)               # mov.l r2,@(r0,r4)
    bra(a, label)
    a.w(0x0009)               #  nop
    a.label(label + 'w')
    a.w(0x0425)               # mov.w r2,@(r0,r4)
    a.label(label)


def code_gate():
    """Part 1: the gate's +0x411 test, the table, the command reader."""
    a = Asm(CODE1[0])
    # entered from the gate after its flag test (r14 = character, r14 pushed)
    a.movw(0, 'K411')         # mov.w 0x411,r0
    a.w(0x01EC)               # mov.b @(r0,r14),r1
    a.w(0x2118)               # tst r1,r1
    a.bf('exit')              # the gate's own test
    a.w(0x84E1)               # mov.b @(1,r14),r0     character id
    a.movl(1, 'TABLE')        # mov.l TABLE,r1
    a.w(0x600C)               # extu.b r0,r0
    a.w(0x001C)               # mov.b @(r0,r1),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0       picked characters hold MARK;
    a.bf('chain')             #                       the rest keep the disc's bytes
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x01EC)               # mov.b @(r0,r14),r1    flying flag
    a.w(0x2118)               # tst r1,r1
    a.bt('read')
    a.w(0xE200 | MARK)        # mov #MARK,r2
    a.w(0x3120)               # cmp/eq r2,r1
    a.bf('chain')             # another flight's flag: leave it alone
    a.label('read')
    a.w(0x4F22)               # sts.l pr,@-r15
    a.movl(0, 'CMDSUB')       # mov.l CMDSUB,r0
    a.w(0x400B)               # jsr @r0               r5 = its command record
    a.w(0x0009)               #  nop
    a.movw(6, 'KBUF')         # mov.w BUF,r6
    a.w(0x36EC)               # add r14,r6
    a.movl(0, 'READER')       # mov.l READER,r0
    a.w(0x400B)               # jsr @r0
    a.w(0x64E3)               #  mov r14,r4
    a.w(0x600C)               # extu.b r0,r0
    a.w(0x2008)               # tst r0,r0
    a.bt('nomatch')
    a.movl(0, 'PART2')        # mov.l PART2,r0
    a.w(0x402B)               # jmp @r0               matched: part 2 (pr still pushed)
    a.w(0x0009)               #  nop
    a.label('nomatch')
    a.w(0x4F26)               # lds.l @r15+,pr
    a.label('chain')
    a.movl(0, 'GATE_ON')      # mov.l 0x8C053D10,r0
    a.w(0x402B)               # jmp @r0               on to the chain call
    a.w(0x0009)               #  nop
    a.label('exit')
    a.w(0x000B)               # rts
    a.w(0x6EF6)               #  mov.l @r15+,r14
    a.word('K411', 0x0411)
    a.word('K201', 0x0201)
    a.word('KBUF', BUF)
    a.long('TABLE', Sym('flight.data'))
    a.long('CMDSUB', Sym('flight.cmd'))
    a.long('READER', READER)
    a.long('PART2', Sym('flight.gate2'))
    a.long('GATE_ON', GATE_ON)
    out = a.build()
    return out, a.labels, a.relocs


def code_cmd():
    """r14 = character -> r5 = their flight command record: the start command their
    byte in flight.command picks (tools/start_commands.py), or Flight's own (0).
    Uses r0, r1, r2. Speed-Up reads CMDTAB to know a character's flight command."""
    a = Asm(0x8C000000)       # placed by the build
    a.w(0x84E1)               # mov.b @(1,r14),r0     character id
    a.w(0x600C)               # extu.b r0,r0
    a.movl(1, 'CMDTAB')       # mov.l CMDTAB,r1
    a.w(0x001C)               # mov.b @(r0,r1),r0     their start command setting
    a.w(0x2008)               # tst r0,r0
    a.bt('own')
    a.w(0x6203)               # mov r0,r2
    start_commands.record_of(a, 'RECS')
    a.w(0x000B)               # rts
    a.w(0x0009)               #  nop
    a.label('own')
    a.movl(5, 'RECORD')       # mov.l RECORD,r5      quarter circle back + LK+HK
    a.w(0x000B)               # rts
    a.w(0x0009)               #  nop
    a.long('CMDTAB', Sym('flight.command'))
    a.long('RECS', Sym(start_commands.PIECE))
    a.long('RECORD', Sym('flight.data:record'))
    out = a.build()
    return out, a.labels, a.relocs


def code_gate2():
    """Part 2: start or end flight (r14 = character; r14 and pr pushed)."""
    a = Asm(CODE3[0])
    a.movw(5, 'KBUF')         # mov.w BUF,r5
    a.w(0x35EC)               # add r14,r5
    a.movl(0, 'CONSUME')      # mov.l CONSUME,r0
    a.w(0x400B)               # jsr @r0               the input is used up
    a.w(0x64E3)               #  mov r14,r4
    a.movw(4, 'KCMDS')        # mov.w 0x364,r4
    a.w(0x34EC)               # add r14,r4
    a.w(0xE500)               # mov #0,r5
    a.movl(0, 'MEMSET')       # mov.l MEMSET,r0
    a.w(0x400B)               # jsr @r0               other command inputs: start over
    a.w(0xE600 | CMDS_LEN)    #  mov #104,r6
    a.movw(0, 'K348')         # mov.w 0x348,r0
    a.w(0xE100)               # mov #0,r1
    a.w(0x0E15)               # mov.w r1,@(r0,r14)    this frame's new presses: none,
    a.w(0x7006)               # add #6,r0             so the kicks that finished the
    a.w(0x0E15)               # mov.w r1,@(r0,r14)    command don't start an air normal
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x02EC)               # mov.b @(r0,r14),r2    flying flag (0 or MARK)
    a.w(0x2228)               # tst r2,r2
    a.movl(3, 'FLYEND')       # mov.l unfly:restore,r3  flying: end flight now,
    a.bf('go')                #                       cancelling any attack
    a.w(0xE100 | MARK)        # mov #MARK,r1
    a.w(0x0E14)               # mov.b r1,@(r0,r14)
    a.movl(3, 'START')        # mov.l unfly,r3        allotment, timer, takeoff, flight
    a.w(0xE518)               # mov #24,r5
    a.label('go')
    a.w(0x64E3)               # mov r14,r4
    a.w(0x4F26)               # lds.l @r15+,pr
    a.w(0x432B)               # jmp @r3               tail call; the chain is
    a.w(0x6EF6)               #  mov.l @r15+,r14      skipped this frame
    a.word('K201', 0x0201)
    a.word('KBUF', BUF)
    a.word('KCMDS', CMDS)
    a.word('K348', 0x0348)
    a.long('CONSUME', CONSUME)
    a.long('MEMSET', MEMSET)
    a.long('START', Sym('flight.unfly'))           # save, then stamp
    a.long('FLYEND', Sym('flight.unfly:restore'))  # restore, then the flight end
    out = a.build()
    return out, a.labels, a.relocs


def flt(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def mova(a, l):
    def fn(pc, L):
        d = L[l] - ((pc & ~3) + 4)
        assert d % 4 == 0 and 0 <= d // 4 < 256, (l, d)
        return 0xC700 | d // 4
    a.f(fn)


def code_start():
    """Flight start (from gate part 2: r4 = character): flight, then takeoff."""
    a = Asm(CODE4[0])
    a.w(0x4F22)               # sts.l pr,@-r15
    a.movl(0, 'SETACT')       # mov.l SET_ACTION,r0
    a.w(0x2F46)               # mov.l r4,@-r15
    a.w(0x400B)               # jsr @r0               action 0x18: flight (init)
    a.w(0xE518)               #  mov #24,r5
    a.w(0x64F2)               # mov.l @r15,r4
    a.w(0x8441)               # mov.b @(1,r4),r0      character id
    a.w(0x600C)               # extu.b r0,r0
    a.w(0x4008)               # shll2 r0
    a.w(0x4008)               # shll2 r0              16 bytes a character
    a.movl(1, 'REC')          # mov.l REC,r1
    a.w(0x310C)               # add r0,r1             its takeoff record
    a.w(0x2F16)               # mov.l r1,@-r15
    a.w(0x5011)               # mov.l @(4,r1),r0      slowdown
    a.w(0x2008)               # tst r0,r0
    a.bt('noanim')            # 0: no takeoff (flying at once, init's falling loop)
    native(a)                 # r0 = flyer? (uses r1)
    a.w(0x2008)               # tst r0,r0
    a.w(0xE501)               # mov #1,r5             the jump animation (group 1
    a.bt('jmp')               #                        index 0) for the takeoff,
    a.w(0xE51A)               # mov #26,r5            a flyer's own (group 26 index 0)
    a.label('jmp')
    a.movl(0, 'ANIM')         # mov.l ANIM,r0
    a.w(0x400B)               # jsr @r0
    a.w(0xE600)               #  mov #0,r6
    a.label('noanim')
    a.w(0x61F6)               # mov.l @r15+,r1
    a.w(0x64F6)               # mov.l @r15+,r4
    a.w(0x4F26)               # lds.l @r15+,pr
    a.w(0xF219)               # fmov @r1+,fr2
    a.w(0xF318)               # fmov @r1,fr3
    a.w(0xE060)               # mov #96,r0
    a.w(0xF427)               # fmov fr2,@(r0,r4)     +0x60 = rise speed
    a.w(0xE06C)               # mov #108,r0
    a.w(0x000B)               # rts
    a.w(0xF437)               #  fmov fr3,@(r0,r4)    +0x6C = slowdown: taking off
    a.long('SETACT', SET_ACTION)
    a.long('ANIM', ANIM)
    a.long('REC', Sym('flight.takeoff'))
    a.long('NAT', Sym('flight.native'))
    out = a.build()
    return out, a.labels, a.relocs


def code_tick():
    """Action 0x18 tick (r4 = character): takeoff, else the flight tick."""
    a = Asm(CODE5[0])
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('orig')
    a.w(0xE06C)               # mov #108,r0
    a.w(0xF346)               # fmov @(r0,r4),fr3     slowdown
    a.w(0xF28D)               # fldi0 fr2
    a.w(0xF324)               # fcmp/eq fr2,fr3
    a.bt('orig')              #                       0: flying, not taking off
    a.w(0xE060)               # mov #96,r0
    a.w(0xF146)               # fmov @(r0,r4),fr1     rise speed
    a.w(0xE038)               # mov #56,r0
    a.w(0xF246)               # fmov @(r0,r4),fr2
    a.w(0xF210)               # fadd fr1,fr2
    a.w(0xF427)               # fmov fr2,@(r0,r4)     height += rise speed
    a.w(0xF130)               # fadd fr3,fr1          rise speed += slowdown
    a.w(0xE060)               # mov #96,r0
    a.w(0xF417)               # fmov fr1,@(r0,r4)
    a.w(0x8441)               # mov.b @(1,r4),r0      character id
    a.w(0x600C)               # extu.b r0,r0
    a.w(0x4008)               # shll2 r0
    a.w(0x4008)               # shll2 r0
    a.movl(1, 'REC8')         # mov.l REC+8,r1
    a.w(0x301C)               # add r1,r0             its END, then EARLY
    a.w(0xF209)               # fmov @r0+,fr2
    a.w(0xF215)               # fcmp/gt fr1,fr2       END > rise speed: done
    a.bt('finish')
    a.w(0xF208)               # fmov @r0,fr2
    a.w(0xF215)               # fcmp/gt fr1,fr2       EARLY > rise speed: from
    a.bf('anim')              #                       frame 9 a new press ends it
    a.movw(0, 'K34E')         # mov.w 0x34E,r0
    a.w(0x004D)               # mov.w @(r0,r4),r0
    a.w(0x2008)               # tst r0,r0
    a.bt('anim')
    a.label('finish')
    a.w(0xF28D)               # fldi0 fr2
    a.w(0xE060)               # mov #96,r0
    a.w(0xF427)               # fmov fr2,@(r0,r4)     rise speed = 0
    a.w(0xE06C)               # mov #108,r0
    a.w(0xF427)               # fmov fr2,@(r0,r4)     slowdown = 0: flying
    native(a)                 # r0 = flyer? (uses r1)
    a.w(0x2008)               # tst r0,r0
    a.bt('orig')
    a.w(0x4F22)               # sts.l pr,@-r15
    a.w(0x2F46)               # mov.l r4,@-r15
    a.w(0xE51A)               # mov #26,r5
    a.movl(0, 'ANIM')         # mov.l ANIM,r0
    a.w(0x400B)               # jsr @r0               a flyer's hover, as at the end
    a.w(0xE600 | HOVER)       #  mov #HOVER,r6         of their own takeoff
    a.w(0x64F6)               # mov.l @r15+,r4
    a.w(0x4F26)               # lds.l @r15+,pr
    a.label('orig')
    a.movl(0, 'TICK')         # mov.l FLIGHT_TICK,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    a.label('anim')
    a.movl(0, 'ADV')          # mov.l ANIM_ADV,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    a.word('K201', 0x0201)
    a.word('K34E', 0x034E)
    a.long('TICK', FLIGHT_TICK)
    a.long('ADV', ANIM_ADV)
    a.long('REC8', Sym('flight.takeoff', 8))
    a.long('ANIM', ANIM)
    a.long('NAT', Sym('flight.native'))
    out = a.build()
    return out, a.labels, a.relocs


def bfs(a, l):
    a.f(lambda pc, L: 0x8F00 | a._d8(L[l] - pc - 4))


def code_stamp():
    """Flight start (from gate part 2: r4 = character): set the timer (and hold a
    flyer's own), then `start`."""
    a = Asm(CODE7[0])
    a.w(0x8441)               # mov.b @(1,r4),r0      character id
    a.w(0x600C)               # extu.b r0,r0
    a.w(0x300C)               # add r0,r0
    a.movl(1, 'TIME')         # mov.l TIME,r1
    a.w(0x021D)               # mov.w @(r0,r1),r2     the character's flight time
    a.movl(1, 'NAT')          # mov.l NAT,r1
    a.w(0x011D)               # mov.w @(r0,r1),r1     flyer?
    a.movw(0, 'KT')           # mov.w TIMER,r0
    a.w(0x0425)               # mov.w r2,@(r0,r4)     flight time left
    a.w(0x2118)               # tst r1,r1
    a.bt('go')
    a.w(0x6013)               # mov r1,r0
    hold(a, 'go')             # a flyer's own timer: never runs out in ours
    a.movl(0, 'START')        # mov.l start,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    a.word('KT', TIMER)
    a.word('KHOLD', HOLD)
    a.long('START', Sym('flight.start'))
    a.long('TIME', Sym('flight.time'))
    a.long('NAT', Sym('flight.native'))
    out = a.build()
    return out, a.labels, a.relocs


def code_land():
    """Every frame after the action tick (r4 = character): the flight timer, as
    Magneto's; then a special, throw or hyper in our flight that has set a vertical
    speed or gravity ends the flight."""
    a = Asm(CODE6[0])
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('orig')              #                       not in our flight
    native(a)                 # r0 = flyer? (uses r1)
    a.w(0x6703)               # mov r0,r7
    a.w(0x2008)               # tst r0,r0
    a.bt('act')
    hold(a, 'act')            # a flyer's own timer: never runs out in ours
    a.movw(0, 'K1D0')         # mov.w 0x1D0,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0     action
    for act in GROUNDING[:-1]:
        a.w(0x8800 | act)     # cmp/eq #act,r0
        a.bt('g')
    a.w(0x8800 | GROUNDING[-1])
    a.label('g')
    a.w(0x0329)               # movt r3               1: special, throw or hyper
    a.w(0x8445)               # mov.b @(5,r4),r0
    a.w(0x2008)               # tst r0,r0             not in normal control:
    a.bf('moves')             #                       the timer holds (Magneto's does)
    a.movw(0, 'KT')           # mov.w TIMER,r0
    a.w(0x014D)               # mov.w @(r0,r4),r1
    a.w(0x4110)               # dt r1
    bfs(a, 'moves')           # bf/s moves
    a.w(0x0415)               #  mov.w r1,@(r0,r4)    time left - 1
    a.w(0x2338)               # tst r3,r3             out of time in a special, throw
    bfs(a, 'moves')           # bf/s moves            or hyper: 1 frame more, until
    a.w(0x0435)               #  mov.w r3,@(r0,r4)    it ends (Magneto's waits too)
    a.w(0x4F22)               # sts.l pr,@-r15
    a.w(0x2F46)               # mov.l r4,@-r15
    a.movl(0, 'FLYEND')       # mov.l unfly:restore,r0
    a.w(0x400B)               # jsr @r0               out of time: flight end, straight
    a.w(0x0009)               #  nop                  into the fall (as Magneto's)
    a.w(0x64F6)               # mov.l @r15+,r4
    bra(a, 'orig')
    a.w(0x4F26)               #  lds.l @r15+,pr
    a.label('moves')
    a.w(0x2338)               # tst r3,r3
    a.bf('vert')              #                       a special, throw or hyper
    a.movw(0, 'K1D0')         # mov.w 0x1D0,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0     action
    a.w(0x8800 | NORMAL)      # cmp/eq #0x14,r0
    a.bf('orig')              #                       not a normal either
    a.w(0x8441)               # mov.b @(1,r4),r0      a normal: character id
    a.w(0x600C)               # extu.b r0,r0
    a.movl(1, 'RULES')        # mov.l flight.rules,r1
    a.w(0x001C)               # mov.b @(r0,r1),r0
    a.w(0xC800 | RULE_NORMALS_END)  # tst #RULE_NORMALS_END,r0
    a.bt('orig')              #                       switched off: normals keep flying
    a.label('vert')
    a.w(0x2778)               # tst r7,r7
    a.bf('orig')              #                       a flyer: their own moves handle flight
    a.w(0xE060)               # mov #96,r0
    a.w(0x014E)               # mov.l @(r0,r4),r1     vertical speed (float bits)
    a.w(0xE06C)               # mov #108,r0
    a.w(0x024E)               # mov.l @(r0,r4),r2     vertical acceleration
    a.w(0x212B)               # or r2,r1
    a.w(0x4100)               # shll r1               drop the sign (-0.0 is 0)
    a.w(0x2118)               # tst r1,r1
    a.bt('orig')              #                       no vertical motion: keep flying
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0xE100)               # mov #0,r1
    a.w(0x0414)               # mov.b r1,@(r0,r4)     flight off: the move falls and lands as usual
    a.label('orig')
    a.movl(0, 'ORIG')         # mov.l LAND_ORIG,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    a.word('K201', 0x0201)
    a.word('K1D0', 0x01D0)
    a.word('KT', TIMER)
    a.word('KHOLD', HOLD)
    a.long('ORIG', LAND_ORIG)
    a.long('FLYEND', Sym('flight.unfly:restore'))  # restore, then the flight end
    a.long('NAT', Sym('flight.native'))
    a.long('RULES', Sym('flight.rules'))
    out = a.build()
    return out, a.labels, a.relocs


def code_init():
    a = Asm(CODE2[0])
    # init: action 0x18 start (r4 = character)
    a.label('init')
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('orig')
    a.movw(0, 'K1F9')         # mov.w 0x1F9,r0
    a.w(0xE102)               # mov #2,r1
    a.w(0x0414)               # mov.b r1,@(r0,r4)     +0x1F9 = 2
    a.w(0xE100)               # mov #0,r1
    a.w(0x7003)               # add #3,r0
    a.w(0x0414)               # mov.b r1,@(r0,r4)     +0x1FC = 0: not a super jump
    a.w(0x70D8)               # add #-40,r0           (flying screen needs one)
    a.w(0x0415)               # mov.w r1,@(r0,r4)     +0x1D4, +0x1D5 = 0
    a.w(0x70FF)               # add #-1,r0
    a.w(0x0414)               # mov.b r1,@(r0,r4)     +0x1D3 = 0
    a.w(0x7003)               # add #3,r0
    a.w(0xE2FF)               # mov #-1,r2
    a.w(0x0424)               # mov.b r2,@(r0,r4)     +0x1D6 = 0xFF: air attacks
    a.w(0x6243)               # mov r4,r2
    a.w(0x725C)               # add #92,r2
    a.w(0x1210)               # mov.l r1,@(0,r2)      +0x5C, +0x60, +0x68, +0x6C = 0.0
    a.w(0x1211)               # mov.l r1,@(4,r2)
    a.w(0x1213)               # mov.l r1,@(12,r2)
    a.w(0x1214)               # mov.l r1,@(16,r2)
    native(a)                 # r0 = flyer? (uses r1)
    a.w(0x2008)               # tst r0,r0
    a.bt('jump')
    a.w(0xE51A)               # mov #26,r5            a flyer's own hover, as the
    bra(a, 'set')             #                       original start sets
    a.w(0xE600 | HOVER)       #  mov #HOVER,r6
    a.label('orig')
    a.movl(0, 'INIT')         # mov.l 0x8C0536C4,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    # anim: the flight tick's movement animation calls (r5 = 26, r6 = index)
    a.label('anim')
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('set')
    native(a)                 # r0 = flyer? (uses r1)
    a.w(0x2008)               # tst r0,r0
    a.bf('set')               #                       a flyer: their own (group 26)
    a.w(0x8441)               # mov.b @(1,r4),r0      character id
    a.w(0x600C)               # extu.b r0,r0
    a.movl(1, 'RULES')        # mov.l flight.rules,r1
    a.w(0x001C)               # mov.b @(r0,r1),r0
    a.w(0xC800 | RULE_KEEP_JUMP)  # tst #RULE_KEEP_JUMP,r0
    a.bt('jump')              #                       not one who keeps the jump
    a.movw(0, 'K158')         # mov.w 0x158,r0
    a.w(0x004D)               # mov.w @(r0,r4),r0     char_no: group << 8 | number
    a.movw(1, 'KJUMP')        # mov.w 0x0100,r1
    a.w(0x3010)               # cmp/eq r1,r0          already in the jump (his leg loop):
    a.bf('jump')
    a.w(0x000B)               # rts                   left as it is, through any turn
    a.w(0x0009)               #  nop
    a.label('jump')
    a.w(0xE501)               # mov #1,r5             group 1 index FALL: the
    a.w(0xE600 | FALL)        # mov #FALL,r6          neutral falling loop
    a.label('set')
    a.movl(0, 'ANIM')         # mov.l 0x8C034E8C,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    a.word('K201', 0x0201)
    a.word('K1F9', 0x01F9)
    a.word('K158', 0x0158)
    a.word('KJUMP', 1 << 8 | 0)
    a.long('INIT', FLIGHT_INIT)
    a.long('ANIM', ANIM)
    a.long('NAT', Sym('flight.native'))
    a.long('RULES', Sym('flight.rules'))
    out = a.build()
    return out, a.labels, a.relocs


def code_unfly():
    """The jump's air-normal allotment across our flight (unfly_refill's mark, +0x1D8).
    save (gate part 2's start path, r4 = character), then `stamp`: a flight begun in a
    normal jump (+0x1D8 & 0x1D8: the mark 0x11, or a saved 0x80 | allotment) keeps the
    jump's allotment, +0x1D8 = 0x80 | +0x1D6 (a normal jump's is within 0x11, so bit 7 is
    free); one with bit 7 already set (an air recovery's 0xFF) keeps the plain mark 0x11.
    restore (gate part 2's end path and the flight timer, r4 = character), then the
    flight end: with a saved allotment (+0x1D8 negative), +0x1D6 = it and +0x1D8 = 0x11,
    so leaving the flight gives back what the jump had left, not init's 0xFF.
    Uses r0-r2."""
    a = Asm(0x8C000000)       # placed by the build (4-aligned)
    a.label('save')
    a.movw(0, 'K1D8')         # mov.w 0x1D8,r0
    a.w(0x014C)               # mov.b @(r0,r4),r1     +0x1D8
    a.w(0x2108)               # tst r0,r1             the normal-jump mark?
    a.bt('stamp')             #                       ground or super jump: nothing to keep
    a.w(0x70FE)               # add #-2,r0
    a.w(0x014C)               # mov.b @(r0,r4),r1     +0x1D6, the jump's allotment
    a.w(0x7002)               # add #2,r0
    a.w(0x4111)               # cmp/pz r1
    a.w(0xE211)               # mov #0x11,r2          bit 7 set: the plain mark
    a.bf('keep')
    a.w(0xE280)               # mov #-128,r2
    a.w(0x221B)               # or r1,r2              0x80 | allotment
    a.label('keep')
    a.w(0x0424)               # mov.b r2,@(r0,r4)     +0x1D8
    a.label('stamp')
    a.movl(0, 'STAMP')        # mov.l stamp,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    a.label('restore')
    a.movw(0, 'K1D8')         # mov.w 0x1D8,r0
    a.w(0x014C)               # mov.b @(r0,r4),r1     +0x1D8
    a.w(0x4111)               # cmp/pz r1
    a.bt('end')               #                       nothing saved
    a.w(0xE27F)               # mov #0x7F,r2
    a.w(0x2219)               # and r1,r2             the saved allotment
    a.w(0x70FE)               # add #-2,r0
    a.w(0x0424)               # mov.b r2,@(r0,r4)     +0x1D6 = it
    a.w(0x7002)               # add #2,r0
    a.w(0xE211)               # mov #0x11,r2
    a.w(0x0424)               # mov.b r2,@(r0,r4)     +0x1D8 = 0x11: still a normal jump
    a.label('end')
    a.movl(0, 'FLYEND')       # mov.l FLY_END,r0
    a.w(0x402B)               # jmp @r0
    a.w(0x0009)               #  nop
    a.word('K1D8', 0x01D8)
    a.long('STAMP', Sym('flight.stamp'))
    a.long('FLYEND', FLY_END)
    out = a.build()
    return out, a.labels, a.relocs


def il_init_first():
    """flight.init's piece starts at its 'init' label (the action-start entry points there)."""
    return code_init()[1]['init'] == CODE2[0]


def disc():
    return game_files.read('1ST_READ.BIN')


def hx(b):
    return ' '.join(f'{x:02x}' for x in b)


CORE = ROOT / 'patches' / 'flight.patch'
CHARDIR = ROOT / 'patches' / 'flight'
FEATURES = ROOT / 'patches' / 'features.txt'
MARK_BEGIN, MARK_END = '# >>> flight: written by tools/flight.py', '# <<< flight'

HEADER = """# Flight core. Generated by tools/flight.py; edit that, not this file.
#
# Shared code only: on its own it changes nothing. Each flight character is a
# separate patch in patches/flight/ (feature flight.<character>) that needs this
# one; it sets the character's byte in the flight table (piece flight.data) to 0x5A.
# See tools/flight.py for how it works."""


def code_ana_grav():
    """Anakaris's air normals (r4 = r14 = him; called in place of storing the
    gravity, which they do only when it is 0): set it unless in our flight."""
    a = Asm(0x8C000000)
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bt('out')               #                       our flight: no gravity, he stays level
    a.movl(1, 'GRAV')         # mov.l GRAV,r1
    a.w(0xE06C)               # mov #108,r0
    a.w(0x0416)               # mov.l r1,@(r0,r4)     gravity -0.804, as his code does
    a.label('out')
    a.w(0x000B)               # rts
    a.w(0x0009)               #  nop
    a.word('K201', 0x0201)
    a.long('GRAV', ANA_GRAV)
    return a.build(), a.relocs


def ana_copy(a, reg, off_label):
    """reg = his code copy's routine: 0x0CE30000 + work_no (+0x1A4) * 0x8000 + the
    offset in the literal off_label (r14 = him; uses r0 and r2)."""
    a.movw(0, 'K1A4')                  # mov.w 0x1A4,r0
    a.w(0x00EC | reg << 8)             # mov.b @(r0,r14),reg   work_no
    a.w(0x600C | reg << 8 | reg << 4)  # extu.b reg,reg
    a.w(0x4028 | reg << 8)             # shll16 reg
    a.w(0x4001 | reg << 8)             # shlr reg              * 0x8000
    a.movl(2, off_label)               # mov.l 0x0CE30000 + offset,r2
    a.w(0x302C | reg << 8)             # add r2,reg


def code_ana_sp():
    """pl04_tbl[8] (r4 = Anakaris): his specials and hypers as usual; then in our
    flight, still in a special or hyper, no vertical speed or gravity."""
    a = Asm(0x8C000000)
    a.w(0x4F22)               # sts.l pr,@-r15
    a.w(0x2FE6)               # mov.l r14,@-r15
    a.w(0x6E43)               # mov r4,r14
    ana_copy(a, 1, 'SP')
    a.w(0x410B)               # jsr @r1               pl04_sp_atck
    a.w(0x64E3)               #  mov r14,r4
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x00EC)               # mov.b @(r0,r14),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('out')               #                       not in our flight
    a.movw(0, 'K1D0')         # mov.w 0x1D0,r0
    a.w(0x00EC)               # mov.b @(r0,r14),r0    action
    a.w(0x8815)               # cmp/eq #0x15,r0       special
    a.bt('level')
    a.w(0x881D)               # cmp/eq #0x1D,r0       hyper
    a.bf('out')               #                       anything else (a throw): as before
    a.label('level')
    a.w(0xE100)               # mov #0,r1
    a.w(0xE060)               # mov #96,r0
    a.w(0x0E16)               # mov.l r1,@(r0,r14)    vertical speed 0
    a.w(0xE06C)               # mov #108,r0
    a.w(0x0E16)               # mov.l r1,@(r0,r14)    gravity 0: level, flight goes on
    a.label('out')
    a.w(0x6EF6)               # mov.l @r15+,r14
    a.w(0x4F26)               # lds.l @r15+,pr
    a.w(0x000B)               # rts
    a.w(0x0009)               #  nop
    a.word('K1A4', 0x01A4)
    a.word('K201', 0x0201)
    a.word('K1D0', 0x01D0)
    a.long('SP', ANA_SLOT0 + ANA_SP)
    return a.build(), a.relocs


def code_ana_main():
    """pl04_tbl[0], every frame (r4 = Anakaris; pl04_main is empty): in our flight
    his jump's frames ANA_LOOP to ANA_LAST, over and over, at half speed, in place
    of the still fall."""
    a = Asm(0x8C000000)
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('ret')               #                       not in our flight
    a.movw(0, 'K1D0')         # mov.w 0x1D0,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0     action
    a.w(0x8818)               # cmp/eq #0x18,r0       flying (not attacking)
    a.bf('ret')
    a.w(0xE06C)               # mov #108,r0
    a.w(0x004E)               # mov.l @(r0,r4),r0     gravity: nonzero while taking off
    a.w(0x4000)               # shll r0
    a.w(0x2008)               # tst r0,r0
    a.bf('ret')               #                       taking off: its jump plays on
    a.movw(0, 'K158')         # mov.w 0x158,r0
    a.w(0x014D)               # mov.w @(r0,r4),r1     char_no: group << 8 | number
    a.movw(2, 'KFALL')        # mov.w 0x010A,r2
    a.w(0x3120)               # cmp/eq r2,r1          the fall flight sets
    a.bt('set')
    a.movw(2, 'KJUMP')        # mov.w 0x0100,r2
    a.w(0x3120)               # cmp/eq r2,r1          his jump
    a.bf('ret')
    a.movw(0, 'K168')         # mov.w 0x168,r0
    a.w(0x054E)               # mov.l @(r0,r4),r5     char_adrs
    a.movw(0, 'K132')         # mov.w 0x132,r0
    a.w(0x064D)               # mov.w @(r0,r4),r6     char_ofs
    a.w(0x666D)               # extu.w r6,r6
    a.w(0x365C)               # add r5,r6             the groups' table
    a.w(0x5661)               # mov.l @(4,r6),r6      group 1's offset
    a.w(0x365C)               # add r5,r6
    a.w(0x6662)               # mov.l @r6,r6          its number 0, the jump
    a.w(0x365C)               # add r5,r6             r6 = its first frame record
    a.movw(0, 'K154')         # mov.w 0x154,r0
    a.w(0x014E)               # mov.l @(r0,r4),r1     cg_adrs: the frame shown
    a.w(0x6213)               # mov r1,r2
    a.w(0x3268)               # sub r6,r2             bytes into the jump
    a.movw(3, 'KF17')         # mov.w ANA_LOOP * 0x14,r3
    a.w(0x3233)               # cmp/ge r3,r2
    a.bf('ret')               #                       before frame 17 (after the takeoff): plays on
    a.movw(3, 'KF26')         # mov.w ANA_LAST * 0x14,r3
    a.w(0x3230)               # cmp/eq r3,r2          the last frame, which holds itself
    a.w(0x0729)               # movt r7
                              # half speed: +1 to the hold every other frame (flight's time
    a.movw(0, 'KT')           # mov.w TIMER,r0        left counts down by 1 each frame),
    a.w(0x004D)               # mov.w @(r0,r4),r0     only while it is at most the frame's
    a.w(0xC801)               # tst #1,r0             own, so a frame never holds longer than
    a.bt('even')              #                       twice that (a frozen game included)
    a.movw(0, 'KCTR')         # mov.w 0x142,r0
    a.w(0x014C)               # mov.b @(r0,r4),r1     cg_ctr
    a.w(0xE200 | ANA_HOLD)    # mov #ANA_HOLD,r2
    a.w(0x3127)               # cmp/gt r2,r1
    a.bt('ret')
    a.w(0x7101)               # add #1,r1
    a.w(0x000B)               # rts
    a.w(0x0414)               #  mov.b r1,@(r0,r4)    cg_ctr + 1
    a.label('even')           # on the other frames, the last frame's hold ending: back to 17
    a.w(0x2778)               # tst r7,r7
    a.bt('ret')
    a.movw(0, 'KCTR')         # mov.w 0x142,r0
    a.w(0x004C)               # mov.b @(r0,r4),r0     cg_ctr
    a.w(0x8801)               # cmp/eq #1,r0
    a.bt('set')
    bra(a, 'ret')
    a.w(0x0009)               #  nop
    a.label('set')
    a.movl(0, 'SET2')         # mov.l pl_char_set2,r0
    a.w(0xE501)               # mov #1,r5             group 1
    a.w(0xE600)               # mov #0,r6             number 0, his jump
    a.w(0x402B)               # jmp @r0               pl_char_set2(him, 1, 0, ANA_LOOP)
    a.w(0xE700 | ANA_LOOP)    #  mov #ANA_LOOP,r7
    a.label('ret')
    a.w(0x000B)               # rts
    a.w(0x0009)               #  nop
    a.word('K201', 0x0201)
    a.word('K1D0', 0x01D0)
    a.word('K158', 0x0158)
    a.word('KFALL', 1 << 8 | FALL)
    a.word('KJUMP', 1 << 8 | 0)
    a.word('K168', 0x0168)
    a.word('K132', 0x0132)
    a.word('K154', 0x0154)
    a.word('KF17', ANA_LOOP * CHAR_DATA)
    a.word('KF26', ANA_LAST * CHAR_DATA)
    a.word('KCTR', CG_CTR)
    a.word('KT', TIMER)
    a.long('SET2', CHAR_SET2)
    return a.build(), a.relocs


def code_ana_set():
    """pl04_atck_set, attack type 1 (r4 = Anakaris): in our flight with the
    opponent airborne, or grounded and far, his super jump's normals; then
    jump_atck_ck in his copy."""
    a = Asm(0x8C000000)
    a.w(0x4F22)               # sts.l pr,@-r15
    a.w(0x2FE6)               # mov.l r14,@-r15
    a.w(0x6E43)               # mov r4,r14
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x00EC)               # mov.b @(r0,r14),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('call')              #                       not in our flight
    a.movw(0, 'K20C')         # mov.w 0x20C,r0
    a.w(0x01EE)               # mov.l @(r0,r14),r1    the opponent
    a.w(0x2118)               # tst r1,r1
    a.bt('call')
    a.movw(0, 'K1F9')         # mov.w 0x1F9,r0
    a.w(0x001C)               # mov.b @(r0,r1),r0     its stance
    a.w(0x8802)               # cmp/eq #2,r0          airborne
    a.bt('sj')
    a.movl(0, 'NEAR')         # mov.l ANA_NEAR,r0     grounded: close or far, as Dhalsim's
    a.w(0x405A)               # lds r0,fpul           close and far normals pick
    a.w(0xF40D)               # fsts fpul,fr4
    a.movl(1, 'FAR')          # mov.l pl_far_ck,r1
    a.w(0x410B)               # jsr @r1               1: more than ANA_NEAR away sideways
    a.w(0x64E3)               #  mov r14,r4
    a.w(0x2008)               # tst r0,r0
    a.bt('call')              #                       close: the normal jump's set
    a.label('sj')
    a.movw(0, 'K1FC')         # mov.w 0x1FC,r0
    a.w(0xE102)               # mov #2,r1
    a.w(0x0E14)               # mov.b r1,@(r0,r14)    sjump_flag: the super jump's set
    a.label('call')
    ana_copy(a, 1, 'CK')      # r1 = jump_atck_ck in his copy
    a.w(0x410B)               # jsr @r1               jump_atck_ck: the attack starts
    a.w(0x64E3)               #  mov r14,r4
    a.movw(0, 'K201')         # mov.w 0x201,r0
    a.w(0x00EC)               # mov.b @(r0,r14),r0
    a.w(0x8800 | MARK)        # cmp/eq #MARK,r0
    a.bf('out')
    a.movw(0, 'K1FC')         # mov.w 0x1FC,r0
    a.w(0xE100)               # mov #0,r1
    a.w(0x0E14)               # mov.b r1,@(r0,r14)    our flight keeps sjump_flag 0
    a.label('out')
    a.w(0x6EF6)               # mov.l @r15+,r14
    a.w(0x4F26)               # lds.l @r15+,pr
    a.w(0x000B)               # rts
    a.w(0x0009)               #  nop
    a.word('K201', 0x0201)
    a.word('K20C', 0x020C)
    a.word('K1F9', 0x01F9)
    a.word('K1FC', 0x01FC)
    a.word('K1A4', 0x01A4)
    a.long('CK', ANA_SLOT0 + ANA_ATCK_CK)
    a.long('FAR', FAR_CK)
    a.long('NEAR', struct.unpack('<I', struct.pack('<f', ANA_NEAR))[0])
    return a.build(), a.relocs


def ana_lines():
    """Anakaris's extra lines in patches/flight/anakaris.patch (step 8)."""
    L = []
    for k, name in enumerate(ANA_FILES):
        d = game_files.read(name)
        base = ANA_SLOT0 + k * ANA_SLOT
        assert struct.unpack_from('<I', d, ANA_SET_ENTRY)[0] == base + ANA_ATCK_CK, name
        assert struct.unpack_from('<I', d, ANA_GRAV_LIT)[0] == ANA_GRAV, name
        assert struct.unpack_from('<I', d, ANA_SP_ENTRY)[0] == base + ANA_SP, name
        assert struct.unpack_from('<I', d, ANA_MAIN_ENTRY)[0] == base + ANA_MAIN, name
        assert d[ANA_MAIN:ANA_MAIN + 4] == bytes.fromhex('0b000900'), name   # pl04_main: rts / nop
        L.append(f'file /{name}    # Anakaris, code copy {"ABCDEF"[k]}')
        for at in ANA_GRAV_SITES:
            assert d[at:at + 6] == ANA_GRAV_OLD, name
            L.append(caves.edit_line(f'{at:08X}', ANA_GRAV_OLD, ANA_GRAV_NEW.hex(' '),
                                     'air normal: call flight.anakaris_grav in place of storing the gravity'))
        L.append(caves.edit_line(f'{ANA_GRAV_LIT:08X}', d[ANA_GRAV_LIT:ANA_GRAV_LIT + 4],
                                 '{flight.anakaris_grav}', 'the gravity float -> the address of that check'))
        L.append(caves.edit_line(f'{ANA_SET_ENTRY:08X}', d[ANA_SET_ENTRY:ANA_SET_ENTRY + 4],
                                 '{flight.anakaris_set}', 'attack type 1 -> super-jump normals check'))
        L.append(caves.edit_line(f'{ANA_SP_ENTRY:08X}', d[ANA_SP_ENTRY:ANA_SP_ENTRY + 4],
                                 '{flight.anakaris_sp}', 'specials and hypers -> level in our flight'))
        L.append(caves.edit_line(f'{ANA_MAIN_ENTRY:08X}', d[ANA_MAIN_ENTRY:ANA_MAIN_ENTRY + 4],
                                 '{flight.anakaris_main}', 'every frame (pl04_main, empty) -> the flying leg loop'))
    g, rg = code_ana_grav()
    s_, rs = code_ana_set()
    p, rp = code_ana_sp()
    m, rm = code_ana_main()
    L += ['', 'file ' + FILE]
    L += caves.piece_lines('flight.anakaris_grav', g, rg, note="his air normals' gravity, none in our flight")
    L += caves.piece_lines('flight.anakaris_set', s_, rs,
                           note="in our flight against an airborne opponent, his super jump's normals")
    L += caves.piece_lines('flight.anakaris_sp', p, rp,
                           note='his specials and hypers stay level in our flight')
    L += caves.piece_lines('flight.anakaris_main', m, rm,
                           note="in our flight, his jump's leg loop (frames 17 to 26) in place of the fall")
    return L


def write_features():
    """The flight block of features.txt (between the markers, in [mayhem])."""
    L = [MARK_BEGIN,
         '# flight = every character who can\'t fly; flight.<character> = one character',
         '# (any mix; Doom, Storm, Magneto, War Machine, Iron Man and Sentinel trade their',
         '# own flight for ours). flight.core is the shared code they all need.',
         '# flight_time.<character>=N or flight_time.frames=N (everyone) sets how long',
         '# flight lasts (tools/flight_time.py; Magneto\'s 600, the flyers their own).',
         'flight: ' + ' '.join('+flight.' + slug(i) for i in NEW_IDS),
         'flight.core: flight +' + start_commands.CORE,
         '# Settings: flight_command.<character>=1-8, a start command from the shared',
         '# list instead of quarter circle back + LK+HK (tools/flight_command.py).',
         'flight_command: @flight_command +flight.core',
         'flight_time: @flight_time +flight.core',
         '# flight_speed.<character>=N (600; Sentinel flies at 800) and',
         '# flight_takeoff.<character>=cancel|hold|instant, .<character>_frames=N',
         '# (tools/flight_speed.py, tools/flight_takeoff.py).',
         'flight_speed: @flight_speed +flight.core',
         'flight_takeoff: @flight_takeoff +flight.core']
    L += [f'flight.{slug(i)}: flight/{slug(i)} +flight.core' for i in IDS]
    L.append(MARK_END)
    s = FEATURES.read_text()
    if MARK_BEGIN in s:
        head, rest = s.split(MARK_BEGIN, 1)
        s = head + '\n'.join(L) + rest.split(MARK_END, 1)[1]
    else:
        assert s.count('flight: @flight\n') == 1
        s = s.replace('flight: @flight\n', '\n'.join(L) + '\n')
    FEATURES.write_text(s)


def pieces():
    """[(name, bytes, relocs, @address, labels, note)]: flight's code and data."""
    gate, _, r1 = code_gate()
    init, il, r2 = code_init()
    gate2, _, r3 = code_gate2()
    cmd, _, r9 = code_cmd()
    start, _, r4 = code_start()
    tick, _, r5 = code_tick()
    land, _, r6 = code_land()
    stamp, _, r7 = code_stamp()
    unfly, ul, r8 = code_unfly()
    data = bytes(RECORD - TABLE) + REC_BYTES       # the table (zeros), then the record
    return [
        ('flight.gate', gate, r1, CODE1[0], {}, 'flight command check'),
        ('flight.gate2', gate2, r3, CODE3[0], {}, 'flight start/end'),
        ('flight.cmd', cmd, r9, None, {}, "a character's flight command record (flight.command)"),
        ('flight.command', bytes(0x3C), [], None, {},
         'a byte per character id: their flight command (tools/start_commands.py), 0 = '
         'quarter circle back + LK+HK'),
        ('flight.init', init, r2, CODE2[0], {'flight.init:anim': il['anim'] - CODE2[0]},
         'flight start and animation wrappers'),
        ('flight.start', start, r4, None, {}, 'flight start with takeoff'),
        ('flight.tick', tick, r5, None, {}, "takeoff, like Sentinel's"),
        ('flight.land', land, r6, CODE6[0], {}, 'flight timer; specials that rise or fall end flight'),
        ('flight.stamp', stamp, r7, CODE7[0], {}, 'flight start: set the timer'),
        ('flight.unfly', unfly, r8, None, {'flight.unfly:restore': ul['restore'] - ul['save']},
         "a normal jump's air-normal allotment kept across the flight (unfly_refill)"),
        ('flight.takeoff', b''.join(takeoff_record(*own_takeoff(i)) for i in range(0x3B)), [], None, {},
         "takeoff records, 16 bytes a character id: rise, slowdown, END, EARLY (Sentinel's; "
         "the flyers' own lengths)"),
        ('flight.speed', b''.join(struct.pack('<H', own_speed(i)) for i in range(0x3C)), [], None, {},
         'flight speed, a u16 per character id (600; Sentinel 800)'),
        ('flight.time', b''.join(struct.pack('<H', own_time(i)) for i in range(0x3C)), [], None, {},
         "flight time, a u16 per character id (Magneto's 600; the flyers' own)"),
        ('flight.native', b''.join(struct.pack('<H', NATIVE.get(i, 0)) for i in range(0x3C)), [], None, {},
         "the flyers' own flight timers, a u16 per character id (offset, +1 a long; 0 not a flyer)"),
        ('flight.rules', bytes(0x3C), [], None, {},
         "a byte per character id, flight's switches: 1 keeps the jump (group 1, 0) through the "
         "flight's movement animations, 2 lets a normal that rises or falls end flight"),
        ('flight.data', data, [], TABLE, {'flight.data:record': RECORD - TABLE},
         "flight table (a byte per character id, MARK = picked), then the command record "
         "(Storm's qcb + LK+HK)"),
    ]


def main():
    d = disc()
    assert struct.unpack_from('<I', d, LAND_LIT - LOAD)[0] == LAND_ORIG
    assert il_init_first()
    hook = hx(struct.pack('<4H', 0x6020, 0xC804, 0x8B0A, 0xD001) + struct.pack('<2H', 0x402B, 0x0009))
    L = HEADER.splitlines() + ['', 'file ' + FILE]
    L += [caves.edit_line(GATE, d[GATE - LOAD:GATE - LOAD + 16], hook + ' {flight.gate}',
                          'gate: tst #4 / bf exit / jump to the flight check')]
    for at, sym, note in ((INIT_ENTRY, 'flight.init', 'action 0x18 start -> flight init wrapper'),
                          (ANIM_LIT, 'flight.init:anim', 'flight movement animation -> wrapper'),
                          (TICK_LIT, 'flight.tick', 'action 0x18 tick -> takeoff check'),
                          (LAND_LIT, 'flight.land', 'frame routine: after the action tick -> flight timer')):
        L.append(caves.edit_line(at, d[at - LOAD:at - LOAD + 4], '{' + sym + '}', note))
    # extu.b r0,r0 / mov.l @(1,PC),r5 / add r0,r0 / bra +4 / mov.w @(r0,r5),r5 / .long
    assert d[SPEED_AT - LOAD:SPEED_AT - LOAD + len(SPEED_OLD)] == SPEED_OLD
    L.append(caves.edit_line(SPEED_AT, SPEED_OLD, hx(struct.pack('<5H', 0x600C, 0xD501, 0x300C, 0xA002, 0x055D))
                             + ' {flight.speed}', 'flight tick: speed 800 for Sentinel, else 600 -> '
                             'a speed per character id'))
    L += ['', '# The code and the flight table: pieces the build places in free space (tools/caves.py).']
    for name, data, relocs, at, labels, note in pieces():
        L += caves.piece_lines(name, data, relocs, at=at, labels=labels, note=note)
    CORE.write_text('\n'.join(L) + '\n')

    CHARDIR.mkdir(exist_ok=True)
    for f in CHARDIR.glob('*.patch'):
        f.unlink()
    for i in IDS:
        extra = ['', *ana_lines()] if i == ANA else []
        rules = (RULE_KEEP_JUMP if i in KEEP_JUMP else 0) | (RULE_NORMALS_END if i in NORMALS_END else 0)
        if rules:
            extra = ['', 'file ' + FILE, caves.edit_line(
                f'flight.rules+{i:02X}', b'\0', f'{rules:02x}', 'flight switches: '
                + ', '.join(t for b, t in ((RULE_KEEP_JUMP, 'keep the jump through the movement animations'),
                                           (RULE_NORMALS_END, 'normals that rise or fall end flight'))
                            if rules & b)), *extra]
        (CHARDIR / f'{slug(i)}.patch').write_text(
            f'# Flight: {NAMES[i]}. Generated by tools/flight.py; edit that, not this file.\n'
            '# Needs patches/flight.patch (the build adds it).\n'
            f'file {FILE}\n' + caves.edit_line(f'flight.data+{i:02X}', b'\0', f'{MARK:02x}',
                                               f'flight table entry {i:02X}') + '\n'
            + ''.join(x + '\n' for x in extra))
    write_features()
    assert set(NATIVE) == set(FLYERS) == set(OWN_TIME) == set(OWN_TAKEOFF)
    print(f'wrote {CORE.name} and {len(IDS)} character patches in patches/flight/')


if __name__ == '__main__':
    main()
