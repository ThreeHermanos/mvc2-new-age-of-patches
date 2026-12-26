"""A partner that plays from the point's controller: writes patches/partner_play.patch.

  python tools/partner_play.py [OUT]       (OUT defaults to the patch above)

The code Variable Cross (tools/variable_cross.py), Always Escape Win Poses
(tools/escape_win_poses.py) and Tandem Attack (tools/tandem.py) share, as the feature
partner_play.core, which each of them needs.
It does nothing on its own: each of them says which characters act.

On the screen beside the point, a partner keeps its team_no (+0x411: 0 the point, 1 and
2 partners) between frames, so the game's order (team_w), the camera, the opponent's
target and a knock-out stay as they are. The character's own frame asks "!team_no"
where it means "may act as the point": reading the controller, the command check, the hit
reactions, mashing out. So for the length of its own frame a partner that acts has team_no 0.

How it works (names are the NAOMI decompilation's; the code is pieces the build places in
free space, tools/caves.py):

- `partner_play.start` runs early in each character's frame, in place of em_play
  (0x8C05B440, through the literal 0x8C0477F0, taken by every character: its bt at
  0x8C047790 is a nop). It calls the features' code in `partner_play.hooks` with the
  character in r4. A partner acts if one of them returns nonzero in r0, or if its
  `partner_play.member` is 1. One that is leaving (member 2) never does. For one that
  acts, team_no is kept in `partner_play.saved` and set to 0, and left and right of its stick
  (pad_sw.now, +0x4DC) are swapped if it faces the other way from the point, so both
  walk forward together. Then em_play, for the computer.
- `partner_play.back`: the frame's last call, armor_back_move (0x8C057694, through the
  literal 0x8C047C34), then the hook for the frame's end, then team_no back. A frame that ends
  before it is mended at the character's next one.
- Code outside the character's own frame that asks "may it act as the point" (blocking,
  being thrown, the damage a partner takes) reads team_no through a word in its function's
  literal pool. Each reads unk_212 (+0x212, a spare byte the game never reads) instead
  (GATES): 0 for a partner that acts, else team_no.
- `partner_play.stop`: game_stop_ck (0x8C045DE0, each frame: the stop of the fight for a
  hyper combo's flash) looks at the points only, so a partner's hyper stop would never be let
  go. This does as the game's does, for the partners that act too.

A feature fills its hook with an edit inside the piece (hook_line).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
import game_files  # noqa: E402
from sh4asm import assemble  # noqa: E402

ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'partner_play.patch'
LOAD = 0x8C010000

VS = 0x8C2895F0                # vs_sys_work: vs_st +0, team_w +0x18
PL_WORK = 0x8C268340
PL_SIZE = 0x5A4
EM_PLAY = 0x8C05B440
ARMOR_BACK_MOVE = 0x8C057694
EM_LIT, EM_BT = 0x8C0477F0, 0x8C047790        # the frame routine's call of em_play
BACK_LIT = 0x8C047C34                          # the frame routine's call of armor_back_move, near its end
GAME_STOP_CK = 0x8C045DE0                      # the hyper stops of both sides, each frame (the points only)
GAME_STOP_OLD = 'e6 2f 21 d4 d6 2f c6 2f 3c 90 b6 2f'
PL_HYPER_STOP_CK = 0x8C05107C
PL_HYPER_STOP_CLR = 0x8C050FE0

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

HOOKS = {'variable_cross.who': 0, 'escape_win_poses.who': 4, 'variable_cross.level': 8, 'tandem.who': 12}   # at a frame's start, start, end, start
CONSTS = dict(VS=VS, PL_WORK=PL_WORK, PL_SIZE=PL_SIZE, EM_PLAY=EM_PLAY, ARMOR_BACK_MOVE=ARMOR_BACK_MOVE,
              STOP_CK=PL_HYPER_STOP_CK, STOP_CLR=PL_HYPER_STOP_CLR)


def hook_line(piece, note=''):
    """The edit that has partner_play call a feature's piece."""
    return caves.edit_line(f'partner_play.hooks+{HOOKS[piece]:02X}', bytes(4), '{%s}' % piece, note)


