"""Character sprites and animations from your own disc, for docs/memory_map.html.

  python tools/sprite_dump.py              every character
  python tools/sprite_dump.py ryu storm    only these (slugs as in features.txt)

Reads game/PLxx_DAT.BIN and game/1ST_READ.BIN (python tools/mvc2.py extract) and
writes docs/sprites/PLxx.js, one per character, plus docs/sprites/index.js (and
docs/sprites/marks.js, the hit and guard marks: tools/hit_marks.py --web). The
memory map page loads them to show every animation group frame by frame. These
are the game's own pictures: docs/sprites/ is in .gitignore and is never
committed or shared. Each player makes it from their own disc.

The format (PLxx_DAT.BIN starts with a table of 16 u32 section offsets):

  section 0  parts: u32 offsets (relative to the section) to each part. A part
             is 4 bytes [lw lh sw sh] (8-pixel units: the part's own width and
             height inside a stored box sw x sh), then the 4-bit pixels, LZSS:
             a flag byte, read from its top bit; bit clear = copy one byte, bit
             set = one byte b: copy (b & 15) + 2 bytes from (b >> 4) + 1 back
             (the game's decoder 0x8C0354C0).
             The stored box is cut into square tiles (the short side, at most
             32 px) by the tile cache (0x8C033B0A); tile k sits at the tile
             grid place in the game's tables 0x8C14D8E8 (sw <= sh) or
             0x8C14D860, and each tile's pixels are twiddled (Morton order).
  section 1  sprites: u32 offsets to each sprite: u16 count, then count records
             of 8 bytes (dx s16, dy s16, flags u16, part u16). The pen moves by
             (dx, dy) for each record (0x8C0344D4 draws them); flags 0x8000
             mirror the part left-right, 0x4000 top-bottom, and bits 4-9 are the
             palette line, counted from the character's 8-line window (the
             colour's sub-palette: line 0 the body, 1-7 its projectiles and props;
             sprite.c sprite_tex_set adds the window, col_no).
  section 2  palettes: 16 colours a row, ARGB4444; colour 0 is clear. Six colours of 8 lines
             (LP 0, LK 8, HP 16, HK 24, A1 32, A2 40: select.c sel_color_get), then 8 status
             sets of col_cnt lines (burning, shocked, ...; pl_char.c) from line 48, then the
             character's effect lines (am_load.c pl_data_set).
  section 5  animations (the character's +0x168; every offset below is from
             its start): the group table (+0x132, most often at 0x100), a u32 per group, each
             to a list of u32 animation offsets (0 = none). An animation is
             20-byte frames, the bytes the game copies to the character's +0x140:
             +2 frames shown, +3 0x80 = last frame, +4 sprite, +0xA attack phase
             (0x80 hit boxes out, 0x20 no cancel), +0x12 its entry in section 6.
             After the last frame a u32: where the animation goes on (0 = stays).
             The effects' animations (groups 27 and 28, which the code plays with
             ef_char_set) have 8-byte frames, the first 8 of these; they are listed in
             'ef' and given here padded to 20 bytes.
             'leftover' holds the timed frames no table and no animation reaches (leftovers).
             Before the group table: the zoom records (SPR_PRM, 16 bytes) a frame's byte
             +0xD (cg_zoom, 0 none) picks: u16 width and height in thousandths, u16 angle
             (0x10000 a turn), s16 x and y of the centre it turns about, u16 flip
             (disp.c ef_disp, sprite.c sprite_put); given as 'zoom'.
  section 6  frame boxes, 16 bytes: attack box, second attack box, four body
             boxes, throw box (low 13 bits each: an entry in section 7).
  section 7  boxes, 8 bytes: centre x, half width, centre y, half height.
  section 8  hit records, 28 bytes each (tools/ground_combos.py).
  section 3  where the character holds a thrown victim: 64 rows (the victim's character
             number) of 128 grips (picked by the thrower's frame), 8 bytes each: s16 x,
             s16 y, u8 the victim's animation in group 16, u8 dir, s8 prio, u8 rot.
             The grip is the low byte of a frame's +0x10 (cg_rival). 'grips' is the
             character's own table at the grips its frames name, as pl_dm.c catch_pos_set
             reads it: {victim: {grip: [x, y, animation, dir & 1, prio, rot]}} (hold_table).
             'caught' lists, for each character, the group 16 animations a thrower's table
             puts it in at a grip one of the thrower's frames names (moves.html's animation
             audit).

Field names follow the NAOMI decompilation (github.com/gibletto/mvc2-naomi-dc,
include/pl_work.h and pl_data.h), whose layouts match the Dreamcast game's.

The pixel and sprite format was first worked out by mvc2-skin-studio
(github.com/t3chnicallyinclined/mvc2-skin-studio, MIT); the tile layout here is
from the game's own code (above).
"""
import base64
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / 'game'
OUT = ROOT / 'docs' / 'sprites'
BASE = 0x8C010000
TILES_TALL, TILES_WIDE = 0x8C14D8E8, 0x8C14D860   # tile layout tables (by tile count)

