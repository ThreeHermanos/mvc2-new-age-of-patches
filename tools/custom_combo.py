"""Custom Combo (Marvelous Mayhem): writes patches/custom_combo.patch.

  python tools/custom_combo.py [DIR]       (DIR defaults to patches/)

Half circle back + LP+HP for one bar starts Custom Combo, after Street Fighter
Alpha 3's: for DURATION frames any normal or special that has made contact (hit,
or blocked) can be cancelled into another normal or special, by attacking or by
a special command. The game's own chains (the magic series) come first: a press
the current normal can chain into chains as it always does, and only a press it
can't chain into cancels. Starting a hyper ends Custom Combo at once (hypers
can't be cancelled), and costs no bars. It starts with a hyper's freeze, as Speed-Up does (both sides
stop, darkening, flash, voice), and the character glows while it lasts.

Not built here: the two delayed shadows that repeat the character's moves and
land their own hits (tools/custom_combo_draw.py, tools/custom_combo_hits.py read
the state below). See "Shadows" at the end.

Picked by character (tools/char_table.py): the start checks the character's byte
in the piece custom_combo.chars (feature custom_combo.<character>; custom_combo =
every one). Each character's shadows and frames between them are its 2 bytes in
the piece custom_combo.shadows (feature custom_combo_shadows,
tools/custom_combo_shadows.py). A character whose own move is a half circle back +
LP+HP (Doom's and M. Bison's hypers, found in their S_PLxxA.BIN by hcb_punches()),
or passes through one (Zangief's 360 + LP+HP hyper: ALSO_ALT), starts it with back,
down, down-back + LP+HP instead (no character's move uses that but Dhalsim's): their
byte in custom_combo.chars is ALT, and the start reads the second record. The
setting custom_combo_shadows.<character>_command (the piece custom_combo.command, a
byte a character id, 0 = the default above) picks any of the shared start commands
instead (tools/start_commands.py, whose records use the special number 0x7E, so a
computer player never starts it by picking a special by number).

State (the piece custom_combo.state, 128 bytes; slot = (char >> 10) & 7, which
gives 0, 2, 3, 5, 6, 7 for the six character structs 0x8C268340 + k * 0x5A4):
  state + slot * 8        first block, 8 bytes a slot:
    +0  time left (u16): Custom Combo is active while it is above 0 (DURATION at
        the start, 1 less each frame the character's frame routine runs, so not
        in a freeze; 0 when it runs out, a hyper starts or GAP frames pass)
    +2  cancel window (u8): frames left in which a press cancels (0 = closed)
    +3  hitstop last frame (u8)
    +4  the frame (0x8C268250, u32) the slot last ran
  state + PENDING + slot * 8   second block (added later), 8 bytes a slot:
    +0  attack presses of a cancel made in hitstop (u16), given to the first
        frame after it (step 6)
    +2  the side's bars this frame (u8), before the move checks (step 4)
    +3  unused
    +4  the frame (u32) a Variable Cross partner of the side last ran (step 2)
The command reader keeps its own 8 bytes per slot in another piece
(custom_combo.reader).

How it works (1ST_READ.BIN; the new code, the state and the command record are
pieces the build places in free space, tools/caves.py):

 1. Hook. The input refresh 0x8C04FC20 (called by the frame routine through
    0x8C0477F4, which Universal Cancel hooks, and by the tag-in routine at
    0x8C04F2DA; nothing else calls or points at it) starts with 6 instructions
    that become a jump to `refresh`: it does them, calls the rest of the refresh
    (0x8C04FC2C to its rts) and then runs Custom Combo for the character, so this
    frame's presses (+0x348, +0x34E) are already in place and the move checks
    (0x8C053CF4) and the action handler, later in the frame routine, haven't run
    yet. It runs in hitstop too (the frame routine skips only the action handler
    then). Universal Cancel's hook calls 0x8C04FC20 too, so both work together.
 2. Off. When more than GAP frames have passed since the slot last ran (a new
    match), Custom Combo is off. Only the point character runs the refresh (a
    partner, tagged out or called as an assist, doesn't, so its time left would
    stay as it was and its glow and shadows go on), so each frame the point ends
    Custom Combo (time left 0, window closed) for each of the other two structs of
    its side (side 0 at k = 0, 2, 4, side 1 at 1, 3, 5) whose team_no (+0x411) isn't
    0. The game sets team_no to the partner's place the moment the point stops being
    the point: a tag, a snapback, a variable counter (pl_team.c change_tag,
    change_snap, change_vcounter), a knock-out, the end of Variable Cross (its
    called partner stays in, the others hop out). The one leaving loses it as soon
    as the next point's refresh runs (the tag-in routine calls it), an assist never
    has it, and nobody comes back with it. A Variable Cross partner runs the refresh
    too, with team_no 0 for its own frame (tools/variable_cross.py), so it sees the
    point's team_no 0 as well: a character that finds another of its side at
    team_no 0 (`vc_partner`) ends Custom Combo for every character of its side,
    itself included, and stamps the frame into each one's slot (second block,
    VC_SEEN). Variable Cross ends the
    point's Custom Combo, as a hyper does, and it can't be started during it (no
    bar, no flash): each frame the point's refresh ends it and skips the start when
    its hyper_bg (+0x327) is TEAM_BG (pl_hyper_start sets it for Variable Cross's
    team hyper start, and Variable Cross keeps hyper_bg_tm +0x328 from running out
    while it lasts), or a partner stamped its slot this frame or the last. Variable
    Cross keeps its own cost (its bars don't come back, unlike a hyper's).
 3. Start. While off, the game's command reader 0x8C054E58 reads a record for
    half circle back (forward, down-forward, down, down-back, back: the steps of
    the characters' own half-circle records, e.g. Doom's hyper, S_PL0FA.BIN
    0x36B4) then LP+HP together (0x0300, all pressed: 0x8000; the reader's own
    special-move rules apply: +5 == 0, the animation's no-special bit clear). On
    a match, in a state the speed-up also starts from (standing, walking,
    crouching, jumping, forward dash, super jump, normal, flight, air dash) and
    with a bar (level byte 0x8C28964A + side): the input is consumed (0x8C055C3A),
    the other command inputs cleared (memset +0x364, 104 bytes) and this frame's
    new presses cleared (so the punches don't dash or attack). Then, as Speed-Up
    (tools/speed_up.py, code_go): the hyper start 0x8C050962(character,
    &speed_up.FLASH_AT, 1 bar), which spends the bar and starts the freeze,
    darkening, flash and voice, then the freeze count +0x249 = speed_up.HOLD, so
    the shared freeze-check edit (feature speed_up.freeze) keeps the freeze until
    the darkening ends it (44 frames); the character gets no hitstop and acts
    right after. Time left = DURATION (it doesn't count in the freeze: the frame
    routine doesn't run); the speed-up's glow object (0x8C0F047C: character,
    &time left, colour GLOW_COLOR from the table at 0x8C160390), which ends by
    itself when time left reaches 0.
 4. While on, each frame: time left - 1. A hyper ends it (time left = 0): action
    +0x1D0 == 0x1D with +0x327 set, which the hyper start (0x8C050962) sets and the
    frame routine clears 16 frames later (+0x328 counts them, 0x8C0479BE). Some
    specials use action 0x1D too without the hyper start (Ken's roll): those count
    as a special (0x15) here. The hyper is free, as it spends the gauge Custom
    Combo spent: each frame Custom Combo keeps the side's bars (level byte
    0x8C28964A + side, second block +2) before the move checks, and when a hyper
    ends it, the bars the hyper took (pl_gauge_sub 0x8C056F10, from the hyper
    start) are given back. Its bars must still be there to start it (the game's
    hyper commands read the level); the fill 0x8C289646 is never touched. During a normal (0x14) or special (0x15), the frame the
    character goes into hitstop (+0x1A0 from 0 to above 0: both sides of a hit or
    a block get it; +3 of the slot state keeps last frame's) opens the cancel
    window for WINDOW frames; any other action closes it. A move started by a
    cancel during hitstop keeps the rest of that hitstop, so it needs its own hit
    to open the window again. With the window open and an attack button new this
    frame (+0x34E & 0x0360), the window closes and `chain` decides.
 5. Chain first (the magic series). The game starts every normal, from neutral
    or as a chain, in 0x8C0518A0, which the action handlers call (the normal's
    own, 0x8C0494B8, every frame of it): in a normal (0x14) it reads this frame's
    presses ORed with the presses saved through hitstop (+0x348 | +0x352: the
    frame routine ORs each hitstop frame's presses into +0x352 at 0x8C0478BC, and
    the normal start 0x8C052CA8 clears it), takes the strongest (HK over HP over
    LK over LP) and chains when the normal's chain table (+0x3F4, set by the
    character's normal; a byte per button: LP, HP, LK, HK) has an entry for it
    other than -1 (the entry is the next normal's strength +0x1E8: 0 light, 1
    medium, 2 heavy; from neutral a light button gives 0 and a heavy one 2),
    with contact made (+0x19E), +0x14A & 0x20 clear and the air check 0x8C052930.
    E.g. Ryu's light normals (chain table S_PL00A.BIN 0x3444: 01 02 01 02): LP or
    LK gives a medium, HP or HK a heavy; his mediums' (0x3448: ff 02 ff 02)
    refuse the light buttons, his heavies' (0x344C) everything. The handler doesn't run in hitstop, so a press in
    hitstop chains on the first frame after it. Custom Combo used to cancel to
    neutral at the press, in hitstop, before the chain could happen; from neutral
    the same LP is a light punch again (jab, jab instead of jab, medium). Now
    `chain` makes the same tests (normal, +0x3F4 set, +0x14A & 0x20 clear,
    +0x19E set, the strongest button's entry not -1, 0x8C052930) and when they
    pass leaves the press to the game, which chains it; the chained normal needs
    its own contact to open the window again. Otherwise (a special, or a button
    the chain table refuses, e.g. LP after the medium punch) it cancels.
 6. Cancel. The move is cancelled as Universal Cancel cancels (ground: face the
    opponent, velocity 0, standing idle; air: the end-of-air-move routine
    0x8C05176E with the super jump flag and a fresh air-attack allowance); the
    move checks later in the frame then start a special or hyper the press (and
    any motion before it) makes, and the action handler a normal, as from
    standing. The action handler doesn't run in hitstop and reads only this
    frame's presses (+0x348) outside a normal, so a normal pressed in hitstop
    would be lost: a cancel in hitstop keeps the attack presses (second block,
    +0), and the first frame after the hitstop, if the character is still in
    neutral (standing 0x00, super jump air 0x0E, flight 0x18: no special started
    meanwhile), they are added to that frame's presses (+0x348, +0x34E), as Parry
    does after its freeze.
 7. No dash. A cancel never turns into a dash. The dash inputs are LP+HP both new
    this frame (the ground dash input 0x8C053E44 and the air dash 0x8C053F6E check
    them with 0x8C055CF6, which reads +0x348) and a double tap of forward or back,
    which the dash input keeps track of at +0x354 (8 bytes: the first tap, a
    15-frame countdown, then +0x359 = 1 a dash is due, which the dash start
    0x8C053F14 takes from standing). The cancel drops LP from this frame's new
    presses when HP is new too (+0x348, +0x34E; HP's normal comes out, and a
    hyper's motion + LP+HP still matches, since the special-move matcher reads
    held ^ last held), before keeping them for after the hitstop, and clears
    the 8 bytes at +0x354, so a double tap made during the move is forgotten.
    A character whose byte in custom_combo.dash is set skips this: a cancel with
    LP+HP (or a double tap) dashes out of the move.
 8. Repeats cost dizzy. A string is the normals between two cancels: the game's
    own chains stay in one string, and anything that isn't a normal (action 0x14)
    ends it too (a special, back to neutral, being hit), but specials don't count
    in a string, so HP, fireball, HP, fireball is [HP] [HP]. The game starts every
    normal in nml_atck_set 0x8C052CA8, which its only caller (pl_nml_atck_ck)
    reaches through the literal 0x8C051A8C: that literal -> `normal`, which runs it
    and then, while Custom Combo is on, adds the new normal's animation (+0x158,
    set by it) to the string's checksum. Each hit the character's own body lands
    in a normal (not a shadow's replay, not a projectile) counts toward the
    string (`tally`, called by custom_combo_hits.damage, which runs in the hit
    apply (dm_data_set) before the stun is taken): its first such hit saves the
    opponent's dizzy meter (+0x1E1: a dizzy at 0; 80 when full, 40 with
    infinite_rework). When a string ends (`string_end`: from `cancel`, and from
    `refresh` on any frame that isn't a normal), if it had hits and is the same as
    the string before it, which ended at most REPEAT_GAP frames before, its repeat
    count r goes up (to REPEAT_MAX). What the meter lost while the string went on
    (saved minus now: the character's hits with their random part, the shadows'
    hits, anything else; 0 if it went up, from a reset or a dizzy) is taken again
    (2^r - 1) times, as if it counted 2^r times in all: [HP] [HP] counts the
    second HP's loss twice, a third [HP]'s 4 times, then 8, 16, 32 ... It never
    dizzies by itself: it stops at 1, so the next hit with any stun dizzies (the
    game's own rule for small hits), and not at all while the opponent is already
    dizzy-proof (+0x1DF, +0x1E0) or the meter is at 1 or 0. A string with no hits,
    a different one, or too long a gap starts the count again. The state is the
    piece custom_combo.strings, STR_SIZE bytes a slot: +0 the string's base stun
    (u16, hit data +4; kept, unused), +2 its hits, +3 its normals, +4 the repeat
    count, +5 the meter as it started, +8 its checksum, +12 the previous string's
    (0 none), +16 the opponent it last hit, +20 the frame the previous string
    ended.

Shadows (not built here). The game has no sprite afterimage of a character to
reuse: the speed-up's effect (0x8C0F0B3E, handler 0x8C0F12B0) is a coloured aura
object, and the sped-up flag (+0x200) only makes the animation advance twice
(0x8C047D12, 0x8C0A5846). Shadows need a new draw of the character's sprite from
a delayed frame and their hits the game's hit routine run again for the delayed
hit against the opponent.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
import speed_up  # noqa: E402
from caves import Sym  # noqa: E402
import char_table  # noqa: E402
import start_commands  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
LOAD = 0x8C010000
OUT = ROOT / 'patches'

HOOK = 0x8C04FC20              # input refresh: its first 6 instructions (12 bytes)
HOOK_OLD = bytes.fromhex('45 90 4d 03 02 70 35 04 fc 70 4d 02')
REST = 0x8C04FC2C              # the rest of the refresh (needs r0 = 0x342, r2 = +0x342)
FRAME = 0x8C268250             # frame counter (u32)
READER = 0x8C054E58            # command reader (r4 char, r5 record, r6 state) -> r0
CONSUME = 0x8C055C3A           # after a match (r4 char, r5 state)
MEMSET = 0x8C129728            # (r4 dest, r5 byte, r6 count)
CMDS, CMDS_LEN = 0x364, 104
GLOW = 0x8C0F047C              # aura object (r4 char, r5 &u16 time left, r6 colour)
LEVEL = 0x8C28964A             # meter level (bars), a byte per side
FACE = 0x8C05218A              # turn to face the opponent (r4 char)
SET_ACTION = 0x8C0532A8        # (r4 char, r5 action)
AIR_NEUTRAL = 0x8C05176E       # end of an air move: flight / super jump air state
AIR_CHECK = 0x8C052930         # the normal start's air check (r4 char) -> r0 = 1: may attack
NORMAL, SPECIAL, HYPER = 0x14, 0x15, 0x1D
NEUTRAL = (0x00, 0x0E, 0x18)   # standing, super jump air, flight: what a cancel leaves
ATTACKS = 0x0360               # LP HP LK HK
LP, HP, LK, HK = 0x0200, 0x0100, 0x0040, 0x0020
CHAIN_TABLE = 0x3F4            # the normal's chain table: a byte per button LP, HP, LK, HK
HELD_OVER = 0x352              # presses saved through hitstop (ORed in by the frame routine)
CONTACT = 0x19E                # the move has hit or been blocked
AIR_ALLOT = 17

DURATION = 600                 # frames of Custom Combo (after the start's freeze)
WINDOW = 30                    # frames from the start of a hit's hitstop that a cancel is allowed
GAP = 180                      # frames away (a new match) that end it
STRUCT_BASE = 0x8C268340       # the six character structs: side 0 at k = 0, 2, 4, side 1 at 1, 3, 5
STRUCT_STEP = 0x5A4
TEAM_NO = 0x411                # char +0x411: 0 on point, 1 or 2 a partner
TEAM_BG = 4                    # hyper_bg (+0x327) a team hyper combo's start sets (pl_hyper_start, team_type 4)
GLOW_COLOR = 0                 # entry of the colour table 0x8C160390 (live check: blue?)
ON, ALT = 1, 2                 # custom_combo.chars: half circle back / back, down, down-back
ALSO_ALT = (0x01,)             # Zangief: his 360 + LP+HP hyper passes through the half circle
ALLOWED = [0, 1, 2, 3, 4, 5, 6, 0x0A, 0x0D, 0x0E, 0x14, 0x18, 0x1A]
MASK = sum(1 << x for x in ALLOWED)
# The start commands: the shared catalog (tools/start_commands.py), its records in
# the shared piece start_commands.records. A character's command is its byte in custom_combo.command
# (the setting custom_combo_shadows.<character>_command) when set, else its byte in
# custom_combo.chars (ON or ALT, which are the catalog's numbers of half circle back
# and back, down, down-back + LP+HP).
COMMANDS = start_commands.COMMANDS
assert (start_commands.number(start_commands.HCB, start_commands.PP),
        start_commands.number(start_commands.BDDB, start_commands.PP)) == (ON, ALT)
COMMAND_BYTES = bytes(0x3C)    # custom_combo.command: 0 = the character's default
SLOTS = 8                      # slot entries of 8 bytes
PENDING = SLOTS * 8            # second block of the state (64): pending presses at +0
BARS = PENDING + 2             # and the bars each frame, which a hyper gets back
VC_SEEN = PENDING + 4          # and the frame a Variable Cross partner of the side last ran (u32)
STATE_SIZE = PENDING + SLOTS * 8
# Settings, a character's own, read while the game runs (the generated feature
# custom_combo_shadows, tools/custom_combo_shadows.py, rewrites them):
#   custom_combo.shadows, 2 bytes a character id: how many shadows follow the
#     character (0 to MAX_SHADOWS) and the frames between one shadow and the next
#     (1 to MAX_DELAY: shadow k is k * DELAY frames behind). The shadows
#     (tools/custom_combo_draw.py) and their hits (tools/custom_combo_hits.py) read them.
#   custom_combo.auto, a byte a character id: 1 hits open the cancel window
#     (step 4); 0 they don't (no automatic cancelling; the shadows and the glow stay).
#   custom_combo.dash, a byte a character id: 1 a cancel can dash (step 7 skipped:
#     LP+HP or a double tap dashes out of the move); 0 it never does.
SHADOWS, DELAY, MAX_SHADOWS, MAX_DELAY = 2, 8, 3, 32
SHADOW_BYTES = bytes([SHADOWS, DELAY]) * 0x3C
AUTO = 1                       # automatic cancelling on unless set off
CANCEL_BYTES = bytes([AUTO]) * 0x3C
DASH = 0                       # a cancel never dashes unless set on
DASH_BYTES = bytes([DASH]) * 0x3C
DASH_STATE = 0x354             # the dash input's state, 8 bytes (step 7)
NML_SET = 0x8C052CA8           # nml_atck_set: a normal starts (step 8) ...
NML_SET_LIT = 0x8C051A8C       # ... through this literal, its only use
ANIM = 0x158                   # the animation the normal set (char_no)
STR_SIZE = 24                  # custom_combo.strings, a slot's (step 8)
REPEAT_GAP = 120               # frames between two strings' ends that still make a repeat
REPEAT_MAX = 8                 # the repeat count stops here (255 times the stun)
STUN_NG, STUN_CNT = 0x1DF, 0x1E1   # dizzy-proof flag (+0x1E0 its timer), dizzy meter
NO_CANCEL = 'custom_combo_no_cancel'   # the earlier option for everyone (now custom_combo_shadows.cancel=0)
IDS = list(char_table.IDS)


def hcb_punches(i):
    """Whether character i has a move of their own on half circle back + LP+HP: a
    command record in their S_PLxxA.BIN (n steps, flags with 0x8000) whose steps
    are forward, down-forward, down, down-back, back and whose buttons are LP+HP."""
    d = game_files.read(f'S_PL{i:02X}A.BIN')
    steps = struct.pack('<5H', 0x0800, 0x1800, 0x1000, 0x1400, 0x0400)
    at = d.find(steps)
    while at >= 0:
        n, flags = struct.unpack_from('<2H', d, at - 8)
        if n == 5 and flags & 0x8000 and struct.unpack_from('<H', d, at + 10)[0] & 0x0300 == 0x0300:
            return True
        at = d.find(steps, at + 1)
    return False


ALT_IDS = sorted({i for i in IDS if hcb_punches(i)} | set(ALSO_ALT))
assert ALT_IDS == [0x01, 0x0F, 0x26], ALT_IDS   # Zangief, Doom, M. Bison


def slot(a, n, lit):
    """Rn = lit + ((r14 >> 10) & 7) * 8. Uses r0. The six character structs
    (0x8C268340 + k * 0x5A4) give 0, 2, 3, 5, 6, 7: 8 entries of 8 bytes."""
    a.w(0x60E3 | n << 8)       # mov r14,Rn
    a.w(0x4019 | n << 8)       # shlr8 Rn
    a.w(0x4009 | n << 8)       # shlr2 Rn
    a.w(0xE007)                # mov #7,r0
    a.w(0x2009 | n << 8)       # and r0,Rn
    a.w(0x4008 | n << 8)       # shll2 Rn
    a.w(0x4000 | n << 8)       # shll Rn             8 bytes an entry
    a.movl(0, lit)             # mov.l lit,r0
    a.w(0x300C | n << 8)       # add r0,Rn


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))


def slot_of(a, n, m):
    """Rn = ((Rm >> 10) & 7) * 8, the Custom Combo state offset of character Rm. Uses r0."""
    a.w(0x6003 | n << 8 | m << 4)  # mov Rm,Rn
    a.w(0x4019 | n << 8)       # shlr8 Rn
    a.w(0x4009 | n << 8)       # shlr2 Rn
    a.w(0xE007)                # mov #7,r0
    a.w(0x2009 | n << 8)       # and r0,Rn
    a.w(0x4008 | n << 8)       # shll2 Rn
    a.w(0x4000 | n << 8)       # shll Rn


def strings_of(a, n, m):
    """Rn = custom_combo.strings + ((Rm >> 10) & 7) * STR_SIZE: character Rm's string
    state (step 8). Uses r0 and the literal 'STRINGS'."""
    assert STR_SIZE == 24
    slot_of(a, n, m)           # * 8
    a.w(0x6003 | n << 4)       # mov Rn,r0
    a.w(0x300C | n << 8 | n << 4)  # add Rn,Rn          * 16
    a.w(0x300C | n << 8)       # add r0,Rn             * 24
    a.movl(0, 'STRINGS')       # mov.l STRINGS,r0
    a.w(0x300C | n << 8)       # add r0,Rn


def pop_return(a):
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop


def code_refresh():
    """Entry from 0x8C04FC20 (r4 = character): the refresh, then Custom Combo."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.movw(0, 'K344')          # mov.w 0x344,r0        the refresh's first 6
    a.w(0x034D)                # mov.w @(r0,r4),r3
    a.w(0x7002)                # add #2,r0
    a.w(0x0435)                # mov.w r3,@(r0,r4)
    a.w(0x70FC)                # add #-4,r0
    a.movl(1, 'REST')          # mov.l REST,r1
    a.w(0x410B)                # jsr @r1               the rest of the refresh
    a.w(0x024D)                #  mov.w @(r0,r4),r2
    slot(a, 13, 'MISC')        # r13 = this slot's state
    a.movl(1, 'FRAME')         # mov.l FRAME,r1
    a.w(0x6112)                # mov.l @r1,r1          now
    a.w(0x52D1)                # mov.l @(4,r13),r2     last time this slot ran
    a.w(0x1D11)                # mov.l r1,@(4,r13)
    a.w(0x3128)                # sub r2,r1
    a.movw(3, 'KGAP')          # mov.w GAP,r3
    a.w(0x3136)                # cmp/hi r3,r1          away too long (or a new match)
    a.bf('kept')
    a.label('off')
    a.w(0xE000)                # mov #0,r0
    a.w(0x2D01)                # mov.w r0,@r13         time left 0
    a.w(0x80D2)                # mov.b r0,@(2,r13)     window closed
    a.label('kept')
    # Only the point runs this (a partner, tagged out or called as an assist, has
    # no refresh), so the point ends its partners' Custom Combo: the two character
    # structs of its side, STRUCT_STEP * 2 and * 4 bytes on (wrapping round the six),
    # each one whose team_no isn't 0. Another of the side with team_no 0 means
    # Variable Cross: this is its partner in its own frame (team_no 0 for it), or
    # the point while a partner's frame left its team_no at 0 (`vc_partner`).
    a.w(0x61E3)                # mov r14,r1
    a.movw(2, 'KTWO')          # mov.w STRUCT_STEP*2,r2
    a.movl(3, 'KEND')          # mov.l STRUCT_END,r3
    a.movw(5, 'KALL')          # mov.w STRUCT_STEP*6,r5
    for k in range(2):
        a.w(0x312C)            # add r2,r1             the next partner
        a.w(0x3132)            # cmp/hs r3,r1
        a.bf(f'in{k}')
        a.w(0x3158)            # sub r5,r1             past the sixth: round to the first
        a.label(f'in{k}')
        a.movw(0, 'K411')      # mov.w 0x411,r0
        a.w(0x001C | 1 << 4)   # mov.b @(r0,r1),r0     its team_no
        a.w(0x2008)            # tst r0,r0
        a.bf(f'pt{k}')         # a partner
        a.movl(0, 'VCPART')    # mov.l VCPART,r0
        a.w(0x402B)            # jmp @r0               0, on point too: Variable Cross
        a.w(0x0009)            #  nop
        a.label(f'pt{k}')
        slot_of(a, 7, 1)       # r7 = its slot offset (uses r0)
        a.movl(0, 'MISC')      # mov.l MISC,r0
        a.w(0x370C)            # add r0,r7
        a.w(0xE000)            # mov #0,r0
        a.w(0x2701)            # mov.w r0,@r7          time left 0
        a.w(0x8072)            # mov.b r0,@(2,r7)      window closed
    # Variable Cross on this side (tools/variable_cross.py): it ends Custom Combo and
    # Custom Combo can't start. Its start leaves the point's hyper_bg at TEAM_BG (the
    # side's time keeps hyper_bg_tm up, so it stays), and each frame its partner
    # stamps the frame into every slot of the side (`vcoff`).
    a.movw(0, 'K327')          # mov.w 0x327,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    hyper_bg
    a.w(0x8800 | TEAM_BG)      # cmp/eq #TEAM_BG,r0
    a.bt('vcon')               # a team hyper combo's start: Variable Cross
    a.w(0xE000 | VC_SEEN)      # mov #VC_SEEN,r0
    a.w(0x02DE)                # mov.l @(r0,r13),r2    the frame a partner last stamped
    a.movl(1, 'FRAME')         # mov.l FRAME,r1
    a.w(0x6112)                # mov.l @r1,r1          now
    a.w(0x3128)                # sub r2,r1
    a.w(0xE201)                # mov #1,r2
    a.w(0x3126)                # cmp/hi r2,r1
    a.bt('novc')               # more than a frame ago: no Variable Cross
    a.label('vcon')
    a.w(0xE000)                # mov #0,r0
    a.w(0x2D01)                # mov.w r0,@r13         time left 0
    a.w(0x80D2)                # mov.b r0,@(2,r13)     window closed
    bra(a, 'ret')              # and no start
    a.w(0x0009)                #  nop
    a.label('novc')
    a.w(0x61D1)                # mov.w @r13,r1         time left
    a.w(0x2118)                # tst r1,r1
    a.bf('on')
    a.movl(0, 'START')         # mov.l START,r0
    a.w(0x402B)                # jmp @r0               off: the start command
    a.w(0x0009)                #  nop
    a.label('on')
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    action
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | HYPER)        # cmp/eq #0x1D,r0
    a.bf('live')
    a.movw(0, 'K327')          # mov.w 0x327,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    set by the hyper start (16 frames)
    a.w(0x2008)                # tst r0,r0
    a.bf('hyper')              # a hyper ends it
    a.w(0xE000 | SPECIAL)      # mov #0x15,r0          else (Ken's roll): as a special
    a.label('live')
    a.w(0x6303)                # mov r0,r3             action
    a.w(0x84E2)                # mov.b @(2,r14),r0     side
    a.w(0x600C)                # extu.b r0,r0
    a.movl(2, 'LEVEL')         # mov.l LEVEL,r2
    a.w(0x320C)                # add r0,r2
    a.w(0x6220)                # mov.b @r2,r2          bars now, before the move checks
    a.w(0xE000 | BARS)         # mov #BARS,r0
    a.w(0x0D24)                # mov.b r2,@(r0,r13)    kept: what a hyper started this frame took
    a.w(0x6033)                # mov r3,r0
    a.w(0x71FF)                # add #-1,r1
    a.w(0x2D11)                # mov.w r1,@r13         time left - 1
    a.w(0x8800 | NORMAL)       # cmp/eq #0x14,r0
    a.bt('instr')              # in a normal: the string goes on
    a.movl(1, 'STREND')        # mov.l STREND,r1
    a.w(0x410B)                # jsr @r1               not a normal: the string ends (keeps r3)
    a.w(0x0009)                #  nop
    a.label('instr')
    # A cancel made in hitstop: its presses go to the first frame after it.
    a.w(0xE000 | PENDING)      # mov #PENDING,r0
    a.w(0x01DD)                # mov.w @(r0,r13),r1    pending presses
    a.w(0x2118)                # tst r1,r1
    a.bt('nopend')
    a.movw(0, 'K1A0')          # mov.w 0x1A0,r0
    a.w(0x02EC)                # mov.b @(r0,r14),r2    hitstop
    a.w(0x2228)                # tst r2,r2
    a.bf('nopend')             # still in it: keep them
    a.w(0xE000 | PENDING)      # mov #PENDING,r0
    a.w(0xE200)                # mov #0,r2
    a.w(0x0D25)                # mov.w r2,@(r0,r13)    used (or dropped)
    a.w(0x6033)                # mov r3,r0
    for i, act in enumerate(NEUTRAL):
        a.w(0x8800 | act)      # cmp/eq #act,r0
        if i < len(NEUTRAL) - 1:
            a.bt('give')
        else:
            a.bf('nopend')     # something started meanwhile (a special): drop them
    a.label('give')
    a.movw(0, 'K348')          # mov.w 0x348,r0
    a.w(0x02ED)                # mov.w @(r0,r14),r2
    a.w(0x221B)                # or r1,r2
    a.w(0x0E25)                # mov.w r2,@(r0,r14)    new presses this frame
    a.w(0x7006)                # add #6,r0
    a.w(0x02ED)                # mov.w @(r0,r14),r2
    a.w(0x221B)                # or r1,r2
    a.w(0x0E25)                # mov.w r2,@(r0,r14)    and +0x34E
    a.label('nopend')
    a.movw(0, 'K1A0')          # mov.w 0x1A0,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    hitstop: a hit or block landed
    a.w(0x84D3)                # mov.b @(3,r13),r0
    a.w(0x6203)                # mov r0,r2             hitstop last frame
    a.w(0x6013)                # mov r1,r0
    a.w(0x80D3)                # mov.b r0,@(3,r13)
    a.w(0x6033)                # mov r3,r0
    a.w(0x8800 | NORMAL)       # cmp/eq #0x14,r0
    a.bt('attack')
    a.w(0x8800 | SPECIAL)      # cmp/eq #0x15,r0
    a.bt('attack')
    a.w(0xE000)                # mov #0,r0
    bra(a, 'ret')
    a.w(0x80D2)                #  mov.b r0,@(2,r13)    not attacking: window closed
    a.label('attack')
    a.w(0x2118)                # tst r1,r1
    a.bt('after')              # no hitstop now
    a.w(0x2228)                # tst r2,r2
    a.bf('after')              # in it already (a cancelled move keeps its hitstop)
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.movl(1, 'AUTO')          # mov.l AUTO,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0     its setting: automatic cancelling
    a.w(0x2008)                # tst r0,r0
    a.bt('ret')                # off: no window
    a.w(0xE000 | WINDOW)       # mov #WINDOW,r0
    bra(a, 'press')
    a.w(0x80D2)                #  mov.b r0,@(2,r13)    window open
    a.label('after')
    a.w(0x84D2)                # mov.b @(2,r13),r0     window
    a.w(0x2008)                # tst r0,r0
    a.bt('ret')                # closed: no contact yet
    a.w(0x70FF)                # add #-1,r0
    a.w(0x80D2)                # mov.b r0,@(2,r13)
    a.label('press')
    a.movw(0, 'K34E')          # mov.w 0x34E,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    new presses
    a.movw(2, 'KATK')          # mov.w 0x0360,r2
    a.w(0x2128)                # tst r2,r1
    a.bt('ret')
    a.w(0xE000)                # mov #0,r0
    a.w(0x80D2)                # mov.b r0,@(2,r13)     window used
    a.movl(0, 'CHAIN')         # mov.l CHAIN,r0
    a.w(0x402B)                # jmp @r0               the game's chain, or cancel (pops and returns)
    a.w(0x0009)                #  nop
    a.label('ret')
    pop_return(a)
    # A hyper started in Custom Combo is free: it spends the gauge Custom Combo
    # spent, so the bars it took (pl_gauge_sub, from the hyper start) come back.
    a.label('hyper')
    a.w(0x84E2)                # mov.b @(2,r14),r0     side
    a.w(0x600C)                # extu.b r0,r0
    a.movl(2, 'LEVEL')         # mov.l LEVEL,r2
    a.w(0x320C)                # add r0,r2
    a.w(0xE000 | BARS)         # mov #BARS,r0
    a.w(0x00DC)                # mov.b @(r0,r13),r0    bars before the hyper
    a.w(0x6120)                # mov.b @r2,r1          bars now
    a.w(0x3017)                # cmp/gt r1,r0
    a.bf('paid')               # none taken
    a.w(0x2200)                # mov.b r0,@r2          given back
    a.label('paid')
    bra(a, 'off')              # and Custom Combo ends
    a.w(0x0009)                #  nop
    a.word('K344', 0x344)
    a.word('K411', TEAM_NO)
    a.word('KTWO', STRUCT_STEP * 2)
    a.word('KALL', STRUCT_STEP * 6)
    a.long('KEND', STRUCT_BASE + STRUCT_STEP * 6)
    a.long('AUTO', Sym('custom_combo.auto'))
    a.word('KGAP', GAP)
    a.word('K1D0', 0x1D0)
    a.word('K327', 0x327)
    a.word('K1A0', 0x1A0)
    a.word('K348', 0x348)
    a.word('K34E', 0x34E)
    a.word('KATK', ATTACKS)
    a.long('REST', REST)
    a.long('LEVEL', LEVEL)
    a.long('MISC', Sym('custom_combo.state'))
    a.long('FRAME', FRAME)
    a.long('START', Sym('custom_combo.start'))
    a.long('VCPART', Sym('custom_combo.vc_partner'))
    a.long('CHAIN', Sym('custom_combo.chain'))
    a.long('STREND', Sym('custom_combo.string_end'))
    return a.build(), a.relocs


