"""Dhalsim's counters (Marvelous Mayhem): writes patches/dhalsim_counter.patch.

  python tools/dhalsim_counter.py [OUT]       (OUT defaults to the patch above)

Three counter stances from his unused animations 21/8, 21/9 and 21/10 (PL25_DAT.BIN). On the
ground, back, down, down-back + punch is the medium counter (standing, 21/8), taking anything
but a low, from the ground or the air, and back, down, down-back + kick the low counter
(crouching, 21/9), taking lows. In the air, back, down, down-back + any button is the air
counter (21/10): he drifts as in an air Yoga Fire and takes anything. Each holds its pose a second
(60 frames, the animations' own first frame). An attack of the kind it counters that touches it is
caught; anything else hits him as usual. Light buttons (LP, LK) catch for 40 frames and the strike
knocks the attacker down. Heavy buttons (HP, HK) catch for 20; the strike pops him straight up,
helpless (Sabretooth's HP Berserker Claw's hit, higher), and Dhalsim teleports up beside him near
the top and falls free in a super jump, his air attacks ready (from his Yoga Flight, he flies on
instead). While a stance can catch, he blinks
white. A counter that catches nothing ends in a recovery he can be hit in and can't act in: 10
frames, falling in the air.

How it works:

 1. The stances. Each animation's first frame is the pose, held 60 frames; its next frames
    are the strike. The game's counter stance (hit.c push_ck, 0x8C045C0C, run before the hit
    check each frame) catches an attack box that touches a fighter's counter box (frame box
    atck_box2 negative, the low 13 bits a hit box) while he has ATR_COUNTER (0x80) in dm_attr
    (+0x1AE): both freeze (hit stop 10 and 11), the attack can't land that frame, nothing can
    throw him for 8 frames, and the flag is cleared (Cammy's Cannon Revenge, Jill's Return
    Fire). His frame boxes 44 and 45 (played only by the unused 20/10 and 20/11, the poses
    alone) hold one box each in front of him: hit box 46 a medium zone (50 to 120 units
    ahead, 64 to 172 up), 47 a low zone (down to the floor). With 46 (20/12's) they become
    the stances' frame boxes: his body boxes (from 48, 49, 50: standing, crouching, air) and
    a zone as the counter box: the low counter's 47, the medium and air counters' a new one,
    hit box 161 (from just behind him to 167 ahead, 150 below his feet to 249 up), which takes
    jump-ins too. In the air the stance drifts as air Yoga Fire does (s_pl25.c sp_fire): his
    speed across / 16, up / 8, no push across and gravity / 64, never under the floor.
 2. The kind. push_ck takes any attack. Each frame of the window, the stance sets
    ATR_COUNTER only while every opponent with an attack under way (cg_atck_flag +0x14A &
    0xE0, startup included) has one this stance counters, by its hit record
    (hit_data_tbl +0x174 [atck_no +0x1A1 & 0x7F], byte 2: & 0x0F 4 a low, 0x20 a hyper
    combo) and his stance (+0x1F9 2 in the air): the low counter takes lows from the ground,
    the medium counter anything but a low, from the ground or the air, the air counter (in
    the air only) anything; hyper combos never. So an attack it
    doesn't counter finds the flag off and hits his body. The matching attacker is kept
    (catch_w +0x1C8): the one the strike faces. While the flag is on he blinks white, 3
    frames on and 3 off: ef_color_set(0x8C03544C) with his get-up glow's white (pl_color
    +0x25 * 5 + 4), pl_color_set(0x8C035162) back to his own colours.
 3. The strike. When the flag he set is gone, the stance was touched: the animation goes on
    from its frame 1, frames 1 to 3 given an attack box (frame boxes 79, 85, 111, unused,
    with hit box 159, the low strike's, or 160 reaching 333 or 300 units ahead) and the hit record 0x28 (light: his
    sweep's knock-down, 18) or 0x29 (heavy: Sabretooth's 0x31, 18, straight up, knocked up
    helpless until he lands). Its 18 frames outlast an attack's invincible start (a
    Shoryuken's). Dhalsim can't be hit or thrown (catch_ng_timer) from the catch until he
    is free again.
 4. The heavy counter's teleport. HIT_AFTER frames after the hit: his Yoga Teleport's vanish
    (21/5 from frame OUT_FROM); hidden until the victim (em_w +0x1B0, set by the hit) rises
    slowly enough (spd.y +0x60) to peak while Dhalsim forms, at most MAX_HIDE frames; then
    in the air SHORT units short of him on Dhalsim's side and ABOVE units over his height,
    the reappearance (21/6 from frame IN_FROM, cut at its sitting frame IN_TO), and a fall
    as from a super jump (pl_air_set 0x8C053082, then sjump_flag +0x1FC 1, so pl_jump_ret
    0x8C05176E goes on to pl_sjump_ret), free to attack. A counter started in his Yoga Flight
    (his own flying flag +0x201 set, as it stays through the counter) leaves sjump_flag
    alone: he goes back to his flight, and his attacks there don't cause flying screen.
 5. The end. A counter that caught goes free at once after its strike or teleport. One whose
    pose ran out with nothing caught has RECOVER frames (routine_2 6) of its last frame, open
    to hits and with no control; in the air he falls meanwhile with his super jump's gravity
    (sjump_spd_tbl, type 0x25) and stands on landing. Then on the ground he stands
    (pl_stand_ret); in the air he falls as from a jump.

Hooks (S_PL25A to F.BIN, his code copies at 0x8CE30000 + 0x8000 a slot): pl25_tbl (file 0x3E40)
[1] com_ck and [8] sp_atck point at the pieces, which pass anything else on to his own. The
command: back, down, down-back (one record) on command work com_w11 (+0x3C4), his 0 to 10
being his own; move number 14 (his are 0 to 13), which the computer never picks. On the ground
a punch is the medium counter and a kick the low one; in the air any button is the air
counter; HP and HK are the heavy ones. Both buttons of a pair go to his
own code (Yoga Teleport, Yoga Float), and so does a press that completes his half circle back
(Yoga Flame, com_w1 +0x374; Yoga Blast, com_w2 +0x37C): its work has the motion done (step 2)
or waits for back only. The command check also clears a leftover ATR_COUNTER whenever he is
not in a special move. routine_3 holds the kind (bits 0-1), heavy (0x10), started in the air
(0x20) and armed last frame (0x80).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sh4asm import assemble  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'dhalsim_counter.patch'

CODE_FILES = [f'S_PL25{s}.BIN' for s in 'ABCDEF']
SLOT0, SLOT = 0x0CE30000, 0x8000
TBL = 0x3E40                                   # pl25_tbl in the file
HOOKS = {1: ('com', 0x0024), 8: ('sp', 0x1D3A)}

DAT = 'PL25_DAT.BIN'
SPECIAL = 21                                   # Char_Special
STANCE = {0: 8, 1: 9, 2: 10}                   # kind: 21/n (medium, low, air)
# kind: (frame box the pose gets, the body boxes it copies, the zone that is its counter box)
STANCE_BOX = {0: (44, 48, 161), 1: (45, 49, 47), 2: (46, 50, 161)}   # 161 standing: jump-ins too
STRIKE_BOX = {0: 79, 1: 85, 2: 111}            # unused frame boxes: the strike's frame 1
STRIKE_HB = {0: 160, 1: 159, 2: 160}           # empty hit boxes: the strike's reach (standing: up to a jump-in)
STRIKE_FRAMES = (1, 2, 3)                      # the strike's frames with the reach: 18 frames, past an invincible start
HIT_BOXES = {159: (-100, 100, -60, 60),        # x, w, y, h in dots (x < 0 ahead, y < 0 up):
             160: (-90, 90, -80, 100),         # 0-333 units ahead; the air strike's: 0-300, 43 below to 386 up
             161: (-45, 55, -23, 93)}          # the air counter's zone: 167 ahead, 150 below his feet to 249 up
REC_LIGHT, REC_HEAVY = 0x28, 0x29              # empty hit records
LIGHT_FROM = ('PL25_DAT.BIN', 0x0B, {0: 18, 2: 0x10, 5: 12, 0x10: 0, 0x11: 0})   # his c.HK's
HEAVY_FROM = ('PL2B_DAT.BIN', 0x31, {8: 0, 9: 11, 0x10: 0, 0x11: 0, 0x19: 0})   # Sabretooth's HP Berserker Claw: straight up, higher

SP_NO = 14
FLASH = 4                                      # his get-up glow's palette 4: white
POSE = 60                                      # frames in the pose
STARTUP = 3                                    # frames before it catches
WINDOW = (40, 20)                              # light, heavy: frames it catches
HIT_AFTER = 2                                  # heavy: strike frames after the hit
TELE_OUT, TELE_IN = 5, 6                       # 21/5 vanish, 21/6 reappear
OUT_FROM = 15                                  # 21/5: from the smoke
SHORT = 30                                     # units short of him, on his own side
MAX_HIDE = 40                                  # frames hidden at most, waiting for his peak
ABOVE = 30                                     # units above him as Dhalsim forms
FALL_ACC = 1.4732143                           # a knocked-up fighter's fall, units a frame a frame (dm_buttobi_init)
IN_FROM, IN_TO = 2, 7                          # 21/6: the smoke to his sitting pose
RECOVER = (10, 10, 10, 10)                     # frames hittable, no control, after a counter that caught
                                               # nothing: ground light, ground heavy, air light, air heavy
FALL_G = (-15, 28)                             # his super jump's fall, -15/28 units a frame a frame
                                               # (sjump_spd_tbl, type 0x25: -64 * 2.142857 / 256)
DRIFT = (16, 8, 64)                            # air Yoga Fire's drift (s_pl25.c sp_fire_init): speed
                                               # across / 16, up / 8, the fall / 64, no push across

D, DB, B = 0x1000, 0x1400, 0x0400
BUTTONS = 0x0360
REC_CMD = (3, 0, SP_NO, 0, B, D, DB, BUTTONS)          # on the ground or in the air

ENGINE = dict(COM_NML_CK=0x8C054E58, CHAR_SET=0x8C034E8C, CHAR_SET2=0x8C034F54,
              CHAR_MOVE=0x8C034DEE, STAND_RET=0x8C051648, ACT_ST_SET=0x8C0530D8,
              JUMP_RET=0x8C05176E, PL_AIR_SET=0x8C053082, EF_COLOR_SET=0x8C03544C,
              PL_COLOR_SET=0x8C035162,
              PL_WORK=0x8C268340, S_PL=SLOT0)


def frames_of(d, g, n):
    sec = struct.unpack_from('<16I', d, 0)
    s5 = sec[5]
    a = s5 + struct.unpack_from('<I', d, s5 + struct.unpack_from('<I', d, s5 + 0x100 + 4 * g)[0] + 4 * n)[0]
    out = []
    while True:
        out.append(a)
        if d[a + 3] & 0x80:
            return out
        a += 20


def slot(src, dst):
    """dst = the character's code copy (0x0CE30000 + work_no * 0x8000). Uses r0, r2."""
    return f'''
    mov.w   =0x1A4,r0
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
    mov.w   =0x1D0,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #21,r0
    bt      read                ! in a special move: the stance keeps its flag
    mov.w   =0x1AE,r0
    mov.w   @(r0,r14),r1
    mov.w   =0xFF7F,r2
    and     r2,r1
    mov.w   r1,@(r0,r14)        ! dm_attr: no ATR_COUNTER outside it
read:
    mov.l   ={{dhalsim_counter.cmd}},r5
    mov.w   =0x3C4,r6
    add     r14,r6              ! com_w11
    mov.l   =COM_NML_CK,r1
    jsr     @r1
    mov     r14,r4
    extu.b  r0,r13              ! back, down, down-back done
    mov.w   =0x34E,r1
    add     r14,r1
    mov.w   @r1,r1              ! the buttons pressed
    tst     r13,r13
    bt      orig
    mov     #0x60,r2            ! back, down, down-back
    mov     r1,r0
    and     r2,r0
    cmp/eq  r2,r0
    bt      orig                ! both kicks: Yoga Float
    mov.w   =0x300,r2
    mov     r1,r0
    and     r2,r0
    cmp/eq  r2,r0
    bt      orig                ! both punches
    tst     r0,r0
    bt      kick
    mov.w   =0x374,r0           ! a punch: Yoga Flame (com_w1) first
    bsr     hcb
    add     r14,r0
    tst     r0,r0
    bf      orig
    bra     go
    mov     #0,r13              ! medium
kick:
    mov.w   =0x37C,r0           ! a kick: Yoga Blast (com_w2) first
    bsr     hcb
    add     r14,r0
    tst     r0,r0
    bf      orig
    bra     go
    mov     #1,r13              ! low
go:
    mov     r1,r0
    mov.w   =0x120,r2
    tst     r2,r0
    bt      light
    mov     #16,r0
    or      r0,r13              ! HP or HK: heavy
light:
    mov.w   =0x1F9,r0
    mov.b   @(r0,r14),r0
    cmp/eq  #2,r0
    bf      grounded
    mov     r13,r0
    and     #16,r0
    or      #0x22,r0            ! in the air, punch or kick: the air counter; he hangs there
    mov     r0,r13
grounded:
    mov     #0,r0
    mov.b   r0,@(5,r14)         ! routine_1 PL_NORM
    mov.b   r0,@(6,r14)         ! routine_2 0
    mov     r13,r0
    mov.b   r0,@(7,r14)         ! routine_3: the kind, 16 heavy
    mov.w   =0x1E9,r0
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
    .pool
orig:
    mov.w   =0x{HOOKS[1][1]:X},r1
    add     r12,r1              ! pl25_com_ck in his copy
    mov     r14,r4
    lds.l   @r15+,pr
    mov.l   @r15+,r12
    mov.l   @r15+,r13
    jmp     @r1
    mov.l   @r15+,r14
hcb:                            ! r0 = his half circle's command work: r0 1 if it is done
    mov     r0,r2
    mov.b   @(2,r2),r0          ! cnt
    mov     r0,r3
    mov.b   @r2,r0              ! step
    cmp/eq  #2,r0
    bt      hcb_yes             ! the motion done, waiting for the button
    cmp/eq  #1,r0
    bf      hcb_no
    mov     r3,r0
    cmp/eq  #4,r0
    bf      hcb_no              ! not at its last direction
    mov.w   =0x34A,r0
    mov.w   @(r0,r14),r0
    mov.w   =0x3C00,r2
    and     r2,r0
    mov.w   =0x400,r2
    cmp/eq  r2,r0
    bf      hcb_no              ! back now ends it
hcb_yes:
    rts
    mov     #1,r0
hcb_no:
    rts
    mov     #0,r0
    .pool
'''
    return assemble(src, consts=ENGINE)


