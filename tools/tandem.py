"""Tandem Attack (Marvelous Mayhem): writes patches/tandem.patch.

  python tools/tandem.py [OUT]       (OUT defaults to the patch above)

After the Tandem of JoJo's Bizarre Adventure (Capcom, CPS3) for the characters whose Stand
leaves the body: quarter circle back + Stand freezes the fight, the player presses a string
of moves, then the Stand rushes in and does them while the player's character is free to act.

Here: LP + LK + assist 1 (or HP + HK + assist 2) spends COST levels of meter. A team hyper
combo's flash and freeze, and for WINDOW frames the stick and the attack buttons are
recorded. The partner's own assist button, still held HOLD frames after the command or let go and pressed again
in the freeze, adds MORE frames for MORE_COST levels. Or the other assist button does for SWAP_COST levels, and what is
pressed from there is the other partner's part. One of the two, once. Then that assist's partner jumps in from the screen's edge behind the point
character, lands FRONT in front of it (GAP from the opponent if that is nearer) and does the recorded moves in order.
The point
plays on from the controller. It is done on the ground, can cancel a normal attack, and
is refused with the partner knocked out or not free, with too little meter, with a partner on
the screen, in Variable Cross and in Custom Combo. The computer never does it.

The recording is a list of presses, not a film of the pad (JoJo's seems to do the same: five
light, medium, heavy strings fit its 80 frame freeze, too fast to be played back as pressed): each press waits
until the partner can do it (its last move touched the opponent, or is over), so the time
between presses on the ground doesn't count. A press the game doesn't take as a cancel is
done again once the move is over. Up is held until the jump starts, so it cancels a launcher
into a super jump, unless a button is pressed within COMMAND frames of it: then it is part of
a command (a turn of the stick, a charge up) and the button is pressed as the jump takes off.
A press after an attack in a normal jump cancels it if it can and there is height left. If not it is
for the ground, and
comes out as the partner lands, with its stick done in the last LOW dots of the fall. A pause in a normal jump goes on, up to its own
length, until the partner has fallen to LOW dots, so that a jump-in can be timed; in a super jump it
is CAP_AIR frames at most. Time the partner is busy counts as part of a pause.
The stick let go for 15 frames or more ends a motion before it, as it would have for a
player. That takes time, so it is only waited for after a stick that may have begun a motion.
A side held from one press to the next is no walk between them. The press after a dash forward waits until LEAD before the
two touch, or the end of the dash (Blackheart's teleport: always its end). A direction held as the freeze begins is no part of the list until it changes or
a button is pressed. A charge move needs no charge. The assist buttons are not
recorded, so the partner can't call an assist, snap back, counter or start a team move.
Neither the partner nor the point can throw while it lasts. A direction and a heavy button up close
is the normal attack. A command throw or a throw hyper combo doesn't come out and costs nothing: the
partner's list goes on at once. The opponent throws as ever.

The option tandem_timed (patches/tandem_timed.patch, "as timed" on the tandem row) plays the
freeze back as it was pressed instead. The recording starts with the first attack button, up, or second tap of a dash,
that is held once the hyper's flash is over (FLASH frames), or by itself PAUSE frames after the command: the gauge
fills until then, red, and it turning green and a ring of light at the point show the start. The stick's way to that
button is kept, RUNUP frames at most, so a motion comes out. It keeps the stick and the buttons of every frame, on a clock that
starts with the recording and, for the partner, once it has landed. So the wait before the first
press is played too, but for the second partner's part, which starts with its first press to keep
the combo going. Holds, pauses, dashes and delays are kept, and
nothing waits: a press the partner can't use is lost, as in a fight. The same gaps connect as for a
point character (measured: Ken's s.LP to s.HP, c.HP to Tatsumaki, c.HP to a super jump, 11 gaps each).
Everything else here is the same in both.

After a swap each partner does its own part in turn. The second one jumps in once the first one's last move has touched the opponent (a special that a hyper combo may cancel: at once) or is over, and after
a hyper combo once that is over. It lands GAP_NEXT in front of the opponent, about 14 frames after that touch. The
first ends its move and hops out. A part with nothing pressed is left out.

It ends after the last recorded move, when the partner starts a hyper combo (the rest of the
list is dropped, the hyper combo is done to its end and costs its own meter), when the partner
is hit or thrown, or when the point is knocked out or changed. The partner then hops out as
an assist does. No delayed hyper combo can be done while it lasts.

How it works (names are the NAOMI decompilation's; the code is pieces the build places in
free space, tools/caves.py). The partner plays through tools/partner_play.py.

 - `tandem.state`, 32 bytes a side and 32 a side for the parts: laid out in CONSTS below. `tandem.runs`, ROOM bytes a side: entries of the
   stick and buttons (u16, KEY_ bits with left and right as forward and back), its frames (u8) and
   1 if buttons are pressed in it (u8).
 - `tandem.who`: partner_play's hook at each character's frame start, before its input is
   read. For the point with no tandem under way it calls `tandem.activate`. During one, it
   clears delay_flag (+0x3F9), and for the partner calls `tandem.play` and answers 1: it acts.
 - `tandem.activate`: the command, read ahead of every other command of the frame, on pad_sw.now
   (+0x4DC). LP + LK and HP + HK are the game's tag, which needs both on one frame. The three
   buttons may come up to TOGETHER - 1 game frames apart, so a normal attack or a tag that the first
   ones began is undone (`begun`: sp_ok_ck is kept from the first press). On the ground a refused
   command does nothing at all: its buttons are unread until they are let go. Then the checks, the cost and a team hyper combo's start as
   Variable Cross does it, and pad_sw.now (+0x4DC) cleared for this frame, so the
   same press starts nothing else.
 - `tandem.extend`: in the freeze, an assist button pressed or the command's held: its cost, more time and a full gauge.
   `tandem.swap`: the other partner's. The part so far is kept as the other part and a new one begins.
 - `tandem.deal` ends the freeze with the first part, `tandem.next` brings the second partner in,
   `tandem.turn` exchanges the two parts, `tandem.leave` lets the first partner end its move and sends it
   out as team_end_ck would.
 - `tandem.frame`: once a frame through the literal 0x8C043DEC (vital_red_recover, after the
   team changes). In the freeze it calls `tandem.extend` and `tandem.record`, and at its end `tandem.enter`. After
   it, the ends above. Then a team_no partner_play still keeps goes back, and team_w_set.
 - `tandem.play`: the partner's input for this frame, from the list: the S_ steps in CONSTS.
 - `tandem.come`: its way in through the air. `tandem.closing`: whether its dash is still on the way to the opponent.
 - `tandem.landing`: whether a press waits for the partner to land.
 - `tandem.cap`: how long a stick position on the ground is played at most.
 - `tandem.waits`: whether a long pause in a normal jump goes on: down to LOW dots up.
 - `tandem.modes`: the option's `play`, `record` and `pause`, or 0. `tandem_timed.pause` holds off the recording while
   the gauge fills, until `tandem_timed.trim` finds its start, then sets off the ring and glow of the hyper's flash. `tandem_timed.record` keeps a u16 a frame in
   `tandem.runs`, and `tandem_timed.play` hands the partner one a frame. A hyper combo's flash
   stops it, a hit stop doesn't.
 - `tandem.team_end`: team_end_ck (0x8C044A16) sends a partner that stands free out. Not
   while it is a tandem's.
 - `tandem.stop_clr`: pl_hyper_stop_clr (0x8C050FE0), which the flash calls when it is over,
   does nothing in the freeze: the freeze is longer than the flash.
 - `tandem.charge`: com_tame_ck (0x8C055066): a charge is full on its first frame for a
   tandem's partner.
 - `tandem.motion`: com_nml_lever (0x8C054EE2, through com_nml_jmp's entry 0x8C14EB40): the first
   direction of a motion never goes stale while the partner holds it. The game drops it after a
   while and takes it again a frame later, so a down held from a crouching attack could lose the motion.
 - `tandem.refuse`: com_ok (0x8C055920), where a finished command asks if its move may start. No for
   the two and a command in THROWS; for the partner `tandem.play` sees SKIP and goes on to the next press.
 - `tandem.reach`, `tandem.reach2`: pl_catch_ck (0x8C045790) and pl_catch_ck2 (0x8C0457E0), every throw
   box's check: no one in reach for the two.
 - The gauge under the point's vital (Timer_Gauge_Set) shows the time left to press moves,
   then the part of the list that is left.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
import custom_combo  # noqa: E402
import game_files  # noqa: E402
import partner_play as PP  # noqa: E402
from caves import Sym  # noqa: E402
from sh4asm import assemble  # noqa: E402

ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'tandem.patch'
OUT_TIMED = ROOT / 'patches' / 'tandem_timed.patch'

COST = 1                       # meter levels
WINDOW = 135                   # game frames to press moves in: 1.8 seconds (turbo runs 75 a second)
MORE_COST, MORE = 1, 135       # the partner's assist button in the freeze: levels, and the game frames it adds
PAUSE = 45                     # as timed: game frames from the command until the recording starts by itself, while the gauge fills
FLASH = 15                     # and the first of them a press starts it on: the hyper's flash is over
RUNUP = 24                     # the stick's frames before the start that are kept, for a motion
HOLD = 25                      # game frames the command's own assist button is held for the same as another press
SWAP_COST = 2                  # or the other assist button: levels for its partner to go on, and MORE frames
FRONT = 40                     # dots in front of the point the partner lands
GAP = 45                       # and at least this far from the opponent
LEAD = 24                      # in order: dots between the two bodies as the move after a dash begins: it slides on into the hit
BLACKHEART = 0x35              # his dash is a teleport no attack cancels
DASH_MAX = 60                  # game frames the move after a dash waits at most
GAP_NEXT = 35                  # the same after a swap: the opponent still slides back from the last hit
LIMIT = 1200                   # game frames the list may take before the rest is dropped
TRY = 7                        # frames a press has to start its move
JOIN = 3                       # frames apart two presses still count as one
ROOM = 2048                    # bytes of tandem.runs a side: 4 for an entry, one a frame at most
assert (WINDOW + MORE) * 4 <= ROOM
TOGETHER = 6                   # game frames the three buttons may be apart, + 1
SETTLE = 3                     # frames after an as-timed part before its last move is looked at
COMMAND = 6                    # frames from up to a press for the up to be part of a command
CAP_AIR, CAP_DOWN, CAP_NONE, CAP_MOVE = 20, 2, 2, 8     # longest a stick position is played: in the air, down, let go, else
LOW = 64                       # dots up: a longer wait in a normal jump goes on until it falls to here

LOAD = 0x8C010000
VS = 0x8C2895F0                # vs_st +0, ctrl_flag +1, game_stop +6, team_w +0x18, be_cnt +0x34
PL_WORK, PL_SIZE = 0x8C268340, 0x5A4
SCR = 0x8C26A518               # scr_left +0x88, scr_right +0x8C
FRAME_LIT, RED_RECOVER = 0x8C043DEC, 0x8C059582
TEAM_END_CK, TEAM_END_OLD = 0x8C044A16, 'e6 2f d6 2f c6 2f b6 2f a6 2f'
STOP_CLR, STOP_CLR_OLD = 0x8C050FE0, 'e6 2f 43 6e d6 2f 01 ed 3b 92 d3 63'
TAME_CK, TAME_OLD = 0x8C055066, '35 90 e6 2f 4c 03 38 23 11 8d'
COM_OK, COM_OK_OLD = 0x8C055920, 'e6 2f d6 2f 22 4f f8 7f 62 2f 43 6d'
CATCH_CK, CATCH_CK_OLD = 0x8C045790, 'e6 2f 43 6e 2c d4 22 4f 41 84 0c 60'
CATCH_CK2, CATCH_CK2_OLD = 0x8C0457E0, 'e6 2f 43 6e 18 d4 22 4f 41 84 0c 60'
SW_SET = 0x8C04FC20            # pl_sw_set: Custom Combo's jump is here when it is built
CC_JUMP = '01 d0 2b 40'
LEVER_LIT, NML_START, NML_LEVER = 0x8C14EB40, 0x8C054EB0, 0x8C054EE2     # com_nml_jmp[1], [0], its old value

#: the command throws, throw hyper combos too: character, the command record's first word and its
#: move number (com[0], com[2]). A move is here when it takes its hold with a throw box
#: (pl_catch_ck). One that holds off its hit (Omega Red's coil, Siberian Blizzard) is a strike.
#: Not here: Akuma's half circle + HK and Dhalsim's half circle + HP. With no throw in reach the
#: game does the Tatsumaki and the Yoga Flame for them, so both characters do too.
#: The first two only throw in reach as well, and out of it are a jab and the Optic Sweep: the
#: partner passes them over, and the point does what it does out of reach (PARTNER_ONLY).
THROWS = [
    (0x01, 3, 0, 'Zangief: quarter circle back + LP'), (0x06, 5, 13, 'Cyclops: half circle back + punch'),
    (0x01, 4, 3, 'Zangief: Spinning Pile Driver'), (0x01, 5, 4, 'Flying Powerbomb'),
    (0x01, 4, 5, 'Final Atomic Buster'), (0x01, 3, 6, 'Aerial Russian Slam'),
    (0x01, 4, 17, 'Ultra Final Atomic Buster'),
    (0x03, 5, 3, 'Morrigan: Vector Drain'), (0x04, 3, 3, 'Anakaris: Mummy Drop'),
    (0x06, 50, 4, 'Cyclops: Running Neckbreaker'),
    (0x0A, 3, 11, 'Rogue: Power Drain'), (0x0A, 4, 12, 'Screw Piledriver'), (0x0A, 4, 23, 'Shun Goku Satsu'),
    (0x12, 2, 0, 'Hayato: Byakkou Hou'), (0x1E, 4, 8, 'Akuma: Shun Goku Satsu'),
    (0x1F, 5, 3, 'B.B. Hood: Apple for You'), (0x20, 5, 4, 'Felicia: Hell Cat'),
    (0x22, 4, 18, 'Sakura: Shun Goku Satsu'), (0x23, 4, 16, 'Dan: Otoko Michi'),
    (0x24, 3, 3, 'Cammy: Hooligan Combination'), (0x25, 3, 6, 'Dhalsim: Yoga Strike'),
    (0x2D, 5, 2, 'Shuma-Gorath: Devitalization'), (0x31, 3, 3, 'Spiral: Six-hand Grapple'),
    (0x31, 3, 4, 'Metamorphose'),
]
PARTNER_ONLY = 2
#: throws other features add, by the same three numbers (tools/colossus_lift.py)
ADDED_THROWS = [(0x32, 3, 7, 'Colossus: the lift'), (0x32, 3, 8, 'the lift, anti-air')]

PRESSES = 0x8360               # the attack buttons
CONSTS = dict(
    VS=VS, PL_WORK=PL_WORK, PL_SIZE=PL_SIZE, SCR=SCR, RED_RECOVER=RED_RECOVER,
    TEAM_END_REST=TEAM_END_CK + 10, TAME_REST=TAME_CK + 10, TAME_RUN=0x8C055094, STOP_CLR_REST=STOP_CLR + 12,
    COM_OK_REST=COM_OK + 12, CATCH_REST=CATCH_CK + 12, CATCH2_REST=CATCH_CK2 + 12,
    NML_START=NML_START, NML_LEVER=NML_LEVER,
    SP_OK_CK=0x8C0559DA, ACT_ST_SET=0x8C0530D8, COMBO_RESET=0x8C05A2CC, PL_DIR_SET=0x8C05218A,
    PL_CHAR_SET=0x8C034E8C, PL_COLOR_SET=0x8C035162, PL_HYPER_START=0x8C050834,
    HYPER_STOP_SET=0x8C050FA8, PL_GAUGE_SUB=0x8C056F10, TEAM_W_SET=0x8C043EF4,
    TIMER_GAUGE_SET=0x8C0F047C, SW_SET=SW_SET,
    CC_JUMP=struct.unpack('<I', bytes.fromhex(CC_JUMP))[0],
    COST=COST, WINDOW=WINDOW, WINDOW2=WINDOW - 2, MORE=MORE, MORE_COST=MORE_COST, SWAP_COST=SWAP_COST, LIMIT=LIMIT, TRY=TRY, JOIN=JOIN, GAUGE=4, FILLING=0,     # gauge_timer_col_tbl: green, and red in the pause
   
    TOGETHER=TOGETHER, EATEN=8, COMMAND=COMMAND, SETTLE=SETTLE, CAP_AIR=CAP_AIR, CAP_DOWN=CAP_DOWN, CAP_NONE=CAP_NONE, CAP_MOVE=CAP_MOVE,
    KEYS=0xBF60, LEVER=0x3C00, PRESS=PRESSES, SIDES=0x0C00, NOT_UP=0x1C00,
    # tandem.state
    PHASE=0, ACT_KEPT=1, SUB=2, TRIES=3, POINT=4, PARTNER=8, JUMPED=12, ACT0=13, HELD=13, LEFT=14, POS=16,
    COUNT=18, CNT=20, LAST=22, CHAR0=24, START=26, TOTAL=28, SKIP=30,
    DASH=31, DASH_MAX=DASH_MAX, FORWARD=0x0800, BLACKHEART=BLACKHEART,   # in order: the frames of its dash so far; the list's forward
    # in the freeze: the assist buttons held (ASSISTS), SECOND for the second partner, USED, and
    # KEPT while the command's assist button has not been let go
    ASKED=3, SECOND=2, USED=1, KEPT=4, LET_GO=0xFF - 4, STAYS=2 | 4, AT_FIRST=0x90 | 4, HOLD_AT=WINDOW - HOLD,
    ASSISTS=0x90,
    # and SIDE_PARTS bytes on: the list being recorded or played, the partner on its way out, and the
    # other part of a freeze with a swap, if there is one: its partner, list and length
    BASE=0, LEAVING=4, OTHER=8, PLACE=12, LENGTH=16,
    PAUSE=PAUSE, HOLD=HOLD, FLASH=FLASH, WAY=-2 * RUNUP, STARTS=PRESSES | 0x2000,     # the attack buttons and up
    FILL=24, GO=26,             # as timed (s16s): the pause's frames so far, 0 out of it, and 1 once the recording is on
    RING=0x8C0FF8C8, GLOW=0x8C0FF9C4, RISE=100,     # the last two parts of the hyper's flash (r4 &x,y,z), units above the feet
    PUSH=0x7E0,                 # in hit_box_tbl (+0x170): the standing push box, s16s in dots: centre x, half width
    # its phases
    P_NONE=0, P_FREEZE=1, P_ENTER=2, P_LIST=3, P_HYPER=4, P_LAST=5,
    # the list's steps (+SUB)
    S_GATE=0, S_PATH=1, S_WAIT=2, S_TAKEN=3,
    GROUND=2,                   # +TRIES: the press is for the ground
)
#: acts a partner can start anything from: stand, walk, jump, landing (act_land), crouch, turns, dashes, super jump, fly, wall jump, air dash
FREE_ACTS = sum(1 << a for a in (0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 14, 24, 25, 26))
#: acts that show a press was taken: dashes, a normal, a special, fly, air dash, a hyper
TAKEN_ACTS = sum(1 << a for a in (10, 11, 20, 21, 24, 26, 29))
CONSTS.update(FREE_ACTS=FREE_ACTS, TAKEN_ACTS=TAKEN_ACTS)

TRIO1, TRIO2 = 0x02C0, 0x0130    # LP + LK + assist 1, HP + HK + assist 2
DOT_X, DOT_Y = 1.6666666, 2.142857
AIRTIME = 16                   # frames of the jump in: 192 dots down at 9 a frame, + 0.375 a frame


def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


CONSTS.update(POINT_FROM=4 * PARTNER_ONLY, TRIO1=TRIO1, TRIO2=TRIO2, F_EDGE=f32(80 * DOT_X), F_FRONT=f32(FRONT * DOT_X), F_LEAD=f32(LEAD * DOT_X), F_DOT=f32(DOT_X), F_GAP=f32(GAP * DOT_X), F_GAP2=f32(GAP_NEXT * DOT_X), F_LOW=f32(LOW * DOT_Y), F_HIGH=f32(192 * DOT_Y), F_SPD=f32(-9 * DOT_Y),
              F_ACC=f32(-0.375 * DOT_Y), AIRTIME=AIRTIME)

SIDE_STATE = '''mov.b   @(2,{r}),r0         ! pl_no
        and     #1,r0
        shll2   r0
        shll2   r0
        shll    r0
        mov.l   ={{tandem.state}},{d}
        add     r0,{d}'''


SIDE_PARTS = 64                # from a side's tandem.state to its parts


def parts(d, s='r13'):
    """d = where the parts of the state in s are."""
    return f'''mov     {s},{d}
        add     #{SIDE_PARTS},{d}'''


def asm(src):
    return assemble(src, consts=CONSTS)


def code_who():
    return asm('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        ''' + SIDE_STATE.format(r='r14', d='r13') + '''
        ''' + parts('r5') + '''
        mov.l   @(LEAVING,r5),r1
        cmp/eq  r1,r14
        bf      asked
        mov.l   ={tandem.leave},r1
        jsr     @r1
        mov     r14,r4
        bra     out
        nop
    asked:
        mov.b   @(PHASE,r13),r0
        tst     r0,r0
        bf      under
        mov.w   =0x411,r0
        mov.b   @(r0,r14),r0
        tst     r0,r0
        bf      none                ! a partner
        mov.l   ={tandem.activate},r1
        jsr     @r1
        mov     r14,r4
        bra     none
        nop
    under:
        cmp/eq  #P_FREEZE,r0
        bt      none
        mov     #0,r1
        mov.w   =0x3F9,r0
        mov.b   r1,@(r0,r14)        ! delay_flag: no delayed hyper combo
        mov.l   @(PARTNER,r13),r1
        cmp/eq  r1,r14
        bf      none
        mov     r13,r5
        mov.l   ={tandem.modes},r1
        mov.l   @r1,r1
        tst     r1,r1
        bf      timed
        mov.l   ={tandem.play},r1
    timed:
        jsr     @r1
        mov     r14,r4
        bra     out
        nop
    none:
        mov     #0,r0
    out:
        lds.l   @r15+,pr
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    ''')


def cc_state_offset():
    """Where custom_combo.refresh keeps the address of its state (its time left, u16, by slot * 8)."""
    a = custom_combo.code_refresh()
    relocs = a[1] if isinstance(a, tuple) else (a.build(), a.relocs)[1]
    off = [o for o, kind, v in relocs if kind == 'abs' and getattr(v, 'name', str(v)).startswith('custom_combo.state')]
    assert len(off) == 1, relocs
    return off[0]


def code_activate():
    """r4 = the point, r13 = its side's state (kept)."""
    c = dict(CONSTS, CC_OFF=cc_state_offset())
    avail = '''
        mov.b   @r11,r1             ! be_flag
        tst     r1,r1
        bf      no2
        mov.w   =0x420,r0
        mov.w   @(r0,r11),r1        ! vital_new
        cmp/pl  r1
        bf      no2
        mov.w   =0x2A0,r0
        mov.w   @(r0,r11),r1        ! vital_red_wait
        tst     r1,r1
        bf      no2
    '''
    return assemble('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        mov.l   r10,@-r15
        mov.l   r9,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        ''' + SIDE_STATE.format(r='r14', d='r13') + '''
        mov.b   @(2,r14),r0
        and     #1,r0
        shll2   r0
        shll2   r0
        mov.l   ={tandem.com},r12
        add     r0,r12              ! the side's command work
    ! a refused command's buttons stay unread until they are let go
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r1        ! pad_sw.now
        mov.w   @(EATEN,r12),r0
        and     r1,r0
        mov.w   r0,@(EATEN,r12)
        not     r0,r0
        and     r0,r1
        mov.w   =0x4DC,r0
        mov.w   r1,@(r0,r14)
    ! the buttons pressed on this frame
        mov.w   =0x34A,r0
        mov.w   @(r0,r14),r10       ! pl_sw_new, the last frame's
        not     r10,r10
        and     r1,r10
        mov     r12,r11
        mov.w   =TRIO1,r9
    ! one of the two sets of three: r11 = its work (frames left, could it be done at the first press, the presses)
    trio:
        mov.b   @r11,r1
        tst     r1,r1
        bt      shut
        add     #-1,r1
        mov.b   r1,@r11
    shut:
        tst     r9,r10
        bt      nextset
        tst     r1,r1
        bf      open
        mov.l   =SP_OK_CK,r1
        jsr     @r1
        mov     r14,r4
        mov.b   r0,@(1,r11)
        mov     #TOGETHER,r1
        mov.b   r1,@r11
        mov     #0,r0
        mov.w   r0,@(2,r11)
    open:
        mov.w   @(2,r11),r0
        mov     r10,r1
        and     r9,r1
        or      r1,r0
        mov.w   r0,@(2,r11)
        cmp/eq  r0,r9
        bt      command
    nextset:
        mov.w   =TRIO1,r0
        cmp/eq  r0,r9
        bf      toquit
        mov.w   =TRIO2,r9
        bra     trio
        add     #4,r11
    toquit:
        bra     no
        nop
    command:
        mov     #0,r1
        mov.b   r1,@r11
        mov.b   @(1,r11),r0
        extu.b  r0,r10              ! r10 = it could be done at the first press
        mov.b   @(5,r14),r0         ! routine_1
        tst     r0,r0
        bf      toquit
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0        ! pl_stance: on the ground
        cmp/eq  #2,r0
        bt      toquit
        bra     may
        nop
        .pool
    may:
    ! may it be done?
        mov.w   =0x525,r0
        mov.b   @(r0,r14),r0        ! cpu_flag
        tst     r0,r0
        bf      no1
        mov.l   =VS,r1
        mov.b   @r1,r0              ! vs_st
        cmp/eq  #4,r0
        bf      no1
        mov.b   @(1,r1),r0          ! ctrl_flag: no input, or walking only
        tst     #6,r0
        bf      no1
        mov.w   =0x1F1,r0
        mov.b   @(r0,r14),r0        ! team_ng_timer
        tst     r0,r0
        bf      no1
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0        ! act_st: not blocking
        cmp/eq  #18,r0
        bt      no1
        cmp/eq  #19,r0
        bt      no1
        mov.w   =0x327,r0
        mov.b   @(r0,r14),r0        ! hyper_bg: Variable Cross
        cmp/eq  #4,r0
        bt      no1
        mov.b   @(2,r14),r0
        and     #1,r0
        mov.l   =VS,r1
        add     #0x34,r1
        mov.b   @(r0,r1),r0         ! be_cnt: no partner on the screen
        mov     #1,r1
        cmp/gt  r1,r0
        bf      alone
    no1:
        bra     refuse
        nop
        .pool
    alone:
    ! the opponent's assist_dm_cnt: no partner can be called, as for an assist
        mov.b   @(2,r14),r0
        and     #1,r0
        xor     #1,r0
        shll2   r0
        mov     r0,r1
        add     r0,r0
        add     r1,r0
        mov.l   =VS,r1
        add     #0x18,r1
        add     r0,r1
        mov     #3,r2
    dm:
        mov.l   @r1+,r3
        mov.w   =0x277,r0
        mov.b   @(r0,r3),r0
        tst     r0,r0
        bf      no2
        dt      r2
        bf      dm
    ! Custom Combo, if this build has it
        mov.l   =SW_SET,r1
        mov.l   @r1,r2
        mov.l   =CC_JUMP,r3
        cmp/eq  r2,r3
        bf      nocc
        mov.l   @(8,r1),r1          ! custom_combo.refresh
        mov.w   =CC_OFF,r0
        mov.l   @(r0,r1),r1         ! its state
        mov     r14,r0
        shlr8   r0
        shlr2   r0
        and     #7,r0
        shll2   r0
        shll    r0
        mov.w   @(r0,r1),r0         ! the time left
        tst     r0,r0
        bf      no2
    nocc:
    ! the partner: assist 1 the first, assist 2 the second
        mov.b   @(2,r14),r0
        and     #1,r0
        shll2   r0
        mov     r0,r1
        add     r0,r0
        add     r1,r0
        mov.l   =VS,r2
        add     #0x18,r2
        add     r0,r2
        mov.l   @(4,r2),r11
        mov     r9,r0               ! the command's assist button
        tst     #0x80,r0
        bf      first
        mov.l   @(8,r2),r11
    first:
    ''' + avail + '''
        mov.w   =0x40C,r0
        mov.l   @(r0,r14),r1
        mov.b   @r1,r1              ! gauge_level
        mov     #COST,r2
        cmp/ge  r2,r1
        bf      no2
        mov.l   =SP_OK_CK,r1
        jsr     @r1
        mov     r14,r4
        extu.b  r0,r0
        tst     r0,r0
        bf      go
        tst     r10,r10
        bt      no2
    ! no, but it could be at the first of the three buttons: they made a normal attack or a tag begin
        bsr     begun
        nop
        tst     r0,r0
        bf      go
    no2:
        bra     refuse
        nop
        .pool
    ! a normal attack or a tag that has just begun is undone: the point stands. r0 = 1 if so
    begun:
        sts.l   pr,@-r15
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #20,r0
        bt      undo
        cmp/eq  #28,r0
        bt      undo
        bra     begunout
        mov     #0,r0
    undo:
        mov     r14,r4
        mov.l   =ACT_ST_SET,r1
        jsr     @r1
        mov     #0,r5
        mov     #0,r0
        mov.b   r0,@(6,r14)
        mov.b   r0,@(7,r14)
        mov     r14,r4
        mov     #0,r5
        mov.l   =PL_CHAR_SET,r1
        jsr     @r1
        mov     #0,r6
        mov     #1,r0
    begunout:
        lds.l   @r15+,pr
        rts
        nop
    ! refused: the three buttons do nothing else, and a tag two of them began is undone
    refuse:
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r1
        mov     r1,r0
        and     r9,r0
        mov.w   r0,@(EATEN,r12)
        not     r9,r2
        and     r2,r1
        mov.w   =0x4DC,r0
        mov.w   r1,@(r0,r14)
        mov     #0,r1
        mov.w   =0x24A,r0
        mov.w   r1,@(r0,r14)        ! assist_timer
        mov.w   =0x25A,r0
        mov.w   r1,@(r0,r14)        ! change_timer
        tst     r10,r10
        bt      refused
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #28,r0
        bf      refused
        bsr     begun
        nop
    refused:
        bra     no
        nop
        .pool
    go:
        mov.l   =PL_GAUGE_SUB,r1
        mov     r14,r4
        jsr     @r1
        mov     #COST,r5
    ! the portraits of the two, and a team hyper combo's flash and freeze
        mov.w   =0x1A4,r0
        mov.b   @(r0,r14),r1        ! work_no
        mov.b   @(r0,r11),r2
        shlr    r1
        shlr    r2
        mov     #1,r3
        shld    r1,r3
        mov     #1,r1
        shld    r2,r1
        or      r1,r3
        mov.w   =0x329,r0
        mov.b   r3,@(r0,r14)        ! hyper_team_bit
        mov     #2,r1
        mov.w   =0x259,r0
        mov.b   r1,@(r0,r14)        ! v_combi_cnt
        mov.w   =0x255,r0
        mov.b   @(r0,r14),r10       ! team_type, kept
        mov     #4,r1
        mov.b   r1,@(r0,r14)
        mova    =OFS,r0
        mov     r0,r5
        mov.l   =PL_HYPER_START,r1
        mov     r14,r4
        jsr     @r1
        mov     #0,r6
        mov.w   =0x255,r0
        mov.b   r10,@(r0,r14)
        mov     #0,r1
        mov.w   =0x254,r0
        mov.b   r1,@(r0,r14)        ! change_req
        mov.l   =HYPER_STOP_SET,r1
        jsr     @r1
        mov     r14,r4
        mov     #0,r1
        mov.w   =0x24A,r0
        mov.w   r1,@(r0,r14)        ! assist_timer
        mov.w   =0x25A,r0
        mov.w   r1,@(r0,r14)        ! change_timer
    ! this frame's input: none. What is held now is no press in the recording
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r2
        mov.w   r1,@(r0,r14)
        mov     r2,r0
        mov.w   r0,@(LAST,r13)
        mov     #DASH,r0
        mov.b   r1,@(r0,r13)
        mov.l   ={tandem.open},r1
        jsr     @r1
        nop
    ! the side's state
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        mov.b   r0,@(ACT_KEPT,r13)
        mov.l   r14,@(POINT,r13)
        mov.l   r11,@(PARTNER,r13)
        mov.w   =WINDOW,r0
        mov.w   r0,@(LEFT,r13)
        mov     #0,r0
        mov.w   r0,@(POS,r13)
        mov.w   r0,@(COUNT,r13)
        mov.w   r0,@(CNT,r13)
        mov.w   r0,@(START,r13)
        mov.w   r0,@(TOTAL,r13)
        mov.b   r0,@(SUB,r13)
        mov.b   r0,@(JUMPED,r13)
        mov     #P_FREEZE,r0
        mov.b   r0,@(PHASE,r13)
        mov.b   r0,@(HELD,r13)
        mov     r9,r0
        tst     #0x80,r0            ! assist 1 or 2
        movt    r0
        shll    r0                  ! SECOND
        or      #AT_FIRST,r0        ! the command's assist button is no press until it is let go or held for HOLD
        mov.b   r0,@(ASKED,r13)
        mov.l   ={tandem.modes},r1
        mov.l   @(8,r1),r1
        tst     r1,r1
        bf      no                  ! the pause has its own gauge
        mov     r14,r4
        mov     r13,r5
        add     #LEFT,r5
        mov.l   =TIMER_GAUGE_SET,r1
        jsr     @r1
        mov     #GAUGE,r6
    no:
        lds.l   @r15+,pr
        mov.l   @r15+,r9
        mov.l   @r15+,r10
        mov.l   @r15+,r11
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
        .pool
        .align
        .long   OFS, 0
        .long   OFS1, F_OFSY
        .long   OFS2, 0
    ''', consts=dict(c, F_OFSY=f32(64 * DOT_Y)))


def data_words(label, words):
    """A 4-aligned table of 16-bit words, as .long lines."""
    assert len(words) % 2 == 0
    return '\n'.join(f'        .long   {label if i == 0 else f"{label}{i}"}, {words[i] | words[i + 1] << 16}'
                     for i in range(0, len(words), 2))


def code_frame():
    return asm('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        mov.l   r10,@-r15
        sts.l   pr,@-r15
        mov     #0,r12              ! side
        mov.l   ={tandem.state},r13
    side:
        mov.b   @(PHASE,r13),r0
        tst     r0,r0
        bf      under
        bra     next
        nop
    under:
        mov.l   @(POINT,r13),r14
        mov.l   @(PARTNER,r13),r11
        cmp/eq  #P_FREEZE,r0
        bf      played
        mov.l   ={tandem.modes},r1
        mov.l   @(8,r1),r1
        tst     r1,r1
        bt      usual
        mov     r14,r4
        jsr     @r1
        mov     r13,r5
        tst     r0,r0
        bt      reading
        bra     held                ! not recording yet
        nop
    ! the freeze. Its first two frames still see the pad cleared by the command
    usual:
        mov.b   @(ASKED,r13),r0
        tst     #USED,r0
        bf      reading
        mov.w   @(LEFT,r13),r0
        mov.w   =WINDOW2,r1
        cmp/gt  r1,r0
        bt      held
    reading:
        mov.l   ={tandem.extend},r1
        mov     r14,r4
        jsr     @r1
        mov     r13,r5
        mov.l   ={tandem.modes},r1
        mov.l   @(4,r1),r1
        tst     r1,r1
        bf      timed
        mov.l   ={tandem.record},r1
    timed:
        mov     r14,r4
        jsr     @r1
        mov     r13,r5
    held:
        mov.w   =0x1D0,r0
        mov     #29,r1
        mov.b   r1,@(r0,r14)        ! act_st = N_SUPER holds the stop
        mov.w   =0x249,r0
        mov     #100,r1
        mov.b   r1,@(r0,r14)        ! hyper_stop_timer
        add     #-1,r0
        mov     #1,r1
        shld    r12,r1
        mov.b   r1,@(r0,r14)        ! hyper_stop_flag
        mov.w   @(LEFT,r13),r0
        add     #-1,r0
        mov.w   r0,@(LEFT,r13)
        tst     r0,r0
        bf      tonext
        mov.b   r0,@(TRIES,r13)     ! ASKED until now
        mov.b   @(ACT_KEPT,r13),r0
        mov     r0,r1
        mov.w   =0x1D0,r0
        mov.b   r1,@(r0,r14)
        mov     #1,r1
        mov.w   =0x249,r0
        mov.b   r1,@(r0,r14)        ! the stop ends next frame
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r1
        mov.w   =0x340,r0
        mov.w   r1,@(r0,r14)        ! pl_new_lvbt: what is held is no press for the point
        mov.l   ={tandem.deal},r1
        mov     r14,r4
        jsr     @r1
        nop
        bra     gauge
        nop
    tonext:
        bra     next
        nop
        .pool
    played:
        mov.l   =VS,r10
        mov.b   @r10,r0             ! vs_st
        cmp/eq  #4,r0
        bf      over
        mov     r12,r0
        shll2   r0
        mov     r0,r1
        add     r0,r0
        add     r1,r0
        add     #0x18,r0
        mov.l   @(r0,r10),r1        ! the side's point
        cmp/eq  r1,r14
        bf      over
        mov.w   =0x420,r0
        mov.w   @(r0,r14),r1
        cmp/pl  r1
        bf      over
        mov.w   @(r0,r11),r1
        cmp/pl  r1
        bf      over
        mov.b   @r11,r0             ! be_flag
        tst     r0,r0
        bt      over
    ! a hyper combo by the partner: the list ends
        mov.w   =0x1D0,r0
        mov.b   @(r0,r11),r0
        cmp/eq  #29,r0
        bf      left
        mov.w   =0x248,r0
        mov.b   @(r0,r11),r1        ! hyper_stop_flag
        mov.w   =0x327,r0
        mov.b   @(r0,r11),r0        ! hyper_bg
        or      r1,r0
        tst     r0,r0
        bt      left
        mov     #P_HYPER,r0
        mov.b   r0,@(PHASE,r13)
        mov     #0,r0
        bra     setleft
        nop
    left:
        mov.b   @(PHASE,r13),r0
        mov     #P_LAST,r1
        cmp/eq  r0,r1
        bt      onward
        cmp/eq  #P_HYPER,r0
        bf      stays
    onward:                         ! is there a part after this one?
        mov.l   ={tandem.next},r1
        mov     r14,r4
        jsr     @r1
        nop
    stays:
        mov.b   @(PHASE,r13),r0
        mov     #P_LAST,r1
        cmp/eq  r0,r1
        bt      zero
        cmp/eq  #P_HYPER,r0
        bt      zero
        mov.w   @(COUNT,r13),r0
        mov     r0,r1
        mov.w   @(POS,r13),r0
        sub     r0,r1
        bra     setleft
        mov     r1,r0
    zero:
        mov     #0,r0
    setleft:
        bra     next
        mov.w   r0,@(LEFT,r13)
    over:
        mov     #0,r1
        mov.w   =0x248,r0
        mov.b   r1,@(r0,r11)
        mov     #0,r0
        mov.b   r0,@(PHASE,r13)
        bra     next
        mov.w   r0,@(LEFT,r13)
    gauge:
        mov.w   @(LEFT,r13),r0
        tst     r0,r0
        bt      next
        mov     r14,r4
        mov     r13,r5
        add     #LEFT,r5
        mov.l   =TIMER_GAUGE_SET,r1
        jsr     @r1
        mov     #GAUGE,r6
    next:
        mov.l   ={tandem.gone},r1
        jsr     @r1
        nop
        add     #32,r13
        add     #1,r12
        mov     r12,r0
        cmp/eq  #2,r0
        bt      mend
        bra     side
        nop
    ! a team_no partner_play still keeps (the frame ended early) goes back
    mend:
        mov.l   =PL_WORK,r14
        mov.l   ={partner_play.saved},r13
        mov     #6,r12
        mov     #0,r11
    each:
        mov     r14,r0
        shlr8   r0
        shlr    r0
        and     #15,r0
        mov.b   @(r0,r13),r1
        tst     r1,r1
        bt      fine
        mov     #0,r2
        mov.b   r2,@(r0,r13)
        mov.w   =0x411,r0
        mov.b   r1,@(r0,r14)
        mov     #1,r11
    fine:
        mov.w   =PL_SIZE,r0
        add     r0,r14
        dt      r12
        bf      each
        tst     r11,r11
        bt      done
        mov.l   =TEAM_W_SET,r1
        jsr     @r1
        nop
    done:
        lds.l   @r15+,pr
        mov.l   @r15+,r10
        mov.l   @r15+,r11
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        mov.l   @r15+,r14
        mov.l   =RED_RECOVER,r1
        jmp     @r1
        nop
    ''')