def code_vc_partner():
    """From `refresh` (r14 = character, r13 = slot state; r13, r14, pr pushed): a
    Variable Cross partner in its own frame (another of the side at team_no 0). None for anyone of its
    side (itself, then the structs STRUCT_STEP * 2 and * 4 on), and each slot
    stamped with the frame (second block, VC_SEEN), so the point knows its side is
    in Variable Cross."""
    a = Asm(0x8C000000)
    a.movl(2, 'FRAME')         # mov.l FRAME,r2
    a.w(0x6222)                # mov.l @r2,r2          now
    a.w(0x61E3)                # mov r14,r1
    a.movw(6, 'KTWO')          # mov.w STRUCT_STEP*2,r6
    a.movl(3, 'KEND')          # mov.l STRUCT_END,r3
    a.movw(5, 'KALL')          # mov.w STRUCT_STEP*6,r5
    for k in range(3):
        if k:
            a.w(0x316C)        # add r6,r1             the next of the side
            a.w(0x3132)        # cmp/hs r3,r1
            a.bf(f'vin{k}')
            a.w(0x3158)        # sub r5,r1             past the sixth: round to the first
            a.label(f'vin{k}')
        slot_of(a, 7, 1)       # r7 = its slot offset (uses r0)
        a.movl(0, 'MISC')      # mov.l MISC,r0
        a.w(0x370C)            # add r0,r7
        a.w(0xE000)            # mov #0,r0
        a.w(0x2701)            # mov.w r0,@r7          time left 0
        a.w(0x8072)            # mov.b r0,@(2,r7)      window closed
        a.w(0x7700 | VC_SEEN)  # add #VC_SEEN,r7
        a.w(0x2722)            # mov.l r2,@r7          Variable Cross seen this frame
    pop_return(a)
    a.word('KTWO', STRUCT_STEP * 2)
    a.word('KALL', STRUCT_STEP * 6)
    a.long('KEND', STRUCT_BASE + STRUCT_STEP * 6)
    a.long('MISC', Sym('custom_combo.state'))
    a.long('FRAME', FRAME)
    return a.build(), a.relocs