def anim_durations(g, n):
    d = game_files.read(DAT)
    return [d[a + 2] for a in frames_of(d, g, n)]


def code_sp():
    in_time = sum(anim_durations(SPECIAL, TELE_IN)[IN_FROM:IN_TO])
    reveal_vy = round(in_time * FALL_ACC)       # he still rises this fast while Dhalsim forms
    end_l, end_h = STARTUP + WINDOW[0], STARTUP + WINDOW[1]
    src = f'''
    mov.w   =0x1E9,r0
    mov.b   @(r0,r4),r0
    cmp/eq  #{SP_NO},r0
    bt      mine
    {slot('r4', 'r1')}
    mov.w   =0x{HOOKS[8][1]:X},r2
    add     r2,r1
    jmp     @r1                 ! pl25_sp_atck
    nop
mine:
    mov.l   r14,@-r15
    mov.l   r13,@-r15
    mov.l   r12,@-r15
    mov.l   r11,@-r15
    mov.l   r10,@-r15
    sts.l   pr,@-r15
    mov     r4,r14
    mov.b   @(7,r14),r0
    and     #3,r0
    mov     r0,r12              ! r12 the kind: 0 medium, 1 low, 2 air
    mov.b   @(7,r14),r0
    and     #16,r0
    mov     r0,r11              ! r11 16 heavy, 0 light
    mov.b   @(6,r14),r0
    cmp/eq  #1,r0
    bf      not1
    bra     stance
    nop
not1:
    cmp/eq  #2,r0
    bf      not2
    bra     strike
    nop
not2:
    cmp/eq  #3,r0
    bf      not3
    bra     tele_out
    nop
not3:
    cmp/eq  #4,r0
    bf      not4
    bra     hidden
    nop
not4:
    cmp/eq  #5,r0
    bf      not5
    bra     tele_in
    nop
not5:
    cmp/eq  #6,r0
    bf      init
    bra     recover
    nop

init:                           ! routine_2 0
    mov     #1,r0
    mov.b   r0,@(6,r14)         ! the stance next
    mov.b   @(7,r14),r0
    tst     #0x20,r0
    bt      i_ground
    mov     r14,r1              ! started in the air: air Yoga Fire's drift
    add     #0x5C,r1
    fmov.s  @r1,fr0
    mov     #{DRIFT[0]},r0
    lds     r0,fpul
    float   fpul,fr1
    fdiv    fr1,fr0
    fmov.s  fr0,@r1             ! spd.x / 16
    add     #4,r1
    fmov.s  @r1,fr0
    mov     #{DRIFT[1]},r0
    lds     r0,fpul
    float   fpul,fr1
    fdiv    fr1,fr0
    fmov.s  fr0,@r1             ! spd.y / 8
    add     #8,r1
    fldi0   fr0
    fmov.s  fr0,@r1             ! acc.x 0
    add     #4,r1
    fmov.s  @r1,fr0
    mov     #{DRIFT[2]},r0
    lds     r0,fpul
    float   fpul,fr1
    fdiv    fr1,fr0
    fmov.s  fr0,@r1             ! acc.y / 64
    bra     i_air
    nop
i_ground:
    bsr     still
    nop
    mov.w   =0x41C,r0
    mov.l   @(r0,r14),r1
    mov.l   r1,@(56,r14)        ! on the floor (pos.y = ground_y)
    mov     r12,r0
    cmp/eq  #1,r0
    movt    r1                  ! the low counter crouches
    mov.w   =0x1F9,r0
    mov.b   r1,@(r0,r14)        ! pl_stance
i_air:
    mov     #0,r0
    mov.w   r0,@(28,r14)        ! timer0: frames into the pose
    mov.w   r0,@(30,r14)        ! timer1: the flash's step
    mov.w   =0x20C,r0
    mov.l   @(r0,r14),r13
    bsr     face                ! his opponent
    nop
    mov.l   =CHAR_SET,r1
    mov     r14,r4
    mov     #{SPECIAL},r5
    mov     r12,r6
    jsr     @r1                 ! 21/8, 21/9 or 21/10: the pose
    add     #{STANCE[0]},r6
    bra     done
    nop
    .pool

stance:                         ! routine_2 1
    mov.b   @(7,r14),r0
    tst     #0x80,r0
    bt      st_free             ! not armed last frame
    mov.w   =0x1AE,r0
    mov.w   @(r0,r14),r0
    tst     #0x80,r0
    bf      st_free             ! armed and untouched
    bra     countered           ! push_ck took the flag: caught
    nop
st_free:
    mov.w   @(28,r14),r0
    add     #1,r0
    mov.w   r0,@(28,r14)        ! timer0 ++
    mov     #{POSE},r1
    cmp/ge  r1,r0
    bf      st_go
    bra     stand_end           ! the second is over
    nop
st_go:
    mov     r0,r3
    mov     #0,r10              ! r10 1 armed
    mov     #{STARTUP},r1
    cmp/ge  r1,r3
    bf      st_set              ! not yet
    mov     r11,r0
    tst     r0,r0
    mov     #{end_l},r1
    bt      st_w
    mov     #{end_h},r1
st_w:
    cmp/ge  r1,r3
    bt      st_set              ! past the window
    bsr     filter
    nop
    mov     r0,r10
st_set:
    mov     r10,r2
    shll2   r2
    shll2   r2
    shll2   r2
    shll    r2                  ! r2 0x80 if armed
    mov.w   =0x1AE,r0
    mov.w   @(r0,r14),r1
    mov.w   =0xFF7F,r3
    and     r3,r1
    or      r2,r1
    mov.w   r1,@(r0,r14)        ! dm_attr: ATR_COUNTER while armed
    mov.b   @(7,r14),r0
    mov     r0,r3               ! r3 last frame's bit 7
    and     #0x7F,r0
    or      r2,r0
    mov.b   r0,@(7,r14)         ! routine_3 bit 7: armed this frame
    tst     r10,r10
    bt      st_dull
    mov.w   @(30,r14),r0        ! armed: blink white, 3 frames on, 3 off
    add     #-1,r0
    cmp/pz  r0
    bt      st_step
    mov     #5,r0
st_step:
    mov.w   r0,@(30,r14)
    mov     #3,r1
    cmp/ge  r1,r0               ! steps 5 to 3 white, 2 to 0 his own colours
    bt      st_white
    bsr     colours
    nop
    bra     st_move
    nop
st_white:
    mov     r14,r1
    add     #0x25,r1
    mov.b   @r1,r1
    extu.b  r1,r1               ! pl_color
    mov     r1,r6
    shll2   r6
    add     r1,r6
    add     #{FLASH},r6         ! his get-up glow's white: pl_color * 5 + 4
    mov.l   =EF_COLOR_SET,r1
    mov     r14,r4
    mov     #0,r5
    jsr     @r1
    mov     #1,r7
    bra     st_move
    nop
st_dull:
    mov     r3,r0
    tst     #0x80,r0
    bt      st_move             ! not flashing
    bsr     colours             ! the window just closed
    nop
st_move:
    bsr     drift
    nop
    mov.l   =CHAR_MOVE,r1
    jsr     @r1
    mov     r14,r4
    bra     done
    nop
    .pool

countered:
    bsr     colours
    nop
    mov.b   @(7,r14),r0
    and     #0x33,r0
    mov.b   r0,@(7,r14)         ! not armed
    mov     #2,r0
    mov.b   r0,@(6,r14)         ! the strike next
    mov.w   =0x1C8,r0
    mov.l   @(r0,r14),r13       ! the attacker kept (catch_w)
    tst     r13,r13
    bf      c_face
    mov.w   =0x20C,r0
    mov.l   @(r0,r14),r13       ! none kept: his opponent
c_face:
    bsr     face
    nop
    mov     r11,r0
    tst     r0,r0
    mov     #{REC_LIGHT},r1
    bt      c_rec
    mov     #{REC_HEAVY},r1
c_rec:
    mov.w   =0x1A1,r0
    mov.b   r1,@(r0,r14)        ! atck_no
    mov     #0,r1
    mov.w   =0x1AC,r0
    mov.w   r1,@(r0,r14)        ! HIT_RESET: atck_attr
    mov.w   =0x19E,r0
    mov.b   r1,@(r0,r14)        ! hit_flag
    mov.w   =0x1C4,r0
    mov.l   r1,@(r0,r14)        ! unk_1c4
    mov     #0,r0
    mov.w   r0,@(28,r14)        ! timer0: frames after the hit
    bsr     guard
    nop
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{SPECIAL},r5
    mov     r12,r6
    add     #{STANCE[0]},r6
    jsr     @r1                 ! the strike: its frame 1 on
    mov     #1,r7
    bra     done
    nop
    .pool

strike:                         ! routine_2 2
    bsr     guard
    nop
    mov     r11,r0
    tst     r0,r0
    bt      s_move              ! light: the strike to its end
    mov.w   =0x19E,r0
    mov.b   @(r0,r14),r0
    tst     #0x80,r0
    bt      s_move              ! no hit yet
    tst     #1,r0
    bf      s_move              ! guarded
    mov.w   @(28,r14),r0
    add     #1,r0
    mov.w   r0,@(28,r14)
    cmp/eq  #{HIT_AFTER},r0
    bf      s_move
    mov     #3,r0
    mov.b   r0,@(6,r14)         ! the vanish next
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{SPECIAL},r5
    mov     #{TELE_OUT},r6
    jsr     @r1                 ! the teleport's vanish
    mov     #{OUT_FROM},r7
    bra     done
    nop
s_move:
    bsr     drift
    nop
    mov.l   =CHAR_MOVE,r1
    jsr     @r1
    mov     r14,r4
    exts.b  r0,r0
    cmp/pz  r0
    bt      s_done
    bra     stand_end
    nop
s_done:
    bra     done
    nop
    .pool

tele_out:                       ! routine_2 3
    bsr     guard
    nop
    mov.l   =CHAR_MOVE,r1
    jsr     @r1
    mov     r14,r4
    exts.b  r0,r0
    cmp/pz  r0
    bt      o_done
    mov     #0,r1
    mov.w   =0x12C,r0
    mov.b   r1,@(r0,r14)        ! disp_flag 0: gone
    mov     #-1,r1
    mov.w   =0x149,r0
    mov.b   r1,@(r0,r14)        ! cg_shadow: none
    mov     #{MAX_HIDE},r0
    mov.w   r0,@(28,r14)
    mov     #4,r0
    mov.b   r0,@(6,r14)         ! hidden next
o_done:
    bra     done
    nop
    .pool

hidden:                         ! routine_2 4: until he is near his peak
    bsr     guard
    nop
    mov     #1,r1
    mov.w   =0x1F5,r0
    mov.b   r1,@(r0,r14)        ! push_ng_timer
    mov     #-1,r1
    mov.w   =0x149,r0
    mov.b   r1,@(r0,r14)        ! cg_shadow: none
    mov.w   =0x1B0,r0
    mov.l   @(r0,r14),r13       ! em_w: the one the strike hit
    mov.w   @(28,r14),r0
    add     #-1,r0
    mov.w   r0,@(28,r14)
    cmp/pl  r0
    bf      h_show              ! hidden long enough
    mov.w   =0x1F9,r0
    mov.b   @(r0,r13),r0
    cmp/eq  #2,r0
    bf      h_show              ! he is down already
    mov     r13,r1
    add     #0x60,r1
    fmov.s  @r1,fr0             ! his rise
    mov     #{reveal_vy},r0
    lds     r0,fpul
    float   fpul,fr1
    fcmp/gt fr1,fr0
    bf      h_show              ! slow enough: he peaks as Dhalsim forms
    bra     done
    nop
h_show:
    mov     r13,r1
    add     #0x34,r1
    fmov.s  @r1,fr0             ! his x
    mov     r14,r2
    add     #0x34,r2
    fmov.s  @r2,fr1             ! Dhalsim's x
    mov     #{SHORT},r0
    lds     r0,fpul
    float   fpul,fr3
    fmov    fr0,fr4
    fsub    fr1,fr4
    fldi0   fr5
    fcmp/gt fr5,fr4             ! he is to the right
    bt/s    h_short
    fneg    fr3
    fneg    fr3
h_short:
    fadd    fr3,fr0
    fmov.s  fr0,@r2             ! beside him, on Dhalsim's side
    mov     r13,r1
    add     #0x38,r1
    fmov.s  @r1,fr0             ! his height
    mov     #{ABOVE},r0
    lds     r0,fpul
    float   fpul,fr1
    fadd    fr1,fr0
    mov.w   =0x41C,r0
    add     r14,r0
    fmov.s  @r0,fr1             ! ground_y
    fcmp/gt fr0,fr1
    bf      h_y
    fmov    fr1,fr0             ! not under the floor
h_y:
    mov     r14,r2
    add     #0x38,r2
    fmov.s  fr0,@r2             ! pos.y
    bsr     still
    nop
    mov.l   =PL_AIR_SET,r1
    jsr     @r1                 ! in the air, his air attacks ready
    mov     r14,r4
    mov     #1,r1
    mov.w   =0x12C,r0
    mov.b   r1,@(r0,r14)        ! disp_flag 1: back
    bsr     face
    nop
    mov     #{in_time},r0
    mov.w   r0,@(28,r14)
    mov     #5,r0
    mov.b   r0,@(6,r14)         ! the reappearance next
    mov.l   =CHAR_SET2,r1
    mov     r14,r4
    mov     #{SPECIAL},r5
    mov     #{TELE_IN},r6
    jsr     @r1
    mov     #{IN_FROM},r7
    bra     done
    nop
    .pool

tele_in:                        ! routine_2 5
    bsr     guard
    nop
    mov.l   =CHAR_MOVE,r1
    jsr     @r1
    mov     r14,r4
    mov.w   @(28,r14),r0
    add     #-1,r0
    mov.w   r0,@(28,r14)
    cmp/pl  r0
    bt      done                ! until his sitting pose

stand_end:
    mov.w   =0x1AE,r0
    mov.w   @(r0,r14),r1
    mov.w   =0xFF7F,r2
    and     r2,r1
    mov.w   r1,@(r0,r14)        ! no ATR_COUNTER
    bsr     colours
    nop
    mov     #1,r1
    mov.w   =0x12C,r0
    mov.b   r1,@(r0,r14)        ! drawn
    bsr     still
    nop
    mov.b   @(6,r14),r0
    cmp/eq  #5,r0
    movt    r1                  ! after the teleport
    shll2   r1
    shll2   r1
    shll2   r1                  ! 0x40
    mov.b   @(7,r14),r0
    and     #0x33,r0
    or      r1,r0
    mov.b   r0,@(7,r14)         ! routine_3 0x40: after the teleport
    mov.b   @(6,r14),r0
    cmp/eq  #1,r0
    bt      e_whiff             ! the pose ran out: the whiff's recovery
    bra     r_end               ! it caught: free at once
    nop
e_whiff:
    mov.b   @(7,r14),r0
    mov     #{RECOVER[0]},r1
    tst     #0x20,r0
    bt      e_ground
    mov     #{RECOVER[2]},r1    ! started in the air
    tst     #16,r0
    bt      e_set
    mov     #{RECOVER[3]},r1
    bra     e_set
    nop
e_ground:
    tst     #16,r0
    bt      e_set
    mov     #{RECOVER[1]},r1
e_set:
    mov     r1,r0
    mov.w   r0,@(28,r14)        ! timer0: the recovery's frames
    mov     #6,r0
    mov.b   r0,@(6,r14)         ! the recovery next
    bra     done
    nop

recover:                        ! routine_2 6: hittable, no control; falling in the air
    mov.w   @(28,r14),r0
    add     #-1,r0
    mov.w   r0,@(28,r14)
    cmp/pl  r0
    bf      r_end
    mov     r14,r1
    add     #0x38,r1
    fmov.s  @r1,fr0             ! pos.y
    mov.w   =0x41C,r0
    fmov.s  @(r0,r14),fr3       ! ground_y
    fcmp/gt fr3,fr0
    bf      r_done              ! on the floor
    mov     r14,r2
    add     #0x60,r2
    fmov.s  @r2,fr1             ! spd.y
    fadd    fr1,fr0
    mov     #{FALL_G[0]},r0
    lds     r0,fpul
    float   fpul,fr2
    mov     #{FALL_G[1]},r0
    lds     r0,fpul
    float   fpul,fr4
    fdiv    fr4,fr2
    fadd    fr2,fr1
    fmov.s  fr1,@r2             ! spd.y += his fall
    fcmp/gt fr3,fr0
    bt      r_y
    fmov    fr3,fr0             ! landed: on the floor, still
    fldi0   fr1
    fmov.s  fr1,@r2
    mov     #0,r2
    mov.w   =0x1F9,r0
    mov.b   r2,@(r0,r14)        ! pl_stance: standing
r_y:
    fmov.s  fr0,@r1
r_done:
    bra     done
    nop
r_end:
    mov     r14,r1
    add     #0x38,r1
    fmov.s  @r1,fr0             ! pos.y
    mov.w   =0x41C,r0
    add     r14,r0
    fmov.s  @r0,fr1             ! ground_y
    fcmp/gt fr1,fr0
    bf      e_stand
    mov.l   =PL_AIR_SET,r1
    jsr     @r1
    mov     r14,r4
    mov.b   @(7,r14),r0
    tst     #0x40,r0
    bt      e_jump              ! not after the teleport
    mov.w   =0x201,r0
    mov.b   @(r0,r14),r0        ! his flying flag: set while in Yoga Flight
    tst     r0,r0
    bf      e_jump              ! flying: back to his flight, not as from a super jump
    mov     #1,r1
    mov.w   =0x1FC,r0
    mov.b   r1,@(r0,r14)        ! sjump_flag: falling from the teleport as from a super jump
e_jump:
    mov.l   =JUMP_RET,r1
    jsr     @r1                 ! in the air: falling, free to attack (pl_sjump_ret after the teleport)
    mov     r14,r4
    bra     done
    nop
e_stand:
    mov.l   =STAND_RET,r1
    jsr     @r1
    mov     r14,r4
done:
    lds.l   @r15+,pr
    mov.l   @r15+,r10
    mov.l   @r15+,r11
    mov.l   @r15+,r12
    mov.l   @r15+,r13
    rts
    mov.l   @r15+,r14
    .pool

drift:                          ! started in the air: air Yoga Fire's drift, not under the floor
    mov.b   @(7,r14),r0
    tst     #0x20,r0
    bt      d_out
    mov     r14,r1
    add     #0x34,r1            ! pos.x
    mov     r14,r2
    add     #0x5C,r2            ! spd.x
    fmov.s  @r1,fr0
    fmov.s  @r2,fr1
    fadd    fr1,fr0
    fmov.s  fr0,@r1
    add     #4,r1               ! pos.y
    add     #4,r2               ! spd.y
    fmov.s  @r1,fr0
    fmov.s  @r2,fr1
    fadd    fr1,fr0
    add     #12,r2              ! acc.y
    fmov.s  @r2,fr2
    fadd    fr2,fr1
    add     #-12,r2
    fmov.s  fr1,@r2             ! spd.y += acc.y
    mov.w   =0x41C,r0
    fmov.s  @(r0,r14),fr3       ! ground_y
    fcmp/gt fr3,fr0
    bt      d_y
    fmov    fr3,fr0
d_y:
    fmov.s  fr0,@r1
d_out:
    rts
    nop

still:                          ! no speed
    mov     r14,r2
    add     #0x5C,r2
    mov     #0,r1
    mov.l   r1,@r2
    mov.l   r1,@(4,r2)
    mov.l   r1,@(12,r2)
    rts
    mov.l   r1,@(16,r2)

colours:                        ! his own colours back
    mov.l   =PL_COLOR_SET,r1
    mov     r14,r4
    jmp     @r1
    mov     #0,r5

guard:                          ! nothing can hit or throw him, and the wider screen of a teleport
    mov     #2,r1
    mov.w   =0x1ED,r0
    mov.b   r1,@(r0,r14)        ! catch_ng_timer
    mov     #3,r1
    mov.w   =0x324,r0
    rts
    mov.b   r1,@(r0,r14)        ! wall_wide_timer

face:                           ! face r13
    mov     r13,r1
    add     #0x34,r1
    fmov.s  @r1,fr0
    mov     r14,r1
    add     #0x34,r1
    fmov.s  @r1,fr1
    fcmp/gt fr0,fr1             ! Dhalsim to his right
    movt    r2
    mov     #1,r0
    xor     r0,r2               ! pl_dir 1 faces right
    mov.w   =0x1D2,r0
    mov.b   r2,@(r0,r14)
    mov.w   =0x130,r0
    rts
    mov.w   r2,@(r0,r14)        ! disp_dir
    .pool

filter:                         ! r0 1 unless an opponent's attack under way is one it doesn't counter
    mov.l   =PL_WORK,r5
    mov     #6,r6
    mov     #1,r10
    mov.b   @(2,r14),r0
    mov     r0,r7               ! his side
f_loop:
    mov.b   @r5,r0
    tst     r0,r0
    bt      f_next              ! not in the fight
    mov.b   @(2,r5),r0
    cmp/eq  r7,r0
    bt      f_next              ! his own side
    mov.w   =0x14A,r0
    mov.b   @(r0,r5),r0
    tst     #0xE0,r0
    bt      f_next              ! no attack under way
    mov.w   =0x174,r0
    mov.l   @(r0,r5),r1         ! hit_data_tbl
    mov.w   =0x1A1,r0
    mov.b   @(r0,r5),r0
    and     #0x7F,r0
    shll2   r0
    mov     r0,r2
    shll2   r2
    shll    r2
    sub     r0,r2               ! 28 * atck_no
    add     r2,r1
    mov.b   @(2,r1),r0          ! atck_kind
    tst     #0x20,r0
    bf      f_bad               ! a hyper combo
    and     #15,r0
    mov     r0,r3               ! how it must be guarded
    mov.b   @(7,r14),r0
    tst     #0x20,r0
    bf      f_good              ! Dhalsim in the air: anything
    mov.w   =0x1F9,r0
    mov.b   @(r0,r5),r0
    cmp/eq  #2,r0
    movt    r1                  ! r1 1 in the air
    mov     r3,r0
    cmp/eq  #4,r0
    movt    r2                  ! r2 1 a low
    mov     r12,r0
    cmp/eq  #1,r0
    bf      f_mid
    tst     r1,r1
    bf      f_bad               ! the low counter: from the ground
    tst     r2,r2
    bt      f_bad               ! lows only
    bra     f_good
    nop
f_mid:
    tst     r2,r2
    bf      f_bad               ! the medium counter: anything but a low
f_good:
    mov.w   =0x1C8,r0
    bra     f_next
    mov.l   r5,@(r0,r14)        ! catch_w: the attacker it faces
f_bad:
    mov     #0,r10
f_next:
    mov.w   =0x5A4,r0
    dt      r6
    bf/s    f_loop
    add     r0,r5
    rts
    mov     r10,r0
    .pool
'''
    return assemble(src, consts=ENGINE)