def runs(state):
    """r7 = the list being recorded or played."""
    return parts('r7', state) + '''
        mov.l   @(BASE,r7),r7
'''


def code_extend():
    """r4 = the point, r5 = the state: an assist button pressed in the freeze makes it MORE frames longer,
    once. The partner's own, or the command's press of it held for HOLD frames: for MORE_COST levels. The other's: `tandem.swap`. With too little meter it
    does nothing, and is not used up."""
    return asm('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov     r5,r13
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r0        ! pad_sw.now
        and     #ASSISTS,r0
        mov     r0,r1
        mov.b   @(ASKED,r13),r0
        tst     #USED,r0
        bf      no
        not     r0,r2
        and     r1,r2               ! r2 = pressed on this frame
        and     #STAYS,r0
        or      r1,r0
        mov.b   r0,@(ASKED,r13)
        tst     #SECOND,r0
        bt      first
        shll2   r1                  ! assist 2 where assist 1 is
        shll    r1
        shll2   r2
        shll    r2
    first:
        mov     r1,r0
        tst     #0x80,r0
        mov.b   @(ASKED,r13),r0
        bf      down
        and     #LET_GO,r0
        mov.b   r0,@(ASKED,r13)
    down:
        tst     #KEPT,r0
        bt      pressed
        ''' + parts('r3') + '''
        mov.w   @(FILL,r3),r0
        cmp/eq  #HOLD,r0            ! held since the command: as if pressed again
        bt      own
        mov.w   @(LEFT,r13),r0
        cmp/eq  #HOLD_AT,r0
        bt      own
    pressed:
        tst     r2,r2
        bt      no
        mov     r2,r0
        tst     #0x80,r0
        bf      own
        mov.l   ={tandem.swap},r1   ! the other's
        jsr     @r1
        nop
        tst     r0,r0
        bt      no
        bra     longer
        nop
    own:
        mov     #MORE_COST,r2
        mov.w   =0x40C,r0
        mov.l   @(r0,r14),r1
        mov.b   @r1,r1              ! gauge_level
        cmp/ge  r2,r1
        bf      no
        mov.l   =PL_GAUGE_SUB,r1
        mov     r14,r4
        jsr     @r1
        mov     r2,r5
    longer:
        mov     #USED,r0
        mov.b   r0,@(ASKED,r13)
        mov.w   @(LEFT,r13),r0
        mov.w   =MORE,r1
        add     r1,r0
        mov.w   r0,@(LEFT,r13)
        ''' + parts('r3') + '''
        mov.w   @(FILL,r3),r0
        tst     r0,r0
        bf      no                  ! still filling
        mov     r14,r4              ! the gauge starts full again
        mov     r13,r5
        add     #LEFT,r5
        mov.l   =TIMER_GAUGE_SET,r1
        jsr     @r1
        mov     #GAUGE,r6
    no:
        lds.l   @r15+,pr
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    ''')


def code_open():
    """r13 = the state (kept), as a tandem begins: its list, and no other part."""
    return asm('''
        ''' + parts('r2') + '''
        mov.l   ={tandem.state},r0
        mov     r13,r1
        sub     r0,r1               ! the side * 32
        shll2   r1
        shll2   r1
        shll2   r1                  ! * ROOM
        mov.l   ={tandem.runs},r0
        add     r0,r1
        mov.l   r1,@(BASE,r2)
        mov     #0,r0
        mov.l   r0,@(LEAVING,r2)
        mov.l   r0,@(FILL,r2)       ! and GO
        rts
        mov.l   r0,@(OTHER,r2)
    ''')


def code_swap():
    """r14 = the point, r13 = the state, in the freeze: the other partner's assist button. For SWAP_COST levels
    what is pressed from here is that partner's part, on the list after the first one's. r0 = 1 if so, 0
    if it does nothing: too little meter, or a partner that is knocked out or not free."""
    return asm('''
        mov.l   r11,@-r15
        sts.l   pr,@-r15
        mov.w   =0x40C,r0
        mov.l   @(r0,r14),r1
        mov.b   @r1,r1              ! gauge_level
        mov     #SWAP_COST,r2
        cmp/ge  r2,r1
        bf      no
        mov.b   @(2,r14),r0
        and     #1,r0
        shll2   r0
        mov     r0,r1
        add     r0,r0
        add     r1,r0
        mov.l   =VS,r2
        add     #0x18,r2
        add     r0,r2
        mov.l   @(4,r2),r3
        mov.b   @(ASKED,r13),r0
        tst     #SECOND,r0
        bf      other
        mov.l   @(8,r2),r3
    other:                          ! r3 = the other partner
        mov.b   @r3,r1              ! be_flag
        tst     r1,r1
        bf      no
        mov.w   =0x420,r0
        mov.w   @(r0,r3),r1         ! vital_new
        cmp/pl  r1
        bf      no
        mov.w   =0x2A0,r0
        mov.w   @(r0,r3),r1         ! vital_red_wait
        tst     r1,r1
        bt      may
    no:
        bra     out
        mov     #0,r0
    may:
        ''' + parts('r11') + '''
        mov.w   @(COUNT,r13),r0
        mov     r0,r1               ! r1 = the first part's length
        mov.l   @(BASE,r11),r2
        mov.l   r2,@(PLACE,r11)
        mov.l   ={tandem.modes},r0
        mov.l   @r0,r0
        tst     r0,r0
        bt      entries
        add     r1,r2               ! as timed: 2 bytes a frame, to the last that has any
        bra     sized
        add     r1,r2
    entries:
        mov     r1,r0
        shll2   r0
        add     r0,r2
    trim:                           ! the stick after its last press leads nowhere
        tst     r1,r1
        bt      sized
        mov     r2,r0
        add     #-4,r0
        mov.b   @(3,r0),r0
        tst     r0,r0
        bf      sized
        add     #-4,r2
        bra     trim
        add     #-1,r1
    sized:
        tst     r1,r1
        bt      empty               ! nothing pressed: no first part
        mov.l   r1,@(LENGTH,r11)
        mov.l   r2,@(BASE,r11)
        mov.l   @(PARTNER,r13),r0
        mov.l   r0,@(OTHER,r11)
    empty:
        mov.l   r3,@(PARTNER,r13)
        mov     #0,r0
        mov.w   r0,@(COUNT,r13)
        mov.w   r0,@(CNT,r13)
        mov.w   r0,@(START,r13)
        mov     #P_FREEZE,r0
        mov.b   r0,@(HELD,r13)
        mov.l   =PL_GAUGE_SUB,r1
        mov     r14,r4
        jsr     @r1
        mov     #SWAP_COST,r5
        mov     #1,r0
    out:
        lds.l   @r15+,pr
        rts
        mov.l   @r15+,r11
    ''')


def code_deal():
    """r4 = the point, r13 = the state (kept), as the freeze ends: the first partner comes in."""
    return asm('''
        mov.l   r4,@-r15
        sts.l   pr,@-r15
        ''' + parts('r2') + '''
        mov.l   @(OTHER,r2),r1
        tst     r1,r1
        bt      one
        mov.l   ={tandem.turn},r1
        jsr     @r1
        nop
        mov.l   @(LENGTH,r2),r1
        tst     r1,r1
        bf      one
        mov.l   r1,@(OTHER,r2)      ! nothing pressed after the swap: the first part alone
    one:
        lds.l   @r15+,pr
        mov.l   @r15+,r4
        mov.l   ={tandem.enter},r1
        jmp     @r1
        mov     r13,r5
    ''')


def code_turn():
    """r13 = the state: the other part is the one to play, and this one the other. r2 = the parts. Uses r0, r1, r3."""
    return asm('''
        ''' + parts('r2') + '''
        mov.l   @(OTHER,r2),r1
        mov.l   @(PARTNER,r13),r3
        mov.l   r1,@(PARTNER,r13)
        mov.l   r3,@(OTHER,r2)
        mov.l   @(PLACE,r2),r1
        mov.l   @(BASE,r2),r3
        mov.l   r1,@(BASE,r2)
        mov.l   r3,@(PLACE,r2)
        mov.w   @(COUNT,r13),r0
        mov     r0,r3
        mov.l   @(LENGTH,r2),r0
        mov.w   r0,@(COUNT,r13)
        mov.l   r3,@(LENGTH,r2)
        mov     #0,r0
        mov.w   r0,@(POS,r13)
        mov.w   r0,@(CNT,r13)
        mov.b   r0,@(SUB,r13)
        mov.b   r0,@(TRIES,r13)
        mov.b   r0,@(JUMPED,r13)
        mov     #SKIP,r1
        add     r13,r1
        rts
        mov.b   r0,@r1
    ''')


def code_next():
    """r4 = the point, r13 = the state (kept), in a part's last move or its hyper combo: with a part after
    it, that partner jumps in once the move has touched the opponent or is over, after a hyper combo
    once it is over. The one before ends its move and leaves (tandem.leave)."""
    return asm('''
        mov.l   r14,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        sts.l   pr,@-r15
        mov     r4,r12
        ''' + parts('r11') + '''
        mov.l   @(OTHER,r11),r1
        tst     r1,r1
        bt      out                 ! none
        mov.b   @r1,r1              ! be_flag
        tst     r1,r1
        bf      out
        mov.l   =VS,r1
        mov.b   @(6,r1),r0          ! game_stop
        tst     r0,r0
        bf      out
        mov.l   @(PARTNER,r13),r14
        mov.b   @(PHASE,r13),r0
        cmp/eq  #P_HYPER,r0
        bt      look
        mov.w   @(CNT,r13),r0       ! SETTLE frames, hit stop not counted
        tst     r0,r0
        bt      look
        mov     r0,r1
        mov.w   =0x1A0,r0
        mov.b   @(r0,r14),r0        ! hit_stop
        tst     r0,r0
        bf      out
        mov     r1,r0
        add     #-1,r0
        bra     out
        mov.w   r0,@(CNT,r13)
    look:
        mov.l   ={tandem.ready},r1
        jsr     @r1
        nop
        tst     r0,r0
        bt      out
        cmp/eq  #2,r0
        bt      over
        mov.b   @(PHASE,r13),r0
        cmp/eq  #P_HYPER,r0
        bt      out
    over:
        mov.l   ={tandem.turn},r1
        jsr     @r1
        nop
        mov.l   r14,@(LEAVING,r11)
        mov     #0,r0
        mov.l   r0,@(OTHER,r11)
        mov.l   ={tandem.enter},r1
        mov     r12,r4
        jsr     @r1
        mov     r13,r5
        mov     r12,r4
        mov     r13,r5
        add     #LEFT,r5
        mov.l   =TIMER_GAUGE_SET,r1
        jsr     @r1
        mov     #GAUGE,r6
    out:
        lds.l   @r15+,pr
        mov.l   @r15+,r11
        mov.l   @r15+,r12
        rts
        mov.l   @r15+,r14
    ''')


def code_leave():
    """r4 = a partner whose part is over, r5 = its side's parts: r0 = 1 it still acts, with nothing
    pressed, to the end of its last move. Then 0, and once it stands it hops out, as team_end_ck has it do."""
    return asm('''
        mov     #0,r1
        mov.b   @(5,r4),r0          ! routine_1: thrown or hit
        tst     r0,r0
        bf      free
        mov.w   =0x420,r0
        mov.w   @(r0,r4),r2
        cmp/pl  r2
        bf      free
        mov.w   =0x1D0,r0
        mov.b   @(r0,r4),r0
        cmp/eq  #20,r0
        bt      acts
        cmp/eq  #21,r0
        bt      acts
        cmp/eq  #29,r0
        bt      acts
        cmp/eq  #34,r0
        bt      acts
        cmp/eq  #28,r0              ! on its way
        bt      free
        cmp/eq  #23,r0              ! down
        bt      free
        mov.w   =0x1F9,r0
        mov.b   @(r0,r4),r0
        cmp/eq  #2,r0
        bt      free                ! in the air
        mov.l   r14,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov.w   =0x248,r0
        mov.b   r1,@(r0,r14)        ! hyper_stop_flag
        mov.w   =0x19D,r0
        mov.b   r1,@(r0,r14)        ! dm_flag
        mov     #3,r2
        mov.w   =0x1ED,r0
        mov.b   r2,@(r0,r14)        ! catch_ng_timer
        mov     #2,r2
        mov.w   =0x256,r0
        mov.b   r2,@(r0,r14)        ! change_type
        mov.l   =ACT_ST_SET,r1
        jsr     @r1
        mov     #28,r5
        mov     #0,r0
        mov.b   r0,@(6,r14)
        mov.b   r0,@(7,r14)
        mov.l   =COMBO_RESET,r1
        jsr     @r1
        mov     r14,r4
        lds.l   @r15+,pr
        mov.l   @r15+,r14
    free:
        rts
        mov     #0,r0
    acts:
        mov.w   =0x4DC,r0
        mov.w   r1,@(r0,r4)
        rts
        mov     #1,r0
    ''')


def code_gone():
    """r13 = a side's state, each frame: the one on its way out is forgotten once it is off the screen, or
    the fight is over."""
    return asm('''
        ''' + parts('r2') + '''
        mov.l   @(LEAVING,r2),r1
        tst     r1,r1
        bt      no
        mov.b   @r1,r0              ! be_flag
        tst     r0,r0
        bt      clear
        mov.l   =VS,r1
        mov.b   @r1,r0              ! vs_st
        cmp/eq  #4,r0
        bt      no
    clear:
        mov     #0,r0
        mov.l   r0,@(LEAVING,r2)
    no:
        rts
        nop
    ''')


def code_record():
    """r4 = the point, r5 = the state: this frame's stick and buttons onto the list."""
    return asm('''
        mov.w   =0x1D2,r0
        mov.b   @(r0,r4),r3         ! pl_dir
        mov.w   =0x4DC,r0
        mov.w   @(r0,r4),r4         ! pad_sw.now
        mov.w   =KEYS,r0
        extu.w  r0,r0
        and     r0,r4
        mov.w   @(LAST,r5),r0
        extu.w  r0,r0
        mov     r0,r1               ! the last frame's (absolute)
        mov     r4,r0
        mov.w   r0,@(LAST,r5)
        not     r1,r2
        and     r4,r2
        mov.w   =PRESS,r0
        extu.w  r0,r0
        and     r0,r2               ! r2 = the buttons pressed now
        mov.w   =KEYS,r0
        extu.w  r0,r0
        and     r0,r1
        ''' + runs('r5') + '''
        mov.b   @(HELD,r5),r0       ! the stick held as it began, still the same?
        tst     r0,r0
        bt      begun
        tst     r2,r2
        bf      let
        mov     r4,r0
        xor     r1,r0
        mov.w   =LEVER,r6
        tst     r6,r0
        bt      quiet
    let:
        mov     #0,r0
        mov.b   r0,@(HELD,r5)
    begun:
        mov.w   @(COUNT,r5),r0
        tst     r0,r0
        bt      new
        mov     r0,r6
        add     #-1,r6
        shll2   r6
        add     r7,r6               ! r6 = the last entry
        mov.b   @(2,r6),r0
        extu.b  r0,r0
        cmp/eq  r1,r4
        bf      changed
        add     #1,r0               ! the same: a frame more
        tst     #0xFF,r0
        bt      done
        bra     done
        mov.b   r0,@(2,r6)
    changed:
        tst     r2,r2
        bt      new                 ! the stick, or a button let go
        mov     #JOIN,r1
        cmp/gt  r1,r0
        bt      new
        mov     r0,r1
        mov.b   @(3,r6),r0
        tst     r0,r0
        bt      new
        mov.w   @r6,r0              ! two buttons a frame or two apart: one press
        or      r2,r0
        mov.w   r0,@r6
        mov     r1,r0
        add     #1,r0
        bra     done
        mov.b   r0,@(2,r6)
    new:
        mov.w   @(COUNT,r5),r0
        mov     r0,r1
        shll2   r1
        add     r7,r1
        add     #1,r0
        mov.w   r0,@(COUNT,r5)
        mov.w   =LEVER,r0
        and     r0,r4               ! the stick, forward and back
        mov.w   =SIDES,r0
        tst     r0,r4
        bt      faced
        tst     r3,r3
        bt      faced
        xor     r0,r4
    faced:
        or      r2,r4
        mov.w   r4,@r1
        mov     #1,r0
        mov.b   r0,@(2,r1)
        tst     r2,r2
        bf      press
        mov     #0,r0
    press:
        mov.b   r0,@(3,r1)
    done:
    quiet:
        rts
        nop
    ''')


def code_timed_record():
    """`record` for the timed playback: the stick and buttons of every frame (u16), from the first
    frame, or for the second partner from the first time one of them moves. COUNT ends after the last frame with anything held. A button already
    held as the freeze begins is not read until it is pressed again (START: the ones pressed)."""
    return asm('''
        mov.w   =0x1D2,r0
        mov.b   @(r0,r4),r3         ! pl_dir
        mov.w   =0x4DC,r0
        mov.w   @(r0,r4),r4         ! pad_sw.now
        mov.w   =KEYS,r0
        extu.w  r0,r0
        and     r0,r4
        mov.w   @(LAST,r5),r0
        extu.w  r0,r1               ! the last frame's (absolute)
        mov     r4,r0
        mov.w   r0,@(LAST,r5)
        not     r1,r2
        and     r4,r2
        mov.w   =PRESS,r0
        extu.w  r0,r0
        and     r0,r2               ! r2 = the buttons pressed now
        mov.b   @(HELD,r5),r0       ! the stick held as it began, still the same?
        tst     r0,r0
        bt      begun
        tst     r2,r2
        bf      let
        mov     r4,r0
        xor     r1,r0
        mov.w   =LEVER,r1
        tst     r1,r0
        bf      let
        bra     faced               ! it counts as let go
        mov     #0,r4
    let:
        mov     #0,r0
        mov.b   r0,@(HELD,r5)
    begun:
        mov.w   @(START,r5),r0
        extu.w  r0,r0
        or      r2,r0
        and     r4,r0
        mov.w   r0,@(START,r5)
        extu.w  r0,r2               ! the buttons held that were pressed in the freeze
        mov.w   =LEVER,r0
        and     r0,r4               ! the stick, forward and back
        mov.w   =SIDES,r0
        tst     r0,r4
        bt      faced
        tst     r3,r3
        bt      faced
        xor     r0,r4
    faced:
        or      r2,r4
        mov.w   @(CNT,r5),r0
        mov     r0,r1
        or      r4,r0
        tst     r0,r0
        bf      keep
        ''' + parts('r7', 'r5') + '''
        mov.l   @(OTHER,r7),r0
        tst     r0,r0
        bf      quiet               ! the second partner's: nothing yet
    keep:
        ''' + runs('r5') + '''
        mov     r1,r0
        add     r0,r0
        mov.w   r4,@(r0,r7)
        add     #1,r1
        mov     r1,r0
        mov.w   r0,@(CNT,r5)
        tst     r4,r4
        bt      quiet
        mov.w   r0,@(COUNT,r5)
    quiet:
        rts
        nop
    ''')


def code_timed_pause():
    """r4 = the point, r5 = the state, each frame of the freeze: r0 = 1 in the pause before the recording, else 0.
    The gauge fills in it. The first attack button, up or second tap of a dash held from FLASH on ends it, or its last frame does. What is
    recorded in it goes to `trim`. The assist buttons work."""
    return asm('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov     r5,r13
        ''' + parts('r12') + '''
        mov.w   @(GO,r12),r0
        tst     r0,r0
        bt      pausing
        bra     out
        mov     #0,r0
    pausing:
        mov.w   @(FILL,r12),r0
        tst     r0,r0
        bf      on
        mov     #PAUSE,r0           ! the gauge is as long as its time / its time as it is set
        mov.w   r0,@(FILL,r12)
        mov     r12,r5
        add     #FILL,r5
        mov.l   =TIMER_GAUGE_SET,r1
        jsr     @r1
        mov     #FILLING,r6
        mov     #1,r0
        bra     wait
        mov.w   r0,@(FILL,r12)
    on:
        add     #1,r0
        mov.w   r0,@(FILL,r12)
        mov     #3,r1
        cmp/ge  r1,r0
        bf      wait                ! two frames still see the pad cleared by the command
        mov.l   ={tandem.extend},r1
        mov     r14,r4
        jsr     @r1
        mov     r13,r5
        mov.l   ={tandem_timed.record},r1
        mov     r14,r4
        jsr     @r1
        mov     r13,r5
        mov     #0,r0
        mov.w   r0,@(COUNT,r13)     ! a swap in the pause has no first part
        mov.l   ={tandem_timed.trim},r1
        jsr     @r1
        nop
        tst     r0,r0
        bt      wait
        mov     #0,r0
        mov.w   r0,@(FILL,r12)      ! that gauge goes
        mov     #1,r0
        mov.w   r0,@(GO,r12)
        mov     r14,r4
        mov     r13,r5
        add     #LEFT,r5
        mov.l   =TIMER_GAUGE_SET,r1
        jsr     @r1
        mov     #GAUGE,r6
        add     #-12,r15            ! the ring and glow
        mov     #0x34,r0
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
        mov     #0x3C,r0
        fmov.s  @(r0,r14),fr3
        mov     #8,r0
        fmov.s  fr3,@(r0,r15)
        mov.l   =RING,r1
        jsr     @r1
        mov     r15,r4
        mov.l   =GLOW,r1
        jsr     @r1
        mov     r15,r4
        add     #12,r15
    wait:
        mov.w   @(LEFT,r13),r0      ! tandem.frame takes it off again. The start's own frame is recorded already
        add     #1,r0
        mov.w   r0,@(LEFT,r13)
        mov     #1,r0
    out:
        lds.l   @r15+,pr
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    ''')


