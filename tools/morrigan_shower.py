"""Morrigan's Finishing Shower of bats (Marvelous Mayhem): writes patches/morrigan_shower.patch.

  python tools/morrigan_shower.py [OUT]       (OUT defaults to the patch above)

A hyper combo from Morrigan's unused animations: down, down-back, back + both punches, on
the ground or in the air, 1 bar; in the air once a jump (any number of times in a super
jump). She holds her place and spreads her wings (the hyper flash and her Finishing Shower
shout), and sixteen bats fly from her wings in bursts of PER_BURST, EVERY frames apart, one
more for each punch pressed before the second burst leaves, up to MAX_SHOTS; then she holds
her finish FINISH_TIME frames (long enough that a second Shower does not combo after the
first) and stands, or falls as from a jump. Each bat leaves along her facing, fanned FAN
degrees up from level by its place in the burst, flies straight STRAIGHT frames, then steers
at its own point on the opponent, picked at random near his middle as it leaves, turning at
most TURN degrees a frame. A bat gives up and flies straight on, off the screen, when the
point is more than LOSE degrees off its heading or when turning on would take it more than
GIVE_UP degrees from the way it set out: from right above or beside him, or as he jumps or
dashes, bats miss. The first bat is faster, leaves level and holds the opponent on his feet
in a heavy hit stun; the others knock him into the air, as the ground Finishing Shower's.
Every bat but each burst's NOCHIP_PLACE-th (counting from 0) does chip damage. A bat
bursts where it hits or on the floor. On the ground it is also a delayed hyper combo: during
a partner's hyper, the same command brings Morrigan in, and she does it as she lands.

The art is in her file and nothing plays it (PL03_DAT.BIN, group 22, Char_Super): 22/0
(her wings opening, 30 frames, cg_type 1 on its last frame), 22/1 (the same pose held: 4
frames, 64, then a long hold the code ends), 22/2 (the finish), 22/3 (a bat-shaped flash,
then a sparkling bat, looping) and 22/4 (a burst).

How it works (names are the NAOMI decompilation's, s_pl03.c and shl03_00.c; the new code
is pieces the build places in free space in 1ST_READ.BIN, tools/caves.py):

 - Her code is S_PL03A.BIN to S_PL03F.BIN, one copy for each player slot, loaded
   0x8000 apart from 0x8CE30000. pl03_tbl (file 0x5358) is her routine table, and
   pl03_sp_atck's table of special moves is at file 0x54BC (16 entries).
 - `morrigan_shower.com` (pl03_tbl[1], file 0x535C, the command check): com_nml_ck
   (0x8C054E58) on the record `morrigan_shower.rec` (3 steps, COM_HYPER | COM_ALL_SW, no
   ground or air flag, special move SP_NO, down, down-back, back, punch) with the command
   work com_w11 (+0x3C4, which her code never uses). Then a bar (*gauge_level, +0x40C),
   and in the air (pl_stance +0x1F9 = STANCE_AIR) in a normal jump (sjump_flag +0x1FC =
   0) no air special yet (jump_com_cnt +0x1D4, which it counts). Then routine_1 to 3 = 0,
   pl_sp_type (+0x1E9) = SP_NO, act_st_set(N_SUPER), as her ground hypers start.
   Otherwise on to pl03_com_ck, so her own commands are as they were (a half circle back
   + one punch is still Vector Drain).
 - `morrigan_shower.delay` (pl03_tbl[13], file 0x538C, TBL_DELAY_CK: the check
   pl_delay_hyper_ck runs on the point's partner during the point's hyper, with the
   point's buttons copied in): the same command on com_w11 and a bar, then
   delay_sp_type (+0x258) = SP_NO and 1, a delayed hyper combo; the point tags out and
   act_change_hyper_move starts the move once she lands, standing (pl_sp_type =
   delay_sp_type, act_st_set(N_SUPER)). Otherwise on to pl03_delay_ck, her own three.
   No partner can come in with an air hyper: a delayed hyper starts on the floor.
 - `morrigan_shower.sp` (pl_sp_tbl[SP_NO], file 0x54E4, one of the table's sp_soul
   fillers that no command sets), by routine_2, as Dan's sp_jburaiken (s_pl23.c):
     0 the start: pl_dir_set, pl_sp_ef_set, her speeds to 0 (she holds her place, her
       stance as it was), 22/0; as a delayed hyper (team_type +0x255 = 6),
       stop_move_flag (+0x3F0) = 0xFF and stop_move_timer (+0x3F1) = 16, so she moves
       through her partner's flash, as her own Finishing Shower does;
     1 the wings: stop_move_timer = 2 as a delayed hyper, else 0; 22/0 until its last
       frame's cg_type, then stop_move_flag and stop_move_timer = 0, pl_hyper_start (the
       flash, the bar), 22/1, timer0 = FIRST_WAIT (frames to the next bat), timer1 (+0x1E) =
       SHOTS (bats to fire), routine_3 = 0 (bats fired);
     2 the firing: a punch newly pressed (pl_now_lvbt +0x348 & 0x0300) while no more
       than MASH_UNTIL are fired (before the second burst) adds one to timer1, up to
       MAX_SHOTS. When timer0 runs out it starts again at EVERY and, while fewer than
       timer1 are fired, up to PER_BURST bats leave at once (shl03_00_set(her, 1, n), the
       air Soul Fist's work; n, its sub_type, which shl03_00 only stores: bits 0-1 the
       LAUNCH point by its place in the burst (LAUNCH_OF), bit 2 the first bat, bits 4-6
       its place in the burst; its routine is replaced by `morrigan_shower.bat`;
       shl03_00_set returns nothing, so the work is the one work_get put at the end of the
       shots' chain, Work_chain_end[CHAIN_SHL], if that changed), with one shot sound a
       burst (pl_se_req 72, the ground Finishing Shower's); with all fired, 22/2;
     3 the finish: 22/2 for FINISH_TIME frames, her recovery (its one frame loops onto
       itself, so pl_char_move never reports its end), then in the air acc.y = the jump's gravity
       and pl_jump_ret, the fall of a jump, and on the ground pl_stand_ret.
   In steps 2 and 3, delay_timer (+0x3F8) = 2 and hyper_bg_tm (+0x328) = 5 each frame:
   the dark screen and the window for a delayed hyper combo, as her other hypers.
 - `morrigan_shower.bat` (a bat's routine, jmp_addr +0x10): the first frame,
   shl03_00_main (shl03_00_init: the work takes her animation data, then the air Soul
   Fist's start), then its own: dm_flag 0 (no shot can cancel it, as the ground
   Shower's), record AT_BAT (AT_NOCHIP for a burst's NOCHIP_PLACE-th), the place
   LAUNCH[n] from her (in front of her by her facing, disp_dir +0x130, which the work
   takes from her), and its launch heading: FAN[its place] degrees up from her facing, at
   SPEED dots a frame (in dots, then units: x DOT_X, DOT_Y); facing left it sets sub_type
   bit 3, so the bat knows the way it set out after its own disp_dir follows its flight.
   Then 22/3 from its flash. The first bat (sub_type bit 2) instead has record AT_FIRST,
   atck_attr (+0x1AC) ATR_BACK_WORK (so the slide of a ground hit is the record's power,
   not the step table of its strength: dm_zuri's guard_back_set), FIRST_FAN (level) at
   FIRST_SPEED, and starts on 22/3's first bat frame (pl_char_set2 at frame BAT_LIVE),
   its attack box out at once, steering from its next frame. Its point on him: two draws
   of the game's own generator (nlRand, 0x8C11E730), up to SPREAD_X dots across and
   SPREAD_Y up or down from his middle, kept in units in the bat's timer0 and timer1
   (+0x1C, +0x1E, which shl03_00 never uses), so it follows him without jitter. For
   STRAIGHT frames (routine_3 counts them) it flies on its launch heading. Each frame
   after, toward its point on her opponent's point character (target_w +0x20C, near
   AIM_Y above his feet): with the point within TURN degrees of its heading (its heading .
   the way there >= cos(TURN) x speed x distance) it aims straight at it; within LOSE
   degrees it turns TURN degrees toward it (the heading rotated by +-TURN, the side by the
   sign of heading x the way there); the new heading is drawn facing the way it flies.
   If the point is farther off than LOSE, or the new heading . its launch heading (FAN
   by sub_type bits 4-6, x mirrored by bit 3) is below 0, more than GIVE_UP degrees from
   the way it set out, the bat gives up (routine_2 = 1, which shl03_00 never uses) and
   keeps its speed from then on, and after LOST_LIFE frames (routine_3 counts them)
   routine_0 = 2, shl03_00_end, ends it if the screen's side or the floor hasn't (a bat
   going up would never leave by x). Then shl03_00_main runs it as an air Soul Fist (it
   moves by its speed, hits, ends on the floor or off the screen's side, scr_in_x_ck);
   when it has just hit or reached the floor (routine_1 0 -> 1), pl_char_set(Char_Super,
   BURST): 22/4, the bat's burst, instead of the Soul Fist's (21/14).
 - Data (PL03_DAT.BIN): hit record AT_BAT (section 8, 28 bytes; 0x4D to 0x7F are
   empty), a copy of 0x45, the ground Shower's (a hyper's, reaction 2: the opponent
   stays in the air until he lands, heavy), with damage DAMAGE; AT_FIRST, the same with
   reaction 0 (a ground hit: the heavy reaction, 24 frames, on his feet) and power 0 (the
   shortest slide). AT_NOCHIP, AT_BAT with NO_CHIP in hit_flag (byte 0x12): each burst's
   NOCHIP_PLACE-th bat takes it and does no chip damage on a guard; the others chip 1 (a
   hyper's hit chips damage / 8, at least 1). The bat's own frames already have an attack box: 22/3's flash (its
   first BAT_LIVE frames, 11 game frames) has no frame boxes, its bat frames have 0x3A
   (attack box 71, as the Soul Fist's 0x35 and 0x36), and 22/4 has none, as the Soul
   Fist's burst. 22/0 to 22/2 get frame boxes JUMP_BOX (her jump's body boxes) instead of
   1, her standing ones. 22/0's last frame (the flash) asks for voice SHOUT (cg_se, byte
   12), the shout 22/25 (the ground Shower's start) asks for.
"""
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sh4asm import assemble  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'morrigan_shower.patch'