def dat_lines():
    d = game_files.read(DAT)
    sec = struct.unpack_from('<16I', d, 0)
    s6, s7, s8 = sec[6], sec[7], sec[8]
    L = [f'file /{DAT}    # Dhalsim']

    def box(n):
        return list(struct.unpack_from('<8H', d, s6 + 16 * n))

    for k, (fb, body, zone) in STANCE_BOX.items():
        o = s6 + 16 * fb
        new = box(body)
        new[1] = 0x8000 | zone
        L.append(caves.edit_line(f'{o:08X}', d[o:o + 16], struct.pack('<8H', *new).hex(' '),
                                 f'frame boxes {fb}: {body}\'s body boxes, counter box {zone} '
                                 f'(the {("medium", "low", "air")[k]} counter\'s zone)'))
        o = s6 + 16 * STRIKE_BOX[k]
        new = box(body)
        new[0] = STRIKE_HB[k]
        L.append(caves.edit_line(f'{o:08X}', d[o:o + 16], struct.pack('<8H', *new).hex(' '),
                                 f'frame boxes {STRIKE_BOX[k]} (unused): {body}\'s body boxes, '
                                 f'attack box {STRIKE_HB[k]} (the {("medium", "low", "air")[k]} '
                                 f'counter\'s strike)'))
    for n, b in HIT_BOXES.items():
        o = s7 + 8 * n
        assert d[o:o + 8] == bytes(8), n
        L.append(caves.edit_line(f'{o:08X}', d[o:o + 8], struct.pack('<4h', *b).hex(' '),
                                 f'hit box {n} (empty): ' + ("the air counter's zone" if n == 161 else "a strike's reach")))
    for k, n in STANCE.items():
        fr = frames_of(d, SPECIAL, n)
        fb, body, _ = STANCE_BOX[k]
        for i, new in [(0, fb)] + [(i, STRIKE_BOX[k]) for i in STRIKE_FRAMES]:
            o = fr[i] + 0x12
            assert struct.unpack_from('<H', d, o)[0] == body, (n, i)
            L.append(caves.edit_line(f'{o:08X}', d[o:o + 2], struct.pack('<H', new).hex(' '),
                                     f'{SPECIAL}/{n} frame {i}: frame boxes {new}'))
    for n, (name, base, change) in ((REC_LIGHT, LIGHT_FROM), (REC_HEAVY, HEAVY_FROM)):
        o = s8 + 28 * n
        assert d[o:o + 28] == bytes(28), n
        src = game_files.read(name)
        so = struct.unpack_from('<16I', src, 0)[8] + 28 * base
        new = bytearray(src[so:so + 28])
        for k, v in change.items():
            new[k] = v
        L.append(caves.edit_line(f'{o:08X}', d[o:o + 28], bytes(new).hex(' '),
                                 f'hit record {n:#04x}, from {name[:4]} {base:#04x}'))
    return L