NAMES = [n.replace('_', ' ') for n in
         ('Ryu Zangief Guile Morrigan Anakaris Strider Cyclops Wolverine Psylocke Iceman '
          'Rogue Captain_America Spider-Man Hulk Venom Doom Tron Jill Hayato Ruby_Heart '
          'SonSon Amingo Marrow Cable Abyss_1 Abyss_2 Abyss_3 Chun-Li Mega_Man Roll Akuma '
          'B.B._Hood Felicia Charlie Sakura Dan Cammy Dhalsim M._Bison Ken Gambit Juggernaut '
          'Storm Sabretooth Magneto Shuma-Gorath War_Machine Silver_Samurai Omega_Red Spiral '
          'Colossus Iron_Man Sentinel Blackheart Thanos Jin Captain_Commando Bone_Wolverine '
          'Servbot').split()]


def slug(i):
    return ''.join(ch for ch in NAMES[i].lower().replace(' ', '_').replace('-', '_')
                   if ch.isalnum() or ch == '_')


def u32(d, a):
    return struct.unpack_from('<I', d, a)[0]


def lzss(src, n):
    out = bytearray()
    sp = bc = flags = 0
    while len(out) < n and sp < len(src):
        if bc == 0:
            flags = src[sp]
            sp += 1
            bc = 0x80
            if sp >= len(src):
                break
        if not flags & bc:
            out.append(src[sp])
            sp += 1
        else:
            b = src[sp]
            sp += 1
            p = len(out) - (b >> 4) - 1
            for _ in range((b & 15) + 2):
                out.append(out[p] if 0 <= p < len(out) else 0)
                p += 1
        bc >>= 1
    return bytes(out[:n]) + bytes(max(0, n - len(out)))


def morton(s):
    """Pixel index inside an s x s tile for each (row, col): the row's bit lowest."""
    def tw(a, b):
        v = sh = 0
        n = s >> 1
        while n:
            v |= (b & 1) << sh | (a & 1) << (sh + 1)
            a >>= 1
            b >>= 1
            n >>= 1
            sh += 2
        return v
    return [[tw(c, r) for c in range(s)] for r in range(s)]


MORTON = {s: morton(s) for s in (8, 16, 32)}


def tile_tables():
    rom = (GAME / '1ST_READ.BIN').read_bytes()

    def tbl(t, r):
        p = u32(rom, t + 4 * r - BASE) - BASE
        return [(rom[p + 2 * i], rom[p + 2 * i + 1]) for i in range(64)]
    return {(t, r): tbl(t, r) for t in (TILES_TALL, TILES_WIDE) for r in (1, 2, 4, 8)}