def code_start():
    """Off: the start command (r14 = character, r13 = slot state; r13, r14, pr pushed)."""
    a = Asm(0x8C000000)
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x6303)                # mov r0,r3
    a.movl(1, 'CHARS')         # mov.l CHARS,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0     picked? (ON or ALT: its default)
    a.w(0x2008)                # tst r0,r0
    a.bt('ret')
    a.w(0x6203)                # mov r0,r2
    a.w(0x6033)                # mov r3,r0
    a.movl(1, 'CMD')           # mov.l CMD,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0     its start command setting
    a.w(0x2008)                # tst r0,r0
    a.bt('dflt')               # none: the default
    a.w(0x6203)                # mov r0,r2
    a.label('dflt')
    start_commands.record_of(a)  # r5 = its record
    slot(a, 6, 'READ')         # r6 = this slot's reader state (uses r0)
    a.movl(0, 'READER')        # mov.l READER,r0
    a.w(0x400B)                # jsr @r0               half circle back + LP+HP?
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('ret')
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    action
    a.w(0x600C)                # extu.b r0,r0
    a.w(0xE120)                # mov #32,r1
    a.w(0x3012)                # cmp/hs r1,r0
    a.bt('ret')
    a.movl(1, 'MASK')          # mov.l MASK,r1
    a.w(0x600B)                # neg r0,r0
    a.w(0x410D)                # shld r0,r1            MASK >> action
    a.w(0x6013)                # mov r1,r0
    a.w(0xC801)                # tst #1,r0
    a.bt('ret')                # hit, block, special, throw, hyper...
    a.w(0x84E2)                # mov.b @(2,r14),r0     side
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'LEVEL')         # mov.l LEVEL,r1
    a.w(0x310C)                # add r0,r1
    a.w(0x6210)                # mov.b @r1,r2          bars
    a.w(0x2228)                # tst r2,r2
    a.bt('ret')                # no bar (the hyper start in `go` spends it)
    slot(a, 5, 'READ')         # r5 = reader state
    a.movl(0, 'CONSUME')       # mov.l CONSUME,r0
    a.w(0x400B)                # jsr @r0               the input is used up
    a.w(0x64E3)                #  mov r14,r4
    a.movl(0, 'GO')            # mov.l GO,r0
    a.w(0x402B)                # jmp @r0               on with the start
    a.w(0x0009)                #  nop
    a.label('ret')
    pop_return(a)
    a.word('K1D0', 0x1D0)
    a.long('READ', Sym('custom_combo.reader'))
    a.long('RECORD', Sym(start_commands.PIECE))
    a.long('READER', READER)
    a.long('MASK', MASK)
    a.long('LEVEL', LEVEL)
    a.long('CONSUME', CONSUME)
    a.long('GO', Sym('custom_combo.go'))
    a.long('CHARS', Sym('custom_combo.chars'))
    a.long('CMD', Sym('custom_combo.command'))
    return a.build(), a.relocs


