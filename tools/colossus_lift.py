"""Colossus's overhead lift (Marvelous Mayhem): writes patches/colossus_lift.patch.

  python tools/colossus_lift.py [OUT]       (OUT defaults to the patch above)

A command throw from Colossus's unused lift animations. On the ground, half circle back
(forward, down-forward, down, down-back, back) + a punch, with the opponent standing or
crouching in his throw's reach, or lying within reach: he crouches, picks him up and holds
him over his head. With no one to grab he whiffs (15/20's lunging reach, unused). While he
holds him:

  up (up-forward, up-back)   jump that way; down then up: super jump, carrying him (15/12,
                       unused: arms up behind his head); forward or back alone does nothing
  down + punch or kick   pile driver: his kick throw from its overhead frame (hop, sit-out slam)
  forward / no direction + punch   hurl him forward (the unused hurl, 15/19)
  back + punch         suplex: his punch throw's bridge suplex, backward
  kick, forward / back + kick   wind up and throw him across the screen that way (15/11 from
                       frame 14, unused: a one-arm wind-up and throw), high, the screen
                       following him
  in the air: down + punch or kick   pile driver on landing
  in the air: punch or kick, forward / back + punch or kick   the throw across the screen;
                       the screen follows him only from a super jump

Three seconds (HOLD_TIME frames) after the grab, if he is still held, the opponent
breaks free into an air recovery and Colossus is back to normal.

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
 - colossus_lift.com: com_nml_ck on the command record colossus_lift.rec (down,
   half circle back + punch, ground only, the record Cyclops's command throw has, with
   command work com_w11 +0x3C4, which his code never uses). Both punches together stay his
   Super Armor (quarter circle back + both punches). Then the opponent (target_w): if
   lying (pl_stance 3), not held, on point, alive, hittable (dm_flag), no catch_ng_timer,
   not Abyss, within HEIGHT of the floor and RANGE across; otherwise pl_catch_ck, the
   engine's throw check (his frame's throw box, the throw rules: not in hit or block stun,
   not guarding, on the ground). Then catch_no = 5 | CATCH_ESC_NG | CATCH_ESC2_NG (no
   breaking free) and pl_catch_set, the engine's throw start, which calls catch_set. With
   neither, the whiff: routine_1 PL_NORM, pl_sp_type SP_NO, act_st_set(N_SPECIAL), as his
   own specials start.
 - colossus_lift.sp: for special move SP_NO, 15/20 frame 0 (a lunging one-hand reach)
   held WHIFF_TIME frames, then pl_stand_ret; any other goes to pl32_sp_atck.
 - colossus_lift.set: his speeds to 0, the hold's clock (timer0) to HOLD_TIME,
   atck_pow 32, the victim's pl_stance to the air (he is no longer lying), and 15/11
   from frame START: the pickup.
 - colossus_lift.catch, by routine_2: 0 the pickup (15/11 runs to its frame 13, cg_type
   1, arms straight up); 1 holding him on the ground; 2 carrying him in a jump; 3 a throw
   played to its end (the hurl, the throw across the screen). The
   thrower must set catch_flag each frame or the victim drops (pl_caught), so jumping
   happens here, in the throw: pl_jump_spd_set (jump_dir: -1 straight up, 0 forward, 1
   back; sjump_flag) and our own fall and pl_wall_ck. The pile
   driver and suplex hand over to his own throws, catch_no 1 (from 15/23, the kick
   throw's overhead frame, or in the air its fall 15/7 at nml_k_fall) and 2 (15/6 from
   frame 2); his routines throw with their own records 0x21 and 0x22. The hurl plays
   15/19, the throw across the screen 15/11 from frame 14; on the
   animation's cg_type frame the victim gets catch_type 1 (caught_blow: knocked away by
   the record in his atck_no) with record 0x20 (the Giant Swing toss's, FLY_SCREEN), 0x24
   (FLY_SCREEN: on the ground and from a super jump, sjump_flag) or 0x25 (from a normal
   jump). When the clock runs out (the throws stop it): pl_act_set(victim, N_AIR_RECOVER),
   which keeps his speed, with a small hop, and pl_stand_ret (pl_jump_ret in the air).
 - colossus_lift.hold: for throw 5, catch_pos_set at his frame's grip (cg_rival), or
   nothing while the grip is 0 (the victim lies where he is until the lift).
 - Data (PL32_DAT.BIN): grips on the unused frames (15/11 frames 12 and 13, 15/19
   frames 0-4, 15/12 frames 0 and 1, 15/11 frames 14-21) and those grips
   in his hold table (section 3: a
   row of 128 grips for each victim, 8 bytes: x, y, the victim's group-16 pose, dir,
   prio, turn). Grips 27-32 are empty for every victim. They are made from grip 14, his kick throw's victim lying
   flat (pose 15) over him, moved up to his raised hands, so they fit every victim as
   that one does. The whiff (15/20 frame 0) gets his standing body boxes, so a whiff
   can be punished; the hold frame (15/11 frame 13) gets them too and 15/12 his jump's,
   though while he holds him the engine makes both fighters unhittable (pl_main: dm_flag
   0 for PL_CATCH, and for PL_CAUGHT with no catch_type), as in every throw; once a throw
   lets go the victim can be hit and juggled. Two hit records in empty slots of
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

HOLD_TIME = 180                                # frames from the grab: 3 seconds
RANGE = 200.0                                  # units across (120 dots)
HEIGHT = 24.0                                  # units above the floor
RISE, GRAV = 10.0, -1.2053571                  # the victim's hop into the air recovery
# Hit records (section 8, 28 bytes; slots 0x24 to 0x2F are empty): each new one is a copy of
# one of his throw records with some bytes changed (0 damage, 1 damage_type, 8 vector: 32 steps
# a turn, 16 straight down; 9 power).
REC_HURL = 0x20                                # the Giant Swing toss: 24, FLY_SCREEN
REC_FLING, REC_FLING_LOW = 0x24, 0x25
FLING_VEC = 0x1B                               # 34 degrees up and forward: higher than a super jump
NEW_RECORDS = {REC_FLING: (0x20, {0: 28, 8: FLING_VEC, 9: 0x10}),      # higher and harder, FLY_SCREEN
               REC_FLING_LOW: (0x20, {0: 28, 1: 0x02, 8: FLING_VEC, 9: 0x10})}  # the same, no FLY_SCREEN
AFTER = 48                                     # frames a throw plays on after letting go, at most
SP_NO = 7                                      # the command's move number: none of his
REC = (5, 0x1000, SP_NO, 0, 0x0800, 0x1800, 0x1000, 0x1400, 0x0400, 0x0300)   # COM_GROUND; half circle back, punch
WHIFF_FRAME, WHIFF_TIME = 0, 24                # a whiff: 15/20's reach (frame 0), held this long

ENGINE = dict(COM_NML_CK=0x8C054E58, PL_CATCH_SET=0x8C0522E0, CHAR_SET=0x8C034E8C,
              CHAR_SET2=0x8C034F54, CHAR_MOVE=0x8C034DEE, CATCH_POS_SET=0x8C04CC1C,
              STAND_RET=0x8C051648, JUMP_RET=0x8C05176E, WALL_CK=0x8C0500AC,
              LAND_EF_SET=0x8C0511B4, WALK_SPD_SET=0x8C04FD92, JUMP_SPD_SET=0x8C04FC9E,
              ACT_SET=0x8C0532A8, CATCH_SE_REQ=0x8C0423FC, PL_CATCH_CK=0x8C045790,
              ACT_ST_SET=0x8C0530D8)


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
    bt      orig
    mov.w   =K34E,r0
    mov.w   @(r0,r14),r1        ! the buttons pressed
    mov.w   =K300,r2
    and     r2,r1
    cmp/eq  r2,r1
    bt      orig                ! both punches: his Super Armor
    mov.w   =K20C,r0
    mov.l   @(r0,r14),r13       ! target_w, the opponent's point
    mov.w   =K1F9,r0
    mov.b   @(r0,r13),r0
    cmp/eq  #3,r0
    bt      lying
    mov.l   =PL_CATCH_CK,r1
    jsr     @r1                 ! standing or crouching: his throw's reach and the throw rules
    mov     r14,r4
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
    mov     #0,r0
    mov.b   r0,@(5,r14)         ! routine_1 PL_NORM
    mov.b   r0,@(6,r14)
    mov.b   r0,@(7,r14)
    mov.w   =K1E9,r0
    mov     #{SP_NO},r1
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
orig:
    mov.w   =KORIG,r1
    add     r12,r1              ! pl32_com_ck in his copy
    mov     r14,r4
    lds.l   @r15+,pr
    mov.l   @r15+,r12
    mov.l   @r15+,r13
    jmp     @r1
    mov.l   @r15+,r14
{pool({'REC': '{colossus_lift.rec}', 'COM_NML_CK': 0, 'PL_CATCH_SET': 0, 'PL_CATCH_CK': 0,
       'ACT_ST_SET': 0, 'S_PL': SLOT0,
       'HEIGHT': f32(HEIGHT), 'RANGE': f32(RANGE)},
      dict(K1A4=0x1A4, K3C4=0x3C4, K34E=0x34E, K300=0x300, K20C=0x20C, K1F9=0x1F9, K411=0x411,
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
    mov     #0,r0
    mov.w   r0,@(30,r14)        ! timer1: down held (super jump)
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{CATCH},r5
    mov     #{LIFT},r6
    jsr     @r1                 ! 15/11 from frame START: the pickup
    mov     #{START},r7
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
      dict(K1F7=0x1F7, K1F9=0x1F9, K205=0x205, KTIME=HOLD_TIME, K1A4=0x1A4, KORIG=HOOKS[10][1]))}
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
    {slot('r4', 'r1')}
    mov.w   =KORIG,r2
    add     r2,r1
    jmp     @r1                 ! pl32_sp_atck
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
{pool({'CHAR_SET2': 0, 'STAND_RET': 0, 'S_PL': SLOT0},
      dict(K1E9=0x1E9, KTIME=WHIFF_TIME, K1A4=0x1A4, KORIG=HOOKS[8][1]))}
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
    jmp     @r1                 ! pl32_catch: his own throws
    nop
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
    mov     #0,r1
    mov.b   r1,@(r0,r14)        ! cg_type 0
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! routine_2 1: holding him (the frame is held: no pl_char_move)
out:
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
    bra     out
    nop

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
    bra     out_a
    nop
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
    mov.b   r1,@(r0,r14)        ! sjump_flag 0
    mov.l   =LAND_EF_SET,r1
    jsr     @r1
    mov     r14,r4
    mov.b   @(6,r14),r0
    cmp/eq  #2,r0
    bf      f_out
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! landed with him: holding him on the ground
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
    return L


HEADER = '''# Colossus's overhead lift (Marvelous Mayhem). Generated by tools/colossus_lift.py; edit that, not this file.
#
# Half circle back + punch next to an opponent standing, crouching or knocked down: he picks
# him up and holds him overhead (his unused lift animation); out of reach, a whiff. Up or down-up jump
# carrying him; down + punch or kick pile driver, forward + punch hurl, back + punch suplex,
# kick a throw across the screen; in the air down + punch or kick a pile driver on landing,
# punch or kick the throw across the screen (the screen following only from a super jump).
# Three seconds after the grab a held opponent breaks free into an air recovery.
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
                           note='the command: half circle back + punch, on the ground')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({size} bytes of code)')


if __name__ == '__main__':
    main()