CODE_FILES = [f'S_PL03{s}.BIN' for s in 'ABCDEF']
SLOT0, SLOT = 0x0CE30000, 0x8000
TBL_COM = 0x535C                               # pl03_tbl[1]
COM_CK = 0x24                                  # pl03_com_ck, from the slot's start
TBL_DELAY = 0x538C                             # pl03_tbl[13] (TBL_DELAY_CK)
DELAY_CK = 0x614                               # pl03_delay_ck, from the slot's start
SP_TBL = 0x54BC                                # pl03_sp_atck's table
SP_NO = 10                                     # an sp_soul filler: no command sets it
SP_SOUL = 0x1EC0                               # sp_soul, the filler's routine
REC = (3, 0x8100, SP_NO, 0, 0x1000, 0x1400, 0x0400, 0x0300)   # COM_HYPER | COM_ALL_SW: ground or air

DAT = 'PL03_DAT.BIN'
SUPER = 22                                     # Char_Super
WINGS, FIRE, FINISH, BAT, BURST = 0, 1, 2, 3, 4
OLD_BODY, JUMP_BOX = 1, 3                      # her standing frame boxes -> her jump's
BAT_BOX = 0x3A                                 # 22/3's bat frames' own frame boxes (attack box 71)
BAT_LIVE = 9                                   # 22/3's first bat frame, after its flash
AT_BAT, AT_BASE, DAMAGE = 0x4D, 0x45, 4        # the bat's record: the ground Shower's, 4 damage
AT_FIRST = 0x4E                                # the first bat's: the same, reaction 0 (heavy stun)
AT_NOCHIP = 0x4F                               # every other bat's: AT_BAT with no chip damage on a guard
NO_CHIP = 0x02                                 # HIT_DATA hit_flag (byte 0x12): a guarded hit does no chip damage
SHOUT = 26                                     # her Finishing Shower shout (22/25's cg_se)