def code_start():
    return assemble('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov     r14,r0
        shlr8   r0
        shlr    r0
        and     #15,r0
        mov     r0,r13              ! slot
    ! a team_no still kept from a frame that ended early goes back
        mov     #0,r3
        mov.l   ={partner_play.on},r1
        mov.b   r3,@(r0,r1)
        mov.l   ={partner_play.saved},r1
        mov.b   @(r0,r1),r2
        tst     r2,r2
        bt      ask
        mov.b   r3,@(r0,r1)
        mov.w   =0x411,r0
        mov.b   r2,@(r0,r14)
    ask:
        mov     #0,r12              ! does it act?
        mov.l   ={partner_play.hooks},r1
        mov.l   @r1,r1
        tst     r1,r1
        bt      second
        jsr     @r1
        mov     r14,r4
        or      r0,r12
    second:
        mov.l   ={partner_play.hooks+4},r1
        mov.l   @r1,r1
        tst     r1,r1
        bt      third
        jsr     @r1
        mov     r14,r4
        or      r0,r12
    third:
        mov.l   ={partner_play.hooks+0C},r1
        mov.l   @r1,r1
        tst     r1,r1
        bt      asked
        jsr     @r1
        mov     r14,r4
        or      r0,r12
    asked:
        mov.l   ={partner_play.member},r1
        mov     r13,r0
        mov.b   @(r0,r1),r0
        cmp/eq  #2,r0
        bt      no                  ! leaving
        or      r0,r12
        tst     r12,r12
        bt      no
        mov     #1,r2
        mov     r13,r0
        mov.l   ={partner_play.on},r1
        mov.b   r2,@(r0,r1)
        mov.w   =0x420,r0
        mov.w   @(r0,r14),r1        ! vital_new
        cmp/pl  r1
        bf      no                  ! knocked out: as a partner
        mov.w   =0x411,r0
        mov.b   @(r0,r14),r2        ! team_no
        mov     #0,r3
        mov.b   r3,@(r0,r14)        ! on point for its frame
        mov     r13,r0
        mov.l   ={partner_play.saved},r1
        mov.b   r2,@(r0,r1)
    ! its stick as the point's
        mov.b   @(2,r14),r0         ! pl_no
        and     #1,r0
        shll2   r0
        mov     r0,r2
        add     r0,r0
        add     r2,r0
        add     #0x18,r0
        mov.l   =VS,r1
        mov.l   @(r0,r1),r1         ! team_w[side][0]
        mov.w   =0x1D2,r0
        mov.b   @(r0,r1),r1         ! the point's pl_dir
        mov.b   @(r0,r14),r2
        cmp/eq  r1,r2
        bt      no
        mov.w   =0x4DC,r0
        mov.w   @(r0,r14),r1
        mov.w   =0x0C00,r2          ! left and right
        mov     r1,r3
        and     r2,r3
        tst     r3,r3
        bt      no
        xor     r2,r1
        mov.w   r1,@(r0,r14)
    no:
        mov.w   =0x411,r0
        mov.b   @(r0,r14),r2
        mov.w   =0x212,r0
        mov.b   r2,@(r0,r14)        ! unk_212: team_no, 0 for a partner that acts
        mov     r14,r4
        lds.l   @r15+,pr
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
        mov.l   ={partner_play.hooks+8},r1
        mov.l   @r1,r1
        tst     r1,r1
        bt      team
        jsr     @r1
        mov     r14,r4
    team:
        mov     r14,r0
        shlr8   r0
        shlr    r0
        and     #15,r0
        mov.l   ={partner_play.saved},r1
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
    """game_stop_ck, the same for the points and for the partners that act: the hyper stop of
    each (hyper_stop_flag +0x248) counted down (pl_hyper_stop_ck), and if one ended, each
    that was stopping let go (pl_hyper_stop_clr); the stop as it was this frame returned."""
    n = [0]

    def each(body):
        n[0] += 1
        k = n[0]
        return f'''
        mov.l   =PL_WORK,r14
        mov     #6,r13
    top{k}:
        mov.w   =0x411,r0
        mov.b   @(r0,r14),r0
        tst     r0,r0
        bt      yes{k}              ! a point
        mov     r14,r0
        shlr8   r0
        shlr    r0
        and     #15,r0
        mov.b   @(r0,r11),r0
        cmp/eq  #1,r0
        bf      skip{k}             ! nor a partner that acts
    yes{k}:
        {body.replace('SKIP', f'skip{k}')}
    skip{k}:
        mov.w   =PL_SIZE,r0
        add     r0,r14
        dt      r13
        bf      top{k}
    '''
    flag = '''mov.w   =0x248,r0
        mov.b   @(r0,r14),r1
        extu.b  r1,r1
        or      r1,%s'''
    return assemble('''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        mov.l   r10,@-r15
        sts.l   pr,@-r15
        mov.l   ={partner_play.on},r11
        mov     #0,r12              ! the stop
        mov     #0,r10              ! the stop after
    ''' + each(flag % 'r12') + each('''mov.w   =0x248,r0
        mov.b   @(r0,r14),r0
        tst     r0,r0
        bt      SKIP
        mov.l   =STOP_CK,r1
        jsr     @r1
        mov     r14,r4''') + each(flag % 'r10') + '''
        cmp/eq  r10,r12
        bt      done
    ''' + each('''mov.b   @(2,r14),r0
        and     #1,r0
        mov     #1,r1
        shld    r0,r1
        tst     r12,r1
        bt      SKIP
        mov.l   =STOP_CLR,r1
        jsr     @r1
        mov     r14,r4''') + '''
    done:
        mov     r12,r0
        lds.l   @r15+,pr
        mov.l   @r15+,r10
        mov.l   @r15+,r11
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    ''', consts=CONSTS)


HEADER = '''# A partner that plays from the point's controller. Generated by tools/partner_play.py; edit that, not this file.
#
# The code Variable Cross, Always Escape Win Poses and Tandem Attack share: a partner on the
# screen is on point for the length of its own frame. It does nothing without one of them.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    at = lambda a, n=4: d[a - LOAD:a - LOAD + n]
    assert struct.unpack('<I', at(EM_LIT))[0] == EM_PLAY and at(EM_BT, 2).hex() == '0289'
    assert struct.unpack('<I', at(BACK_LIT))[0] == ARMOR_BACK_MOVE
    assert at(GAME_STOP_CK, 12).hex(' ') == GAME_STOP_OLD and GAME_STOP_CK % 4 == 0
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    for addr, note in GATES:
        assert struct.unpack('<H', at(addr, 2))[0] == TEAM_NO, hex(addr)
        L.append(caves.edit_line(addr, at(addr, 2), f'{SHADOW & 0xFF:02x} {SHADOW >> 8:02x}', note + ': team_no -> unk_212'))
    L += [caves.edit_line(EM_BT, at(EM_BT, 2), '09 00', 'every character goes through the em_play call'),
          caves.edit_line(EM_LIT, at(EM_LIT), '{partner_play.start}', 'em_play -> who acts, then em_play'),
          caves.edit_line(BACK_LIT, at(BACK_LIT), '{partner_play.back}', "armor_back_move -> it, then a partner's team_no back"),
          caves.edit_line(GAME_STOP_CK, at(GAME_STOP_CK, 12), '01 d0 2b 40 09 00 09 00 {partner_play.stop}',
                          'game_stop_ck -> the same, with the partners that act'),
          '', '# The code and its state: pieces the build places in free space (tools/caves.py).']
    for name, (c, r), note in (('start', code_start(), "each character's frame start: who acts, a partner on point; em_play"),
                               ('back', code_back(), "after armor_back_move: a partner's team_no back"),
                               ('stop', code_stop(), 'game_stop_ck, with the partners that act')):
        L += caves.piece_lines('partner_play.' + name, c, r, note=note)
    L += caves.piece_lines('partner_play.hooks', bytes(16), note="the features' code: two at a frame's start (nonzero: it acts), one at its end, one more at its start; 0 none")
    L += caves.piece_lines('partner_play.member', bytes(16), note='by slot (char >> 9 & 15): 1 a partner that acts until told otherwise, 2 one leaving')
    L += caves.piece_lines('partner_play.saved', bytes(16), note="by slot: a partner's team_no while it is on point for its frame, else 0")
    L += caves.piece_lines('partner_play.on', bytes(16), note='by slot: 1 a partner that acts this frame')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name}')


if __name__ == '__main__':
    main()
