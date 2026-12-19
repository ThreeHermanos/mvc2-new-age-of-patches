"""Colossus's overhead lift (Marvelous Mayhem): writes patches/colossus_lift.patch.

  python tools/colossus_lift.py [OUT]       (OUT defaults to the patch above)

A command throw from Colossus's unused lift animations. On the ground, quarter circle back
(down, down-back, back) + a punch, with the opponent standing or
crouching in his throw's reach and a little past it, or lying within reach: he crouches, picks him up and holds
him over his head. With no one to grab he whiffs (15/20's lunging reach, unused). Its anti-air
twin, back, down, down-back + a punch on the ground: he rises from a
crouch reaching up and forward (his hurl, 15/19, backward) and grabs an opponent in the air
in his reach, pulls him over behind his head and holds him overhead the same way; only in
the air. With no one to grab he reaches and brings his arms back down to the crouch. While
he holds him, before he throws, the opponent can mash free, and each carry jump's landing hits him:

  up (up-forward, up-back)   jump that way; down then up: super jump, carrying him (15/12,
                       unused: arms up behind his head), each landing hitting him for 8 (a
                       hit mark, the combo count, his hit pose); forward or back alone
                       does nothing
  down + punch or kick   pile driver: his kick throw from its overhead frame (hop, sit-out slam)
  forward / no direction + punch   hurl him forward (the unused hurl, 15/19); the screen stays.
                       Each throw has his yell (pl_voice_req: VOICE_THROW, the pile drivers
                       VOICE_PILE; the suplex's own animation yells)
  back + punch         suplex: his punch throw's bridge suplex, backward
  kick, forward / back + kick   wind up and throw him across the screen that way (15/11 from
                       frame 14, unused: a one-arm wind-up and throw), high, the screen
                       following him
  in the air: down + punch or kick   pile driver on landing
  in the air: punch or kick, forward / back + punch or kick   the throw across the screen;
                       the screen follows him only from a super jump

Five seconds (HOLD_TIME frames) after the grab, if he is still held, or once he has mashed
MASH_NEED frames (a new button or lever, the engine's lever_sw_renda_ck; about two seconds
of mashing at 12 a second) but never before MASH_MIN frames (two seconds) from the grab,
the opponent breaks free into an air recovery and Colossus is back to
normal.

How it works (names are the NAOMI decompilation's, s_pl32.c and pl_act.c; the code is
pieces the build places in free space in 1ST_READ.BIN, tools/caves.py):

 - His code is S_PL32A.BIN to S_PL32F.BIN, one copy for each player slot, loaded
   0x8000 apart from 0x8CE30000. pl32_tbl (file 0x3380) is his routine table; the
   feature points five of its entries at pieces that handle the lift (throw number 5 and
   special move 7, which his own code never uses) and pass everything else on to his
   routines:
     [1]  com_ck   (file 0x3384)  colossus_lift.com
     [8]  sp_atck  (0x33A0)       colossus_lift.sp     (each frame of a special move)
     [10] catch_set (0x33A8)      colossus_lift.set
     [11] catch     (0x33AC)      colossus_lift.catch  (each frame of a throw)
     [12] hold      (0x33B0)      colossus_lift.hold   (called on the victim)
 - colossus_lift.com: com_nml_ck on the command record colossus_lift.rec (quarter
   circle back + punch, ground only, with command work com_w11 +0x3C4, which his code
   never uses). Both punches together go on to his own commands: his Super Armor, quarter
   circle back + both punches. Then the opponent (target_w): if
   lying (pl_stance 3), not held, on point, alive, hittable (dm_flag), no catch_ng_timer,
   not Abyss, within HEIGHT of the floor and RANGE across; otherwise pl_catch_ck, the
   engine's throw check (his frame's throw box, the throw rules: not in hit or block stun,
   not guarding, on the ground), with his x moved REACH units forward for the check alone. Then catch_no = 5 | CATCH_ESC_NG | CATCH_ESC2_NG (no
   breaking free) and pl_catch_set, the engine's throw start, which calls catch_set. With
   neither, the whiff: routine_1 PL_NORM, pl_sp_type SP_NO, act_st_set(N_SPECIAL), as his
   own specials start.
 - colossus_lift.com, the anti-air: when the lift's record doesn't complete, com_nml_ck on
   colossus_lift.rec_air (back, down, down-back + punch, ground only, the motion of
   Zangief's Iron Body) with com_w12 (+0x3CC), which his code never uses; both punches
   together stay his Super Armor. It starts special move SP_AIR (8, none of his).
 - colossus_lift.sp: for special move SP_NO, 15/20 frame 0 (a lunging one-hand reach)
   held WHIFF_TIME frames, then pl_stand_ret. For SP_AIR, 15/10 (unused, made from 15/19:
   see Data) to its frame 10, then pl_stand_ret; in its game frames AIR_WINDOW (its
   frames 2 to 5, rising and reaching), the opponent (target_w) is grabbed if he is in the
   air (pl_stance 2), not held, on point, alive, hittable, with no catch_ng_timer, not Abyss,
   inside his sprite's reach (AHEAD across by his facing, UP above the floor): catch_no 0xC5 and
   pl_catch_set, as the lift. Any other goes to pl32_sp_atck.
 - colossus_lift.set: his speeds to 0, the hold's clock (timer0) to HOLD_TIME,
   atck_pow 32, the victim's pl_stance to the air (he is no longer lying), and 15/11
   from frame START: the pickup. From the anti-air (pl_sp_type SP_AIR; the lift's command
   sets SP_NO before its grab), 15/10 from frame PULL_FROM (PULL_FROM + 1 when caught from
   game frame AIR_LATE on) instead: the pull over, him in his hands. Both clear his mashing
   count (MASH) and hit pose (HIT_TIME), two unused bytes of his own work (tlocal).
 - colossus_lift.catch, by routine_2: 0 the pickup (15/11 to its frame 13, or 15/10 to
   its last, each with cg_type 1; then 15/11 frame 13, arms straight up); 1 holding him on the ground; 2 carrying him in a jump; 3 a throw
   played to its end (the hurl, the throw across the screen). Before the routine, while
   it is 0 to 2, lever_sw_renda_ck(victim) counts his mashing, and MASH_NEED of it lets him
   go as the clock does, once the clock is down to HOLD_TIME - MASH_MIN. Each carry jump's landing hits him: his atck_no REC_JUMP_HIT, dm_hit_w
   Colossus (REC_SJUMP_HIT after a super jump: our fall leaves timer1 -1 when it clears
   sjump_flag), catch_damage (Colossus), combo_hit, hit_mark_set (the hit mark on him, HIT_OFS_Y
   above his position) and down_se_req (the slam of a body against a wall),
   then HIT_POSE_TIME frames at grip HIT_GRIP (his cg_rival written each frame, then the
   jump's or the hold's grip again); a hit that knocks him out lets him go, knocked away
   by it, and Colossus falls on (routine_2 3). The
   thrower must set catch_flag each frame or the victim drops (pl_caught), so jumping
   happens here, in the throw: pl_jump_spd_set (jump_dir: -1 straight up, 0 forward, 1
   back; sjump_flag) and our own fall and pl_wall_ck. The pile
   driver and suplex hand over to his own throws, catch_no 1 (from 15/23, the kick
   throw's overhead frame, or in the air its fall 15/7 at nml_k_fall) and 2 (15/6 from
   frame 2); his routines throw with their own records 0x21 and 0x22. The hurl plays
   15/19, the throw across the screen 15/11 from frame 14; on the
   animation's cg_type frame the victim gets catch_type 1 (caught_blow: knocked away by
   the record in his atck_no) with record 0x26 (the Giant Swing toss's without FLY_SCREEN), 0x24
   (FLY_SCREEN: on the ground and from a super jump, sjump_flag) or 0x25 (from a normal
   jump). When the clock runs out (the throws stop it): pl_act_set(victim, N_AIR_RECOVER),
   which keeps his speed, with a small hop, and pl_stand_ret (pl_jump_ret in the air).
 - colossus_lift.hold: for throw 5, catch_pos_set at his frame's grip (cg_rival), or
   nothing while the grip is 0 (the victim lies where he is until the lift).
 - Data (PL32_DAT.BIN): 15/10 (32 frames, unused; a pickup much like 15/11) holds two
   pieces of 15/19, each frame a copy of one of 15/19's with its own game frames, the
   hurl's grips and his standing body boxes (frame boxes 1: he can be hit all through it):
   frames 0-10 (AIR_FRAMES) his reach up and forward and his arms back down, the end on 10;
   frames 11-15 (PULL_FRAMES) the pull over, cg_type and the end on 15; the rest unreached.
   Grip 33 for every victim: the hold's grip 28 with pose 14 (thrown, legs out), the landing hit's pose.
   Grips on the unused frames (15/11 frames 12 and 13, 15/19
   frames 0-4, 15/12 frames 0 and 1, 15/11 frames 14-21) and those grips
   in his hold table (section 3: a
   row of 128 grips for each victim, 8 bytes: x, y, the victim's group-16 pose, dir,
   prio, turn). Grips 27-32 are empty for every victim. They are made from grip 14, his kick throw's victim lying
   flat (pose 15) over him, moved up to his raised hands, so they fit every victim as
   that one does. The whiff (15/20 frame 0) gets his standing body boxes, so a whiff
   can be punished; the hold frame (15/11 frame 13) gets them too and 15/12 his jump's,
   though while he holds him the engine makes both fighters unhittable (pl_main: dm_flag
   0 for PL_CATCH, and for PL_CAUGHT with no catch_type), as in every throw; once a throw
   lets go the victim can be hit and juggled. Hit records in empty slots of
   section 8 (0x24 to 0x2F are empty), each a copy of one of his throw records with the
   damage, reaction, vector or power changed: 0x24 the throw across the screen (higher
   and harder than the hurl: vector 27, the angle being (40 - vector) & 31 of 32 steps, so
   24 is straight forward and 0 straight up), 0x25 the same without FLY_SCREEN.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sh4asm import assemble  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'colossus_lift.patch'

CODE_FILES = [f'S_PL32{s}.BIN' for s in 'ABCDEF']
SLOT0, SLOT = 0x0CE30000, 0x8000
TBL = 0x3380                                   # pl32_tbl in the file
HOOKS = {1: ('com', 0x001C), 8: ('sp', 0x24DC), 10: ('set', 0x28DC), 11: ('catch', 0x2FE8),
         12: ('hold', 0x3204)}

DAT = 'PL32_DAT.BIN'
CATCH = 15                                     # Char_Catch
WHIFF_ANIM = 20                                # 15/20: a lunging one-hand reach (frame 0)
LIFT, HURL, JUMP = 11, 19, 12                  # 15/11 the pickup, 15/19 the hurl, 15/12 the carry jump
FLING_FROM = 14                                # 15/11 from frame 14: one-arm wind-up and throw
START = 4                                      # 15/11 frame the pickup starts on
LIFT_GRIPS = {12: 27, 13: 28}                  # 15/11 frame: grip
HURL_GRIPS = {0: 29, 1: 29, 2: 29, 3: 30, 4: 30}
FLING_GRIPS = {14: 28, 15: 28, 16: 32, 17: 32, 18: 32, 19: 28, 20: 28, 21: 28}   # 15/11
JUMP_GRIPS = {0: 31, 1: 31}                     # 15/12: arms up behind his head
JUMP_BOX = 3                                   # his jump's frame boxes (1/0 to 1/2)
HOLD_FRAME, STAND_BOX = 13, 1                  # the hold gets 0/0's frame boxes
BASE_GRIP = 14                                 # his kick throw: the victim flat over him
# grip: (x, y) added to grip 14's (x: + is behind him, y: + is up), the same pose (15, flat),
# dir and prio; turn
GRIP_MOVE = {27: (-10, 60, 0x00), 28: (-10, 80, 0x00), 29: (60, 50, 0x10), 30: (-60, 60, 0xF0),
             31: (57, 49, 0x00), 32: (55, 20, 0x20)}
VICTIMS = range(0x3B)

HOLD_TIME = 300                                # frames from the grab: 5 seconds
RANGE = 270.0                                  # units across, lying (162 dots)
REACH = 70.0                                   # units past his throw box, standing or crouching
HEIGHT = 24.0                                  # units above the floor
RISE, GRAV = 10.0, -1.2053571                  # the victim's hop into the air recovery
# Hit records (section 8, 28 bytes; slots 0x24 to 0x2F are empty): each new one is a copy of
# one of his throw records with some bytes changed (0 damage, 1 damage_type, 8 vector: 32 steps
# a turn, 16 straight down; 9 power).
REC_HURL = 0x26                                # the Giant Swing toss's (0x20, 24) without FLY_SCREEN
REC_FLING, REC_FLING_LOW = 0x24, 0x25
REC_JUMP_HIT, REC_SJUMP_HIT = 0x27, 0x29       # each carry jump's landing hit on him: 6, a super jump's 12
REC_KICK, REC_PILE = 0x21, 0x28               # his kick throw's (pl32_at_throw_k, 16); the lift's pile driver's (22)
FLING_VEC = 0x1B                               # 34 degrees up and forward: higher than a super jump
NEW_RECORDS = {REC_FLING: (0x20, {0: 28, 8: FLING_VEC, 9: 0x10}),      # higher and harder, FLY_SCREEN
               REC_FLING_LOW: (0x20, {0: 28, 1: 0x02, 8: FLING_VEC, 9: 0x10}),  # the same, no FLY_SCREEN
               REC_HURL: (0x20, {1: 0x02}),                                  # the toss, no FLY_SCREEN
               REC_JUMP_HIT: (0x20, {0: 6, 1: 0x02}),                        # 6, and knocked away if it KOs
               REC_PILE: (0x21, {0: 22}),                                    # his kick throw's, 22
               REC_SJUMP_HIT: (0x20, {0: 12, 1: 0x02})}                      # a super jump's landing: 12
AFTER = 48                                     # frames a throw plays on after letting go, at most
SP_NO = 7                                      # the command's move number: none of his
REC = (3, 0x1000, SP_NO, 0, 0x1000, 0x1400, 0x0400, 0x0300)   # COM_GROUND; down, down-back, back, punch
WHIFF_FRAME, WHIFF_TIME = 0, 41                # a whiff: 15/20's reach (frame 0), held this long (as the anti-air's)
# The anti-air lift: back, down, down-back + punch. 15/10 (unused) gets pieces of 15/19 (the
# hurl): reaching up and forward and back down (the whiff), or pulling him over (a catch).
SP_AIR = 8                                     # its move number: none of his, nor the lift's
REC_AIR = (3, 0x1000, SP_AIR, 0, 0x0400, 0x1000, 0x1400, 0x0300)   # COM_GROUND; back, down, down-back, punch
AIR_ANIM = 10                                  # 15/10 (32 frames, unused): rewritten as 15/19's pieces
HURL_FRAMES = 9                                # 15/19's frames
# (15/19 frame, game frames): reaching up and forward, then the arms back down to the crouch
AIR_FRAMES = ((8, 3), (7, 3), (6, 3), (5, 3), (4, 4), (3, 4), (4, 3), (5, 3), (6, 4), (7, 4), (8, 5))
PULL_FRAMES = ((4, 4), (3, 4), (2, 4), (1, 5), (0, 6))   # a catch: up and over behind his head
PULL_FROM = len(AIR_FRAMES)                    # 15/10's frame the pull over starts on
AIR_WINDOW = (6, 20)                           # game frames of the move that can grab (its frames 2-5)
AIR_SW_ADD = 8                                 # frames added to the engine's punch window after the motion
AIR_LATE = 18                                  # a catch goes on from 15/10 frame PULL_FROM (+1 if caught from game frame 18)
MASH_NEED = 24                                 # the victim's mashing frames (a new press or lever) to break free
MASH_MIN = 120                                 # and not before this many frames from the grab: 2 seconds
MASH = 0x2B5                                   # his own work (tlocal +0x11, unused): the victim's mashing
HIT_TIME = 0x2B6                               # (tlocal +0x12): frames left of the victim's hit pose
PILE = 0x2B7                                   # (tlocal +0x13): 1 while his kick throw is the lift's pile driver
HIT_POSE_TIME = 10                             # frames the victim shows the hit pose after a jump's hit
HIT_GRIP, HIT_POSE = 33, 14                    # the hit pose: the hold's grip (28) with pose 14
# The grab: the opponent's position (the point between his feet) in a box past the move's sprite
# on its window frames (15/19 frames 6 to 3: 70 units behind him, 220 ahead, 364 up; dots x 5/3
# across, x 15/7 up), and the higher he is the nearer: ahead + up at most DIAG. The fists reach
# higher only nearer him (at their highest, frame 3, about 215 ahead and 280 to 320 up), so the
# box's far top corner is out of their reach: without DIAG it grabbed a flying Sentinel 348 ahead
# and 274 up, and a Ryu falling 407 up, above the fists.
AHEAD = (-120.0, 360.0)                        # units ahead of him (by his facing)
UP = (0.0, 340.0)                              # units above the floor (the fists' top: 364)
DIAG = 530.0                                   # ahead + up at most

ENGINE = dict(LEVER_SW_RENDA_CK=0x8C055D7A, CATCH_DAMAGE=0x8C05933C, COMBO_HIT=0x8C059F64,
              CATCH_HITMARK=0x8C057B6E, COM_NML_CK=0x8C054E58, PL_CATCH_SET=0x8C0522E0, CHAR_SET=0x8C034E8C,
              CHAR_SET2=0x8C034F54, CHAR_MOVE=0x8C034DEE, CATCH_POS_SET=0x8C04CC1C,
              STAND_RET=0x8C051648, JUMP_RET=0x8C05176E, WALL_CK=0x8C0500AC,
              LAND_EF_SET=0x8C0511B4, WALK_SPD_SET=0x8C04FD92, JUMP_SPD_SET=0x8C04FC9E,
              ACT_SET=0x8C0532A8, CATCH_SE_REQ=0x8C0423FC, PL_CATCH_CK=0x8C045790,
              ACT_ST_SET=0x8C0530D8, HIT_MARK_SET=0x8C0FDAB6, DOWN_SE_REQ=0x8C0423AC,
              PL_VOICE_REQ=0x8C042008)
VOICE_THROW, VOICE_PILE = 6, 5                 # his yells: his punch throw's (15/6) and kick throw's (15/3)
HIT_OFS_Y = 130.0                              # the landing hit's spark, units above the held victim's position (his body)


def f32(v):
    return struct.unpack('<I', struct.pack('<f', v))[0]


def pool(names, words):
    """The literal pool: .long for engine names, .word for struct offsets and small numbers."""
    L = [f'    .word {k}, {v}' for k, v in words.items()]
    L += [f'    .long {k}, {ENGINE[k] if k in ENGINE else names[k]}' for k in sorted(set(names) | {
        k for k in ENGINE if k in names})]
    return '\n'.join(L)


def slot(src, dst):
    """dst = the thrower's code copy (0x0CE30000 + work_no * 0x8000), from character src.
    Uses r0, r2."""
    return f'''
    mov.w   =K1A4,r0
    mov.b   @(r0,{src}),{dst}
    extu.b  {dst},{dst}
    shll16  {dst}
    shlr    {dst}
    mov.l   =S_PL,r2
    add     r2,{dst}'''


def code_com():
    src = f'''
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    mov.l   r12,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    {slot('r14', 'r12')}
    mov.l   =REC,r5
    mov.w   =K3C4,r6
    add     r14,r6              ! com_w11
    mov.l   =COM_NML_CK,r1
    jsr     @r1
    mov     r14,r4
    extu.b  r0,r0
    tst     r0,r0
    bt      try_air
    bsr     both
    nop
    bt      orig_far            ! both punches: his Super Armor
    mov.w   =K20C,r0
    mov.l   @(r0,r14),r13       ! target_w, the opponent's point
    mov.w   =K1F9,r0
    mov.b   @(r0,r13),r0
    cmp/eq  #3,r0
    bt      lying
    mov     r14,r2
    add     #0x34,r2
    mov.l   @r2,r1
    mov.l   r1,@-r15            ! his x, kept
    fmov.s  @r2,fr0
    mov.l   =REACH,r1
    lds     r1,fpul
    fsts    fpul,fr1
    mov.w   =K1D2,r0
    mov.b   @(r0,r14),r0
    tst     r0,r0
    bf      r_fwd
    fneg    fr1
r_fwd:
    fadd    fr1,fr0
    fmov.s  fr0,@r2             ! REACH units forward, for the check only
    mov.l   =PL_CATCH_CK,r1
    jsr     @r1                 ! standing or crouching: his throw's reach (+REACH) and the throw rules
    mov     r14,r4
    mov     r14,r2
    add     #0x34,r2
    mov.l   @r15+,r1
    mov.l   r1,@r2              ! his x back
    tst     r0,r0
    bt      whiff
    bra     grab
    mov     r0,r13
lying:
    mov.b   @(5,r13),r0
    cmp/eq  #2,r0
    bt      whiff               ! held already (PL_CAUGHT)
    mov.w   =K411,r0
    mov.b   @(r0,r13),r0
    tst     r0,r0
    bf      whiff                ! not on point
    mov.w   =K420,r0
    mov.w   @(r0,r13),r0
    cmp/pl  r0
    bf      whiff                ! knocked out
    mov.w   =K19D,r0
    mov.b   @(r0,r13),r0
    tst     r0,r0
    bt      whiff                ! can't be hit
    mov.w   =K1ED,r0
    mov.b   @(r0,r13),r0
    tst     r0,r0
    bf      whiff                ! can't be grabbed yet
    mov.b   @(1,r13),r0
    extu.b  r0,r0
    add     #-24,r0
    mov     #3,r1
    cmp/hs  r1,r0
    bf      whiff                ! Abyss
    mov     r13,r1
    add     #0x38,r1
    fmov.s  @r1,fr0             ! his y
    mov.w   =K41C,r0
    fmov.s  @(r0,r13),fr1       ! ground_y
    fsub    fr1,fr0
    mov.l   =HEIGHT,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fcmp/gt fr2,fr0
    bt      whiff                ! off the floor
    mov     r13,r1
    add     #0x34,r1
    fmov.s  @r1,fr0
    mov     r14,r1
    add     #0x34,r1
    fmov.s  @r1,fr1
    fsub    fr1,fr0
    fabs    fr0
    mov.l   =RANGE,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fcmp/gt fr2,fr0
    bt      whiff                ! out of reach
grab:
    mov.w   =K1E9,r0
    mov     #{SP_NO},r1
    mov.b   r1,@(r0,r14)        ! pl_sp_type: the lift (catch_set tells it from the anti-air)
    mov.w   =K1F7,r0
    mov     #-59,r1             ! catch_no 5 | CATCH_ESC_NG | CATCH_ESC2_NG (0xC5)
    mov.b   r1,@(r0,r14)
    mov.l   =PL_CATCH_SET,r1
    mov     r13,r5
    jsr     @r1                 ! pl_catch_set(him, opponent): calls catch_set
    mov     r14,r4
    lds.l   @r15+,pr
    mov.l   @r15+,r12
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
whiff:                          ! no one to grab: the special move SP_NO, 15/20's reach
    mov     #{SP_NO},r1
start_sp:                       ! r1: the special move
    mov     #0,r0
    mov.b   r0,@(5,r14)         ! routine_1 PL_NORM
    mov.b   r0,@(6,r14)
    mov.b   r0,@(7,r14)
    mov.w   =K1E9,r0
    mov.b   r1,@(r0,r14)        ! pl_sp_type
    mov.l   =ACT_ST_SET,r1
    mov     r14,r4
    jsr     @r1                 ! act_st_set(him, N_SPECIAL)
    mov     #21,r5
    lds.l   @r15+,pr
    mov.l   @r15+,r12
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
orig_far:
    bra     orig
    nop
try_air:                        ! the anti-air lift: back, down, down-back + punch
    mov.w   =K3CC,r0
    mov.b   @(r0,r14),r0        ! com_w12's step before
    mov.l   r0,@-r15
    mov.l   =REC_AIR,r5
    mov.w   =K3CC,r6
    add     r14,r6              ! com_w12
    mov.l   =COM_NML_CK,r1
    jsr     @r1
    mov     r14,r4
    mov.l   @r15+,r2
    extu.b  r0,r0
    tst     r0,r0
    bf      aa_ok
    mov.w   =K3CC,r3
    add     r14,r3              ! com_w12
    mov.b   @r3,r0              ! its step now
    cmp/eq  #2,r0
    bf      orig                ! not waiting for the punch
    cmp/eq  r2,r0
    bt      orig                ! waiting already
    mov.b   @(1,r3),r0
    add     #{AIR_SW_ADD},r0
    bra     orig
    mov.b   r0,@(1,r3)          ! the motion just done: AIR_SW_ADD more frames for the punch
aa_ok:
    bsr     both
    nop
    bt      orig                ! both punches: his Super Armor
    bra     start_sp
    mov     #{SP_AIR},r1
both:                           ! T: both punches pressed this frame
    mov.w   =K34E,r0
    mov.w   @(r0,r14),r1
    mov.w   =K300,r2
    and     r2,r1
    rts
    cmp/eq  r2,r1
orig:
    mov.w   =KORIG,r1
    add     r12,r1              ! pl32_com_ck in his copy
    mov     r14,r4
    lds.l   @r15+,pr
    mov.l   @r15+,r12
    mov.l   @r15+,r13
    jmp     @r1
    mov.l   @r15+,r14
{pool({'REC': '{colossus_lift.rec}', 'REC_AIR': '{colossus_lift.rec_air}', 'COM_NML_CK': 0, 'PL_CATCH_SET': 0, 'PL_CATCH_CK': 0,
       'ACT_ST_SET': 0, 'S_PL': SLOT0,
       'HEIGHT': f32(HEIGHT), 'RANGE': f32(RANGE), 'REACH': f32(REACH)},
      dict(K1D2=0x1D2, K1A4=0x1A4, K3C4=0x3C4, K3CC=0x3CC, K34E=0x34E, K300=0x300, K20C=0x20C, K1F9=0x1F9, K411=0x411,
           K420=0x420, K19D=0x19D, K1ED=0x1ED, K41C=0x41C, K1F7=0x1F7, K1E9=0x1E9,
           KORIG=HOOKS[1][1]))}
'''
    return assemble(src)


def is_lift(reg):
    """T = this character's catch_no is the lift's (5)."""
    return f'''
    mov.w   =K1F7,r0
    mov.b   @(r0,{reg}),r0
    and     #63,r0
    cmp/eq  #5,r0'''


def code_set():
    src = f'''
    mov.w   =KPILE,r0
    mov     #0,r1
    mov.b   r1,@(r0,r4)         ! any throw starts: not the lift's pile driver
    {is_lift('r4')}
    bf      orig
    mov.l   r14,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.w   =K1F9,r0
    mov     #2,r1
    mov.b   r1,@(r0,r5)         ! the victim: off the floor
    mov.w   =K205,r0
    mov     #32,r1
    mov.b   r1,@(r0,r14)        ! atck_pow 32: full damage
    mov     r14,r2
    add     #0x5C,r2
    mov     #0,r1
    mov.l   r1,@r2              ! spd.x, spd.y, acc.x, acc.y = 0
    mov.l   r1,@(4,r2)
    mov.l   r1,@(12,r2)
    mov.l   r1,@(16,r2)
    mov.w   =KTIME,r0
    mov.w   r0,@(28,r14)        ! timer0: the hold's clock
    mov     #{LIFT},r6          ! the lift: 15/11 from frame START, the pickup
    mov     #{START},r7
    mov.w   =K1E9,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #{SP_AIR},r0
    bf      s_go
    mov     #{AIR_ANIM},r6      ! the anti-air: 15/10 from PULL_FROM, the pull over, him in his hands
    mov.w   @(30,r14),r0        ! the move's game frames so far
    mov     #{AIR_LATE},r1
    cmp/ge  r1,r0
    mov     #{PULL_FROM},r7
    bf      s_go
    mov     #{PULL_FROM + 1},r7
s_go:
    mov     #0,r1
    mov.w   =KMASH,r0
    mov.b   r1,@(r0,r14)        ! the victim's mashing
    mov.w   =KHIT,r0
    mov.b   r1,@(r0,r14)        ! no hit pose
    mov     #0,r0
    mov.w   r0,@(30,r14)        ! timer1: down held (super jump)
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    jsr     @r1
    mov     #{CATCH},r5
    lds.l   @r15+,pr
    rts
    mov.l   @r15+,r14
orig:
    {slot('r4', 'r1')}
    mov.w   =KORIG,r2
    add     r2,r1
    jmp     @r1                 ! pl32_catch_set
    nop
{pool({'CHAR_SET2': 0, 'S_PL': SLOT0},
      dict(K1F7=0x1F7, K1F9=0x1F9, K205=0x205, KTIME=HOLD_TIME, K1A4=0x1A4, K1E9=0x1E9,
           KMASH=MASH, KHIT=HIT_TIME, KPILE=PILE, KORIG=HOOKS[10][1]))}
'''
    return assemble(src)


def code_sp():
    """pl32_tbl[8], his special moves: SP_NO is the lift's whiff, 15/20's reach held WHIFF_TIME
    frames, then standing."""
    src = f'''
    mov.w   =K1E9,r0
    mov.b   @(r0,r4),r0
    cmp/eq  #{SP_NO},r0
    bt      mine
    cmp/eq  #{SP_AIR},r0
    bt      air_far
    {slot('r4', 'r1')}
    mov.w   =KORIG,r2
    add     r2,r1
    jmp     @r1                 ! pl32_sp_atck
    nop
air_far:
    bra     air
    nop
mine:
    mov.l   r14,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.b   @(6,r14),r0
    tst     r0,r0
    bf      move
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! routine_2 1
    mov     r14,r2
    add     #0x5C,r2
    mov     #0,r1
    mov.l   r1,@r2              ! spd.x, spd.y, acc.x, acc.y = 0
    mov.l   r1,@(4,r2)
    mov.l   r1,@(12,r2)
    mov.l   r1,@(16,r2)
    mov.w   =KTIME,r0
    mov.w   r0,@(30,r14)        ! timer1
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{CATCH},r5
    mov     #{WHIFF_ANIM},r6
    jsr     @r1                 ! 15/20's reach
    mov     #{WHIFF_FRAME},r7
    bra     done
    nop
move:
    mov.w   @(30,r14),r0
    add     #-1,r0
    mov.w   r0,@(30,r14)
    cmp/pl  r0
    bt      done
    mov.l   =STAND_RET,r1
    jsr     @r1
    mov     r14,r4
done:
    lds.l   @r15+,pr
    rts
    mov.l   @r15+,r14
.pool

air:                            ! the anti-air lift: 15/10, grabbing in its window
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.b   @(6,r14),r0
    tst     r0,r0
    bf      a_move
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! routine_2 1
    mov     r14,r2
    add     #0x5C,r2
    mov     #0,r1
    mov.l   r1,@r2              ! spd.x, spd.y, acc.x, acc.y = 0
    mov.l   r1,@(4,r2)
    mov.l   r1,@(12,r2)
    mov.l   r1,@(16,r2)
    mov     #0,r0
    mov.w   r0,@(30,r14)        ! timer1: the move's game frames
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{CATCH},r5
    mov     #{AIR_ANIM},r6
    jsr     @r1
    mov     #0,r7
    bra     a_done
    nop
a_move:
    mov.l   =CHAR_MOVE,r1
    jsr     @r1
    mov     r14,r4
    exts.b  r0,r0
    cmp/pz  r0
    bf      a_end               ! the animation's end: a whiff
    mov.w   @(30,r14),r0
    add     #1,r0
    mov.w   r0,@(30,r14)
    mov     #{AIR_WINDOW[0]},r1
    cmp/ge  r1,r0
    bf      a_done
    mov     #{AIR_WINDOW[1]},r1
    cmp/ge  r1,r0
    bt      a_done
    mov.w   =K20C,r0
    mov.l   @(r0,r14),r13       ! target_w, the opponent's point
    mov.w   =K1F9,r0
    mov.b   @(r0,r13),r0
    cmp/eq  #2,r0
    bf      a_done              ! not in the air
    mov.b   @(5,r13),r0
    cmp/eq  #2,r0
    bt      a_done              ! held already (PL_CAUGHT)
    mov.w   =K411,r0
    mov.b   @(r0,r13),r0
    tst     r0,r0
    bf      a_done              ! not on point
    mov.w   =K420,r0
    mov.w   @(r0,r13),r0
    cmp/pl  r0
    bf      a_done              ! knocked out
    mov.w   =K19D,r0
    mov.b   @(r0,r13),r0
    tst     r0,r0
    bt      a_done              ! can't be hit
    mov.w   =K1ED,r0
    mov.b   @(r0,r13),r0
    tst     r0,r0
    bf      a_done              ! can't be grabbed yet
    mov.b   @(1,r13),r0
    extu.b  r0,r0
    add     #-24,r0
    mov     #3,r1
    cmp/hs  r1,r0
    bf      a_done              ! Abyss
    mov     r13,r1
    add     #0x38,r1
    fmov.s  @r1,fr0             ! his y
    mov.w   =K41C,r0
    fmov.s  @(r0,r14),fr1       ! the floor under Colossus
    fsub    fr1,fr0             ! how high he is
    fmov    fr0,fr3             ! kept for DIAG
    mov.l   =UP0,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fcmp/gt fr0,fr2
    bt      a_done              ! too low
    mov.l   =UP1,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fcmp/gt fr2,fr0
    bt      a_done              ! too high
    mov     r13,r1
    add     #0x34,r1
    fmov.s  @r1,fr0
    mov     r14,r1
    add     #0x34,r1
    fmov.s  @r1,fr1
    fsub    fr1,fr0             ! how far right of Colossus
    mov.w   =K1D2,r0
    mov.b   @(r0,r14),r0
    tst     r0,r0
    bf      a_ahead             ! facing right
    fneg    fr0
a_ahead:
    mov.l   =AHEAD0,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fcmp/gt fr0,fr2
    bt      a_done              ! too far behind
    mov.l   =AHEAD1,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fcmp/gt fr2,fr0
    bt      a_done              ! out of reach
    fadd    fr3,fr0             ! ahead + up
    mov.l   =DIAG,r1
    lds     r1,fpul
    fsts    fpul,fr2
    fcmp/gt fr2,fr0
    bt      a_done              ! high and far: past his fists
    mov.w   =K1F7,r0
    mov     #-59,r1             ! catch_no 5 | CATCH_ESC_NG | CATCH_ESC2_NG (0xC5)
    mov.b   r1,@(r0,r14)
    mov.l   =PL_CATCH_SET,r1
    mov     r13,r5
    jsr     @r1                 ! pl_catch_set(him, opponent): catch_set goes on with 15/10
    mov     r14,r4
    bra     a_done
    nop
a_end:
    mov.l   =STAND_RET,r1
    jsr     @r1
    mov     r14,r4
a_done:
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
{pool({'CHAR_SET2': 0, 'CHAR_MOVE': 0, 'STAND_RET': 0, 'PL_CATCH_SET': 0, 'S_PL': SLOT0,
       'UP0': f32(UP[0]), 'UP1': f32(UP[1]), 'AHEAD0': f32(AHEAD[0]), 'AHEAD1': f32(AHEAD[1]), 'DIAG': f32(DIAG)},
      dict(K1E9=0x1E9, KTIME=WHIFF_TIME, K1A4=0x1A4, KORIG=HOOKS[8][1], K20C=0x20C, K1F9=0x1F9,
           K411=0x411, K420=0x420, K19D=0x19D, K1ED=0x1ED, K41C=0x41C, K1D2=0x1D2, K1F7=0x1F7))}
'''
    return assemble(src)


def code_hold():
    src = f'''
    {is_lift('r4')}
    bf      orig
    mov.w   =K1C8,r0
    mov.l   @(r0,r4),r5         ! catch_w: Colossus
    mov.w   =K150,r0
    mov.b   @(r0,r5),r0         ! his frame's grip (cg_rival)
    tst     r0,r0
    bt      done                ! none: the victim lies where he is
    mov     r4,r1
    mov     r5,r4
    mov.l   =CATCH_POS_SET,r2
    jmp     @r2                 ! catch_pos_set(Colossus, victim)
    mov     r1,r5
done:
    rts
    nop
orig:
    mov.w   =K1C8,r0
    mov.l   @(r0,r4),r3         ! the thrower, whose copy this is
    {slot('r3', 'r1')}
    mov.w   =KORIG,r2
    add     r2,r1
    jmp     @r1                 ! pl32_hold
    nop
{pool({'CATCH_POS_SET': 0, 'S_PL': SLOT0},
      dict(K1F7=0x1F7, K1C8=0x1C8, K150=0x150, K1A4=0x1A4, KORIG=HOOKS[12][1]))}
'''
    return assemble(src)


CATCH_CONSTS = dict(ENGINE, S_PL=SLOT0, RISE=f32(RISE), GRAV=f32(GRAV), K1F7=0x1F7, K1A4=0x1A4,
                    KMASH=MASH, KMASHBY=HOLD_TIME - MASH_MIN, KHIT=HIT_TIME, KPILE=PILE, K150=0x150, K1B4=0x1B4, K420=0x420, HIT_OFS=f32(HIT_OFS_Y),
                    KORIG=HOOKS[11][1], K1C8=0x1C8, K1EA=0x1EA, K141=0x141, K34E=0x34E,
                    K34A=0x34A, KPUNCH=0x0300, KKICK=0x0060, KATCK=0x0360, KDOWN=0x1000,
                    KBACK=0x0400, KFWD=0x0800, KUP=0x2000, KLR=0x0C00, K1D3=0x1D3, K1FC=0x1FC,
                    K1F9=0x1F9, K1D2=0x1D2, K130=0x130, K1F6=0x1F6, K1A1=0x1A1, K41C=0x41C,
                    )


def code_catch():
    # r14 = Colossus, r13 = the victim, in every step below.
    move_xy = '''
    mov     r14,r1
    add     #0x34,r1            ! pos
    mov     r14,r2
    add     #0x5C,r2            ! spd
    mov     r14,r3
    add     #0x68,r3            ! acc
    fmov.s  @r1,fr0
    fmov.s  @r2,fr1
    fadd    fr1,fr0
    fmov.s  fr0,@r1             ! x += spd.x
    fmov.s  @r3,fr2
    fadd    fr2,fr1
    fmov.s  fr1,@r2             ! spd.x += acc.x
    add     #4,r1
    add     #4,r2
    add     #4,r3
    fmov.s  @r1,fr0
    fmov.s  @r2,fr1
    fadd    fr1,fr0
    fmov.s  fr0,@r1             ! y += spd.y
    fmov.s  @r3,fr2
    fadd    fr2,fr1
    fmov.s  fr1,@r2             ! spd.y += acc.y'''

    def to_victim(cno_type):
        """Let go: the victim's catch_type, in the air, his atck_no from Colossus's, facing him."""
        return f'''
    mov.w   =K1F6,r0
    mov     #{cno_type},r1
    mov.b   r1,@(r0,r13)        ! catch_type
    mov.w   =K1F9,r0
    mov     #2,r1
    mov.b   r1,@(r0,r13)
    mov.w   =K1A1,r0
    mov.b   @(r0,r14),r1
    mov.b   r1,@(r0,r13)        ! his record (atck_no) for the victim
    mov.w   =K1D2,r0
    mov.b   @(r0,r14),r1
    mov     #1,r2
    xor     r2,r1
    mov.b   r1,@(r0,r13)        ! the victim faces him: knocked back is away
    mov.l   =CATCH_SE_REQ,r1
    jsr     @r1
    mov     r13,r4'''

    src = f'''
    {is_lift('r4')}
    bt      mine
    {slot('r4', 'r1')}
    mov.w   =KORIG,r2
    add     r2,r1
    mov.w   =KPILE,r0
    mov.b   @(r0,r4),r0
    tst     r0,r0
    bf      his_pile
    jmp     @r1                 ! pl32_catch: his own throws
    nop
his_pile:                       ! his kick throw as the lift's pile driver: its record made REC_PILE
    mov.l   r14,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    jsr     @r1                 ! pl32_catch
    nop
    mov.w   =K1A1,r0
    mov.b   @(r0,r14),r1
    extu.b  r1,r1
    mov     #{REC_KICK},r2
    cmp/eq  r2,r1
    bf      hp_out              ! not let go yet
    mov     #{REC_PILE},r1
    mov.b   r1,@(r0,r14)        ! his atck_no
    mov.w   =K1C8,r0
    mov.l   @(r0,r14),r2
    mov.w   =K1A1,r0
    mov.b   r1,@(r0,r2)         ! and the victim's, which his hit is read from
hp_out:
    lds.l   @r15+,pr
    rts
    mov.l   @r15+,r14
mine:
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.w   =K1C8,r0
    mov.l   @(r0,r14),r13       ! catch_w: the victim
    mov.w   =K1EA,r0
    mov     #1,r1
    mov.b   r1,@(r0,r14)        ! catch_flag: still holding him
    mov.b   @(6,r14),r0         ! routine_2
    cmp/eq  #3,r0
    bt      throw_far           ! 3 runs to its end: no clock
    mov.w   @(28,r14),r0
    add     #-1,r0
    mov.w   r0,@(28,r14)        ! the hold's clock
    cmp/pl  r0
    bf      release_far
    mov.l   =LEVER_SW_RENDA_CK,r1
    jsr     @r1                 ! the victim mashing: a new press or lever this frame
    mov     r13,r4
    tst     r0,r0
    bt      no_mash
    mov.w   =KMASH,r0
    mov.b   @(r0,r14),r1
    add     #1,r1
    mov.b   r1,@(r0,r14)
    extu.b  r1,r1
    mov     #{MASH_NEED},r2
    cmp/hs  r2,r1
    bf      no_mash
    mov.w   @(28,r14),r0
    mov.w   =KMASHBY,r2
    cmp/gt  r2,r0
    bf      release_far         ! mashed free, MASH_MIN frames or more after the grab
no_mash:
    mov.b   @(6,r14),r0
    cmp/eq  #1,r0
    bt      ground_far
    cmp/eq  #2,r0
    bt      air_far
    ! 0: the pickup, to 15/11's frame 13 (cg_type 1)
    mov.l   =CHAR_MOVE,r1
    jsr     @r1
    mov     r14,r4
    mov.w   =K141,r0
    mov.b   @(r0,r14),r1
    tst     r1,r1
    bt      out
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{CATCH},r5
    mov     #{LIFT},r6
    jsr     @r1                 ! the hold, 15/11 frame 13 (the anti-air's pickup ends elsewhere)
    mov     #{HOLD_FRAME},r7
    mov.w   =K141,r0
    mov     #0,r1
    mov.b   r1,@(r0,r14)        ! cg_type 0
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! routine_2 1: holding him (the frame is held: no pl_char_move)
out:
    mov.w   =KHIT,r0
    mov.b   @(r0,r14),r1
    tst     r1,r1
    bt      out_ret             ! no hit pose
    add     #-1,r1
    mov.b   r1,@(r0,r14)
    mov     #{HIT_GRIP},r2      ! the hit pose's grip
    tst     r1,r1
    bf      out_grip
    mov     #{JUMP_GRIPS[0]},r2 ! over, in the air: the carry jump's grip
    mov.b   @(6,r14),r0
    cmp/eq  #2,r0
    bt      out_grip
    mov     #{LIFT_GRIPS[HOLD_FRAME]},r2   ! on the ground: the hold's
out_grip:
    mov.w   =K150,r0
    mov.b   r2,@(r0,r14)        ! cg_rival: the grip the victim is held at
out_ret:
    lds.l   @r15+,pr
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
throw_far:
    bra     throw
    nop
release_far:
    bra     release
    nop
air_far:
    bra     air
    nop
ground_far:
    bra     ground
    nop
.pool

throw_set:                      ! r6 animation, r7 frame, r2 record: 3, a throw played to its end
    mov.w   =K1A1,r0
    mov.b   r2,@(r0,r14)        ! atck_no: the record the victim is let go with
    mov     #3,r0
    mov.b   r0,@(6,r14)
    mov     #0,r0
    mov.b   r0,@(7,r14)         ! routine_3 0: not let go yet
    mov.w   =K141,r0
    mov     #0,r1
    mov.b   r1,@(r0,r14)        ! cg_type 0
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    jsr     @r1
    mov     #{CATCH},r5
    mov.w   =K1F9,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #2,r0
    bf      ts_v                ! on the ground
    mov.w   =K1FC,r0
    mov.b   @(r0,r14),r0
    tst     r0,r0
    bt      ts_v                ! from a normal jump
    bra     yell
    mov     #{VOICE_PILE},r5    ! from a super jump: the pile driver's yell
ts_v:
    mov     #{VOICE_THROW},r5
yell:                           ! r5: his voice, then out
    mov.l   =PL_VOICE_REQ,r1
    jsr     @r1
    mov     r14,r4
    bra     out
    nop

turn:                           ! he turns round (pl_dir, disp_dir)
    mov.w   =K1D2,r0
    mov.b   @(r0,r14),r1
    mov     #1,r2
    xor     r2,r1
    mov.b   r1,@(r0,r14)
    extu.b  r1,r1
    mov.w   =K130,r0
    rts
    mov.w   r1,@(r0,r14)
.pool

ground:                         ! 1: holding him overhead, standing
    mov.w   =K34E,r0
    mov.w   @(r0,r14),r2        ! pressed this frame
    mov.w   =K34A,r0
    mov.w   @(r0,r14),r3        ! held, forward and back by his facing
    mov.w   =KPUNCH,r1
    tst     r1,r2
    bf      g_punch
    mov.w   =KKICK,r1
    tst     r1,r2
    bf      g_kick
    bra     g_move
    nop
g_punch:
    mov.w   =KDOWN,r1
    tst     r1,r3
    bf      pile
    mov.w   =KBACK,r1
    tst     r1,r3
    bf      suplex
    bra     hurl_start
    nop
g_kick:
    mov.w   =KDOWN,r1
    tst     r1,r3
    bf      pile                ! down + kick: the pile driver, as down + punch
    mov.w   =KBACK,r1
    tst     r1,r3
    bt      fling
    bsr     turn                ! back: he turns round first
    nop
fling:                          ! kick, forward or none + kick: 15/11's wind-up and throw, across the screen
    mov     #{REC_FLING},r2
fling_r2:                       ! r2: the record
    mov     #{LIFT},r6
    bra     throw_set
    mov     #{FLING_FROM},r7

pile:                           ! down + punch: his kick throw from its overhead frame
    mov     #-63,r1             ! catch_no 1 | 0xC0
    mov.w   =K1F7,r0
    mov.b   r1,@(r0,r14)
    mov.b   r1,@(r0,r13)
    mov     #0,r0
    mov.b   r0,@(6,r14)
    mov.b   r0,@(7,r14)
    mov.l   =CHAR_SET,r1
    mov     r14,r4
    mov     #{CATCH},r5
    jsr     @r1                 ! 15/23: nml_k_jump hops on its cg_type
    mov     #23,r6
    mov.w   =KPILE,r0
    mov     #1,r1
    mov.b   r1,@(r0,r14)        ! his kick throw is the pile driver: REC_PILE
    bra     yell
    mov     #{VOICE_PILE},r5

suplex:                         ! back + punch: his punch throw's bridge suplex
    mov     #-62,r1             ! catch_no 2 | 0xC0
    mov.w   =K1F7,r0
    mov.b   r1,@(r0,r14)
    mov.b   r1,@(r0,r13)
    mov     #0,r0
    mov.b   r0,@(6,r14)
    mov.b   r0,@(7,r14)
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{CATCH},r5
    mov     #6,r6
    jsr     @r1                 ! 15/6 from frame 2, past the grab
    mov     #2,r7
    bra     out
    nop

hurl_start:                     ! forward or no direction + punch: 15/19, the Giant Swing toss's record
    mov     #{HURL},r6
    mov     #0,r7
    bra     throw_set
    mov     #{REC_HURL},r2

g_move:
    mov.w   =KDOWN,r1
    tst     r1,r3
    bt      g_nodown
    mov     #12,r0
    bra     out
    mov.w   r0,@(30,r14)        ! timer1: up within 12 frames is a super jump
g_nodown:
    mov.w   @(30,r14),r0
    cmp/pl  r0
    bf      g_j
    add     #-1,r0
    mov.w   r0,@(30,r14)
g_j:
    mov.w   =KUP,r1
    tst     r1,r3
    bf      jump                ! up held (forward and back alone do nothing)
    bra     out
    nop

jump:                           ! jump_dir: -1 straight up, 0 forward, 1 back
    mov     #-1,r1
    mov.w   =KFWD,r0
    tst     r0,r3
    bt      j_back
    mov     #0,r1
j_back:
    mov.w   =KBACK,r0
    tst     r0,r3
    bt      j_set
    mov     #1,r1
j_set:
    mov.w   =K1D3,r0
    mov.b   r1,@(r0,r14)        ! jump_dir
    mov.w   @(30,r14),r0
    cmp/pl  r0
    movt    r1
    mov.w   =K1FC,r0
    mov.b   r1,@(r0,r14)        ! sjump_flag: 1 if down came just before up
    mov.l   =JUMP_SPD_SET,r1
    jsr     @r1                 ! his jump's (or super jump's) speeds
    mov     r14,r4
    mov.w   =K1F9,r0
    mov     #2,r1
    mov.b   r1,@(r0,r14)        ! in the air
    mov     #2,r0
    mov.b   r0,@(6,r14)         ! routine_2 2: carrying him in the air
    mov.l   =CHAR_SET,r1
    mov     r14,r4
    mov     #{CATCH},r5
    jsr     @r1                 ! 15/12: the carry jump, looping
    mov     #{JUMP},r6
    bra     out
    nop
.pool


air:                            ! 2: carrying him in a jump
    mov.w   =K34E,r0
    mov.w   @(r0,r14),r2
    mov.w   =K34A,r0
    mov.w   @(r0,r14),r3
    mov.w   =KATCK,r1
    tst     r1,r2
    bt      a_move_far
    mov.w   =KDOWN,r1
    tst     r1,r3
    bf      a_pile
    mov.w   =KBACK,r1           ! punch or kick: the throw across the screen
    tst     r1,r3
    bt      a_fling
    bsr     turn                ! back: he turns round first
    nop
a_fling:                        ! the screen follows him only from a super jump
    mov.w   =K1FC,r0
    mov.b   @(r0,r14),r0        ! sjump_flag
    tst     r0,r0
    bf      fling
    bra     fling_r2
    mov     #{REC_FLING_LOW},r2
a_move_far:
    bra     a_move
    nop
a_pile:                         ! down + punch or kick: the pile driver on landing (nml_k_fall)
    mov     #-63,r1
    mov.w   =K1F7,r0
    mov.b   r1,@(r0,r14)
    mov.b   r1,@(r0,r13)
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! routine_2 1: nml_k_fall
    mov     #0,r0
    mov.b   r0,@(7,r14)
    mov     r14,r2
    add     #0x68,r2
    mov     #0,r1
    mov.l   r1,@r2              ! acc.x 0
    mov.l   =CHAR_SET,r1
    mov     r14,r4
    mov     #{CATCH},r5
    jsr     @r1                 ! 15/7: the kick throw's fall
    mov     #7,r6
    mov.w   =KPILE,r0
    mov     #1,r1
    mov.b   r1,@(r0,r14)        ! his kick throw is the pile driver: REC_PILE
    bra     yell
    mov     #{VOICE_PILE},r5
a_move:
    bsr     fall
    nop
    mov.b   @(6,r14),r0
    cmp/eq  #2,r0
    bf      a_land
    mov.l   =CHAR_MOVE,r1
    jsr     @r1                 ! 15/12 on in the air
    mov     r14,r4
    bra     out_a
    nop
a_land:                         ! landed: back to the overhead hold
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{CATCH},r5
    mov     #{LIFT},r6
    jsr     @r1
    mov     #{HOLD_FRAME},r7
    mov.w   =K141,r0
    mov     #0,r1
    mov.b   r1,@(r0,r14)        ! cg_type 0
    bra     jump_hit            ! each landing hits him
    nop
out_a:
    bra     out
    nop
.pool

throw:                          ! 3: a throw (15/19, 15/11) to its end
    mov.w   =K1F9,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #2,r0
    bf      t_anim
    bsr     fall                ! thrown in a jump: he falls on
    nop
t_anim:
    mov.l   =CHAR_MOVE,r1
    jsr     @r1
    mov     r14,r4
    exts.b  r0,r0
    cmp/pz  r0
    bf      t_end               ! the animation's end
    mov.b   @(7,r14),r0
    tst     r0,r0
    bt      t_go
    mov.w   @(30,r14),r0        ! let go: timer1 to the end
    add     #-1,r0
    mov.w   r0,@(30,r14)
    cmp/pl  r0
    bt      out_t
t_end:
    mov.w   =K1F9,r0            ! the end: standing, or falling as from a jump
    mov.b   @(r0,r14),r0
    cmp/eq  #2,r0
    mov.l   =STAND_RET,r1
    bf      t_ret
    mov.l   =JUMP_RET,r1
t_ret:
    jsr     @r1
    mov     r14,r4
out_t:
    bra     out
    nop
t_go:
    mov.w   =K141,r0
    mov.b   @(r0,r14),r1
    tst     r1,r1
    bt      out_t
    mov     #0,r1
    mov.b   r1,@(r0,r14)        ! cg_type 0
    mov     #1,r0
    mov.b   r0,@(7,r14)         ! routine_3 1: let go
    mov     #{AFTER},r0
    mov.w   r0,@(30,r14)        ! timer1: the most frames he plays on after
    {to_victim(1)}
    bra     out
    nop
.pool

jump_hit:                       ! each landing hits him: a hit mark, the combo count, the hit pose
    mov.w   =K1B4,r0
    mov.l   r14,@(r0,r13)       ! dm_hit_w: Colossus
    mov.w   @(30,r14),r0        ! timer1: -1 after a super jump (fall)
    cmp/pz  r0
    mov     #{REC_JUMP_HIT},r1
    bt      jh_rec
    mov     #{REC_SJUMP_HIT},r1
jh_rec:
    mov     #0,r0
    mov.w   r0,@(30,r14)
    mov.w   =K1A1,r0
    mov.b   r1,@(r0,r13)        ! his atck_no: the record his hit is read from
    mov.b   r1,@(r0,r14)        ! and Colossus's, for a let-go
    mov.l   =CATCH_DAMAGE,r1
    jsr     @r1                 ! catch_damage(Colossus): the hit on the held victim
    mov     r14,r4
    mov.l   =COMBO_HIT,r1
    mov     r14,r5
    jsr     @r1                 ! combo_hit(victim, Colossus)
    mov     r13,r4
    mov.w   =K150,r0
    mov     #{HIT_GRIP},r1
    mov.b   r1,@(r0,r14)        ! cg_rival: the hit pose's grip
    mov     r14,r4
    mov.l   =CATCH_POS_SET,r1
    jsr     @r1                 ! catch_pos_set(Colossus, victim): him where he is drawn this frame
    mov     r13,r5
    add     #-12,r15
    mov.l   =HIT_OFS,r1
    mov     #0,r2
    mov.l   r2,@r15             ! the spark's offset from him: x
    mov.l   r1,@(4,r15)         ! y
    mov.l   r2,@(8,r15)         ! z
    mov     r13,r4
    mov     r15,r5
    mov.l   =HIT_MARK_SET,r1
    jsr     @r1                 ! hit_mark_set(victim, &ofs, 0): the spark on him
    mov     #0,r6
    add     #12,r15
    mov.l   =DOWN_SE_REQ,r1
    jsr     @r1                 ! his slam, as on a wall
    mov     r13,r4
    mov.w   =K420,r0
    mov.w   @(r0,r13),r0
    cmp/pl  r0
    bf      jh_ko
    mov.w   =KHIT,r0
    mov     #{HIT_POSE_TIME},r1
    mov.b   r1,@(r0,r14)        ! the hit pose for a while
    bra     out
    nop
jh_ko:                          ! knocked out: let go, knocked away by the hit
    mov     #3,r0
    mov.b   r0,@(6,r14)         ! routine_2 3: he lets go, landed
    mov     #1,r0
    mov.b   r0,@(7,r14)         ! let go
    mov     #{AFTER},r0
    mov.w   r0,@(30,r14)
    {to_victim(1)}
    bra     out
    nop
.pool

release:                        ! he breaks free into an air recovery: a small hop
    mov     r13,r2
    add     #0x5C,r2
    mov     #0,r1
    mov.l   r1,@r2              ! spd.x 0
    mov.l   r1,@(12,r2)         ! acc.x 0
    mov.l   =RISE,r1
    mov.l   r1,@(4,r2)          ! spd.y
    mov.l   =GRAV,r1
    mov.l   r1,@(16,r2)         ! acc.y
    mov.w   =K1F9,r0
    mov     #2,r1
    mov.b   r1,@(r0,r13)
    mov.l   =ACT_SET,r1
    mov     r13,r4
    jsr     @r1                 ! pl_act_set(victim, N_AIR_RECOVER)
    mov     #15,r5
    mov.w   =K1F9,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #2,r0
    mov.l   =STAND_RET,r1
    bf      r_go
    mov.l   =JUMP_RET,r1
r_go:
    jsr     @r1
    mov     r14,r4
    bra     out
    nop
.pool

fall:                           ! his jump's move, the wall, and the landing (r14)
    sts.l   pr,@-r15
    {move_xy}
    mov.l   =WALL_CK,r1
    jsr     @r1
    mov     r14,r4
    mov     r14,r1
    add     #0x60,r1
    fmov.s  @r1,fr1             ! spd.y
    fldi0   fr2
    fcmp/gt fr1,fr2
    bf      f_out               ! still rising
    mov     r14,r1
    add     #0x38,r1
    fmov.s  @r1,fr0
    mov.w   =K41C,r0
    fmov.s  @(r0,r14),fr1
    fcmp/gt fr1,fr0
    bt      f_out               ! above the floor
    fmov.s  fr1,@r1             ! on it
    mov     r14,r2
    add     #0x5C,r2
    mov     #0,r1
    mov.l   r1,@r2
    mov.l   r1,@(4,r2)
    mov.l   r1,@(12,r2)
    mov.l   r1,@(16,r2)
    mov.w   =K1F9,r0
    mov.b   r1,@(r0,r14)        ! standing
    mov.w   =K1FC,r0
    mov.b   @(r0,r14),r2        ! the jump's sjump_flag
    mov.b   r1,@(r0,r14)        ! sjump_flag 0
    mov.l   r2,@-r15
    mov.l   =LAND_EF_SET,r1
    jsr     @r1
    mov     r14,r4
    mov.l   @r15+,r2
    mov.b   @(6,r14),r0
    cmp/eq  #2,r0
    bf      f_out
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! landed with him: holding him on the ground
    neg     r2,r0
    mov.w   r0,@(30,r14)        ! timer1 -1: it was a super jump (the landing hit reads it)
f_out:
    lds.l   @r15+,pr
    rts
    nop
.pool
'''
    return assemble(src, consts=CATCH_CONSTS)


def dat_lines():
    d = game_files.read(DAT)
    sec = struct.unpack_from('<16I', d, 0)
    s5 = sec[5]
    group = s5 + struct.unpack_from('<I', d, s5 + 0x100 + 4 * CATCH)[0]
    L = [f'file /{DAT}    # Colossus']

    def frame(anim, k):
        o = s5 + struct.unpack_from('<I', d, group + 4 * anim)[0] + 20 * k
        return o

    for anim, grips in ((LIFT, LIFT_GRIPS), (HURL, HURL_GRIPS), (JUMP, JUMP_GRIPS),
                        (LIFT, FLING_GRIPS)):
        for k, g in grips.items():
            o = frame(anim, k) + 0x10
            assert d[o:o + 2] == b'\0\0', (anim, k, d[o:o + 2])
            L.append(f'{o:08X}  00 -> {g:02x}   # {CATCH}/{anim} frame {k}: grip {g}')
    n = 0
    while not d[frame(AIR_ANIM, n) + 3] & 0x80:
        n += 1
    assert n + 1 >= len(AIR_FRAMES) + len(PULL_FRAMES), n
    for start, frames in ((0, AIR_FRAMES), (PULL_FROM, PULL_FRAMES)):
        anim = AIR_ANIM
        for k, (src, t) in enumerate(frames, start):
            new = bytearray(d[frame(HURL, src):frame(HURL, src) + 20])
            last = k == start + len(frames) - 1
            new[1] = 1 if last else 0              # cg_type on the last: a catch goes on to the hold
            new[2] = t
            new[3] = 0x80 if last else 0           # the end
            new[0x10] = HURL_GRIPS.get(src, 0)     # the hurl's grips, which the lines above add to it
            new[0x12] = STAND_BOX                  # his standing body boxes: he can be hit
            o = frame(anim, k)
            L.append(caves.edit_line(f'{o:08X}', d[o:o + 20], bytes(new).hex(' '),
                                     f'{CATCH}/{anim} frame {k} (unused): {CATCH}/{HURL} frame {src}, '
                                     f'{t} frames' + (', the end' if last else '')))
    o = frame(LIFT, HOLD_FRAME) + 0x12
    assert d[o:o + 2] == b'\0\0', d[o:o + 2]
    L.append(f'{o:08X}  00 -> {STAND_BOX:02x}   # {CATCH}/{LIFT} frame {HOLD_FRAME} (the hold): '
             f'frame boxes {STAND_BOX}, his standing body boxes')
    o = frame(WHIFF_ANIM, WHIFF_FRAME) + 0x12
    assert d[o:o + 2] == b'\0\0', d[o:o + 2]
    L.append(f'{o:08X}  00 -> {STAND_BOX:02x}   # {CATCH}/{WHIFF_ANIM} frame {WHIFF_FRAME} (the whiff): '
             f'frame boxes {STAND_BOX}, his standing body boxes')
    for k in JUMP_GRIPS:
        o = frame(JUMP, k) + 0x12
        assert d[o:o + 2] == b'\0\0', d[o:o + 2]
        L.append(f'{o:08X}  00 -> {JUMP_BOX:02x}   # {CATCH}/{JUMP} frame {k} (the carry jump): '
                 f'frame boxes {JUMP_BOX}, his jump\'s body boxes')
    s8 = sec[8]
    for n, (base, change) in NEW_RECORDS.items():
        o = s8 + 28 * n
        old = d[o:o + 28]
        assert old == bytes(28), (n, old)
        new = bytearray(d[s8 + 28 * base:s8 + 28 * base + 28])
        for k, v in change.items():
            new[k] = v
        L.append(caves.edit_line(f'{o:08X}', old, bytes(new).hex(' '),
                                 f'hit record {n:#04x}, from {base:#04x}'))
    s3 = sec[3]
    for v in VICTIMS:
        x, y, no, dr, pr, rot = struct.unpack_from('<hhBBbB', d, s3 + v * 1024 + BASE_GRIP * 8)
        for g, (dx, dy, turn) in GRIP_MOVE.items():
            o = s3 + v * 1024 + g * 8
            old = d[o:o + 8]
            assert old == bytes(8), (v, g, old)
            new = struct.pack('<hhBBbB', x + dx, y + dy, no, dr, pr, (rot + turn) & 0xFF)
            L.append(caves.edit_line(f'{o:08X}', old, new.hex(' '), f'victim {v:#04x}, grip {g}'))
        # the hit pose: the hold's grip with pose HIT_POSE
        dx, dy, turn = GRIP_MOVE[LIFT_GRIPS[HOLD_FRAME]]
        o = s3 + v * 1024 + HIT_GRIP * 8
        old = d[o:o + 8]
        assert old == bytes(8), (v, HIT_GRIP, old)
        new = struct.pack('<hhBBbB', x + dx, y + dy, HIT_POSE, dr, pr, (rot + turn) & 0xFF)
        L.append(caves.edit_line(f'{o:08X}', old, new.hex(' '), f'victim {v:#04x}, grip {HIT_GRIP} (hit pose)'))
    return L


HEADER = '''# Colossus's overhead lift (Marvelous Mayhem). Generated by tools/colossus_lift.py; edit that, not this file.
#
# Quarter circle back + punch next to an opponent standing, crouching or knocked down: he picks
# him up and holds him overhead (his unused lift animation); out of reach, a whiff. Back, down,
# down-back + punch: the anti-air version, grabbing an opponent in the air in his reach (his
# hurl played backward), then the same hold. Mashing frees the held opponent; each carry jump's landing hits him. Up or down-up jump
# carrying him; down + punch or kick pile driver, forward + punch hurl, back + punch suplex,
# kick a throw across the screen; in the air down + punch or kick a pile driver on landing,
# punch or kick the throw across the screen (the screen following only from a super jump).
# Five seconds after the grab, or once he mashes free, a held opponent breaks free into an air recovery.
# See tools/colossus_lift.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        L.append(f'file /{name}    # Colossus, code copy {"ABCDEF"[k]}')
        for i, (piece, off) in HOOKS.items():
            o = TBL + 4 * i
            assert struct.unpack_from('<I', d, o)[0] == base + off, (name, i)
            L.append(caves.edit_line(f'{o:08X}', d[o:o + 4], f'{{colossus_lift.{piece}}}',
                                     f'pl32_tbl[{i}] -> colossus_lift.{piece}, then his own'))
    L += dat_lines()
    pieces = [('com', code_com(), 'the lift\'s command, then pl32_com_ck'),
              ('sp', code_sp(), 'the lift\'s whiff, or pl32_sp_atck'),
              ('set', code_set(), 'the lift\'s start, or pl32_catch_set'),
              ('catch', code_catch(), 'the lift each frame, or pl32_catch'),
              ('hold', code_hold(), 'where the lifted victim is, or pl32_hold')]
    L += ['', '# The code: pieces the build places in free space in 1ST_READ.BIN (tools/caves.py).',
          'file /1ST_READ.BIN']
    size = 0
    for name, (c, rc), note in pieces:
        L += caves.piece_lines(f'colossus_lift.{name}', c, rc, note=note)
        size += len(c)
    L += caves.piece_lines('colossus_lift.rec', struct.pack(f'<{len(REC)}H', *REC),
                           note='the command: quarter circle back + punch, on the ground')
    L += caves.piece_lines('colossus_lift.rec_air', struct.pack(f'<{len(REC_AIR)}H', *REC_AIR),
                           note='the anti-air command: back, down, down-back + punch, on the ground')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({size} bytes of code)')


if __name__ == '__main__':
    main()