FIRST_WAIT = 4                                 # 22/1's first frame, before the first bat
SHOTS, EVERY = 16, 12                          # bats in all; frames from one burst to the next
PER_BURST = 6                                  # bats a burst, at once
NOCHIP_PLACE = 5                               # the one bat of each burst that does no chip damage
LAUNCH_OF = (0, 2, 1, 3, 2, 1)                 # each burst place's wing point: the higher fans from the higher points
MAX_SHOTS = 20                                 # one more for each punch pressed while firing, at most
MASH_UNTIL = PER_BURST                         # punches count only until the second burst leaves
PUNCH_NOW = 0x348                              # pl_now_lvbt: buttons newly pressed (punches 0x0300)
SE_SHOT = 72                                   # the ground Shower's shot sound
FINISH_TIME = 48                               # 22/2's one frame (it loops onto itself): her recovery
DOT_X, DOT_Y = 1.6666666, 2.142857             # units in a dot, across and up
SPEED = 9.0                                    # dots a frame
FIRST_SPEED = 14.0                             # the first bat's
TURN = 3.0                                     # degrees a frame a bat can turn toward him
LOSE = 120.0                                   # degrees off its heading he can be before a bat gives up
GIVE_UP = 90.0                                 # degrees from its launch heading a bat can end up (the code tests the sign of a dot product)
STRAIGHT = 6                                  # frames a bat flies on its launch heading before it homes
FAN = (40.0, 28.0, 16.0, 4.0, -8.0, -20.0)     # its launch heading, degrees up from her facing, by its place in the burst
FIRST_FAN = 0.0                                # the first bat's: level
LOST_LIFE = 90                                 # frames a lost bat flies on, straight, at most
SPREAD_X, SPREAD_Y = 12, 25                    # dots: each bat's own point on him, at random this far from his middle
AIM_Y = 40.0                                   # dots above the opponent's feet
# where the bats leave from, dots (forward, up) from her feet: along her wings, behind her
LAUNCH = ((-60, 108), (-62, 56), (-45, 80), (-40, 36))
FLASH = (-16.0, 48.0)                          # pl_hyper_start's offset, dots (Dan's air Buraiken's)
GRAVITY = -0.375                               # dots a frame, each frame (pl_act.c jump_ret_set)

N_SUPER = 29
ENGINE = dict(COM_NML_CK=0x8C054E58, ACT_ST_SET=0x8C0530D8, CHAR_SET=0x8C034E8C, CHAR_SET2=0x8C034F54,
              CHAR_MOVE=0x8C034DEE, DIR_SET=0x8C05218A, SP_EF_SET=0x8C05115A,
              HYPER_START=0x8C050834, JUMP_RET=0x8C05176E, STAND_RET=0x8C051648, SE_REQ=0x8C04223A,
              SHL_SET=0x8C062148, SHL_MAIN=0x8C062196, NLRAND=0x8C11E730)
WORK_CHAIN_END, CHAIN_SHL = 0x8C287A94, 1          # hit_work.c Work_chain_end[], the shots' chain


def f32(v):
    return struct.unpack('<I', struct.pack('<f', v))[0]


def longs(**kw):
    """.long lines: engine routines by name, other values as given."""
    return '\n'.join(f'    .long {k}, {ENGINE.get(k, v)}' for k, v in kw.items())


def char_set(reg, no):
    return f'''
    mov.l   =CHAR_SET,r1
    mov     {reg},r4
    mov     #{SUPER},r5
    jsr     @r1                 ! pl_char_set(w, Char_Super, {no})
    mov     #{no},r6'''


def call(name, reg='r14'):
    return f'''
    mov.l   ={name},r1
    jsr     @r1
    mov     {reg},r4'''


def code_delay():
    """pl03_tbl[13], her delayed hyper check (the DHC): the Shower's command and a bar set
    delay_sp_type to SP_NO; otherwise her own pl03_delay_ck."""
    src = f'''
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.w   =K1A4,r0
    mov.b   @(r0,r14),r13
    extu.b  r13,r13
    shll16  r13
    shlr    r13                 ! work_no * 0x8000
    mov.l   =S_PL,r2
    add     r2,r13              ! her code copy
    mov.l   =REC,r5
    mov.w   =K3C4,r6
    add     r14,r6              ! com_w11
    mov.l   =COM_NML_CK,r1
    jsr     @r1
    mov     r14,r4
    extu.b  r0,r0
    tst     r0,r0
    bt      orig                ! not done
    mov.w   =K40C,r0
    mov.l   @(r0,r14),r2
    mov.b   @r2,r3
    tst     r3,r3
    bt      orig                ! no bar
    mov.w   =K258,r0
    mov     #{SP_NO},r1
    mov.b   r1,@(r0,r14)        ! delay_sp_type: the Shower, once she is in
    mov     #1,r0
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
orig:
    mov.w   =KDELAY,r1
    add     r13,r1              ! pl03_delay_ck in her copy
    mov     r14,r4
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    jmp     @r1
    mov.l   @r15+,r14
    .word   K1A4, 0x1A4
    .word   K3C4, 0x3C4
    .word   K40C, 0x40C
    .word   K258, 0x258
    .word   KDELAY, {DELAY_CK}
{longs(S_PL=SLOT0, REC='{morrigan_shower.rec}', COM_NML_CK=0)}
'''
    return assemble(src)


def code_com():
    src = f'''
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.w   =K1A4,r0
    mov.b   @(r0,r14),r13
    extu.b  r13,r13
    shll16  r13
    shlr    r13                 ! work_no * 0x8000
    mov.l   =S_PL,r2
    add     r2,r13              ! her code copy
    mov.l   =REC,r5
    mov.w   =K3C4,r6
    add     r14,r6              ! com_w11
    mov.l   =COM_NML_CK,r1
    jsr     @r1
    mov     r14,r4
    extu.b  r0,r0
    tst     r0,r0
    bt      orig                ! not done
    mov.w   =K40C,r0
    mov.l   @(r0,r14),r2
    mov.b   @r2,r3
    tst     r3,r3
    bt      orig                ! no bar
    mov.w   =K1F9,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #2,r0
    bf      go                  ! on the ground
    mov.w   =K1FC,r0
    mov.b   @(r0,r14),r0
    tst     r0,r0
    bf      go                  ! a super jump: any number
    mov.w   =K1D4,r0
    mov.b   @(r0,r14),r1
    tst     r1,r1
    bf      orig                ! one air special a jump
    add     #1,r1
    mov.b   r1,@(r0,r14)
go:
    mov     #0,r0
    mov.b   r0,@(5,r14)         ! routine_1 PL_NORM
    mov.b   r0,@(6,r14)
    mov.b   r0,@(7,r14)
    mov.w   =K1E9,r0
    mov     #{SP_NO},r1
    mov.b   r1,@(r0,r14)        ! pl_sp_type
    mov.l   =ACT_ST_SET,r1
    mov     r14,r4
    jsr     @r1                 ! act_st_set(her, N_SUPER)
    mov     #{N_SUPER},r5
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
orig:
    mov.w   =KCOM,r1
    add     r13,r1              ! pl03_com_ck in her copy
    mov     r14,r4
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    jmp     @r1
    mov.l   @r15+,r14
    .word   K1A4, 0x1A4
    .word   K3C4, 0x3C4
    .word   K40C, 0x40C
    .word   K1FC, 0x1FC
    .word   K1D4, 0x1D4
    .word   K1E9, 0x1E9
    .word   K1F9, 0x1F9
    .word   KCOM, {COM_CK}
{longs(S_PL=SLOT0, REC='{morrigan_shower.rec}', COM_NML_CK=0, ACT_ST_SET=0)}
'''
    return assemble(src)