def code_go():
    """Started (r14 = character, r13 = slot state; r13, r14, pr pushed): the hyper's
    freeze as Speed-Up starts it (tools/speed_up.py code_go), time, aura."""
    a = Asm(0x8C000000)
    a.movw(4, 'KCMDS')         # mov.w 0x364,r4
    a.w(0x34EC)                # add r14,r4
    a.w(0xE500)                # mov #0,r5
    a.movl(0, 'MEMSET')        # mov.l MEMSET,r0
    a.w(0x400B)                # jsr @r0               other command inputs: start over
    a.w(0xE600 | CMDS_LEN)     #  mov #104,r6
    a.movw(0, 'K348')          # mov.w 0x348,r0
    a.w(0xE100)                # mov #0,r1
    a.w(0x0E15)                # mov.w r1,@(r0,r14)    this frame's new presses: none,
    a.w(0x7006)                # add #6,r0             so the punches don't dash or attack
    a.w(0x0E15)                # mov.w r1,@(r0,r14)
    speed_up.mova(a, 'FLASHAT')  # mova FLASHAT,r0
    a.w(0x6503)                # mov r0,r5             flash offset (Speed-Up's)
    a.w(0xE601)                # mov #1,r6             one bar
    a.movl(0, 'HYPER')         # mov.l HYPER_START,r0
    a.w(0x400B)                # jsr @r0               a bar spent; freeze, darkening, flash, voice
    a.w(0x64E3)                #  mov r14,r4
    a.movw(0, 'K249')          # mov.w 0x249,r0
    a.w(0xE100 | speed_up.HOLD)  # mov #HOLD,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    freeze count: a freeze without a hyper
    a.movw(1, 'KDUR')          # mov.w DURATION,r1
    a.w(0x2D11)                # mov.w r1,@r13         time left
    a.w(0xE000)                # mov #0,r0
    a.w(0x80D2)                # mov.b r0,@(2,r13)     window closed
    a.w(0x80D3)                # mov.b r0,@(3,r13)     no hitstop seen
    a.w(0x6103)                # mov r0,r1
    a.w(0xE000 | PENDING)      # mov #PENDING,r0
    a.w(0x0D15)                # mov.w r1,@(r0,r13)    no pending presses
    a.w(0x65D3)                # mov r13,r5            &time left
    a.w(0xE600 | GLOW_COLOR)   # mov #GLOW_COLOR,r6
    a.movl(3, 'GLOW')          # mov.l GLOW,r3
    a.w(0x430B)                # jsr @r3               the aura, until time left is 0
    a.w(0x64E3)                #  mov r14,r4
    strings_of(a, 2, 14)       # r2 = its string state (step 8)
    a.w(0xE000)                # mov #0,r0
    for i in range(STR_SIZE // 4):
        a.w(0x1200 | i)        # mov.l r0,@(4i,r2)    no string, no previous one
    pop_return(a)
    a.word('KCMDS', CMDS)
    a.word('K348', 0x348)
    a.word('K249', speed_up.FREEZE_COUNT)
    a.word('KDUR', DURATION)
    a.long('MEMSET', MEMSET)
    a.long('HYPER', speed_up.HYPER_START)
    a.long('FLASHAT', speed_up.flt(speed_up.FLASH_AT[0]))
    a.long('FLASHAT1', speed_up.flt(speed_up.FLASH_AT[1]))
    a.long('GLOW', GLOW)
    a.long('STRINGS', Sym('custom_combo.strings'))
    return a.build(), a.relocs


def code_chain():
    """A press in the window (r14 = character, r13 = slot state; r13, r14, pr
    pushed; the window already closed): when the game's own chain (0x8C0518A0)
    will take it, leave it to the game; else cancel."""
    a = Asm(0x8C000000)
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    action
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | NORMAL)       # cmp/eq #0x14,r0
    a.bf('cancel')             # a special: only a cancel
    a.movw(0, 'KTABLE')        # mov.w 0x3F4,r0
    a.w(0x05EE)                # mov.l @(r0,r14),r5    the normal's chain table
    a.w(0x2558)                # tst r5,r5
    a.bt('cancel')
    a.movw(0, 'K14A')          # mov.w 0x14A,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0xC820)                # tst #0x20,r0
    a.bf('cancel')             # no chains now
    a.movw(0, 'KCONTACT')      # mov.w 0x19E,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    contact
    a.w(0x2008)                # tst r0,r0
    a.bt('cancel')
    a.movw(0, 'K348')          # mov.w 0x348,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    new presses
    a.w(0x7000 | (HELD_OVER - 0x348))   # add #10,r0
    a.w(0x02ED)                # mov.w @(r0,r14),r2    presses saved through hitstop
    a.w(0x212B)                # or r2,r1
    a.w(0x6013)                # mov r1,r0
    a.w(0xE603)                # mov #3,r6             strongest first, as the game: HK
    a.w(0xC800 | HK)           # tst #HK,r0
    a.bf('pick')
    a.w(0xE601)                # mov #1,r6             HP
    a.movw(2, 'KHP')           # mov.w HP,r2
    a.w(0x2128)                # tst r2,r1
    a.bf('pick')
    a.w(0xE602)                # mov #2,r6             LK
    a.w(0xC800 | LK)           # tst #LK,r0
    a.bf('pick')
    a.w(0xE600)                # mov #0,r6             LP
    a.movw(2, 'KLP')           # mov.w LP,r2
    a.w(0x2128)                # tst r2,r1
    a.bt('cancel')
    a.label('pick')
    a.w(0x6063)                # mov r6,r0
    a.w(0x005C)                # mov.b @(r0,r5),r0     the chain table's entry
    a.w(0x88FF)                # cmp/eq #-1,r0
    a.bt('cancel')             # the chain doesn't allow it
    a.movl(0, 'AIRCHK')        # mov.l AIR_CHECK,r0
    a.w(0x400B)                # jsr @r0               allowed in the air (always on the ground)
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x2008)                # tst r0,r0
    a.bt('cancel')
    pop_return(a)              # the game chains it (the action handler, now or after hitstop)
    a.label('cancel')
    a.movl(0, 'CANCEL')        # mov.l CANCEL,r0
    a.w(0x402B)                # jmp @r0
    a.w(0x0009)                #  nop
    a.word('K1D0', 0x1D0)
    a.word('KTABLE', CHAIN_TABLE)
    a.word('K14A', 0x14A)
    a.word('KCONTACT', CONTACT)
    a.word('K348', 0x348)
    a.word('KHP', HP)
    a.word('KLP', LP)
    a.long('AIRCHK', AIR_CHECK)
    a.long('CANCEL', Sym('custom_combo.cancel'))
    return a.build(), a.relocs


