"""Silver Samurai's teleport (Marvelous Mayhem): writes patches/samurai_teleport.patch.

  python tools/samurai_teleport.py [OUT]       (OUT defaults to the patch above)

A new special move for Silver Samurai, only while his lightning element is on
(after Toki-Rai: elem 1): forward, down, down-forward + either kick, on the ground
or once a jump in the air (any number of times in a super jump). He dissolves upwards (animation
ANIM_OUT), is gone for WAIT frames (he can't be hit or thrown then), and forms
again where he comes back (ANIM_IN, the same frames backwards). These are the two
animations of the after-images of his Bushin, a hyper combo the game never lets
him do, so they are seen nowhere else. No fading (an earlier version faded him
with alpha +0x108, which nothing puts back when the move is cancelled). Where, as
Spiral's teleport (s_pl31.c tele_wait): the buttons held when he comes back, from the opponent:
  nothing  over the opponent's head
  LP  above, to the left        HP  above, to the right
  LK  on the ground, left       HK  on the ground, right
(the last of LP, HP, LK, HK held wins, as hers), facing the opponent. Both
animations play at SPEED times their own rate, so the whole move is quicker
than Spiral's. After it he stands, or falls if he is in the air: straight
down, or drifting DRIFT dots a frame left or right with the stick held that way
(on screen, not by facing: pl_new_lvbt +0x340 as read, 0x0800 left, 0x0400 right,
into spd.x +0x5C) as he starts to fall. It can be cancelled like any
special (with Universal Cancel, say: its stand and fall make him shown again);
its frames are not attack frames, so not into a hyper combo.

How it works (names are the NAOMI decompilation's; the new code is pieces the
build places in free space in 1ST_READ.BIN, tools/caves.py):

 - His code is S_PL2FA.BIN to S_PL2FF.BIN, one copy for each of the six player
   slots, loaded 0x8000 apart from 0x8CE30000 (the copies differ only in the
   addresses inside them). Its routine table (pl_tbl, file 0x35E0) holds
   pl2f_com_ck (+0x1C in the copy) at file 0x35E4 and pl2f_sp_atck (+0x11A2) at
   0x3600. In all six both point at the pieces instead; the pieces go on to the
   slot's own routine, found from the character's pl_tbl (+0x428) rounded down
   to its 0x8000 slot.
 - `samurai_teleport.com` (each frame, before his own command checks): the
   game's command reader com_nml_ck (0x8C054E58) on the record REC with the
   command work com_w11 (+0x3C4, which his code never uses). When it is done
   (and he isn't flying, his element (tlocal +0x2A4, elem +0x1C: +0x2C0) is
   lightning (1), and in a normal jump he hasn't done an air special yet:
   jump_com_cnt +0x1D4), com_sw_set (0x8C055C3A) takes the button and the special
   is set up as his are (routine_1 to 3 = 0, pl_sp_type +0x1E9 = OURS,
   act_st_set(N_SPECIAL)).
 - `samurai_teleport.sp` (his special routine): pl_sp_type OURS runs the
   teleport by routine_2 (+6), as Bison's sp_warp does; any other goes on to
   pl2f_sp_atck. 0: face the opponent (pl_dir_set), stop, the special's start
   effect on the ground (pl_sp_ef_set), 2 of meter (pl_gauge_add, as Bison),
   animation ANIM_OUT, no sound. 1: to the animation's end. 2: hidden
   (disp_flag +0x12C = 0), not pushed (+0x1F5) and not
   hittable or throwable (catch_ng_timer +0x1ED = 2: the frame routine counts it
   down, then clears dm_flag while it is set). Then the place: the buttons held
   (pl_new_lvbt +0x340; none for the computer, cpu_flag +0x525) pick one of
   Spiral's, added to the opponent's (target_w +0x20C) position; above the floor
   (ground_y +0x41C) he is in the air with a fresh jump, else standing on it.
   pl_dir_set faces him to the opponent. Animation ANIM_IN, his voice (VOICE).
   3: when the animation ends, standing (pl_stand_ret) or falling (pl_jump_ret,
   which keeps spd.x: the drift). In 1 and 3 pl_char_move runs SPEED times a frame.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches' / 'samurai_teleport.patch'

CODE_FILES = [f'S_PL2F{s}.BIN' for s in 'ABCDEF']   # his code, one copy per slot
SLOT0 = 0x0CE30000
SLOT = 0x8000
TBL_COM = 0x35E4               # file offsets of pl_tbl[1] and pl_tbl[8]
TBL_SP = 0x3600
COM_CK = 0x1C                  # pl2f_com_ck, from the slot's start
SP_ATCK = 0x11A2               # pl2f_sp_atck

OURS = 0x20                    # pl_sp_type of the teleport (his own are 0-16)
WAIT = 8                       # frames gone, between the two animations (Spiral's: 16)
SPEED = 3                      # animation frames a game frame: 14 + 9 + 20 = 43 frames in all (Spiral's 24 + 17 + 24)
DRIFT = 3.0                    # dots a frame sideways, left or right held as he starts to fall
# Bushin's after-images (shl2f_03, a hyper whose command is never checked) play these:
ANIM_OUT = (20, 3)             # he dissolves upwards: 7 frames of 6
ANIM_IN = (20, 4)              # the same frames backwards, then 5 settling (12 of 5)
VOICE = 21                     # his shout as he forms again (Bushin's second call; also his
                               # element change and taunt). Bushin's first, 30, is a shrill
                               # falling whine, so the vanish has no sound

COM_NML_CK = 0x8C054E58
COM_SW_SET = 0x8C055C3A
ACT_ST_SET = 0x8C0530D8
PL_DIR_SET = 0x8C05218A
PL_SP_EF_SET = 0x8C05115A
PL_GAUGE_ADD = 0x8C056DE4
PL_CHAR_SET = 0x8C034E8C
PL_CHAR_MOVE = 0x8C034DEE
PL_VOICE_REQ = 0x8C042008
PL_STAND_RET = 0x8C051648
PL_JUMP_RET = 0x8C05176E

N_SPECIAL = 21
KEY_FORWARD, KEY_DOWN, KEY_KICK = 0x0800, 0x1000, 0x0060
REC = [3, 0, OURS, 0, KEY_FORWARD, KEY_DOWN, KEY_DOWN | KEY_FORWARD, KEY_KICK]   # forward, down, down-forward + kick
ELEM = 0x2A4 + 0x1C            # PL2F_LOCAL_W elem, in tlocal
ELEM_LIGHTNING = 1

DOT_X, DOT_Y = 1.6666666, 2.142857
# Spiral's (s_pl31.c tele_wait tele_pos_tbl, dots from the opponent): nothing, LP, HP, LK, HK
PLACES = [(x * DOT_X, y * DOT_Y) for x, y in ((0, 128), (-128, 192), (128, 192), (-256, 0), (256, 0))]


def mova(a, l):
    a.f(lambda pc, L: 0xC700 | (L[l] - ((pc & ~3) + 4)) // 4)


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | ((L[l] - pc - 4) // 2) & 0xFFF)


def slot_routine(a, off_label):
    """r1 = this character's routine: its code copy, S_PL_ADRS (0x0CE30000) + work_no
    (+0x1A4) * 0x8000 (pl_work_init's tbl_set_jmp), + the word at off_label (r14 = char).
    (+0x428 pl_tbl points at pl_tbl_buff, the copy of the routine table, not into the code.)"""
    a.movw(0, 'K1A4')          # mov.w 0x1A4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    work_no
    a.w(0x611C)                # extu.b r1,r1
    a.w(0x4128)                # shll16 r1
    a.w(0x4101)                # shlr r1               work_no * 0x8000
    a.movl(2, 'S_PL_ADRS')     # mov.l 0x0CE30000,r2
    a.w(0x312C)                # add r2,r1             its code copy
    a.movw(2, off_label)       # mov.w OFF,r2
    a.w(0x312C)                # add r2,r1


def code_com():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.movw(0, 'K201')          # mov.w 0x201,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    fly_flag
    a.w(0x2008)                # tst r0,r0
    a.bf('orig')
    a.movl(1, 'COM_NML_CK')    # mov.l com_nml_ck,r1
    a.w(0x64E3)                # mov r14,r4
    mova(a, 'REC')             # mova REC,r0
    a.w(0x6503)                # mov r0,r5
    a.movw(6, 'K3C4')          # mov.w 0x3C4,r6
    a.w(0x410B)                # jsr @r1               com_nml_ck(char, REC, &com_w11)
    a.w(0x36EC)                #  add r14,r6
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')               # not done
    a.movw(0, 'K2C0')          # mov.w ELEM,r0
    a.w(0x00EE)                # mov.l @(r0,r14),r0    elem
    a.w(0x8800 | ELEM_LIGHTNING)   # cmp/eq #1,r0
    a.bf('orig')               # only with the lightning element
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    pl_stance
    a.w(0x8802)                # cmp/eq #2,r0          in the air?
    a.bf('go')
    a.movw(0, 'K1FC')          # mov.w 0x1FC,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    sjump_flag
    a.w(0x2008)                # tst r0,r0
    a.bf('go')                 # a super jump: any number
    a.movw(0, 'K1D4')          # mov.w 0x1D4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    jump_com_cnt
    a.w(0x2118)                # tst r1,r1
    a.bf('orig')               # one air special a jump
    a.w(0x7101)                # add #1,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)
    a.label('go')
    a.movl(1, 'COM_SW_SET')    # mov.l com_sw_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(5, 'K3C4')          # mov.w 0x3C4,r5
    a.w(0x410B)                # jsr @r1               the button: atck_level, atck_pk
    a.w(0x35EC)                #  add r14,r5
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1 = PL_NORM
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    a.movw(0, 'K1E9')          # mov.w 0x1E9,r0
    a.w(0xE100 | OURS)         # mov #OURS,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_sp_type
    a.movl(1, 'ACT_ST_SET')    # mov.l act_st_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.w(0x410B)                # jsr @r1
    a.w(0xE500 | N_SPECIAL)    #  mov #21,r5
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('orig')            # on to his own command checks
    slot_routine(a, 'KCOM')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)                #  nop
    for k in ('K201', 'K3C4', 'K1F9', 'K1FC', 'K1D4', 'K1E9', 'K1A4'):
        a.word(k, int(k[1:], 16))
    a.word('KCOM', COM_CK)
    a.word('K2C0', ELEM)
    a.long('S_PL_ADRS', SLOT0)
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('COM_SW_SET', COM_SW_SET)
    a.long('ACT_ST_SET', ACT_ST_SET)
    a.items.append(('align',))
    a.label('REC')
    for v in REC:
        a.w(v)
    return a.build(), a.relocs


def call(a, fn, *args):
    """mov.l fn,r1; r4 = char; r5, r6 = args (small numbers); jsr @r1."""
    a.movl(1, fn)
    a.w(0x64E3)                # mov r14,r4
    regs = [0xE500, 0xE600]
    for k, v in enumerate(args[:-1]):
        a.w(regs[k] | v & 0xFF)
    a.w(0x410B)                # jsr @r1
    a.w(regs[len(args) - 1] | args[-1] & 0xFF if args else 0x0009)


def zero_speed(a):
    a.w(0xE100)                # mov #0,r1             0.0f
    for off in (0x5C, 0x60, 0x68, 0x6C):   # spd.x, spd.y, acc.x, acc.y
        a.w(0xE000 | off)      # mov #off,r0
        a.w(0x0E16)            # mov.l r1,@(r0,r14)


def step_anim(a, done, more):
    """The animation SPEED frames on (pl_char_move each time); at its end on to `done`,
    else to `more`."""
    for k in range(SPEED):
        call(a, 'PL_CHAR_MOVE')
        a.w(0x600E)            # exts.b r0,r0
        a.w(0x4011)            # cmp/pz r0
        a.bf(done)             # past its last frame
    bra(a, more)
    a.w(0x0009)                #  nop


def code_sp():
    a = Asm(0x8C000000)
    a.movw(0, 'K1E9')          # mov.w 0x1E9,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0     pl_sp_type
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | OURS)         # cmp/eq #OURS,r0
    a.bt('ours')
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x6E43)                # mov r4,r14
    slot_routine(a, 'KSP')     # his own specials
    a.w(0x412B)                # jmp @r1
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('K1E9', 0x1E9)      # here, near the code that reads them (nothing runs on past the jmp)
    a.word('KSP', SP_ATCK)
    a.word('K1A4', 0x1A4)
    a.label('ours')
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.w(0x84E6)                # mov.b @(6,r14),r0     routine_2
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('s0')
    a.w(0x8801)                # cmp/eq #1,r0
    a.bt('s1')
    a.w(0x8802)                # cmp/eq #2,r0
    a.bf('s3_far')
    bra(a, 's2')
    a.w(0x0009)                #  nop
    a.label('s3_far')
    bra(a, 's3')
    a.w(0x0009)                #  nop

    a.label('s0')              # start: face, stop, effect, meter, the first pose
    a.w(0xE001)                # mov #1,r0
    a.w(0x80E6)                # mov.b r0,@(6,r14)
    call(a, 'PL_DIR_SET')
    zero_speed(a)
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    pl_stance
    a.w(0x8802)                # cmp/eq #2,r0
    a.bt('s0_air')
    call(a, 'PL_SP_EF_SET')
    a.label('s0_air')
    call(a, 'PL_GAUGE_ADD', 2)
    call(a, 'PL_CHAR_SET', *ANIM_OUT)
    bra(a, 'ret')
    a.w(0x0009)                #  nop

    a.label('s1')              # vanishing, to the animation's end
    step_anim(a, 'vanished', 'ret')
    a.label('vanished')
    a.w(0xE002)                # mov #2,r0
    a.w(0x80E6)                # mov.b r0,@(6,r14)     gone
    a.w(0xE000 | WAIT)         # mov #WAIT,r0
    a.w(0x81EE)                # mov.w r0,@(0x1C,r14)
    a.w(0xE100)                # mov #0,r1
    a.movw(0, 'K12C')          # mov.w 0x12C,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    disp_flag = 0
    a.label('ret')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14

    a.label('s2')              # gone: hidden, not pushed, not hittable
    a.w(0xE100)                # mov #0,r1
    a.movw(0, 'K12C')          # mov.w 0x12C,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    disp_flag = 0
    a.w(0xE101)                # mov #1,r1
    a.movw(0, 'K1F5')          # mov.w 0x1F5,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    push_ng_timer = 1
    a.w(0xE102)                # mov #2,r1
    a.movw(0, 'K1ED')          # mov.w 0x1ED,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    catch_ng_timer = 2
    a.w(0x85EE)                # mov.w @(0x1C,r14),r0
    a.w(0x70FF)                # add #-1,r0
    a.w(0x81EE)                # mov.w r0,@(0x1C,r14)
    a.w(0x4011)                # cmp/pz r0
    a.bt('ret')
    a.w(0xE003)                # mov #3,r0
    a.w(0x80E6)                # mov.b r0,@(6,r14)     back
    a.w(0xE101)                # mov #1,r1
    a.movw(0, 'K12C')          # mov.w 0x12C,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    disp_flag = 1
    a.w(0xE300)                # mov #0,r3             the place: over the head
    a.movw(0, 'K525')          # mov.w 0x525,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    cpu_flag
    a.w(0x2008)                # tst r0,r0
    a.bf('pick')               # the computer: over the head
    a.movw(0, 'K340')          # mov.w 0x340,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    pl_new_lvbt: held
    a.w(0x6013)                # mov r1,r0
    a.w(0x4019)                # shlr8 r0
    a.w(0xC802)                # tst #2,r0             LP (0x0200)
    a.bt('no_lp')
    a.w(0xE301)                # mov #1,r3
    a.label('no_lp')
    a.w(0xC801)                # tst #1,r0             HP (0x0100)
    a.bt('no_hp')
    a.w(0xE302)                # mov #2,r3
    a.label('no_hp')
    a.w(0x6013)                # mov r1,r0
    a.w(0xC840)                # tst #0x40,r0          LK
    a.bt('no_lk')
    a.w(0xE303)                # mov #3,r3
    a.label('no_lk')
    a.w(0xC820)                # tst #0x20,r0          HK
    a.bt('pick')
    a.w(0xE304)                # mov #4,r3
    a.label('pick')
    a.w(0x4308)                # shll2 r3
    a.w(0x4300)                # shll r3               x8
    mova(a, 'PLACES')
    a.w(0x303C)                # add r3,r0
    a.w(0xF409)                # fmov.s @r0+,fr4       x
    a.w(0xF508)                # fmov.s @r0,fr5        y
    a.movw(0, 'K20C')          # mov.w 0x20C,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    target_w
    a.w(0xE034)                # mov #0x34,r0
    a.w(0xF616)                # fmov.s @(r0,r1),fr6   its x
    a.w(0xF460)                # fadd fr6,fr4
    a.w(0xFE47)                # fmov.s fr4,@(r0,r14)  pos.x
    a.w(0xE038)                # mov #0x38,r0
    a.w(0xF616)                # fmov.s @(r0,r1),fr6   its y
    a.w(0xF560)                # fadd fr6,fr5
    a.w(0xFE57)                # fmov.s fr5,@(r0,r14)  pos.y
    a.movw(0, 'K41C')          # mov.w 0x41C,r0
    a.w(0xF6E6)                # fmov.s @(r0,r14),fr6  ground_y
    a.w(0xF565)                # fcmp/gt fr6,fr5       above the floor?
    a.bf('ground')
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0xE102)                # mov #2,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_stance = STANCE_AIR
    a.movw(0, 'K1D4')          # mov.w 0x1D4,r0
    a.w(0xE100)                # mov #0,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    jump_com_cnt = 0
    a.w(0x7001)                # add #1,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    jump_dash_cnt = 0
    a.w(0x7001)                # add #1,r0
    a.w(0xE211)                # mov #0x11,r2
    a.w(0x0E24)                # mov.b r2,@(r0,r14)    jump_atk_cnt = JATK_ONE
    a.w(0x7003)                # add #3,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    air_jump_cnt = 0
    bra(a, 'placed')
    a.w(0x0009)                #  nop
    a.label('ground')
    a.w(0xE038)                # mov #0x38,r0
    a.w(0xFE67)                # fmov.s fr6,@(r0,r14)  pos.y = ground_y
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0xE100)                # mov #0,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_stance = STANCE_STAND
    a.label('placed')
    call(a, 'PL_DIR_SET')      # face the opponent
    call(a, 'PL_CHAR_SET', *ANIM_IN)
    call(a, 'PL_VOICE_REQ', VOICE)
    bra(a, 'ret')
    a.w(0x0009)                #  nop

    a.label('s3')              # forming; then stand or fall
    step_anim(a, 'formed', 'ret2')
    a.label('formed')
    a.movw(0, 'K1F9')          # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0
    a.w(0x8802)                # cmp/eq #2,r0
    a.bf('stand')
    a.w(0xE200)                # mov #0,r2             0.0f: straight down
    a.movw(0, 'K340')          # mov.w 0x340,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    held, as read (not turned for facing)
    a.w(0x6013)                # mov r1,r0
    a.w(0x4019)                # shlr8 r0
    a.w(0xC808)                # tst #8,r0             left (0x0800)
    a.bt('no_left')
    a.movl(2, 'DRIFT_LEFT')
    a.label('no_left')
    a.w(0xC804)                # tst #4,r0             right (0x0400)
    a.bt('no_right')
    a.movl(2, 'DRIFT_RIGHT')
    a.label('no_right')
    a.w(0xE05C)                # mov #0x5C,r0
    a.w(0x0E26)                # mov.l r2,@(r0,r14)    spd.x
    a.w(0xE100)                # mov #0,r1
    a.w(0xE068)                # mov #0x68,r0
    a.w(0x0E16)                # mov.l r1,@(r0,r14)    acc.x = 0
    call(a, 'PL_JUMP_RET')
    bra(a, 'ret2')
    a.w(0x0009)                #  nop
    a.label('stand')
    zero_speed(a)
    call(a, 'PL_STAND_RET')
    a.label('ret2')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14

    for k in ('K1F9', 'K12C', 'K1F5', 'K1ED', 'K20C', 'K41C', 'K1D4', 'K525', 'K340'):
        a.word(k, int(k[1:], 16))
    a.long('S_PL_ADRS', SLOT0)
    for k, v in (('PL_DIR_SET', PL_DIR_SET), ('PL_SP_EF_SET', PL_SP_EF_SET), ('PL_GAUGE_ADD', PL_GAUGE_ADD),
                 ('PL_CHAR_SET', PL_CHAR_SET), ('PL_CHAR_MOVE', PL_CHAR_MOVE), ('PL_VOICE_REQ', PL_VOICE_REQ),
                 ('PL_STAND_RET', PL_STAND_RET), ('PL_JUMP_RET', PL_JUMP_RET)):
        a.long(k, v)
    f32 = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
    a.long('DRIFT_LEFT', f32(-DRIFT * DOT_X))
    a.long('DRIFT_RIGHT', f32(DRIFT * DOT_X))
    a.long('PLACES', f32(PLACES[0][0]))
    a.items.append(('long', f32(PLACES[0][1])))
    for x, y in PLACES[1:]:
        a.items.append(('long', f32(x)))
        a.items.append(('long', f32(y)))
    return a.build(), a.relocs


HEADER = '''# Silver Samurai's teleport (Marvelous Mayhem). Generated by tools/samurai_teleport.py; edit that, not this file.
#
# With the lightning element on: forward, down, down-forward + kick. He dissolves
# (the after-images of his unused Bushin), is gone a moment (he can't be hit then),
# and forms again where the buttons held then say, as Spiral's teleport: nothing
# over the opponent's head, LP/HP above to the left/right, LK/HK on the ground to
# the left/right. See tools/samurai_teleport.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        u32 = lambda o: struct.unpack_from('<I', d, o)[0]
        assert (u32(TBL_COM), u32(TBL_SP)) == (base + COM_CK, base + SP_ATCK), name
        L += [f'file /{name}    # Silver Samurai, code copy {"ABCDEF"[k]}',
              caves.edit_line(f'{TBL_COM:08X}', d[TBL_COM:TBL_COM + 4], '{samurai_teleport.com}',
                              'pl_tbl[1] com_ck -> the teleport\'s command, then his own'),
              caves.edit_line(f'{TBL_SP:08X}', d[TBL_SP:TBL_SP + 4], '{samurai_teleport.sp}',
                              'pl_tbl[8] sp_atck -> the teleport, or his own specials')]
    c, rc = code_com()
    s, rs = code_sp()
    L += ['', '# The code: pieces the build places in free space in 1ST_READ.BIN (tools/caves.py).',
          'file /1ST_READ.BIN']
    L += caves.piece_lines('samurai_teleport.com', c, rc, note='the teleport\'s command, then pl2f_com_ck')
    L += caves.piece_lines('samurai_teleport.sp', s, rs, note='the teleport (pl_sp_type 0x20), else pl2f_sp_atck')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({len(c) + len(s)} bytes of code)')


if __name__ == '__main__':
    main()
