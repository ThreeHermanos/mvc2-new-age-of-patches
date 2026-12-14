"""Sakura's Haru Ichiban, as in Street Fighter Alpha 3 (Marvelous Mayhem): writes patches/haru_sfa3.patch.

  python tools/haru_sfa3.py [OUT]       (OUT defaults to the patch above)

A new hyper combo for Sakura (1 bar, on the ground): seven low sweeps that rush
forward, then a standing roundhouse that knocks the opponent away. Her normal
form does it with down, down-forward, forward + both kicks; her dark form,
where that input is her Midare Zakura, with down, down-back, back twice + a
kick (SFA3's own motion). SFA3's level 1 is 4 sweeps + the finisher; this one
plays the sweeps' frames a second time for 3 more.

The move is the game's own unused animation 22/11 (30 frames, 75 game frames):
she crouches, sweeps four times, rises and kicks. Its frames already name their
hit records: cg_flag1 0x52 on each sweep (frames 7, 11, 15, 19) and 0x53 on the
roundhouse (frame 24). No code sets either record. 0x52 holds the opponent
still (reaction 5, dm_hold: 60 frames, renewed by each hit; no knock-back;
can't KO); 0x53 knocks them away (reaction 2 with FLY_SCREEN: no air recovery,
the screen follows). The data changes, both to record 0x52: its damage 8 -> 4
(the roundhouse, record 0x53, does 25), and its guard byte 0x20 -> 0x24 (A_LO),
so the sweeps are guarded only crouching.

MvC2's own Haru Ichiban (down, down-back, back + 2K; s_pl22.c sp_haru, type 14,
22/15 and 22/16) is a different move, a rising kick, and is unchanged.

How it works (names are the NAOMI decompilation's; the new code is pieces the
build places in free space in 1ST_READ.BIN, tools/caves.py):

 - Her code is S_PL22A.BIN to S_PL22F.BIN, one copy for each of the six player
   slots, loaded 0x8000 apart from 0x8CE30000. Its routine table (pl22_tbl,
   file 0x5134) holds pl22_com_ck (+0x730) at 0x5138, pl22_sp_atck (+0x17EC)
   at 0x5154 and pl22_delay_ck (+0x618) at 0x5168. All three point at the
   pieces, which go on to the slot's own routine (its code copy from work_no
   +0x1A4, as tools/samurai_teleport.py).
 - `haru_sfa3.com` (each frame, before her own command checks): com_nml_ck on
   REC_NORMAL or, with obj_flag (+0xCC, her dark form) set, REC_DARK, with the
   command work com_w9 (+0x3B4, which her code never uses). When it is done and
   the gauge level (*+0x40C) is at least 1: com_sw_set, routine_1 to 3 = 0,
   pl_sp_type (+0x1E9) = OURS, act_st_set(N_SUPER), as her haru_ck.
 - `haru_sfa3.delay` (her delayed hyper check, the DHC): the same command sets
   delay_sp_type (+0x258) = OURS and atck_level 1 and returns 1, as
   pl22_delay_ck does for her own hypers.
 - `haru_sfa3.sp` (her special routine): pl_sp_type OURS runs the move by
   routine_2; any other goes on to pl22_sp_atck. OURS is 15, a slot her table
   fills with pl_stand_ret.
   0: as haru_init (team_type 6 lets her move through the partner's flash):
      face the opponent, stop, the start effect, record 0x52, can't be thrown
      (catch_ng_timer +0x1ED = 2), animation 22/11.
   1: until the frame that marks the flash (cg_type & 1, frame 1):
      pl_hyper_start (the flash and the darkened screen; 1 bar).
   2: the animation runs. A frame's cg_flag1 becomes atck_no, with a hit reset
      (HIT_RESET), so each sweep hits anew. She can't be thrown until the
      first sweep's hit frame. The first time she reaches frame 21 (sprite
      SPR_RISE, the crouch before she rises) after the first sweep, she goes
      back to frame REPLAY_FROM (pl_char_set2): frames 0-20, then 9-29, so the
      sweeps of frames 11, 15 and 19 come twice, seven in all (99 game frames).
      She rushes forward RUSH units a frame from the flash to frame 17 of the
      second pass (the animation's second cg_type mark). At its end the hyper's
      screen and delay are cleared and she stands (pl_stand_ret).
   timer0 (+0x1C): bit 0 until the first sweep, bit 1 once the rush is over,
   bit 2 once the sweeps have been played again.
   Every frame of 1 and 2 keeps delay_timer at 2 and hyper_bg_tm at 5, as her
   other hypers.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches' / 'haru_sfa3.patch'

CODE_FILES = [f'S_PL22{s}.BIN' for s in 'ABCDEF']   # her code, one copy per slot
SLOT0 = 0x0CE30000
SLOT = 0x8000
TBL_COM, TBL_SP, TBL_DELAY = 0x5138, 0x5154, 0x5168   # pl22_tbl[1], [8], [13]
COM_CK, SP_ATCK, DELAY_CK = 0x730, 0x17EC, 0x618      # from the slot's start

OURS = 15                      # pl_sp_type: a free slot of her table (pl_stand_ret)
ANIM = (22, 11)                # the unused animation: four sweeps and a roundhouse
SWEEP_REC = 0x52               # its sweeps' hit record (cg_flag1 of frames 7, 11, 15, 19)
RUSH = 4.0 * 1.6666666         # DOT_X(4): units a frame forward, from the flash to frame 17 of the second pass
SPR_RISE = 0x1E1               # 22/11 frame 21's sprite: the crouch before she rises (frame 5's too)
REPLAY_FROM = 9                # the frame the sweeps start again from (sprite 0x1E5, a sweep's last)
ANIM_FILE = 0xCCAA8            # 22/11 in PL22_DAT.BIN (0x5D08 in her animation data); 20 bytes a frame
FLASH_OFS = (16 * 1.6666666, 68 * 2.142857, 0.0)   # the flash, from her (Midare Zakura's)

DAT = 'PL22_DAT.BIN'
GUARD_LOW = (0x20, 0x24)       # record 0x52 atck_kind: A_HYPER -> A_HYPER | A_LO
SWEEP_DAMAGE = (8, 4)          # record 0x52 damage (byte 0): each sweep

COM_NML_CK = 0x8C054E58
COM_SW_SET = 0x8C055C3A
ACT_ST_SET = 0x8C0530D8
PL_DIR_SET = 0x8C05218A
PL_COLOR_SET = 0x8C035162
PL_SP_EF_SET = 0x8C05115A
PL_CHAR_SET = 0x8C034E8C
PL_CHAR_MOVE = 0x8C034DEE
PL_CHAR_SET2 = 0x8C034F54      # pl_char_set2(char, group, no, frame)
PL_HYPER_START = 0x8C050834
PL_STAND_RET = 0x8C051648

N_SUPER = 29
COM_GROUND, COM_HYPER, COM_ALL_SW = 0x1000, 0x0100, 0x8000
KEY_DOWN, KEY_FORWARD, KEY_BACK, KEY_KICK = 0x1000, 0x0800, 0x0400, 0x0060
DF, DB = KEY_DOWN | KEY_FORWARD, KEY_DOWN | KEY_BACK
# her normal form: down, down-forward, forward + both kicks
REC_NORMAL = [3, COM_GROUND | COM_HYPER | COM_ALL_SW, OURS, 0, KEY_DOWN, DF, KEY_FORWARD, KEY_KICK]
# her dark form (where that input is Midare Zakura): down, down-back, back twice + a kick
REC_DARK = [6, COM_GROUND | COM_HYPER, OURS, 0, KEY_DOWN, DB, KEY_BACK, KEY_DOWN, DB, KEY_BACK, KEY_KICK]


def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def mova(a, l):
    a.f(lambda pc, L: 0xC700 | (L[l] - ((pc & ~3) + 4)) // 4)


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | ((L[l] - pc - 4) // 2) & 0xFFF)


def off_r0(a, off):
    """r0 = a field's offset in the character."""
    if off < 0x80:
        a.w(0xE000 | off)      # mov #off,r0
    else:
        a.movw(0, f'K{off:X}')  # mov.w K,r0


