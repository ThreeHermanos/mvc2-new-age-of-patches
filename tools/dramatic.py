"""Dramatic Battle (Marvelous Mayhem): writes patches/dramatic.patch.

  python tools/dramatic.py [OUT]       (OUT defaults to the patch above)

Down, down-back, back + an assist button spends 1 level of meter: a screen
flash, and that assist's partner (assist 1 the first, assist 2 the second; the
other if that one is out) jumps in and fights beside the point character for
SECONDS seconds. Both play from the same controller (it mirrors the player's
inputs): they walk, jump, block, attack, and do their special moves and hyper
combos. While it lasts the background flashes like Black Hayato's and the
side's hyper combos cost no meter. When the time is up the partner that was
called stays in as the point character and the others hop out, as from a tag.
Both assist buttons together spend 3 levels and bring in both partners for the
same time; the first partner stays in at the end.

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
   own frame a Dramatic Battle partner has team_no 0, the old one kept in
   `dramatic.saved`:
 - `dramatic.start`: the frame routine's call of the computer's input (em_play,
   0x8C05B440, through the literal 0x8C0477F0, now taken by every character:
   its `bt` at 0x8C047790 is a nop), early in the frame: a living partner's
   team_no is kept and set to 0; unk_212 (+0x212, a spare byte the game never
   reads) is set to the result; on a side in Dramatic Battle delay_flag (+0x3F9)
   is cleared, so no delayed hyper combo calls a partner in; then em_play for
   the computer.
 - `dramatic.back`: the frame routine's call of armor_back_move (0x8C057694,
   through the literal 0x8C047C34, the routine's last call) goes here, which
   calls it and then puts the kept team_no back. A frame that returns before it
   is mended by `dramatic.sync`.
 - Code run outside the character's own frame (the opponent's hit checks
   asking whether it may block or be thrown: pl_guard_req_ck and its kin,
   guard_ng_ck, catch_ck, pl_sp_catch_ck; and the damage an assist takes extra:
   dm_calc, dm_freeze_air, dm_curse, dm_red_set) reads team_no through a word in
   its function's literal pool (0x0411); each reads unk_212 instead (GATES).
 - `dramatic.frame`: the players' frame calls pl_push_ck (0x8C04F628) through the
   literal 0x8C043DE8, after the team changes and team_w_set. Here, after it, for
   each side: in Dramatic Battle, the time; the point's hyper background
   (hyper_bg_tm +0x328 = 5, as Black Hayato does) and the screen's colour
   (vs_sys_work.hyper_bg_req +0x76) changing every 4 frames; at its end
   `dramatic.end`. Otherwise `dramatic.activate` on the point. Then
   `dramatic.sync` for each of the six characters, and team_w_set again.
 - `dramatic.activate`: the command (com_nml_ck on REC with a command work of
   its own for each character, `dramatic.com`), by a person, in the fight, with
   nothing stopping a special move (sp_ok_ck, not blocking, team_ng_timer 0) and
   the partners free (vital left, not on screen or waiting). Then the flash and
   the first level (pl_hyper_scr_flash 0x8C050AAA), 2 more for both
   (pl_gauge_sub), the assist calls under way dropped (assist_timer +0x24A,
   change_timer +0x25A), the time, and `dramatic.enter` for each partner.
 - `dramatic.enter`: the partner jumps in from the screen's edge as the next
   character does after a knock-out (change_in), but keeping its team_no; the
   second partner from the other edge.
 - `dramatic.end`: the called partner, still in and standing, swaps team_no with
   the point (team_w_set again), and every other partner of the side is marked
   to leave.
 - `dramatic.sync`: a kept team_no back, unk_212; a partner marked to leave, once it is free (in the
   normal routine, not stopped by a hit), is sent out as after a tag
   (act_st_set(N_CHANGE), change_type 2: it hops off the screen).
 - `dramatic.gauge`: pl_gauge_sub (0x8C056F10) jumps here: no cost on a side in
   Dramatic Battle, else as before.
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
OUT = ROOT / 'patches' / 'dramatic.patch'

SECONDS = 10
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
PL_HYPER_SCR_FLASH = 0x8C050AAA
PL_PUSH_CK = 0x8C04F628
TEAM_W_SET = 0x8C043EF4
EM_PLAY = 0x8C05B440

EM_LIT, EM_BT = 0x8C0477F0, 0x8C047790        # the frame routine's call of em_play
PUSH_LIT = 0x8C043DE8                          # the players' frame's call of pl_push_ck
BACK_LIT = 0x8C047C34                          # the frame routine's call of armor_back_move, near its end
ARMOR_BACK_MOVE = 0x8C057694
GAUGE_SUB = 0x8C056F10
GAUGE_SUB_OLD = '52 90 4e 03 30 62 58 32 20 23 2e 62'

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

N_JUMP_AIR, N_GUARD, N_AIR_GUARD, N_CHANGE = 3, 18, 19, 28
KEY_BACK, KEY_DOWN, KEY_ASSIST = 0x0400, 0x1000, 0x0090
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
    """rdst = dramatic.state + side * 16."""
    a.w(0x6003 | side_reg << 4)
    a.w(0x4008)                # shll2 r0
    a.w(0x4008)
    a.movl(dst, 'STATE')
    a.w(0x300C | dst << 8)     # add r0,rdst   (0x3n0C: add r0,rn)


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
    a.w(0xE100)
    a.w(0x0414)                # mov.b r1,@(r0,r4)     delay_flag = 0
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
    for k in ('K411', 'K420', 'K212', 'K3F9', 'K525'):
        a.word(k, int(k[1:], 16))
    a.long('MEMBER', Sym('dramatic.member'))
    a.long('SAVED', Sym('dramatic.saved'))
    a.long('STATE', Sym('dramatic.state'))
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
    a.long('ARMOR_BACK_MOVE', ARMOR_BACK_MOVE)
    a.long('SAVED', Sym('dramatic.saved'))
    return a


def code_gauge():
    """pl_gauge_sub(r4, r5): free on a side in Dramatic Battle."""
    a = Asm(0x8C000000)
    a.w(0x8442)                # mov.b @(2,r4),r0      pl_no
    a.w(0xC901)
    a.w(0x4008)
    a.w(0x4008)
    a.movl(1, 'STATE')
    a.w(0x011D)                # mov.w @(r0,r1),r1
    a.w(0x2118)
    a.bf('free')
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
    a.long('STATE', Sym('dramatic.state'))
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
    a.w(0x70FF)
    a.w(0x2C01)                # mov.w r0,@r12
    a.w(0x2008)
    a.bt('doend')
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
    jsr(a, 'ACTIVATE', 11)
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
    a.word('KSIZE', PL_SIZE)
    a.long('PL_PUSH_CK', PL_PUSH_CK)
    a.long('STATE', Sym('dramatic.state'))
    a.long('VS', VS)
    a.long('FRAME', FRAME)
    a.long('PL_WORK', PL_WORK)
    a.long('END', Sym('dramatic.end'))
    a.long('ACTIVATE', Sym('dramatic.activate'))
    a.long('SYNC', Sym('dramatic.sync'))
    a.long('TEAM_W_SET', TEAM_W_SET)
    return a


def code_sync():
    """r4 = a character: unk_212, and sending out a partner marked to leave."""
    a = Asm(0x8C000000)
    push(a, 14, 13)
    a.w(0x6E43)                # mov r4,r14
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
    for k in ('K212', 'K420', 'K1A0', 'K1D0', 'K256', 'K411'):
        a.word(k, int(k[1:], 16))
    a.long('MEMBER', Sym('dramatic.member'))
    a.long('SAVED', Sym('dramatic.saved'))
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
    for k in ('K420', 'K411'):
        a.word(k, int(k[1:], 16))
    a.word('KSIZE', PL_SIZE)
    a.long('STATE', Sym('dramatic.state'))
    a.long('MEMBER', Sym('dramatic.member'))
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


def code_activate():
    """r4 = a side's point: the command, and the partners in."""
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
    a.movw(0, 'K1D0')
    a.w(0x00EC)                # act_st
    a.w(0x600C)
    a.w(0x8800 | N_GUARD)
    a.bt('out_far')
    a.w(0x8800 | N_AIR_GUARD)
    a.bt('out_far')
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
    a.w(0xE003)                # mov #3,r0
    a.w(0x3A03)                # cmp/ge r0,r10
    a.bf('one')
    avail(a, 11, 'one')
    avail(a, 12, 'one')
    bra(a, 'pay')
    a.w(0xED03)                #  mov #3,r13           the cost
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
    a.w(0x2AA8)                # tst r10,r10
    a.bt('out')
    a.w(0xED01)                # the cost
    a.label('pay')
    a.movl(1, 'PL_HYPER_SCR_FLASH')
    a.w(0x410B)
    a.w(0x64E3)                # the flash and 1 level
    a.w(0x60D3)
    a.w(0x8803)
    a.bf('paid')
    a.movl(1, 'PL_GAUGE_SUB')
    a.w(0x64E3)
    a.w(0x410B)
    a.w(0xE502)                #  2 more
    a.label('paid')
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
    a.movw(0, 'KDUR')
    a.w(0x2101)                # mov.w r0,@r1          the time
    a.w(0x11E1)                # mov.l r14,@(4,r1)     the point
    a.w(0x11B2)                # mov.l r11,@(8,r1)     the one called
    a.movl(1, 'ENTER')
    a.w(0x64B3)                # mov r11,r4
    a.w(0x410B)
    a.w(0xE500)                #  from the first edge
    a.w(0x2CC8)                # tst r12,r12
    a.bt('out')
    a.movl(1, 'ENTER')
    a.w(0x64C3)
    a.w(0x410B)
    a.w(0xE501)                #  from the other
    a.label('out')
    pop_rts(a, 14, 13, 12, 11, 10)
    for k in ('K525', 'K1F1', 'K1D0', 'K40C', 'K340', 'K420', 'K2A0', 'K24A', 'K25A'):
        a.word(k, int(k[1:], 16))
    a.word('K90', KEY_ASSIST)
    a.word('KDUR', DURATION)
    a.long('COM', Sym('dramatic.com'))
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('VS', VS)
    a.long('SP_OK_CK', SP_OK_CK)
    a.long('PL_HYPER_SCR_FLASH', PL_HYPER_SCR_FLASH)
    a.long('PL_GAUGE_SUB', GAUGE_SUB)
    a.long('STATE', Sym('dramatic.state'))
    a.long('ENTER', Sym('dramatic.enter'))
    a.label('REC')
    for v in REC:
        a.w(v)
    return a


