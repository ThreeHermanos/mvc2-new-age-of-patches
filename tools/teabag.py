"""Tea bag (Marvelous Mayhem): writes patches/teabag.patch.

  python tools/teabag.py [OUT]       (OUT defaults to the patch above)

A fighter who crouches over the opposing point while it is down, knocked down or knocked
out, smacks it: a light hit's sound (hit_se_req, sound 0), a large hit mark on it
(hit_mark_set, MARK_N3) and meter for its side (pl_gauge_add). Half a second after a
side's last tea bag, "VERY GOOD" flies in on that side's half of the screen, as after a
combo of 8 or 9 hits, and the announcer says "Marvelous!" (na_req 23, the line of a combo
of 100 hits or more).

How it runs.

- The check. The per-fighter frame routine (pl_move_fight, 0x8C047758) calls pl_wall_ck
  (0x8C0500AC) through the literal 0x8C047B40, on every fight frame, hit stop included.
  The literal points at teabag.code, which does its check and goes on to pl_wall_ck.
- A tea bag is the first frame of the crouch: act_st (+0x1D0) is N_CROUCH (5) and was not
  on the fighter's frame before. teabag.state keeps each fighter's act_st from its last
  frame, by slot (the work's address >> 9 & 15, one apart for each of the six works).
- The one smacked is target_w (+0x20C), the opposing point, in the fight (be_flag, +0),
  less than NEAR units away in x, and lying down (pl_stance +0x1F9 = STANCE_DOWN, 3) or
  getting up (routine_1 +5 = 0 and act_st = N_GET_UP, 17). A fighter still alive lies only
  until its lying animation ends: act_down then starts the get-up, whose act_get_up
  (0x8C0538D2) makes the stance STANCE_CROUCH. A knocked-out one stays lying.
- Each side has a timer in teabag.state (+0x10, +0x12). A tea bag sets its side's to WAIT.
  The side's point (team_no +0x411 = 0) counts it down on its frame, and at 0 sets the
  side's word flag (+0x14, +0x15).
- The word. Each side's combo word is a work run by ef12_main (0x8C0F1732), which calls
  its state through the table at 0x8C160B00; entry 1 (0x8C160B04) is ef12_run
  (0x8C0F1794), each frame of the fight. The entry points at teabag.word. With the side's
  flag set and the work waiting (type +0x20 is 0 or 1, no word or count showing), it starts
  word 6 the way ef12_hit_end does (kind in size_top +0x13C, type 3, routine_1 and timer0
  +0x1C at 0), calls the line and marks the word as the tea bag's (+0x16, +0x17). Then
  ef12_run. While the tea bag's word shows (type 3, kind 6), work3 (+0xD8, the combo's
  bonus line under the word) is cleared after each ef12_run, so the word shows alone.
  When the work is at the round's end (type 5), the side's flag and timer are cleared, so
  nothing carries into the next round.
- pl_gauge_add adds nothing outside VS_FIGHT, so a tea bag after the round's last KO gives
  no meter.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
import game_files  # noqa: E402
from sh4asm import assemble  # noqa: E402

ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'teabag.patch'
LOAD = 0x8C010000

HOOK_LIT = 0x8C047B40          # pl_move_fight: the literal of its pl_wall_ck call
PL_WALL_CK = 0x8C0500AC
WORD_ENTRY = 0x8C160B04        # ef12_main's table, entry 1
EF12_RUN = 0x8C0F1794
ENGINE = dict(PL_WALL_CK=PL_WALL_CK, EF12_RUN=EF12_RUN,
              NA_REQ=0x8C04257C,        # na_req(no): an announcer line, bank 0x3D
              HIT_SE_REQ=0x8C0424A6,    # hit_se_req(pl, no): a hit's sound, from the one hit
              HIT_MARK_SET=0x8C0FDAB6,  # hit_mark_set(pl, &VEC3 ofs, kind)
              PL_GAUGE_ADD=0x8C056DE4)  # pl_gauge_add(pl, n): n of a level's 144

N_CROUCH = 5
N_GET_UP = 17
STANCE_DOWN = 3
SOUND = 0                      # hit_se_tbl's light hits (SD_NOR_S, SD_KIK_S): sound 0
LINE = 23                      # "Marvelous!"
WORD = 6                       # "VERY GOOD", a combo of 8 or 9 hits
MARK = 2                       # MARK_N3, the large plain mark
GAUGE = 9                      # of a level's 144
WAIT = 30                      # frames after the last tea bag
NEAR = 144.0                   # units apart in x at most
MARK_OFS = (0.0, 30.0, 0.0)    # the mark's place from the lying body's position
TIMER, FLAG, MINE = 16, 20, 22  # teabag.state: the sides' timers (u16), word flags, words shown


def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def code():
    src = f'''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov.l   ={{teabag.state}},r13
    ! the side's timer, counted down on its point's frame; at 0 the side's word flag
        mov.w   =0x411,r0
        mov.b   @(r0,r14),r0        ! team_no
        tst     r0,r0
        bf      act
        mov.b   @(2,r14),r0         ! pl_no: the side
        and     #1,r0
        mov     r0,r2
        add     r0,r0
        add     #{TIMER},r0
        mov.w   @(r0,r13),r1
        tst     r1,r1
        bt      act
        add     #-1,r1
        mov.w   r1,@(r0,r13)
        tst     r1,r1
        bf      act
        mov     r2,r0
        add     #{FLAG},r0
        mov     #1,r1
        mov.b   r1,@(r0,r13)
    ! the act now, and on the fighter's frame before
    act:
        mov     r14,r0
        shlr8   r0
        shlr    r0
        and     #15,r0
        mov     r0,r3               ! slot
        mov.w   =0x1D0,r0
        mov.b   @(r0,r14),r1        ! act_st
        mov     r3,r0
        mov.b   @(r0,r13),r2        ! last frame's
        mov.b   r1,@(r0,r13)
        mov     r1,r0
        cmp/eq  #{N_CROUCH},r0
        bf      done
        mov     r2,r0
        cmp/eq  #{N_CROUCH},r0
        bt      done                ! still crouching down: not a new one
    ! the opposing point, in the fight, down or getting up, close
        mov.w   =0x20C,r0
        mov.l   @(r0,r14),r12       ! target_w
        tst     r12,r12
        bt      done
        mov.b   @r12,r0             ! be_flag
        tst     r0,r0
        bt      done
        mov.w   =0x1F9,r0
        mov.b   @(r0,r12),r0        ! pl_stance
        cmp/eq  #{STANCE_DOWN},r0
        bt      near                ! lying down
        mov.b   @(5,r12),r0         ! routine_1: the normal state
        tst     r0,r0
        bf      done
        mov.w   =0x1D0,r0
        mov.b   @(r0,r12),r0        ! act_st
        cmp/eq  #{N_GET_UP},r0
        bf      done                ! nor getting up
    near:
        mov     #0x34,r0            ! pos.x
        fmov.s  @(r0,r14),fr0
        fmov.s  @(r0,r12),fr1
        fsub    fr1,fr0
        fabs    fr0
        mov.l   =NEAR,r1
        lds     r1,fpul
        fsts    fpul,fr1
        fcmp/gt fr0,fr1             ! NEAR > the distance
        bf      done
    ! the smack: a light hit's sound, a mark on it, meter for its side
        mov.l   =HIT_SE_REQ,r1
        mov     #{SOUND},r5
        jsr     @r1
        mov     r12,r4
        mov.l   =HIT_MARK_SET,r1
        mov.l   ={{teabag.ofs}},r5
        mov     #{MARK},r6
        jsr     @r1
        mov     r12,r4
        mov.l   =PL_GAUGE_ADD,r1
        mov     #{GAUGE},r5
        jsr     @r1
        mov     r12,r4
    ! the tea-bagging side's timer starts again
        mov.b   @(2,r14),r0
        and     #1,r0
        add     r0,r0
        add     #{TIMER},r0
        mov     #{WAIT},r1
        mov.w   r1,@(r0,r13)
    done:
        mov     r14,r4
        lds.l   @r15+,pr
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        mov.l   =PL_WALL_CK,r1
        jmp     @r1
        mov.l   @r15+,r14
        .long   NEAR, {f32(NEAR):#x}
    '''
    return assemble(src, consts=ENGINE)


def code_word():
    """ef12_run(r4 the side's word work, r5 its point), with the tea bag's word first."""
    src = f'''
        mov.l   r14,@-r15
        mov.l   r13,@-r15
        mov.l   r12,@-r15
        mov.l   r11,@-r15
        sts.l   pr,@-r15
        mov     r4,r14
        mov     r5,r12
        mov.l   ={{teabag.state}},r13
        mov.b   @(2,r14),r0         ! pl_no: the side
        and     #1,r0
        mov     r0,r11
        mov     #0x20,r0
        mov.b   @(r0,r14),r0        ! type
        cmp/eq  #5,r0
        bf      ask
        mov     #0,r1               ! the round is over: nothing carries into the next
        mov     r11,r0
        add     #{FLAG},r0
        mov.b   r1,@(r0,r13)
        mov     r11,r0
        add     r0,r0
        add     #{TIMER},r0
        mov.w   r1,@(r0,r13)
        bra     run
        nop
    ask:
        mov     r11,r0
        add     #{FLAG},r0
        mov.b   @(r0,r13),r1
        tst     r1,r1
        bt      run                 ! no word asked for
        mov     #0x20,r0
        mov.b   @(r0,r14),r0        ! type: 0 or 1 waits
        cmp/eq  #1,r0
        bt      word
        tst     r0,r0
        bf      run                 ! a word or a count showing: after it
    word:
        mov     r11,r0
        add     #{FLAG},r0
        mov     #0,r1
        mov.b   r1,@(r0,r13)        ! asked for: done
        mov     r11,r0
        add     #{MINE},r0
        mov     #1,r1
        mov.b   r1,@(r0,r13)        ! the word showing is the tea bag's
        mov     #{WORD},r1
        mov.w   =0x13C,r0
        mov.b   r1,@(r0,r14)        ! the word
        mov     #3,r1
        mov     #0x20,r0
        mov.b   r1,@(r0,r14)        ! type 3: a word flies in
        mov     #0,r0
        mov.b   r0,@(5,r14)         ! routine_1
        mov.w   r0,@(0x1C,r14)      ! timer0
        mov.l   =NA_REQ,r1
        jsr     @r1
        mov     #{LINE},r4
    run:
        mov     r14,r4
        mov.l   =EF12_RUN,r1
        jsr     @r1
        mov     r12,r5
    ! while the tea bag's word shows, no bonus line under it
        mov     r11,r0
        add     #{MINE},r0
        mov.b   @(r0,r13),r1
        tst     r1,r1
        bt      ret
        mov     #0x20,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #3,r0
        bf      off
        mov.w   =0x13C,r0
        mov.b   @(r0,r14),r0
        cmp/eq  #{WORD},r0
        bf      off
        mov     #0,r1
        mov.w   =0xD8,r0
        mov.l   r1,@(r0,r14)        ! work3: the bonus line
        bra     ret
        nop
    off:
        mov     r11,r0
        add     #{MINE},r0
        mov     #0,r1
        mov.b   r1,@(r0,r13)        ! the word is gone
    ret:
        lds.l   @r15+,pr
        mov.l   @r15+,r11
        mov.l   @r15+,r12
        mov.l   @r15+,r13
        rts
        mov.l   @r15+,r14
    '''
    return assemble(src, consts=ENGINE)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    o, w = HOOK_LIT - LOAD, WORD_ENTRY - LOAD
    assert struct.unpack_from('<I', d, o)[0] == PL_WALL_CK
    assert struct.unpack_from('<I', d, w)[0] == EF12_RUN
    c, rc = code()
    cw, rcw = code_word()
    L = ['# Tea bag (Marvelous Mayhem). Generated by tools/teabag.py; edit that, not this file.',
         '#',
         '# Crouching over the opposing point while it is down smacks it: a light hit\'s sound,',
         '# a hit mark and meter for its side. Half a second after the last one, VERY GOOD',
         '# flies in and the announcer says "Marvelous!". See tools/teabag.py.',
         '', 'file /1ST_READ.BIN',
         caves.edit_line(f'{HOOK_LIT:08X}', d[o:o + 4], '{teabag.code}',
                         'pl_move_fight: pl_wall_ck -> the tea bag check, then pl_wall_ck'),
         caves.edit_line(f'{WORD_ENTRY:08X}', d[w:w + 4], '{teabag.word}',
                         "ef12_main's ef12_run -> the tea bag's word first, then ef12_run")]
    L += caves.piece_lines('teabag.code', c, rc,
                           note='a new crouch over the opposing point while it is down: the smack; the timers')
    L += caves.piece_lines('teabag.word', cw, rcw,
                           note="the tea bag's VERY GOOD and Marvelous!, then ef12_run")
    L += caves.piece_lines('teabag.ofs', struct.pack('<3f', *MARK_OFS),
                           note="the mark's place from the lying body (VEC3)")
    L += caves.piece_lines('teabag.state', bytes(24),
                           note="each fighter's last act_st by slot (+0..+15), the sides' timers (+16, +18), "
                                'word flags (+20, +21), words shown (+22, +23)')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({len(c) + len(cw)} bytes of code)')


if __name__ == '__main__':
    main()