def code_sp():
    assert GIVE_UP == 90.0
    assert MAX_SHOTS < 128 and SHOTS <= MAX_SHOTS and len(LAUNCH_OF) == len(FAN) == PER_BURST
    lof = '\n'.join(f'    .long   LOF{k}, {n}' for k, n in enumerate(LAUNCH_OF))
    src = f'''
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    sts.l   pr,@-r15
    add     #-12,r15            ! a VEC3 for pl_hyper_start
    mov     r4,r14
    mov.b   @(6,r14),r0         ! routine_2
    cmp/eq  #0,r0
    bt      start
    cmp/eq  #1,r0
    bt      wings
    mov     #2,r1
    mov.w   =K3F8,r0
    mov.b   r1,@(r0,r14)        ! delay_timer: the delayed hyper window
    mov     #5,r1
    mov.w   =K328,r0
    mov.b   r1,@(r0,r14)        ! hyper_bg_tm: the dark screen
    mov.b   @(6,r14),r0
    cmp/eq  #2,r0
    bt      fire
    {call('CHAR_MOVE')}         ! 3: the finish (22/2 loops: timer0 ends it)
    mov.w   @(0x1C,r14),r0
    add     #-1,r0
    mov.w   r0,@(0x1C,r14)
    cmp/pl  r0
    bf      over
    bra     out
    nop
over:
    mov.w   =K1F9,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #2,r0
    bt      air
    {call('STAND_RET')}         ! on the ground: stand
    bra     out
    nop
air:
    mov.l   =GRAV,r1
    mov     r14,r2
    add     #0x6C,r2
    mov.l   r1,@r2              ! acc.y: a jump's gravity
    {call('JUMP_RET')}          ! the fall of a jump
    bra     out
    nop
start:
    mov.w   =K255,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #6,r0
    bf      own                 ! team_type 6: a delayed hyper (DHC)
    mov     #-1,r1
    mov.w   =K3F0,r0
    mov.b   r1,@(r0,r14)        ! stop_move_flag: she moves through her partner's flash
    mov     #16,r1
    mov.w   =K3F1,r0
    mov.b   r1,@(r0,r14)        ! stop_move_timer
own:
    mov     #1,r0
    mov.b   r0,@(6,r14)
    {call('DIR_SET')}
    {call('SP_EF_SET')}
    mov     r14,r2
    add     #0x5C,r2
    mov     #0,r1
    mov.l   r1,@r2              ! spd.x
    mov.l   r1,@(4,r2)          ! spd.y
    mov.l   r1,@(12,r2)         ! acc.x
    mov.l   r1,@(16,r2)         ! acc.y: she holds her place, on the ground or in the air
    {char_set('r14', WINGS)}
    bra     out
    nop
wings:
    mov.w   =K255,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #6,r0
    movt    r1
    shll    r1
    mov.w   =K3F1,r0
    mov.b   r1,@(r0,r14)        ! stop_move_timer: 2 for a DHC, else 0
    {call('CHAR_MOVE')}
    mov.w   =K141,r0
    mov.b   @(r0,r14),r1
    tst     r1,r1
    bt      out                 ! not the flash's frame yet
    mov     #0,r1
    mov.b   r1,@(r0,r14)        ! cg_type 0
    mov.w   =K3F0,r0
    mov.b   r1,@(r0,r14)        ! stop_move_flag
    mov.w   =K3F1,r0
    mov.b   r1,@(r0,r14)        ! stop_move_timer
    mov.l   =FLASH_X,r1
    mov.l   r1,@r15
    mov.l   =FLASH_Y,r1
    mov.l   r1,@(4,r15)
    mov     #0,r1
    mov.l   r1,@(8,r15)
    mov.l   =HYPER_START,r1
    mov     r15,r5
    mov     #1,r6
    jsr     @r1                 ! pl_hyper_start(her, &ofs, 1): the flash, a bar
    mov     r14,r4
    mov     #2,r0
    mov.b   r0,@(6,r14)
    mov     #{FIRST_WAIT},r0
    mov.w   r0,@(0x1C,r14)      ! timer0: frames to the next bat
    mov     #{SHOTS},r0
    mov.w   r0,@(0x1E,r14)      ! timer1: bats to fire
    mov     #0,r0
    mov.b   r0,@(7,r14)         ! routine_3: bats fired
    {char_set('r14', FIRE)}
    bra     out
    nop
fire:
    {call('CHAR_MOVE')}
    mov.w   =K348,r0
    mov.w   @(r0,r14),r0        ! pl_now_lvbt
    shlr8   r0
    tst     #3,r0
    bt      count               ! no punch pressed
    mov.b   @(7,r14),r0
    mov     #{MASH_UNTIL},r1
    cmp/gt  r1,r0
    bt      count               ! past the mash window: the second burst is out
    mov.w   @(0x1E,r14),r0
    cmp/eq  #{MAX_SHOTS},r0
    bt      count               ! as many as there can be
    add     #1,r0
    mov.w   r0,@(0x1E,r14)      ! one bat more
count:
    mov.w   @(0x1C,r14),r0
    add     #-1,r0
    mov.w   r0,@(0x1C,r14)
    tst     r0,r0
    bf      out                 ! a burst every {EVERY} frames
    mov     #{EVERY},r0
    mov.w   r0,@(0x1C,r14)
    mov.b   @(7,r14),r0
    mov     r0,r6               ! bats fired
    mov.w   @(0x1E,r14),r0
    cmp/ge  r0,r6
    bt      finish              ! all fired
    mov     #0,r13              ! k: the bat's place in the burst
burst:
    mov.b   @(7,r14),r0
    mov     r0,r6               ! bats fired
    mov.w   @(0x1E,r14),r0
    cmp/ge  r0,r6
    bt      burst_end           ! all fired
    mov     r6,r0
    add     #1,r0
    mov.b   r0,@(7,r14)
    mov     r13,r1
    shll2   r1
    mova    =LOF0,r0
    mov.l   @(r0,r1),r5         ! its wing point
    mov     r13,r0
    shll2   r0
    shll2   r0
    or      r0,r5               ! and its place, << 4
    tst     r6,r6
    bf      sub
    mov     #4,r1
    or      r1,r5               ! the first bat: flag 4
sub:
    mov.l   =SHOT_END,r1
    mov.l   @r1,r1
    mov.l   r1,@r15             ! the shot chain's last work before
    mov.l   =SHL_SET,r1
    mov     r5,r6
    mov     r14,r4
    jsr     @r1                 ! shl03_00_set(her, 1, n): an air Soul Fist's work
    mov     #1,r5
    mov.l   =SHOT_END,r1
    mov.l   @r1,r0              ! the new work: work_get puts it at the chain's end
    mov.l   @r15,r1
    cmp/eq  r0,r1
    bt      burst_end           ! no work free
    mov.l   =BAT,r1
    mov.l   r1,@(16,r0)         ! jmp_addr: the bat's routine
    add     #1,r13
    mov     r13,r0
    cmp/eq  #{PER_BURST},r0
    bf      burst
burst_end:
    tst     r13,r13
    bt      out                 ! none left
    mov.l   =SE_REQ,r1
    mov     r14,r4
    mov.w   =SE_SHOT,r5
    jsr     @r1                 ! pl_se_req(her, {SE_SHOT})
    nop
    bra     out
    nop
finish:
    mov     #3,r0
    mov.b   r0,@(6,r14)
    mov     #{FINISH_TIME},r0
    mov.w   r0,@(0x1C,r14)      ! timer0: 22/2's length
    {char_set('r14', FINISH)}
out:
    add     #12,r15
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
    .word   K3F8, 0x3F8
    .word   K328, 0x328
    .word   K255, 0x255
    .word   K3F0, 0x3F0
    .word   K3F1, 0x3F1
    .word   K1F9, 0x1F9
    .word   K141, 0x141
    .word   K348, {PUNCH_NOW:#x}
    .word   SE_SHOT, {SE_SHOT}
    .align
{lof}
{longs(CHAR_MOVE=0, JUMP_RET=0, STAND_RET=0, DIR_SET=0, SP_EF_SET=0, CHAR_SET=0, HYPER_START=0, SHL_SET=0,
       SE_REQ=0, BAT='{morrigan_shower.bat}', SHOT_END=WORK_CHAIN_END + 4 * CHAIN_SHL, GRAV=f32(GRAVITY * DOT_Y),
       FLASH_X=f32(FLASH[0] * DOT_X), FLASH_Y=f32(FLASH[1] * DOT_Y))}
'''
    return assemble(src)


