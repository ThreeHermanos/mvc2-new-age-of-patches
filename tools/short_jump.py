"""Short Jump (Marvelous Mayhem): writes its patches.

  python tools/short_jump.py [DIR]       (DIR defaults to patches/)

  patches/short_jump.patch              core: shared code in 1ST_READ (always needed)
  patches/short_jump/<character>.patch  one character: their byte in the pick table
  patches/short_jump/abyss.patch        Abyss (the CPU boss), only in the whole feature

  python tools/mvc2.py build short_jump                       # every character
  python tools/mvc2.py build short_jump.ryu short_jump.guile  # just these

Tap up and let go quickly: the jump is much shorter (about half as high, and
over sooner). Holding up jumps as before. Up can be let go any time before the
character leaves the ground, or up to WINDOW frames after.

Every selectable character is eligible: all of them jump through the same engine
code (the pre-jump, action 2, then the air state, action 3), so the short jump
works the same for each, with their own rise speed and gravity (the floaty ones,
Anakaris and Sentinel, too). Only the first jump from the ground is shortened, not
a double jump in the air, and never a super jump. Abyss isn't selectable; the
plain short_jump feature still includes him (abyss.patch) so it behaves exactly as
the feature did before it was split by character.

How it works (1ST_READ.BIN):

 - A normal jump starts in action 2 (pre-jump, on the ground). Its setup
   (action-init table 0x8C14EA7C entries 2-4, 0x8C053460, then 0x8C04FC9E) sets
   the rise speed +0x60 and gravity +0x6C (negative) from the character's jump
   table (0x8C14FA7C; the super jump's is 0x8C150764, picked by +0x1FC). The
   pre-jump is the jump animation's first frames (group 1, the frames whose
   record has byte 1 & 0x0F set): 4 frames for every character but Zangief, 5.
 - Takeoff (`takeoff`). The pre-jump's tick (0x8C04823E) waits for the
   animation to reach its first airborne frame, then sets +0x1F9 = 2 (airborne)
   and stores action 3 (the jump's air state) by calling 0x8C0530D8 through a
   literal (0x8C0482BC) that only that call loads. It points at `takeoff`
   instead, which runs on that one frame with r4 = the character and r5 = 3,
   then goes on to 0x8C0530D8. A character whose byte in the pick table (piece
   short_jump.data, a byte per character id; zeros, and a character's own patch
   sets theirs to PICKED) is 0 is left alone, and so are super jumps (+0x1FC != 0).
   Up (0x2000) not held this frame (+0x340, the held buttons, already
   refreshed): the rise speed +0x60 is multiplied by SCALE. Gravity is
   unchanged, so the jump reaches SCALE^2 of the height and lasts SCALE as
   long, and covers SCALE of the distance.
   Up still held: it arms the late window in the character's `table` entry
   (8 bytes at (r4 >> 9) & 15, distinct for the six character structs): the
   frame counter (0x8C268250) and the short jump's peak height,
   y + (SCALE * rise)^2 / (2 * -gravity).
 - In the air (`air`). The action tick table (0x8C14E5FC, indexed by +0x1D0)
   entry 3 is the jump's air tick (0x8C0482C0); it points at `air`, which goes
   on to it. The takeoff frame itself reaches 0x8C0482C0 by a branch, not the
   table, so `air` first runs on the frame after takeoff. If the entry was
   armed 1..WINDOW frames ago and up is let go, it disarms the entry and lowers
   the rise speed to sqrt(2 * -gravity * (peak - y)) (0 if already above the
   peak; never raised), so the jump peaks where a short jump from the ground
   would. A stale entry (an earlier jump, or one cut short by an attack) is
   more than WINDOW frames old and does nothing. Only `takeoff` arms an entry,
   and only for a picked character, so `air` needs no pick test of its own.

Every way into action 2 goes through it: a jump from standing, walking or
crouching, a jump cancel, and the CPU's jumps (it reads the same input field).
The super jump (actions 0x0D, 0x0E) is unchanged.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import NAMES, Asm, slug  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
LOAD = 0x8C010000                      # 1ST_READ.BIN loads here
OUT = ROOT / 'patches'
HOOK_LIT = 0x8C0482BC                  # pre-jump tick: the literal its takeoff calls through
STORE_ACTION = 0x8C0530D8              # what it holds: store the action (r4 character, r5 action)
TICK_ENTRY = 0x8C14E608                # action tick table 0x8C14E5FC, entry 3
AIR_TICK = 0x8C0482C0                  # what it holds: the jump's air tick
FRAME = 0x8C268250                     # frame counter
UP = 0x2000                            # up in +0x340 (held this frame)
SCALE = 0.7                            # rise speed of a short jump, times the normal one
WINDOW = 3                             # frames after takeoff that letting go of up still counts
PICKED = 0x01                          # pick-table value of a character with short jumps
ABYSS = (0x18, 0x19, 0x1A)             # not selectable (the CPU boss)
IDS = [i for i in range(0x3B) if i not in ABYSS]


def slot_entry(a):
    """r6 = this character's table entry (r4 = character)."""
    a.w(0x6643)                        # mov r4,r6
    a.w(0x4619)                        # shlr8 r6
    a.w(0x4601)                        # shlr r6
    a.w(0xE00F)                        # mov #15,r0
    a.w(0x2609)                        # and r0,r6             (r4 >> 9) & 15
    a.w(0x4608)                        # shll2 r6
    a.w(0x4600)                        # shll r6               8 bytes an entry
    a.movl(0, 'TABLE')                 # mov.l TABLE,r0
    a.w(0x360C)                        # add r0,r6


