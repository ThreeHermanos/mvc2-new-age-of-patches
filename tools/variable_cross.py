"""Variable Cross (Marvelous Mayhem): writes patches/variable_cross.patch.

  python tools/variable_cross.py [OUT]       (OUT defaults to the patch above)

Down, down-back, back + an assist button spends COST_ONE levels of meter: a team hyper
combo's flash and freeze with the portraits of those coming in, then that
assist's partner (assist 1 the first, assist 2 the second; the other if that one
is out) drops in just behind the point character and fights beside it for
SECONDS seconds. As a team hyper combo, it is done on the ground, can cancel a
normal attack, and can't be done with a partner on the screen or while the
partners can't be called. Both play from the same controller (it mirrors the player's
inputs): they walk, jump, block, attack, and do their special moves and hyper
combos. While it lasts the background flashes like Black Hayato's and the
side's hyper combos cost no meter. When the time is up the partner that was
called stays in as the point character and the others hop out, as from a tag.
Both assist buttons together spend COST_BOTH levels and bring in both partners for the
same time (the second from the far edge, its portrait on that side); the first
partner stays in at the end. If the time runs out during a hyper combo of the
side's, it ends when the hyper combo does (no new hyper combo can be started then).

It ends at once if the point character is knocked out or the round ends (the
called partner takes over if it can). A partner knocked out during it leaves the
fight as an assist does. The computer never starts it.

How it works (names are the NAOMI decompilation's; the new code is pieces the
build places in free space in 1ST_READ.BIN, tools/caves.py):

 - On screen beside the point, a partner keeps its team_no (+0x411: 0 point,
   1 and 2 partners) between frames, so the game's order (team_w), the camera,
   the opponent's target and a knock-out all stay as they are. But the
   character's own frame asks "!team_no" where it means "can act as the
   point": reading the controller (pl_move_fight), the command check
   (pl_wait_com_ck), the hit reactions, mashing out. So for the length of its
   own frame a Variable Cross partner has team_no 0, the old one kept in
   `variable_cross.saved`. All play from the point's controller as the point faces:
   a partner facing the other way has left and right of its pad_sw.now
   (+0x4DC) swapped for its frame, before pl_sw_set turns them by its own facing.
 - `variable_cross.start`: the frame routine's call of the computer's input (em_play,
   0x8C05B440, through the literal 0x8C0477F0, now taken by every character:
   its `bt` at 0x8C047790 is a nop), early in the frame: a living partner's
   team_no is kept and set to 0; unk_212 (+0x212, a spare byte the game never
   reads) is set to the result; on a side in Variable Cross delay_flag (+0x3F9)
   is cleared, so no delayed hyper combo calls a partner in; then em_play for
   the computer.
 - `variable_cross.back`: the frame routine's call of armor_back_move (0x8C057694,
   through the literal 0x8C047C34, the routine's last call) goes here, which
   calls it and then puts the kept team_no back. A frame that returns before it
   is mended by `variable_cross.sync`.
 - Code run outside the character's own frame (the opponent's hit checks
   asking whether it may block or be thrown: pl_guard_req_ck and its kin,
   guard_ng_ck, catch_ck, pl_sp_catch_ck; and the damage an assist takes extra:
   dm_calc, dm_freeze_air, dm_curse, dm_red_set) reads team_no through a word in
   its function's literal pool (0x0411); each reads unk_212 instead (GATES).
 - `variable_cross.frame`: the players' frame calls pl_push_ck (0x8C04F628) through the
   literal 0x8C043DE8, after the team changes and team_w_set. Here, after it, for
   each side: in Variable Cross, the time; the point's hyper background
   (hyper_bg_tm +0x328 = 5, as Black Hayato does) and the screen's colour
   (vs_sys_work.hyper_bg_req +0x76) changing every 4 frames; at its end
   `variable_cross.end`. Otherwise `variable_cross.activate` on the point. Then
   `variable_cross.sync` for each of the six characters, and team_w_set again.
 - `variable_cross.combi`: pl_v_combi_ck (0x8C054508), the first call of every
   character's command check, before the team hyper combo and the partner calls
   (pl_assist_ck, pl_change_ck), jumps here: on a side in Variable Cross or its
   freeze nothing; else `variable_cross.activate`, and if the command was done that is
   the command check's result, so no partner is called on the same press; else
   pl_v_combi_ck as it was (`variable_cross.combi_old`: its first instructions, then a
   jump back).
 - `variable_cross.activate`: the command (com_nml_ck on REC with a command work of
   its own for each character, `variable_cross.com`), by a person, in the fight, on the
   ground, with nothing stopping a special move (sp_ok_ck, which lets it cancel a
   normal; not blocking, team_ng_timer 0), no partner on the screen (be_cnt
   +0x34) and none of the opponent's assist_dm_cnt (+0x277), as pl_assist_ck
   asks, and the partners free (vital left, not waiting). Then the levels
   (pl_gauge_sub), and a team hyper combo's start: pl_hyper_start (0x8C050834)
   with team_type 4 for its moment (team_hyper_flash: the flash, the sound, the
   freeze, pl_pic_set's portraits of hyper_team_bit +0x329, laid out by
   v_combi_cnt +0x259), change_req it sets put back to 0. With both partners the
   second's portrait is set apart, pl_pic_set again with disp_dir (+0x130) turned,
   so it shows on the other side. hyper_stop_set as well, the assist calls under
   way dropped (assist_timer +0x24A, change_timer +0x25A), and the freeze's count.
 - `variable_cross.flash`: the freeze, from `variable_cross.frame`. The game lets go of a
   hyper stop (pl_hyper_stop_ck) once the character is out of N_SUPER, so for the
   freeze the point's act_st is N_SUPER (kept, and nothing of its own runs while
   the game is stopped: pl_frame_jump only). After FREEZE frames act_st back,
   hyper_stop_timer 1 (the stop ends the next frame, the colours back, as a hyper
   combo's does), the time and its gauge, and `variable_cross.enter` for each partner.
 - `variable_cross.enter`: the partner jumps in as the next character does after a
   knock-out (change_in), but keeping its team_no: the first straight down just
   behind the point, the second from the screen's edge behind the opponent.
 - The end waits while the side has a character in N_SUPER or the game is
   stopped (the time stays at its last frame), and a partner leaving waits
   for its hyper combo; while it waits the
   side's characters can start no new one: for each one's own frame
   (`variable_cross.start` to `variable_cross.back`, mended by `variable_cross.sync`) its
   gauge_level (+0x40C, a pointer to the side's level that every hyper combo's
   command reads) points at `variable_cross.zero`, so none of them has a level; at the end every
   character of the side has its hyper_stop_flag (+0x248) cleared. A partner's
   hyper stop was never let go by the game (game_stop_ck looks at the points
   only), and kept by the partner that goes on point it froze the fight.
 - `variable_cross.stop`: game_stop_ck (0x8C045DE0, each frame: the stop of the fight
   for a hyper combo's flash) jumps here. It does as the game's does for the two
   points (pl_hyper_stop_ck on each stopping, pl_hyper_stop_clr on each if one
   ended), and for the partners in Variable Cross too, so their hyper combos
   freeze the fight and keep their portraits up as the point's do.
 - `variable_cross.end`: the called partner, still in and standing, swaps team_no with
   the point (team_w_set again), and every other partner of the side is marked
   to leave.
 - `variable_cross.sync`: a kept team_no back, unk_212; a partner marked to leave, once it is free (in the
   normal routine, not stopped by a hit), is sent out as after a tag
   (act_st_set(N_CHANGE), change_type 2: it hops off the screen).
 - `variable_cross.gauge`: pl_gauge_sub (0x8C056F10) jumps here: no cost on a side in
   Variable Cross, else as before.
 - `variable_cross.team_end`: team_end_ck_all (0x8C044C4A) jumps here. Each frame the game's
   team_end_ck sends out any partner standing on the ground and free to act (how an
   assist leaves when its move is done), so a called partner would hop out as soon as it
   landed. It runs as before, but not for a side in Variable Cross; `variable_cross.sync`
   sends that side's partners out at the end.
 - The time shows as a timer gauge under the point's vital, as Speed Up's does
   (Timer_Gauge_Set 0x8C0F047C on the side's time, colour GAUGE_COLOUR); it empties
   with the time and goes when it ends.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches' / 'variable_cross.patch'

SECONDS = 10
COST_ONE, COST_BOTH = 2, 4    # meter levels: one partner, both
DURATION = SECONDS * 60

LOAD = 0x8C010000
FRAME = 0x8C268250
PL_WORK = 0x8C268340
PL_SIZE = 0x5A4
VS = 0x8C2895F0                # vs_sys_work: vs_st +0, team_w +0x18, hyper_bg_req +0x76
SCR = 0x8C26A518               # scr_work: scr_left +0x88, scr_right +0x8C
COM_NML_CK = 0x8C054E58
SP_OK_CK = 0x8C0559DA
ACT_ST_SET = 0x8C0530D8
PL_DIR_SET = 0x8C05218A
PL_CHAR_SET = 0x8C034E8C
PL_COLOR_SET = 0x8C035162
PL_HYPER_START = 0x8C050834       # pl_hyper_start(character, &VEC3 ofs, levels)
PL_PIC_SET = 0x8C0F2A48           # pl_pic_set(character, 1): the team portraits
HYPER_STOP_SET = 0x8C050FA8
GAME_STOP_CK = 0x8C045DE0         # the hyper stops of both sides, each frame (the points only)
GAME_STOP_OLD = 'e6 2f 21 d4 d6 2f c6 2f 3c 90 b6 2f'
PL_HYPER_STOP_CK = 0x8C05107C
PL_HYPER_STOP_CLR = 0x8C050FE0
V_COMBI_CK = 0x8C054508           # pl_v_combi_ck, the first of every command check
V_COMBI_OLD = 'e6 2f d6 2f c6 2f b6 2f a6 2f 22 4f'
PL_PUSH_CK = 0x8C04F628
TEAM_W_SET = 0x8C043EF4
EM_PLAY = 0x8C05B440

EM_LIT, EM_BT = 0x8C0477F0, 0x8C047790        # the frame routine's call of em_play
PUSH_LIT = 0x8C043DE8                          # the players' frame's call of pl_push_ck
BACK_LIT = 0x8C047C34                          # the frame routine's call of armor_back_move, near its end
ARMOR_BACK_MOVE = 0x8C057694
GAUGE_SUB = 0x8C056F10
GAUGE_SUB_OLD = '52 90 4e 03 30 62 58 32 20 23 2e 62'
TEAM_END_CK_ALL = 0x8C044C4A                   # each frame, for both sides: partners done -> out
TEAM_END_CK = 0x8C044A16
TEAM_END_OLD = 'e6 2f 05 e2 10 de 22 4f e0 63'
TIMER_GAUGE_SET = 0x8C0F047C                   # Timer_Gauge_Set(character, &s16 time, colour)
GAUGE_COLOUR = 5               # gauge_timer_col_tbl[5], violet (Speed Up's is 2, Custom Combo's 0)

TEAM_NO, SHADOW = 0x0411, 0x0212
GATES = [                      # literal-pool words holding 0x0411 for "may act as the point"
    (0x8C05273A, 'pl_sp_catch_ck, pl_guard_req_ck: command throws, blocking'),
    (0x8C052912, 'pl_guard_req_now_ck, pl_guard_ok: blocking'),
    (0x8C056AD4, 'guard_ng_ck: blocking a hit'),
    (0x8C0568A6, 'dm_calc: the extra damage a partner takes'),
    (0x8C04597E, 'catch_ck: being thrown'),
    (0x8C058208, 'dm_freeze_air: the reaction'),
    (0x8C058458, 'dm_curse: the reaction'),
    (0x8C0590CE, 'dm_red_set: red vital'),
]

N_JUMP_AIR, N_GUARD, N_AIR_GUARD, N_CHANGE, N_SUPER = 3, 18, 19, 28, 29
STANCE_AIR = 2
FREEZE = 40                    # frames of the flash and freeze before the partners come in
NEAR = 40                      # dots behind the point the first partner comes down
KEY_BACK, KEY_DOWN, KEY_ASSIST = 0x0400, 0x1000, 0x0090
KEY_LEFT, KEY_RIGHT = 0x0800, 0x0400   # the stick as held (pad_sw +0x4DC, pl_new_lvbt)
REC = [3, 0, 0, 0, KEY_DOWN, KEY_DOWN | KEY_BACK, KEY_BACK, KEY_ASSIST]

DOT_X, DOT_Y = 1.6666666, 2.142857


def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def mova(a, l):
    def fn(pc, L):
        d = L[l] - ((pc & ~3) + 4)
        assert d % 4 == 0 and 0 <= d // 4 < 256, (l, d)
        return 0xC700 | d // 4
    a.f(fn)


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | ((L[l] - pc - 4) // 2) & 0xFFF)


def bfs(a, l):
    a.f(lambda pc, L: 0x8F00 | Asm._d8(L[l] - pc - 4))


def push(a, *regs):
    for r in regs:
        a.w(0x2F06 | r << 4)   # mov.l rN,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15


def pop_rts(a, *regs):
    a.w(0x4F26)                # lds.l @r15+,pr
    regs = list(reversed(regs))
    for r in regs[:-1]:
        a.w(0x60F6 | r << 8)   # mov.l @r15+,rN
    a.w(0x000B)                # rts
    a.w(0x60F6 | regs[-1] << 8)


def slot_of(a, reg, dst):
    """rdst = (rreg >> 9) & 15, the character's slot (uses r0)."""
    a.w(0x6003 | reg << 4)     # mov rN,r0
    a.w(0x4019)                # shlr8 r0
    a.w(0x4001)                # shlr r0
    a.w(0xC90F)                # and #15,r0
    if dst != 0:
        a.w(0x6003 | dst << 8)