HEADER = '''# Dhalsim's counters (Marvelous Mayhem). Generated by tools/dhalsim_counter.py; edit that, not this file.
#
# Back, down, down-back + punch is the medium counter (anything but a low), + kick the low
# counter (on the ground), + any button in the air the air counter: his unused counter
# poses, held a second, blinking white while they can catch. An attack of its kind that
# touches him is caught and answered. Light buttons: catches all second, the strike knocks
# down. Heavy buttons: a short window, the strike pops the attacker up helpless and Dhalsim
# teleports up beside him, falling free as from a super jump.
# See tools/dhalsim_counter.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        L.append(f'file /{name}    # Dhalsim, code copy {"ABCDEF"[k]}')
        for i, (piece, off) in HOOKS.items():
            o = TBL + 4 * i
            assert struct.unpack_from('<I', d, o)[0] == base + off, (name, i)
            L.append(caves.edit_line(f'{o:08X}', d[o:o + 4], f'{{dhalsim_counter.{piece}}}',
                                     f'pl25_tbl[{i}] -> dhalsim_counter.{piece}, then his own'))
    L += dat_lines()
    pieces = [('com', code_com(), 'the counters\' commands, then pl25_com_ck'),
              ('sp', code_sp(), 'the counters, or pl25_sp_atck')]
    L += ['', '# The code: pieces the build places in free space in 1ST_READ.BIN (tools/caves.py).',
          'file /1ST_READ.BIN']
    size = 0
    for name, (c, rc), note in pieces:
        L += caves.piece_lines(f'dhalsim_counter.{name}', c, rc, note=note)
        size += len(c)
    L += caves.piece_lines('dhalsim_counter.cmd', struct.pack(f'<{len(REC_CMD)}H', *REC_CMD),
                           note='back, down, down-back + a button, on the ground or in the air')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({size} bytes of code)')


if __name__ == '__main__':
    main()