def code_bat():
    fan = '\n'.join(f'    .long   F{k}C, {f32(math.cos(math.radians(a)))}\n    .long   F{k}S, {f32(math.sin(math.radians(a)))}'
                     for k, a in enumerate(FAN + (FIRST_FAN,)))
    launch = '\n'.join(f'    .long   L{k}X, {f32(x * DOT_X)}\n    .long   L{k}Y, {f32(y * DOT_Y)}'
                       for k, (x, y) in enumerate(LAUNCH))
    src = f'''
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.b   @(4,r14),r0         ! routine_0
    tst     r0,r0
    bt      init
    mov.b   @(5,r14),r0
    tst     r0,r0
    bf      fly                 ! bursting
    mov.b   @(7,r14),r0
    add     #1,r0
    mov     r0,r1               ! routine_3 + 1: frames flown (lost: frames since)
    mov.b   @(6,r14),r0
    tst     r0,r0
    bf      lostfly
    mov     #{STRAIGHT},r2
    cmp/gt  r2,r1
    bt      steer               ! past its straight stretch
    mov     r1,r0
    mov.b   r0,@(7,r14)
    bra     fly                 ! straight on its launch heading
    nop
lostfly:
    mov     r1,r0
    mov.b   r0,@(7,r14)
    cmp/eq  #{LOST_LIFE},r0
    bf      fly                 ! straight on
    mov     #2,r0
    mov.b   r0,@(4,r14)         ! routine_0 2: shl03_00_end takes it off
    bra     fly
    nop
steer:
    mov.l   @(24,r14),r13
    bsr     aim                 ! each frame it flies: toward where its point on him is now, if it can turn so far
    mov     #1,r5
fly:
    mov.b   @(5,r14),r0
    mov     r0,r13              ! routine_1 before: 0 flying
    {call('SHL_MAIN')}          ! shl03_00_main: the air Soul Fist's flight
    tst     r13,r13
    bf      done
    mov.b   @(4,r14),r0
    cmp/eq  #1,r0
    bf      done                ! gone off the screen
    mov.b   @(5,r14),r0
    tst     r0,r0
    bt      done                ! still flying
    {char_set('r14', BURST)}    ! it hit or reached the floor: the burst
done:
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
init:
    {call('SHL_MAIN')}          ! shl03_00_init: her animation data, the air Soul Fist's start
    mov     #0,r0
    mov.b   r0,@(6,r14)         ! routine_2: 0 steering, 1 lost
    mov.b   r0,@(7,r14)         ! routine_3: a lost bat's frames
    mov.w   =J_K19D,r0
    mov     #0,r1
    mov.b   r1,@(r0,r14)        ! dm_flag 0: no shot cancels it
    mov.w   =J_K21,r0
    mov.b   @(r0,r14),r0
    tst     #4,r0               ! sub_type 4: the first bat
    bf      first
    and     #0x70,r0
    cmp/eq  #{NOCHIP_PLACE << 4},r0 ! the burst's 6th bat: no chip
    mov.w   =J_K1A1,r0
    mov     #{AT_BAT},r1
    bf      rec
    bra     rec
    mov     #{AT_NOCHIP},r1     ! no chip damage
first:
    mov.w   =J_K1AC,r0
    mov.w   =J_ATR_BACK_WORK,r1
    mov.w   r1,@(r0,r14)        ! atck_attr: his slide by the record's power, not its strength
    mov.w   =J_K1A1,r0
    mov     #{AT_FIRST},r1
rec:
    mov.b   r1,@(r0,r14)        ! atck_no
    mov.l   @(24,r14),r13       ! master_w: Morrigan
    mov.w   =J_K21,r0
    mov.b   @(r0,r14),r0        ! sub_type: the launch point
    and     #3,r0
    shll2   r0
    shll    r0
    mov     r0,r1
    mova    =L0X,r0
    add     r0,r1
    fmov.s  @r1+,fr4            ! forward
    fmov.s  @r1,fr5             ! up
    mov.w   =J_K130,r0
    mov.w   @(r0,r14),r0        ! disp_dir: her facing, 0 left
    tst     r0,r0
    bf      right
    fneg    fr4
right:
    mov     r13,r2
    add     #0x34,r2
    fmov.s  @r2+,fr0
    fmov.s  @r2,fr1
    fadd    fr0,fr4             ! the bat's x
    fadd    fr1,fr5             ! and y
    mov     r14,r2
    add     #0x34,r2
    fmov.s  fr4,@r2
    add     #4,r2
    fmov.s  fr5,@r2
    mov.l   =NLRAND,r1
    jsr     @r1                 ! nlRand(): the game's own generator
    nop
    extu.b  r0,r0
    lds     r0,fpul
    float   fpul,fr8            ! 0..255
    mov.l   =RSX,r1
    lds     r1,fpul
    fsts    fpul,fr9
    fmul    fr9,fr8
    mov.l   =ROX,r1
    lds     r1,fpul
    fsts    fpul,fr9
    fsub    fr9,fr8             ! -SPREAD_X..+SPREAD_X dots, in units
    ftrc    fr8,fpul
    sts     fpul,r0
    mov.w   r0,@(0x1C,r14)      ! timer0: its point's x from his middle
    mov.l   =NLRAND,r1
    jsr     @r1                 ! nlRand(): the game's own generator
    nop
    extu.b  r0,r0
    lds     r0,fpul
    float   fpul,fr8            ! 0..255
    mov.l   =RSY,r1
    lds     r1,fpul
    fsts    fpul,fr9
    fmul    fr9,fr8
    mov.l   =ROY,r1
    lds     r1,fpul
    fsts    fpul,fr9
    fsub    fr9,fr8             ! -SPREAD_Y..+SPREAD_Y dots, in units
    ftrc    fr8,fpul
    sts     fpul,r0
    mov.w   r0,@(0x1E,r14)      ! timer1: and y
    mov.w   =J_K21,r0
    mov.b   @(r0,r14),r0
    mov     r0,r2               ! sub_type
    mov     r0,r1
    shlr2   r1
    shlr2   r1                  ! its place in the burst
    tst     #4,r0
    bt      heading
    mov     #{PER_BURST},r1     ! the first bat: FIRST_FAN
heading:
    shll2   r1
    shll    r1
    mova    =F0C,r0
    add     r0,r1
    fmov.s  @r1+,fr6            ! cos
    fmov.s  @r1,fr7             ! sin
    mov     r2,r0
    tst     #4,r0
    mov.l   =SPEED,r1
    bt      spd
    mov.l   =FIRST_SPEED,r1
spd:
    lds     r1,fpul
    fsts    fpul,fr8
    fmul    fr8,fr6
    fmul    fr8,fr7             ! dots a frame
    mov.l   =DOT_X,r1
    lds     r1,fpul
    fsts    fpul,fr8
    fmul    fr8,fr6
    mov.l   =DOT_Y,r1
    lds     r1,fpul
    fsts    fpul,fr8
    fmul    fr8,fr7             ! units
    mov.w   =J_K130,r0
    mov.w   @(r0,r14),r0        ! disp_dir: her facing, 0 left
    tst     r0,r0
    bf      fwd
    fneg    fr6
    mov.w   =J_K21,r0
    mov.b   @(r0,r14),r1
    mov     #8,r3
    or      r3,r1
    mov.b   r1,@(r0,r14)        ! sub_type bit 3: launched facing left
fwd:
    mov     r14,r1
    add     #0x5C,r1
    fmov.s  fr6,@r1
    add     #4,r1
    fmov.s  fr7,@r1             ! its launch heading: FAN up from her facing
    mov     r2,r0
    tst     #4,r0
    bf      live
    {char_set('r14', BAT)}      ! 22/3 from its flash
    bra     out
    nop
    .word   J_K19D, 0x19D
    .word   J_K1A1, 0x1A1
    .word   J_K21, 0x21
    .word   J_K1AC, 0x1AC
    .word   J_ATR_BACK_WORK, 0x1000
    .word   J_K130, 0x130
    .align
live:
    mov     #{STRAIGHT},r0
    mov.b   r0,@(7,r14)         ! the first bat homes at once
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{SUPER},r5
    mov     #{BAT},r6
    jsr     @r1                 ! pl_char_set2(w, Char_Super, {BAT}, {BAT_LIVE}): the first bat
    mov     #{BAT_LIVE},r7      ! starts on its bat frames, its attack box out at once
out:
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
aim:                            ! the speed at her opponent's middle from where the bat is (r13 her; r5 1 to steer)
    mov     r14,r2
    add     #0x34,r2
    fmov.s  @r2+,fr4
    fmov.s  @r2,fr5
    mov.w   =K20C,r0
    mov.l   @(r0,r13),r3        ! target_w: the opponent's point
    mov     r3,r2
    add     #0x34,r2
    fmov.s  @r2+,fr6
    fmov.s  @r2,fr7
    mov.l   =AIM_Y,r1
    lds     r1,fpul
    fsts    fpul,fr8
    fadd    fr8,fr7             ! his middle
    mov.w   @(0x1C,r14),r0
    lds     r0,fpul
    float   fpul,fr8
    fadd    fr8,fr6
    mov.w   @(0x1E,r14),r0
    lds     r0,fpul
    float   fpul,fr8
    fadd    fr8,fr7             ! the bat's own point on him
    fsub    fr4,fr6
    fsub    fr5,fr7             ! to him, in units
    mov.l   =PER_X,r1
    lds     r1,fpul
    fsts    fpul,fr8
    fmul    fr8,fr6             ! in dots
    mov.l   =PER_Y,r1
    lds     r1,fpul
    fsts    fpul,fr8
    fmul    fr8,fr7
    fmov    fr6,fr8
    fmul    fr6,fr8
    fmov    fr7,fr9
    fmul    fr7,fr9
    fadd    fr9,fr8
    fsqrt   fr8                 ! how far, dots
    fldi1   fr9
    fcmp/gt fr9,fr8
    bt      far
    tst     r5,r5
    bt      ahead
    rts                         ! steering, on top of him: on as it flies
    nop
ahead:
    fmov    fr9,fr8             ! on top of him: straight ahead
    fmov    fr9,fr6
    fldi0   fr7
    mov.w   =K130,r0
    mov.w   @(r0,r14),r0
    tst     r0,r0
    bf      far
    fneg    fr6
far:
    mov.w   =K21,r0
    mov.b   @(r0,r14),r0
    tst     #4,r0
    mov.l   =SPEED,r1
    bt      speed
    mov.l   =FIRST_SPEED,r1
speed:
    lds     r1,fpul
    fsts    fpul,fr9
    tst     r5,r5
    bt      turn
    mov     r14,r2
    add     #0x5C,r2
    fmov.s  @r2+,fr0            ! its speed now, units
    fmov.s  @r2,fr1
    mov.l   =PER_X,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fmul    fr2,fr0             ! in dots
    mov.l   =PER_Y,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fmul    fr2,fr1             ! its heading, dots
    fmov    fr0,fr2
    fmul    fr6,fr2
    fmov    fr1,fr3
    fmul    fr7,fr3
    fadd    fr3,fr2             ! its heading . the way to him
    fmov    fr9,fr3
    fmul    fr8,fr3             ! speed * distance
    mov.l   =COS_TURN,r1
    lds     r1,fpul
    fsts    fpul,fr10
    fmul    fr3,fr10
    fcmp/gt fr2,fr10
    bf      turn                ! within TURN degrees: onto him
    mov.l   =COS_LOSE,r1
    lds     r1,fpul
    fsts    fpul,fr10
    fmul    fr3,fr10
    fcmp/gt fr2,fr10
    bf      bend                ! within LOSE degrees: turn TURN toward him
    mov     #0,r0
    mov.b   r0,@(7,r14)         ! routine_3: frames since
    mov     #1,r0
    rts
    mov.b   r0,@(6,r14)         ! routine_2 1: lost, straight on from here
bend:
    fmov    fr0,fr2
    fmul    fr7,fr2
    fmov    fr1,fr3
    fmul    fr6,fr3
    fsub    fr3,fr2             ! its heading x the way to him: which side he is
    mov.l   =SIN_TURN,r1
    lds     r1,fpul
    fsts    fpul,fr10           ! s
    fldi0   fr3
    fcmp/gt fr2,fr3
    bf      ccw
    fneg    fr10                ! he is clockwise of it
ccw:
    mov.l   =COS_TURN,r1
    lds     r1,fpul
    fsts    fpul,fr11           ! c
    fmov    fr0,fr6
    fmul    fr11,fr6
    fmov    fr1,fr3
    fmul    fr10,fr3
    fsub    fr3,fr6             ! x c - y s
    fmov    fr0,fr7
    fmul    fr10,fr7
    fmov    fr1,fr3
    fmul    fr11,fr3
    fadd    fr3,fr7             ! x s + y c
    fmov    fr9,fr8             ! its own length: the speed
turn:
    tst     r5,r5
    bt      go
    mov.w   =K21,r0
    mov.b   @(r0,r14),r0
    mov     r0,r2               ! sub_type
    tst     #4,r0
    bf/s    dir
    mov     #{PER_BURST},r1     ! the first bat: FIRST_FAN
    mov     r2,r1
    shlr2   r1
    shlr2   r1
    mov     #7,r3
    and     r3,r1               ! its place in the burst
dir:
    shll2   r1
    shll    r1
    mova    =F0C,r0
    add     r0,r1
    fmov.s  @r1+,fr2
    fmov.s  @r1,fr3             ! its launch heading, dots
    mov     r2,r0
    tst     #8,r0
    bt      set_right
    fneg    fr2                 ! launched facing left
set_right:
    fmul    fr6,fr2
    fmul    fr7,fr3
    fadd    fr3,fr2             ! the new heading . the launch heading
    fldi0   fr3
    fcmp/gt fr2,fr3
    bf      go                  ! within 90 degrees of where it set out
    mov     #0,r0
    mov.b   r0,@(7,r14)         ! routine_3: frames since
    mov     #1,r0
    rts
    mov.b   r0,@(6,r14)         ! routine_2 1: lost, straight on from here and off the screen
go:
    fdiv    fr8,fr9             ! speed / distance
    fmul    fr9,fr6
    fmul    fr9,fr7
    mov.l   =DOT_X,r1
    lds     r1,fpul
    fsts    fpul,fr8
    fmul    fr8,fr6             ! spd.x, units
    mov.l   =DOT_Y,r1
    lds     r1,fpul
    fsts    fpul,fr8
    fmul    fr8,fr7             ! spd.y
    mov     r14,r2
    add     #0x5C,r2
    fmov.s  fr6,@r2
    add     #4,r2
    fmov.s  fr7,@r2
    fldi0   fr8
    fcmp/gt fr8,fr6
    movt    r1                  ! drawn facing the way it flies
    mov.w   =K130,r0
    rts
    mov.w   r1,@(r0,r14)        ! disp_dir
    .word   K19D, 0x19D
    .word   K1A1, 0x1A1
    .word   K21, 0x21
    .word   K1AC, 0x1AC
    .word   ATR_BACK_WORK, 0x1000
    .word   K130, 0x130
    .word   K20C, 0x20C
    .align
{launch}
{fan}
{longs(SHL_MAIN=0, CHAR_SET=0, CHAR_SET2=0, NLRAND=0,
       RSX=f32(2 * SPREAD_X * DOT_X / 255), ROX=f32(SPREAD_X * DOT_X),
       RSY=f32(2 * SPREAD_Y * DOT_Y / 255), ROY=f32(SPREAD_Y * DOT_Y), AIM_Y=f32(AIM_Y * DOT_Y), PER_X=f32(1 / DOT_X), PER_Y=f32(1 / DOT_Y),
       SPEED=f32(SPEED), COS_TURN=f32(math.cos(math.radians(TURN))),
       SIN_TURN=f32(math.sin(math.radians(TURN))), COS_LOSE=f32(math.cos(math.radians(LOSE))), FIRST_SPEED=f32(FIRST_SPEED), DOT_X=f32(DOT_X), DOT_Y=f32(DOT_Y))}
'''
    return assemble(src)


