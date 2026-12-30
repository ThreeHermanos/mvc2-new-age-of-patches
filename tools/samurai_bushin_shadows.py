"""Silver Samurai's Bushin, finished (Marvelous Mayhem): writes patches/samurai_bushin_shadows.patch.

  python tools/samurai_bushin_shadows.py [OUT]       (OUT defaults to the patch above)

MvC2 holds Bushin as a stance and five after-images that do nothing (tools/samurai_bushin.py
only starts that). In X-Men: Children of the Atom, where the move is from, the images are
shadows that follow him and strike when he does. This makes them do that. It is a version of
samurai_bushin, not an addition to it: a build has one or the other.

On the ground, down, down-back, back + LK+HK, with 1 bar. The images form behind him as in
the game's own move. When his stance ends they walk up and then follow his path in single
file, DELAY frames apart, each doing what he did that many frames ago. Their attacks hit by
their own boxes. After enough hits (BUDGET: a heavy attack uses 2, others 1), or TIME frames,
they dissolve. If he is hit during the stance, the ones that have formed stay with him. They
leave when he is tagged out or KO'd, and when the fight stops. Doing Bushin again replaces them.

What is from Children of the Atom: the shadows, their colours (his own), their places, the
delay (about 8 frames), that they hit on their own, that heavy attacks use them up sooner, and
that he keeps them when hit. What is chosen here: 1 bar (there it is half the gauge), the time,
the hits, and the damage, a quarter of his own attack's. What the shadows do not do: throws, projectiles and
the effects of his moves, which are separate works.

How it works (names are the NAOMI decompilation's):

 - The command is samurai_bushin's, with a check for a bar (tools/move_command.py). The bar
   is taken with pl_gauge_sub when the first image starts, with no hyper flash.
 - The images are the game's own shl2f_03. Entry 1 of its table (0x8C15673C, shl2f_03_move)
   points at the piece `samurai_bushin_shadows.move`. While he is in the move, it calls
   shl2f_03_move, which makes the next image, and holds the images' own 120-frame timer.
 - The first image, which its list runs last, keeps the history: each frame from the end of
   his stance, an entry of ENTRY bytes in `samurai_bushin_shadows.ram` (one block a side):
   his position, rotation and scale (+0x34, 40 bytes), his picture (+0x12C, 48 bytes),
   frame_box, and his attack (atck_no, atck_attr, and whether he can hit).
 - Image k reads the entry DELAY * (k + 1) frames back. Until there is one it plays his walk
   to the place he left the stance from. With an entry it takes the picture and boxes from it
   and enters itself in the hit check (hit_work_set) with atck_flag 0x40: a body attack
   that is not his (no HIT_OWNER), so his own hit stop, chains and cancels are untouched.
   pl_damage credits the hit to him through work_no.
 - A new attack is a change of atck_no, or an animation that went back. Then the image may
   hit once more, and its hit_data_tbl points at a private copy of that attack's record, with
   the damage and stun divided by 4.
 - Every set of images has a number (+0x118 of each, unused). Raising the block's number ends
   the set: each image goes to the game's dissolve (20/3).

The computer never does it, it is no assist or team hyper, and pl2f_delay_ck doesn't store it
during another move.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
import game_files  # noqa: E402
from caves import Sym  # noqa: E402
from magic_rom_gen import Asm  # noqa: E402
from move_command import command_piece  # noqa: E402
from samurai_bushin import CODE_FILES, COM_W9, REC, REC_OFF, SP_BUSHIN, VCOUNTER_LIT  # noqa: E402

OUT = game_files.ROOT / 'patches' / 'samurai_bushin_shadows.patch'
MOVE_ENTRY = 0x8C15673C        # shl2f_03_jmp[1]
SHL2F_03_MOVE = 0x8C0A29BC
PL_CHAR_MOVE, PL_CHAR_SET = 0x8C034DEE, 0x8C034E8C
HIT_WORK_SET, PL_GAUGE_SUB = 0x8C045748, 0x8C056F10
VS_SYS_W = 0x8C2896B0
PL_SILVER_SAMURAI, N_SUPER, VS_FIGHT = 0x2F, 29, 4

DELAY = 8                      # frames between one shadow and the next
TIME = 480                     # frames they last after the stance
BUDGET = 32                    # hits they have: a light or medium attack uses 1, a heavy one 2
HEAVY = 10                     # the damage that makes an attack heavy (his normals: 4, 7 to 10, 13)
FORM = 100                     # an image's own timer (from 120) when it has formed
HOLD = 60                      # and where that timer is held

ENTRY, RING = 96, 48           # bytes an entry, entries
BLOCKS = ((0x34, 10), (0x12C, 12))   # (offset, longs) copied from him to an entry, to a shadow
E_BOX, E_CG, E_ATCK = 88, 40 + (0x154 - 0x12C), 92
# a side's block: N entries kept, HEAD the next one's place, then the images', then the ring
N, HEAD, GO, HITS, LEFT, SET, IMAGES = 0, 4, 8, 12, 16, 20, 32
I_CG, I_ATCK, I_COST, IMAGE = 28, 32, 36, 40
RING_OFF = IMAGES + 5 * IMAGE + 8
SIDE = RING_OFF + ENTRY * RING
W_SET, W_WALK = 0x118, 0x11C   # an image's own: its set's number, whether it has begun to walk

HEADER = '''# Silver Samurai's Bushin, finished (Marvelous Mayhem). Generated by
# tools/samurai_bushin_shadows.py; edit that, not this file.
#
# On the ground, down, down-back, back + LK+HK (1 bar): five shadows form behind him, follow
# his path in single file and strike when he does, as in X-Men: Children of the Atom. See
# tools/samurai_bushin_shadows.py for how it works. samurai_bushin is the unfinished move.'''


class Code(Asm):
    """Asm with the few operations this needs by name. Literals wait for pool()."""

    def __init__(self):
        super().__init__(0x8C000000)
        self.pool_no, self.words, self.longs = 0, {}, {}

    def imm(self, n, v):       # rn = v
        if -128 <= v < 128:
            self.w(0xE000 | n << 8 | v & 0xFF)
        else:
            assert 0 <= v < 0x8000
            self.movw(n, self.words.setdefault(v, f'W{self.pool_no}_{v:X}'))

    def lit(self, n, v):       # rn = a 32-bit value or a Sym
        key = v if isinstance(v, int) else v.text()
        if key not in self.longs:
            self.longs[key] = (f'L{self.pool_no}_{len(self.longs)}', v)
        self.movl(n, self.longs[key][0])

    def pool(self):
        for v, l in self.words.items():
            self.word(l, v)
        for l, v in self.longs.values():
            self.long(l, v)
        self.pool_no, self.words, self.longs = self.pool_no + 1, {}, {}

    def ld(self, size, n, off, m):     # rn = size @(off, rm); uses r0 past the short forms
        assert n != 0 or size == 'l' or True
        if size == 'l' and off < 64:
            self.w(0x5000 | n << 8 | m << 4 | off // 4)
        else:
            assert m != 0
            self.imm(0, off)
            self.w(0x000C | {'b': 0, 'w': 1, 'l': 2}[size] | n << 8 | m << 4)

    def st(self, size, off, n, m):     # @(off, rn) = rm
        if size == 'l' and off < 64:
            self.w(0x1000 | n << 8 | m << 4 | off // 4)
        else:
            assert m != 0 and n != 0
            self.imm(0, off)
            self.w(0x0004 | {'b': 0, 'w': 1, 'l': 2}[size] | n << 8 | m << 4)

    def mov(self, n, m): self.w(0x6003 | n << 8 | m << 4)
    def add(self, n, m): self.w(0x300C | n << 8 | m << 4)
    def sub(self, n, m): self.w(0x3008 | n << 8 | m << 4)
    def addi(self, n, v): assert -128 <= v < 128; self.w(0x7000 | n << 8 | v & 0xFF)
    def tst(self, n): self.w(0x2008 | n << 8 | n << 4)
    def eq(self, n, m): self.w(0x3000 | n << 8 | m << 4)
    def hs(self, n, m): self.w(0x3002 | n << 8 | m << 4)       # T = rn >= rm, unsigned
    def ge(self, n, m): self.w(0x3003 | n << 8 | m << 4)       # T = rn >= rm
    def gt(self, n, m): self.w(0x3007 | n << 8 | m << 4)       # T = rn > rm
    def pl(self, n): self.w(0x4015 | n << 8)                   # T = rn > 0
    def pz(self, n): self.w(0x4011 | n << 8)                   # T = rn >= 0
    def extub(self, n): self.w(0x600C | n << 8 | n << 4)
    def mul(self, n, v, tmp):          # rn *= v
        self.imm(tmp, v)
        self.w(0x200E | n << 8 | tmp << 4)                     # mulu.w tmp,rn
        self.w(0x001A | n << 8)                                # sts macl,rn

    def call(self, adrs):              # jsr, r4 = the work, through r1
        self.lit(1, adrs)
        self.w(0x410B)
        self.mov(4, 14)

    def bra(self, l):
        self.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))
        self.w(0x0009)

    def copy(self, dst, src, longs, tmp, cnt):     # both move on
        self.imm(cnt, longs)
        l = f'copy{len(self.items)}'
        self.label(l)
        self.w(0x6006 | tmp << 8 | src << 4)       # mov.l @src+,tmp
        self.w(0x4010 | cnt << 8)                  # dt cnt
        self.w(0x2002 | dst << 8 | tmp << 4)       # mov.l tmp,@dst
        self.f(lambda pc, L: 0x8F00 | self._d8(L[l] - pc - 4))   # bf/s
        self.addi(dst, 4)


def code_move():
    """r14 the image, r13 him, r12 his side's block, r11 the image's number k, r10 its part of
    the block, r9 the entry it reads, r8 scratch kept over calls."""
    a = Code()
    for r in range(8, 15):
        a.w(0x2F06 | r << 4)                       # mov.l rN,@-r15
    a.w(0x4F22)                                    # sts.l pr,@-r15
    a.mov(14, 4)
    a.ld('b', 11, 0x20, 14); a.extub(11)           # k = type
    a.ld('l', 13, 0x18, 14)                        # master_w
    a.ld('l', 8, W_SET, 14)
    a.tst(8)
    a.bf('begun')
    # its first frame: master_w is the image before it, whose master_w is him by now
    a.tst(11)
    a.bt('him')
    a.ld('l', 13, 0x18, 13)
    a.st('l', 0x18, 14, 13)
    a.label('him')
    a.bsr('block'); a.w(0x0009)
    a.imm(2, 0)
    a.st('l', I_CG, 10, 2)
    a.st('l', I_COST, 10, 2)
    a.imm(2, -1)
    a.st('l', I_ATCK, 10, 2)                       # so its first frame is a new attack
    a.sub(2, 11)
    a.st('b', 0x31, 14, 2)                         # sub_prio = -1 - k: each behind the one before
    a.tst(11)
    a.bf('join')
    a.ld('l', 2, SET, 12); a.addi(2, 1)            # the first one starts a set
    a.st('l', SET, 12, 2)
    a.imm(2, 0)
    for off in (N, HEAD, GO):
        a.st('l', off, 12, 2)
    a.imm(2, BUDGET); a.st('l', HITS, 12, 2)
    a.imm(2, TIME); a.st('l', LEFT, 12, 2)
    a.lit(1, PL_GAUGE_SUB); a.mov(4, 13); a.w(0x410B); a.imm(5, 1)   # pl_gauge_sub(him, 1)
    a.label('join')
    a.ld('l', 2, SET, 12)
    a.st('l', W_SET, 14, 2)
    a.label('begun')
    a.bsr('block'); a.w(0x0009)
    a.ld('l', 1, W_SET, 14)
    a.ld('l', 2, SET, 12)
    a.eq(1, 2)
    a.bt('mine')
    a.label('to_end')
    a.bra('end')
    a.label('mine')
    a.tst(11)
    a.bf('checked')
    # the first image looks after the set
    a.ld('b', 1, 0, 13); a.tst(1); a.bt('stop')                       # be_flag
    a.ld('w', 1, 0x420, 13); a.tst(1); a.bt('stop')                   # vital_new
    a.ld('b', 1, 0x411, 13); a.tst(1); a.bf('stop')                   # team_no: not on point
    a.ld('b', 0, 1, 13); a.w(0x8800 | PL_SILVER_SAMURAI); a.bf('stop')
    a.lit(1, VS_SYS_W); a.w(0x6112); a.w(0x6010); a.w(0x8800 | VS_FIGHT); a.bf('stop')   # vs_st
    a.ld('l', 1, GO, 12); a.tst(1); a.bt('stance')
    a.ld('l', 1, LEFT, 12); a.addi(1, -1); a.st('l', LEFT, 12, 1); a.pl(1); a.bt('checked')
    a.label('stop')
    a.ld('l', 1, SET, 12); a.addi(1, 1); a.st('l', SET, 12, 1)        # ends the set
    a.bra('end')
    a.label('stance')
    a.ld('b', 0, 5, 13); a.tst(0); a.bf('go')                         # routine_1: hit out of it
    a.ld('b', 0, 0x1D0, 13); a.w(0x8800 | N_SUPER); a.bf('go')        # act_st
    a.ld('b', 0, 0x1E9, 13); a.w(0x8800 | SP_BUSHIN); a.bt('checked')
    a.label('go')
    a.imm(1, 1); a.st('l', GO, 12, 1)
    a.label('checked')
    a.ld('l', 1, GO, 12); a.tst(1); a.bt('form')
    a.ld('w', 1, 0x1C, 14)                                            # timer0
    a.imm(2, FORM); a.gt(1, 2); a.bf('follow')
    # forming: the game's own routine, which makes the next image
    a.label('form')
    a.ld('w', 1, 0x1C, 14)
    a.imm(2, HOLD); a.ge(1, 2); a.bt('timed')
    a.st('w', 0x1C, 14, 2)
    a.label('timed')
    a.call(SHL2F_03_MOVE)
    a.bra('keep')
    a.pool()

    # block: r12 = his side's block, r10 = image k's part of it. Uses r1, r2.
    a.label('block')
    a.ld('b', 1, 2, 13)                                               # pl_no
    a.mul(1, SIDE, 2)
    a.lit(12, Sym('samurai_bushin_shadows.ram'))
    a.add(12, 1)
    a.mov(10, 11); a.mul(10, IMAGE, 2)
    a.add(10, 12)
    a.w(0x000B); a.addi(10, IMAGES)                                   # rts

    a.label('follow')
    a.mov(8, 11); a.addi(8, 1); a.mul(8, DELAY, 2)                    # r8 = frames back
    a.ld('l', 1, N, 12)
    a.ge(1, 8)
    a.bt('entry')
    # no entry that old yet: he walks up to the place he left from
    a.ld('l', 2, W_WALK, 14); a.tst(2); a.bf('walking')
    a.imm(2, 1); a.st('l', W_WALK, 14, 2)
    a.imm(5, 0); a.imm(6, 2)
    a.call(PL_CHAR_SET)                                               # 0/2, his walk forward
    a.bra('step')
    a.label('walking')
    a.call(PL_CHAR_MOVE)
    a.label('step')
    a.ld('l', 1, N, 12); a.tst(1); a.bt('no_hit')
    a.sub(8, 1)                                                       # frames left
    a.w(0x485A); a.w(0xF22D)                                          # fr2 = frames left
    a.imm(0, RING_OFF); a.w(0xF0C6)                                   # fr0 = the first entry's pos.x
    a.imm(0, 0x34); a.w(0xF1E6)                                       # fr1 = pos.x
    a.w(0xF011); a.w(0xF023); a.w(0xF100)                             # fr1 += (fr0 - fr1) / fr2
    a.w(0xFE17)                                                       # pos.x
    a.label('no_hit')
    a.imm(1, 0)
    a.st('b', 0x19C, 14, 1)                                           # atck_flag
    a.bra('keep')

    a.label('entry')
    a.mul(8, ENTRY, 2)
    a.ld('l', 9, HEAD, 12)
    a.sub(9, 8)
    a.pz(9)
    a.bt('inring')
    a.imm(2, ENTRY * RING); a.add(9, 2)
    a.label('inring')
    a.imm(2, RING_OFF); a.add(9, 2); a.add(9, 12)
    a.mov(3, 9)
    for off, longs in BLOCKS:
        a.imm(2, off); a.add(2, 14)
        a.copy(2, 3, longs, 1, 0)
    a.ld('l', 1, E_BOX, 9); a.st('l', 0x1C0, 14, 1)                   # frame_box
    a.ld('b', 1, 0x24, 13); a.st('b', 0x24, 14, 1)                    # prio, his now
    # did its attack land since the last frame?
    a.ld('l', 2, I_COST, 10); a.tst(2); a.bt('spent')
    a.ld('b', 1, 0x19E, 14); a.tst(1); a.bt('spent')                  # hit_flag
    a.imm(1, 0); a.st('l', I_COST, 10, 1)
    a.ld('l', 1, HITS, 12); a.sub(1, 2); a.st('l', HITS, 12, 1)
    a.pl(1)
    a.bt('spent')
    a.ld('l', 1, SET, 12); a.addi(1, 1); a.st('l', SET, 12, 1)        # the last: ends the set
    a.bra('end')
    a.pool()
    a.label('spent')
    a.imm(0, E_ATCK); a.w(0x089C); a.extub(8)                         # r8 = atck_no
    a.ld('l', 7, E_CG, 9)                                             # r7 = the animation's place
    a.ld('l', 1, I_ATCK, 10); a.eq(1, 8); a.bf('new')
    a.ld('l', 1, I_CG, 10); a.hs(7, 1); a.bt('same')
    a.label('new')
    a.imm(1, 0); a.st('b', 0x19E, 14, 1)                              # it may hit again
    a.mov(2, 8); a.imm(1, 0x7F); a.w(0x2219); a.mul(2, 28, 1)         # r2 = the record's offset
    a.ld('l', 3, 0x174, 13); a.add(3, 2)                              # his hit_data_tbl
    a.mov(5, 10)
    a.copy(5, 3, 7, 1, 0)
    a.mov(1, 10); a.sub(1, 2); a.st('l', 0x174, 14, 1)                # its own, so that atck_no finds the copy
    a.ld('b', 1, 4, 10); a.extub(1); a.w(0x4109); a.st('b', 4, 10, 1)   # stun / 4
    a.ld('b', 1, 0, 10); a.extub(1)                                   # damage
    a.imm(2, 1)
    a.imm(3, HEAVY); a.hs(1, 3); a.bf('light'); a.imm(2, 2)
    a.label('light')
    a.st('l', I_COST, 10, 2)
    a.w(0x4109)                                                       # damage / 4
    a.tst(1); a.bf('some'); a.imm(1, 1)
    a.label('some')
    a.w(0x2A10)                                                       # mov.b r1,@r10
    a.label('same')
    a.st('l', I_ATCK, 10, 8)
    a.st('l', I_CG, 10, 7)
    a.st('b', 0x1A1, 14, 8)                                           # atck_no
    a.ld('w', 1, E_ATCK + 2, 9); a.st('w', 0x1AC, 14, 1)              # atck_attr
    a.ld('b', 2, E_ATCK + 1, 9)
    a.st('b', 0x19C, 14, 2)                                           # atck_flag: 0x40 if he could hit
    a.tst(2); a.bt('keep')
    a.call(HIT_WORK_SET)

    # the first image keeps his frame
    a.label('keep')
    a.tst(11); a.bf('out')
    a.ld('l', 1, GO, 12); a.tst(1); a.bt('out')
    a.ld('l', 9, HEAD, 12)
    a.mov(8, 9)
    a.imm(2, RING_OFF); a.add(9, 2); a.add(9, 12)
    a.mov(2, 9)
    for off, longs in BLOCKS:
        a.imm(3, off); a.add(3, 13)
        a.copy(2, 3, longs, 1, 0)
    a.ld('l', 1, 0x1C0, 13); a.w(0x2212)                              # frame_box, at E_BOX
    a.ld('b', 1, 0x1A1, 13); a.st('b', E_ATCK, 9, 1)
    a.ld('w', 1, 0x1AC, 13); a.st('w', E_ATCK + 2, 9, 1)
    a.imm(2, 0)
    a.ld('b', 1, 5, 13); a.tst(1); a.bf('cannot')                     # routine_1: thrown, hit, throwing
    a.ld('b', 1, 0x19C, 13); a.tst(1); a.bt('cannot')                 # atck_flag
    a.imm(2, 0x40)
    a.label('cannot')
    a.st('b', E_ATCK + 1, 9, 2)
    a.addi(8, ENTRY)
    a.imm(2, ENTRY * RING); a.eq(8, 2); a.bf('head')
    a.imm(8, 0)
    a.label('head')
    a.st('l', HEAD, 12, 8)
    a.ld('l', 1, N, 12); a.addi(1, 1); a.st('l', N, 12, 1)
    a.label('out')
    a.w(0x4F26)                                                       # lds.l @r15+,pr
    for r in range(14, 8, -1):
        a.w(0x60F6 | r << 8)                                          # mov.l @r15+,rN
    a.w(0x000B)                                                       # rts
    a.w(0x68F6)                                                       #  mov.l @r15+,r8

    # to the game's dissolve
    a.label('end')
    a.imm(1, 2); a.st('b', 4, 14, 1)                                  # routine_0 = shl2f_03_end
    a.imm(1, 0); a.st('b', 0x19C, 14, 1)
    a.imm(5, 20); a.imm(6, 3)
    a.call(PL_CHAR_SET)
    a.bra('out')
    a.pool()
    return a.build(), a.relocs


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    assert E_BOX == 4 * sum(n for _, n in BLOCKS) and DELAY * 5 < RING
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        assert struct.unpack_from('<I', d, VCOUNTER_LIT)[0] == 0x8C054D04, name
        assert list(struct.unpack_from('<8H', d, REC_OFF)) == REC, name
        L += [f'file /{name}    # Silver Samurai, code copy {"ABCDEF"[k]}',
              caves.edit_line(f'{VCOUNTER_LIT:08X}', d[VCOUNTER_LIT:VCOUNTER_LIT + 4], '{samurai_bushin_shadows.com}',
                              'pl2f_com_ck: pl_vcounter_ck -> it, then Bushin\'s command')]
    boot = game_files.read('1ST_READ.BIN')
    old = boot[MOVE_ENTRY - 0x8C010000:][:4]
    assert struct.unpack('<I', old)[0] == SHL2F_03_MOVE
    com, rc = command_piece(COM_W9, SP_BUSHIN, rec_off=REC_OFF, bar=True)
    move, rm = code_move()
    L += ['', 'file /1ST_READ.BIN',
          caves.edit_line(MOVE_ENTRY, old, '{samurai_bushin_shadows.move}', 'shl2f_03_jmp[1]: shl2f_03_move -> the shadows'),
          '', '# The code: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('samurai_bushin_shadows.com', com, rc, note='pl_vcounter_ck, then Bushin\'s command, with a bar')
    L += caves.piece_lines('samurai_bushin_shadows.move', move, rm, note='an image\'s frame')
    L += caves.piece_lines('samurai_bushin_shadows.ram', bytes(2 * SIDE), note='two sides: their state and his history')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({len(com) + len(move)} bytes of code, {2 * SIDE} of data)')


if __name__ == '__main__':
    main()
