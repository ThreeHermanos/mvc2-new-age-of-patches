"""Every character's normals with their hit records: reaction, strength, hitstun, blockstun.

  python tools/hit_data.py                      s.HP of every character, sorted by hit advantage
  python tools/hit_data.py --move c.HP          another normal (s.LP s.MP s.HP s.LK s.MK s.HK,
                                                c.*, j.*, or a command normal's label, '→+s.HP')
  python tools/hit_data.py wolverine chun_li    every normal of these characters
  python tools/hit_data.py --odd                the normals whose record looks out of line
  python tools/hit_data.py --records chun_li    the raw 28-byte records of a character
  python tools/hit_data.py --json FILE          everything, as JSON

Reads the game's files (game/, or the disc through tools/game_files.py) and, for the record each
normal sets, docs/move_sequences.js (MVC2_NORMALS, from tools/move_sequences.py); without it the
usual records (0-17 in the order s.LP s.MP s.HP s.LK s.MK s.HK, c.*, j.*) are used.

How the game turns a hit record into hitstun (NAOMI decompilation, src/pl_dmg.c, src/pl_dm.c,
include/pl_data.h; the record is HIT_DATA, PLxx_DAT.BIN section 8, 28 bytes):

  byte 1  damage_type: the reaction, low 5 bits (dm_no; dm_tbl in pl_dmg.c). 0 pushed back on the
          ground (dm_zuri), 1 knocked into the air with an air recovery (dm_buttobi), 2 knocked
          away with none, 3 knocked up and away, 4 knocked down (dm_sweep) ... The high bits are
          0x20 the screen follows, 0x40 a fixed knock-back speed, 0x80 no push back at the wall.
  byte 3  damage_kind: the strength, bits 4-6 (K_LV_MASK 0x70: 0x10 light, 0x20 medium, 0x30
          heavy), the element (bits 0-2), 0x08 the strongest knock-back, 0x80 a standing victim
          takes the lower-body reaction.
  byte 5  hit_stop, both sides.   byte 6  sandbag_time: frames before an air recovery.
  byte 8, 9  vector (32 steps) and power of the knock-back.   byte 0x14  guard_time.

  Ground hitstun (reaction 0) is the victim's own reaction animation, picked by dm_char_set:
  group 13 animation 0, 1, 2 (standing), 3, 4, 5 (standing, lower body: byte 3 bit 7), 6, 7, 8
  (crouching), +1 for strength 0x20 and +2 for 0x30. Every character's are 11, 18 and 24 frames.
  Any other strength (0x40 to 0x70) adds nothing: the light animation, 11 frames. A strength of
  0 picks by power instead (+1 from 5, +2 from 12).
  Blockstun (guard_char_set): byte 0x14 if set; else 11 for strength 0x10, 14 for 0x20, and 18
  for anything else, specials and hypers included.
  The hit's slide (guard_back_set): back_step_tbl[strength / 16 - 1] (0x08: table 4), so 0x40 takes
  table 3, the longest slide (110 dots).

The advantage figures are the data's: stun - (the move's frames after its first active frame).
tests/autotest/test_hp_stun.py measures every character's s.HP and c.HP on Ryu: the record,
the reaction, the hitstun and the blockstun always match; the advantage matches unless the move
ends sooner after contact than its frame count (frames with a jump code run on through the hit
stop: up to 14 frames better for the attacker, Omega Red's s.HP) or hits more than once. A
reaction that knocks into the air has no figure here: the knock-back decides it.
"""
import argparse
import json
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_files  # noqa: E402
from magic_rom_gen import NAMES, slug  # noqa: E402

ROOT = game_files.ROOT
ABYSS = (0x18, 0x19, 0x1A)
IDS = [i for i in range(0x3B) if i not in ABYSS]
BY_SLUG = {slug(i): i for i in IDS}
RECORD, RECORDS = 28, 128
CHAR_DAMAGE = 13                     # the reactions' animation group (pl_def.h Char_Damage)