def code_cancel():
    """Cancel the move to neutral (r14 = character, r13 = slot state; r13, r14, pr
    pushed), as Universal Cancel does, keeping this frame's presses for the move
    checks, and for the first frame after hitstop when in it. The string ends."""
    a = Asm(0x8C000000)
    a.movl(0, 'STREND')        # mov.l STREND,r0
    a.w(0x400B)                # jsr @r0               the string ends (step 8)
    a.w(0x0009)                #  nop
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'DASHOK')        # mov.l DASHOK,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0     its setting: a cancel can dash
    a.w(0x2008)                # tst r0,r0
    a.bf('dashok')             # yes: the presses and the dash input as they are
    # No dash (step 7): LP and HP new together would dash; keep HP only.
    a.movw(0, 'K348')          # mov.w 0x348,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    new presses
    a.movw(2, 'KPP')           # mov.w LP+HP,r2
    a.w(0x6313)                # mov r1,r3
    a.w(0x2329)                # and r2,r3
    a.w(0x3320)                # cmp/eq r2,r3
    a.bf('nopp')
    a.movw(2, 'KNOLP')         # mov.w ~LP,r2
    a.w(0x2129)                # and r2,r1
    a.w(0x0E15)                # mov.w r1,@(r0,r14)    +0x348 without LP
    a.w(0x7006)                # add #6,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1
    a.w(0x2129)                # and r2,r1
    a.w(0x0E15)                # mov.w r1,@(r0,r14)    +0x34E without LP
    a.label('nopp')
    a.movw(0, 'KDASH')         # mov.w 0x354,r0
    a.w(0xE100)                # mov #0,r1
    a.w(0x0E16)                # mov.l r1,@(r0,r14)    the dash input's state:
    a.w(0x7004)                # add #4,r0             no tap, no dash due
    a.w(0x0E16)                # mov.l r1,@(r0,r14)
    a.label('dashok')
    a.movw(0, 'K1A0')          # mov.w 0x1A0,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    hitstop
    a.w(0x2118)                # tst r1,r1
    a.bt('free')
    a.movw(0, 'K348')          # mov.w 0x348,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    new presses
    a.movw(2, 'KATK')          # mov.w 0x0360,r2
    a.w(0x2129)                # and r2,r1
    a.w(0xE000 | PENDING)      # mov #PENDING,r0
    a.w(0x0D15)                # mov.w r1,@(r0,r13)    for after the hitstop
    a.label('free')
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x8802)                # cmp/eq #2,r0          airborne
    a.bt('air')
    a.movl(0, 'FACE')          # mov.l FACE,r0
    a.w(0x400B)                # jsr @r0               face the opponent
    a.w(0x64E3)                #  mov r14,r4
    a.w(0xF48D)                # fldi0 fr4
    for off in (92, 96, 104, 108):   # velocity and acceleration
        a.w(0xE000 | off)      # mov #off,r0
        a.w(0xFE47)            # fmov fr4,@(r0,r14)
    a.w(0xE500)                # mov #0,r5             standing idle
    a.movl(0, 'SET_ACTION')    # mov.l SET_ACTION,r0
    bra(a, 'call')
    a.w(0x0009)                #  nop
    a.label('air')
    a.movw(0, 'K201')          # mov.w 0x201,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1
    a.w(0x2118)                # tst r1,r1
    a.bf('fly')                # flying: no super jump flag
    a.movw(0, 'K1FC')          # mov.w 0x1FC,r0
    a.w(0xE102)                # mov #2,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    super jump
    a.label('fly')
    a.movw(0, 'K1D6')          # mov.w 0x1D6,r0
    a.w(0xE100 | AIR_ALLOT)    # mov #17,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    air normals again
    a.movl(0, 'AIR')           # mov.l AIR_NEUTRAL,r0
    a.label('call')
    a.w(0x400B)                # jsr @r0
    a.w(0x64E3)                #  mov r14,r4
    pop_return(a)
    a.word('K1A0', 0x1A0)
    a.word('K348', 0x348)
    a.word('KATK', ATTACKS)
    a.word('KPP', LP | HP)
    a.word('KNOLP', ~LP & 0xFFFF)
    a.word('KDASH', DASH_STATE)
    a.word('K1F9', 0x1F9)
    a.word('K201', 0x201)
    a.word('K1FC', 0x1FC)
    a.word('K1D6', 0x1D6)
    a.long('FACE', FACE)
    a.long('SET_ACTION', SET_ACTION)
    a.long('AIR', AIR_NEUTRAL)
    a.long('DASHOK', Sym('custom_combo.dash'))
    a.long('STREND', Sym('custom_combo.string_end'))
    return a.build(), a.relocs