def setb(a, off, v):
    """mov.b #v to the character's +off (r1, r0)."""
    off_r0(a, off)
    a.w(0xE100 | v & 0xFF)     # mov #v,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)


def getb(a, off):
    """r0 = the character's byte +off."""
    off_r0(a, off)
    a.w(0x00EC)                # mov.b @(r0,r14),r0


def call(a, fn, *args):
    """r4 = char; r5, r6, r7 = args (small numbers); jsr fn."""
    a.movl(1, fn)
    a.w(0x64E3)                # mov r14,r4
    regs = [0xE500, 0xE600, 0xE700]
    for k, v in enumerate(args[:-1]):
        a.w(regs[k] | v & 0xFF)
    a.w(0x410B)                # jsr @r1
    a.w(regs[len(args) - 1] | args[-1] & 0xFF if args else 0x0009)


def zero_speed(a):
    a.w(0xE100)                # mov #0,r1             0.0f
    for off in (0x5C, 0x60, 0x68, 0x6C):   # spd.x, spd.y, acc.x, acc.y
        a.w(0xE000 | off)      # mov #off,r0
        a.w(0x0E16)            # mov.l r1,@(r0,r14)


def hit_reset(a):
    """HIT_RESET: atck_attr (+0x1AC), hit_flag (+0x19E) and +0x1C4 cleared."""
    a.w(0xE100)                # mov #0,r1
    off_r0(a, 0x1AC)
    a.w(0x0E15)                # mov.w r1,@(r0,r14)
    off_r0(a, 0x19E)
    a.w(0x0E14)                # mov.b r1,@(r0,r14)
    off_r0(a, 0x1C4)
    a.w(0x0E16)                # mov.l r1,@(r0,r14)