REACTIONS = {0: 'ground', 1: 'air (recovers)', 2: 'away (no recovery)', 3: 'up and away',
             4: 'knockdown', 5: 'hold', 6: 'hold', 9: 'freeze', 10: 'away', 11: 'bounce',
             12: 'snap', 13: 'ground', 14: 'none', 15: 'spark', 16: 'dizzy', 17: 'slam',
             18: 'slam', 19: 'sandbag', 20: 'curse', 21: 'away (no recovery)'}
GUARD = {0: 'mid', 2: 'overhead', 4: 'low', 8: 'unblockable'}
STRENGTH = {0: 'by power', 0x10: 'light', 0x20: 'medium', 0x30: 'heavy'}
BACK_STEPS = [[6, 5, 4, 4, 3, 2, 2, 1, 1, 1, 1], [6, 6, 6, 5, 5, 5, 4, 4, 3, 3, 2, 1, 1, 1, 1, 1],
              [8, 8, 8, 7, 7, 7, 6, 5, 5, 4, 3, 2, 1, 1, 1, 1, 1, 1, 1, 1],
              [10, 10, 10, 9, 9, 9, 8, 7, 7, 6, 5, 4, 3, 3, 3, 3, 1, 1, 1, 1],
              [11, 11, 9, 9, 7, 7, 5, 5, 2, 2, 0, 0]]          # chrdef.c back_step_0..4, to the -1
ROWS, PK, LV = ('s', 'c', 'j'), ('P', 'K'), ('L', 'M', 'H')
DEFAULT_REC = {f'{r}/{p}/{l}': 6 * r + 3 * p + l for r in range(3) for p in range(2) for l in range(3)}
DEFAULT_ANIM = {f'{r}/{p}/{l}': (7 + 2 * r + p, l) for r in range(3) for p in range(2) for l in range(3)}


def u32(d, a):
    return struct.unpack_from('<I', d, a)[0]


class Char:
    """One character's data file: hit records and animations."""

    def __init__(self, i):
        self.i, self.name = i, NAMES[i]
        self.d = d = game_files.read(f'PL{i:02X}_DAT.BIN')
        S = struct.unpack_from('<16I', d, 0)
        self.s5, self.s6, self.s8 = S[5], S[6], S[8]
        # the group table follows the zoom records: the first table of 20 to 40 offsets whose
        # first points just past it (tools/sprite_dump.py)
        limit = S[6] - S[5]
        for go in range(0, min(limit, 0x4000), 4):
            first = u32(d, S[5] + go)
            ng = (first - go) // 4
            if (first - go) % 4 or not 20 <= ng <= 40:
                continue
            if all(v == 0 or first <= v < limit for v in (u32(d, S[5] + go + 4 * k) for k in range(ng))):
                break
        else:
            raise ValueError(f'PL{i:02X}_DAT.BIN: no animation group table')
        self.groups = [u32(d, S[5] + go + 4 * k) for k in range(ng)]

    def record(self, n):
        return self.d[self.s8 + n * RECORD:self.s8 + (n + 1) * RECORD]

    def frames(self, g, n):
        """[(duration, frame bytes)] of animation g/n, following where it goes on."""
        d, s5 = self.d, self.s5
        if g >= len(self.groups) or not self.groups[g]:
            return []
        p = u32(d, s5 + self.groups[g] + 4 * n)
        out, seen = [], set()
        while p and p not in seen and p < self.s6 - s5:
            seen.add(p)
            a = s5 + p
            while True:
                f = d[a:a + 20]
                out.append((f[2], f))
                a += 20
                if f[3] & 0x80 or len(out) > 400:
                    break
            p = u32(d, a)
        return out

    def timing(self, g, n):
        """(startup, active, total): web/src/design/frames.ts timing(), frame 1 the first."""
        t, first, last = 0, -1, -1
        for dur, f in self.frames(g, n):
            box = struct.unpack_from('<8H', self.d, self.s6 + 16 * struct.unpack_from('<H', f, 0x12)[0])
            if (box[0] & 0x1FFF) or (not (box[1] & 0x8000) and (box[1] & 0x1FFF)):
                if first < 0:
                    first = t
                last = t + dur
            t += dur
        return (first + 1 if first >= 0 else 0, last - first if first >= 0 else 0, t)

    def length(self, g, n):
        return sum(dur for dur, _ in self.frames(g, n))


