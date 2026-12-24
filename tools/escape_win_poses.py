"""Always Escape Win Poses: writes patches/escape_win_poses.patch.

  python tools/escape_win_poses.py [OUT]       (OUT defaults to the patch above)

START ends any win pose, and the fight goes on for 6 more seconds before the fade. On top of the lone KO winner the game
lets go, it frees:

- a pose that ignores START, all through or part of the way (Marrow's cracked screen, Rogue's leap).
  A second figure the pose brought in stays where the pose left it, or goes if it goes with the pose;

- a partner still on the screen: START on point frees both. The partner stays and plays from
  the same controller as the point character, as in Variable Cross;
- a win on time: the winner is freed, and the loser stays in its losing pose with no input. It
  can be hit, and gets up into the pose again;
- a draw on time: each side is freed by its own START.

The ending, the one-character rule and a fight against Abyss stay locked. The rounds' result is
already decided, so nothing here changes it.

How it works (names are the NAOMI decompilation's; the code is pieces the build places in
free space, tools/caves.py).

- A side is freed when its point's win_flag (+0x1F8) has 0x80 set, which is what the game sets
  itself when START ends a pose. pl_round_end_clr clears it as each round ends.
- `escape_win_poses.start` runs early in each character's frame, in place of em_play (0x8C05B440,
  through the literal 0x8C0477F0, taken by every character: its bt at 0x8C047790 is a nop). From
  VS_WIN on: a point that may be freed and has START held (pad_sw.now +0x4DC) is. On a freed
  side every character has win_flag 0x80, so act_stand does not start a pose, and ctrl_flag is
  CTRL_PLAY for its frame. If only the other side is freed, it is CTRL_NO_INPUT for its frame.
- The START that frees a side makes vs_timer (vs_sys_work +0x12), which counts VS_WIN down to the fade
  (130 frames), 450 longer. In a draw the second side's START does so only once
  the first one's time is down to 130. The fade, once begun, is left alone.
- The pose itself ends through the game's own check, pl_win_end_ck (0x8C046C8A), which every pose
  asks each frame and which lets the pose tidy up after itself: it now asks for win_flag 0x80
  where it asked who won, how, who is on the screen and for START, and before win_wait (+0x326), which
  a pose that ignores START sets to 0xFF each frame. Rogue's leap and her
  draw never ask, and Morrigan's pose with Lilith and Captain America's with the eagle ask but
  stay. On a freed side these three characters' pose becomes type 2, sub_type 2 (+0x20, +0x21), a
  pose of theirs that lets go.
- A partner on a freed side has team_no (+0x411) 0 for the length of its own frame, the old
  one kept in `escape_win_poses.saved` and put back by `escape_win_poses.back` (in place of the frame's last
  call, armor_back_move), or at its next frame if it left early. Left and right of its stick are
  swapped when it faces the other way from the point, so both walk forward together.
- Code outside the character's own frame that asks "may it act as the point" (blocking, the damage a
  partner takes) reads unk_212 instead of team_no (Variable Cross's GATES): 0 for a freed partner,
  else team_no.
- game_stop_ck (0x8C045DE0) lets go of a hyper combo's freeze for the points only; Variable
  Cross's own version of it does so for a freed partner too (`escape_win_poses.member`).
- The game itself sends no partner out and takes no partner calls or throws from VS_END_WAIT on.

It edits the same bytes as Variable Cross, so the two don't go in one build.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
import game_files  # noqa: E402
import variable_cross as VC  # noqa: E402
from sh4asm import assemble  # noqa: E402

ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'escape_win_poses.patch'
LOAD = 0x8C010000
CONSTS = dict(VS=VC.VS, SYS=0x8C26823C, EM_PLAY=VC.EM_PLAY, ARMOR_BACK_MOVE=VC.ARMOR_BACK_MOVE,
              GAME_OPEN=130,      # vs_timer as VS_WIN begins: the game's own time to the fade
              MORE=450)           # what a START that frees a side adds: 6 seconds at the speed versus starts at
VS_WIN = 6
NO_INPUT = 0x02 | 0x08         # CTRL_NO_INPUT | CTRL_NO_THROW
N_WIN = 22
MORRIGAN, ROGUE, CAPTAIN_AMERICA = 0x03, 0x0A, 0x0B

# pl_win_end_ck, in place: a freed side's pose ends at once, whatever win_wait says; else as before
# without the START check (win_wait still counts down and holds)
WIN_END = [
    (0x8C046CB2, '3e e0', '81 90', 'r0 = 0x1F8 (win_flag), where it asked who won and how'),
    (0x8C046CB4, '4c 01', 'ec 01', 'mov.b @(r0,r14),r1'),
    (0x8C046CB8, '5c 8b', '3a 8b', 'freed: end the pose'),
    (0x8C046CBA, '4c 02', '19 a0', 'bra to the win_wait check'),
    (0x8C046CBC, 'e2 84', '09 00', ''),
    (0x8C046CF6, '15 89', '3d 89', 'win_wait run out and not freed: the pose goes on'),
]


def code_start():
    return assemble(f'''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        mov     r4,r14
        mov.l   =VS,r13
        mov     r14,r0
        shlr8   r0
        shlr    r0
        and     #15,r0
        mov     r0,r12              ! slot
    ! a team_no still kept from a frame that ended early goes back
        mov.l   ={{escape_win_poses.saved}},r1
        mov.b   @(r0,r1),r2
        mov     #0,r3
        mov.b   r3,@(r0,r1)
        mov.l   ={{escape_win_poses.member}},r1
        mov.b   r3,@(r0,r1)
        mov.w   =0x411,r0
        tst     r2,r2
        bt      clean
        mov.b   r2,@(r0,r14)
    clean:
        mov.b   @(r0,r14),r11       ! team_no
        mov.b   @r13,r0             ! vs_st
        extu.b  r0,r0
        mov     #{VS_WIN},r1
        cmp/ge  r1,r0
        bf      far_shadow
    ! the side's point
        mov.b   @(2,r14),r0         ! pl_no
        and     #1,r0
        mov     r0,r3               ! side
        shll2   r0
        mov     r0,r2
        add     r0,r0
        add     r2,r0
        add     #0x18,r0
        mov.l   @(r0,r13),r5        ! team_w[side][0]
        mov.w   =0x1F8,r0
        mov.b   @(r0,r5),r1         ! its win_flag
        cmp/pz  r1
        bf      free
    ! may this one be freed, and is START held?
        cmp/eq  r14,r5
        bf      locked
        mov.w   =0x525,r0
        mov.b   @(r0,r14),r1        ! cpu_flag
        tst     r1,r1
        bf      locked
        mov     #0x3E,r0
        mov.b   @(r0,r13),r1        ! winner_id
        cmp/pz  r1
        bf      draw
        cmp/eq  r3,r1
        bf      locked              ! the other side won
        bra     rules
        nop
    far_shadow:
        bra     shadow
        nop
    draw:
        mov.b   @(3,r13),r0         ! time_over
        tst     r0,r0
        bt      locked              ! a double KO
    rules:
        mov.l   =SYS,r1
        mov.l   @r1,r1
        mov.w   =0x88,r0
        mov.b   @(r0,r1),r2         ! ending_flag
        mov     #0x58,r0
        mov.b   @(r0,r1),r0         ! one_char
        or      r2,r0
        tst     r0,r0
        bf      locked
        mov.w   =0x20C,r0
        mov.l   @(r0,r14),r1        ! target_w
        mov.b   @(1,r1),r0          ! pl_type
        extu.b  r0,r0
        add     #-0x18,r0
        mov     #3,r1
        cmp/hs  r1,r0
        bf      locked              ! Abyss
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r1        ! pad_sw.now: START is the top bit
        cmp/pz  r1
        bf      open_up
    locked:
        mov     r3,r0
        xor     #1,r0
        shll2   r0
        mov     r0,r2
        add     r0,r0
        add     r2,r0
        add     #0x18,r0
        mov.l   @(r0,r13),r1        ! the other side's point
        mov.w   =0x1F8,r0
        mov.b   @(r0,r1),r1
        cmp/pz  r1
        bt      far_shadow          ! nobody is freed
        mov     #{NO_INPUT},r0
        mov.b   r0,@(1,r13)         ! ctrl_flag: this one still can't play
        bra     shadow
        nop
        .pool
    open_up:
    ! freed by this START: the round stays open MORE frames longer, if the fade has not begun
        mov.b   @r13,r0
        cmp/eq  #{VS_WIN},r0
        bf      free
        mov.w   @(0x12,r13),r0      ! vs_timer
        mov.w   =GAME_OPEN,r1
        cmp/gt  r1,r0
        bt      free                ! the other side has opened it already
        mov.w   =MORE,r1
        add     r1,r0
        mov.w   r0,@(0x12,r13)
    free:
        mov.w   =0x1F8,r0
        mov.b   @(r0,r14),r1
        mov     #-128,r2
        or      r2,r1
        mov.b   r1,@(r0,r14)        ! no (new) pose
        mov.b   @(1,r14),r0         ! pl_type
        cmp/eq  #{ROGUE},r0
        bt      asks_not
        cmp/eq  #{MORRIGAN},r0
        bt      asks_not
        cmp/eq  #{CAPTAIN_AMERICA},r0
        bf      asks
    asks_not:
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0        ! act_st
        cmp/eq  #{N_WIN},r0
        bf      asks
        mov.w   =0x0202,r1
        mov     #0x20,r0
        mov.w   r1,@(r0,r14)        ! type, sub_type
    asks:
        mov     #1,r0
        mov.b   r0,@(1,r13)         ! ctrl_flag = CTRL_PLAY
        mov     r3,r0
        add     #0x34,r0
        mov.b   @(r0,r13),r1        ! be_cnt
        mov     #1,r2
        cmp/eq  r2,r1
        bt      alone
        mov     #0,r2
        mov.w   =0x3F9,r0
        mov.b   r2,@(r0,r14)        ! delay_flag: no delayed hyper combo brings a third in
    alone:
        tst     r11,r11
        bt      shadow              ! the point
        mov.w   =0x420,r0
        mov.w   @(r0,r14),r1        ! vital_new
        cmp/pl  r1
        bf      shadow
    ! a partner: on point for its frame
        mov     r12,r0
        mov.l   ={{escape_win_poses.saved}},r1
        mov.b   r11,@(r0,r1)
        mov.l   ={{escape_win_poses.member}},r1
        mov     #1,r2
        mov.b   r2,@(r0,r1)
        mov     #0,r11
        mov.w   =0x411,r0
        mov.b   r11,@(r0,r14)
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r0        ! act_st
        tst     r0,r0
        bt      own
        cmp/eq  #{N_WIN},r0
        bf      stick
    own:
        mov     #2,r1               ! no longer an assist: its moves are its own
        mov.w   =0x255,r0
        mov.b   r1,@(r0,r14)        ! team_type
    stick:
        mov.w   =0x1D2,r0
        mov.b   @(r0,r5),r1         ! the point's pl_dir
        mov.b   @(r0,r14),r2
        cmp/eq  r1,r2
        bt      shadow
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r1
        mov.w   =0x0C00,r2          ! left and right
        mov     r1,r3
        and     r2,r3
        tst     r3,r3
        bt      shadow
        xor     r2,r1
        mov.w   r1,@(r0,r14)
    shadow:
        mov.w   =0x212,r0
        mov.b   r11,@(r0,r14)       ! unk_212: team_no, or 0 for a freed partner
        mov     r14,r4
        mov.l   @r15+,r11
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        mov.l   @r15+,r14
        mov.w   =0x525,r0
        mov.b   @(r0,r4),r0         ! cpu_flag
        tst     r0,r0
        bt      done
        mov.l   =EM_PLAY,r1
        jmp     @r1
        nop
    done:
        rts
        nop
    ''', consts=CONSTS)


def code_back():
    return assemble('''
        mov.l   r14,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov.l   =ARMOR_BACK_MOVE,r1
        jsr     @r1
        nop
        mov     r14,r0
        shlr8   r0
        shlr    r0
        and     #15,r0
        mov.l   ={escape_win_poses.saved},r1
        mov.b   @(r0,r1),r2
        tst     r2,r2
        bt      ret
        mov     #0,r3
        mov.b   r3,@(r0,r1)
        mov.w   =0x411,r0
        mov.b   r2,@(r0,r14)        ! team_no back
    ret:
        lds.l   @r15+,pr
        rts
        mov.l   @r15+,r14
    ''', consts=CONSTS)


def code_stop():
    a = VC.code_stop()
    c = a.build()
    mine = caves.Sym('escape_win_poses.member')
    return c, [tuple(mine if str(x) == str(caves.Sym('variable_cross.member')) else x for x in r) for r in a.relocs]


HEADER = '''# Always Escape Win Poses. Generated by tools/escape_win_poses.py; edit that, not this file.
#
# START ends any win pose, also one that ignores it, with a partner on the screen (the partner
# then plays from the same controller), after a win on time (the loser stays helpless) and in a
# draw on time (each side with its own START). The round then stays open for 6 more seconds.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    at = lambda a, n=4: d[a - LOAD:a - LOAD + n]
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    for addr, old, new, note in WIN_END:
        assert at(addr, 2).hex(' ') == old, hex(addr)
        L.append(caves.edit_line(addr, at(addr, 2), new, 'pl_win_end_ck: ' + note if note else 'nop'))
    for addr, note in VC.GATES:
        assert at(addr, 2).hex(' ') == '11 04', hex(addr)
        L.append(caves.edit_line(addr, at(addr, 2), '12 02', note + ': team_no -> unk_212'))
    assert at(VC.GAME_STOP_CK, 12).hex(' ') == VC.GAME_STOP_OLD
    L += [caves.edit_line(VC.EM_BT, at(VC.EM_BT, 2), '09 00', 'every character goes through the em_play call'),
          caves.edit_line(VC.EM_LIT, at(VC.EM_LIT), '{escape_win_poses.start}', 'em_play -> START and who may play, then em_play'),
          caves.edit_line(VC.BACK_LIT, at(VC.BACK_LIT), '{escape_win_poses.back}', "armor_back_move -> it, then a partner's team_no back"),
          caves.edit_line(VC.GAME_STOP_CK, at(VC.GAME_STOP_CK, 12), '01 d0 2b 40 09 00 09 00 {escape_win_poses.stop}',
                          'game_stop_ck -> the same, with a freed partner'),
          '', '# The code and its state: pieces the build places in free space (tools/caves.py).']
    for name, (c, r), note in (('start', code_start(), "each character's frame start: START, who may play, a partner on point; em_play"),
                               ('back', code_back(), "after armor_back_move: a partner's team_no back"),
                               ('stop', code_stop(), 'game_stop_ck, with a freed partner')):
        L += caves.piece_lines('escape_win_poses.' + name, c, r, note=note)
    L += caves.piece_lines('escape_win_poses.saved', bytes(16), note="by slot (char >> 9 & 15): a partner's team_no while it is on point for its frame, else 0")
    L += caves.piece_lines('escape_win_poses.member', bytes(16), note='by slot: 1 a freed partner')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name}')


if __name__ == '__main__':
    main()