def jsr(a, fn, r4=None):
    a.movl(1, fn)
    a.w(0x410B)                # jsr @r1
    a.w(0x6403 | r4 << 4 if r4 is not None else 0x0009)   # mov rN,r4


def side_state(a, side_reg, dst):
    """rdst = variable_cross.state + side * 16."""
    a.w(0x6003 | side_reg << 4)
    a.w(0x4008)                # shll2 r0
    a.w(0x4008)
    a.movl(dst, 'STATE')
    a.w(0x300C | dst << 8)     # add r0,rdst   (0x3n0C: add r0,rn)


def real_level(a, reg):
    """The character in rN reads the side's own meter level again (gauge_level +0x40C =
    &vs_sys_work.gauge_level[pl_no], as pl_sub.c sets it); uses r0, r1."""
    a.w(0x8402 | reg << 4)     # mov.b @(2,rN),r0      pl_no
    a.w(0xC901)
    a.movl(1, 'LEVELS')
    a.w(0x310C)                # add r0,r1
    a.movw(0, 'K40C')
    a.w(0x0016 | reg << 8)     # mov.l r1,@(r0,rN)


def code_start():
    """At each character's frame start (r4): a partner on point for its frame, unk_212,
    delay_flag; em_play for the computer."""
    a = Asm(0x8C000000)
    slot_of(a, 4, 3)           # r3 = slot
    a.movl(1, 'MEMBER')
    a.w(0x011C)                # mov.b @(r0,r1),r1     member
    a.movw(0, 'K411')
    a.w(0x024C)                # mov.b @(r0,r4),r2     team_no
    a.w(0x6013)                # mov r1,r0
    a.w(0x8801)                # cmp/eq #1,r0
    a.bf('keep')
    a.movw(0, 'K420')
    a.w(0x014D)                # mov.w @(r0,r4),r1     vital_new
    a.w(0x4115)                # cmp/pl r1
    a.bf('keep')               # knocked out: as a partner
    a.movl(1, 'SAVED')
    a.w(0x6033)                # mov r3,r0
    a.w(0x0124)                # mov.b r2,@(r0,r1)     its team_no, kept
    a.w(0xE200)                # mov #0,r2             on point for its frame
    a.movw(0, 'K411')
    a.w(0x0424)                # mov.b r2,@(r0,r4)     team_no = 0
    # its stick as the point's: left and right swapped if it faces the other way, so
    # pl_sw_set, turning them by its own facing, gives the point's forward and back
    a.w(0x8442)                # mov.b @(2,r4),r0      pl_no
    a.w(0xC901)
    a.w(0x4008)
    a.w(0x4008)
    a.movl(1, 'STATE')
    a.w(0x310C)
    a.w(0x5111)                # mov.l @(4,r1),r1      the point
    a.movw(0, 'K1D2')
    a.w(0x011C)                # mov.b @(r0,r1),r1     its pl_dir
    a.w(0x004C)                # mov.b @(r0,r4),r0     the partner's
    a.w(0x3010)                # cmp/eq r1,r0
    a.bt('keep')
    a.movw(0, 'K4DC')
    a.w(0x014D)                # mov.w @(r0,r4),r1     pad_sw.now
    a.movw(3, 'KLR')
    a.w(0x6513)                # mov r1,r5
    a.w(0x2539)                # and r3,r5
    a.w(0x2558)                # tst r5,r5
    a.bt('keep')
    a.w(0x213A)                # xor r3,r1
    a.w(0x0415)                # mov.w r1,@(r0,r4)
    a.label('keep')
    a.movw(0, 'K212')
    a.w(0x0424)                # mov.b r2,@(r0,r4)     unk_212
    a.w(0x8442)                # mov.b @(2,r4),r0      pl_no
    a.w(0xC901)                # and #1,r0
    a.w(0x4008)
    a.w(0x4008)                # x16
    a.movl(1, 'STATE')
    a.w(0x011D)                # mov.w @(r0,r1),r1     the side's time
    a.w(0x2118)                # tst r1,r1
    a.bt('cpu')
    a.movw(0, 'K3F9')
    a.w(0xE200)
    a.w(0x0424)                # mov.b r2,@(r0,r4)     delay_flag = 0
    a.w(0x6013)                # mov r1,r0
    a.w(0x8801)                # cmp/eq #1,r0          its time over, waiting for a hyper combo
    a.bf('cpu')
    a.movl(1, 'ZERO')
    a.w(0x2120)                # mov.b r2,@r1          0
    a.movw(0, 'K40C')
    a.w(0x0416)                # mov.l r1,@(r0,r4)     no meter for its frame: no new hyper combo
    a.label('cpu')
    a.movw(0, 'K525')
    a.w(0x004C)                # mov.b @(r0,r4),r0     cpu_flag
    a.w(0x2008)
    a.bt('done')
    a.movl(1, 'EM_PLAY')
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)
    a.label('done')
    a.w(0x000B)
    a.w(0x0009)
    for k in ('K411', 'K420', 'K212', 'K3F9', 'K525', 'K40C', 'K1D2', 'K4DC'):
        a.word(k, int(k[1:], 16))
    a.word('KLR', KEY_LEFT | KEY_RIGHT)
    a.long('MEMBER', Sym('variable_cross.member'))
    a.long('SAVED', Sym('variable_cross.saved'))
    a.long('STATE', Sym('variable_cross.state'))
    a.long('ZERO', Sym('variable_cross.zero'))
    a.long('EM_PLAY', EM_PLAY)
    return a