def decode_part(d, a, e, tables):
    """-> (w, h, pixels): the part's own lw*8 x lh*8 box, upright, a byte per pixel."""
    lw, lh, sw, sh = d[a:a + 4]
    r8, r9 = sw * 8, sh * 8
    if not (lw and lh and r8 and r9):
        return 0, 0, b''
    raw = lzss(d[a + 4:e], r8 * r9 // 2)
    if r8 <= r9:
        s = r8 if r8 in (8, 16) else 32
        T, n = tables[(TILES_TALL, r8 // s)], r9 // s
    else:
        s = r9 if r9 in (8, 16) else 32
        n = r9 // s
        T = tables[(TILES_WIDE, n)]
    # stored box as the game draws it (before its final vertical flip): tile (t0, t1)
    # at column t0, row t1; inside a tile, transposed Morton order
    box = bytearray(r8 * r9)
    M = MORTON[s]
    for k in range(r8 * r9 // (s * s)):
        t0, t1 = T[k]
        base = k * s * s
        for r in range(s):
            row = (t1 * s + r) * r8 + t0 * s
            for c in range(s):
                m = base + M[r][c]
                b = raw[m >> 1]
                box[row + c] = (b >> 4) if m & 1 else b & 15
    # the part's own pixels: columns 0..lw*8, the last lh*8 rows; upright = rows reversed
    w, h = lw * 8, lh * 8
    px = bytearray(w * h)
    for r in range(h):
        src = (r9 - 1 - r) * r8
        px[r * w:(r + 1) * w] = box[src:src + w]
    return w, h, bytes(px)


# groups whose animations the game plays as an effect's (pl_char.c ef_char_set: frames of 8
# bytes, cg_prm to spr_no, then after the last the u32 to go on from): every ef_char_set in the
# code is of group 27 or 28, but for Cable's 23/3, 23/4, 23/8, 23/9 (pls17_00.c, pls17_01.c)
EF_GROUPS = {27, 28}
EF_ANIMS = {(0x17, 23, 3), (0x17, 23, 4), (0x17, 23, 8), (0x17, 23, 9)}

def leftovers(d, s5, first_anim, limit, anims, ef, sprites):
    """The frames in section 5 that no table and no animation reaches, as {offset: [frames, next]}
    like 'anims'. The data between the known animations is read frame by frame: 20-byte frames, or
    8-byte ones (EF_CHAR_DATA) where those don't fit. A run counts when it ends on a frame marked
    last, its next pointer is 0 or points into the animations, and every drawing it names exists.
    A next pointer into the middle of an animation adds that part too, as [frames, next, 1]: only
    what another one goes on to."""
    spans = sorted((p, p + len(fr) * (8 if p in ef else 20) + 4) for p, (fr, _) in anims.items())
    gaps, at = [], first_anim
    for a, b in spans + [(limit, limit)]:
        if a > at:
            gaps.append((at, a))
        at = max(at, b)

    def run(p, end, size):
        frames, a = [], p
        while a + size + 4 <= end:
            c = d[s5 + a:s5 + a + size]
            no = struct.unpack_from('<H', c, 4)[0]
            if (no & 0x7fff) >= sprites or c[3] & 0x7f:
                return None
            frames.append([c[2], no, (c + bytes(20 - size)).hex()])
            a += size
            if c[3] & 0x80:
                nxt = u32(d, s5 + a)
                return (frames, nxt, a + 4) if nxt == 0 or first_anim <= nxt < limit and nxt % 4 == 0 else None
        return None

    out = {}
    for a, end in gaps:
        while a < end:
            r = run(a, end, 20) or run(a, end, 8)
            # empty filler is not a frame
            if r and any(any(bytes.fromhex(f[2])) for f in r[0]):
                out[a] = [r[0], r[1]]
                a = r[2]
            else:
                a += 4
    todo = [v[1] for v in out.values()]
    while todo:
        p = todo.pop()
        if p and p not in anims and p not in out:
            r = run(p, limit, 20) or run(p, limit, 8)
            if r:
                out[p] = [r[0], r[1], 1]
                todo.append(r[1])
    return out


def character(i, tables):
    d = (GAME / f'PL{i:02X}_DAT.BIN').read_bytes()
    S = struct.unpack_from('<16I', d, 0)
    s0, s1, s2, s3, s5, s6, s8, s9 = S[0], S[1], S[2], S[3], S[5], S[6], S[8], S[9]
    # parts
    n = u32(d, s0) // 4
    po = [u32(d, s0 + 4 * k) for k in range(n)] + [s1 - s0]
    parts, pix = [], bytearray()
    for k in range(n):
        w, h, px = decode_part(d, s0 + po[k], s0 + po[k + 1], tables)
        if w and any(px):
            parts.append([len(pix), w, h])
            pix += px
        else:
            parts.append([0, 0, 0])
    if len(pix) & 1:
        pix.append(0)
    packed = bytes((pix[j] | pix[j + 1] << 4) for j in range(0, len(pix), 2))
    # sprites: [x, y, part, flags (1 flip up/down, 2 across), palette line] in screen pixels
    # from the character's position
    ns = u32(d, s1) // 4
    sprites = []
    for k in range(ns):
        a = s1 + u32(d, s1 + 4 * k)
        cnt = struct.unpack_from('<H', d, a)[0]
        px = py = 0
        recs = []
        for j in range(cnt):
            dx, dy, fl, sel = struct.unpack_from('<hhHH', d, a + 2 + 8 * j)
            px -= dx
            py -= dy
            if sel < n and parts[sel][1]:
                recs.append([px, py, sel, fl >> 14, (fl >> 4) & 0x3f])
        sprites.append(recs)
    # palettes
    pals = []
    for r in range((s3 - s2) // 32):
        row = struct.unpack_from('<16H', d, s2 + 32 * r)
        pals.append(''.join(f'{(v >> 8) & 15:x}{(v >> 4) & 15:x}{v & 15:x}' for v in row))
    # animations: offsets are from the start of section 5 (the game's +0x168).
    # The group table (the character's u16 +0x132, most often 0x100) follows
    # the frames' zoom records: find it as the first table of 20 to 40 offsets
    # whose first points just past it and all point inside the section.
    limit = s6 - s5
    for go in range(0, min(limit, 0x4000), 4):
        first = u32(d, s5 + go)
        ng = (first - go) // 4
        if (first - go) % 4 or not 20 <= ng <= 40:
            continue
        if all(v == 0 or first <= v < limit for v in (u32(d, s5 + go + 4 * k) for k in range(ng))):
            break
    else:
        raise ValueError('no animation group table')
    gt = s5 + go
    zoom = [list(struct.unpack_from('<HHHhhH', d, s5 + 16 * k)) for k in range(go // 16)]
    goffs = [u32(d, gt + 4 * k) for k in range(ng)]
    lists = sorted(set(v for v in goffs if v))
    first_anim = min(u32(d, s5 + v) for v in lists if u32(d, s5 + v))
    anims, groups, ef = {}, [], set()
    for gn, o in enumerate(goffs):
        if not o:
            groups.append([])
            continue
        end = min([v for v in lists if v > o] + [first_anim])
        ents = [u32(d, s5 + o + 4 * k) for k in range((end - o) // 4)]
        ents = [e if first_anim <= e < limit else 0 for e in ents]
        groups.append(ents)
        # the animations the game plays with ef_char_set: 8-byte frames (EF_CHAR_DATA)
        efs = {e for k, e in enumerate(ents) if e and (gn in EF_GROUPS or (i, gn, k) in EF_ANIMS)}
        todo = [(e, e in efs) for e in ents if e]
        while todo:
            p, is_ef = todo.pop()
            if p in anims:
                continue
            size = 8 if is_ef else 20
            frames, a = [], s5 + p
            for _ in range(128):
                c = d[a:a + size]
                frames.append([c[2], struct.unpack_from('<H', c, 4)[0], (c + bytes(20 - size)).hex()])
                a += size
                if c[3] & 0x80 or a + size > s6:
                    break
            if is_ef:
                ef.add(p)
            nxt = u32(d, a)
            nxt = nxt if first_anim <= nxt < limit else 0
            anims[p] = [frames, nxt]
            if nxt:
                todo.append((nxt, is_ef))
    left = leftovers(d, s5, first_anim, limit, anims, ef, len(sprites))
    records = [d[s8 + 28 * r:s8 + 28 * r + 28].hex() for r in range((s9 - s8) // 28)]
    s7 = S[7]
    frame_boxes = [list(struct.unpack_from('<8H', d, s6 + 16 * k)) for k in range((s7 - s6) // 16)]
    boxes = [list(struct.unpack_from('<4h', d, s7 + 8 * k)) for k in range((s8 - s7) // 8)]
    return {'id': i, 'name': NAMES[i], 'sections': [hex(v) for v in S],
            'parts': parts, 'pixels': base64.b64encode(zlib.compress(packed, 9)).decode(),
            'sprites': sprites, 'palettes': pals, 'groups': groups,
            'anims': {str(k): v for k, v in anims.items()}, 'ef': sorted(ef),
            'leftover': {str(k): v for k, v in left.items()}, 'zoom': zoom, 'records': records,
            'frame_boxes': frame_boxes, 'boxes': boxes}


def hold_table(a, gs):
    """{victim: {grip: [x, y, no, dir, prio, rot]}}: thrower a's section 3 (catch_pos_tbl) at the
    grips gs its frames name, as pl_dm.c catch_pos_set reads an entry (CATCH_POS): x dots in front
    of the thrower, y dots above it, no the victim's animation in group 16, dir 1 if the victim
    turns round (dir & 1), prio the victim's draw priority against the thrower's (s8: above it
    when > 0), rot the victim's turn in 256ths of the 16-bit angle. Empty entries are left out."""
    out = {}
    p = GAME / f'PL{a:02X}_DAT.BIN'
    if not p.exists():
        return out
    d = p.read_bytes()
    s3 = struct.unpack_from('<16I', d, 0)[3]
    for v in range(len(NAMES)):
        for g in sorted(gs):
            e = d[s3 + 1024 * v + 8 * g:s3 + 1024 * v + 8 * g + 8]
            if len(e) < 8 or not any(e):
                continue
            x, y, no, dr, prio, rot = struct.unpack_from('<hhBBbB', e)
            # a few characters' frames use the byte for something else, at grips past
            # their table: those read as nonsense (a turn other than 0 or 1, far away)
            if dr <= 1 and abs(x) < 400 and abs(y) < 400:
                out.setdefault(v, {})[g] = [x, y, no, dr & 1, prio, rot]
    return out


def caught_numbers(holds):
    """{victim: [group 16 animations]} from every thrower's hold table (hold_table)"""
    out = {i: set() for i in range(len(NAMES))}
    for t in holds.values():
        for v, row in t.items():
            out[v].update(e[2] for e in row.values())
    return {k: sorted(v) for k, v in out.items()}


def frame_grips(c):
    return {int(f[2][32:34], 16) for frames, _ in c['anims'].values() for f in frames} & set(range(128))


def main(args):
    if not (GAME / '1ST_READ.BIN').exists():
        sys.exit('game/1ST_READ.BIN is missing: run python tools/mvc2.py extract first')
    want = [i for i in range(len(NAMES)) if not args or slug(i) in args or f'{i:02x}' in args]
    tables = tile_tables()
    OUT.mkdir(parents=True, exist_ok=True)
    for i in want:
        c = character(i, tables)
        (OUT / f'PL{i:02X}.js').write_text(
            f'(window.MVC2_SPRITES=window.MVC2_SPRITES||{{}})[{i}]=' +
            json.dumps(c, separators=(',', ':')) + ';\n', encoding='utf-8')
        print(f'PL{i:02X} {NAMES[i]}: {sum(1 for p in c["parts"] if p[1])} parts, '
              f'{len(c["sprites"])} sprites, {len(c["anims"])} animations')
    have = sorted(int(p.stem[2:], 16) for p in OUT.glob('PL*.js'))
    # the throw holds need every character's frames: read them back, then add 'grips' and
    # 'caught'
    data = {}
    for i in have:
        t = (OUT / f'PL{i:02X}.js').read_text(encoding='utf-8')
        data[i] = json.loads(t[t.index('=', t.index(']')) + 1:].rstrip().rstrip(';'))
    holds = {i: hold_table(i, frame_grips(c)) for i, c in data.items()}
    caught = caught_numbers(holds)
    for i, c in data.items():
        c['grips'] = {str(v): {str(g): e for g, e in row.items()} for v, row in holds[i].items()}
        c['caught'] = caught[i]
        (OUT / f'PL{i:02X}.js').write_text(
            f'(window.MVC2_SPRITES=window.MVC2_SPRITES||{{}})[{i}]=' +
            json.dumps(c, separators=(',', ':')) + ';\n', encoding='utf-8')
    (OUT / 'index.js').write_text(
        'window.MVC2_SPRITE_INDEX=' + json.dumps([[i, NAMES[i]] for i in have]) + ';\n',
        encoding='utf-8')
    # the hit and guard marks, for the explorer's scenes (design/marks.ts)
    if (GAME / 'EFKYPOL.BIN').exists() and (GAME / 'EFKYTEX.BIN').exists():
        import hit_marks
        print(f'{hit_marks.web(OUT / "marks.js").name}: the hit and guard marks')


if __name__ == '__main__':
    main([a.lower() for a in sys.argv[1:]])