def slot_routine(a, off_label):
    """r1 = this character's routine: its code copy, S_PL_ADRS (0x0CE30000) + work_no
    (+0x1A4) * 0x8000, + the word at off_label (r14 = char)."""
    a.movw(0, 'K1A4')          # mov.w 0x1A4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    work_no
    a.w(0x611C)                # extu.b r1,r1
    a.w(0x4128)                # shll16 r1
    a.w(0x4101)                # shlr r1               work_no * 0x8000
    a.movl(2, 'S_PL_ADRS')     # mov.l 0x0CE30000,r2
    a.w(0x312C)                # add r2,r1             its code copy
    a.movw(2, off_label)       # mov.w OFF,r2
    a.w(0x312C)                # add r2,r1


def command(a, fail):
    """com_nml_ck on her form's record with com_w9; on to `fail` unless it is done
    and she has a bar. r14 = char."""
    a.movw(0, 'KCC')           # mov.w 0xCC,r0
    a.w(0x00EE)                # mov.l @(r0,r14),r0    obj_flag: the dark form
    a.w(0x2008)                # tst r0,r0
    a.bf('dark')
    mova(a, 'REC_NORMAL')
    bra(a, 'have')
    a.w(0x0009)                #  nop
    a.label('dark')
    mova(a, 'REC_DARK')
    a.label('have')
    a.w(0x6503)                # mov r0,r5
    a.movl(1, 'COM_NML_CK')    # mov.l com_nml_ck,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(6, 'K3B4')          # mov.w 0x3B4,r6
    a.w(0x410B)                # jsr @r1               com_nml_ck(char, REC, &com_w9)
    a.w(0x36EC)                #  add r14,r6
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt(fail)                 # not done
    a.movw(0, 'K40C')          # mov.w 0x40C,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    gauge_level
    a.w(0x6110)                # mov.b @r1,r1
    a.w(0x4115)                # cmp/pl r1             a bar?
    a.bf(fail)


def records(a):
    for name, rec in (('REC_NORMAL', REC_NORMAL), ('REC_DARK', REC_DARK)):
        a.items.append(('align',))
        a.label(name)
        for v in rec:
            a.w(v)


def code_com():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    command(a, 'orig')
    a.movl(1, 'COM_SW_SET')    # mov.l com_sw_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(5, 'K3B4')          # mov.w 0x3B4,r5
    a.w(0x410B)                # jsr @r1               the buttons
    a.w(0x35EC)                #  add r14,r5
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1 = PL_NORM
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    setb(a, 0x1E9, OURS)       # pl_sp_type
    call(a, 'ACT_ST_SET', N_SUPER)
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('orig')            # on to her own command checks
    slot_routine(a, 'KCOM')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)                #  nop
    for k in (0xCC, 0x3B4, 0x40C, 0x1E9, 0x1A4):
        a.word(f'K{k:X}', k)
    a.word('KCOM', COM_CK)
    a.long('S_PL_ADRS', SLOT0)
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('COM_SW_SET', COM_SW_SET)
    a.long('ACT_ST_SET', ACT_ST_SET)
    records(a)
    return a.build(), a.relocs