def code_back():
    """armor_back_move(r4), then the partner's team_no back (see code_start)."""
    a = Asm(0x8C000000)
    push(a, 14)
    a.w(0x6E43)                # mov r4,r14
    a.movl(1, 'ARMOR_BACK_MOVE')
    a.w(0x410B)
    a.w(0x0009)
    real_level(a, 14)
    slot_of(a, 14, 0)
    a.movl(1, 'SAVED')
    a.w(0x021C)                # mov.b @(r0,r1),r2     kept team_no
    a.w(0x622C)                # extu.b r2,r2
    a.w(0xE3FF)                # mov #-1,r3
    a.w(0x633C)                # extu.b r3,r3          0xFF: none kept
    a.w(0x3230)                # cmp/eq r3,r2
    a.bt('ret')
    a.w(0x0134)                # mov.b r3,@(r0,r1)     none kept now
    a.movw(0, 'K411')
    a.w(0x0E24)                # mov.b r2,@(r0,r14)    team_no back
    a.label('ret')
    pop_rts(a, 14)
    a.word('K411', 0x411)
    a.word('K40C', 0x40C)
    a.long('LEVELS', VS + 0x5A)
    a.long('ARMOR_BACK_MOVE', ARMOR_BACK_MOVE)
    a.long('SAVED', Sym('variable_cross.saved'))
    return a


def code_gauge():
    """pl_gauge_sub(r4, r5): free on a side in Variable Cross."""
    a = Asm(0x8C000000)
    a.w(0x8442)                # mov.b @(2,r4),r0      pl_no
    a.w(0xC901)
    a.w(0x4008)
    a.w(0x4008)
    a.movl(1, 'STATE')
    a.w(0x011D)                # mov.w @(r0,r1),r1
    a.w(0xE201)
    a.w(0x3127)                # cmp/gt r2,r1          more than the last frame
    a.bt('free')
    a.movw(0, 'K40C')
    a.w(0x034E)                # mov.l @(r0,r4),r3     gauge_level
    a.w(0x6230)                # mov.b @r3,r2
    a.w(0x3258)                # sub r5,r2
    a.w(0x4211)                # cmp/pz r2
    a.bt('ok')
    a.w(0xE200)
    a.label('ok')
    a.w(0x000B)
    a.w(0x2320)                #  mov.b r2,@r3
    a.label('free')
    a.w(0x000B)
    a.w(0x0009)
    a.word('K40C', 0x40C)
    a.long('STATE', Sym('variable_cross.state'))
    return a


def code_frame():
    a = Asm(0x8C000000)
    push(a, 14, 13, 12, 11, 10)
    a.movl(1, 'PL_PUSH_CK')
    a.w(0x410B)
    a.w(0x0009)
    a.w(0xED00)                # mov #0,r13            side
    a.label('side')
    side_state(a, 13, 12)      # r12 = the side's state
    a.w(0x60D3)                # mov r13,r0
    a.w(0x4008)                # x4
    a.w(0x6103)                # mov r0,r1
    a.w(0x300C)                # add r0,r0             x8
    a.w(0x301C)                # add r1,r0             x12
    a.movl(1, 'VS')
    a.w(0x7118)                # add #24,r1            team_w
    a.w(0x0B1E)                # mov.l @(r0,r1),r11    the point
    a.w(0x60C1)                # mov.w @r12,r0         the time
    a.w(0x2008)
    a.bt('off')
    a.movl(1, 'VS')
    a.w(0x6110)                # mov.b @r1,r1          vs_st
    a.w(0x611C)                # extu.b r1,r1
    a.w(0xE205)                # mov #5,r2
    a.w(0x3122)                # cmp/hs r2,r1          VS_END_WAIT or after
    a.bt('endnow')
    a.w(0x51C1)                # mov.l @(4,r12),r1     the point it started with
    a.w(0x31B0)                # cmp/eq r11,r1
    a.bf('endnow')
    a.movw(0, 'K420')
    a.w(0x01BD)                # mov.w @(r0,r11),r1    vital_new
    a.w(0x4115)                # cmp/pl r1
    a.bf('endnow')
    a.w(0x60C1)                # mov.w @r12,r0
    a.w(0x8801)                # cmp/eq #1,r0          the last frame?
    a.bf('dec')
    a.movl(1, 'VS')
    a.w(0x8416)                # mov.b @(6,r1),r0      game_stop: a flash
    a.w(0x2008)
    a.bf('bg')
    a.movl(1, 'PL_WORK')
    a.w(0xE206)
    a.label('busy')            # one of the side in a hyper combo: wait for it
    a.w(0x6010)                # mov.b @r1,r0          be_flag
    a.w(0x2008)
    a.bt('nb')
    a.w(0x8412)                # mov.b @(2,r1),r0      pl_no
    a.w(0xC901)
    a.w(0x30D0)                # cmp/eq r13,r0
    a.bf('nb')
    a.movw(0, 'K1D0')
    a.w(0x001C)                # mov.b @(r0,r1),r0     act_st
    a.w(0x8800 | N_SUPER)
    a.bt('bg')
    a.label('nb')
    a.movw(0, 'KSIZE')
    a.w(0x310C)
    a.w(0x4210)                # dt r2
    a.bf('busy')
    a.w(0xE001)
    a.label('dec')
    a.w(0x70FF)
    a.w(0x2C01)                # mov.w r0,@r12
    a.w(0x2008)
    a.bt('doend')
    a.label('bg')
    a.movw(0, 'K328')
    a.w(0xE105)
    a.w(0x0B14)                # mov.b r1,@(r0,r11)    hyper_bg_tm = 5
    a.movl(1, 'FRAME')
    a.w(0x6112)                # mov.l @r1,r1
    a.w(0x4109)                # shlr2 r1
    a.w(0x6013)                # mov r1,r0
    a.w(0xC903)                # and #3,r0
    a.w(0x8803)                # cmp/eq #3,r0
    a.bf('col')
    a.w(0xE000)
    a.label('col')
    a.w(0x7001)                # add #1,r0             the colour, 1 to 3
    a.w(0x61D3)                # mov r13,r1
    a.w(0x4108)
    a.w(0x4108)                # side << 4
    a.w(0x201B)                # or r1,r0
    a.movl(1, 'VS')
    a.w(0x7176)                # add #0x76,r1
    a.w(0x2100)                # mov.b r0,@r1          hyper_bg_req
    bra(a, 'next')
    a.w(0x0009)
    a.label('endnow')
    a.w(0xE000)
    a.w(0x2C01)                # the time = 0
    a.label('doend')
    jsr(a, 'END', 13)
    bra(a, 'next')
    a.w(0x0009)
    a.label('off')
    a.w(0x84C2)                # mov.b @(2,r12),r0     the freeze before it
    a.w(0x2008)
    a.bt('next')
    jsr(a, 'FLASH', 13)
    a.label('next')
    a.w(0x7D01)                # add #1,r13
    a.w(0x60D3)
    a.w(0x8802)                # cmp/eq #2,r0
    a.bf('side')
    a.movl(14, 'PL_WORK')
    a.w(0xEA06)                # mov #6,r10
    a.label('chars')
    jsr(a, 'SYNC', 14)
    a.movw(0, 'KSIZE')
    a.w(0x3E0C)                # add r0,r14
    a.w(0x4A10)                # dt r10
    a.bf('chars')
    a.movl(1, 'TEAM_W_SET')
    a.w(0x410B)                # team_w again, from the team_no as they are now
    a.w(0x0009)
    pop_rts(a, 14, 13, 12, 11, 10)
    a.word('K420', 0x420)
    a.word('K328', 0x328)
    a.word('K1D0', 0x1D0)
    a.word('KSIZE', PL_SIZE)
    a.long('PL_PUSH_CK', PL_PUSH_CK)
    a.long('STATE', Sym('variable_cross.state'))
    a.long('VS', VS)
    a.long('FRAME', FRAME)
    a.long('PL_WORK', PL_WORK)
    a.long('END', Sym('variable_cross.end'))
    a.long('FLASH', Sym('variable_cross.flash'))
    a.long('SYNC', Sym('variable_cross.sync'))
    a.long('TEAM_W_SET', TEAM_W_SET)
    return a