def dat_lines():
    d = game_files.read(DAT)
    sec = struct.unpack_from('<16I', d, 0)
    s5 = sec[5]
    group = s5 + struct.unpack_from('<I', d, s5 + 0x100 + 4 * SUPER)[0]
    L = [f'file /{DAT}    # Morrigan']

    def frames(anim):
        """File offsets of the animation's frames, to its last (byte 3 bit 0x80)."""
        o = s5 + struct.unpack_from('<I', d, group + 4 * anim)[0]
        out = []
        while True:
            out.append(o)
            if d[o + 3] & 0x80:
                return out
            o += 20

    for anim in (WINGS, FIRE, FINISH):
        for k, o in enumerate(frames(anim)):
            assert struct.unpack_from('<H', d, o + 0x12)[0] == OLD_BODY, (anim, k)
            L.append(f'{o + 0x12:08X}  {OLD_BODY:02x} -> {JUMP_BOX:02x}   # {SUPER}/{anim} frame {k}: '
                     f'frame boxes {JUMP_BOX}, her jump\'s body boxes')
    o = frames(WINGS)[-1] + 12
    assert d[o] == 0 and d[o - 11] == 1, (hex(o), d[o], d[o - 11])   # cg_se none; cg_type 1
    L.append(f'{o:08X}  00 -> {SHOUT:02x}   # {SUPER}/{WINGS} last frame (the flash): cg_se {SHOUT}, '
             'her Finishing Shower shout')
    assert [struct.unpack_from('<H', d, o + 0x12)[0] for o in frames(BAT)] == [0] * BAT_LIVE + [BAT_BOX] * 4
    s8 = sec[8]
    o = s8 + 28 * AT_BAT
    old = d[o:o + 28]
    assert old == bytes(28), old
    new = bytearray(d[s8 + 28 * AT_BASE:s8 + 28 * AT_BASE + 28])
    new[0] = DAMAGE
    L.append(caves.edit_line(f'{o:08X}', old, bytes(new).hex(' '),
                             f'hit record {AT_BAT:#04x}, the bat: {AT_BASE:#04x} (the ground Shower\'s) '
                             f'with damage {DAMAGE}'))
    o = s8 + 28 * AT_FIRST
    old = d[o:o + 28]
    assert old == bytes(28), old
    assert new[1] & 0x1F == 2 and new[3] & 0x70 == 0x30, new.hex()   # reaction 2, strength heavy
    assert new[9] == 6, new.hex()                  # power: the slide's speed (back_spd_tbl)
    new[1] = 0                                     # reaction 0: pushed back on his feet, heavy stun
    new[9] = 0                                     # the shortest slide, so the next bats find him
    L.append(caves.edit_line(f'{o:08X}', old, bytes(new).hex(' '),
                             f'hit record {AT_FIRST:#04x}, the first bat: {AT_BAT:#04x} with reaction 0, '
                             'the heavy hit stun (24 frames) on his feet, and power 0, a short slide'))
    o = s8 + 28 * AT_NOCHIP
    old = d[o:o + 28]
    assert old == bytes(28), old
    nochip = bytearray(d[s8 + 28 * AT_BASE:s8 + 28 * AT_BASE + 28])
    nochip[0] = DAMAGE
    assert not nochip[0x12] & NO_CHIP and nochip[2] & 0x20, nochip.hex()   # chips now: a hyper's hit
    nochip[0x12] |= NO_CHIP
    L.append(caves.edit_line(f'{o:08X}', old, bytes(nochip).hex(' '),
                             f'hit record {AT_NOCHIP:#04x}, every other bat: {AT_BAT:#04x} with NO_CHIP '
                             '(hit_flag), no chip damage on a guard'))
    return L