def code_normal():
    """Entry instead of nml_atck_set (r4 = character): the normal starts, then, while
    Custom Combo is on, it joins the string's checksum (step 8)."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.movl(0, 'NMLSET')        # mov.l NML_SET,r0
    a.w(0x400B)                # jsr @r0               the normal, as it was
    a.w(0x6E43)                #  mov r4,r14
    slot_of(a, 1, 14)          # r1 = its Custom Combo state offset
    a.movl(0, 'STATE')         # mov.l STATE,r0
    a.w(0x001D)                # mov.w @(r0,r1),r0     time left
    a.w(0x2008)                # tst r0,r0
    a.bt('ret')                # Custom Combo is off
    strings_of(a, 2, 14)       # r2 = its string state
    a.w(0x5122)                # mov.l @(8,r2),r1      checksum
    a.w(0x6313)                # mov r1,r3
    a.w(0x4308)                # shll2 r3
    a.w(0x4308)                # shll2 r3
    a.w(0x4300)                # shll r3
    a.w(0x3318)                # sub r1,r3             * 31
    a.movw(0, 'KANIM')         # mov.w 0x158,r0
    a.w(0x00ED)                # mov.w @(r0,r14),r0    the normal's animation
    a.w(0x600D)                # extu.w r0,r0
    a.w(0x330C)                # add r0,r3
    a.w(0x7301)                # add #1,r3
    a.w(0x1232)                # mov.l r3,@(8,r2)
    a.w(0x8423)                # mov.b @(3,r2),r0
    a.w(0x7001)                # add #1,r0
    a.w(0x8023)                # mov.b r0,@(3,r2)      one more normal
    a.label('ret')
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('KANIM', ANIM)
    a.long('NMLSET', NML_SET)
    a.long('STATE', Sym('custom_combo.state'))
    a.long('STRINGS', Sym('custom_combo.strings'))
    return a.build(), a.relocs


def code_tally():
    """From custom_combo_hits.damage, in the hit apply before the stun (r4 victim):
    a hit by the character's own body in a normal, Custom Combo on, adds its stun
    to the string (step 8). A leaf: keeps r4, r5; uses r0-r3, r6."""
    a = Asm(0x8C000000)
    a.movl(1, 'SHADOW')        # mov.l SHADOW,r1
    a.w(0x6110)                # mov.b @r1,r1
    a.w(0x2118)                # tst r1,r1
    a.bf('ret')                # a shadow's hit
    a.movw(0, 'K1B4')          # mov.w 0x1B4,r0
    a.w(0x064E)                # mov.l @(r0,r4),r6     what hit it
    a.w(0x7004)                # add #4,r0
    a.w(0x014E)                # mov.l @(r0,r4),r1     whose attack (+0x1B8)
    a.w(0x3610)                # cmp/eq r1,r6
    a.bf('ret')                # a projectile or other object
    a.w(0x2668)                # tst r6,r6
    a.bt('ret')
    a.movw(0, 'K1D0')          # mov.w 0x1D0,r0
    a.w(0x006C)                # mov.b @(r0,r6),r0     its action
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | NORMAL)       # cmp/eq #0x14,r0
    a.bf('ret')                # not a normal
    slot_of(a, 1, 6)           # r1 = its Custom Combo state offset
    a.movl(0, 'STATE')         # mov.l STATE,r0
    a.w(0x001D)                # mov.w @(r0,r1),r0     time left
    a.w(0x2008)                # tst r0,r0
    a.bt('ret')                # Custom Combo is off
    strings_of(a, 2, 6)        # r2 = its string state
    a.movw(0, 'K1BC')          # mov.w 0x1BC,r0
    a.w(0x034E)                # mov.l @(r0,r4),r3     the hit's data
    a.w(0x8434)                # mov.b @(4,r3),r0      its stun
    a.w(0x630C)                # extu.b r0,r3
    a.w(0x8520)                # mov.w @(0,r2),r0
    a.w(0x303C)                # add r3,r0
    a.w(0x8120)                # mov.w r0,@(0,r2)      the string's stun
    a.w(0x8422)                # mov.b @(2,r2),r0
    a.w(0x2008)                # tst r0,r0
    a.bf('more')               # not the string's first hit
    a.movw(0, 'K1E1')          # mov.w 0x1E1,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0     the opponent's dizzy meter
    a.w(0x8025)                # mov.b r0,@(5,r2)      as the string starts
    a.w(0xE000)                # mov #0,r0
    a.label('more')
    a.w(0x7001)                # add #1,r0
    a.w(0x8022)                # mov.b r0,@(2,r2)      and hits
    a.w(0x1244)                # mov.l r4,@(16,r2)     the opponent
    a.label('ret')
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('K1B4', 0x1B4)
    a.word('K1D0', 0x1D0)
    a.word('K1BC', 0x1BC)
    a.word('K1E1', STUN_CNT)
    a.long('SHADOW', Sym('custom_combo_hits.shadow'))
    a.long('STATE', Sym('custom_combo.state'))
    a.long('STRINGS', Sym('custom_combo.strings'))
    return a.build(), a.relocs


def code_string_end():
    """r14 = character: its string ends; a repeat of the one before costs the
    opponent dizzy (step 8). A leaf: keeps r3, r13, r14; uses r0-r2, r4-r7."""
    a = Asm(0x8C000000)
    a.w(0x2F36)                # mov.l r3,@-r15
    strings_of(a, 2, 14)       # r2 = its string state
    a.w(0x8423)                # mov.b @(3,r2),r0      normals in it
    a.w(0x2008)                # tst r0,r0
    a.bt('out')                # no string
    a.movl(7, 'FRAME')         # mov.l FRAME,r7
    a.w(0x6772)                # mov.l @r7,r7          now
    a.w(0x5322)                # mov.l @(8,r2),r3      its checksum
    a.w(0x8422)                # mov.b @(2,r2),r0      hits
    a.w(0x2008)                # tst r0,r0
    a.bt('nohit')
    a.w(0x5123)                # mov.l @(12,r2),r1     the previous string's
    a.w(0x3310)                # cmp/eq r1,r3
    a.bf('fresh')              # a different string
    a.w(0x5125)                # mov.l @(20,r2),r1     when it ended
    a.w(0x6673)                # mov r7,r6
    a.w(0x3618)                # sub r1,r6
    a.movw(1, 'KGAP')          # mov.w REPEAT_GAP,r1
    a.w(0x3616)                # cmp/hi r1,r6
    a.bt('fresh')              # too long ago: the combo dropped
    a.w(0x8424)                # mov.b @(4,r2),r0      repeat count
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | REPEAT_MAX)   # cmp/eq #REPEAT_MAX,r0
    a.bt('capped')
    a.w(0x7001)                # add #1,r0
    a.label('capped')
    a.w(0x8024)                # mov.b r0,@(4,r2)
    a.w(0x6103)                # mov r0,r1             repeat count
    a.w(0x5524)                # mov.l @(16,r2),r5     the opponent
    a.w(0x2558)                # tst r5,r5
    a.bt('keep')
    a.w(0x6050)                # mov.b @r5,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('keep')               # out of play
    a.movw(0, 'KSTUNNG')       # mov.w 0x1DF,r0
    a.w(0x065C)                # mov.b @(r0,r5),r6     dizzy-proof in this combo
    a.w(0x2668)                # tst r6,r6
    a.bf('keep')
    a.w(0x7001)                # add #1,r0
    a.w(0x065C)                # mov.b @(r0,r5),r6     dizzy-proof timer
    a.w(0x2668)                # tst r6,r6
    a.bf('keep')
    a.w(0x7001)                # add #1,r0
    a.w(0x045C)                # mov.b @(r0,r5),r4     the dizzy meter now
    a.w(0x644C)                # extu.b r4,r4
    a.w(0xE601)                # mov #1,r6
    a.w(0x3467)                # cmp/gt r6,r4
    a.bf('keep')               # at 1 or 0 already
    a.w(0x8425)                # mov.b @(5,r2),r0      the meter as the string started
    a.w(0x660C)                # extu.b r0,r6
    a.w(0x3648)                # sub r4,r6             what the string took from it
    a.w(0x4611)                # cmp/pz r6
    a.bt('took')
    a.w(0xE600)                # mov #0,r6             it went up: reset or dizzied
    a.label('took')
    a.w(0x6063)                # mov r6,r0
    a.w(0x461D)                # shld r1,r6            taken * 2^repeat count
    a.w(0x3608)                # sub r0,r6             less what it took: the extra
    a.w(0x3468)                # sub r6,r4
    a.w(0xE601)                # mov #1,r6
    a.w(0x3647)                # cmp/gt r4,r6
    a.bf('stun')
    a.w(0x6463)                # mov r6,r4             at least 1: the next hit dizzies
    a.label('stun')
    a.movw(0, 'K1E1')          # mov.w 0x1E1,r0
    a.w(0x0544)                # mov.b r4,@(r0,r5)
    a.label('keep')
    bra(a, 'prev')
    a.w(0x0009)                #  nop
    a.label('fresh')
    a.w(0xE000)                # mov #0,r0
    a.w(0x8024)                # mov.b r0,@(4,r2)      repeat count 0
    a.label('prev')
    bra(a, 'reset')
    a.w(0x1233)                #  mov.l r3,@(12,r2)    the previous string: this one
    a.label('nohit')
    a.w(0xE000)                # mov #0,r0
    a.w(0x8024)                # mov.b r0,@(4,r2)      repeat count 0
    a.w(0x1203)                # mov.l r0,@(12,r2)     no previous string (it didn't hit)
    a.label('reset')
    a.w(0x1275)                # mov.l r7,@(20,r2)     when it ended
    a.w(0xE000)                # mov #0,r0
    a.w(0x2202)                # mov.l r0,@r2          stun, hits, normals: none
    a.w(0x1202)                # mov.l r0,@(8,r2)      checksum
    a.label('out')
    a.w(0x63F6)                # mov.l @r15+,r3
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('KGAP', REPEAT_GAP)
    a.word('KSTUNNG', STUN_NG)
    a.word('K1E1', STUN_CNT)
    a.long('FRAME', FRAME)
    a.long('STRINGS', Sym('custom_combo.strings'))
    return a.build(), a.relocs


HEADER = f"""# Custom Combo (Marvelous Mayhem). Generated by tools/custom_combo.py; edit that,
# not this file.
#
# Half circle back + LP+HP for a bar: a hyper's freeze (as Speed-Up's), then for
# {DURATION} frames a normal or special that has hit or been blocked can be
# cancelled into another normal or special by attacking or by a special command;
# the game's own chains come first, and a hyper ends it. An aura while it lasts.
# Picked by character (custom_combo.chars, patches/custom_combo/); shadows per
# character (custom_combo.shadows). Zangief, Doom and M. Bison are left out
# (their hypers use the input). A cancel never dashes, unless the character's
# custom_combo.dash byte is set. Repeating the same string of normals between
# cancels costs the opponent dizzy, more each time in a row. Needs
# speed_up.freeze (patches/flash_freeze.patch). See tools/custom_combo.py for how
# it works."""