def code_team_end():
    """team_end_ck_all, but not for a side in Variable Cross: its partners stay in when
    they land and stand (team_end_ck sends a partner standing on the ground out)."""
    a = Asm(0x8C000000)
    push(a, 14, 13)
    a.movl(14, 'VS')
    a.w(0x60E0)                # mov.b @r14,r0         vs_st
    a.w(0x600C)                # extu.b r0,r0
    a.w(0xE205)
    a.w(0x3023)                # cmp/ge r2,r0          VS_END_WAIT or after
    a.bt('done')
    a.w(0xED00)                # mov #0,r13            side
    a.label('side')
    side_state(a, 13, 1)
    a.w(0x6011)                # mov.w @r1,r0          the time
    a.w(0x2008)
    a.bf('skip')               # in Variable Cross
    a.w(0x60D3)                # mov r13,r0
    a.w(0x4008)                # x4
    a.w(0x6103)
    a.w(0x300C)                # x8
    a.w(0x301C)                # x12
    a.w(0x66E3)                # mov r14,r6
    a.w(0x360C)                # add r0,r6
    a.w(0x7618)                # add #24,r6            team_w[side]
    a.w(0x5561)                # mov.l @(4,r6),r5
    a.w(0x6462)                # mov.l @r6,r4
    a.movl(1, 'TEAM_END_CK')
    a.w(0x410B)
    a.w(0x5662)                #  mov.l @(8,r6),r6
    a.label('skip')
    a.w(0x7D01)                # add #1,r13
    a.w(0x60D3)
    a.w(0x8802)                # cmp/eq #2,r0
    a.bf('side')
    a.label('done')
    pop_rts(a, 14, 13)
    a.long('VS', VS)
    a.long('STATE', Sym('variable_cross.state'))
    a.long('TEAM_END_CK', TEAM_END_CK)
    return a


def code_sync():
    """r4 = a character: its meter level, unk_212, and sending out a partner marked to leave."""
    a = Asm(0x8C000000)
    push(a, 14, 13)
    a.w(0x6E43)                # mov r4,r14
    real_level(a, 14)
    slot_of(a, 14, 0)
    a.movl(1, 'SAVED')
    a.w(0x021C)                # mov.b @(r0,r1),r2     a team_no still kept?
    a.w(0x622C)
    a.w(0xE3FF)
    a.w(0x633C)
    a.w(0x3230)
    a.bt('none_kept')
    a.w(0x0134)                # none kept now
    a.w(0x6303)                # mov r0,r3
    a.movw(0, 'K411')
    a.w(0x0E24)                # team_no back
    a.w(0x6033)                # mov r3,r0
    a.label('none_kept')
    a.movl(13, 'MEMBER')
    a.w(0x3D0C)                # add r0,r13            its byte
    a.w(0x62D0)                # mov.b @r13,r2         member
    a.w(0x63E0)                # mov.b @r14,r3         be_flag
    a.w(0x2228)                # tst r2,r2
    a.bt('as_team')
    a.w(0x2338)                # tst r3,r3
    a.bf('in')
    a.w(0xE200)
    a.w(0x2D20)                # mov.b r2,@r13         out of the fight: done
    bra(a, 'as_team')
    a.w(0x0009)
    a.label('in')
    a.w(0x6023)                # mov r2,r0
    a.w(0x8801)                # cmp/eq #1,r0
    a.bf('leave')
    a.movw(0, 'K212')
    a.w(0xE100)
    a.w(0x0E14)                # unk_212 = 0: as the point
    bra(a, 'ret')
    a.w(0x0009)
    a.label('leave')
    a.movw(0, 'K420')
    a.w(0x01ED)                # mov.w @(r0,r14),r1    vital_new
    a.w(0x4115)                # cmp/pl r1
    a.bf('as_team')            # knocked out: the game takes it off
    a.w(0x84E5)                # mov.b @(5,r14),r0     routine_1
    a.w(0x2008)
    a.bf('as_team')
    a.movw(0, 'K1A0')
    a.w(0x00EC)                # hit_stop
    a.w(0x2008)
    a.bf('as_team')
    a.movw(0, 'K1D0')
    a.w(0x00EC)                # act_st
    a.w(0x600C)
    a.w(0x881C)                # cmp/eq #28,r0         already going
    a.bt('as_team')
    a.w(0x8800 | N_SUPER)      # in a hyper combo: when it's done
    a.bt('as_team')
    a.movl(1, 'ACT_ST_SET')
    a.w(0x64E3)
    a.w(0x410B)
    a.w(0xE500 | N_CHANGE)
    a.w(0xE000)
    a.w(0x80E6)                # routine_2
    a.w(0x80E7)                # routine_3
    a.movw(0, 'K256')
    a.w(0xE102)
    a.w(0x0E14)                # change_type = 2: out
    a.label('as_team')
    a.movw(0, 'K411')
    a.w(0x01EC)                # team_no
    a.movw(0, 'K212')
    a.w(0x0E14)                # unk_212 = team_no
    a.label('ret')
    pop_rts(a, 14, 13)
    for k in ('K212', 'K420', 'K1A0', 'K1D0', 'K256', 'K411', 'K40C'):
        a.word(k, int(k[1:], 16))
    a.long('LEVELS', VS + 0x5A)
    a.long('MEMBER', Sym('variable_cross.member'))
    a.long('SAVED', Sym('variable_cross.saved'))
    a.long('ACT_ST_SET', ACT_ST_SET)
    return a