def mova(a, l):
    a.f(lambda pc, L: 0xC700 | (L[l] - ((pc & ~3) + 4)) // 4)


def takeoff():
    a = Asm(0x8C000000)                # any 4-aligned base: the piece is placed later
    a.w(0x8441)                        # mov.b @(1,r4),r0      character id
    a.movl(1, 'PICKS')                 # mov.l PICKS,r1
    a.w(0x600C)                        # extu.b r0,r0
    a.w(0x001C)                        # mov.b @(r0,r1),r0     PICKED or 0
    a.w(0x2008)                        # tst r0,r0
    a.bt('go')                         # not picked: leave it
    a.movw(0, 'K1FC')                  # mov.w 0x1FC,r0
    a.w(0x014C)                        # mov.b @(r0,r4),r1     super jump flag
    a.w(0x2118)                        # tst r1,r1
    a.bf('go')                         # a super jump: leave it
    slot_entry(a)
    mova(a, 'SCALE')                   # mova SCALE,r0
    a.w(0xF108)                        # fmov.s @r0,fr1
    a.w(0xE060)                        # mov #96,r0
    a.w(0xF046)                        # fmov.s @(r0,r4),fr0   rise speed +0x60
    a.w(0xF012)                        # fmul fr1,fr0          fr0 = short rise speed
    a.movw(0, 'K340')                  # mov.w 0x340,r0
    a.w(0x014D)                        # mov.w @(r0,r4),r1     held this frame
    a.movw(2, 'UP')                    # mov.w 0x2000,r2
    a.w(0x2128)                        # tst r2,r1
    a.bt('short')                      # up let go: short jump now
    # up held: arm the late window. peak = y + fr0^2 / (2 * -gravity)
    a.w(0xF20C)                        # fmov fr0,fr2
    a.w(0xF202)                        # fmul fr0,fr2          fr2 = fr0^2
    a.w(0xE06C)                        # mov #108,r0
    a.w(0xF346)                        # fmov.s @(r0,r4),fr3   gravity +0x6C (negative)
    a.w(0xF330)                        # fadd fr3,fr3          2 * gravity
    a.w(0xF233)                        # fdiv fr3,fr2          fr2 = -(rise height)
    a.w(0xE038)                        # mov #56,r0
    a.w(0xF346)                        # fmov.s @(r0,r4),fr3   y +0x38
    a.w(0xF321)                        # fsub fr2,fr3          fr3 = peak
    a.w(0x6163)                        # mov r6,r1
    a.w(0x7104)                        # add #4,r1
    a.w(0xF13A)                        # fmov.s fr3,@r1        entry +4 = peak
    a.movl(1, 'FRAME')                 # mov.l FRAME,r1
    a.w(0x6112)                        # mov.l @r1,r1
    a.w(0x2612)                        # mov.l r1,@r6          entry +0 = takeoff frame
    a.f(lambda pc, L: 0xA000 | ((L['go'] - pc - 4) // 2) & 0xFFF)   # bra go
    a.w(0x0009)                        #  nop
    a.label('short')
    a.w(0xE060)                        # mov #96,r0
    a.w(0xF407)                        # fmov.s fr0,@(r0,r4)   rise speed = short
    a.label('go')
    a.movl(0, 'STORE')                 # mov.l STORE_ACTION,r0
    a.w(0x402B)                        # jmp @r0               on to store action 3 (r4, r5 kept)
    a.w(0x0009)                        #  nop
    a.long('STORE', STORE_ACTION)
    a.long('PICKS', Sym('short_jump.data'))
    a.long('TABLE', Sym('short_jump.table'))
    a.long('FRAME', FRAME)
    a.long('SCALE', struct.unpack('<I', struct.pack('<f', SCALE))[0])
    a.word('K1FC', 0x1FC)
    a.word('K340', 0x340)
    a.word('UP', UP)
    return a.build(), a.relocs


def air():
    a = Asm(0x8C000000)
    slot_entry(a)
    a.movl(1, 'FRAME')                 # mov.l FRAME,r1
    a.w(0x6112)                        # mov.l @r1,r1          now
    a.w(0x6262)                        # mov.l @r6,r2          takeoff frame
    a.w(0x3128)                        # sub r2,r1             frames since takeoff
    a.w(0xE200 | WINDOW)               # mov #WINDOW,r2
    a.w(0x3126)                        # cmp/hi r2,r1          more than WINDOW (or disarmed)?
    a.bt('tick')
    a.movw(0, 'K340')                  # mov.w 0x340,r0
    a.w(0x014D)                        # mov.w @(r0,r4),r1     held this frame
    a.movw(2, 'UP')                    # mov.w 0x2000,r2
    a.w(0x2128)                        # tst r2,r1
    a.bf('tick')                       # up still held
    a.w(0xE100)                        # mov #0,r1
    a.w(0x2612)                        # mov.l r1,@r6          disarm
    a.w(0x7604)                        # add #4,r6
    a.w(0xF068)                        # fmov.s @r6,fr0        peak
    a.w(0xE038)                        # mov #56,r0
    a.w(0xF146)                        # fmov.s @(r0,r4),fr1   y
    a.w(0xF011)                        # fsub fr1,fr0          fr0 = peak - y
    a.w(0xF18D)                        # fldi0 fr1
    a.w(0xF015)                        # fcmp/gt fr1,fr0       below the peak?
    a.bt('below')
    a.f(lambda pc, L: 0xA000 | ((L['set'] - pc - 4) // 2) & 0xFFF)  # bra set
    a.w(0xF08D)                        #  fldi0 fr0            above it: stop rising
    a.label('below')
    a.w(0xE06C)                        # mov #108,r0
    a.w(0xF246)                        # fmov.s @(r0,r4),fr2   gravity (negative)
    a.w(0xF220)                        # fadd fr2,fr2
    a.w(0xF24D)                        # fneg fr2              2 * -gravity
    a.w(0xF022)                        # fmul fr2,fr0
    a.w(0xF06D)                        # fsqrt fr0             rise speed that peaks there
    a.label('set')
    a.w(0xE060)                        # mov #96,r0
    a.w(0xF146)                        # fmov.s @(r0,r4),fr1   rise speed now
    a.w(0xF105)                        # fcmp/gt fr0,fr1       faster than that?
    a.bf('tick')                       # no: leave it
    a.w(0xF407)                        # fmov.s fr0,@(r0,r4)
    a.label('tick')
    a.movl(0, 'TICK')                  # mov.l AIR_TICK,r0
    a.w(0x402B)                        # jmp @r0               on to the jump's air tick
    a.w(0x0009)                        #  nop
    a.long('TICK', AIR_TICK)
    a.long('TABLE', Sym('short_jump.table'))
    a.long('FRAME', FRAME)
    a.word('K340', 0x340)
    a.word('UP', UP)
    return a.build(), a.relocs


FEATURES_NAME = 'features.txt'
MARK_BEGIN, MARK_END = '# >>> short_jump: written by tools/short_jump.py', '# <<< short_jump'


def write_features(outdir):
    """The short_jump block of DIR's features.txt (between the markers, in [mayhem]),
    if DIR has one."""
    L = [MARK_BEGIN,
         '# short_jump = every character; short_jump.<character> = one character (any',
         '# mix). short_jump.core is the shared code they all need.',
         'short_jump: short_jump/abyss ' + ' '.join('+short_jump.' + slug(i) for i in IDS),
         'short_jump.core: short_jump']
    L += [f'short_jump.{slug(i)}: short_jump/{slug(i)} +short_jump.core' for i in IDS]
    L.append(MARK_END)
    f = outdir / FEATURES_NAME
    if not f.exists():
        return
    s = f.read_text()
    if MARK_BEGIN in s:
        head, rest = s.split(MARK_BEGIN, 1)
        s = head + '\n'.join(L) + rest.split(MARK_END, 1)[1]
    else:
        anchor = 'short_jump: short_jump\n'
        assert s.count(anchor) == 1
        s = s.replace(anchor, '\n'.join(L) + '\n')
    f.write_text(s)


def pick_line(i, note):
    return caves.edit_line(f'short_jump.data+{i:02X}', b'\0', f'{PICKED:02x}', note)


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    word = lambda a: d[a - LOAD:a - LOAD + 4]
    assert struct.unpack('<I', word(HOOK_LIT))[0] == STORE_ACTION
    assert struct.unpack('<I', word(TICK_ENTRY))[0] == AIR_TICK
    t, rt = takeoff()
    ar, ra = air()
    L = ['# Short Jump core (Marvelous Mayhem). Generated by tools/short_jump.py; edit that, not this file.',
         '#',
         '# Shared code only: on its own it changes nothing. Each character is a separate',
         '# patch in patches/short_jump/ (feature short_jump.<character>) that needs this',
         f'# one; it sets the character\'s byte in the pick table (piece short_jump.data) to {PICKED:#04x}.',
         '# For them: tap up and let go before the character leaves the ground (the 4-frame',
         f'# pre-jump) or up to {WINDOW} frames after: the jump is about half as high',
         f'# (rise speed {SCALE:g}x). See tools/short_jump.py for how it works.',
         '', 'file /1ST_READ.BIN',
         caves.edit_line(HOOK_LIT, word(HOOK_LIT), '{short_jump.takeoff}',
                         'pre-jump takeoff: store action 3 -> short jump check, then store action 3'),
         caves.edit_line(TICK_ENTRY, word(TICK_ENTRY), '{short_jump.air}',
                         'action tick 3 (jump, air) -> late let-go check, then the air tick')]
    L += ['', '# The code and the tables: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('short_jump.takeoff', t, rt, note='takeoff: short now, or arm the late window')
    L += caves.piece_lines('short_jump.air', ar, ra, note='air: up let go in the window')
    L += caves.piece_lines('short_jump.table', bytes(128),
                           note='per character (16 entries): takeoff frame, short jump peak height')
    L += caves.piece_lines('short_jump.data', bytes(0x3B),
                           note=f'pick table: a byte per character id (0, or {PICKED:#04x} = short jumps)')
    out = outdir / 'short_jump.patch'
    out.write_text('\n'.join(L) + '\n')

    chardir = outdir / 'short_jump'
    chardir.mkdir(exist_ok=True)
    for f in chardir.glob('*.patch'):
        f.unlink()
    head = '. Generated by tools/short_jump.py; edit that, not this file.\n' \
           '# Needs patches/short_jump.patch (the build adds it).\nfile /1ST_READ.BIN\n'
    for i in IDS:
        (chardir / f'{slug(i)}.patch').write_text(
            f'# Short Jump: {NAMES[i]}' + head + pick_line(i, f'pick table entry {i:02X}') + '\n')
    (chardir / 'abyss.patch').write_text(
        '# Short Jump: Abyss (not selectable: the CPU boss), only in the whole short_jump feature' + head
        + '\n'.join(pick_line(i, f'pick table entry {i:02X}') for i in ABYSS) + '\n')
    write_features(outdir)
    print(f'wrote {out}: takeoff {len(t)}, air {len(ar)}, table 128 bytes, pick table {0x3B} bytes; '
          f'{len(IDS)} character patches and abyss.patch in {chardir}')


if __name__ == '__main__':
    main()