def code_timed_trim():
    """r13 = the state, r12 = its parts (both kept), after a frame of the pause is recorded: r0 = 1 if the recording starts on it.
    Then the list is that frame, after the stick's way to it: RUNUP frames at most, from the last time it was let go
    for 15 frames, and one frame of the position it began in. With the stick and the buttons let go, that frame alone."""
    return asm('''
        mov.l   @(BASE,r12),r7
        mov.w   @(CNT,r13),r0
        mov     r0,r6
        add     #-1,r6
        shll    r6
        add     r7,r6               ! r6 = this frame
        mov.w   @r6,r3
        extu.w  r3,r3
        mov.w   =LEVER,r5
        mov.w   @(FILL,r12),r0
        mov     #PAUSE,r1
        cmp/ge  r1,r0
        bt      full
        mov     #FLASH,r1
        cmp/ge  r1,r0
        bf      no
        mov.w   =STARTS,r1
        extu.w  r1,r1
        tst     r1,r3
        bf      begins
        mov     r3,r1               ! or the second of two taps to a side, a dash
        and     r5,r1
        mov.w   =SIDES,r0
        tst     r0,r1
        bt      no
        mov.w   =0x1000,r0
        tst     r0,r1
        bf      no
        mov     r6,r2
        mov     #0,r4               ! r4 = frames between them
    tap:
        cmp/hi  r7,r2
        bf      no
        add     #-2,r2
        mov.w   @r2,r0
        and     r5,r0
        cmp/eq  r1,r0
        bf      other
        tst     r4,r4
        bt      tap
        bra     begins
        nop
    other:
        tst     r0,r0
        bf      no
        add     #1,r4
        mov     #14,r0
        cmp/gt  r0,r4
        bf      tap
    no:
        rts
        mov     #0,r0
    full:
        tst     r3,r3
        bf      begins
        bra     copy
        mov     r6,r2               ! nothing held: no way to it
    begins:
        mov     r6,r1
        add     #WAY,r1
        cmp/hs  r7,r1
        bt      far
        mov     r7,r1
    far:                            ! r1 = as far back as it goes
        mov     r6,r2
        mov     #0,r4               ! r4 = frames let go
    back:
        cmp/hi  r1,r2
        bf      found
        add     #-2,r2
        mov.w   @r2,r0
        tst     r5,r0
        bt      loose
        bra     back
        mov     #0,r4
    loose:
        add     #1,r4
        mov     #15,r0
        cmp/ge  r0,r4
        bf      back
        add     #28,r2              ! what is before that is over
    found:
        mov     r6,r1
        add     #-2,r1
    same:                           ! held on in one place: a frame of it
        cmp/hs  r1,r2
        bt      copy
        mov.w   @r2,r3
        mov.w   @(2,r2),r0
        xor     r3,r0
        tst     r5,r0
        bf      copy
        bra     same
        add     #2,r2
    copy:
        mov     #0,r4
    each:
        mov.w   @r2+,r0
        cmp/hi  r6,r2
        bt      last
        and     r5,r0               ! only the stick
        mov.w   r0,@r7
        add     #2,r7
        bra     each
        add     #1,r4
    last:
        mov.w   r0,@r7
        add     #1,r4
        mov     r0,r1
        mov     r4,r0
        mov.w   r0,@(CNT,r13)
        tst     r1,r1
        bt      starts
        mov.w   r0,@(COUNT,r13)
    starts:
        rts
        mov     #1,r0
    ''')