def code_end():
    """r4 = the side: the called partner becomes the point; the rest leave."""
    a = Asm(0x8C000000)
    push(a, 14, 13, 12, 11, 10)
    a.w(0x6D43)                # mov r4,r13            side
    side_state(a, 13, 12)
    a.w(0x5BC1)                # mov.l @(4,r12),r11    the point
    a.w(0x5EC2)                # mov.l @(8,r12),r14    the called partner
    slot_of(a, 14, 0)
    a.movl(10, 'MEMBER')
    a.w(0x01AC)                # mov.b @(r0,r10),r1    its member byte
    a.w(0x6013)
    a.w(0x8801)
    a.bf('rest')               # not in it any more
    a.w(0x60E0)                # mov.b @r14,r0         be_flag
    a.w(0x2008)
    a.bt('rest')
    a.movw(0, 'K420')
    a.w(0x01ED)
    a.w(0x4115)
    a.bf('rest')               # knocked out
    a.movw(0, 'K411')
    a.w(0x02BC)                # mov.b @(r0,r11),r2    the point's team_no
    a.w(0x2228)
    a.bf('rest')               # the point isn't the point any more
    a.w(0x01EC)                # mov.b @(r0,r14),r1    the partner's
    a.w(0x0E24)                # partner: team_no = 0
    a.w(0x0B14)                # point: the partner's
    slot_of(a, 14, 0)
    a.w(0xE100)
    a.w(0x0A14)                # mov.b r1,@(r0,r10)    the new point: no member
    a.w(0x60B0)                # mov.b @r11,r0         the old point's be_flag
    a.w(0x2008)
    a.bt('rest')
    a.movw(0, 'K420')
    a.w(0x01BD)
    a.w(0x4115)
    a.bf('rest')
    slot_of(a, 11, 0)
    a.w(0xE102)
    a.w(0x0A14)                # the old point: leave
    a.label('rest')            # every other partner of the side leaves
    a.movl(14, 'PL_WORK')
    a.w(0xEC06)                # mov #6,r12
    a.label('each')
    a.w(0x84E2)                # mov.b @(2,r14),r0     pl_no
    a.w(0xC901)
    a.w(0x30D0)                # cmp/eq r13,r0
    a.bf('skip')
    a.movw(0, 'K248')
    a.w(0xE100)
    a.w(0x0E14)                # hyper_stop_flag = 0
    slot_of(a, 14, 0)
    a.w(0x01AC)                # mov.b @(r0,r10),r1
    a.w(0x6213)                # mov r1,r2
    a.w(0xE101)
    a.w(0x3210)                # cmp/eq r1,r2
    a.bf('skip')
    a.w(0xE102)
    a.w(0x0A14)                # leave
    a.label('skip')
    a.movw(0, 'KSIZE')
    a.w(0x3E0C)
    a.w(0x4C10)                # dt r12
    a.bf('each')
    a.movl(1, 'TEAM_W_SET')
    a.w(0x410B)
    a.w(0x0009)
    pop_rts(a, 14, 13, 12, 11, 10)
    for k in ('K420', 'K411', 'K248'):
        a.word(k, int(k[1:], 16))
    a.word('KSIZE', PL_SIZE)
    a.long('STATE', Sym('variable_cross.state'))
    a.long('MEMBER', Sym('variable_cross.member'))
    a.long('PL_WORK', PL_WORK)
    a.long('TEAM_W_SET', TEAM_W_SET)
    return a


def avail(a, reg, fail):
    """Branch to `fail` unless the partner in rN is free to come in (uses r0, r1)."""
    a.w(0x6100 | reg << 4)     # mov.b @rN,r1          be_flag
    a.w(0x2118)
    a.bf(fail)
    a.movw(0, 'K420')
    a.w(0x010D | reg << 4)     # mov.w @(r0,rN),r1     vital_new
    a.w(0x4115)
    a.bf(fail)
    a.movw(0, 'K2A0')
    a.w(0x010D | reg << 4)     # vital_red_wait
    a.w(0x2118)
    a.bf(fail)


def bit_of(a, reg, dst):
    """rdst = 1 << (work_no / 2) of the character in rN (uses r0, r1)."""
    a.movw(0, 'K1A4')
    a.w(0x000C | reg << 4)     # mov.b @(r0,rN),r0     work_no
    a.w(0x600C)
    a.w(0x4001)                # shlr r0
    a.w(0x6103)                # mov r0,r1
    a.w(0xE001)
    a.w(0x401D)                # shld r1,r0
    if dst != 0:
        a.w(0x6003 | dst << 8)