def code_delay():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    command(a, 'orig')
    setb(a, 0x258, OURS)       # delay_sp_type
    setb(a, 0x1A3, 1)          # atck_level, as pl22_delay_ck
    a.w(0xE001)                # mov #1,r0             return 1
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('orig')            # on to her own delayed hyper checks
    slot_routine(a, 'KDELAY')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)                #  nop
    for k in (0xCC, 0x3B4, 0x40C, 0x258, 0x1A3, 0x1A4):
        a.word(f'K{k:X}', k)
    a.word('KDELAY', DELAY_CK)
    a.long('S_PL_ADRS', SLOT0)
    a.long('COM_NML_CK', COM_NML_CK)
    records(a)
    return a.build(), a.relocs


def keep_hyper(a):
    """delay_timer 2 and hyper_bg_tm 5, each frame of the move."""
    setb(a, 0x3F8, 2)
    setb(a, 0x328, 5)


def code_sp():
    a = Asm(0x8C000000)
    a.movw(0, 'K1E9')          # mov.w 0x1E9,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0     pl_sp_type
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | OURS)         # cmp/eq #OURS,r0
    a.bt('ours')
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x6E43)                # mov r4,r14
    slot_routine(a, 'KSP')     # her own specials and hypers
    a.w(0x412B)                # jmp @r1
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('K1E9', 0x1E9)
    a.word('KSP', SP_ATCK)
    a.word('K1A4', 0x1A4)
    a.items.append(('align',))
    a.long('S_PL_ADRS', SLOT0)

    a.label('ours')
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.w(0x84E6)                # mov.b @(6,r14),r0     routine_2
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('s0')
    a.w(0x8801)                # cmp/eq #1,r0
    a.bt('s1_far')
    bra(a, 's2')
    a.w(0x0009)                #  nop
    a.label('s1_far')
    bra(a, 's1')
    a.w(0x0009)                #  nop

    # 0: the start
    a.label('s0')
    getb(a, 0x255)             # team_type
    a.w(0x8806)                # cmp/eq #6,r0          a delayed hyper (DHC)
    a.bf('s0_own')
    setb(a, 0x3F0, 0xFF)       # stop_move_flag: she moves through the partner's flash
    setb(a, 0x3F1, 16)         # stop_move_timer
    a.label('s0_own')
    a.w(0xE001)                # mov #1,r0
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2 = 1
    call(a, 'PL_DIR_SET')
    call(a, 'PL_COLOR_SET', 0)
    zero_speed(a)
    call(a, 'PL_SP_EF_SET')
    setb(a, 0x1A1, SWEEP_REC)  # atck_no
    hit_reset(a)
    setb(a, 0x1ED, 2)          # catch_ng_timer: invincible
    a.w(0xE001)                # mov #1,r0
    a.w(0x81EE)                # mov.w r0,@(0x1C,r14)  timer0 = 1: invincible until the first sweep
    call(a, 'PL_CHAR_SET', *ANIM)
    bra(a, 'ret')
    a.w(0x0009)                #  nop

    # 1: to the flash
    a.label('s1')
    keep_hyper(a)
    setb(a, 0x1ED, 2)          # catch_ng_timer
    getb(a, 0x255)             # team_type
    a.w(0x8806)                # cmp/eq #6,r0
    a.w(0x0129)                # movt r1
    a.w(0x4100)                # shll r1               2 for a DHC, else 0
    off_r0(a, 0x3F1)
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    stop_move_timer
    call(a, 'PL_CHAR_MOVE')
    getb(a, 0x141)             # cg_type
    a.w(0xC801)                # tst #1,r0
    a.bt('ret')
    a.w(0xC9FE)                # and #0xFE,r0
    a.w(0x6103)                # mov r0,r1
    off_r0(a, 0x141)
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    cg_type &= ~1, as Midare Zakura
    a.w(0xE002)                # mov #2,r0
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2 = 2
    setb(a, 0x3F0, 0)          # stop_move_flag
    setb(a, 0x3F1, 0)          # stop_move_timer
    a.movl(1, 'PL_HYPER_START')
    a.w(0x64E3)                # mov r14,r4
    mova(a, 'FLASH_OFS')
    a.w(0x6503)                # mov r0,r5
    a.w(0x410B)                # jsr @r1               pl_hyper_start(char, &ofs, 1): 1 bar
    a.w(0xE601)                #  mov #1,r6
    a.label('ret')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14

    # 2: the sweeps and the roundhouse
    a.label('s2')
    keep_hyper(a)
    a.w(0x85EE)                # mov.w @(0x1C,r14),r0  timer0
    a.w(0xC801)                # tst #1,r0
    a.bt('s2_hit')
    setb(a, 0x1ED, 2)          # catch_ng_timer: invincible until the first sweep
    a.label('s2_hit')
    call(a, 'PL_CHAR_MOVE')
    a.w(0x600E)                # exts.b r0,r0
    a.w(0x4011)                # cmp/pz r0
    a.bf('end')                # past its last frame
    off_r0(a, 0x144)
    a.w(0x00ED)                # mov.w @(r0,r14),r0    spr_no
    a.movw(1, 'SPR_RISE')      # mov.w SPR_RISE,r1
    a.w(0x3010)                # cmp/eq r1,r0          frame 21 (or 5)?
    a.bf('s2_flag')
    a.w(0x85EE)                # mov.w @(0x1C,r14),r0  timer0
    a.w(0xC805)                # tst #5,r0             not before the first sweep, not played again yet
    a.bf('s2_flag')
    a.w(0xCB04)                # or #4,r0
    a.w(0x81EE)                # mov.w r0,@(0x1C,r14)  played again
    call(a, 'PL_CHAR_SET2', ANIM[0], ANIM[1], REPLAY_FROM)
    a.label('s2_flag')
    getb(a, 0x14B)             # cg_flag1: a new hit record
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('s2_rush')
    a.w(0x6103)                # mov r0,r1
    off_r0(a, 0x1A1)
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    atck_no = cg_flag1
    hit_reset(a)
    setb(a, 0x14B, 0)          # cg_flag1 = 0
    a.w(0x85EE)                # mov.w @(0x1C,r14),r0
    a.w(0xC9FE)                # and #0xFE,r0          no longer invincible
    a.w(0x81EE)                # mov.w r0,@(0x1C,r14)
    a.label('s2_rush')
    getb(a, 0x141)             # cg_type: frame 17's mark ends the rush, on the second pass
    a.w(0xC801)                # tst #1,r0
    a.bt('s2_go')
    a.w(0x85EE)                # mov.w @(0x1C,r14),r0
    a.w(0xC804)                # tst #4,r0             the first pass: rush on
    a.bt('s2_go')
    a.w(0xCB02)                # or #2,r0
    a.w(0x81EE)                # mov.w r0,@(0x1C,r14)
    a.label('s2_go')
    a.w(0x85EE)                # mov.w @(0x1C,r14),r0
    a.w(0xC802)                # tst #2,r0
    a.bf('ret2')               # stopped
    getb(a, 0x1D2)             # pl_dir: 1 facing right
    a.w(0x2008)                # tst r0,r0
    a.bt('left')
    mova(a, 'RUSH_R')
    bra(a, 'move')
    a.w(0x0009)                #  nop
    a.label('left')
    mova(a, 'RUSH_L')
    a.label('move')
    a.w(0xF508)                # fmov.s @r0,fr5
    a.w(0xE034)                # mov #0x34,r0
    a.w(0xF4E6)                # fmov.s @(r0,r14),fr4  pos.x
    a.w(0xF450)                # fadd fr5,fr4
    a.w(0xFE47)                # fmov.s fr4,@(r0,r14)
    a.label('ret2')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('end')             # the hyper's screen and delay off, then stand
    setb(a, 0x3F9, 0)          # delay_flag
    setb(a, 0x3F8, 0)          # delay_timer
    setb(a, 0x327, 0)          # hyper_bg
    setb(a, 0x328, 0)          # hyper_bg_tm
    zero_speed(a)
    call(a, 'PL_STAND_RET')
    bra(a, 'ret2')
    a.w(0x0009)                #  nop

    for k in (0x255, 0x3F0, 0x3F1, 0x1A1, 0x1AC, 0x19E, 0x1C4, 0x1ED, 0x3F8, 0x328, 0x141,
              0x14B, 0x1D2, 0x3F9, 0x327, 0x144):
        a.word(f'K{k:X}', k)
    a.word('SPR_RISE', SPR_RISE)
    for k, v in (('PL_DIR_SET', PL_DIR_SET), ('PL_COLOR_SET', PL_COLOR_SET), ('PL_SP_EF_SET', PL_SP_EF_SET),
                 ('PL_CHAR_SET', PL_CHAR_SET), ('PL_CHAR_MOVE', PL_CHAR_MOVE), ('PL_CHAR_SET2', PL_CHAR_SET2),
                 ('PL_HYPER_START', PL_HYPER_START), ('PL_STAND_RET', PL_STAND_RET)):
        a.long(k, v)
    a.long('RUSH_R', f32(RUSH))
    a.long('RUSH_L', f32(-RUSH))
    a.long('FLASH_OFS', f32(FLASH_OFS[0]))
    a.items.append(('long', f32(FLASH_OFS[1])))
    a.items.append(('long', f32(FLASH_OFS[2])))
    return a.build(), a.relocs