HEADER = '''# Morrigan's Finishing Shower of bats (Marvelous Mayhem). Generated by tools/morrigan_shower.py; edit that, not this file.
#
# Down, down-back, back + both punches, on the ground or in the air, 1 bar: she holds her
# place, spreads her wings and sixteen bats (up to 20 with punches mashed early) fly from
# them in bursts of six, fanned out along her facing, then steer at the opponent, each at its
# own point on him, turning only so sharply (her unused animations 22/0 to 22/4). See
# tools/morrigan_shower.py.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    sp = SP_TBL + 4 * SP_NO
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        u32 = lambda o: struct.unpack_from('<I', d, o)[0]
        assert (u32(TBL_COM), u32(sp), u32(TBL_DELAY)) == (base + COM_CK, base + SP_SOUL, base + DELAY_CK), name
        L += [f'file /{name}    # Morrigan, code copy {"ABCDEF"[k]}',
              caves.edit_line(f'{TBL_COM:08X}', d[TBL_COM:TBL_COM + 4], '{morrigan_shower.com}',
                              'pl03_tbl[1] com_ck -> the Finishing Shower of bats\' check, then her own'),
              caves.edit_line(f'{TBL_DELAY:08X}', d[TBL_DELAY:TBL_DELAY + 4], '{morrigan_shower.delay}',
                              'pl03_tbl[13] delay_ck -> the Finishing Shower of bats as a DHC, then her own'),
              caves.edit_line(f'{sp:08X}', d[sp:sp + 4], '{morrigan_shower.sp}',
                              f'pl_sp_tbl[{SP_NO}] (sp_soul, unused) -> the Finishing Shower of bats')]
    L += dat_lines()
    pieces = [('com', code_com(), 'the Finishing Shower of bats\' command, then pl03_com_ck'),
              ('delay', code_delay(), 'the Finishing Shower of bats as a delayed hyper (DHC), else pl03_delay_ck'),
              ('sp', code_sp(), 'the Finishing Shower of bats, each frame'),
              ('bat', code_bat(), 'a bat: an air Soul Fist\'s work, aimed at the opponent')]
    L += ['', '# The code: pieces the build places in free space in 1ST_READ.BIN (tools/caves.py).',
          'file /1ST_READ.BIN']
    size = 0
    for name, (c, rc), note in pieces:
        L += caves.piece_lines(f'morrigan_shower.{name}', c, rc, note=note)
        size += len(c)
    L += caves.piece_lines('morrigan_shower.rec', struct.pack(f'<{len(REC)}H', *REC),
                           note='the command: down, down-back, back + both punches')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({size} bytes of code)')


if __name__ == '__main__':
    main()