def code_activate():
    """r4 = the point, in its command check: the command; if it is done, the cost, the
    flash and the freeze with the portraits, and r0 = 1 (else 0). The partners come in
    when the freeze ends (`variable_cross.flash`)."""
    a = Asm(0x8C000000)
    push(a, 14, 13, 12, 11, 10)
    a.w(0x6E43)                # mov r4,r14
    slot_of(a, 14, 0)
    a.w(0x4008)
    a.w(0x4000)                # x8
    a.movl(6, 'COM')
    a.w(0x360C)                # add r0,r6             its command work
    a.movl(1, 'COM_NML_CK')
    mova(a, 'REC')
    a.w(0x6503)                # mov r0,r5
    a.w(0x410B)
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x600C)
    a.w(0x2008)
    a.bt('out_far')
    a.movw(0, 'K525')
    a.w(0x00EC)                # cpu_flag
    a.w(0x2008)
    a.bf('out_far')
    a.movl(1, 'VS')
    a.w(0x6010)                # mov.b @r1,r0          vs_st
    a.w(0x8804)                # cmp/eq #4,r0          VS_FIGHT
    a.bf('out_far')
    a.w(0x84E5)                # routine_1
    a.w(0x2008)
    a.bf('out_far')
    a.movw(0, 'K1F1')
    a.w(0x00EC)                # team_ng_timer
    a.w(0x2008)
    a.bf('out_far')
    a.movw(0, 'K1F9')
    a.w(0x00EC)                # pl_stance
    a.w(0x8800 | STANCE_AIR)
    a.bt('out_far')            # on the ground only, as a team hyper combo
    a.movw(0, 'K1D0')
    a.w(0x00EC)                # act_st
    a.w(0x600C)
    a.w(0x8800 | N_GUARD)
    a.bt('out_far')
    a.w(0x8800 | N_AIR_GUARD)
    a.bt('out_far')
    a.w(0x84E2)                # pl_no
    a.w(0xC901)
    a.movl(1, 'VS')
    a.w(0x7134)                # add #0x34,r1          be_cnt
    a.w(0x001C)                # mov.b @(r0,r1),r0
    a.w(0xE101)
    a.w(0x3017)                # cmp/gt r1,r0          a partner on the screen
    a.bt('out_far')
    a.w(0x84E2)                # pl_no
    a.w(0xC901)
    a.w(0xCA01)                # xor #1,r0             the other side
    a.w(0x4008)                # x4
    a.w(0x6103)
    a.w(0x300C)                # x8
    a.w(0x301C)                # x12
    a.movl(1, 'VS')
    a.w(0x7118)                # add #24,r1
    a.w(0x310C)                # add r0,r1             its team_w
    a.w(0xE203)
    a.label('dm')
    a.w(0x6316)                # mov.l @r1+,r3
    a.movw(0, 'K277')
    a.w(0x003C)                # mov.b @(r0,r3),r0     assist_dm_cnt: no partner can be called
    a.w(0x2008)
    a.bf('out_far')
    a.w(0x4210)                # dt r2
    a.bf('dm')
    a.movl(1, 'SP_OK_CK')
    a.w(0x410B)
    a.w(0x64E3)
    a.w(0x600C)
    a.w(0x2008)
    a.bf('go')
    a.label('out_far')
    bra(a, 'out')
    a.w(0x0009)
    a.label('go')
    a.w(0x84E2)                # pl_no
    a.w(0xC901)
    a.w(0x4008)                # x4
    a.w(0x6103)
    a.w(0x300C)                # x8
    a.w(0x301C)                # x12
    a.movl(13, 'VS')
    a.w(0x7D18)                # add #24,r13
    a.w(0x3D0C)                # r13 = the side's team_w
    a.w(0x5BD1)                # mov.l @(4,r13),r11    partner 1
    a.w(0x5CD2)                # mov.l @(8,r13),r12    partner 2
    a.movw(0, 'K40C')
    a.w(0x01EE)
    a.w(0x6A10)                # mov.b @r1,r10         the level
    a.movw(0, 'K340')
    a.w(0x01ED)                # mov.w @(r0,r14),r1    held
    a.movw(2, 'K90')
    a.w(0x2129)                # and r2,r1
    a.w(0x6D13)                # mov r1,r13            held (r13 is free now)
    a.w(0x3120)                # cmp/eq r2,r1          both?
    a.bf('one')
    a.w(0xE000 | COST_BOTH)    # mov #COST_BOTH,r0
    a.w(0x3A03)                # cmp/ge r0,r10
    a.bf('one')
    avail(a, 11, 'one')
    avail(a, 12, 'one')
    bra(a, 'pay')
    a.w(0xED00 | COST_BOTH)    #  mov #COST_BOTH,r13   the cost
    a.label('one')
    a.w(0x60D3)                # mov r13,r0            held
    a.w(0xC880)                # tst #0x80,r0          assist 1?
    a.bf('first')
    a.w(0x60B3)                # mov r11,r0            assist 2: swap
    a.w(0x6BC3)                # mov r12,r11
    a.w(0x6C03)                # mov r0,r12
    a.label('first')           # r11 the one called, r12 the other
    avail(a, 11, 'other')
    bra(a, 'single')
    a.w(0x0009)
    a.label('other')
    avail(a, 12, 'out')
    a.w(0x6BC3)                # mov r12,r11
    a.label('single')
    a.w(0xEC00)                # r12 = none
    a.w(0xE000 | COST_ONE)
    a.w(0x3A03)                # cmp/ge r0,r10         the levels for one
    a.bf('out')
    a.w(0xED00 | COST_ONE)     # the cost
    a.label('pay')
    a.movl(1, 'PL_GAUGE_SUB')
    a.w(0x64E3)
    a.w(0x410B)
    a.w(0x65D3)                #  mov r13,r5           the levels
    # the portraits (pl_pic_set reads these): the point and the one called
    bit_of(a, 14, 10)
    bit_of(a, 11, 0)
    a.w(0x2A0B)                # or r0,r10
    a.movw(0, 'K329')
    a.w(0x0EA4)                # mov.b r10,@(r0,r14)   hyper_team_bit
    a.w(0xE102)
    a.w(0x2CC8)                # tst r12,r12
    a.bt('cnt')
    a.w(0xE103)                # 3 with both (the sound)
    a.label('cnt')
    a.movw(0, 'K259')
    a.w(0x0E14)                # v_combi_cnt
    # a team hyper combo's start: pl_hyper_start with team_type 4 (its flash, the
    # background, the freeze, the portraits); team_type and change_req put back
    a.movw(0, 'K255')
    a.w(0x0AEC)                # mov.b @(r0,r14),r10   team_type, kept
    a.w(0xE104)
    a.w(0x0E14)                # team_type = 4
    a.movl(1, 'PL_HYPER_START')
    mova(a, 'OFS')
    a.w(0x6503)                # mov r0,r5
    a.w(0x64E3)
    a.w(0x410B)
    a.w(0xE600)                #  mov #0,r6
    a.movw(0, 'K255')
    a.w(0x0EA4)                # team_type back
    a.movw(0, 'K254')
    a.w(0xE100)
    a.w(0x0E14)                # change_req = 0
    a.w(0x2CC8)                # tst r12,r12
    a.bt('stop')
    # the second partner's portrait on the other side of the screen, where it comes in
    bit_of(a, 12, 0)
    a.w(0x6103)
    a.movw(0, 'K329')
    a.w(0x0E14)                # hyper_team_bit = it alone
    a.movw(0, 'K259')
    a.w(0xE102)
    a.w(0x0E14)                # v_combi_cnt = 2 (the layout for one beside one)
    for k in range(2):
        a.movw(0, 'K130')
        a.w(0x01ED)            # mov.w @(r0,r14),r1    disp_dir
        a.w(0xE301)
        a.w(0x213A)            # xor r3,r1
        a.w(0x0E15)            # mov.w r1,@(r0,r14)    the other way (then back)
        if k == 0:
            a.movl(1, 'PL_PIC_SET')
            a.w(0x64E3)
            a.w(0x410B)
            a.w(0xE501)        #  mov #1,r5
    a.label('stop')
    a.movl(1, 'HYPER_STOP_SET')
    a.w(0x410B)                # the freeze, if the flash had no room for its effect
    a.w(0x64E3)
    a.w(0xE100)
    a.movw(0, 'K24A')
    a.w(0x0E15)                # assist_timer = 0
    a.movw(0, 'K25A')
    a.w(0x0E15)                # change_timer = 0
    a.w(0x84E2)                # pl_no
    a.w(0xC901)
    a.w(0x4008)
    a.w(0x4008)
    a.movl(1, 'STATE')
    a.w(0x310C)                # add r0,r1
    a.w(0xE000 | FREEZE + 1)
    a.w(0x8012)                # mov.b r0,@(2,r1)      the freeze
    a.w(0x11E1)                # mov.l r14,@(4,r1)     the point
    a.w(0x11B2)                # mov.l r11,@(8,r1)     the one called
    a.w(0x11C3)                # mov.l r12,@(12,r1)    the other, or 0
    bra(a, 'fin')
    a.w(0xE001)                #  r0 = 1
    a.label('out')
    a.w(0xE000)
    a.label('fin')
    pop_rts(a, 14, 13, 12, 11, 10)
    for k in ('K525', 'K1F1', 'K1F9', 'K1D0', 'K277', 'K40C', 'K340', 'K420', 'K2A0',
              'K1A4', 'K329', 'K259', 'K255', 'K254', 'K130', 'K24A', 'K25A'):
        a.word(k, int(k[1:], 16))
    a.word('K90', KEY_ASSIST)
    a.long('COM', Sym('variable_cross.com'))
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('VS', VS)
    a.long('SP_OK_CK', SP_OK_CK)
    a.long('PL_GAUGE_SUB', GAUGE_SUB)
    a.long('PL_HYPER_START', PL_HYPER_START)
    a.long('PL_PIC_SET', PL_PIC_SET)
    a.long('HYPER_STOP_SET', HYPER_STOP_SET)
    a.long('STATE', Sym('variable_cross.state'))
    a.long('OFS', f32(0))
    for v in (64 * DOT_Y, 0):
        a.items.append(('long', f32(v)))
    a.label('REC')
    for v in REC:
        a.w(v)
    return a


def code_flash():
    """r4 = a side whose freeze is under way (state +2): on its first frame the point's
    act_st is kept and set to N_SUPER, which holds the game's hyper stop
    (pl_hyper_stop_ck) while the point stands still; at its end act_st back, the stop
    let go, the time and its gauge, and the partners in."""
    a = Asm(0x8C000000)
    push(a, 14, 13, 12)
    a.w(0x6D43)                # mov r4,r13
    side_state(a, 13, 12)
    a.w(0x5EC1)                # mov.l @(4,r12),r14    the point
    a.w(0x84C2)                # mov.b @(2,r12),r0     the freeze
    a.w(0x600C)
    a.w(0x8800 | FREEZE + 1)
    a.bf('count')
    a.movw(0, 'K1D0')
    a.w(0x01EC)                # mov.b @(r0,r14),r1    act_st
    a.w(0x6013)
    a.w(0x80C3)                # mov.b r0,@(3,r12)     kept
    a.movw(0, 'K1D0')
    a.w(0xE100 | N_SUPER)
    a.w(0x0E14)                # act_st = N_SUPER
    a.movw(0, 'K249')
    a.w(0xE164)                # mov #100,r1
    a.w(0x0E14)                # hyper_stop_timer: longer than the freeze
    a.w(0xE000 | FREEZE + 1)
    a.label('count')
    a.w(0x70FF)                # add #-1,r0
    a.w(0x80C2)                # mov.b r0,@(2,r12)
    a.w(0x2008)
    a.bf('ret')
    a.w(0x84C3)                # mov.b @(3,r12),r0
    a.w(0x6103)
    a.movw(0, 'K1D0')
    a.w(0x0E14)                # act_st back
    a.movw(0, 'K249')
    a.w(0xE101)
    a.w(0x0E14)                # hyper_stop_timer = 1: the stop ends next frame
    a.movw(0, 'KDUR')
    a.w(0x2C01)                # mov.w r0,@r12         the time
    a.w(0x65C3)                # mov r12,r5            &the time
    a.movl(3, 'TIMER_GAUGE_SET')
    a.w(0x64E3)                # the point's timer gauge
    a.w(0x430B)
    a.w(0xE600 | GAUGE_COLOUR)
    a.movl(1, 'ENTER')
    a.w(0x54C2)                # mov.l @(8,r12),r4     the one called
    a.w(0x66E3)                # mov r14,r6            beside the point
    a.w(0x410B)
    a.w(0xE500)                #  mov #0,r5
    a.w(0x54C3)                # mov.l @(12,r12),r4    the other
    a.w(0x2448)
    a.bt('ret')
    a.movl(1, 'ENTER')
    a.w(0x66E3)
    a.w(0x410B)
    a.w(0xE501)                #  from the far edge
    a.label('ret')
    pop_rts(a, 14, 13, 12)
    for k in ('K1D0', 'K249'):
        a.word(k, int(k[1:], 16))
    a.word('KDUR', DURATION)
    a.long('STATE', Sym('variable_cross.state'))
    a.long('TIMER_GAUGE_SET', TIMER_GAUGE_SET)
    a.long('ENTER', Sym('variable_cross.enter'))
    return a