def write_features():
    """Custom Combo's block of patches/features.txt. The shadows' projectiles
    (tools/shadow_projectiles.py) are part of the shadows, not a feature of their own:
    their shared patch is in custom_combo.core, and a character's own in
    custom_combo.<character>, for the characters that have one. Both tools call this
    after writing their patches, so the block is right whichever ran last."""
    proj = OUT / 'shadow_projectiles'
    more = {i: f'shadow_projectiles/{char_table.slug(i)}' for i in IDS
            if (proj / f'{char_table.slug(i)}.patch').exists()}
    core = ('custom_combo custom_combo_hits custom_combo_draw'
            + (' shadow_projectiles' if (OUT / 'shadow_projectiles.patch').exists() else '')
            + ' +speed_up.freeze +' + start_commands.CORE)
    char_table.write_features(
        'custom_combo', core, 'custom_combo',
        extra=['# Settings: custom_combo_shadows.<character>=0-3 shadows,',
               '# .<character>_delay=1-32 frames between them, .<character>_cancel=0',
               '# no automatic cancelling and .<character>_dash=1 a cancel can dash',
               '# (tools/custom_combo_shadows.py).',
               'custom_combo_shadows: @custom_combo_shadows +custom_combo.core'],
        old=['custom_combo: custom_combo custom_combo_hits custom_combo_draw +speed_up.freeze',
             '# Custom Combo settings: custom_combo_shadows.shadows=0-3 and .delay=1-30 frames',
             '# (tools/custom_combo_shadows.py); custom_combo_no_cancel: hits open no cancel window.',
             'custom_combo_shadows: @custom_combo_shadows +custom_combo',
             f'{NO_CANCEL}: {NO_CANCEL} +custom_combo'], ids=IDS, more=more)


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    assert d[HOOK - LOAD:HOOK - LOAD + 12] == HOOK_OLD
    assert struct.unpack_from('<I', d, 0x8C0477F4 - LOAD)[0] == HOOK
    assert d[REST - LOAD - 2:REST - LOAD] == HOOK_OLD[-2:]
    assert struct.unpack_from('<I', d, NML_SET_LIT - LOAD)[0] == NML_SET
    assert REPEAT_MAX < 128 and REPEAT_GAP < 0x8000
    pieces = [('custom_combo.refresh', code_refresh(), 'refresh, then the Custom Combo frame: time, contact, cancel'),
              ('custom_combo.vc_partner', code_vc_partner(), 'a Variable Cross partner: none on its side, the frame stamped'),
              ('custom_combo.start', code_start(), 'start command: half circle back + LP+HP, state, bar'),
              ('custom_combo.go', code_go(), 'start: hyper freeze, freeze count, time, aura'),
              ('custom_combo.cancel', code_cancel(), 'cancel the move to neutral, as Universal Cancel'),
              ('custom_combo.chain', code_chain(), "a press the game's own chain takes is left to it"),
              ('custom_combo.normal', code_normal(), 'a normal starts: it joins the string (repeats cost dizzy)'),
              ('custom_combo.tally', code_tally(), "a hit in a normal: its stun joins the string's"),
              ('custom_combo.string_end', code_string_end(), 'a string ends: a repeat costs the opponent dizzy')]
    # mov.l @(1,PC),r0 / jmp @r0 / nop / nop / .long refresh
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN',
                               caves.edit_line(HOOK, HOOK_OLD, '01 d0 2b 40 09 00 09 00 {custom_combo.refresh}',
                                               "input refresh's first 6 instructions -> refresh, then Custom Combo"),
                               caves.edit_line(NML_SET_LIT, d[NML_SET_LIT - LOAD:NML_SET_LIT - LOAD + 4],
                                               '{custom_combo.normal}', 'nml_atck_set -> normal: it, then the string'),
                               '', '# The code and data: pieces the build places in free space (tools/caves.py).']
    for name, (code, relocs), note in pieces:
        L += caves.piece_lines(name, code, relocs, note=note)
    L += caves.piece_lines('custom_combo.command', COMMAND_BYTES,
                           note='a byte a character id: its start command (record number), 0 = its default')
    L += caves.piece_lines('custom_combo.state', bytes(STATE_SIZE),
                           note='per character slot: time left, cancel window, last frame run; '
                                'then pending presses (see the docstring)')
    L += caves.piece_lines('custom_combo.strings', bytes(SLOTS * STR_SIZE),
                           note='per character slot: the string of normals and the one before (repeats cost dizzy)')
    L += caves.piece_lines('custom_combo.reader', bytes(64),
                           note='command reader state, 8 bytes per character slot')
    L += caves.piece_lines('custom_combo.chars', bytes(char_table.SIZE),
                           note='a byte per character id: 1 = Custom Combo, 2 = on back, down, down-back')
    L += caves.piece_lines('custom_combo.shadows', SHADOW_BYTES,
                           note='2 bytes a character id: shadows, frames between them')
    L += caves.piece_lines('custom_combo.auto', CANCEL_BYTES,
                           note='a byte a character id: 1 = automatic cancelling')
    L += caves.piece_lines('custom_combo.dash', DASH_BYTES,
                           note='a byte a character id: 1 = a cancel can dash')
    out = outdir / 'custom_combo.patch'
    out.write_text('\n'.join(L) + '\n')
    if (outdir / f'{NO_CANCEL}.patch').exists():   # now per character (custom_combo_shadows)
        (outdir / f'{NO_CANCEL}.patch').unlink()
    char_table.char_patches('custom_combo', 'custom_combo.chars', 'Custom Combo', 'custom_combo', ids=IDS,
                            values={i: (ALT, 'on, started with back, down, down-back + LP+HP') for i in ALT_IDS})
    write_features()
    sizes = ', '.join(f'{n.split(".")[1]} {len(c)}' for n, (c, _), _ in pieces)
    print(f'wrote {out}: {sizes} bytes of code')


if __name__ == '__main__':
    main()
