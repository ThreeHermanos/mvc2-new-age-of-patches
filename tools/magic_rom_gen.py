"""Generate the 8-way air dash and Magic ROM patches: a shared core and one patch
per character for each.

  python tools/magic_rom_gen.py

  patches/air_dash.patch               air dash core: routing + shared code in 1ST_READ
  patches/air_dash/<character>.patch   one character's 8-way air dash (data only)
  patches/magic_rom.patch              Magic ROM core: the down+LK hook in 1ST_READ
  patches/magic_rom/<character>.patch  one character's down+LK and air MP/MK (data only)

The 8-way air dash (feature air_dash.<character>) is the shared one of Storm,
Magneto and Dhalsim. A Magic ROM character (magic_rom.<character>) gets that air
dash (the feature needs air_dash.<character>), plus
  1. an air down+LK with Magneto's j.d+LK hit (knocks the opponent slightly down),
     unless they keep an air down+LK move of their own,
  2. 20 frames of hitstun on their air MP and air MK (Magneto's value).
Every character without an air dash of their own can be picked (40, Sentinel
included; Abyss is the boss), and six whose air dash only goes forward (Chun-Li,
Anakaris, Morrigan, Rogue, Tron, Omega Red: it becomes the 8-way one). Reads the
original files in game/; see the headers written into the two core patches for
how it works. Run the build afterwards.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
from caves import Sym  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / 'game'
AIR_CORE = ROOT / 'patches' / 'air_dash.patch'
AIR_DIR = ROOT / 'patches' / 'air_dash'
CORE = ROOT / 'patches' / 'magic_rom.patch'
CHARDIR = ROOT / 'patches' / 'magic_rom'
B = 0x8C010000
CODE = 0x0CE30000          # S_PLxxA link address

NAMES = [n.replace('_', ' ') for n in
         ('Ryu Zangief Guile Morrigan Anakaris Strider Cyclops Wolverine Psylocke Iceman '
          'Rogue Captain_America Spider-Man Hulk Venom Doom Tron Jill Hayato Ruby_Heart '
          'SonSon Amingo Marrow Cable Abyss_1 Abyss_2 Abyss_3 Chun-Li Mega_Man Roll Akuma '
          'B.B._Hood Felicia Charlie Sakura Dan Cammy Dhalsim M._Bison Ken Gambit '
          'Juggernaut Storm Sabretooth Magneto Shuma-Gorath War_Machine Silver_Samurai '
          'Omega_Red Spiral Colossus Iron_Man Sentinel Blackheart Thanos Jin '
          'Captain_Commando Bone_Wolverine Servbot').split()]


def slug(i):
    """Feature-id-safe name: 'Captain America' -> 'captain_america', 'B.B. Hood' -> 'bb_hood'."""
    return ''.join(ch for ch in NAMES[i].lower().replace(' ', '_').replace('-', '_')
                   if ch.isalnum() or ch == '_')


# ---------------------------------------------------------------- who
# No air dash of their own. Abyss (boss) is left out.
CANDIDATES = [0x00, 0x01, 0x02, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0B, 0x0D, 0x11, 0x12,
              0x13, 0x15, 0x16, 0x17, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22, 0x23,
              0x24, 0x26, 0x27, 0x28, 0x29, 0x2B, 0x2D, 0x2F, 0x31, 0x32, 0x34, 0x36,
              0x37, 0x38, 0x39, 0x3A]
# Their own air dash only goes forward: it is replaced by the 8-way one. Their move
# checks start that dash on P+P before the Magic ROM check would see it, so they
# are 'dash first' too.
FORWARD_DASH = [0x1B, 0x04, 0x03, 0x0A, 0x10, 0x30]   # Chun-Li, Anakaris, Morrigan,
CANDIDATES += FORWARD_DASH                            # Rogue, Tron, Omega Red
# The 32 of the first Magic ROM (before every character could be picked).
ORIGINAL = [c for c in CANDIDATES if c not in
            {0x17, 0x01, 0x29, 0x3A, 0x05, 0x0D, 0x31, 0x34} | set(FORWARD_DASH)]
assert len(ORIGINAL) == 32
# Keep their own air down+LK move (their selector picks another move for it).
OWN_DOWN_LK = {0x06, 0x01, 0x04}                      # Cyclops, Zangief, Anakaris
# Keep their own air down+LK animation and hitbox, with the Magic ROM hit:
# the record their selector picks for it.
TAKEOVER_DOWN_LK = {0x21: 21}                         # Charlie
# Try the air dash before their own move checks: Zangief's lariat (P+P) would
# otherwise take the dash input first.
DASH_FIRST = {0x01} | set(FORWARD_DASH)                # Zangief + the forward dashers

# Hit records each selector picks for a plain air LK / MP / MK (found by running
# every selector in an SH-4 interpreter): 15 / 13 / 16 except these.
REC_LK = {0x1E: 22, 0x27: 20}                         # Akuma, Ken
REC_MP = {0x00: 21}                                   # Ryu
REC_MK = {0x1E: 23, 0x27: 21}                         # Akuma, Ken
HITSTUN = 20

# These keep their own group 26 instead of the jump. M. Bison's is unused.
# Captain America's is his thrown shield's 9 animations: swapped for the jump, the
# shield drew as a jumping Captain America. Kept, his air dash shows the shield
# animations instead (dash entries 2-17 overlap the shield's 0-8, so no data-only
# split exists).
KEEP_GROUP26 = {0x26, 0x0B}                           # M. Bison, Captain America

# Action 0x1A routes (offsets from 0x8C05AD08, the braf base) = the original
# compare chain's targets. Magic ROM characters get R_8WAY from their own patch.
R_PERCHAR, R_ROGUE, R_FLYER, R_8WAY, R_BLACKHEART, R_DEFAULT = 0x34, 0x42, 0x48, 0x70, 0x76, 0x7C
ROUTE = {i: R_DEFAULT for i in range(0x3B)}
ROUTE.update({i: R_PERCHAR for i in (0x03, 0x0C, 0x0E, 0x10, 0x14, 0x30)})
ROUTE[0x0A] = R_ROGUE
ROUTE.update({i: R_FLYER for i in (0x0F, 0x2E, 0x33)})
NATIVE_8WAY = (0x25, 0x2A, 0x2C)                      # Dhalsim, Storm, Magneto
ROUTE.update({i: R_8WAY for i in NATIVE_8WAY})
ROUTE[0x35] = R_BLACKHEART
ROUTE_NAME = {R_PERCHAR: "own code (+0x54)", R_ROGUE: "Rogue's", R_FLYER: "flight-type",
              R_8WAY: "8-way", R_BLACKHEART: "Blackheart's", R_DEFAULT: "default"}
ROUTES = 0x8C151274                                   # u16 per id, low byte = route

# Magneto's j.d+LK record differs from his j.LK record in these bytes:
CLEAR_B1 = 0x40             # byte 1 bit 6 clear: airborne victim knocked along bytes 8/9
ANGLE, SPEED = 0x1A, 0x02   # byte 8 direction (32 steps, 26 = downward); byte 9 speed
DLK_HITSTUN = 14            # byte 6, Magneto's j.d+LK; a j.LK with more (Akuma, Ken: 20) keeps it

# ---------------------------------------------------------------- shared code
AIRDASH = 0x8C054184        # air dash check (8-way); nonzero = dash started
DASHBUF = 0x8C053E00        # dash-input routine every move-check chain calls last
GATE = 0x8C053D10           # where the gate (0x8C053CF4) tail-calls the chain (table entry 1)
SELCALL = 0x8C052CB2        # 0x8C052CA8's call of the normal-attack selector (table entry 2)
CAVE, CAVE_END = 0x8C120680, 0x8C1207F0   # unused library code: nothing on the disc refers to it
TBL = (CAVE_END - 2 * 0x3B) & ~3          # u16 per character id
ON, FIRST = 0x20, 0x40                    # table byte 0: J (bits 0-4) | ON | FIRST; byte 1: R


class Asm:
    """Just enough SH-4 to place code with labels and PC-relative literals. A
    .long of a caves.Sym (a piece's address, known only when the build places the
    pieces) is left as a hole: build() lists them in self.relocs as
    (offset, 'abs', Sym)."""

    def __init__(self, base):
        self.base, self.items, self.labels, self.relocs = base, [], {}, []

    def label(self, name):
        self.items.append(('label', name))

    def w(self, word):
        self.items.append(('w', word))

    def f(self, fn):                       # fn(pc, labels) -> word
        self.items.append(('f', fn))

    def bsr(self, l):
        self.f(lambda pc, L: 0xB000 | (((L[l] - pc - 4) // 2) & 0xFFF))

    def bt(self, l):
        self.f(lambda pc, L: 0x8900 | self._d8(L[l] - pc - 4))

    def bf(self, l):
        self.f(lambda pc, L: 0x8B00 | self._d8(L[l] - pc - 4))

    def movl(self, n, l):                  # mov.l @(disp,PC),Rn
        def fn(pc, L):
            d = L[l] - ((pc & ~3) + 4)
            assert d % 4 == 0 and 0 <= d // 4 < 256, (l, d)
            return 0xD000 | n << 8 | d // 4
        self.f(fn)

    def movw(self, n, l):                  # mov.w @(disp,PC),Rn
        def fn(pc, L):
            d = L[l] - pc - 4
            assert d % 2 == 0 and 0 <= d // 2 < 256, (l, d)
            return 0x9000 | n << 8 | d // 2
        self.f(fn)

    def long(self, l, v):
        self.items.append(('align',))
        self.label(l)
        self.items.append(('long', v))

    def word(self, l, v):
        self.label(l)
        self.w(v)

    @staticmethod
    def _d8(d):
        assert d % 2 == 0 and -256 <= d < 256, d
        return (d // 2) & 0xFF

    def build(self):
        for pass_ in (0, 1):
            pc, out, self.relocs = self.base, bytearray(), []
            for it in self.items:
                if it[0] == 'label':
                    self.labels[it[1]] = pc
                elif it[0] == 'align':
                    while pc % 4:
                        out += b'\x09\x00'
                        pc += 2
                elif it[0] == 'long':
                    v = it[1]
                    if isinstance(v, Sym):
                        self.relocs.append((pc - self.base, 'abs', v))
                        v = 0
                    out += struct.pack('<I', v)
                    pc += 4
                else:
                    word = it[1] if it[0] == 'w' else (it[1](pc, self.labels) if pass_ else 0)
                    out += struct.pack('<H', word)
                    pc += 2
        return bytes(out)


def shared_code():
    a = Asm(CAVE)
    # look(r4 = character) -> r0 = its table entry, or 0 if its air-dash route is not
    # the 8-way one. Clobbers r1-r3.
    a.label('look')
    a.w(0x8441)            # mov.b @(1,r4),r0      character id
    a.movl(1, 'ROUTES')    # mov.l ROUTES,r1
    a.w(0x600C)            # extu.b r0,r0
    a.w(0x300C)            # add r0,r0
    a.w(0x021C)            # mov.b @(r0,r1),r2     route byte
    a.movl(1, 'TBL')       # mov.l TBL,r1
    a.w(0x001D)            # mov.w @(r0,r1),r0     table entry
    a.w(0xE370)            # mov #0x70,r3
    a.w(0x3230)            # cmp/eq r3,r2
    a.w(0x0329)            # movt r3
    a.w(0x633B)            # neg r3,r3             -1 if 8-way, else 0
    a.w(0x000B)            # rts
    a.w(0x2039)            #  and r3,r0

    # late: replaces the start of 0x8C053E00, which every chain calls last.
    # ON and not FIRST: try the air dash; on success return to the chain's exit
    # (skipping 0x8C053E00 and the chain's tail call, like Magneto's own chain).
    a.label('late')
    a.w(0x4F22)            # sts.l pr,@-r15
    a.bsr('look')
    a.w(0x2F46)            #  mov.l r4,@-r15
    a.w(0xC960)            # and #0x60,r0
    a.w(0x8800 | ON)       # cmp/eq #ON,r0
    a.bf('late_no')
    a.movl(0, 'AIRDASH')   # mov.l AIRDASH,r0
    a.w(0x400B)            # jsr @r0
    a.w(0x64F2)            #  mov.l @r15,r4
    a.w(0x600C)            # extu.b r0,r0
    a.w(0x2008)            # tst r0,r0
    a.bt('late_no')
    a.w(0x64F6)            # mov.l @r15+,r4
    a.w(0x4F26)            # lds.l @r15+,pr        return address in the chain
    a.w(0x012A)            # sts pr,r1
    a.movw(2, 'K4F26')     # mov.w 0x4F26,r2
    a.w(0x7102)            # add #2,r1
    a.label('late_scan')   # the chain's exit is the next 'lds.l @r15+,pr'
    a.w(0x6015)            # mov.w @r1+,r0
    a.w(0x3020)            # cmp/eq r2,r0
    a.bf('late_scan')
    a.w(0x71FE)            # add #-2,r1
    a.w(0x412A)            # lds r1,pr
    a.w(0x000B)            # rts
    a.w(0x0009)            #  nop
    a.label('late_no')
    a.w(0x64F6)            # mov.l @r15+,r4
    a.w(0x4F26)            # lds.l @r15+,pr
    a.w(0x2FE6)            # mov.l r14,@-r15       the 6 instructions the jump replaced
    a.w(0x2FD6)            # mov.l r13,@-r15
    a.w(0x2FC6)            # mov.l r12,@-r15
    a.w(0x2FB6)            # mov.l r11,@-r15
    a.w(0x4F22)            # sts.l pr,@-r15
    a.movl(0, 'RET')       # mov.l 0x8C053E0C,r0
    a.w(0x402B)            # jmp @r0
    a.w(0x7FFC)            #  add #-4,r15

    # gate: the gate's tail call of the chain lands here (r4 = character, the
    # gate's frame already popped). ON and FIRST: try the air dash first.
    a.label('gate')
    a.w(0x4F22)            # sts.l pr,@-r15
    a.bsr('look')
    a.w(0x2F46)            #  mov.l r4,@-r15
    a.w(0xC960)            # and #0x60,r0
    a.w(0x8800 | ON | FIRST)  # cmp/eq #0x60,r0
    a.bf('gate_chain')
    a.movl(0, 'AIRDASH')   # mov.l AIRDASH,r0
    a.w(0x400B)            # jsr @r0
    a.w(0x64F2)            #  mov.l @r15,r4
    a.w(0x600C)            # extu.b r0,r0
    a.w(0x2008)            # tst r0,r0
    a.bt('gate_chain')
    a.w(0x64F6)            # mov.l @r15+,r4
    a.w(0x4F26)            # lds.l @r15+,pr
    a.w(0x000B)            # rts                   dash started: skip the chain
    a.w(0x0009)            #  nop
    a.label('gate_chain')
    a.w(0x64F6)            # mov.l @r15+,r4
    a.w(0x4F26)            # lds.l @r15+,pr
    a.movw(0, 'K428')      # mov.w 0x428,r0
    a.w(0x034E)            # mov.l @(r0,r4),r3     function table
    a.w(0x5231)            # mov.l @(4,r3),r2      entry 1: the move-check chain
    a.w(0x422B)            # jmp @r2
    a.w(0x0009)            #  nop

    # dlk: 0x8C052CA8 calls this instead of the selector (r4 = r14 = character).
    # Run the selector; if down was held and it picked record J, use record R.
    a.label('dlk')
    a.w(0x4F22)            # sts.l pr,@-r15
    a.movw(0, 'K428')      # mov.w 0x428,r0
    a.w(0x034E)            # mov.l @(r0,r4),r3
    a.w(0x5232)            # mov.l @(8,r3),r2      entry 2: the normal-attack selector
    a.w(0x420B)            # jsr @r2
    a.w(0x0009)            #  nop
    a.bsr('look')
    a.w(0x64E3)            #  mov r14,r4
    a.w(0x4F26)            # lds.l @r15+,pr
    a.w(0xC800 | ON)       # tst #ON,r0
    a.bt('dlk_ret')
    a.w(0x6203)            # mov r0,r2
    a.w(0xC91F)            # and #31,r0            J
    a.w(0x2008)            # tst r0,r0
    a.bt('dlk_ret')
    a.w(0x6303)            # mov r0,r3
    a.movw(0, 'K1FB')      # mov.w 0x1FB,r0
    a.w(0x00EC)            # mov.b @(r0,r14),r0
    a.w(0xC810)            # tst #0x10,r0          +0x1FA & 0x1000: down held at the press
    a.bt('dlk_ret')
    a.movw(0, 'K1A1')      # mov.w 0x1A1,r0
    a.w(0x01EC)            # mov.b @(r0,r14),r1    record the selector picked
    a.w(0x3130)            # cmp/eq r3,r1
    a.bf('dlk_ret')
    a.w(0x4219)            # shlr8 r2              R
    a.w(0x000B)            # rts
    a.w(0x0E24)            #  mov.b r2,@(r0,r14)
    a.label('dlk_ret')
    a.w(0x000B)            # rts
    a.w(0x0009)            #  nop

    a.word('K4F26', 0x4F26)
    a.word('K428', 0x0428)
    a.word('K1FB', 0x01FB)
    a.word('K1A1', 0x01A1)
    a.long('AIRDASH', AIRDASH)
    a.long('RET', DASHBUF + 12)
    a.long('ROUTES', ROUTES)
    a.long('TBL', Sym('air_dash.table'))
    code = a.build()
    assert CAVE + len(code) <= TBL, f'code {len(code)} bytes runs into the table'
    return code, a.labels, a.relocs


def u16(b, a):
    return struct.unpack_from('<H', b, a)[0]


def hx(b):
    return ' '.join(f'{x:02x}' for x in b)


def line(addr, old, new, note=''):
    return f'{addr:08X}  {hx(old)} -> {hx(new)}' + (f'   # {note}' if note else '')


AIR_HEADER = """# 8-way air dash core. Generated by tools/magic_rom_gen.py; edit that, not this file.
#
# Shared code only: on its own it changes nothing. Each character's 8-way air dash
# is a separate patch in patches/air_dash/ (feature air_dash.<character>) that
# needs this one. A character's patch fills in its data:
#   1ST_READ  its air-dash route byte (8-way) and its entry in the Magic ROM table
#   PLxx_DAT  dash animation
# Magic ROM (patches/magic_rom.patch, magic_rom.<character>) builds on this: it
# adds the down+LK hook and each character's down+LK and air MP/MK data. Nothing
# is added to the character's own code (S_PLxxA-F).
#
# A. Air-dash routing. 0x8C05ACF8 picks the action 0x1A (air dash) routine by
#    character id with a compare chain that had no room. It becomes a table lookup:
#    route = low byte of the id's entry in the air dash minimum-height table
#    0x8C151274 (read only by the two dash checks; all low bytes were 0), then
#    braf to 0x8C05AD08 + route. The chain's old targets are the routes; the
#    characters that already dashed get theirs here, 8-way air dash characters get
#    the 8-way route from their own patch. Ids with no route never start action
#    0x1A. Side effect: a minimum air dash height rises by its route byte (52..124
#    of 12288, under 1%).
#
# B. Shared code in 0x8C120680-0x8C1207EF: unused library code (no pointer, call
#    or branch to it anywhere on the disc; unchanged in a RAM snapshot of a match).
#    The Magic ROM table is at the end: one u16 per character id,
#      byte 0 = J (bits 0-4) | 0x20 on | 0x40 dash first,   byte 1 = R.
#    An air dash patch writes 'on' and 'dash first'; a Magic ROM patch adds J and R
#    (the down+LK records) on top. look() returns a character's entry, or 0 unless
#    its route byte is 8-way (so the entries of characters without a patch, still
#    library bytes, are never read). Storm, Magneto and Dhalsim (8-way of their
#    own) get zero entries here. The code includes 'dlk', which only Magic ROM's
#    hook (patches/magic_rom.patch) calls; without it, dlk is never run.
#  1. Air dash, late (0x8C053E00). Every character's move-check chain calls
#     0x8C053E00 (dash-input buffer) once, last, then tail-calls 0x8C0542E0. Its
#     first 6 instructions become a jump to 'late': for an entry that is on and not
#     'dash first', try the air dash (0x8C054184); if it starts, return to the
#     chain's exit (the next 'lds.l @r15+,pr' after the return address), skipping
#     0x8C053E00 and the tail call like Magneto's chain does; else run the 6
#     instructions and go on.
#  2. Air dash, first (gate). 0x8C053CF4 is the only caller of the chain
#     (function table entry 1). Its tail call jumps to 'gate' instead: for an entry
#     with 'dash first', try the air dash before the chain; if it starts, the chain
#     is skipped. Zangief: his lariat (P+P) is checked early in his chain and took
#     the dash input. Chun-Li, Anakaris, Morrigan, Rogue, Tron, Omega Red: their
#     chain starts their own forward-only dash on P+P first (0x8C053F6E).
"""

HEADER = """# Magic ROM core. Generated by tools/magic_rom_gen.py; edit that, not this file.
#
# Needs patches/air_dash.patch (the 8-way air dash core; the build adds it), whose
# shared code holds 'dlk' and 'look' used here. On its own it changes nothing. Each
# Magic ROM character is a separate patch in patches/magic_rom/ (feature
# magic_rom.<character>), which needs that character's 8-way air dash
# (air_dash.<character>) and fills in:
#   1ST_READ  J and R in its Magic ROM table entry (on top of the air dash's)
#   PLxx_DAT  the down+LK hit record, air MP/MK hitstun
#
#  3. Air down+LK (0x8C052CA8, the only caller of the normal-attack selector,
#     table entry 2). Two compiler nops are dropped to make room for a literal; the
#     call goes to 'dlk': run the selector, then if the entry has a J, down was held
#     at the press (+0x1FA & 0x1000) and the selector picked record J (the plain
#     j.LK, or Charlie's own d+LK), use record R (the new down+LK record).
"""

AIR_CHAR_HEADER = """# 8-way air dash: {name}. Generated by tools/magic_rom_gen.py; edit that, not this file.
# Needs patches/air_dash.patch (the build adds it). See that file for how it works.
"""

CHAR_HEADER = """# Magic ROM: {name}. Generated by tools/magic_rom_gen.py; edit that, not this file.
# Needs patches/magic_rom.patch and patches/air_dash/{slug}.patch (the build adds
# them). See those files for how it works.
"""


def records(i):
    """(PLxx_DAT bytes, offset of its hit record r, group table offset, J, R)."""
    d = (GAME / f'PL{i:02X}_DAT.BIN').read_bytes()
    s5, s8, s9 = (struct.unpack_from('<I', d, o)[0] for o in (20, 32, 36))
    assert s9 - s8 == 128 * 28
    rec = lambda r: s8 + 28 * r
    J = R = 0
    if i not in OWN_DOWN_LK:
        J = TAKEOVER_DOWN_LK.get(i) or REC_LK.get(i, 15)
        R = max(r for r in range(128) if not any(d[rec(r):rec(r) + 28]))
        assert 0 < J < 32 and J < R < 128
    return d, rec, s5 + 0x100, J, R


def air_entry(i):
    return bytes([ON | (FIRST if i in DASH_FIRST else 0), 0])


def air_patch(i, st):
    """One character's 8-way air dash: route byte, table entry (on, dash first),
    dash animation."""
    L = AIR_CHAR_HEADER.format(name=NAMES[i]).splitlines()
    d, rec, gt, J, R = records(i)
    ra = ROUTES + 2 * i
    assert st[ra - B] == 0
    # route byte as the core leaves it: 0, or the character's own route (stacked on the core)
    was = ROUTE[i] if ROUTE[i] != R_DEFAULT else 0
    L += ['file /1ST_READ.BIN',
          line(ra, bytes([was]), bytes([R_8WAY]), 'route: 8-way air dash' +
               (f' (was {ROUTE_NAME[was]}, set by the core)' if was else '')),
          caves.edit_line(f'air_dash.table+{2 * i:02X}', b'\0\0', hx(air_entry(i)),
                          'table entry: on' + (', dash first' if i in DASH_FIRST else '')),
          f'file /PL{i:02X}_DAT.BIN']
    g = [struct.unpack_from('<I', d, gt + 4 * k)[0] for k in range(27)]
    if i not in KEEP_GROUP26:
        L.append(line(gt + 26 * 4, struct.pack('<I', g[26]), struct.pack('<I', g[1]),
                      'dash animation group 26 -> group 1 (jump)'))
    else:
        L.append('# keeps its own group 26 for the dash animation (see KEEP_GROUP26)')
    return '\n'.join(L) + '\n'


def char_patch(i, st):
    """One character's Magic ROM on top of its air dash: down+LK records in its
    table entry and PLxx_DAT, air MP/MK hitstun."""
    L = CHAR_HEADER.format(name=NAMES[i], slug=slug(i)).splitlines()
    d, rec, gt, J, R = records(i)
    if J:
        entry = bytes([J | air_entry(i)[0], R])
        L += ['file /1ST_READ.BIN',
              caves.edit_line(f'air_dash.table+{2 * i:02X}', air_entry(i), hx(entry),
                              f'table entry: down+LK record {J} -> {R} (on top of the air dash entry)')]
    else:
        L.append('# keeps its own down+LK (table entry as the air dash leaves it)')
    L.append(f'file /PL{i:02X}_DAT.BIN')
    if J:
        jl = d[rec(J):rec(J) + 28]
        assert jl[0] and jl[3] & 0x70, f'{i:02X}: record {J} is not an attack'
        nr = bytearray(jl)
        nr[1] &= ~CLEAR_B1 & 0xFF
        nr[8], nr[9] = ANGLE, SPEED
        nr[6] = max(jl[6], DLK_HITSTUN)
        src = 'own d+LK' if i in TAKEOVER_DOWN_LK else 'j.LK'
        L.append(line(rec(R), bytes(28), nr, f'record {R} = {src} (record {J}) with '
                      f"Magneto's d+LK knockback, hitstun {nr[6]}"))
    n = 0
    for nm, r in (('j.MP', REC_MP.get(i, 13)), ('j.MK', REC_MK.get(i, 16))):
        v = d[rec(r) + 6]
        assert d[rec(r)] and v in (12, 16, 20), (i, nm, r, v)
        if v != HITSTUN:
            n += 1
            L.append(line(rec(r) + 6, bytes([v]), bytes([HITSTUN]),
                          f'{nm} (record {r}) hitstun {v} -> {HITSTUN}'))
    assert J or n, f'{NAMES[i]}: Magic ROM would change nothing over the air dash'
    return '\n'.join(L) + '\n'


def check_chain_exits():
    """late() finds the chain's exit by scanning for the next 'lds.l @r15+,pr' after
    the return address: make sure that is the exit for every candidate that uses it
    (not the 'dash first' ones)."""
    for i in CANDIDATES:
        if i in DASH_FIRST:
            continue
        for s in 'ABCDEF':
            p = (GAME / f'S_PL{i:02X}{s}.BIN').read_bytes()
            sites = []
            for a in range(0, len(p) - 1, 2):
                w = u16(p, a)
                if w >> 12 == 0xD:
                    la = ((a + 4) & ~3) + (w & 0xFF) * 4
                    if la + 4 <= len(p) and struct.unpack_from('<I', p, la)[0] == DASHBUF:
                        sites.append(a)
            assert len(sites) == 1, (i, s, sites)
            a = sites[0]
            ret = a + 6                                   # after jsr + delay slot
            assert u16(p, ret) == 0x4F26
            x = ret + 2
            while u16(p, x) != 0x4F26:
                x += 2
            j = next(y for y in range(ret, x, 2) if u16(p, y) & 0xF0FF == 0x402B)
            assert x == j + 4 and 0x000B in [u16(p, y) for y in range(x, x + 8, 2)], (i, s)


FEATURES = ROOT / 'patches' / 'features.txt'
BEGIN, END = '# >>> magic_rom: written by tools/magic_rom_gen.py', '# <<< magic_rom'


def write_features():
    """The Magic ROM and 8-way air dash block of features.txt (between the markers,
    in [mayhem])."""
    L = [BEGIN,
         '# magic_rom = the first Magic ROM lineup; magic_rom.all = every character;',
         '# magic_rom.<character> = one character (any mix), which includes its 8-way',
         '# air dash. air_dash = the 8-way air dash alone, for every character;',
         '# air_dash.<character> = one character. The .core features are the shared',
         '# code they need.',
         'magic_rom: ' + ' '.join('+magic_rom.' + slug(i) for i in ORIGINAL),
         'magic_rom.all: ' + ' '.join('+magic_rom.' + slug(i) for i in CANDIDATES),
         'magic_rom.core: magic_rom +air_dash.core']
    L += [f'magic_rom.{slug(i)}: magic_rom/{slug(i)} +magic_rom.core +air_dash.{slug(i)}'
          for i in CANDIDATES]
    L += ['air_dash: ' + ' '.join('+air_dash.' + slug(i) for i in CANDIDATES),
          'air_dash.core: air_dash']
    L += [f'air_dash.{slug(i)}: air_dash/{slug(i)} +air_dash.core' for i in CANDIDATES]
    L.append(END)
    s = FEATURES.read_text()
    if BEGIN in s:
        head, rest = s.split(BEGIN, 1)
        s = head + '\n'.join(L) + rest.split(END, 1)[1]
    else:
        s = s.replace('magic_rom: magic_rom\n', '\n'.join(L) + '\n')
    assert BEGIN in s
    FEATURES.write_text(s)


def main():
    st = (GAME / '1ST_READ.BIN').read_bytes()
    code, labels, relocs = shared_code()
    check_chain_exits()
    old = lambda a, n: st[a - B:a - B + n]

    L = AIR_HEADER.splitlines() + ['', 'file /1ST_READ.BIN',
                               '# A. mov.l 0x8C151274,r1 / add r0,r0 / mov.b @(r0,r1),r0 / '
                               'braf r0 / mov r14,r4 / .long']
    a0 = 0x8C05ACFE
    new = struct.pack('<5H', 0xD102, 0x300C, 0x001C, 0x0023, 0x64E3) + struct.pack('<I', ROUTES)
    L.append(line(a0, old(a0, len(new)), new))
    L.append('# route bytes of the characters with an air dash of their own')
    for i in range(0x3B):
        if ROUTE[i] != R_DEFAULT:
            a = ROUTES + 2 * i
            assert st[a - B] == 0
            L.append(line(a, b'\0', bytes([ROUTE[i]]), f'{i:02X} {NAMES[i]}: {ROUTE_NAME[ROUTE[i]]}'))

    L.append(f'# B. shared code ({len(code)} bytes) and the Magic ROM table (a u16 per '
             'character id, 0 = off), placed by the build (tools/caves.py)')
    L += caves.piece_lines('air_dash.code', code, relocs, at=CAVE, note='shared code',
                           labels={f'air_dash.code:{k}': labels[k] - CAVE
                                   for k in ('look', 'late', 'gate', 'dlk')})
    L += caves.piece_lines('air_dash.table', bytes(2 * 0x3B), at=TBL, note='Magic ROM table')

    # B1. 0x8C053E00: mov.l @(1,PC),r0 / jmp @r0 / nop / nop / .long late
    new = hx(struct.pack('<4H', 0xD001, 0x402B, 0x0009, 0x0009)) + ' {air_dash.code:late}'
    assert old(DASHBUF, 12) == bytes.fromhex('e62fd62fc62fb62f224ffc7f')
    L += ['# B1. 0x8C053E00 -> late (mov.l @(1,PC),r0 / jmp @r0 / nop / nop / .long)',
          caves.edit_line(DASHBUF, old(DASHBUF, 12), new)]
    # B2. gate: mov.l @(1,PC),r2 / mov r14,r4 / jmp @r2 / mov.l @r15+,r14 / .long gate
    new = hx(struct.pack('<4H', 0xD201, 0x64E3, 0x422B, 0x6EF6)) + ' {air_dash.code:gate}'
    assert old(GATE, 12) == bytes.fromhex('6a90e364ee0331522b42f66e')
    L += ['# B2. gate tail call -> gate (mov.l @(1,PC),r2 / mov r14,r4 / jmp @r2 / '
          'mov.l @r15+,r14 / .long)', caves.edit_line(GATE, old(GATE, 12), new)]
    AIR_CORE.write_text('\n'.join(L) + '\n')
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    # B3. 0x8C052CB2-CD7 without its two nops, calling dlk through a literal
    orig = [0x60D3, 0x0009, 0xE514, 0x80E5, 0xB20D, 0x64E3, 0x60D3, 0x0009, 0x80E7, 0x80E6,
            0x9066, 0x0ED5, 0x7002, 0x0ED5, 0x9063, 0x03EE, 0x5232, 0x420B, 0x64E3]
    assert old(SELCALL, 38) == struct.pack('<19H', *orig)
    bsr = 0xB000 | ((0x8C0530D8 - (0x8C052CB8 + 4)) // 2)        # set_act_raw, moved up 4
    movw = 0x9000 | ((0x8C052D96 - (0x8C052CC2 + 4)) // 2)       # mov.w 0x350, moved up 4
    new = struct.pack('<17H', 0x60D3, 0xE514, 0x80E5, bsr, 0x64E3, 0x60D3, 0x80E7, 0x80E6,
                      movw, 0x0ED5, 0x7002, 0x0ED5,
                      0xD202,      # CCA mov.l @(2,PC),r2  (= .long at CD4)
                      0x420B,      # CCC jsr @r2
                      0x64E3,      # CCE  mov r14,r4
                      0xA002,      # CD0 bra 0x8C052CD8
                      0x0009)      # CD2  nop
    assert len(new) + 4 == 38      # + .long dlk
    L += ['# B3. selector call -> dlk (two nops dropped; mov.l @(2,PC),r2 / jsr @r2 / '
          'mov r14,r4 / bra +4 / nop / .long)',
          caves.edit_line(SELCALL, old(SELCALL, 38), hx(new) + ' {air_dash.code:dlk}')]
    CORE.write_text('\n'.join(L) + '\n')

    for folder, make in ((AIR_DIR, air_patch), (CHARDIR, char_patch)):
        folder.mkdir(exist_ok=True)
        for f in folder.glob('*.patch'):
            f.unlink()
        for i in CANDIDATES:
            (folder / f'{slug(i)}.patch').write_text(make(i, st))
    write_features()
    print(f'wrote {AIR_CORE.name} ({len(code)} bytes of shared code), {CORE.name} and '
          f'{len(CANDIDATES)} character patches each in patches/air_dash/ and '
          f'patches/magic_rom/')


if __name__ == '__main__':
    main()