def code_stop():
    """game_stop_ck, the same for the points and for the partners in Variable Cross:
    the hyper stop of each (hyper_stop_flag +0x248) counted down (pl_hyper_stop_ck),
    and if one ended, each that was stopping let go (pl_hyper_stop_clr); the stop
    as it was this frame returned."""
    a = Asm(0x8C000000)
    push(a, 14, 13, 12, 11, 10)
    a.movl(11, 'MEMBER')
    a.w(0xEC00)                # r12 = the stop
    a.w(0xEA00)                # r10 = the stop after
    n = [0]

    def each(body):
        n[0] += 1
        top, skip = f'top{n[0]}', f'skip{n[0]}'
        a.movl(14, 'PL_WORK')
        a.w(0xED06)            # mov #6,r13
        a.label(top)
        a.movw(0, 'K411')
        a.w(0x00EC)            # mov.b @(r0,r14),r0    team_no
        a.w(0x2008)
        a.bt(top + 'y')        # a point
        slot_of(a, 14, 0)
        a.w(0x00BC)            # mov.b @(r0,r11),r0    member
        a.w(0x8801)
        a.bf(skip)             # nor in Variable Cross
        a.label(top + 'y')
        body(skip)
        a.label(skip)
        a.movw(0, 'KSIZE')
        a.w(0x3E0C)
        a.w(0x4D10)            # dt r13
        a.bf(top)

    def flag(skip, dst):
        a.movw(0, 'K248')
        a.w(0x01EC)            # mov.b @(r0,r14),r1
        a.w(0x611C)
        a.w(0x201B | dst << 8) # or r1,rdst

    def tick(skip):
        a.movw(0, 'K248')
        a.w(0x00EC)
        a.w(0x2008)
        a.bt(skip)
        a.movl(1, 'STOP_CK')
        a.w(0x410B)
        a.w(0x64E3)

    def clr(skip):
        a.w(0x84E2)            # pl_no
        a.w(0xC901)
        a.w(0xE101)
        a.w(0x410D)            # shld r0,r1
        a.w(0x21C8)            # tst r12,r1
        a.bt(skip)
        a.movl(1, 'STOP_CLR')
        a.w(0x410B)
        a.w(0x64E3)

    each(lambda k: flag(k, 12))
    each(tick)
    each(lambda k: flag(k, 10))
    a.w(0x3CA0)                # cmp/eq r10,r12
    a.bt('done')
    each(clr)
    a.label('done')
    a.w(0x60C3)                # mov r12,r0
    pop_rts(a, 14, 13, 12, 11, 10)
    a.word('K411', 0x411)
    a.word('K248', 0x248)
    a.word('KSIZE', PL_SIZE)
    a.long('MEMBER', Sym('variable_cross.member'))
    a.long('PL_WORK', PL_WORK)
    a.long('STOP_CK', PL_HYPER_STOP_CK)
    a.long('STOP_CLR', PL_HYPER_STOP_CLR)
    return a


def code_combi():
    """pl_v_combi_ck(r4), the first of every command check: nothing on a side in Variable
    Cross or its freeze; else the Variable Cross command, before the team hyper combo
    and the partner calls; else pl_v_combi_ck as it was (`variable_cross.combi_old`)."""
    a = Asm(0x8C000000)
    push(a, 14)
    a.w(0x6E43)                # mov r4,r14
    a.w(0x84E2)                # pl_no
    a.w(0xC901)
    a.w(0x4008)
    a.w(0x4008)
    a.movl(1, 'STATE')
    a.w(0x310C)
    a.w(0x6011)                # mov.w @r1,r0          the time
    a.w(0x2008)
    a.bf('none')
    a.w(0x8412)                # mov.b @(2,r1),r0      the freeze
    a.w(0x2008)
    a.bf('none')
    a.movl(1, 'ACTIVATE')
    a.w(0x410B)
    a.w(0x64E3)
    a.w(0x2008)
    a.bf('fin')                # done: r0 = 1
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.movl(1, 'OLD')
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)
    a.label('none')
    a.w(0xE000)
    a.label('fin')
    pop_rts(a, 14)
    a.long('STATE', Sym('variable_cross.state'))
    a.long('ACTIVATE', Sym('variable_cross.activate'))
    a.long('OLD', Sym('variable_cross.combi_old'))
    return a


def code_combi_old():
    """pl_v_combi_ck's first instructions, put over by the jump, then the rest of it."""
    a = Asm(0x8C000000)
    for r in (14, 13, 12, 11, 10):
        a.w(0x2F06 | r << 4)
    a.w(0x4F22)
    a.movl(1, 'BACK')
    a.w(0x412B)
    a.w(0x0009)
    a.long('BACK', V_COMBI_CK + 12)
    return a


def code_enter():
    """r4 = a partner, r5 = 0 (just behind the point, r6) or 1 (from the far edge): it
    jumps in, keeping its team_no."""
    a = Asm(0x8C000000)
    push(a, 14, 13, 12)
    a.w(0x6E43)                # mov r4,r14
    a.w(0x6D53)                # mov r5,r13
    a.w(0x6C63)                # mov r6,r12
    slot_of(a, 14, 0)
    a.movl(1, 'MEMBER')
    a.w(0xE201)
    a.w(0x0124)                # mov.b r2,@(r0,r1)     member = 1
    a.w(0xE101)
    a.w(0x2E10)                # mov.b r1,@r14         be_flag = 1
    a.movw(0, 'K12C')
    a.w(0x0E14)                # disp_flag = 1
    a.movw(0, 'K255')
    a.w(0xE202)
    a.w(0x0E24)                # team_type = 2
    a.movw(0, 'K212')
    a.w(0xE200)
    a.w(0x0E24)                # unk_212 = 0
    mova_l = 'FLOATS'
    a.w(0x2DD8)                # tst r13,r13
    a.bf('edge')
    a.w(0xE034)
    a.w(0xF0C6)                # fmov.s @(r0,r12),fr0  the point's pos.x
    mova(a, 'NEAR')
    a.w(0xF108)                # fmov.s @r0,fr1
    a.movw(0, 'K1D2')
    a.w(0x00CC)                # mov.b @(r0,r12),r0    its pl_dir: 1 facing right
    a.w(0x2008)
    a.bt('behind')
    a.w(0xF14D)                # fneg fr1              behind it is to the left
    a.label('behind')
    a.w(0xF010)                # fadd fr1,fr0
    bra(a, 'setx')
    a.w(0x0009)
    a.label('edge')
    a.movw(0, 'K20C')
    a.w(0x01EE)                # target_w
    a.movw(0, 'K1D2')
    a.w(0x001C)                # mov.b @(r0,r1),r0     its pl_dir
    a.w(0xCA01)                # xor #1,r0             the edge behind the opponent
    a.w(0xC901)
    a.movl(1, 'SCR')
    mova_l = 'FLOATS'
    a.w(0x2008)
    a.bt('left')
    a.movw(0, 'K8C')
    a.w(0xF016)                # fmov.s @(r0,r1),fr0   scr_right
    mova(a, mova_l)
    a.w(0xF108)                # fmov.s @r0,fr1        DOT_X(80)
    a.w(0xF010)                # fadd fr1,fr0
    bra(a, 'setx')
    a.w(0x0009)
    a.label('left')
    a.movw(0, 'K88')
    a.w(0xF016)                # scr_left
    mova(a, mova_l)
    a.w(0xF108)
    a.w(0xF011)                # fsub fr1,fr0
    a.label('setx')
    a.w(0xE034)
    a.w(0xFE07)                # pos.x
    a.movw(0, 'K41C')
    a.w(0x01EE)
    a.w(0xE038)
    a.w(0x0E16)                # pos.y = ground_y
    a.movl(1, 'PL_DIR_SET')
    a.w(0x410B)
    a.w(0x64E3)
    mova(a, mova_l)
    a.w(0x6303)                # mov r0,r3             the floats
    a.w(0xE038)
    a.w(0xF0E6)                # fmov.s @(r0,r14),fr0  pos.y
    a.w(0x7304)
    a.w(0xF138)                # fmov.s @r3,fr1        DOT_Y(192)
    a.w(0xF010)
    a.w(0xFE07)                # pos.y += it
    a.w(0x7304)
    a.w(0x6232)                # mov.l @r3,r2          spd.y
    a.w(0xE060)
    a.w(0x0E26)
    a.w(0x7304)
    a.w(0x6232)                # acc.y
    a.w(0xE06C)
    a.w(0x0E26)
    a.w(0x7304)
    a.w(0xF038)                # spd.x
    a.w(0x2DD8)                # tst r13,r13
    a.bf('drift')
    a.w(0xF08D)                # fldi0 fr0             beside the point: straight down
    a.label('drift')
    a.movw(0, 'K1D2')
    a.w(0x00EC)                # pl_dir
    a.w(0x2008)
    a.bf('right')
    a.w(0xF04D)                # fneg fr0
    a.label('right')
    a.w(0xE05C)
    a.w(0xFE07)                # spd.x
    a.w(0xE100)
    a.w(0xE068)
    a.w(0x0E16)                # acc.x = 0
    a.w(0xE001)
    a.w(0x80E4)                # routine_0 = PL_FIGHT
    a.w(0xE000)
    a.w(0x80E5)                # routine_1 = PL_NORM
    a.movl(1, 'ACT_ST_SET')
    a.w(0x64E3)
    a.w(0x410B)
    a.w(0xE500 | N_JUMP_AIR)
    a.w(0xE001)
    a.w(0x80E6)                # routine_2 = 1
    a.w(0x80E7)                # routine_3 = 1
    for off, v in ((0x1D6, 0x11), (0x1D4, 0), (0x1D5, 1), (0x1D9, 4), (0x1F9, 2),
                   (0x1F4, 18), (0x1F2, 22), (0x1EB, 30), (0x1D3, 0)):
        a.movw(0, f'K{off:X}')
        a.w(0xE100 | v)
        a.w(0x0E14)
    a.movl(1, 'PL_CHAR_SET')
    a.w(0x64E3)
    a.w(0xE501)                # Char_Jump
    a.w(0x410B)
    a.w(0xE60A)                #  10
    a.movl(1, 'PL_COLOR_SET')
    a.w(0x64E3)
    a.w(0x410B)
    a.w(0xE501)
    pop_rts(a, 14, 13, 12)
    for k in ('K12C', 'K255', 'K212', 'K20C', 'K1D2', 'K8C', 'K88', 'K41C',
              'K1D6', 'K1D4', 'K1D5', 'K1D9', 'K1F9', 'K1F4', 'K1F2', 'K1EB', 'K1D3'):
        a.word(k, int(k[1:], 16))
    a.long('MEMBER', Sym('variable_cross.member'))
    a.long('SCR', SCR)
    a.long('PL_DIR_SET', PL_DIR_SET)
    a.long('ACT_ST_SET', ACT_ST_SET)
    a.long('PL_CHAR_SET', PL_CHAR_SET)
    a.long('PL_COLOR_SET', PL_COLOR_SET)
    a.long('NEAR', f32(NEAR * DOT_X))
    a.long('FLOATS', f32(80 * DOT_X))
    for v in (192 * DOT_Y, -4 * DOT_Y, -0.375 * DOT_Y, 8 * DOT_X):
        a.items.append(('long', f32(v)))
    return a