def code_enter():
    """r4 = a partner, r5 = 0 or 1 (which edge): it jumps in, keeping its team_no."""
    a = Asm(0x8C000000)
    push(a, 14, 13)
    a.w(0x6E43)                # mov r4,r14
    a.w(0x6D53)                # mov r5,r13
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
    a.movw(0, 'K20C')
    a.w(0x01EE)                # target_w
    a.movw(0, 'K1D2')
    a.w(0x001C)                # mov.b @(r0,r1),r0     its pl_dir
    a.w(0x20DA)                # xor r13,r0            the other edge for the second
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
    pop_rts(a, 14, 13)
    for k in ('K12C', 'K255', 'K212', 'K20C', 'K1D2', 'K8C', 'K88', 'K41C',
              'K1D6', 'K1D4', 'K1D5', 'K1D9', 'K1F9', 'K1F4', 'K1F2', 'K1EB', 'K1D3'):
        a.word(k, int(k[1:], 16))
    a.long('MEMBER', Sym('dramatic.member'))
    a.long('SCR', SCR)
    a.long('PL_DIR_SET', PL_DIR_SET)
    a.long('ACT_ST_SET', ACT_ST_SET)
    a.long('PL_CHAR_SET', PL_CHAR_SET)
    a.long('PL_COLOR_SET', PL_COLOR_SET)
    a.long('FLOATS', f32(80 * DOT_X))
    for v in (192 * DOT_Y, -4 * DOT_Y, -0.375 * DOT_Y, 8 * DOT_X):
        a.items.append(('long', f32(v)))
    return a