def reaction_anim(rec, crouching=False):
    """The victim's group 13 animation dm_char_set picks for a ground hit."""
    kind, power = rec[3], rec[9]
    lv = kind & 0x70
    if crouching:
        no = 6
    else:
        # the upper-body set needs a strength and no 0x80 (the code's other test, hit_box_no & 4
        # == 1, is never true)
        no = 0 if lv and not (kind & 0x80) else 3
    if lv:
        no += 2 if lv == 0x30 else 1 if lv == 0x20 else 0
    else:
        no += (power >= 5) + (power >= 12)
    return no


def blockstun(rec):
    if rec[0x14]:
        return rec[0x14]
    lv = rec[3] & 0x70
    if not (rec[2] & 0xF0) and lv:
        return {0x20: 14, 0x10: 11}.get(lv, 18)
    return 18


def slide(rec):
    """Dots the ground hit slides the victim (guard_back_set's step table), and the table."""
    kind, power = rec[3], rec[9]
    if kind & 0x78:
        no = 4 if kind & 0x08 else ((kind & 0x70) >> 4) - 1
    else:
        no = (power >= 5) + (power >= 12)
    return (sum(BACK_STEPS[no]), no) if no < len(BACK_STEPS) else (None, no)


def describe(c, rec_no, anim, victim):
    """One normal's figures. victim: the Char whose reaction animations give the hitstun."""
    r = c.record(rec_no)
    dm_no = r[1] & 0x1F
    lv = r[3] & 0x70
    startup, active, total = c.timing(*anim) if anim else (0, 0, 0)
    after = total - startup if startup else None
    gstun = victim.length(CHAR_DAMAGE, reaction_anim(r)) if dm_no in (0, 13) else None
    bstun = blockstun(r)
    dots, table = slide(r)
    odd = []
    if lv not in (0, 0x10, 0x20, 0x30):
        odd.append(f'strength 0x{lv:02X}: ' + (f'the light reaction ({gstun} frames), ' if gstun is not None else
                                               'knocked into the air all the same, ')
                   + f'slide table {table}, blockstun {bstun}')
    return {
        'character': c.name, 'id': c.i, 'record': rec_no, 'anim': list(anim) if anim else None,
        'bytes': r.hex(), 'damage': r[0], 'reaction': dm_no, 'reaction_name': REACTIONS.get(dm_no, str(dm_no)),
        'type_flags': r[1] & 0xE0, 'guard': GUARD.get(r[2] & 15, hex(r[2] & 15)), 'class': r[2] & 0xF0,
        'strength': lv, 'strength_name': STRENGTH.get(lv, f'0x{lv:02X} (not one of the three)'),
        'low_reaction': bool(r[3] & 0x80), 'element': r[3] & 7, 'back_max': bool(r[3] & 8),
        'stun_points': r[4], 'hitstop': r[5], 'air_recover': r[6], 'down_time': r[7],
        'vector': r[8], 'power': r[9], 'guard_time': r[0x14], 'jug': r[15],
        'startup': startup, 'active': active, 'total': total,
        'hitstun': gstun, 'blockstun': bstun, 'slide': dots, 'slide_table': table,
        'hit_adv': gstun - after if gstun is not None and after is not None else None,
        'block_adv': bstun - after if after is not None else None,
        'odd': odd,
    }