HEADER = '''# Variable Cross (Marvelous Mayhem). Generated by tools/variable_cross.py; edit that, not this file.
#
# Down, down-back, back + an assist (2 levels; both assists, 4): the partner (or
# both) jumps in and fights beside the point from the same controller for 10
# seconds, the background flashing and hyper combos free; then the partner called
# stays in as the point. A timer gauge shows the time left. It starts with a team
# hyper combo's flash and freeze, on the ground only. See tools/variable_cross.py
# for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    at = lambda a, n=4: d[a - LOAD:a - LOAD + n]
    u32 = lambda a: struct.unpack('<I', at(a))[0]
    assert u32(EM_LIT) == EM_PLAY and at(EM_BT, 2).hex() == '0289'
    assert u32(BACK_LIT) == ARMOR_BACK_MOVE
    assert u32(PUSH_LIT) == PL_PUSH_CK and at(GAUGE_SUB, 12).hex(' ') == GAUGE_SUB_OLD
    assert at(TEAM_END_CK_ALL, 10).hex(' ') == TEAM_END_OLD and TEAM_END_CK_ALL % 4 == 2
    assert at(V_COMBI_CK, 12).hex(' ') == V_COMBI_OLD and V_COMBI_CK % 4 == 0
    assert at(GAME_STOP_CK, 12).hex(' ') == GAME_STOP_OLD and GAME_STOP_CK % 4 == 0
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    for addr, note in GATES:
        assert struct.unpack('<H', at(addr, 2))[0] == TEAM_NO, hex(addr)
        L.append(caves.edit_line(addr, at(addr, 2), f'{SHADOW & 0xFF:02x} {SHADOW >> 8:02x}',
                                 note + ': team_no -> unk_212'))
    L += [caves.edit_line(EM_BT, at(EM_BT, 2), '09 00', 'every character goes through the em_play call'),
          caves.edit_line(EM_LIT, at(EM_LIT), '{variable_cross.start}', 'em_play -> unk_212, delay_flag, then em_play'),
          caves.edit_line(PUSH_LIT, at(PUSH_LIT), '{variable_cross.frame}', 'pl_push_ck -> it, then Variable Cross'),
          caves.edit_line(BACK_LIT, at(BACK_LIT), '{variable_cross.back}', "armor_back_move -> it, then a partner's team_no back"),
          caves.edit_line(GAUGE_SUB, at(GAUGE_SUB, 12), '01 d0 2b 40 09 00 09 00 {variable_cross.gauge}',
                          'pl_gauge_sub -> free in Variable Cross, else as it was'),
          caves.edit_line(TEAM_END_CK_ALL, at(TEAM_END_CK_ALL, 10), '01 d0 2b 40 09 00 {variable_cross.team_end}',
                          'team_end_ck_all -> the same, but not for a side in Variable Cross'),
          caves.edit_line(GAME_STOP_CK, at(GAME_STOP_CK, 12), '01 d0 2b 40 09 00 09 00 {variable_cross.stop}',
                          "game_stop_ck -> the same, with Variable Cross's partners"),
          caves.edit_line(V_COMBI_CK, at(V_COMBI_CK, 12), '01 d0 2b 40 09 00 09 00 {variable_cross.combi}',
                          'pl_v_combi_ck -> the Variable Cross command first, else as it was'),
          '', '# The code and its state: pieces the build places in free space (tools/caves.py).']
    total = 0
    for name, fn, note in (
            ('start', code_start, "each character's frame start: unk_212, no delayed hyper; em_play"),
            ('back', code_back, "after armor_back_move: a partner's team_no back"),
            ('gauge', code_gauge, 'pl_gauge_sub, free in Variable Cross'),
            ('team_end', code_team_end, 'team_end_ck_all, skipping a side in Variable Cross'),
            ('frame', code_frame, 'after pl_push_ck: the time, the background, the end, the command'),
            ('sync', code_sync, 'a character: unk_212, and a partner leaving'),
            ('end', code_end, 'the end: the called partner on point, the others out'),
            ('stop', code_stop, "game_stop_ck, with Variable Cross's partners"),
            ('combi', code_combi, 'pl_v_combi_ck: the Variable Cross command first'),
            ('combi_old', code_combi_old, "pl_v_combi_ck's first instructions, then the rest"),
            ('activate', code_activate, 'the command, the cost, the flash and freeze'),
            ('flash', code_flash, 'the freeze, then the time and the partners in'),
            ('enter', code_enter, 'a partner jumps in')):
        a = fn()
        c = a.build()
        L += caves.piece_lines('variable_cross.' + name, c, a.relocs, note=note)
        total += len(c)
    L += caves.piece_lines('variable_cross.state', bytes(32),
                           note='by side: the time left (s16), the freeze (+2), act_st kept (+3), the point, the partner called, the other or 0')
    L += caves.piece_lines('variable_cross.zero', bytes(4),
                           note="the meter level a side's characters read while its time waits at its end")
    L += caves.piece_lines('variable_cross.member', bytes(16),
                           note='by slot (char >> 9 & 15): 1 a partner in it, 2 leaving')
    L += caves.piece_lines('variable_cross.saved', b'\xff' * 16,
                           note="by slot: a partner's team_no while it is on point for its frame (0xff none)")
    L += caves.piece_lines('variable_cross.com', bytes(128),
                           note="by slot: the command's own command work (8 bytes)")
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({total} bytes of code)')


if __name__ == '__main__':
    main()