HEADER = '''# Sakura's Haru Ichiban as in Street Fighter Alpha 3 (Marvelous Mayhem). Generated by tools/haru_sfa3.py; edit that, not this file.
#
# A hyper combo (1 bar, on the ground): down, down-forward, forward + both kicks
# (in her dark form: down, down-back, back twice + a kick). Seven low sweeps that
# rush forward, then a roundhouse that knocks the opponent away: the game's
# unused animation 22/11 (its sweeps played twice) and its unused hit records
# 0x52 and 0x53. See
# tools/haru_sfa3.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    hooks = (('com', TBL_COM, COM_CK, 'pl22_tbl[1] com_ck -> the hyper\'s command, then her own'),
             ('sp', TBL_SP, SP_ATCK, 'pl22_tbl[8] sp_atck -> the hyper, or her own moves'),
             ('delay', TBL_DELAY, DELAY_CK, 'pl22_tbl[13] delay_ck -> the hyper as a DHC, then her own'))
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        L.append(f'file /{name}    # Sakura, code copy {"ABCDEF"[k]}')
        for piece, at, routine, note in hooks:
            assert struct.unpack_from('<I', d, at)[0] == base + routine, (name, hex(at))
            L.append(caves.edit_line(f'{at:08X}', d[at:at + 4], f'{{haru_sfa3.{piece}}}', note))
    d = game_files.read(DAT)
    s8 = struct.unpack_from('<I', d, 0x20)[0]
    guard = s8 + SWEEP_REC * 28 + 2
    assert d[guard] == GUARD_LOW[0], hex(d[guard])
    assert d[guard - 2] == SWEEP_DAMAGE[0], hex(d[guard - 2])
    sprite = lambda k: struct.unpack_from('<H', d, ANIM_FILE + k * 20 + 4)[0]
    assert [sprite(k) for k in (5, 6, 9, 10, 21)] == [SPR_RISE, 0x1E2, 0x1E5, 0x1E2, SPR_RISE], 'not 22/11'
    assert all(sprite(k) != SPR_RISE for k in range(6, 21)), 'SPR_RISE inside the sweeps'
    L += [f'file /{DAT}    # Sakura\'s data, hit records at 0x{s8:X}',
          f'{guard - 2:08X}  {SWEEP_DAMAGE[0]:02x} -> {SWEEP_DAMAGE[1]:02x}   # record 0x{SWEEP_REC:02x} (the sweeps) damage: 4 a sweep',
          f'{guard:08X}  {GUARD_LOW[0]:02x} -> {GUARD_LOW[1]:02x}   # record 0x{SWEEP_REC:02x} (the sweeps) atck_kind: guarded only crouching']
    c, rc = code_com()
    s, rs = code_sp()
    y, ry = code_delay()
    L += ['', '# The code: pieces the build places in free space in 1ST_READ.BIN (tools/caves.py).',
          'file /1ST_READ.BIN']
    L += caves.piece_lines('haru_sfa3.com', c, rc, note='the hyper\'s command, then pl22_com_ck')
    L += caves.piece_lines('haru_sfa3.sp', s, rs, note=f'the hyper (pl_sp_type {OURS}), else pl22_sp_atck')
    L += caves.piece_lines('haru_sfa3.delay', y, ry, note='the hyper as a delayed hyper (DHC), else pl22_delay_ck')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({len(c) + len(s) + len(y)} bytes of code)')


if __name__ == '__main__':
    main()
