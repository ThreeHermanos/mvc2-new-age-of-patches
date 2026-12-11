"""Custom Combo shadows, the picture (Marvelous Mayhem): writes patches/custom_combo_draw.patch.

  python tools/custom_combo_draw.py [DIR]       (DIR defaults to patches/)

While a character's Custom Combo is on (tools/custom_combo.py), blue,
see-through copies of it follow it, as in Street Fighter Alpha 3: shadow k shows
the character's own pose and place k * DELAY frames ago, for k = 1 to SHADOWS,
both read while the game runs from the character's entry in the piece
custom_combo.shadows (2 bytes a character id; 2 shadows 8 frames apart unless the
feature custom_combo_shadows sets others for that character). They are drawn
behind the character and go when Custom Combo ends. This is only the picture;
the shadows' hits are another patch (custom_combo_hits), which reads the same
settings.

How it works (1ST_READ.BIN; the code, the history and the shadow objects are
pieces the build places in free space, tools/caves.py):

 1. How the game draws a character. Every frame the draw routine (three variants:
    0x8C03E0E4, 0x8C03E504, 0x8C03E91C) clears the draw lists (0x8C045208), runs
    the character loop 0x8C043F60 and then the four effect-object lists
    (0x8C04508E with r4 = 3, 4, 1, 2, called through a literal in each variant).
    For each object those run 0x8C033B0A (puts the sprite's tiles in this frame's
    tile cache, 0x180 entries at most: returns -1 when full, and stores the start
    at +0xDC) and 0x8C04515E (puts a pointer to the object in the draw list of its
    layer +0x24, 96 at most, kept in order of +0x31: lower first). Later the
    renderer (0x8C0308C4) walks the lists in order; for an object with +3 == 0
    (the characters) 0x8C03093C works out the screen place and size from +0x34..3C
    (x, y, z), +0x48 (turn), +0x4C/+0x4E, +0x50/+0x54 (scale), +0x130 (facing),
    +0x14D/+0x168, then calls 0x8C034BEA through the literal 0x8C030AEC, which
    draws the sprite +0x144 (+0x140..+0x153 is the current animation frame) from
    the tables +0x15C/+0x160 (+0x180/+0x1A4 for 0x8000 sprites), palette
    +0x12D/+0x12E, with the alpha +0x108 (1.0 for characters). Each object drawn
    in a layer lies a little in front of the ones before it, so the lower +0x31
    is behind. The sprite's colour is white times the alpha, unless the draw
    flags 0x8C1F9D88 have 0x2000: then it is the colour 0x8C16BE50 (R, G, B
    floats) times the alpha (0x8C124B40 in the quad routine 0x8C1244B0).
    Characters: +3 = 0, +0x31 = 0, +0x108 = 1.0, layer 5 or 6 (live recordings).
 2. History. After the fourth effect list (r4 = 2: the literals 0x8C03E1E4,
    0x8C03E610, 0x8C03E970 point at `lists`, which calls 0x8C04508E and then
    `pass` for that one), once per game frame (the frame counter 0x8C268250 has
    changed), the render fields of the 6 character structs (RANGES: +0x12C..+0x133,
    +0x34..+0x3F, +0x48..+0x57, +0x140..+0x153) go into a ring of RING entries per
    character, so the last MAX_SHADOWS * MAX_DELAY frames are always there.
 3. Shadows. For each visible character (+0x12C) whose Custom Combo is on (the
    slot's time left, custom_combo.state + ((char >> 10) & 7) * 8, +0 u16, is not
    0, and +4, the frame the slot last ran, is at most STALE frames ago), shadow 2
    then shadow 1: if the character was visible then, its shadow object (a piece
    of GHOST bytes, as much of the struct as the drawing reads) is the character
    struct now, with the RANGES from that frame of the history put back, alpha
    +0x108 = SHADOW_ALPHAS, and +0x31 one lower (behind the character and its
    other shadow); then 0x8C033B0A on it, and if the tile cache had room,
    0x8C04515E. Coming after every character and effect, the shadows only use tile
    cache that nothing else needed this frame.
 4. Tint. The literal 0x8C030AEC (0x8C034BEA, only the renderer's character path
    uses it) points at `tint`: for a shadow object it sets 0x2000 in the draw
    flags and the colour 0x8C16BE50 to SHADOW_RGB, draws, and puts both back.

What this reads of Custom Combo: the piece custom_combo.state, 8 bytes per slot
(char >> 10) & 7: +0 time left (u16, 0 = off), +4 the frame counter when the
slot last ran (u32).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402
from custom_combo import MAX_SHADOWS, MAX_DELAY  # noqa: E402
from speed_up import mova  # noqa: E402

# How many shadows and how far apart: read while the game runs from the piece
# custom_combo.shadows (2 bytes a character id: shadows, frames between them;
# tools/custom_combo.py),
# so the history keeps enough for the most: MAX_SHADOWS * MAX_DELAY frames.
SHADOW_ALPHAS = (0.6, 0.45, 0.3)    # how solid shadow 1, 2, 3 are (1.0 = solid)
SHADOW_RGB = (0.3, 0.5, 1.0)        # the colour the sprite is multiplied by
STALE = 180                         # frames since the slot last ran: off (custom_combo GAP)

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
LOAD = 0x8C010000
OUT = ROOT / 'patches'

LIST_LITS = (0x8C03E1E4, 0x8C03E610, 0x8C03E970)   # 0x8C04508E in the three draw variants
LISTS = 0x8C04508E             # an effect-object list (r4 = which); 2 is the last one drawn
LAST_LIST = 2
DRAW_LIT = 0x8C030AEC          # the renderer's character path calls the sprite draw through it
DRAW = 0x8C034BEA              # draw an object's sprite (r4 = object) -> r0
SETUP = 0x8C033B0A             # tiles into this frame's cache (r4 = object) -> r0, -1 if full
INSERT = 0x8C04515E            # into the draw list of its layer (r4 = object)
CHARS, STRIDE, COUNT = 0x8C268340, 0x5A4, 6
FRAME = 0x8C268250             # frame counter (u32)
FLAGS = 0x8C1F9D88             # draw flags; 0x2000: colour COLOR instead of white
COLOR = 0x8C16BE50             # R, G, B floats
USE_COLOR = 0x2000

# Render fields kept for each frame: (offset, longs). +0x12C first: its first byte
# is "visible".
RANGES = ((0x12C, 2), (0x34, 3), (0x48, 4), (0x140, 5))
ESIZE = 4 * sum(n for _, n in RANGES)          # bytes per character per frame
RING = MAX_SHADOWS * MAX_DELAY + 1             # frames kept
RINGB = RING * ESIZE                           # bytes per character
GHOST = 0x1A8                                  # struct bytes a shadow object holds
HDR = 16                                       # ring piece: +0 last frame, +4 this frame's entry


def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))


def code_pass():
    """lists (r4 = list): the list, then, after the last one, the shadows."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2F46)                # mov.l r4,@-r15
    a.movl(0, 'LISTS')         # mov.l LISTS,r0
    a.w(0x400B)                # jsr @r0               the effect list
    a.w(0x0009)                #  nop
    a.w(0x64F6)                # mov.l @r15+,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6043)                # mov r4,r0
    a.w(0x8800 | LAST_LIST)    # cmp/eq #2,r0          the last list drawn
    a.bt('pass')
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop

    a.label('pass')
    a.w(0x4F22)                # sts.l pr,@-r15
    for r in range(8, 15):
        a.w(0x2F06 | r << 4)   # mov.l rN,@-r15        r8..r14
    a.movl(13, 'RAM')          # mov.l RAM,r13         +0 last frame, +4 this frame's entry
    a.movl(1, 'FRAME')         # mov.l FRAME,r1
    a.w(0x6112)                # mov.l @r1,r1          now
    a.w(0x62D2)                # mov.l @r13,r2         last frame kept
    a.w(0xEC00)                # mov #0,r12            keep this frame? not yet
    a.w(0x3210)                # cmp/eq r1,r2
    a.bt('chars')              # kept already
    a.w(0x2D12)                # mov.l r1,@r13
    a.w(0x52D1)                # mov.l @(4,r13),r2
    a.w(0x7200 | ESIZE)        # add #ESIZE,r2         next entry
    a.movw(3, 'KRINGB')        # mov.w RINGB,r3
    a.w(0x3232)                # cmp/hs r3,r2
    a.bf('nowrap')
    a.w(0xE200)                # mov #0,r2
    a.label('nowrap')
    a.w(0x1D21)                # mov.l r2,@(4,r13)
    a.w(0xEC01)                # mov #1,r12            keep this frame
    a.label('chars')
    a.movl(14, 'CHARS')        # mov.l CHARS,r14       character
    a.movl(11, 'RINGS')        # mov.l RINGS,r11       its history
    a.movl(10, 'GHOSTS')       # mov.l GHOSTS,r10      its two shadow objects
    a.w(0xE900 | COUNT)        # mov #6,r9
    a.label('loop')
    a.w(0x2CC8)                # tst r12,r12
    a.bt('drawn')
    a.w(0x52D1)                # mov.l @(4,r13),r2
    a.w(0x32BC)                # add r11,r2            this frame's entry
    for off, n in RANGES:      # keep the render fields
        if off < 0x80:
            a.w(0xE100 | off)  # mov #off,r1
        else:
            a.movw(1, f'K{off:X}')
        a.w(0x31EC)            # add r14,r1
        for _ in range(n):
            a.w(0x6016)        # mov.l @r1+,r0
            a.w(0x2202)        # mov.l r0,@r2
            a.w(0x7204)        # add #4,r2
    a.label('drawn')
    a.movw(0, 'K12C')          # mov.w 0x12C,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    visible
    a.w(0x2008)                # tst r0,r0
    a.bt('next')
    a.w(0x61E3)                # mov r14,r1
    a.w(0x4119)                # shlr8 r1
    a.w(0x4109)                # shlr2 r1
    a.w(0xE007)                # mov #7,r0
    a.w(0x2109)                # and r0,r1
    a.w(0x4108)                # shll2 r1
    a.w(0x4100)                # shll r1               8 bytes a slot
    a.movl(0, 'CC')            # mov.l CC,r0
    a.w(0x310C)                # add r0,r1             this slot's Custom Combo state
    a.w(0x6011)                # mov.w @r1,r0          time left
    a.w(0x600D)                # extu.w r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('next')               # off
    a.w(0x5211)                # mov.l @(4,r1),r2      the frame it last ran
    a.movl(3, 'FRAME')         # mov.l FRAME,r3
    a.w(0x6332)                # mov.l @r3,r3
    a.w(0x3328)                # sub r2,r3
    a.movw(2, 'KSTALE')        # mov.w STALE,r2
    a.w(0x3326)                # cmp/hi r2,r3
    a.bt('next')               # left over from long ago (tagged out)
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x300C)                # add r0,r0             2 bytes a character
    a.movl(1, 'SHAD')          # mov.l SHAD,r1
    a.w(0x310C)                # add r0,r1             its shadows, frames between
    a.w(0x6010)                # mov.b @r1,r0          setting: shadows
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('next')               # none
    a.label('kloop')           # shadow k (r0), the farthest first
    a.w(0x2F06)                # mov.l r0,@-r15        k
    a.w(0x6503)                # mov r0,r5
    a.w(0x84E1)                # mov.b @(1,r14),r0     character id
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x300C)                # add r0,r0
    a.movl(1, 'SHAD')          # mov.l SHAD,r1
    a.w(0x310C)                # add r0,r1
    a.w(0x8411)                # mov.b @(1,r1),r0      setting: frames between shadows
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x250E)                # mulu.w r0,r5
    a.w(0x051A)                # sts macl,r5           k * delay frames behind
    a.w(0xE000 | ESIZE)        # mov #ESIZE,r0
    a.w(0x250E)                # mulu.w r0,r5
    a.w(0x051A)                # sts macl,r5           as bytes of history
    a.w(0x60F2)                # mov.l @r15,r0
    a.w(0x70FF)                # add #-1,r0            k - 1
    a.movw(6, 'KGHOST')        # mov.w GHOST,r6
    a.w(0x260E)                # mulu.w r0,r6
    a.w(0x061A)                # sts macl,r6
    a.w(0x36AC)                # add r10,r6            shadow k's object
    a.w(0x4008)                # shll2 r0
    a.w(0x6103)                # mov r0,r1
    mova(a, 'ALPHA0')          # mova ALPHA0,r0
    a.w(0x071E)                # mov.l @(r0,r1),r7     shadow k's alpha
    a.bsr('shadow')
    a.w(0x0009)                #  nop
    a.w(0x60F6)                # mov.l @r15+,r0
    a.w(0x4010)                # dt r0
    a.bf('kloop')
    a.label('next')
    a.movw(0, 'KSTRIDE')       # mov.w 0x5A4,r0
    a.w(0x3E0C)                # add r0,r14
    a.movw(0, 'KRINGB')        # mov.w RINGB,r0
    a.w(0x3B0C)                # add r0,r11
    a.movw(0, 'KGHOSTS')       # mov.w MAX_SHADOWS*GHOST,r0
    a.w(0x3A0C)                # add r0,r10
    a.w(0x4910)                # dt r9
    a.bt('done')
    bra(a, 'loop')
    a.w(0x0009)                #  nop
    a.label('done')
    for r in range(14, 7, -1):
        a.w(0x60F6 | r << 8)   # mov.l @r15+,rN
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop

    # shadow(r5 = delay * ESIZE, r6 = shadow object, r7 = alpha): r14 character,
    # r11 its history, r13 the ring header. Uses r8.
    a.label('shadow')
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6863)                # mov r6,r8
    a.w(0x51D1)                # mov.l @(4,r13),r1
    a.w(0x3158)                # sub r5,r1             that frame's entry
    a.w(0x4111)                # cmp/pz r1
    a.bt('inring')
    a.movw(2, 'KRINGB')        # mov.w RINGB,r2
    a.w(0x312C)                # add r2,r1
    a.label('inring')
    a.w(0x31BC)                # add r11,r1
    a.w(0x6010)                # mov.b @r1,r0          visible then
    a.w(0x2008)                # tst r0,r0
    a.bt('sret')
    a.w(0x62E3)                # mov r14,r2
    a.w(0x6383)                # mov r8,r3
    a.w(0xE000 | GHOST // 4)   # mov #GHOST/4,r0
    a.label('copy')            # the character as it is now
    a.w(0x6426)                # mov.l @r2+,r4
    a.w(0x4010)                # dt r0
    a.w(0x2342)                # mov.l r4,@r3
    a.f(lambda pc, L: 0x8F00 | Asm._d8(L['copy'] - pc - 4))   # bf/s copy
    a.w(0x7304)                #  add #4,r3
    for off, n in RANGES:      # with that frame's render fields
        if off < 0x80:
            a.w(0xE300 | off)  # mov #off,r3
        else:
            a.movw(3, f'K{off:X}')
        a.w(0x338C)            # add r8,r3
        for _ in range(n):
            a.w(0x6016)        # mov.l @r1+,r0
            a.w(0x2302)        # mov.l r0,@r3
            a.w(0x7304)        # add #4,r3
    a.movw(0, 'K108')          # mov.w 0x108,r0
    a.w(0x0876)                # mov.l r7,@(r0,r8)     alpha
    a.w(0xE031)                # mov #0x31,r0
    a.w(0x028C)                # mov.b @(r0,r8),r2     draw order
    a.w(0xE380)                # mov #-128,r3
    a.w(0x3230)                # cmp/eq r3,r2
    a.bt('order')
    a.w(0x72FF)                # add #-1,r2            behind the character
    a.w(0x0824)                # mov.b r2,@(r0,r8)
    a.label('order')
    a.movl(0, 'SETUP')         # mov.l SETUP,r0
    a.w(0x400B)                # jsr @r0               its tiles
    a.w(0x6483)                #  mov r8,r4
    a.w(0x88FF)                # cmp/eq #-1,r0
    a.bt('sret')               # tile cache full: not drawn
    a.movl(0, 'INSERT')        # mov.l INSERT,r0
    a.w(0x400B)                # jsr @r0               into the draw list
    a.w(0x6483)                #  mov r8,r4
    a.label('sret')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop

    a.word('KRINGB', RINGB)
    a.word('K12C', 0x12C)
    a.word('K140', 0x140)
    a.word('K108', 0x108)
    a.word('KSTALE', STALE)
    a.word('KGHOST', GHOST)
    a.word('KGHOSTS', MAX_SHADOWS * GHOST)
    a.word('KSTRIDE', STRIDE)
    a.long('LISTS', LISTS)
    a.long('RAM', Sym('custom_combo_draw.ring'))
    a.long('RINGS', Sym('custom_combo_draw.ring', HDR))
    a.long('GHOSTS', Sym('custom_combo_draw.ghosts'))
    a.long('FRAME', FRAME)
    a.long('CHARS', CHARS)
    a.long('CC', Sym('custom_combo.state'))
    a.long('SHAD', Sym('custom_combo.shadows'))
    for k, alpha in enumerate(SHADOW_ALPHAS):      # one after another: a table
        a.long(f'ALPHA{k}', f32(alpha))
    a.long('SETUP', SETUP)
    a.long('INSERT', INSERT)
    return a.build(), a.relocs, a.labels


def code_tint():
    """The sprite draw (r4 = object): a shadow object is drawn in SHADOW_RGB."""
    a = Asm(0x8C000000)
    a.movl(1, 'START')         # mov.l START,r1
    a.w(0x3412)                # cmp/hs r1,r4
    a.bf('plain')
    a.movl(1, 'END')           # mov.l END,r1
    a.w(0x3412)                # cmp/hs r1,r4
    a.bt('plain')
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(1, 'FLAGS')         # mov.l FLAGS,r1
    a.w(0x6212)                # mov.l @r1,r2
    a.w(0x2F26)                # mov.l r2,@-r15        the flags, to put back
    a.movw(3, 'KUSE')          # mov.w 0x2000,r3
    a.w(0x223B)                # or r3,r2
    a.w(0x2122)                # mov.l r2,@r1          the colour instead of white
    a.movl(1, 'COLOR')         # mov.l COLOR,r1
    for k in range(3):
        a.w(0x5210 | k)        # mov.l @(k*4,r1),r2
        a.w(0x2F26)            # mov.l r2,@-r15        the colour, to put back
    for k, name in enumerate(('RED', 'GREEN', 'BLUE')):
        a.movl(2, name)        # mov.l name,r2
        a.w(0x1120 | k)        # mov.l r2,@(k*4,r1)
    a.movl(1, 'DRAW')          # mov.l DRAW,r1
    a.w(0x410B)                # jsr @r1               draw it (r0 = what it returns)
    a.w(0x0009)                #  nop
    a.movl(1, 'COLOR')         # mov.l COLOR,r1
    for k in (2, 1, 0):
        a.w(0x62F6)            # mov.l @r15+,r2
        a.w(0x1120 | k)        # mov.l r2,@(k*4,r1)
    a.movl(1, 'FLAGS')         # mov.l FLAGS,r1
    a.w(0x62F6)                # mov.l @r15+,r2
    a.w(0x2122)                # mov.l r2,@r1
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.label('plain')
    a.movl(0, 'DRAW')          # mov.l DRAW,r0
    a.w(0x402B)                # jmp @r0
    a.w(0x0009)                #  nop
    a.word('KUSE', USE_COLOR)
    a.long('START', Sym('custom_combo_draw.ghosts'))
    a.long('END', Sym('custom_combo_draw.ghosts', COUNT * MAX_SHADOWS * GHOST))
    a.long('FLAGS', FLAGS)
    a.long('COLOR', COLOR)
    for name, v in zip(('RED', 'GREEN', 'BLUE'), SHADOW_RGB):
        a.long(name, f32(v))
    a.long('DRAW', DRAW)
    return a.build(), a.relocs


HEADER = f"""# Custom Combo shadows, the picture (Marvelous Mayhem). Generated by
# tools/custom_combo_draw.py; edit that, not this file.
#
# While Custom Combo is on, blue see-through copies of the character follow it,
# drawn behind it: how many and how far apart is set per character in
# custom_combo.shadows (tools/custom_combo.py; 2, 8 frames apart, unless
# custom_combo_shadows sets others). See tools/custom_combo_draw.py for how it works."""


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')

    def u32(addr):
        return struct.unpack_from('<I', d, addr - LOAD)[0]

    for lit in LIST_LITS:
        assert u32(lit) == LISTS, hex(lit)
    assert u32(DRAW_LIT) == DRAW
    assert u32(0x8C044014) == SETUP and u32(0x8C044010) == INSERT   # the character loop's own
    assert d[LISTS - LOAD:LISTS - LOAD + 2] == bytes.fromhex('e6 2f')
    assert all(off % 4 == 0 for off, _ in RANGES) and RANGES[0][0] == 0x12C
    assert ESIZE < 0x80 and GHOST // 4 < 0x80 and GHOST % 4 == 0
    assert len(SHADOW_ALPHAS) == MAX_SHADOWS and RING * ESIZE < 0x8000 and MAX_SHADOWS * GHOST < 0x8000

    pc, prel, plabels = code_pass()
    tc, trel = code_tint()
    old = lambda a: d[a - LOAD:a - LOAD + 4]      # noqa: E731
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    for lit in LIST_LITS:
        L.append(caves.edit_line(lit, old(lit), '{custom_combo_draw.lists}',
                                 'effect lists: the shadows after the last one'))
    L.append(caves.edit_line(DRAW_LIT, old(DRAW_LIT), '{custom_combo_draw.tint}',
                             "the renderer's character sprite draw: shadows in blue"))
    L += ['', '# The code and data: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('custom_combo_draw.lists', pc, prel,
                           labels={'custom_combo_draw.lists:pass': plabels['pass'] - 0x8C000000,
                                   'custom_combo_draw.lists:shadow': plabels['shadow'] - 0x8C000000},
                           note='effect list, then history and shadows')
    L += caves.piece_lines('custom_combo_draw.tint', tc, trel,
                           note='a shadow object drawn in blue')
    L += caves.piece_lines('custom_combo_draw.ring', bytes(HDR + COUNT * RINGB),
                           note=f'last frame, entry; {RING} frames of render fields per character')
    L += caves.piece_lines('custom_combo_draw.ghosts', bytes(COUNT * MAX_SHADOWS * GHOST),
                           note=f'{MAX_SHADOWS} shadow objects per character')
    out = outdir / 'custom_combo_draw.patch'
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out}: code {len(pc)} + {len(tc)} bytes, '
          f'data {HDR + COUNT * RINGB} + {COUNT * MAX_SHADOWS * GHOST} bytes')


if __name__ == '__main__':
    main()