def normals_of(i):
    """{label: (record, (group, anim))} for character i: every normal, stick variants too."""
    path = ROOT / 'docs' / 'move_sequences.js'
    table = None
    if path.exists():
        m = re.search(r'window\.MVC2_NORMALS=(\{.*?\});\s*$', path.read_text(encoding='utf-8'), re.S)
        if m:
            table = json.loads(m.group(1)).get(str(i))
    out = {}
    for key in DEFAULT_REC:
        r, p, l = map(int, key.split('/'))
        base = f'{ROWS[r]}.{LV[l]}{PK[p]}'
        variants = table.get(key) if table else None
        if not variants:
            out[base] = (DEFAULT_REC[key], DEFAULT_ANIM[key])
            continue
        for stick, g, a, rec in variants:
            if rec < 0:
                continue
            label = base if stick in ('', '↓') else f'{stick}+{base}'
            out.setdefault(label, (rec, (g, a)))
    return out


def all_rows(ids, move=None):
    ryu = Char(0)
    rows = []
    for i in ids:
        c = Char(i)
        for label, (rec, anim) in normals_of(i).items():
            if move and label != move:
                continue
            row = describe(c, rec, anim, ryu)
            row['move'] = label
            rows.append(row)
    return rows


def fmt(v, w, sign=False):
    if v is None:
        return '-'.rjust(w)
    return (f'{v:+d}' if sign else str(v)).rjust(w)


def print_rows(rows, sort=True):
    if sort:
        rows = sorted(rows, key=lambda x: (x['hit_adv'] is None, x['hit_adv'] if x['hit_adv'] is not None else 0,
                                           x['character']))
    print(f"{'character':17}{'move':10}{'rec':>4} {'reaction':19}{'strength':11}{'stop':>5}{'stun':>5}"
          f"{'bstun':>6}{'st/act/tot':>12}{'hit':>5}{'blk':>5}{'slide':>6}{'vec':>4}{'pow':>4}  note")
    for x in rows:
        st = f"{x['startup']}/{x['active']}/{x['total']}" if x['startup'] else '-'
        strength = x['strength_name'].split(' ')[0] + ('+low' if x['low_reaction'] else '')
        print(f"{x['character']:17}{x['move']:10}{x['record']:>4} {x['reaction_name']:19}{strength:11}"
              f"{x['hitstop']:>5}{fmt(x['hitstun'], 5)}{x['blockstun']:>6}{st:>12}{fmt(x['hit_adv'], 5, True)}"
              f"{fmt(x['block_adv'], 5, True)}{fmt(x['slide'], 6)}{x['vector']:>4}{x['power']:>4}  {'; '.join(x['odd'])}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('chars', nargs='*', help='character slugs (features.txt names); default all')
    ap.add_argument('--move', help="one normal, e.g. s.HP, c.HP, j.HP, '→+s.HP'")
    ap.add_argument('--odd', action='store_true', help='only normals with a strength the game does not handle')
    ap.add_argument('--records', action='store_true', help='raw records 0-17 (and the rest with --all)')
    ap.add_argument('--all', action='store_true', help='with --records: all 128')
    ap.add_argument('--json', help='write every row to this file')
    a = ap.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    try:
        ids = [BY_SLUG[s] for s in a.chars] if a.chars else IDS
    except KeyError as e:
        sys.exit(f'unknown character {e}; one of: {" ".join(BY_SLUG)}')
    if a.records:
        for i in ids:
            c = Char(i)
            print(f'{c.name} (PL{i:02X}_DAT.BIN, section 8 at 0x{c.s8:X})')
            for n in range(RECORDS if a.all else 18):
                r = c.record(n)
                print(f'  {n:3} 0x{c.s8 + n * RECORD:06X}  ' + ' '.join(f'{b:02x}' for b in r))
        return
    move = a.move or (None if a.chars or a.odd else 's.HP')
    rows = all_rows(ids, move)
    if a.odd:
        rows = [x for x in rows if x['odd']]
    if a.json:
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'{len(rows)} normals -> {a.json}')
        return
    print_rows(rows, sort=not a.chars)


if __name__ == '__main__':
    main()