def code_enter():
    """r4 = the point, r5 = the state: the partner jumps in from the screen's edge behind the point,
    to land where `tandem.come` takes it."""
    zero = [(0x1D6, 0x11), (0x1D4, 0), (0x1D5, 1), (0x1D9, 4), (0x1F9, 2), (0x1F4, 18), (0x1F2, 15), (0x1EB, 30), (0x1D3, 0)]
    return asm('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        sts.l   pr,@-r15
        mov     r4,r12
        mov     r5,r13
        mov.l   @(PARTNER,r13),r14
    ! the list. In order: from the first time the stick or a button moves
        ''' + runs('r13') + '''
        mov.w   @(COUNT,r13),r0
        tst     r0,r0
        bt      listed
        mov.l   ={tandem.modes},r0
        mov.l   @r0,r0
        tst     r0,r0
        bf      listed              ! as timed: the wait too
        mov.w   @r7,r0
        tst     r0,r0
        bf      listed
        mov     #1,r0
        mov.w   r0,@(POS,r13)
    listed:
        mov     #0,r0
        mov.w   r0,@(CNT,r13)
        mov.w   @(COUNT,r13),r0
        mov     r0,r1
        mov.w   @(POS,r13),r0
        sub     r0,r1
        mov     r1,r0
        mov.w   r0,@(LEFT,r13)
        mov     #P_ENTER,r0
        mov.b   r0,@(PHASE,r13)
        mov     #1,r1
        mov.b   r1,@r14             ! be_flag
        mov.w   =0x12C,r0
        mov.b   r1,@(r0,r14)        ! disp_flag
        mov.w   =0x255,r0
        mov     #2,r1
        mov.b   r1,@(r0,r14)        ! team_type
        mov.w   =0x212,r0
        mov     #0,r1
        mov.b   r1,@(r0,r14)        ! unk_212
    ! from the edge the point has its back to; `tandem.play` moves it over in AIRTIME frames
        mov     #AIRTIME,r0
        mov.w   r0,@(TOTAL,r13)
        mov.l   =F_EDGE,r1
        lds     r1,fpul
        fsts    fpul,fr1
        mov.l   =SCR,r1
        mov.w   =0x1D2,r0
        mov.b   @(r0,r12),r0        ! pl_dir: 1 facing right
        tst     r0,r0
        bt      right
        mov.w   =0x88,r0
        fmov.s  @(r0,r1),fr0        ! scr_left
        bra     setx
        fsub    fr1,fr0
    right:
        mov.w   =0x8C,r0
        fmov.s  @(r0,r1),fr0        ! scr_right
        fadd    fr1,fr0
    setx:
        mov     #0x34,r0
        fmov.s  fr0,@(r0,r14)       ! pos.x
        mov.w   =0x41C,r0
        fmov.s  @(r0,r14),fr0       ! ground_y
        mov.l   =F_HIGH,r1
        lds     r1,fpul
        fsts    fpul,fr1
        fadd    fr1,fr0
        mov     #0x38,r0
        fmov.s  fr0,@(r0,r14)       ! pos.y
        mov.l   =F_SPD,r1
        mov     #0x60,r0
        mov.l   r1,@(r0,r14)        ! spd.y
        mov.l   =F_ACC,r1
        mov     #0x6C,r0
        mov.l   r1,@(r0,r14)        ! acc.y
        mov     #0,r1
        mov     #0x5C,r0
        mov.l   r1,@(r0,r14)        ! spd.x
        mov     #0x68,r0
        mov.l   r1,@(r0,r14)        ! acc.x
        mov.l   =PL_DIR_SET,r1
        jsr     @r1
        mov     r14,r4
        mov     #1,r0
        mov.b   r0,@(4,r14)         ! routine_0 = PL_FIGHT
        mov     #0,r0
        mov.b   r0,@(5,r14)         ! routine_1 = PL_NORM
        mov.l   =ACT_ST_SET,r1
        mov     r14,r4
        jsr     @r1
        mov     #3,r5               ! N_JUMP_AIR
        mov     #1,r0
        mov.b   r0,@(6,r14)
        mov.b   r0,@(7,r14)
    ''' + ''.join(f'''
        mov.w   ={o:#x},r0
        mov     #{v},r1
        mov.b   r1,@(r0,r14)''' for o, v in zero) + '''
        mov.l   =PL_CHAR_SET,r1
        mov     r14,r4
        mov     #1,r5               ! Char_Jump
        jsr     @r1
        mov     #10,r6
        mov.l   =PL_COLOR_SET,r1
        mov     r14,r4
        jsr     @r1
        mov     #1,r5
        lds.l   @r15+,pr
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    ''')


def code_ready():
    """r14 = the partner, r13 = the state: r0 = 2 free to act, 1 its move touched (or a hyper combo
    may cancel it) and this press has not been tried yet, 0 neither. Uses r1, r2."""
    return asm('''
        mov.b   @(5,r14),r0         ! routine_1
        tst     r0,r0
        bf      no
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0        ! act_st
        extu.b  r0,r0
        mov     #31,r1
        cmp/hi  r1,r0
        bt      touched             ! a command normal (34)
        mov     #1,r2
        shld    r0,r2
        mov.l   =FREE_ACTS,r1
        tst     r1,r2
        bf      free
        cmp/eq  #20,r0
        bt      touched
        cmp/eq  #21,r0
        bt      special
        cmp/eq  #29,r0
        bf      no
    special:
        mov.w   =0x27A,r0
        mov.b   @(r0,r14),r0        ! cancel_timer
        tst     r0,r0
        bf      once
    touched:
        mov.w   =0x19E,r0
        mov.b   @(r0,r14),r0        ! hit_flag
        tst     r0,r0
        bt      no
    once:
        mov.b   @(TRIES,r13),r0
        tst     r0,r0
        bf      no
        rts
        mov     #1,r0
    free:
        rts
        mov     #2,r0
    no:
        rts
        mov     #0,r0
    ''')


def code_come():
    """r14 = the partner, r13 = the state: a frame of its way in (a jump's own speed has a limit for
    each character), in what is left of AIRTIME. To FRONT in front of the point, or GAP in front of the
    opponent if that is nearer. After a swap: GAP_NEXT in front of the opponent."""
    return asm('''
        mov.w   @(TOTAL,r13),r0
        tst     r0,r0
        bt      there
        lds     r0,fpul
        float   fpul,fr3            ! frames left
        add     #-1,r0
        mov.w   r0,@(TOTAL,r13)
        mov.w   =0x1D2,r0
        mov.b   @(r0,r14),r3        ! r3 = it faces right
        mov.w   =0x20C,r0
        mov.l   @(r0,r14),r2        ! target_w
        mov.l   @(POINT,r13),r1
        mov     #0x34,r0
        fmov.s  @(r0,r2),fr2
        fmov.s  @(r0,r1),fr4
        fmov.s  @(r0,r14),fr0
        ''' + parts('r6') + '''
        mov.l   @(LEAVING,r6),r6
        mov.l   =F_GAP,r1
        tst     r6,r6
        bt      firstin
        mov.l   =F_GAP2,r1
    firstin:
        lds     r1,fpul
        fsts    fpul,fr1
        mov.l   =F_FRONT,r1
        lds     r1,fpul
        fsts    fpul,fr5
        tst     r3,r3
        bf      fromleft
        fneg    fr1
        fneg    fr5
    fromleft:
        fsub    fr1,fr2             ! by the opponent
        fadd    fr5,fr4             ! by the point
        tst     r6,r6
        bf      near
        tst     r3,r3
        bt      toleft
        fcmp/gt fr4,fr2
        bf      near
        bra     chosen
        fmov    fr4,fr2
    toleft:
        fcmp/gt fr2,fr4
        bf      near
        bra     chosen
        fmov    fr4,fr2
    near:
    chosen:
        fsub    fr0,fr2
        fdiv    fr3,fr2
        fadd    fr2,fr0
        fmov.s  fr0,@(r0,r14)
    there:
        rts
        nop
    ''')


def code_closing():
    """r14 = the partner, r13 = the state (r5 kept): r0 = 0 it is in no dash forward, 1 in one and still more than LEAD
    from touching the opponent, 2 that near, or DASH_MAX frames on. Blackheart's is 1 to its end."""
    return asm('''
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0        ! act_st
        cmp/eq  #10,r0
        bf      none
        mov.b   @(1,r14),r0
        extu.b  r0,r0
        cmp/eq  #BLACKHEART,r0
        bt      far                 ! to its end
        mov     #DASH,r0
        mov.b   @(r0,r13),r3
        mov     #DASH_MAX,r1
        cmp/ge  r1,r3
        bt      near
        add     #1,r3
        mov.b   r3,@(r0,r13)
        mov.w   =0x20C,r0
        mov.l   @(r0,r14),r6        ! target_w
        mov     #0x34,r0
        fmov.s  @(r0,r6),fr2
        fmov.s  @(r0,r14),fr0
        fsub    fr0,fr2
        fabs    fr2                 ! fr2 = how far it is
        mov.w   =0x170,r0           ! how far the two bodies reach forward, and LEAD
        mov.l   @(r0,r14),r1
        mov.l   @(r0,r6),r2
        mov.w   =PUSH,r0
        add     r0,r1
        add     r0,r2
        mov.w   @(2,r1),r0          ! half width - centre x (negative is forward)
        mov     r0,r7
        mov.w   @r1,r0
        sub     r0,r7
        mov.w   @(2,r2),r0
        add     r0,r7
        mov.w   @r2,r0
        sub     r0,r7
        lds     r7,fpul
        float   fpul,fr1
        mov.l   =F_DOT,r1
        lds     r1,fpul
        fsts    fpul,fr3
        fmul    fr3,fr1
        mov.l   =F_LEAD,r1
        lds     r1,fpul
        fsts    fpul,fr3
        fadd    fr3,fr1
        fcmp/gt fr2,fr1
        bt      near
    far:
        rts
        mov     #1,r0
    near:
        rts
        mov     #2,r0
    none:
        mov     #0,r1
        mov     #DASH,r0
        mov.b   r1,@(r0,r13)
        rts
        mov     #0,r0
    ''')


def code_cap():
    """r10 = an entry with no button and no up in it, for the ground, r12 = the list, r13 = the state, r2 = its
    stick (kept): r3 = the frames it is played at most. Let go for long after a stick that may have
    begun a motion: until that is over, as it was. A side held from the press before to the next: a frame."""
    return asm('''
        mov.w   =LEVER,r5
        tst     r2,r2
        bf      held
        mov     #CAP_NONE,r3
        mov.b   @(2,r10),r0
        extu.b  r0,r0
        mov     #14,r1
        cmp/gt  r1,r0
        bf      end                 ! not for long
        mov     r10,r6
        mov.w   =0x1000,r7
        mov     #0,r4               ! r4 = a down before it
    back:
        cmp/hi  r12,r6
        bf      ahead
        add     #-4,r6
        mov.w   @r6,r0
        and     r5,r0
        tst     r0,r0
        bt      none
        cmp/eq  r7,r0
        bf      over                ! a direction that may begin a motion
        bra     back
        mov     #1,r4
    none:
        mov.b   @(3,r6),r0
        tst     r0,r0
        bf      back
        mov.b   @(2,r6),r0
        extu.b  r0,r0
        cmp/gt  r1,r0
        bf      back                ! let go for long: what is before that is over
    ahead:
        tst     r4,r4
        bt      end
        mov.w   @(COUNT,r13),r0     ! after a down only an up makes one: a flash kick
        shll2   r0
        mov     r0,r4
        add     r12,r4
        mov     r10,r6
        mov.w   =0x2000,r7
    next:
        add     #4,r6
        cmp/hs  r4,r6
        bt      end
        mov.w   @r6,r0
        tst     r7,r0
        bf      over
        mov.b   @(3,r6),r0
        tst     r0,r0
        bt      next
    end:
        rts
        nop
    over:
        rts
        mov     #17,r3
    held:
        mov.w   =0x1000,r0
        tst     r0,r2
        bt      side
        rts
        mov     #CAP_DOWN,r3
    side:
        mov.w   @(COUNT,r13),r0     ! the first tap of a dash: two frames of it
        shll2   r0
        mov     r0,r4
        add     r12,r4
        mov     r10,r6
        add     #8,r6
        cmp/hs  r4,r6
        bt      notap
        mov.w   @(4,r10),r0
        tst     r0,r0
        bf      notap
        mov.b   @(6,r10),r0
        extu.b  r0,r0
        mov     #14,r1
        cmp/gt  r1,r0
        bt      notap
        mov.w   @r6,r0
        and     r5,r0
        cmp/eq  r2,r0
        bf      notap
        rts
        mov     #CAP_DOWN,r3
    notap:
        mov     #CAP_MOVE,r3
        cmp/hi  r12,r10
        bf      end
        mov     r10,r6
        add     #-4,r6
        mov.w   @r6,r0
        and     r5,r0
        cmp/eq  r2,r0
        bf      end
        mov.b   @(3,r6),r0
        tst     r0,r0
        bt      end
        mov.w   @(COUNT,r13),r0
        shll2   r0
        mov     r0,r4
        add     r12,r4
        add     #8,r6
        cmp/hs  r4,r6
        bt      end
        mov.w   @r6,r0
        and     r5,r0
        cmp/eq  r2,r0
        bf      end
        rts
        mov     #1,r3
    ''')


def code_waits():
    """r14 = the partner: r0 = 1 it is in a normal jump and higher than LOW. Uses r1, fr0, fr1."""
    return asm('''
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bf      no
        mov.w   =0x1FC,r0
        mov.b   @(r0,r14),r1        ! sjump_flag
        mov.w   =0x201,r0
        mov.b   @(r0,r14),r0        ! fly_flag
        or      r1,r0
        tst     r0,r0
        bf      no
        mov     #0x38,r0
        fmov.s  @(r0,r14),fr0       ! its height
        mov.l   =F_LOW,r1
        lds     r1,fpul
        fsts    fpul,fr1
        fcmp/gt fr1,fr0
        rts
        movt    r0
    no:
        rts
        mov     #0,r0
    ''')


def code_landing():
    """r14 = the partner, in the air, r5 = tandem.ready's answer (1 or 2), r13 = the state, r12 = the
    list, r10 = the next entry:
    r0 = 1 its next press is for the ground. That is one that came to nothing in the air, or any in a
    normal jump whose attack is spent (jump_atck_ck, the game's own rule) or touched as the partner
    falls below LOW, but for a double jump or a dash. Uses r1-r3, r6, r7."""
    return asm('''
        mov.b   @(TRIES,r13),r0
        cmp/eq  #GROUND,r0
        bt      ground
        mov.w   =0x1FC,r0
        mov.b   @(r0,r14),r1        ! sjump_flag
        mov.w   =0x201,r0
        mov.b   @(r0,r14),r0        ! fly_flag
        or      r1,r0
        tst     r0,r0
        bf      air
        mov     r5,r0
        cmp/eq  #1,r0
        bf      free
        mov     #0x38,r0            ! its attack touched: falling, and too low for another
        fmov.s  @(r0,r14),fr0
        mov.l   =F_LOW,r1
        lds     r1,fpul
        fsts    fpul,fr1
        fcmp/gt fr1,fr0
        bt      air
        mov     #0x60,r0            ! spd.y
        fmov.s  @(r0,r14),fr0
        fldi0   fr1
        fcmp/gt fr0,fr1
        bf      air
        bra     spent
        nop
    free:
        mov.w   =0x210,r0
        mov.b   @(r0,r14),r1        ! air_guard_cnt
        mov.w   =0x1D4,r0
        mov.b   @(r0,r14),r0        ! jump_com_cnt
        or      r1,r0
        tst     r0,r0
        bf      spent
        mov.w   =0x1D6,r0
        mov.b   @(r0,r14),r0        ! jump_atk_cnt
        tst     #0x0F,r0
        bt      spent
        tst     #0xF0,r0
        bf      air
    ! up to the press: no up (a double jump) and no dash
    spent:
        mov.w   @(COUNT,r13),r0
        shll2   r0
        add     r12,r0
        mov     r0,r7
        mov     r10,r6
        mov     #0,r3
    scan:
        cmp/hs  r7,r6
        bt      air
        mov.w   @r6,r2
        mov.b   @(3,r6),r0
        tst     r0,r0
        bf      press
        mov.w   =0x2000,r0
        tst     r0,r2
        bf      air
        tst     r2,r2
        bt      next
        cmp/eq  r2,r3
        bt      air                 ! the same way twice: a dash
        mov     r2,r3
    next:
        bra     scan
        add     #4,r6
    press:
        mov.w   =PRESS,r0           ! one button: two are a dash
        extu.w  r0,r0
        and     r0,r2
        mov     r2,r0
        add     #-1,r0
        tst     r0,r2
        bf      air
    ground:
        rts
        mov     #1,r0
    air:
        rts
        mov     #0,r0
    ''')


#: `play` in three parts: up to the list (coming in, the last move), the list, and the pad's write
PLAY_HEAD = '''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        mov.l   r10,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov     r5,r13
        mov     #0,r11              ! r11 = the input
        ''' + runs('r13') + '''
        mov     r7,r12              ! r12 = the list
        mov.b   @(5,r14),r0         ! routine_1: thrown or hit
        extu.b  r0,r0
        mov     #2,r1
        cmp/ge  r1,r0
        bt      tolet
        mov.w   =0x420,r0
        mov.w   @(r0,r14),r1
        cmp/pl  r1
        bf      tolet
        mov.b   @(PHASE,r13),r0
        cmp/eq  #P_LIST,r0
        bt      list
        cmp/eq  #P_ENTER,r0
        bf      last
        mov.l   ={tandem.come},r1   ! coming in
        jsr     @r1
        nop
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bt      toemit
        mov.l   ={tandem.ready},r1
        jsr     @r1
        nop
        cmp/eq  #2,r0
        bf      toemit
        mov     #P_LIST,r0
        bra     list
        mov.b   r0,@(PHASE,r13)
    last:                           ! its last move, or its hyper combo, to the end
        mov.b   @(5,r14),r0
        tst     r0,r0
        bf      toemit
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #29,r0
        bt      toemit
        cmp/eq  #20,r0
        bt      toemit
        cmp/eq  #21,r0
        bt      toemit
        cmp/eq  #34,r0
        bt      toemit
        ''' + parts('r2') + '''
        mov.l   @(OTHER,r2),r0
        tst     r0,r0
        bf      toemit              ! free, and the next partner comes: tandem.next
    tolet:
        bra     let
        nop
    toemit:
        bra     emit
        nop
        .pool

'''

PLAY_LIST = '''    list:
        mov.w   @(TOTAL,r13),r0
        add     #1,r0
        mov.w   r0,@(TOTAL,r13)
        mov.w   =LIMIT,r1
        cmp/gt  r1,r0
        bf      step
        bra     finish
        nop
    step:
        mov.w   @(POS,r13),r0
        mov     r0,r10
        shll2   r10
        add     r12,r10             ! r10 = the entry
        mov.b   @(SUB,r13),r0
        cmp/eq  #S_PATH,r0
        bt      path
        cmp/eq  #S_WAIT,r0
        bt      topress
        cmp/eq  #S_TAKEN,r0
        bt      totaken
    ! the next press and the stick before it: once the partner can
        mov.w   @(COUNT,r13),r0
        mov     r0,r1
        mov.w   @(POS,r13),r0
        cmp/ge  r1,r0
        bf      more
        bra     finish
        nop
    more:
        mov.l   ={tandem.ready},r1
        jsr     @r1
        nop
        tst     r0,r0
        bt      idle
        mov     r0,r5
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bf      begin
        mov.l   ={tandem.landing},r1
        jsr     @r1                 ! in the air: is it one for the ground?
        nop
        tst     r0,r0
        bt      begin
        mov.l   ={tandem.waits},r1
        jsr     @r1                 ! its stick goes in the last of the fall
        nop
        tst     r0,r0
        bt      begin
    idle:                           ! the stick is let go meanwhile
        mov.w   @(CNT,r13),r0
        add     #1,r0
        bra     emit
        mov.w   r0,@(CNT,r13)
    begin:
        mov.w   @(POS,r13),r0
        mov.w   r0,@(START,r13)
        mov.w   @r10,r0
        tst     r0,r0
        bt      begun               ! and that time counts for a stick let go
        mov     #0,r0
        mov.w   r0,@(CNT,r13)
    begun:
        mov     #0,r0
        mov.b   r0,@(JUMPED,r13)
        mov     #S_PATH,r0
        bra     path
        mov.b   r0,@(SUB,r13)
    topress:
        bra     press
        nop
    totaken:
        bra     taken
        nop
    ! the stick up to the press
    path:
        mov.b   @(3,r10),r0
        tst     r0,r0
        bf      toatpress
        mov.l   ={tandem.closing},r1
        jsr     @r1                 ! in a dash forward: on until it is near, but for a jump
        nop
        tst     r0,r0
        bt      nodash
        mov.w   @r10,r1
        mov.w   =0x2000,r2
        tst     r2,r1
        bf      nodash
        cmp/eq  #1,r0
        bf      reached
        mov.w   =0x1000,r2
        tst     r2,r1
        bf      onward              ! a down would end it
        mov     r1,r11
    onward:
        bra     emit
        nop
    toatpress:
        bra     atpress
        nop
    reached:                        ! and no pause then
        tst     r1,r1
        bt      toafter
        mov.w   =FORWARD,r2
        cmp/eq  r2,r1
        bf      nodash
    toafter:
        bra     after
        nop
    nodash:
        mov.w   @r10,r2             ! the stick
        mov     #CAP_AIR,r3
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bt      capped
        mov.b   @(JUMPED,r13),r0
        cmp/eq  #1,r0
        bt      capped
        mov.w   =0x2000,r0
        tst     r0,r2
        bf      up
        mov.l   ={tandem.cap},r1
        jsr     @r1
        nop
        bra     capped
        nop
    ! up, on the ground: with a press right after it, part of a command (a turn of the stick, a
    ! charge up), so a frame of it. Else a jump: held until it starts, as after a launcher
    up:
        mov.w   @(COUNT,r13),r0
        mov     r0,r7
        shll2   r7
        add     r12,r7
        mov     r10,r6
        mov     #0,r5
    scan:
        cmp/hs  r7,r6
        bt      jump
        mov.b   @(3,r6),r0
        tst     r0,r0
        bf      command
        mov.b   @(2,r6),r0
        extu.b  r0,r0
        add     r0,r5
        mov     #COMMAND,r0
        cmp/gt  r0,r5
        bt      jump
        bra     scan
        add     #4,r6
    command:
        mov     #2,r0
        mov.b   r0,@(JUMPED,r13)
        bra     capped
        mov     #1,r3
    jump:
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bt      off
        cmp/eq  #13,r0
        bt      off
        bra     emit
        mov     r2,r11
    off:
        mov     #1,r0
        mov.b   r0,@(JUMPED,r13)
    capped:
        mov.b   @(2,r10),r0
        extu.b  r0,r0
        cmp/gt  r3,r0
        bt      long
        bra     short
        mov     r0,r3
    long:                           ! a long wait in a normal jump: as long as it is high
        mov.l   ={tandem.waits},r1
        jsr     @r1
        nop
        tst     r0,r0
        bt      short
        mov.b   @(2,r10),r0
        extu.b  r0,r3
    short:
        mov.w   @(CNT,r13),r0
        cmp/ge  r3,r0
        bt      after
        add     #1,r0
        mov.w   r0,@(CNT,r13)
        mov     r2,r11
        mov.w   =0x2000,r0
        tst     r0,r2
        bt      toemit2
        mov.b   @(JUMPED,r13),r0
        tst     r0,r0
        bf      toemit2
        mov     #1,r0
        mov.b   r0,@(JUMPED,r13)
    toemit2:
        bra     emit
        nop
    after:
        mov     #0,r0
        mov.w   r0,@(CNT,r13)
        mov.w   @(POS,r13),r0
        add     #1,r0
        mov.w   r0,@(POS,r13)
        mov     r0,r2
        mov.w   @(COUNT,r13),r0
        cmp/ge  r0,r2
        bt      finish
        bra     path
        add     #4,r10
    finish:
        mov     #P_LAST,r0
        mov.b   r0,@(PHASE,r13)
        bra     last
        nop
        .pool
    atpress:
        mov     #S_WAIT,r0
        mov.b   r0,@(SUB,r13)
    ! the press: once the partner can (in the air after a jump, say)
    press:
        mov.l   ={tandem.ready},r1
        jsr     @r1
        nop
        tst     r0,r0
        bf      now
        mov.b   @(JUMPED,r13),r0
        cmp/eq  #2,r0
        bf      wait
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0        ! a command with up in it: as the jump takes off
        cmp/eq  #2,r0
        bt      cancel
        cmp/eq  #13,r0
        bt      cancel
    wait:
        mov.w   @r10,r11
        mov.w   =NOT_UP,r0
        bra     emit
        and     r0,r11
    now:
        mov     r0,r5
        mov.l   ={tandem.closing},r1
        jsr     @r1
        nop
        cmp/eq  #1,r0
        bf      free
        mov.w   @r10,r1             ! in a dash forward: the press is for when it is near
        mov.w   =SIDES,r0
        and     r0,r1
        bra     emit
        mov     r1,r11
    free:
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bf      here
        mov.l   ={tandem.landing},r1
        jsr     @r1
        nop
        tst     r0,r0
        bf      wait                ! and the button on the ground
    here:
        mov     r5,r0
        cmp/eq  #2,r0
        bf      cancel
        mov.b   @(TRIES,r13),r0
        cmp/eq  #GROUND,r0
        bt      cancel
        mov     #1,r0
        mov.b   r0,@(TRIES,r13)    ! free: this try is the only one here
    cancel:
        mov     #0,r1
        mov     #SKIP,r0
        mov.b   r1,@(r0,r13)
        mov.w   =0x19E,r0
        mov.b   @(r0,r14),r0
        mov     #0,r1
        tst     r0,r0
        bt      nohit
        mov     #0x40,r1            ! its move had touched
    nohit:
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bf      grounded
        mov     #0x80,r0
        extu.b  r0,r0
        or      r0,r1               ! it is in the air
    grounded:
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        or      r1,r0
        mov.b   r0,@(ACT0,r13)
        mov.w   =0x158,r0
        mov.w   @(r0,r14),r0
        mov.w   r0,@(CHAR0,r13)
        mov     #0,r0
        mov.w   r0,@(CNT,r13)
        mov     #S_TAKEN,r0
        mov.b   r0,@(SUB,r13)
        bra     emit
        mov.w   @r10,r11
    ! was it taken? a move that is not the one before, or the same one begun again
    taken:
        mov     #SKIP,r0
        mov.b   @(r0,r13),r1
        tst     r1,r1
        bf      skipped             ! a command throw, refused
        mov.b   @(5,r14),r0
        tst     r0,r0
        bf      yes                 ! its hit holds the opponent
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        extu.b  r0,r0
        mov     #31,r1
        cmp/hi  r1,r0
        bt      attack
        mov     #1,r2
        shld    r0,r2
        mov.l   =TAKEN_ACTS,r1
        tst     r1,r2
        bt      notyet
    attack:
        mov     r0,r1
        mov.b   @(ACT0,r13),r0
        and     #0x3F,r0
        cmp/eq  r0,r1
        bf      yes
        mov.w   @(CHAR0,r13),r0
        mov     r0,r1
        mov.w   =0x158,r0
        mov.w   @(r0,r14),r0
        cmp/eq  r0,r1
        bf      yes
        mov.b   @(ACT0,r13),r0
        tst     #0x40,r0
        bt      notyet
        mov.w   =0x19E,r0
        mov.b   @(r0,r14),r0
        tst     r0,r0
        bt      yes
    notyet:
        mov.b   @(ACT0,r13),r0
        tst     #0x80,r0
        bt      trying
        mov.w   =0x1F9,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bf      failed              ! it has landed: afresh
    trying:
        mov.w   =0x1A0,r0
        mov.b   @(r0,r14),r0        ! hit_stop: its time stands
        tst     r0,r0
        bf      holding
        mov.w   @(CNT,r13),r0
        add     #1,r0
        mov.w   r0,@(CNT,r13)
        mov     #TRY,r1
        cmp/gt  r1,r0
        bt      failed
    holding:
        bra     emit
        mov.w   @r10,r11
    failed:
        mov     #0,r0
        mov.w   r0,@(CNT,r13)
        mov.b   @(ACT0,r13),r0
        tst     #0x80,r0
        bt      fromground
        mov.b   @(TRIES,r13),r0     ! tried in the air: again once the move is over, then on
        cmp/eq  #GROUND,r0          ! the ground
        bt      yes
        add     #1,r0
        bra     again
        mov     r0,r2
    fromground:
        mov     #1,r2               ! again, once the move is over
        mov.b   @(TRIES,r13),r0
        tst     r0,r0
        bf      yes
    again:
        mov     r2,r0
        mov.b   r0,@(TRIES,r13)
        mov.b   @(JUMPED,r13),r0    ! with its stick, unless that has jumped
        cmp/eq  #1,r0
        bt      gate
        mov.w   @(START,r13),r0
        mov     r0,r1
        shll2   r0
        mov.w   @(r0,r12),r2
        add     r12,r0
        mov.b   @(3,r0),r0
        or      r2,r0
        tst     r0,r0
        bf      from
        add     #1,r1               ! not the pause before it again
    from:
        mov     r1,r0
        bra     gate
        mov.w   r0,@(POS,r13)
    ! the jump the up of its command began is undone, so the list goes on from the ground
    skipped:
        mov.b   @(JUMPED,r13),r0
        cmp/eq  #2,r0
        bf      yes
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bt      land
        cmp/eq  #13,r0
        bf      yes
    land:
        mov     r14,r4
        mov.l   =ACT_ST_SET,r1
        jsr     @r1
        mov     #0,r5
        mov     #0,r0
        mov.b   r0,@(6,r14)
        mov.b   r0,@(7,r14)
    yes:
        mov     #0,r0
        mov.b   r0,@(TRIES,r13)
        mov.w   r0,@(CNT,r13)
        mov.w   @(POS,r13),r0
        add     #1,r0
        mov.w   r0,@(POS,r13)
    gate:
        mov     #S_GATE,r0
        mov.b   r0,@(SUB,r13)
'''

PLAY_TAIL = '''    ! onto its pad, as if it faced as the point does (partner_play turns it)
    emit:
        mov.l   @(POINT,r13),r1
        mov.w   =0x1D2,r0
        mov.b   @(r0,r1),r1
        tst     r1,r1
        bt      write
        mov.w   =SIDES,r2
        tst     r2,r11
        bt      write
        xor     r2,r11
    write:
        mov.w   =0x4DC,r0
        mov.w   r11,@(r0,r14)
        bra     out
        mov     #1,r0
        .pool
    let:
        mov     #0,r1
        mov.w   =0x248,r0
        mov.b   r1,@(r0,r14)        ! hyper_stop_flag
        mov     #0,r0
        mov.w   r0,@(LEFT,r13)
        mov.b   r0,@(PHASE,r13)
    out:
        lds.l   @r15+,pr
        mov.l   @r15+,r10
        mov.l   @r15+,r11
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    '''


def code_play():
    """r4 = the partner, r5 = the state: its input for this frame. r0 = 1 it acts, 0 it is let go."""
    return assemble(PLAY_HEAD + PLAY_LIST + PLAY_TAIL, consts=CONSTS)


TIMED_LIST = '''
    list:
        mov.w   @(TOTAL,r13),r0
        add     #1,r0
        mov.w   r0,@(TOTAL,r13)
        mov.w   =LIMIT,r1
        cmp/gt  r1,r0
        bf      step
    tofinish:
        bra     finish
        nop
    step:
        mov     #SKIP,r0            ! a command throw, refused: the jump its up began is undone,
        mov.b   @(r0,r13),r1
        tst     r1,r1
        bt      going
        mov     #0,r1
        mov.b   r1,@(r0,r13)        ! and that up is unread until it is let go (JUMPED)
        mov     #1,r0
        mov.b   r0,@(JUMPED,r13)
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #2,r0
        bt      land
        cmp/eq  #13,r0
        bf      going
    land:
        mov     r14,r4
        mov.l   =ACT_ST_SET,r1
        jsr     @r1
        mov     #0,r5
        mov     #0,r0
        mov.b   r0,@(6,r14)
        mov.b   r0,@(7,r14)
    going:
        mov.w   @(POS,r13),r0
        mov     r0,r10              ! r10 = the frame
        mov.l   =VS,r2
        mov.b   @(6,r2),r0          ! game_stop: a hyper combo's flash. Time stands
        tst     r0,r0
        bt      runs
        tst     r10,r10
        bt      stands
        add     #-1,r10
    stands:
        bra     read
        nop
    runs:
        mov.w   @(COUNT,r13),r0
        cmp/ge  r0,r10
        bt      finish
        mov     r10,r0
        add     #1,r0
        mov.w   r0,@(POS,r13)
    read:
        mov     r10,r0
        add     r0,r0
        mov.w   @(r0,r12),r11
        mov.b   @(JUMPED,r13),r0
        tst     r0,r0
        bt      emit
        mov.w   =0x2000,r0
        tst     r0,r11
        bt      letgo
        not     r0,r0
        bra     emit
        and     r0,r11
    letgo:
        mov     #0,r0
        bra     emit
        mov.b   r0,@(JUMPED,r13)
    finish:
        mov     #SETTLE,r0          ! its last press may not have begun its move yet (tandem.next)
        mov.w   r0,@(CNT,r13)
        mov     #P_LAST,r0
        mov.b   r0,@(PHASE,r13)
        bra     last
        nop
        .pool
'''


def code_timed_play():
    """`play` for the timed playback: one recorded frame a frame. The clock runs on through the
    partner's hit stop, as it does for a player's own hands: the recording was pressed to that
    rhythm, and the game keeps what is pressed in a hit stop."""
    return assemble(PLAY_HEAD + TIMED_LIST + PLAY_TAIL, consts=CONSTS)


def code_team_end():
    """team_end_ck(the point, its two partners): sends out those that stand free. Not in a tandem: a
    partner whose part is over leaves by itself (tandem.leave)."""
    return asm('''
        mov.b   @(2,r4),r0
        and     #1,r0
        shll2   r0
        shll2   r0
        shll    r0
        mov.l   ={tandem.state},r1
        mov.b   @(r0,r1),r0
        tst     r0,r0
        bf      stay
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        mov.l   r10,@-r15
        mov.l   =TEAM_END_REST,r1
        jmp     @r1
        nop
    stay:
        rts
        nop
    ''')


def code_charge():
    """com_tame_ck(r4 = the character, r5 = the command, r6 = its work): step 1 is the charge."""
    return asm('''
        ''' + SIDE_STATE.format(r='r4', d='r1') + '''
        mov.b   @(PHASE,r1),r0
        cmp/eq  #P_LIST,r0
        bf      old
        mov.l   @(PARTNER,r1),r0
        cmp/eq  r0,r4
        bf      old
        mov.b   @r6,r0
        cmp/eq  #1,r0
        bf      old
        mov     #2,r0
        mov.b   r0,@r6
    old:
        mov.w   =0x525,r0
        mov.l   r14,@-r15
        mov.b   @(r0,r4),r3
        tst     r3,r3
        bt      person
        mov.l   =TAME_REST,r1
        jmp     @r1
        nop
    person:
        mov     r6,r14
        mov.l   =TAME_RUN,r1
        jmp     @r1
        nop
    ''')


def code_motion():
    """com_nml_lever(r4 = the character, r5 = the command, r6 = its work)."""
    return asm('''
        ''' + SIDE_STATE.format(r='r4', d='r1') + '''
        mov.b   @(PHASE,r1),r0
        cmp/eq  #P_LIST,r0
        bf      old
        mov.l   @(PARTNER,r1),r0
        cmp/eq  r0,r4
        bf      old
        mov.b   @(2,r6),r0          ! only the first direction so far
        cmp/eq  #1,r0
        bf      old
        mov.w   =0x34A,r0
        mov.w   @(r0,r4),r2
        mov.w   =LEVER,r3
        and     r3,r2
        mov.w   @(8,r5),r0
        extu.w  r0,r0
        cmp/eq  r0,r2
        bf      old
        mov.l   =NML_START,r1       ! still held: begun again
        jmp     @r1
        nop
    old:
        mov.l   =NML_LEVER,r1
        jmp     @r1
        nop
    ''')


def code_refuse():
    """com_ok(r4 = the character, r5 = the command, r6 = its work, r7 = the buttons): the command is
    done, may its move start? A command throw's never does for the tandem's two. The partner: its
    buttons are unread, every command begins again and the list goes on (SKIP). The point: where the
    game would have said yes, no, and the buttons are unread."""
    return asm('''
        ''' + SIDE_STATE.format(r='r4', d='r1') + '''
        mov.b   @(PHASE,r1),r0
        tst     r0,r0
        bt      toold
        mov.b   @(1,r4),r0          ! pl_type
        extu.b  r0,r2
        shll16  r2
        mov.w   @r5,r0
        shll8   r0
        or      r0,r2
        mov.w   @(4,r5),r0
        or      r0,r2
        mov.l   ={tandem.throws},r3
        mov.l   @(PARTNER,r1),r0
        cmp/eq  r0,r4
        bt      scan
        mov.l   @(POINT,r1),r0
        cmp/eq  r0,r4
        bf      toold
        add     #POINT_FROM,r3
    scan:
        mov.l   @r3+,r0
        tst     r0,r0
        bt      toold
        cmp/eq  r0,r2
        bf      scan
        mov.l   @(PARTNER,r1),r0
        cmp/eq  r0,r4
        bt      partner
        sts.l   pr,@-r15
        mov.l   r4,@-r15
        bsr     old
        nop
        mov.l   @r15+,r4
        lds.l   @r15+,pr
        tst     r0,r0
        bf      unread
        rts
        nop
    toold:
        bra     old
        nop
    partner:
        mov.b   @(PHASE,r1),r0
        cmp/eq  #P_LIST,r0
        bf      unread
        mov     #SKIP,r0
        mov     #1,r2
        mov.b   r2,@(r0,r1)
        mov.w   =0x3E4,r0           ! the command works, com_w to vcounter_w
        add     r4,r0
        mov     #0,r2
        mov     #32,r3
    clear:
        mov.l   r2,@-r0
        dt      r3
        bf      clear
    unread:
        mov.w   =0xFC0F,r3          ! all but the buttons
        mov.w   =0x348,r0           ! pl_now_lvbt
        mov.w   @(r0,r4),r2
        and     r3,r2
        mov.w   r2,@(r0,r4)
        add     #6,r0               ! pl_sw_now
        mov.w   @(r0,r4),r2
        and     r3,r2
        mov.w   r2,@(r0,r4)
        add     #4,r0               ! pl_stop_now
        mov.w   @(r0,r4),r2
        and     r3,r2
        mov.w   r2,@(r0,r4)
        rts
        mov     #0,r0
    old:
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        sts.l   pr,@-r15
        add     #-8,r15
        mov.l   r6,@r15
        mov.l   =COM_OK_REST,r1
        jmp     @r1
        mov     r4,r13
    ''')


def code_reach(rest):
    """pl_catch_ck, pl_catch_ck2(r4): whom its throw box reaches. No one, for the tandem's two, so a
    direction and a heavy button up close is the normal attack, on the ground and in the air."""
    return asm('''
        ''' + SIDE_STATE.format(r='r4', d='r1') + '''
        mov.b   @(PHASE,r1),r0
        tst     r0,r0
        bt      old
        mov.l   @(PARTNER,r1),r0
        cmp/eq  r0,r4
        bt      noone
        mov.l   @(POINT,r1),r0
        cmp/eq  r0,r4
        bf      old
    noone:
        rts
        mov     #0,r0
    old:
        mov.l   r14,@-r15
        mov     r4,r14
        mov.l   =VS,r4
        sts.l   pr,@-r15
        mov.b   @(1,r4),r0
        mov.l   =''' + rest + ''',r1
        jmp     @r1
        extu.b  r0,r0
    ''')


def throws_table():
    """THROWS as com_ok's hook compares them, checked against the characters' own commands."""
    for char, n, sp, name in THROWS:
        d = game_files.read(f'S_PL{char:02X}A.BIN')
        found = [o for o in range(0, len(d) - 16, 2)
                 if struct.unpack_from('<H', d, o)[0] == n and struct.unpack_from('<HH', d, o + 4) == (sp, 0)
                 and not d[o + 2] and d[o + 3] & 0x0E == 0 and _keys(d, o + 8, n, char)]
        assert len(found) == 1, (name, [hex(o) for o in found])
    return b''.join(struct.pack('<I', c << 16 | n << 8 | sp) for c, n, sp, _ in THROWS + ADDED_THROWS) + bytes(4)


def _keys(d, o, n, char):
    """Are a command's inputs at `o`? Its directions (none for a turn of the stick), then the buttons."""
    words = struct.unpack_from('<8H', d, o)
    k = 0
    while k < 7 and words[k] and not words[k] & ~0x3C00:
        k += 1
    if n == 4 and char in (0x0A, 0x1E, 0x22, 0x23) and k == 0 and words[0] & ~0x03F0 == 0 and words[1] & ~0x03F0 == 0:
        k = 4                                      # a string of presses: the Shun Goku Satsus
    return (k > 0 or n == 4) and words[k] != 0 and words[k] & ~0x03F0 == 0


def code_stop_clr():
    """pl_hyper_stop_clr(r4): the flash calls it when it is over. Not in the freeze."""
    return asm('''
        ''' + SIDE_STATE.format(r='r4', d='r1') + '''
        mov.b   @(PHASE,r1),r0
        cmp/eq  #P_FREEZE,r0
        bt      stay
        mov.l   r14,@-r15
        mov     r4,r14
        mov.l   r13,@-r15
        mov     #1,r13
        mov.w   =0x248,r2
        mov     r13,r3
        mov.l   =STOP_CLR_REST,r1
        jmp     @r1
        nop
    stay:
        rts
        nop
    ''')


def row_variants():
    """The playbacks, picked on the Tandem Attack row of patch_notes.html (tools/patch_notes.py VARIANTS)."""
    return ('Playback', [('tandem', 'in order (like JoJo)'), ('tandem_timed', 'as timed')])


HEADER = '''# Tandem Attack (Marvelous Mayhem). Generated by tools/tandem.py; edit that, not this file.
#
# LP + LK + assist 1, or HP + HK + assist 2 (1 level): the fight freezes, the player presses a
# string of moves, and that partner jumps in and does them while the point plays on. That
# partner's assist button makes the freeze longer for 1 level, or the other one swaps partner for 2.
# See tools/tandem.py for how it works.'''


HEADER_TIMED = '''# Tandem Attack, playback as timed. Generated by tools/tandem.py; edit that, not this file.
# An option of tandem: the partner is given the freeze's stick and buttons frame by frame.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    at = lambda a, n=4: d[a - LOAD:a - LOAD + n]
    assert struct.unpack('<I', at(FRAME_LIT))[0] == RED_RECOVER
    assert at(TEAM_END_CK, 10).hex(' ') == TEAM_END_OLD and TEAM_END_CK % 4 == 2
    assert at(TAME_CK, 10).hex(' ') == TAME_OLD and TAME_CK % 4 == 2
    assert at(STOP_CLR, 12).hex(' ') == STOP_CLR_OLD and STOP_CLR % 4 == 0
    for a, old in ((COM_OK, COM_OK_OLD), (CATCH_CK, CATCH_CK_OLD), (CATCH_CK2, CATCH_CK2_OLD)):
        assert at(a, 12).hex(' ') == old and a % 4 == 0
    assert struct.unpack('<II', at(LEVER_LIT - 4, 8)) == (NML_START, NML_LEVER)
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN',
         PP.hook_line('tandem.who', "each character's frame start"),
         caves.edit_line(FRAME_LIT, at(FRAME_LIT), '{tandem.frame}', 'vital_red_recover -> the tandem, then it'),
         caves.edit_line(TEAM_END_CK, at(TEAM_END_CK, 10), '01 d0 2b 40 09 00 {tandem.team_end}',
                         "team_end_ck -> not for a side in a tandem"),
         caves.edit_line(STOP_CLR, at(STOP_CLR, 12), '01 d0 2b 40 09 00 09 00 {tandem.stop_clr}',
                         "pl_hyper_stop_clr -> not in a tandem's freeze"),
         caves.edit_line(TAME_CK, at(TAME_CK, 10), '01 d0 2b 40 09 00 {tandem.charge}',
                         "com_tame_ck -> no charge needed by a tandem's partner"),
         caves.edit_line(COM_OK, at(COM_OK, 12), '01 d0 2b 40 09 00 09 00 {tandem.refuse}',
                         "com_ok -> no command throw for a tandem's two"),
         caves.edit_line(CATCH_CK, at(CATCH_CK, 12), '01 d0 2b 40 09 00 09 00 {tandem.reach}',
                         "pl_catch_ck -> no throw in reach for a tandem's two"),
         caves.edit_line(CATCH_CK2, at(CATCH_CK2, 12), '01 d0 2b 40 09 00 09 00 {tandem.reach2}',
                         "pl_catch_ck2 -> the same"),
         caves.edit_line(LEVER_LIT, at(LEVER_LIT), '{tandem.motion}', "com_nml_lever -> a held first direction stays fresh for the partner"),
         '', '# The code and its state: pieces the build places in free space (tools/caves.py).']
    total = 0
    for name, fn, note in (('who', code_who, "each character's frame start: the command, the partner's input"),
                           ('activate', code_activate, 'the command, the checks, the cost, the flash and freeze'),
                           ('frame', code_frame, 'each frame: the freeze, the ends, team_no kept goes back'),
                           ('extend', code_extend, 'an assist button in the freeze: longer'),
                           ('open', code_open, 'the list'),
                           ('swap', code_swap, "the other partner's button in the freeze: a part for it"),
                           ('deal', code_deal, 'the freeze ends: the first part'),
                           ('turn', code_turn, 'the other part'),
                           ('next', code_next, 'the next partner comes in'),
                           ('leave', code_leave, 'the one before ends its move'),
                           ('gone', code_gone, 'and is forgotten'),
                           ('record', code_record, "a freeze frame's input onto the list"),
                           ('enter', code_enter, 'the partner jumps in'),
                           ('come', code_come, 'its way in'),
                           ('closing', code_closing, 'is its dash still on the way to the opponent?'),
                           ('ready', code_ready, 'can the partner start its next move?'),
                           ('landing', code_landing, 'does its next press wait for the ground?'),
                           ('cap', code_cap, 'how long is a stick position played?'),
                           ('waits', code_waits, 'may a pause in its jump go on?'),
                           ('play', code_play, "the partner's input from the list"),
                           ('team_end', code_team_end, 'team_end_ck, not for a side in a tandem'),
                           ('stop_clr', code_stop_clr, "pl_hyper_stop_clr, not in a tandem's freeze"),
                           ('charge', code_charge, 'com_tame_ck, with no charge for the partner'),
                           ('motion', code_motion, "com_nml_lever, the first direction kept fresh for the partner"),
                           ('refuse', code_refuse, 'com_ok, no command throws for the two'),
                           ('reach', lambda: code_reach('CATCH_REST'), 'pl_catch_ck, no one in reach for the two'),
                           ('reach2', lambda: code_reach('CATCH2_REST'), 'pl_catch_ck2, the same')):
        c, r = fn()
        L += caves.piece_lines('tandem.' + name, c, r, note=note)
        total += len(c)
    L += caves.piece_lines('tandem.throws', throws_table(), note="the command throws: character, com[0], move number")
    L += caves.piece_lines('tandem.state', bytes(2 * SIDE_PARTS), note='32 bytes a side, then 32 a side for the parts: see CONSTS in tools/tandem.py')
    L += caves.piece_lines('tandem.modes', bytes(12), note="another playback's play, record and pause (tandem_timed), or 0")
    L += caves.piece_lines('tandem.runs', bytes(2 * ROOM), note='the list, ROOM bytes a side')
    L += caves.piece_lines('tandem.com', bytes(32), note="the command's own work, 16 bytes a side")
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({total} bytes of code)')
    if len(sys.argv) > 1:
        return
    L = HEADER_TIMED.splitlines() + ['', 'file /1ST_READ.BIN',
         caves.edit_line('tandem.modes+00', bytes(4), '{tandem_timed.play}', "the partner's input"),
         caves.edit_line('tandem.modes+04', bytes(4), '{tandem_timed.record}', "a freeze frame's input"),
         caves.edit_line('tandem.modes+08', bytes(4), '{tandem_timed.pause}', 'the pause before the recording'), '']
    for name, fn, note in (('play', code_timed_play, "the partner's input, a recorded frame a frame"),
                           ('record', code_timed_record, "a freeze frame's stick and buttons"),
                           ('pause', code_timed_pause, 'the pause before it: the gauge fills, then a flash'),
                           ('trim', code_timed_trim, 'does the recording start, and with what stick before it?')):
        c, r = fn()
        L += caves.piece_lines('tandem_timed.' + name, c, r, note=note)
    OUT_TIMED.write_text('\n'.join(L) + '\n')
    print(f'wrote {OUT_TIMED.name}')


if __name__ == '__main__':
    main()