HEADER = '''# Dramatic Battle (Marvelous Mayhem). Generated by tools/dramatic.py; edit that, not this file.
#
# Down, down-back, back + an assist (1 level; both assists, 3): the partner (or
# both) jumps in and fights beside the point from the same controller for 10
# seconds, the background flashing and hyper combos free; then the partner called
# stays in as the point. See tools/dramatic.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    at = lambda a, n=4: d[a - LOAD:a - LOAD + n]
    u32 = lambda a: struct.unpack('<I', at(a))[0]
    assert u32(EM_LIT) == EM_PLAY and at(EM_BT, 2).hex() == '0289'
    assert u32(BACK_LIT) == ARMOR_BACK_MOVE
    assert u32(PUSH_LIT) == PL_PUSH_CK and at(GAUGE_SUB, 12).hex(' ') == GAUGE_SUB_OLD
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    for addr, note in GATES:
        assert struct.unpack('<H', at(addr, 2))[0] == TEAM_NO, hex(addr)
        L.append(caves.edit_line(addr, at(addr, 2), f'{SHADOW & 0xFF:02x} {SHADOW >> 8:02x}',
                                 note + ': team_no -> unk_212'))
    L += [caves.edit_line(EM_BT, at(EM_BT, 2), '09 00', 'every character goes through the em_play call'),
          caves.edit_line(EM_LIT, at(EM_LIT), '{dramatic.start}', 'em_play -> unk_212, delay_flag, then em_play'),
          caves.edit_line(PUSH_LIT, at(PUSH_LIT), '{dramatic.frame}', 'pl_push_ck -> it, then Dramatic Battle'),
          caves.edit_line(BACK_LIT, at(BACK_LIT), '{dramatic.back}', "armor_back_move -> it, then a partner's team_no back"),
          caves.edit_line(GAUGE_SUB, at(GAUGE_SUB, 12), '01 d0 2b 40 09 00 09 00 {dramatic.gauge}',
                          'pl_gauge_sub -> free in Dramatic Battle, else as it was'),
          '', '# The code and its state: pieces the build places in free space (tools/caves.py).']
    total = 0
    for name, fn, note in (
            ('start', code_start, "each character's frame start: unk_212, no delayed hyper; em_play"),
            ('back', code_back, "after armor_back_move: a partner's team_no back"),
            ('gauge', code_gauge, 'pl_gauge_sub, free in Dramatic Battle'),
            ('frame', code_frame, 'after pl_push_ck: the time, the background, the end, the command'),
            ('sync', code_sync, 'a character: unk_212, and a partner leaving'),
            ('end', code_end, 'the end: the called partner on point, the others out'),
            ('activate', code_activate, 'the command, the cost, the partners in'),
            ('enter', code_enter, 'a partner jumps in')):
        a = fn()
        c = a.build()
        L += caves.piece_lines('dramatic.' + name, c, a.relocs, note=note)
        total += len(c)
    L += caves.piece_lines('dramatic.state', bytes(32),
                           note='by side: the time left (s16), the point, the partner called')
    L += caves.piece_lines('dramatic.member', bytes(16),
                           note='by slot (char >> 9 & 15): 1 a partner in it, 2 leaving')
    L += caves.piece_lines('dramatic.saved', b'\xff' * 16,
                           note="by slot: a partner's team_no while it is on point for its frame (0xff none)")
    L += caves.piece_lines('dramatic.com', bytes(128),
                           note="by slot: the command's own command work (8 bytes)")
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({total} bytes of code)')


if __name__ == '__main__':
    main()
