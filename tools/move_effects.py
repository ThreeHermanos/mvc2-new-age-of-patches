"""Which effect animations the game plays with each character's moves, for a move viewer.

  python tools/move_effects.py PATH [OUT]

PATH is a checkout of the NAOMI decompilation of Marvel vs. Capcom 2
(git clone https://github.com/gibletto/mvc2-naomi-dc), whose code matches the Dreamcast
game's. Writes docs/move_effects.js (or OUT). Only the decompilation's code is read; the
dumped animation data (docs/sprites/PLxx.js, if present) is used only to see which
animations exist, for the list of animations nothing explains.

A character's effects (shots, sparks, auras, beams, after-images, dust) are works of their
own, made by setters in src/plsXX_YY.c and src/shlXX_YY.c. They copy the character's
animation data (CHAR_PART_COPY) and play its animations, so a viewer can draw them from the
same sprites. Two runs find them:

  the moves   each move's state routines run frame by frame, as tools/move_sequences.py
              runs them (its Sim, with the same scenarios: strength, ground or air, hit,
              buttons), and every call of an effect setter is recorded with the player's
              animation at that moment and the conditions it was under (an animation
              event, cg_type; the animation's end; a timer)
  the effect  the setter and the works it makes run for a few seconds with the player at
              (0, 0) facing right: the animations each work sets in order, where it is
              when its first animation is set, its palette and its draw priority

A call no run reaches is still listed, from the code alone. Effects the shared engine starts
(pl_char_init and the like) are listed with the character they are for. A few spawns no run
can reach (an effect that fires another only while a button is held) are added from HAND.

Where a piece is (pos, game units from the player, x forward, y up) is where the effect run
has it when its first animation is set; a piece placed from the player again every frame
(follows) where it settles the frame after. The run models what the code needs for that:
local arrays and structs, pointers to a work's fields (&lw->x, then p[1]), arrays in a work's
fields, the works' lists (work_prev / work_next, and a work joining its list behind the
running one runs that same frame, as Work_move has it), tables of anonymous structs and
tables written flat, nlSin / nlCos. What it still cannot know is unknown in the first runs;
a piece those leave unplaced gets the place of a second, assuming run, which takes:
  the opponent     180 units ahead of the player, on the ground, facing him (em_w, target_w,
                   catch_w and the like)
  the screen       the player at its centre: the camera's eye over him at its lowest, so the
                   edges at -320 and 320 and the top at 433.4 (scr.c scr_edge_set); the stage
                   its usual -1280 to 1280
  Rnd()            the middle of its range (Rnd() & 7 is 4)
  anything else    the game's state, a table or pointer the run does not have: 0 in
                   arithmetic, and still unknown in a test
and says so in the piece's `assumed`. An after-image (a piece that takes the place the
player or a piece had some frames before) is placed at the player if nothing else places it.

Every piece also gets a kind and a label: kind 'projectile' when the code gives it an attack
(atck_flag while shown, hit_work_set, a catch) or it is part of a beam or chain that does;
'body' when it draws the player's own pictures (his groups below 20) or the comments say it is
part of him; else 'particle' (sparks, dust, flashes, auras, after-images). The label is the
move's name and what the code's comments call the piece (fireball, beam, rock, hit spark ...).
Specials are run at their two strengths only, light (atck_level 0) and heavy (1).

A piece the effect run saw shown also gets a timeline, tl, which the viewer plays as is:
  e   its animation events, [frame, group, entry, start frame] when it sets an animation and
      [frame, -n] for n frames it steps the one it has
  v   the frames it is shown, [from, to)
  p   where it is, [frame, x, y, dx, dy] from that frame (game units from the player)
  z   [frame, zoom record] where the code picks the sprite's zoom record itself (a piece
      turned toward where it flies) over its frames' own, until it sets an animation
  s   [frame, scale x, scale y] where the code sizes it (a ball that swells)
  a   [frame, alpha] where the code draws it see-through (w->alpha, sprite.c spr.trnsl: Cable's
      Viper Beam at half, fades)
The effect run follows the move: the player's animation changes as the move's later states set
them (a hold's length waited out, from docs/move_sequences.js), and a hyper combo's player is
in N_SUPER, so an effect that ends once he leaves the move or the hyper state lasts as long
as the game has it. A piece shown somewhere the first runs cannot work out (one that moves to
the opponent once it shows) takes its timeline from the assuming run, which then runs its
full length. The aiming helpers of o_sub1.c (dir_spd_move, dir_move) are run from the
decompilation; caldir_pos_256 and nlAtan256 are worked out.

window.MVC2_OVERLAYS lists, for each character, the effects the shared engine keeps with him
all round (pl_char_init's: Ryu's and Ken's fists, Magneto's cape) that show what the player's
animation asks for (HI_BYTE of cg_rival): each one's timeline run against each animation that
asks. An effect that reads none of the player's frame fields is skipped, and a run that keeps
stepping an animation that never matches (Gambit's shl28_00) is stopped after 300 steps.

  MOVE_EFFECTS_ONLY=0,6   only these characters;  MOVE_EFFECTS_JOBS=1   one process
  MOVE_EFFECTS_DEBUG=1    say why each piece the run gives up on ended
  MOVE_EFFECTS_DIRS=1     give each piece its facing in both runs (dirs: [facing right, facing left])
"""
import glob, json, math, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import move_sequences as M
import anim_audit as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTER = re.compile(r'^([Pp]ls|[Ss]hl)([0-9a-f]{2})(?:_([0-9a-f]{2}))?_?\w*$')
FRAMES = 150          # frames an effect is run for
ANIM_LEN = 40         # frames after which an effect's animation counts as ended (pl_char_move < 0)
HIT_AT = 8            # in the 'hit' case, the frame from which an effect's hit_flag is set
MAX_WORKS = 40
PL_COL = 0x10         # the player's first palette line (col_no_tbl[0])
PL_PRIO = 3           # a player's draw priority (players have 1 to 6)
FRONT = {0, 8, 9, 10, 11}         # priorities drawn nearer than every player (prio_z_tbl)
BACK = {7, 12, 13, 14, 15}        # and further
# A piece's own facing (disp_dir) is worked out by running it with the player facing right and
# again facing left (describe): facing the other way in the second run, it faces with him, or
# against him (turned); facing the same way, the code fixes it (fixed, and turned when that is
# left). These effects' facings rest on what the runs cannot know (an aim at the opponent, where
# he is), so they keep the player's:
FACING_UNSURE = {
    'shl06_01_set',     # Cyclops's beams: disp_dir from beam_dir, the aim at the opponent (s_pl06.c super_start)
    'shl13_00_set',     # Ruby Heart's Fantome: turned toward the opponent by where he is
}
# A piece whose disp_dir is a constant faces the same way in both runs. Most such code still picks
# its pictures by the player's facing (Omega Red's coil: its direction negated when he faces right,
# shl30_01.c; Abyss's shots, shl19_02.c), so with him facing left the game shows the mirror image
# and the piece is drawn turned, relative to him. Only these show the same pictures whichever way
# he faces, and keep their facing on the screen (fixed):
FACING_FIXED = {'shl07_02_set'}     # Fatal Claw's two slashes, facing right and left (shl07_02.c)
# effects whose facing was checked against the game in Flycast (tests/autotest/test_effect_layers.py)
FACING_CHECKED = {'Shl38_set', 'shl2e_01_set', 'shl30_01_set'}
COPIED = ('disp_flag', 'col_flag', 'col_no', 'disp_dir', 'char_no.w', 'char_no.b.grp', 'char_no.b.no', 'alpha')
OVERLAY = ('obj_flag', 'obj_mtx', 'tlocal', 'work1', 'work2', 'work3', 'base_mtx', 'obj')
CG_TRIES = (1, 2, 3, 4, 8, -1)     # -1: cg_type 0, for a state that waits for the mark to clear

class _Unk:
    """a value the run cannot know: arithmetic with it is unknown, a test of it is false"""
    __slots__ = ()
    def __bool__(self): return False
    def __repr__(self): return '?'
UNK = _Unk()

class SV(dict):
    """the fields of a struct copied whole"""

ROWS = {}         # id of a table's row -> (the table's rows, its index)

class LPtr:
    """&tbl[k]: a pointer into a table the run has"""
    __slots__ = ('arr', 'off')
    def __init__(self, arr, off):
        if id(arr) in ROWS and ROWS[id(arr)][0][ROWS[id(arr)][1]] is arr:   # a row of a table: its memory, flat
            rows, k = ROWS[id(arr)]
            off += sum(len(r) for r in rows[:k]); arr = [x for r in rows for x in r]
        self.arr = arr; self.off = off
    def at(self, k):
        j = self.off + k
        return self.arr[j] if 0 <= j < len(self.arr) else UNK

class FPtr:
    """&w->field: a pointer to a work's field"""
    __slots__ = ('root', 'field')
    def __init__(self, root, field): self.root = root; self.field = field
    def __repr__(self): return 'FPtr(%s.%s)' % (self.root, self.field)

def isnum(v): return isinstance(v, (int, float)) and not isinstance(v, bool)

class AV(float):
    """an assumed value (the second, 'assuming' run only): what the run cannot know, taken as a
    likely one. why: what was assumed. soft: a value of the game's state taken as 0 for
    arithmetic only, so a test of it stays unknown (false) as in the first run"""
    def __new__(cls, v, why, soft=False):
        o = float.__new__(cls, v)
        o.why = frozenset([why] if isinstance(why, str) else why)
        o.i = isinstance(v, int) and not isinstance(v, bool)
        o.soft = soft
        return o
    def __repr__(self): return 'AV(%s)' % float(self)

def whys(*vs):
    out = set()
    for v in vs:
        if isinstance(v, AV): out |= v.why
    return out

def plain(v):
    if isinstance(v, AV): return int(v) if v.i else float(v)
    return v

def rewrap(r, *src):
    """r computed from values some of which were assumed: assumed too"""
    if not isnum(r): return r
    w = whys(*src)
    if not w: return r
    return AV(r, w, any(isinstance(s, AV) and s.soft for s in src))

OPP_X = 180.0         # the opponent assumed this far ahead of the player, on the ground
OPP_WHY = 'the opponent %d units ahead, on the ground' % OPP_X
SCR_WHY = 'the player at the centre of the screen'
# the screen with its centre at the player (scr.c scr_edge_set, the camera's eye at its lowest)
STAGE = {'stage_left': -1280.0, 'stage_right': 1280.0, 'stage_top': 1238.4, 'stage_bottom': 0.0}
SCREEN = {'eye[0].x': 0.0, 'eye.x': 0.0, 'eye[0].y': 95.0, 'eye.y': 95.0, 'scr_left': -320.0, 'scr_right': 320.0,
          'center_y': 193.4, 'scr_top': 433.4, 'scr_bottom': -46.6, 'target[0].x': 0.0, 'target.x': 0.0}

# ================================================================ code loading

FMAC = {}         # function-like macros: name -> (params, body)
STRUCTS = {}      # struct type -> [field names]

def struct_fields(text):
    for m in re.finditer(r'typedef\s+struct\s*\w*\s*\{([^{}]*)\}\s*(\w+)\s*;', text):
        names = []
        for decl in m.group(1).split(';'):
            decl = decl.strip()
            if not decl: continue
            decl = re.sub(r'^\s*(?:const\s+|unsigned\s+|signed\s+|struct\s+)*\w+\s*', '', decl)
            for p in decl.split(','):
                nm = re.findall(r'(\w+)\s*(?:\[[^\]]*\]\s*)*$', p.strip())
                names.append(nm[0] if nm else '?')
        STRUCTS.setdefault(m.group(2), names)

def load_fmacros(text):
    for m in re.finditer(r'^#define\s+(\w+)\(([^)]*)\)[ \t]*((?:[^\n]*\\\n)*[^\n]*)', text, re.M):
        params = [p.strip() for p in m.group(2).split(',') if p.strip()]
        body = m.group(3).replace('\\\n', ' ').strip()
        try:
            P = M.P(M.tokenize(body)); e = P.expr()
            if P.peek()[1] == ';' and P.peek(1)[0] != 'eof':
                # statements (Omega Red's SHL30_01_CHAR_SET: the sprite, then the part's sizes)
                e = ('stmts', M.P(M.tokenize('{' + body.rstrip().rstrip(';') + ';}')).block())
            FMAC[m.group(1)] = (params, e)
        except Exception:
            pass

def name_anon_structs(s):
    """static struct { Sint16 x, y ; } name[32] = { ... }: the struct gets a name of its own,
    ANON_name, so the table reads like any other (in a function too: Morrigan's bursts)"""
    def anon(m):
        ty = 'ANON_' + m.group(2)
        struct_fields('typedef struct {%s} %s;' % (m.group(1), ty))
        return '%s %s' % (ty, m.group(2))
    return re.sub(r'struct\s*\{([^{}]*)\}\s*(\w+)(?=\s*(?:\[[^\]]*\]\s*)*=)', anon, s)

def tables_of(src):
    """file-level initialised arrays and structs: name -> (struct type or None, init AST)"""
    s = M.strip_comments(src)
    s = re.sub(r'^#[^\n]*$', '', s, flags=re.M)
    # static struct { Sint16 x, y ; } name[32] = { ... }: the struct gets a name of its own
    s = name_anon_structs(s)
    out = {}
    # (a table of pointers too: static Sint16 *tbl[16] = { rows[0], ... }, Cyclops's beam)
    for m in re.finditer(r'(?:^|[;{}])\s*(?:static\s+)?(?:const\s+)?(?:struct\s+)?(\w+)\s*\**\s*(\w+)\s*((?:\[[^\]]*\]\s*)*)=\s*\{', s):
        ty, name = m.group(1), m.group(2)
        if ty in ('return', 'else'): continue
        i = m.end(); d = 1
        while d and i < len(s):
            d += {'{': 1, '}': -1}.get(s[i], 0); i += 1
        try:
            items = M.P(M.tokenize(s[m.end() - 1:i])).init_list()
        except Exception:
            continue
        dims = [x.strip() for x in re.findall(r'\[([^\]]*)\]', m.group(3))]
        out[name] = (ty, items, bool(m.group(3)), dims)
    return out

class Code:
    """the functions, tables and names of a set of files"""
    def __init__(self, files, defines):
        self.F = {}; self.G = {}; self.T = {}; self.D = defines; self.text = {}; self.where = {}
        for f in files: self.add(f)
    def add(self, f):
        if f in self.text: return
        src = open(f, encoding='utf-8', errors='replace').read()
        self.text[f] = src
        struct_fields(M.strip_comments(src))
        load_fmacros(M.strip_comments(src))
        funcs, glob_ = M.parse_file(name_anon_structs(src), self.D)
        for n, v in funcs.items():
            if n not in self.F: self.F[n] = v; self.where[n] = f
        for n, v in glob_.items(): self.G.setdefault(n, v)
        for n, v in tables_of(src).items(): self.T.setdefault(n, v)

# ================================================================ the interpreter's additions

class Ext:
    """function-like macros, struct tables and writable globals, over move_sequences' Sim"""
    def ext_init(self, code):
        self.code = code; self.T = code.T; self.GW = {}; self.tcache = {}

    def table(self, n):
        if n in self.tcache: return self.tcache[n]
        ty, items, arr, dims = self.T[n]
        self.tcache[n] = UNK
        fields = STRUCTS.get(ty)
        def val(x, depth):
            if x[0] == 'list':
                vals = [val(y, depth + 1) for y in x[1]]
                if fields and depth == (1 if arr else 0) and len(vals) <= len(fields):
                    return dict(zip(fields, vals))
                return vals
            try: return self.ev(x, {})
            except Exception: return UNK
        v = val(('list', items), 0)
        # a table of rows written flat (Sint16 t[16][2] = { 0, -144, 22, ... }): its rows
        if len(dims) == 2 and not fields and isinstance(v, list) and v and not isinstance(v[0], list):
            try: w = int(self.ev(M.P(M.tokenize(dims[1])).expr(), {}))
            except Exception: w = 0
            if w > 1 and len(v) % w == 0: v = [v[k:k + w] for k in range(0, len(v), w)]
        if isinstance(v, list) and v and all(isinstance(r, list) and not any(isinstance(x, (list, dict)) for x in r) for r in v):
            for k, r in enumerate(v): ROWS[id(r)] = (v, k)
        self.tcache[n] = v
        return v

    def lval(self, e, L):
        k = e[0]
        if k == 'id' and e[1] not in L:
            return ('glob', None, e[1])
        if k == 'mem':
            gp = self.gpath(e, L)
            if gp: return ('mem', 'other', gp)
            path = []; x = e
            while x[0] == 'mem':
                path.append(x[2]); x = x[1]
            path.reverse()
            if x[0] == 'id' and x[1] in L and fresh(L[x[1]]):
                return ('lstruct', L, x[1], path)       # a local struct (VECTOR v; v.x = ...), or a null pointer
            if x[0] == 'index' and x[1][0] == 'id' and x[1][1] in L:
                self.local_table(L, x[1][1])
                arr = local_array(L, x[1][1]); ix = self.ev(x[2], L)
                if isnum(ix) and 0 <= int(ix) < len(arr):
                    if not isinstance(arr[int(ix)], dict): arr[int(ix)] = SV()
                    d = arr[int(ix)]
                    for p in path[:-1]:
                        if not isinstance(d.get(p), dict): d[p] = SV()
                        d = d[p]
                    return ('dict', d, path[-1])
            base = self.ev(x, L) if x[0] != 'un' else self.ev(x[1], L)
            if isinstance(base, dict):
                d = base
                for k, p in enumerate(path[:-1]):
                    d = d.get(p) if isinstance(d, dict) else None
                    if isinstance(d, M.Ref): return ('mem',) + self.resolve(d, path[k + 1:])
                if isinstance(d, dict): return ('dict', d, path[-1])
                return ('none', None, None)
            if isinstance(base, M.Ref):
                return ('mem',) + self.resolve(base, path)
            if x[0] == 'id' and x[1] not in L and x[1] not in self.GW and x[1] not in self.T:
                return ('mem', 'other', '.'.join(path))      # a global struct of the game's
            if base is UNK or not isnum(base) or x[0] == 'id':
                return ('mem', 'unk', '.'.join(path))
            return ('mem', 'other', '.'.join(path))
        if k == 'index':
            if e[1][0] == 'id' and e[1][1] in L:
                local_array(L, e[1][1])         # Float ofs[2]; ofs[0] = ...: the local's elements
            arr = self.ev(e[1], L)
            if isinstance(arr, M.Ref): return ('mem', arr.root, '[]')
            if isinstance(arr, list):
                ix = self.ev(e[2], L)
                return ('arr', arr, int(ix) if isnum(ix) else ix)
        return M.Sim.lval(self, e, L)

    def gpath(self, e, L):
        """a field of one of the game's own global structs, with its indices: scr_work.eye[0].x
        -> 'eye[0].x'; None for anything else"""
        x = e; idx = False
        while x[0] in ('mem', 'index'):
            idx = idx or x[0] == 'index'; x = x[1]
        if not idx or x[0] != 'id': return None
        n = x[1]
        if n in L or n in self.GW or n in self.T or n in self.F or n in self.G: return None
        parts = []; x = e
        while x[0] in ('mem', 'index'):
            if x[0] == 'mem':
                parts.append('.' + x[2])
            else:
                ix = self.ev(x[2], L)
                parts.append('[%s]' % (int(ix) if isnum(ix) else '?'))
            x = x[1]
        return ''.join(reversed(parts)).lstrip('.')

    def resolve(self, base, path):
        """a.b->c.d: the work each pointer on the way leads to, and the field there"""
        root = base.root; acc = []
        for p in path[:-1]:
            acc.append(p)
            k = '.'.join(acc)
            v = self.mem[(root, k)] if (root, k) in self.mem else self.peek(root, k)
            if isinstance(v, M.Ref): root = v.root; acc = []
        return root, '.'.join(acc + [path[-1]])

    def peek(self, root, field):
        return self.read(root, field)

    def get(self, lv):
        if lv[0] == 'lstruct':
            _, L, n, path = lv
            d = L[n]
            for p in path:
                if not isinstance(d, dict): return self.read('unk', '.'.join(path))
                d = d.get(p, UNK)
            return d
        kind, a, b = lv
        if kind == 'dict': return a.get(b, UNK)
        if kind == 'glob':
            if b in self.GW: return self.GW[b]
            return self.ev(('id', b), {})
        if kind == 'none': return self.unknown()
        return M.Sim.get(self, lv)

    def put(self, lv, v):
        if lv[0] == 'lstruct':
            _, L, n, path = lv
            if not isinstance(L[n], dict): L[n] = SV()
            d = L[n]
            for p in path[:-1]:
                if not isinstance(d.get(p), dict): d[p] = SV()
                d = d[p]
            d[path[-1]] = v
            return
        kind, a, b = lv
        if kind == 'dict': a[b] = v; return
        if kind == 'glob': self.GW[b] = v; return
        M.Sim.put(self, lv, v)

    def unknown(self): return 0

    def ev(self, e, L):
        k = e[0]
        if k == 'id':
            n = e[1]
            self.local_table(L, n)
            if n not in L:
                if n in self.GW: return self.GW[n]
                if n not in self.F and n in self.T: return self.table(n)
        elif k == 'list':
            return [self.ev(x, L) for x in e[1]]
        elif k == 'index':
            arr = self.ev(e[1], L)
            if isinstance(arr, M.Ref): return arr
        return M.Sim.ev(self, e, L)

    def local_table(self, L, n):
        """a function's own static table of structs: its rows with their fields by name"""
        if n in L and n in self.T and isinstance(L[n], list) and L[n] and isinstance(L[n][0], list) \
                and STRUCTS.get(self.T[n][0]):
            L[n] = self.table(n)
        elif n in L and isinstance(L[n], list) and L[n] and id(L[n][0]) not in ROWS \
                and all(isinstance(r, list) and not any(isinstance(x, (list, dict)) for x in r) for r in L[n]):
            for k, r in enumerate(L[n]): ROWS[id(r)] = (L[n], k)

    def expand(self, n, args, L):
        params, body = FMAC[n]
        L2 = dict(L)
        for p, a in zip(params, args): L2[p] = self.ev(a, L)
        if body[0] == 'stmts':
            self.exec(body[1], L2)
            return 0
        return self.ev(body, L2)

    def byte(self, n, args, L):
        v = self.ev(args[0], L)
        if not isnum(v): return self.unknown()
        v = int(v) >> (8 if n == 'HI_BYTE' else 0) & 0xff
        return v - 256 if v >= 128 else v

def fresh(v):
    """a local declared without a value (the parser gives it 0)"""
    return isinstance(v, int) and not isinstance(v, bool) and v == 0

def local_array(L, n):
    """a local array declared without values: room for its elements"""
    if fresh(L[n]): L[n] = [0] * 64
    return L[n] if isinstance(L[n], list) else []

# ================================================================ the moves

def cond_kind(text):
    if re.search(r'cg_(type|prm|flag|rival|se|atck)', text): return 'event'
    if 'pl_char_move' in text: return 'end'
    if re.search(r'hit|catch', text): return 'hit'
    if re.search(r'timer|_cnt|cnt\b', text): return 'timer'
    return None

class MoveSim(Ext, M.Sim):
    def __init__(self, code, scen):
        M.Sim.__init__(self, code.F, code.G, code.D, scen)
        self.ext_init(code)
        self.spawns = []; self.conds = []; self.anim_tick = 0; self.seen = set()
        self.cg_read = False; self.step_ticks = []

    def cg_marked(self):
        """the mark (cg_type) of the current animation's first frame that has one"""
        A = char_anims(CUR['cid'])
        g = self.mem.get(('pl', 'char_no.b.grp')); i = self.mem.get(('pl', 'char_no.b.no'))
        if not A or not isnum(g) or not isnum(i): return None
        p = A.ptr(int(g), int(i)); seen = set()
        while p and p not in seen and p in A.anims:
            seen.add(p); frames, p = A.anims[p]
            for ctr, b in frames:
                if b[1]: return M.s8(b[1])
        return None

    def ev(self, e, L):
        # a table read by the mark (Spider-Man's web_hand_set: sp_ofs_tbl[cg_type * 2], where
        # his hand is): the number the animation's frame has, not a test of it
        if e[0] == 'un' and e[1] == '&' and e[2][0] == 'index' and 'cg_type' in A.text(e[2][2]) \
                and not self.scen.get('cg'):
            v = self.cg_marked()
            if v is not None:
                self.cg_num = v
                try: return Ext.ev(self, e, L)
                finally: self.cg_num = None
        return Ext.ev(self, e, L)

    def read(self, root, field):
        if root == 'pl' and field == 'cg_type':
            self.cg_read = True
            if getattr(self, 'cg_num', None) is not None: return self.cg_num
            if self.scen.get('cg'): return max(self.scen['cg'], 0)      # -1: the mark cleared, 0
        if root == 'lw' and field in getattr(self.code, 'signals', ()):
            return M.Op('event')       # set by the character's effect when it is ready (see effect_signals)
        return M.Sim.read(self, root, field)

    def exec(self, s, L):
        if s[0] == 'if':
            v = self.ev(s[1], L)
            t = M.truth(v, self)
            self.conds.append((A.text(s[1]), v.cat if isinstance(v, M.Op) else None, t))
            try:
                if t: self.exec(s[2], L)
                elif s[3] is not None: self.exec(s[3], L)
            finally:
                self.conds.pop()
            return
        if s[0] == 'switch':
            v = self.ev(s[1], L)
            if not isinstance(v, M.Op):
                self.conds.append((A.text(s[1]) + ' == ' + str(v), None, True))
                try: return M.Sim.exec(self, s, L)
                finally: self.conds.pop()
        return M.Sim.exec(self, s, L)

    def call(self, e, L):
        f = e[1]
        if f[0] == 'id' and f[1] not in self.F and f[1] not in L:
            n = f[1]
            if n in INDEX:
                vals = [self.ev(a, L) for a in e[2]]
                g = self.mem.get(('pl', 'char_no.b.grp')); i = self.mem.get(('pl', 'char_no.b.no'))
                key = (id(e), repr(vals), g, i)
                if key not in self.seen:
                    self.seen.add(key)
                    snap = {k: v for k, v in self.mem.items() if k[0] in ('pl', 'lw') and isnum(v)}
                    self.spawns.append({'site': id(e), 'node': e, 'setter': n, 'args': vals, 'anim': (g, i), 'step': len(self.steps),
                                        'tick': self.tickno, 'anim_tick': self.anim_tick, 'phase': self.phase,
                                        'conds': list(self.conds), 'fn': list(self.cur_fn), 'snap': snap,
                                        'call': A.text(e),
                                        'locals': {k: v for k, v in L.items() if isnum(v) or isinstance(v, M.Ref)}})
                return M.Ref('fx')
            if n in ('HI_BYTE', 'LO_BYTE'): return self.byte(n, e[2], L)
            if n in FMAC and n not in ('CHAR_PART_COPY',) and not n.startswith('HIT_'):
                try: return self.expand(n, e[2], L)
                except (M.EndMove, M.Stall): raise
                except Exception: pass
        if f[0] == 'id' and f[1] in ('pl_char_set', 'pl_char_set2'):
            k = len(self.steps)
            r = M.Sim.call(self, e, L)
            if len(self.steps) != k:
                self.anim_tick = self.tickno; self.step_ticks.append(self.tickno)
            return r
        return M.Sim.call(self, e, L)

# ================================================================ the effects

class EffSim(Ext, M.Sim):
    """a setter and the works it makes, run frame by frame with the master at (0, 0), facing right"""
    def __init__(self, code, scen, master):
        M.Sim.__init__(self, code.F, code.G, code.D, scen)
        self.ext_init(code)
        self.master = master          # (root, field) -> value: the player's state at the call
        self.works = []               # dicts
        self.W = {}                   # root -> work dict
        self.cur = None; self.frame = -1
        self.master_anims = []
        self.lenient = bool(scen.get('lenient'))
        if scen.get('seed') is not None:
            # RndInit's state (1, 0xc3), moved on a different number of draws for each seed
            self.krnd = (1, 0xc3)
            for _ in range(int(scen['seed']) * 13):
                k0, k1 = self.krnd; tmp = ((k0 << 8) + k1) * 3 // 256 & 0xffff
                self.krnd = (tmp & 0xff, (k1 + tmp) & 0xff)
            self.GW['Krnd0'], self.GW['Krnd1'] = self.krnd
        self.pre_assumed = set()      # what the setter itself assumed, before its works ran
        self.pfx = set()              # (root, field) of the structs written in parts, for struct()
        self.byroot = {}              # root -> its fields with a dot
        self.lists = {}               # chain -> its works in their list's order
        self.AN = char_anims(CUR['cid'])          # the character's animations, to play the works'
        self.mframes = scen.get('mframes')        # the player's frames from the call on, if known
        for (r, f) in master:
            if '.' in f: self.note_pfx(r, f)

    def unknown(self): return UNK

    def exec(self, s, L):
        if s[0] == 'if':
            v = self.ev(s[1], L)
            # a test the first run cannot decide (taken as false): the piece goes to the assuming
            # run too, which may know it (Jill's rockets: whether one has passed the screen's edge)
            if v is UNK and self.cur is not None and not self.lenient: self.cur['blind'] = True
            if M.truth(v, self): self.exec(s[2], L)
            elif s[3] is not None: self.exec(s[3], L)
            return
        if s[0] == 'decl' and any(init == ('struct',) for n, init in s[1]):
            # a struct held by value: its fields, which a function given &v fills in
            # (Omega Red's coil: shl30_01_vec(dir, &v) gives the step it flies)
            M.Sim.exec(self, ('decl', [(n, i) for n, i in s[1] if i != ('struct',)]), L)
            for n, i in s[1]:
                if i == ('struct',): L[n] = SV()
            return
        return M.Sim.exec(self, s, L)

    def assume(self, v, why, soft=False):
        """in the assuming run, v (what was assumed: why); in the first, unknown"""
        if not self.lenient: return UNK
        a = AV(v, why, soft)
        if self.cur is None: self.pre_assumed |= a.why
        elif self.cur['cap'] is None: self.cur['assumed'] |= a.why
        return a

    def soft(self, what):
        return self.assume(0, what + ' (taken as 0)', True)

    # ---- memory
    def read(self, root, field):
        if self.cur is not None and self.cur['frames'] > 0 and field.startswith('pos.') and root != self.cur['root']:
            self.cur['follows'] = True
        if root == 'unk': return self.soft('a value read through a pointer the run does not follow (%s)' % field)
        if root == 'em' and (root, field) not in self.mem:
            if field in ('pos.x', 'pos.y', 'pos.z', 'ground_y', 'pos'):
                ox = OPP_X if self.scen.get('face', 1) else -OPP_X     # ahead of him, either way
                if field == 'pos':
                    return SV(x=self.assume(ox, OPP_WHY), y=self.assume(0.0, OPP_WHY), z=self.assume(0.0, OPP_WHY))
                return self.assume(ox if field == 'pos.x' else 0.0, OPP_WHY)
            if field in ('disp_dir', 'pl_dir'): return self.assume(1 - self.scen.get('face', 1), 'the opponent facing the player')
            if field in ('scale.x', 'scale.y'): return self.assume(1.0, OPP_WHY)
            if field in ('size_top', 'size_front', 'size_back'):     # a middling body (Ryu's: 0x50, 0x14)
                return self.assume(80 if field == 'size_top' else 20, OPP_WHY)
            if field.startswith(('pos.', 'spd.', 'acc.')): return self.assume(0.0, OPP_WHY)
        if (root, field) in self.mem: return self.mem[(root, field)]
        # a CHAR_NO is a union: .w is .b.grp << 8 | .b.no (Doom's shield rocks keep his animation
        # as .w and test .b.grp)
        m = re.match(r'(.*)\.b\.(grp|no)$', field)
        if m and isnum(self.mem.get((root, m.group(1) + '.w'))):
            v = int(self.mem[(root, m.group(1) + '.w')])
            return v >> 8 & 0xff if m.group(2) == 'grp' else v & 0xff
        if field.endswith('.w') and isnum(self.mem.get((root, field[:-2] + '.b.grp'))) \
                and isnum(self.mem.get((root, field[:-2] + '.b.no'))):
            return int(self.mem[(root, field[:-2] + '.b.grp')]) << 8 | int(self.mem[(root, field[:-2] + '.b.no')])
        sv = self.struct(root, field)
        if sv: return sv
        w = self.W.get(root)
        if w is not None:
            if field in OVERLAY: return M.Ref(root + '.' + field)
            st = w.get('st')
            if st is not None and st.p is not None and (field in M.CG_BYTE or field in ('cg_rival', 'cg_ctr')):
                return st.cg(field)
            if field == 'cg_type': return 1 if w['af'] == 2 else 0
            if field in ('work_prev', 'work_next'):
                for lst in self.lists.values():
                    if root in lst:
                        k = lst.index(root) + (-1 if field == 'work_prev' else 1)
                        return M.Ref(lst[k]) if 0 <= k < len(lst) else 0
                return 0
            if field in ('hit_flag', 'hit_box_no'):
                return 0x80 if field == 'hit_flag' and self.scen.get('hit') and self.frame >= HIT_AT else 0
            if field in ('em_w', 'target_w', 'catch_w'): return M.Ref('em')
            return 0
        if root == 'pl' and self.mframes and (field in M.CG_BYTE or field == 'cg_rival' or field.startswith('char_no')):
            CUR.setdefault('mfields', set()).add(field)
            g, i, b = self.mframes[min(max(self.frame, 0), len(self.mframes) - 1)]
            if field == 'cg_rival': return b[16] | b[17] << 8
            if field == 'char_no.b.grp': return g
            if field == 'char_no.b.no': return i
            if field == 'char_no.w': return g << 8 | i
            if field in M.CG_BYTE:
                o, sg = M.CG_BYTE[field]
                return M.s8(b[o]) if sg else b[o]
        if root == 'pl':
            if (root, field) in self.master: return self.master[(root, field)]
            face = self.scen.get('face', 1)
            d = {'pos.x': 0.0, 'pos.y': 0.0, 'pos.z': 0.0, 'ground_y': 0.0, 'disp_dir': face, 'pl_dir': face,
                 'col_no': PL_COL, 'col_flag': -1, 'prio': self.scen.get('prio', PL_PRIO), 'be_flag': 1, 'disp_flag': 1,
                 'work_no': 0, 'pl_no': 0, 'scale.x': 1.0, 'scale.y': 1.0, 'alpha': 1.0,
                 'routine_1': 0,     # PL_NORM: in his own move, not hit or caught
                 'team_no': 0}       # the side's point character
            if field in d: return d[field]
            # the command being entered: none (Mega Man's charge glow shows only while one is held)
            if field.startswith('com_w.'): return 0
            if field == 'atck_level': return self.scen.get('level', 0)
            if field == 'pl_stance': return 2 if self.scen.get('air') else 0
            if field == 'tlocal': return M.Ref('lw')
            if field in OVERLAY: return M.Ref('pl.' + field)
            if field in ('em_w', 'target_w', 'catch_w'): return M.Ref('em')
            if field == 'master_w': return M.Ref('pl')     # a setter given an effect's work: its master
            # another work the player points to that the run does not have (ef_w): none, so code
            # that falls back to the opponent does (Anakaris's coffin: ef_w, else target_w)
            if field.endswith('_w'): return 0
            return self.soft("the player's " + field)
        if root == 'lw' and ('lw', field) in self.master: return self.master[('lw', field)]
        if root in ('lw', 'em') and re.match(r'(em|target|catch|dm_hit)_w$', field): return M.Ref('em')
        if '.' in root and root.split('.')[0] in self.W: return 0
        if root == 'other':      # the game's own state: positions unknown, flags clear
            if self.lenient:
                f = re.sub(r'^(eye|target)\.', r'\1[0].', field)
                if f in SCREEN or field in SCREEN: return self.assume(SCREEN.get(f, SCREEN.get(field)), SCR_WHY)
                if field in STAGE: return self.assume(STAGE[field], 'the stage the usual size')
            return self.soft("the game's " + field) if re.search(r'pos|stage|left|right|center|centre|eye|cam|scr|\b[xyz]\b|rnd|rand|timer', field) else 0
        if root == 'lw' or root == 'em': return self.soft(('the player\'s ' if root == 'lw' else "the opponent's ") + field)
        return self.soft('a value of ' + field)

    def struct(self, root, field):
        """a whole struct (pos, char_no ...) read at once: its fields"""
        pre = field + '.'
        out = SV()
        if (root, field) not in self.pfx and not (root == 'pl' and field in ('pos', 'scale')):
            return out
        for f in self.byroot.get(root, ()):
            if f.startswith(pre) and f[len(pre):] not in out: out[f[len(pre):]] = self.mem[(root, f)]
        if root in ('pl', 'lw'):
            for (r, f), v in self.master.items():
                if r == root and f.startswith(pre) and f[len(pre):] not in out: out[f[len(pre):]] = v
        if root == 'pl':
            for k, v in {'pos': {'x': 0.0, 'y': 0.0, 'z': 0.0}, 'scale': {'x': 1.0, 'y': 1.0, 'z': 1.0}}.get(field, {}).items():
                out.setdefault(k, v)
        return out

    def write(self, root, field, val):
        if root == 'other': return
        if root == 'lw':
            self.__dict__.setdefault('lw_w', set()).add(field)     # the player's local work
            # when the effect first says it (Iron Man's cannon: ready_flag), and when it first
            # takes it back after (Chun-Li's Kikoushou ball: kikoushou_shot_flag, cleared at its end)
            if val and isnum(val):
                self.__dict__.setdefault('lw_t', {}).setdefault(field, getattr(self, 'frame', -1))
            elif isnum(val) and field in getattr(self, 'lw_t', {}):
                self.__dict__.setdefault('lw_z', {}).setdefault(field, getattr(self, 'frame', -1))
        if isinstance(val, SV):
            for k, v in val.items(): self.write(root, field + '.' + k, v)
            return
        self.mem[(root, field)] = val
        if field == 'cg_zoom' and root in self.W and isnum(val):
            # the code picks the sprite's zoom record itself (Thanos's Soul Gem hand, turned
            # toward the opponent): kept for the timeline, as the frame data does not have it
            zm = self.W[root].setdefault('zm', []); f = max(self.frame, 0); v = int(plain(val))
            if zm and zm[-1][0] == f: zm[-1][1] = v
            elif not zm or zm[-1][1] != v: zm.append([f, v])
        if '.' in field:
            self.note_pfx(root, field)
            self.byroot.setdefault(root, set()).add(field)

    def note_pfx(self, root, field):
        i = field.find('.')
        while i > 0:
            self.pfx.add((root, field[:i])); i = field.find('.', i + 1)

    # ---- pointers to a work's fields (&lw->x, then p[1]: the field after it)
    def fptr_field(self, p, k):
        if not isnum(k): return None
        k = int(k)
        if k == 0: return p.field
        head, _, last = p.field.rpartition('.')
        me = os.path.basename(next(iter(self.code.text)))[:-2].upper()
        best = None
        for ty, names in STRUCTS.items():
            if last in names:
                j = names.index(last) + k
                if 0 <= j < len(names):
                    cand = (head + '.' if head else '') + names[j]
                    if me in ty: return cand
                    if best is None: best = cand
        return best

    def field_elem(self, e, L):
        """w->x[3], an array in a work's fields: ('mem', root, 'x[3]'), or None"""
        if e[1][0] != 'mem': return None
        lv = self.lval(e[1], L)
        if lv[0] != 'mem' or lv[1] in ('other', 'unk', 'em') or lv[1] is None or lv[2].endswith('[]'): return None
        cur = self.mem.get((lv[1], lv[2]))
        if isinstance(cur, (list, M.Ref, FPtr)): return None
        ix = self.ev(e[2], L)
        if not isnum(ix): return None
        return ('mem', lv[1], '%s[%d]' % (lv[2], int(ix)))

    def lval(self, e, L):
        if e[0] == 'index':
            p = self.ev(e[1], L)
            if isinstance(p, FPtr):
                f = self.fptr_field(p, self.ev(e[2], L))
                return ('mem', p.root, f) if f else ('none', None, None)
            if not isinstance(p, (list, M.Ref)):
                fe = self.field_elem(e, L)
                if fe: return fe
        if e[0] == 'un' and e[1] == '*':
            p = self.ev(e[2], L)
            if isinstance(p, FPtr): return ('mem', p.root, p.field)
        if e[0] == 'mem':
            x = e; path = []
            while x[0] == 'mem': path.append(x[2]); x = x[1]
            if x[0] == 'index' and x[1][0] == 'mem':
                p = self.ev(x[1], L)
                if not isinstance(p, (list, M.Ref, FPtr)):
                    fe = self.field_elem(x, L)          # lw->ofs[0].x
                    if fe: return ('mem', fe[1], fe[2] + '.' + '.'.join(reversed(path)))
            if x[0] == 'id' and x[1] in L and isinstance(L[x[1]], FPtr):
                p = L[x[1]]
                return ('mem', p.root, p.field + '.' + '.'.join(reversed(path)))
        return Ext.lval(self, e, L)

    # ---- values that cannot be known
    def ev(self, e, L):
        k = e[0]
        if k == 'un' and e[1] == '&' and e[2][0] == 'id' and isinstance(L.get(e[2][1]), SV):
            return L[e[2][1]]
        if k == 'un' and e[1] == '&' and e[2][0] == 'mem' and e[2][2] not in OVERLAY:
            lv = self.lval(e[2], L)
            if lv[0] == 'mem' and lv[1] not in ('other', 'unk', 'em') and lv[1] is not None:
                return FPtr(lv[1], lv[2])
        if k == 'un' and e[1] == '&' and e[2][0] == 'index':
            arr = self.ev(e[2][1], L)
            if isinstance(arr, list):
                ix = self.ev(e[2][2], L)
                if isnum(ix) and 0 <= int(ix) < len(arr) and not isinstance(arr[int(ix)], (dict, list)):
                    return LPtr(arr, int(ix))      # a row of structs stays the row, as before
        if k == 'un' and e[1] == '*':
            p = self.ev(e[2], L)
            if isinstance(p, FPtr): return self.read(p.root, p.field)
            if isinstance(p, LPtr): return p.at(0)
            if isinstance(p, list) and p and not isinstance(p[0], (list, dict)): return p[0]
        if k == 'assign' and e[1] in ('+=', '-='):
            lv = self.lval(e[2], L); old = self.get(lv)
            if isinstance(old, (LPtr, list)) and not isinstance(old, SV):
                if isinstance(old, list): old = LPtr(old, 0)
                b = self.ev(e[3], L)
                new = LPtr(old.arr, old.off + (int(b) if e[1] == '+=' else -int(b))) if isnum(b) else UNK
                self.put(lv, new)
                return new
        if k in ('pre', 'post'):
            lv = self.lval(e[2], L); old = self.get(lv)
            if isinstance(old, list): old = LPtr(old, 0)
            if isinstance(old, LPtr):
                new = LPtr(old.arr, old.off + (1 if e[1] == '++' else -1))
                self.put(lv, new)
                return new if k == 'pre' else old
        if k == 'bin' and e[1] in ('+', '-'):
            a = self.ev(e[2], L)
            if isinstance(a, LPtr):
                b = self.ev(e[3], L)
                return LPtr(a.arr, a.off + (int(b) if e[1] == '+' else -int(b))) if isnum(b) else UNK
        if k == 'index':
            p = self.ev(e[1], L)
            if isinstance(p, LPtr):
                ix = self.ev(e[2], L)
                return p.at(int(ix)) if isnum(ix) else UNK
            if isinstance(p, FPtr):
                f = self.fptr_field(p, self.ev(e[2], L))
                return self.read(p.root, f) if f else self.soft('a value read through a pointer the run does not follow')
            if not isinstance(p, (list, M.Ref)):
                fe = self.field_elem(e, L)
                if fe and (fe[1] in self.W or '.' in fe[1] or (fe[1], fe[2]) in self.mem):
                    return self.read(fe[1], fe[2])
        if k == 'id':
            n = e[1]
            # the free works: plenty in a fight (hit_work.c; Spider-Man's webs ask before taking 12)
            if n == 'work_rest_cnt' and n not in L: return 64
            if n not in L and n not in self.F and n not in self.GW and n not in self.T and n not in self.G \
                    and self.const(n) is None:
                return self.soft("the game's " + n)          # a global of the game's, such as work_rest_cnt
        if k == 'bin' and e[1] not in ('&&', '||'):
            a = self.ev(e[2], L); b = self.ev(e[3], L)
            if a is UNK or b is UNK or isinstance(a, M.Op) or isinstance(b, M.Op): return UNK
            return binop(e[1], a, b)
        if k == 'bin':
            a = self.ev(e[2], L)
            if a is UNK or isinstance(a, AV) and a.soft: return UNK
            if e[1] == '&&':
                if not M.truth(a, self): return 0
            elif M.truth(a, self): return 1
            b = self.ev(e[3], L)
            return UNK if b is UNK or isinstance(b, AV) and b.soft else int(M.truth(b, self))
        if k == 'un' and e[1] in ('-', '!', '~', '+'):
            v = self.ev(e[2], L)
            if v is UNK or isinstance(v, M.Op): return UNK
            if not isnum(v): return int(not M.truth(v, self)) if e[1] == '!' else UNK
            if isinstance(v, AV) and v.soft and e[1] == '!': return UNK
            p = plain(v)
            return rewrap({'-': lambda: -p, '!': lambda: int(not p), '~': lambda: ~int(p), '+': lambda: p}[e[1]](), v)
        if k == '?':
            c = self.ev(e[1], L)
            if c is UNK or isinstance(c, M.Op) or isinstance(c, AV) and c.soft:
                a = self.ev(e[2], L); b = self.ev(e[3], L)
                return a if (isnum(a) and isnum(b) and a == b) else UNK
            return self.ev(e[2] if M.truth(c, self) else e[3], L)
        if k in ('pre', 'post'):
            lv = self.lval(e[2], L); old = self.get(lv)
            if not isnum(old): return UNK
            new = rewrap(plain(old) + (1 if e[1] == '++' else -1), old)
            self.put(lv, new)
            return new if k == 'pre' else old
        if k == 'assign' and e[1] != '=':
            lv = self.lval(e[2], L); v = self.ev(e[3], L); old = self.get(lv)
            nv = binop(e[1][:-1], old, v) if isnum(old) and isnum(v) else UNK
            self.put(lv, nv)
            return nv
        if k == 'index':
            arr = self.ev(e[1], L); ix = self.ev(e[2], L)
            if isinstance(arr, M.Ref): return arr if ix == 0 else UNK
            if isinstance(arr, LPtr) and isnum(ix): return arr.at(int(ix))   # p += n ; p[0] (Cyclops's beam)
            if not isinstance(arr, list) or not isnum(ix):
                if isinstance(arr, (list, M.Ref)) or arr is UNK or isnum(arr) or isinstance(arr, AV):
                    return self.soft('an entry of a table the run does not have (%s)' % A.text(e)[:40])
                return UNK
            v = arr[int(ix)] if 0 <= int(ix) < len(arr) else UNK
            return rewrap(v, ix) if isnum(v) else v
        if k == 'cast':
            v = self.ev(e[1], L)
            if v is UNK: return UNK
            ty = e[2] if len(e) > 2 else ''
            if isnum(v) and ty in ('Float', 'float', 'double'): return rewrap(float(v), v)
            src = v
            if isnum(v) and ty in ('int', 'Sint32', 'Uint32', 'Sint16', 'Uint16', 'Sint8', 'Uint8', 'short', 'char'):
                v = int(v)
            return rewrap(M.Sim.ev(self, ('cast', ('num', v), ty), L), src) if isnum(v) else v
        return Ext.ev(self, e, L)

    # ---- calls
    def call(self, e, L):
        f = e[1]
        if f[0] == 'index':
            ix = self.ev(f[2], L)
            if not isnum(ix): return UNK
            tbl = self.ev(f[1], L)
            if not isinstance(tbl, list) or not 0 <= int(ix) < len(tbl) or not isinstance(tbl[int(ix)], M.Fn): return UNK
            return self.run(tbl[int(ix)].name, [self.ev(a, L) for a in e[2]])
        if f[0] == 'cast': f = f[1]
        if f[0] != 'id':
            v = self.ev(f, L)
            return self.run(v.name, [self.ev(a, L) for a in e[2]]) if isinstance(v, M.Fn) and v.name in self.F else UNK
        n = f[1]
        if n in L:
            v = L[n]
            return self.run(v.name, [self.ev(a, L) for a in e[2]]) if isinstance(v, M.Fn) and v.name in self.F else UNK
        if n not in self.F and n in INDEX:
            self.code.add(INDEX[n]); self.F = self.code.F
        if n == 'caldir_pos_256' and len(e[2]) == 2:
            # the direction from one place to another, 256 to the turn, 0 straight up and 64
            # forward (o_sub1.c): worked out here, as its places are often a local VEC3 (&v)
            # that a called function cannot see
            xy = []
            for a in e[2]:
                p = self.ev(a, L)
                if isinstance(p, FPtr): xy.append((self.read(p.root, p.field + '.x'), self.read(p.root, p.field + '.y')))
                elif isinstance(p, tuple) and p[:1] == ('addr',) and isinstance(L.get(p[1]), dict):
                    xy.append((L[p[1]].get('x', UNK), L[p[1]].get('y', UNK)))
                elif isinstance(p, dict):
                    xy.append((p.get('x', UNK), p.get('y', UNK)))
                else: xy.append((UNK, UNK))
            (fx, fy), (tx, ty) = xy
            if not all(isnum(v) for v in (fx, fy, tx, ty)): return UNK
            at = int(round(math.atan2(plain(ty) - plain(fy), plain(tx) - plain(fx)) * 128 / math.pi))
            return rewrap((64 - at) & 0xff, tx, ty, fx, fy)
        if n == 'Rnd' and self.scen.get('seed') is not None:
            # a run with the random numbers drawn: the game's own generator (o_sub1.c Rnd),
            # from a state the seed picks
            k0, k1 = self.krnd
            tmp = ((k0 << 8) + k1) * 3 // 256 & 0xffff
            k1 = (k1 + tmp) & 0xff; k0 = tmp & 0xff
            self.krnd = (k0, k1)
            return k1
        if n not in self.F and n in O_SUB1:
            # the shared helpers that aim and move a work along a direction (o_sub1.c)
            self.code.add(os.path.join(SRC, 'o_sub1.c')); self.F = self.code.F
        if n in self.F:
            return self.run(n, [self.ev(a, L) for a in e[2]])
        args = e[2]
        if n == 'work_get':
            vals = [self.ev(a, L) for a in args]
            if len(self.works) >= MAX_WORKS: return 0
            r = 'w%d' % len(self.works)
            chain = vals[1] if len(vals) > 1 else 0
            # its place in its chain's list (work_prev, work_next): hit_work.c Pull_work
            lst = self.lists.setdefault(chain if isnum(chain) else -1, [])
            m = vals[0].root if vals and isinstance(vals[0], M.Ref) else None
            flag = int(vals[2]) if len(vals) > 2 and isnum(vals[2]) else 0
            if flag == 1 or (flag in (2, 3) and m not in lst): lst.append(r)
            elif flag == 2: lst.insert(lst.index(m) + 1, r)
            elif flag == 3: lst.insert(lst.index(m), r)
            else: lst.insert(0, r)
            w = {'root': r, 'parent': self.cur['root'] if self.cur else None, 'born': self.frame + 1,
                 'chain': chain, 'anims': [], 'af': 0, 'frames': 0, 'dead': False, 'cap': None,
                 'follows': False, 'fns': [], 'colors': [], 'seen_fns': set(),
                 'assumed': set(self.pre_assumed), 'hit_ever': False, 'track': [], 'master_reads': 0,
                 'ev': [], 'tlf': []}
            if self.cur is not None and self.cur['root'] in lst and lst.index(r) > lst.index(self.cur['root']):
                w['born'] = self.frame       # joins its list after the running work: runs this frame
            self.works.append(w); self.W[r] = w
            self.mem[(r, 'chain_no')] = chain
            return M.Ref(r)
        if n == 'Push_work':
            v = self.ev(args[0], L)
            if isinstance(v, M.Ref) and v.root in self.W:
                self.W[v.root]['dead'] = True
                for lst in self.lists.values():
                    if v.root in lst: lst.remove(v.root)
            return 0
        if n == 'CHAR_PART_COPY':
            d = self.ev(args[0], L); s = self.ev(args[1], L)
            if isinstance(d, M.Ref) and isinstance(s, M.Ref):
                for fld in COPIED: self.write(d.root, fld, self.read(s.root, fld))
                # the frame the source shows, which the copy shows from (Omega Red's coil links
                # take the head's sprite): as an animation set at that frame
                sw, dw = self.W.get(s.root), self.W.get(d.root)
                last = next((x for x in reversed(sw['ev']) if len(x) == 4), None) if sw else None
                # (its timeline only: the animations the piece's own code sets stay its list)
                if dw is not None and last is not None and self.AN is not None:
                    st = sw.get('st'); g, i = last[1], last[2]
                    fi = st.fi if st is not None and st.p is not None and st.p == self.AN.ptr(g, i) else last[3]
                    dw.setdefault('st', AnimState(self.AN)).set(g, i, fi)
                    dw['ev'].append([max(self.frame, 0), g, i, int(fi)])
            return 0
        if n in ('pl_char_set', 'pl_char_set2', 'ef_char_set', 'ef_char_set2'):
            v = [self.ev(a, L) for a in args]
            w = v[0] if v else None
            if not isinstance(w, M.Ref): return 0
            g, i = v[1], v[2]
            g = int(g) & 0xff if isnum(g) else None
            i = int(i) & 0xff if isnum(i) else None
            if w.root in self.W:
                wk = self.W[w.root]
                wk['anims'].append((g, i, self.frame, A.text(args[1]), A.text(args[2])))
                if 'set_by' not in wk: wk['set_by'] = list(self.cur_fn)
                wk['af'] = 0
                start = v[3] if len(v) > 3 and n.endswith('2') and isnum(v[3]) else 0
                if g is not None and i is not None:
                    if self.AN is not None:
                        wk.setdefault('st', AnimState(self.AN)).set(g, i, int(start))
                    wk['ev'].append([max(self.frame, 0), g, i, int(start)])
            elif w.root == 'pl':
                self.master_anims.append((g, i))
            self.write(w.root, 'char_no.b.grp', g if g is not None else UNK)
            self.write(w.root, 'char_no.b.no', i if i is not None else UNK)
            self.write(w.root, 'char_no.w', (g << 8 | i) if g is not None and i is not None else UNK)
            return 0
        if n in ('pl_char_move', 'ef_char_move'):
            w = self.ev(args[0], L) if args else None
            if isinstance(w, M.Ref) and w.root in self.W:
                wk = self.W[w.root]
                ev = wk['ev']; f = max(self.frame, 0)
                # code that steps its animation until a frame matches the player's (Gambit's
                # pieces): with no match it would never end, so a work that steps hundreds of
                # times in one frame is given up on
                k = wk.setdefault('mv', [f, 0])
                if k[0] != f: k[0], k[1] = f, 0
                k[1] += 1
                if k[1] > 300: raise RuntimeError('animation stepped without end')
                if ev and len(ev[-1]) == 2 and ev[-1][0] - ev[-1][1] == f: ev[-1][1] -= 1    # [from, -count]
                else: ev.append([f, -1])
                st = wk.get('st')
                if st is not None and st.p is not None:
                    at = (st.p, st.fi); r = st.move()
                    if (st.p, st.fi) != at:
                        # a new frame: its codes replace what the code wrote over the last one's
                        # (Zangief's breath clears cg_type, then waits for the next mark)
                        for fd in list(M.CG_BYTE) + ['cg_rival', 'cg_ctr']: self.mem.pop((w.root, fd), None)
                    return r
                return -1 if wk['af'] >= ANIM_LEN else 0
            return UNK
        if n in ('HI_BYTE', 'LO_BYTE'): return self.byte(n, args, L)
        if re.search(r'col', n) and n not in FMAC:
            v = [self.ev(a, L) for a in args]
            w = v[0] if v else None
            tgt = self.W.get(w.root) if isinstance(w, M.Ref) else None
            if tgt is None and self.cur is not None: tgt = self.cur
            if tgt is not None and len(tgt['colors']) < 6:
                txt = n + '(' + ', '.join(A.text(a) for a in args[1:]) + ')'
                if txt not in tgt['colors']: tgt['colors'].append(txt)
            return 0
        if n in FMAC and not n.startswith('HIT_'):
            try: return self.expand(n, args, L)
            except (M.EndMove, M.Stall): raise
            except Exception: return UNK
        vals = [self.ev(a, L) for a in args]
        if self.cur is not None and re.match(r'(hit_work_set|pl_ef_catch_set|ef_\w+_catch_set)$', n):
            self.cur['hit_ever'] = True
        if re.search(r'scr_in|_in_ck|in_scr', n): return 1
        if n == 'nlAtan256' and len(vals) > 1 and isnum(vals[0]) and isnum(vals[1]):    # (y, x): 256 to the turn
            return rewrap(int(round(math.atan2(plain(vals[0]), plain(vals[1])) * 128 / math.pi)) & 0xff, vals[0])
        if n in ('nlSin', 'nlCos') and vals and isnum(vals[0]):        # an angle of 0x10000 to the circle
            return rewrap((math.sin if 'Sin' in n else math.cos)(plain(vals[0]) * math.pi / 32768), vals[0])
        if n in ('fsin', 'fcos', 'sinf', 'cosf', 'sin', 'cos') and vals and isnum(vals[0]):
            return rewrap((math.sin if 'sin' in n else math.cos)(plain(vals[0])), vals[0])
        if re.match(r'(Rnd|rnd|random|ran)', n):
            r = self.assume(128, 'random numbers in the middle of their range')
            if isinstance(r, AV): r.rnd = True
            return r
        return self.soft('what %s() gives' % n)

    def run(self, name, args):
        if name not in self.F and name in INDEX:
            # a function of another file, reached through a table (B.B. Hood's pls1f_01b.c)
            self.code.add(INDEX[name]); self.F = self.code.F
        if self.cur is not None and name not in self.cur['seen_fns']:
            self.cur['seen_fns'].add(name); self.cur['fns'].append(name)
        return M.Sim.run(self, name, args)

    # ---- the world
    def capture(self, w):
        r = w['root']; g = lambda f: self.mem.get((r, f), 0)
        w['cap'] = {'pos': (g('pos.x'), g('pos.y')), 'spd': (g('spd.x'), g('spd.y')),
                    'col_no': g('col_no'), 'col_flag': g('col_flag'), 'prio': g('prio'), 'sub_prio': g('sub_prio'),
                    'atck': g('atck_flag'), 'disp': g('disp_flag'), 'frame': self.frame,
                    # its facing, only when its own code wrote one (unwritten reads 0)
                    'dir': self.mem[(r, 'disp_dir')] if (r, 'disp_dir') in self.mem else None}

    def go(self, setter, args):
        self.frame = -1
        try:
            r = self.run(setter, args)
            post = getattr(self, 'post', None)
            if post and isinstance(r, M.Ref) and r.root in self.W:
                # what the move's code does to the work its setter made (if( ew = set( pl_w ) )
                # ew->pos.x = em->pos.x): Anakaris's coffin over the opponent, Thanos's pieces' sides
                var, then, loc = post
                L = {k: (M.Ref(v.root) if isinstance(v, M.Ref) else v) for k, v in loc.items()}
                L[var] = r
                try: self.exec(then, L)
                except (M.EndMove, M.Stall): pass
        except Exception:
            pass
        need = getattr(self, 'need', None)
        for frame in range(self.scen.get('frames') or FRAMES):
            self.frame = frame
            live = [w for w in self.works if not w['dead'] and w['born'] <= frame]
            if not live and all(w['dead'] for w in self.works): break
            if need is not None and not getattr(self, 'full', False) \
                    and all(r in self.W and (self.W[r]['dead'] or 'cap2' in self.W[r]) for r in need):
                break           # the assuming run: every piece it is for is placed
            ran = set()
            while True:
                # the works in the order the game moves them: each chain's list in turn (Work_move)
                live = [w for w in self.in_order() if not w['dead'] and w['born'] <= frame and w['root'] not in ran]
                if not live: break
                w = live[0]; ran.add(w['root'])
                fn = self.mem.get((w['root'], 'jmp_addr'))
                if not isinstance(fn, M.Fn) or fn.name not in self.F:
                    w['dead'] = True; continue
                self.cur = w
                n0 = len(w['anims'])
                try:
                    self.depth = 0
                    self.run(fn.name, [M.Ref(w['root'])])
                except RecursionError:
                    w['dead'] = True
                except Exception as x:
                    # a piece the run cannot follow ends here (MOVE_EFFECTS_DEBUG=1: say why)
                    if os.environ.get('MOVE_EFFECTS_DEBUG'):
                        sys.stderr.write('work error %s %s: %r\n' % (CUR.get('cid'), fn.name, x))
                    w['dead'] = True
                at = self.mem.get((w['root'], 'atck_flag'), 0)
                if isnum(at) and at and self.mem.get((w['root'], 'disp_flag'), 1) != 0 :
                    w['hit_ever'] = True
                if len(w['track']) < 60:
                    w['track'].append((self.mem.get((w['root'], 'pos.x')), self.mem.get((w['root'], 'pos.y'))))
                # the timeline: shown or not, and where, each frame it ran
                dv = self.mem.get((w['root'], 'disp_flag'), 0)
                w['tlf'].append((frame, bool(dv) if isnum(dv) else False,
                                 self.mem.get((w['root'], 'pos.x')), self.mem.get((w['root'], 'pos.y')), w['dead']))
                # its size (scale, which the sprite is drawn at: a ball that swells, a ring
                # that shrinks): kept when the code changed it from the player's 1.0
                sx, sy = self.mem.get((w['root'], 'scale.x')), self.mem.get((w['root'], 'scale.y'))
                if isnum(sx) and isnum(sy):
                    sc = w.setdefault('sc', []); v = [round(plain(sx), 3), round(plain(sy), 3)]
                    if (sc and sc[-1][1:] != v) or (not sc and v != [1.0, 1.0]): sc.append([frame] + v)
                # how solid it is drawn (alpha, sprite.c spr.trnsl): kept when the code changed it
                # from the player's 1.0 (Cable's Viper Beam at half)
                al = self.mem.get((w['root'], 'alpha'))
                if isnum(al):
                    v = round(min(1.0, max(0.0, plain(al))), 3); aa = w.setdefault('al', [])
                    if (aa and aa[-1][1] != v) or (not aa and v != 1.0): aa.append([frame, v])
                if w['cap'] is None and (w['anims'] or w['frames'] >= 1):
                    self.capture(w)
                elif w['cap'] is not None and 'cap2' not in w:
                    c = w['cap']; self.capture(w); w['cap2'] = w['cap']; w['cap'] = c
                w['frames'] += 1; w['af'] += 1
                self.cur = None
        return self.works

    def in_order(self):
        pos = {}
        for c, lst in self.lists.items():
            for k, r in enumerate(lst): pos[r] = (c if isnum(c) else 99, k)
        return sorted(self.works, key=lambda w: pos.get(w['root'], (99, 1000 + int(w['root'][1:]))))

def binop(op, a, b):
    if isinstance(a, AV) or isinstance(b, AV):
        if op in ('<', '>', '<=', '>=', '==', '!=') and any(isinstance(v, AV) and v.soft for v in (a, b)):
            return UNK          # a test of the game's state: unknown, as in the first run
        for x, y in ((a, b), (b, a)):
            if getattr(x, 'rnd', False) and isnum(y) and op in ('&', '%'):      # Rnd() & 7: the middle, 4
                m = int(y) + 1 if op == '&' else int(y)
                return rewrap(m // 2, x)
        return rewrap(binop(op, plain(a), plain(b)), a, b)
    if isinstance(a, M.Ref) or isinstance(b, M.Ref):
        if op in ('==', '!='):
            same = isinstance(a, M.Ref) and isinstance(b, M.Ref) and a.root == b.root
            return int(same == (op == '=='))
        return UNK
    if not (isnum(a) and isnum(b)): return UNK
    try:
        if op == '+': return a + b
        if op == '-': return a - b
        if op == '*': return a * b
        if op == '/': return (a / b if isinstance(a, float) or isinstance(b, float) else int(a / b)) if b else UNK
        if op == '%': return a % b if b else UNK
        if op == '<<': return int(a) << int(b)
        if op == '>>': return int(a) >> int(b)
        if op == '&': return int(a) & int(b)
        if op == '|': return int(a) | int(b)
        if op == '^': return int(a) ^ int(b)
        if op == '<': return int(a < b)
        if op == '>': return int(a > b)
        if op == '<=': return int(a <= b)
        if op == '>=': return int(a >= b)
        if op == '==': return int(a == b)
        if op == '!=': return int(a != b)
    except (ValueError, OverflowError):
        return UNK
    return UNK

# ================================================================ reading the code

INDEX = {}        # setter or other function of an effect file -> the file
DEFS = None; SRC = None; INC = None

def setup(path):
    global DEFS, SRC, INC
    M.setup(path); DEFS = M.DEFS
    SRC = os.path.join(path, 'src'); INC = os.path.join(path, 'include')
    for h in sorted(glob.glob(os.path.join(INC, '*.h'))):
        t = M.strip_comments(open(h, encoding='utf-8', errors='replace').read())
        struct_fields(t); load_fmacros(t)
    A.INCLUDES[:] = glob.glob(os.path.join(INC, '*.h'))
    for f in sorted(glob.glob(os.path.join(SRC, '*.c'))):
        if re.match(r'(pls|shl)[0-9a-f]{2}_', os.path.basename(f)):
            for m in M.FUNC.finditer(M.strip_comments(open(f, encoding='utf-8', errors='replace').read())):
                if SETTER.match(m.group(1)): INDEX.setdefault(m.group(1), f)

def char_defines(h):
    d = dict(DEFS)
    dp = os.path.join(INC, f'pl{h}_def.h')
    if os.path.exists(dp):
        for m in re.finditer(r'#define\s+(\w+)\s+([^\n]+)', M.strip_comments(open(dp, encoding='utf-8', errors='replace').read())):
            M.add_define(d, m.group(1), m.group(2))
    return d

ECODE = {}
def effect_code(f):
    if f not in ECODE:
        h = os.path.basename(f)[3:5]
        ECODE[f] = Code([f], char_defines(h))
    return ECODE[f]

def walk(node, fn, conds=()):
    """fn(node, conds) for every node, with the if conditions (text, taken) above it"""
    if isinstance(node, tuple):
        if node and node[0] == 'if':
            walk(node[1], fn, conds)
            walk(node[2], fn, conds + ((A.text(node[1]), True),))
            if node[3] is not None: walk(node[3], fn, conds + ((A.text(node[1]), False),))
            return
        if node and node[0] == 'switch':
            walk(node[1], fn, conds)
            sw = A.text(node[1]); lab = {ix: A.text(ce) for ce, ix in node[3]}
            cur = conds
            for ix, x in enumerate(node[2]):
                if ix in lab: cur = conds + ((f'{sw} == {lab[ix]}', True),)
                elif ix == node[4]: cur = conds + ((f'{sw} (default)', True),)
                walk(x, fn, cur)
            return
        fn(node, conds)
        for x in node[1:]: walk(x, fn, conds)
    elif isinstance(node, list):
        for x in node: walk(x, fn, conds)

def sites_of(F):
    """the effect setters' calls in these functions: id -> (function, setter, call node, conditions)"""
    out = {}
    for n, (params, body) in F.items():
        if body[0] == 'error': continue
        def see(node, conds, n=n):
            if node[0] == 'call' and node[1][0] == 'id' and node[1][1] in INDEX and node[1][1] not in F:
                out[id(node)] = (n, node[1][1], node, conds)
        walk(body, see)
    return out

def refs_of(F):
    """function -> the functions it names (calls and jump tables)"""
    out = {}
    for n, (params, body) in F.items():
        s = set()
        def see(node, conds, s=s):
            if node[0] == 'id' and node[1] in F: s.add(node[1])
        walk(body, see)
        out[n] = s
    return out

def reach(refs, root):
    seen = {root}; todo = [root]
    while todo:
        for m in refs.get(todo.pop(), ()):
            if m not in seen: seen.add(m); todo.append(m)
    return seen

def comment_before(text, fn):
    """the comment just above a function's definition, without its frame of = or - lines"""
    m = re.search(r'(?:^|\n)[^\n;{}]*\b' + re.escape(fn) + r'\s*\([^;{}]*\)\s*\{', text)
    if not m: return None
    head = text[:m.start()].rstrip()
    parts = []
    while head.endswith('*/'):
        i = head.rfind('/*')
        if i < 0: break
        c = head[i + 2:-2].strip(' \t*=-\n')
        c = re.sub(r'\s*\*/\s*/\*\s*', ' ', c)
        c = re.sub(r'[=\-]{6,}', ' ', c)
        c = re.sub(r'\s+', ' ', c).strip()
        if c: parts.insert(0, c)
        head = head[:i].rstrip()
    t = ' '.join(parts)
    return t or None

def header(text):
    m = re.match(r'\s*/\*(.*?)\*/', text, re.S)
    if not m: return ''
    return re.sub(r'\s+', ' ', m.group(1)).strip()

def sentence(t, n=160):
    if not t: return ''
    m = re.match(r'(.+?[.:;])(\s|$)', t)
    s = m.group(1) if m else t
    s = s.rstrip('.:;')
    return s if len(s) <= n else s[:n - 1] + '…'

# ================================================================ an effect's run

def to_eff(v):
    if isinstance(v, M.Ref): return v if v.root in ('pl', 'lw') else UNK
    if isnum(v): return v
    return UNK

def rnd(v, k=2):
    if isinstance(v, float):
        v = round(v, k)
        return int(v) if v == int(v) else v
    return v

ERUN = {}
O_SUB1 = {'dir_spd_move', 'dir_move'}
OVERLAY_SECONDS = 150   # at most this long a character on its round-long effects
CUR = {'cid': None}   # the character whose effects are being run (its animations: AN)

class _DefNum(dict):
    """a #define's number from the decompilation's headers, or None"""
    def get(self, k, d=None):
        v = DEFS.get(k) if DEFS else None
        return v[1] if isinstance(v, tuple) and v and v[0] == 'num' else d
DEF_NUM = _DefNum()

_HOLDS = {}
def holds(cid):
    """{(g, i): frames} for the animations the character's move sequences hold while a timer
    runs (docs/move_sequences.js): a move simulation plays them once, the game for the timer"""
    if not _HOLDS:
        p = os.path.join(ROOT, 'docs', 'move_sequences.js')
        try:
            t = re.sub(r'/\*.*?\*/', '', open(p, encoding='utf-8').read(), flags=re.S)
            data = json.JSONDecoder().raw_decode(t, t.index('window.MVC2_SEQUENCES=') + len('window.MVC2_SEQUENCES='))[0]
        except (OSError, ValueError):
            data = {}
        for c, groups in data.items():
            h = _HOLDS.setdefault(int(c), {})
            for seqs in groups.values():
                for sq in seqs:
                    for v in sq['variants']:
                        prev = None
                        for st in v['steps']:
                            if isinstance(st, dict) and 'hold' in st and st.get('frames'):
                                h[tuple(st['hold'])] = max(h.get(tuple(st['hold']), 0), st['frames'][0])
                                # by the animation before it too (Cable's Viper Beam: L 15, H 41)
                                if prev is not None:
                                    k = (prev, tuple(st['hold']))
                                    h[k] = max(h.get(k, 0), st['frames'][0])
                            prev = tuple(st[:2]) if isinstance(st, list) else tuple(st['hold']) if isinstance(st, dict) and 'hold' in st else None
        _HOLDS.setdefault(-1, {})
    return _HOLDS.get(cid, {})

def stretch_plan(cid, plan, at=None, before=None, since=0):
    """a plan's held animations given their timer's length: the steps after one wait for it.
    at: the animation playing at the call, before: the one before it (Cable's beam is set once
    21/4 has begun, which he then holds for 15 frames or 41); since: how long it had played"""
    h, out, shift = holds(cid), [], 0
    steps = list(plan)
    first = 0
    if at is not None and None not in at and (not steps or steps[0][0] > 0):
        steps = [(-max(0, since), at[0], at[1])] + steps; first = 1
    prev = tuple(before) if before is not None and None not in before else None
    for n, (dt, g, i) in enumerate(steps):
        out.append((dt + shift, g, i))
        n_hold = h.get((prev, (g, i))) if prev is not None else None
        if n_hold is None: n_hold = h.get((g, i))
        if n_hold is not None and n + 1 < len(steps):
            shift = max(shift, dt + shift + n_hold - steps[n + 1][0])
        prev = (g, i)
    return tuple(out[first:])

def char_anims(cid):
    """the character's animations (move_sequences' Anims), or None without the sprite data"""
    return M.anim_data().get(cid) if cid is not None else None

class AnimState:
    """a work's animation as pl_char.c plays it: set (from a frame), stepped, ended"""
    __slots__ = ('A', 'p', 'fi', 'ctr', 'b')
    def __init__(self, A): self.A = A; self.p = None; self.fi = 0; self.ctr = 0; self.b = bytes(20)
    def _copy(self):
        self.ctr, self.b = self.A.anims[self.p][0][self.fi]
    def _adv(self):
        frames, nx = self.A.anims[self.p]
        if self.fi + 1 < len(frames): self.fi += 1; end = False
        else:
            end = True
            if nx and nx in self.A.anims: self.p, self.fi = nx, 0
        self._copy(); return end
    def set(self, g, i, start=0):
        p = self.A.ptr(g, i)
        if not p or p not in self.A.anims: self.p = None; return False
        self.p = p; self.fi = max(0, min(int(start), len(self.A.anims[p][0]) - 1)); self._copy()
        n = 0
        while not self.ctr and n < 256: self._adv(); n += 1
        return True
    def move(self):
        if self.p is None: return 0
        end = False
        self.ctr = (self.ctr - 1) & 0xff
        if not self.ctr:
            n = 0
            while True:
                if self._adv(): end = True
                n += 1
                if self.ctr or n > 256: break
        return -1 if end else 0
    def cg(self, field):
        b = self.b
        if field == 'cg_rival': return b[16] | b[17] << 8
        if field == 'cg_ctr': return M.s8(self.ctr)
        o, sg = M.CG_BYTE[field]
        return M.s8(b[o]) if sg else b[o]

def master_frames(A, g, i, skip, n, plan=()):
    """the player's animation (g, i) played from its start, `skip` frames on, then n frames:
    each frame's (group, animation, frame bytes), for the effects that read his frame codes or
    his animation. plan: the animations the move goes on to, (frames after the call, g, i)"""
    at = dict((dt, (g2, i2)) for dt, g2, i2 in plan)
    if 0 in at: (g, i), skip = at[0], 0          # set in the call's own frame, after it
    st = AnimState(A)
    if not st.set(g, i): return None
    for _ in range(max(0, skip)): st.move()
    out = []
    for k in range(n):
        if k and k in at and st.set(*at[k]): g, i = at[k]
        out.append((g, i, st.b)); st.move()
    return out
def run_effect(setter, args, level, air, anim, snap, skip=0, frames=FRAMES, quick=False, plan=(), act=None, post=None, seed=None):
    """the works a setter makes: [summary], one per work, the first ones the setter's own. The
    player plays his animation `anim` from `skip` frames in, so effects that read his frame codes
    (cg_rival, cg_type) or his animation see them as the game has them."""
    f = INDEX.get(setter)
    if not f: return None
    key = (CUR['cid'], setter, repr(args), level, air, anim, skip, frames, quick, plan, act, seed,
           tuple(sorted((k, v) for k, v in snap.items() if k[0] == 'lw')),
           (post[0], id(post[1]), repr(sorted(post[2].items()))) if post else None)
    if key in ERUN: return ERUN[key]
    code = effect_code(f)
    if setter not in code.F: ERUN[key] = None; return None
    master = dict(snap)
    g, i = anim
    if g is not None and i is not None:
        master[('pl', 'char_no.b.grp')] = g; master[('pl', 'char_no.b.no')] = i; master[('pl', 'char_no.w')] = g << 8 | i
    for k in ('pos.x', 'pos.y', 'pos.z', 'disp_dir', 'pl_dir', 'col_no', 'col_flag', 'prio', 'disp_flag', 'work_no'):
        master.pop(('pl', k), None)
    # the player's state while the move lasts (pl_def.h: N_SPECIAL in a special move, N_SUPER in
    # a hyper combo), which effects that last as long as it does test (Thanos's Gauntlet Space,
    # Zangief's breath); unless the move's own code set it
    if act is not None: master.setdefault(('pl', 'act_st'), act)
    A = char_anims(CUR['cid'])
    mf = master_frames(A, g, i, skip, frames + 1, plan) if A is not None and g is not None and i is not None else None
    runs = []
    for hit in ((False,) if quick else (False, True)):
        # the second run also moves the player's draw priority, to see a piece that keeps its own
        # in step with his
        S = EffSim(code, {'level': level, 'air': air, 'hit': hit, 'prio': PL_PRIO + 2 * hit, 'mframes': mf, 'frames': frames, 'seed': seed}, master)
        S.post = post
        works = S.go(setter, [to_eff(a) for a in args])
        runs.append((works, S))
    # the facing run: the player facing left, to tell a piece that faces with him from one its
    # code turns against him or a fixed way (each piece's disp_dir in both runs: describe)
    if not quick:
        ml = dict(master); ml[('pl', 'disp_dir')] = 0; ml[('pl', 'pl_dir')] = 0     # the move's state, facing left
        SL = EffSim(code, {'level': level, 'air': air, 'hit': False, 'prio': PL_PRIO, 'mframes': mf, 'frames': frames, 'seed': seed, 'face': 0}, ml)
        SL.post = post
        try: left = SL.go(setter, [to_eff(a) for a in args])
        except Exception: left = []
        runs[0][1].left_dir = {w['root']: (w['cap'] or {}).get('dir') for w in left}
    # the assuming runs: what the first ones cannot know taken as likely values, for the places
    # they leave unknown
    if quick:
        out = [describe(w, code, runs[0][1]) for w in runs[0][0]]
        ERUN[key] = out
        return out
    # placed, or shown somewhere the run could not work out (a piece that moves to the
    # opponent once it shows): the assuming runs are for those
    late = lambda w: bool(w['ev'] and timeline(w) is None and any(f[1] for f in w['tlf']))
    unsure = lambda w: not placed(w) or late(w) or w.get('blind')
    full = any(late(w) or w.get('blind') for r in runs for w in r[0])
    need0 = {w['root'] for w in runs[0][0] if unsure(w)}
    seen0 = {w['root'] for w in runs[0][0]}
    need1 = {w['root'] for w in runs[1][0] if unsure(w) and w['root'] not in seen0}
    if need0 or need1:
        for hit, need in ((False, need0), (True, need1)):
            S = EffSim(code, {'level': level, 'air': air, 'hit': hit, 'prio': PL_PRIO + 2 * hit, 'lenient': True, 'mframes': mf, 'frames': frames, 'seed': seed}, master)
            S.need = need; S.full = full; S.post = post
            works = S.go(setter, [to_eff(a) for a in args]) if need else []
            runs.append((works, S))
    out = summarize(runs, code)
    ERUN[key] = out
    ELW[id(out)] = set(getattr(runs[0][1], 'lw_w', ()))
    ELW_T[id(out)] = (dict(getattr(runs[0][1], 'lw_t', {})), dict(getattr(runs[0][1], 'lw_z', {})))
    return out

ELW = {}    # id(an effect run's result): the fields of the player's local work its first run wrote
ELW_T = {}  # and the frames of the run each was first set in (not 0), and first cleared in after

def waits_on(eff, signals, waiting):
    """whether the move waits for this effect: its run wrote a field only effects set that the
    move's states test (Chun-Li's Kikoushou ball and lw->kikoushou_shot_flag)"""
    lw = ELW.get(id(eff), set()) if eff is not None else set()
    # and it ended within the run: one that outlasts it would hold the player for the run's length
    if not eff or any(o.get('tl') is None or max(b for a, b in o['tl']['v']) >= FRAMES for o in eff if o):
        return False
    said = [x for x in signals or () if x in lw and re.search(r'if\s*\(\s*!?\s*lw->%s\s*\)' % re.escape(x), waiting)]
    if not said: return False
    # the frame after the effect first says it, when that is before its end: the move goes on
    # then (Iron Man's cannon says ready_flag when its drop ends, and falls on into his hands)
    on, off = ELW_T.get(id(eff), ({}, {}))
    t = [on.get(x) if re.search(r'if\s*\(\s*lw->%s\s*\)' % re.escape(x), waiting) else off.get(x) for x in said]
    end = max(b for o in eff if o for a, b in o['tl']['v'])
    if all(isinstance(v, int) for v in t) and min(t) + 1 < end: return max(1, min(t) + 1)
    return True

def layer_of(prio, prio2, sub):
    """lower priorities are drawn nearer (prio_z_tbl); at one priority the lower sub_prio is drawn
    first, and so nearer, and a player before an effect of the same sub_prio"""
    if not isnum(prio): return None, 'its draw priority is not worked out'
    p = int(prio)
    if isnum(prio2) and int(prio2) - p == 2:          # kept at the player's priority, or next to it
        d = p - PL_PRIO
        if d < 0: return 'front', f"drawn {-d} priority nearer than the player's"
        if d > 0: return 'back', f"drawn {d} priority further than the player's"
        sp = int(sub) if isnum(sub) else 0
        if sp < 0: return 'front', f"at the player's priority, drawn before him (sub_prio {sp})"
        return 'back', f"at the player's priority, drawn after him (sub_prio {sp})"
    if p in FRONT: return 'front', None
    if p in BACK: return 'back', None
    if 1 <= p <= 6: return None, f'draw priority {p}, among the players (1 to 6, the attacker lowest)'
    return None, f'draw priority {p}'

def placed(w):
    return bool(w['cap']) and all(isnum(v) for v in w['cap']['pos'])

def summarize(runs, code):
    works0, S0 = runs[0]
    hitworks, S1 = runs[1]
    alt0 = {w['root']: w for w in runs[2][0]} if len(runs) > 2 else {}
    alt1 = {w['root']: w for w in runs[3][0]} if len(runs) > 3 else {}
    out = []
    by_root = {w['root']: w for w in hitworks}
    for w in works0:
        hw = by_root.get(w['root'])
        w['prio2'] = hw['cap']['prio'] if hw is not None and hw['cap'] else None
        w['alt'] = alt0.get(w['root'])
        o = describe(w, code, S0)
        if o is None: continue
        hw = by_root.get(w['root'])
        if hw is not None:
            extra = [a for a in anim_list(hw) if a not in o['anims']]
            if extra: o['hit_anims'] = extra
        out.append(o)
    # works only the hit makes (sparks, a burst)
    seen = {w['root'] for w in works0}
    for w in hitworks:
        if w['root'] in seen: continue
        w['alt'] = alt1.get(w['root'])
        o = describe(w, code, S1)
        if o is None: continue
        o['on_hit'] = True
        out.append(o)
    if S0.master_anims:
        for o in out[:1]:
            o['player_set'] = [list(x) for x in dict.fromkeys(S0.master_anims) if None not in x]
    return out

def timeline(w):
    """what a work did, frame by frame from the call (frame 0 the frame of the call), for a viewer
    to play: 'e' its animation events in order, [frame, group, animation, from frame] for a set and
    [frame, -n] for n frames of stepping it from that frame; 'v' the frames it was shown,
    [from, to) pairs; 'p' where it was, [frame, x, y, dx, dy]: from that frame (x, y) moving
    (dx, dy) a frame, in game units from the player facing right, y up. None if a place it was
    shown at is not known."""
    if not w['ev'] or not w['tlf']: return None
    vis = []; pts = []
    # a frame shown before the code first places the piece is left out: the game draws it where
    # work_get left it, for a frame (Captain America's Hyper Stars & Stripes shield)
    known = [f for f, shown, x, y, dead in w['tlf'] if isnum(x) and isnum(y)]
    for f, shown, x, y, dead in w['tlf']:
        if shown and known and f < known[0]: continue
        if shown and not dead:
            if vis and vis[-1][1] == f: vis[-1][1] = f + 1
            else: vis.append([f, f + 1])
            if not (isnum(x) and isnum(y)): return None
        if isnum(x) and isnum(y): pts.append((f, plain(x), plain(y)))
    if not vis: return None
    segs = []
    for f, x, y in pts:
        if segs:
            s0 = segs[-1]; n = f - s0[0]
            if len(s0) == 5 and abs(s0[1] + s0[3] * n - x) < 0.02 and abs(s0[2] + s0[4] * n - y) < 0.02: continue
            if len(s0) == 3 and n > 0:
                s0.extend([(x - s0[1]) / n, (y - s0[2]) / n]); continue
        segs.append([f, x, y])
    for sg in segs:
        if len(sg) == 3: sg.extend([0, 0])
    r = lambda v, k=2: round(v, k) if isinstance(v, float) else v
    out = {'e': [list(e) for e in w['ev']][:400], 'v': vis[:200],
           'p': [[sg[0], r(sg[1]), r(sg[2]), r(sg[3], 3), r(sg[4], 3)] for sg in segs][:300]}
    if w.get('zm'): out['z'] = [list(z) for z in w['zm']][:200]    # [frame, zoom record] the code set
    if w.get('sc'): out['s'] = [list(z) for z in w['sc']][:200]    # [frame, scale x, scale y] from then
    if w.get('al'): out['a'] = [list(z) for z in w['al']][:200]    # [frame, alpha] from then
    return out

def never_shown(w):
    """the run followed the work to its end (or the run's) and the game never drew it"""
    t = w.get('tlf') or []
    return bool(t) and not w.get('blind') \
        and (any(dead for f, shown, x, y, dead in t) or t[-1][0] - t[0][0] >= 60) \
        and not any(shown and not dead for f, shown, x, y, dead in t)

def shown_for(tl):
    return sum(b - a for a, b in tl['v'])

def anim_list(w):
    seq = []
    for g, i, fr, gt, it in w['anims']:
        if g is None or i is None: continue
        if (g, i) not in [tuple(x) for x in seq]: seq.append([g, i])
    return seq

def same_start(w, alt):
    """the assuming run's piece starts as the first run's did: the same first animation, or the
    one the first run could not work out (Hulk's quake rocks: rock_char[Rnd() & 7]), set at the
    same frame by the same code"""
    a, b = w['anims'][:1], alt['anims'][:1]
    if a == b: return True
    return bool(a and b) and (a[0][0] is None or a[0][1] is None) and a[0][2:] == b[0][2:]

def describe(w, code, S):
    cap = w['cap']
    anims = anim_list(w)
    unk = ['group %s, animation %s' % (gt if g is None else g, it) for g, i, fr, gt, it in w['anims'] if g is None or i is None]
    if not anims and not unk: return None
    alt = w.get('alt')
    picked = None
    if unk and alt and same_start(w, alt) and anim_list(alt):
        # the assuming run's pick (a random one: the middle of its range)
        picked = anim_list(alt)
        anims = anims + [x for x in picked if x not in anims]
    o = {'work': w['root'], 'parent': w['parent'], 'delay': max(w['born'], 0), 'anims': anims}
    if unk: o['anims_unknown'] = list(dict.fromkeys(unk))[:4]
    if picked: o['anims_assumed'] = True
    first_fr = w['anims'][0][2] if w['anims'] else None
    o['anim_delay'] = (first_fr - max(w['born'], 0)) if first_fr is not None and first_fr >= 0 else 0
    if cap and w['follows'] and w.get('cap2') and all(isnum(v) for v in w['cap2']['pos']):
        cap = dict(cap, pos=w['cap2']['pos'])      # placed from the master again each frame: where it settles
    if cap:
        x, y = cap['pos']
        o['pos'] = [rnd(x), rnd(y)] if isnum(x) and isnum(y) else None
        sx, sy = cap['spd']
        o['spd'] = [rnd(sx, 3), rnd(sy, 3)] if isnum(sx) and isnum(sy) and (sx or sy) else None
        ac = alt.get('cap') if alt and (same_start(w, alt) or not w['anims']) else None
        if o['pos'] is None and ac:
            # the assuming run's place, and what it assumed: what its place was worked out from,
            # else everything it read that the first run could not know
            if alt['follows'] and alt.get('cap2') and all(isnum(v) for v in alt['cap2']['pos']):
                ac = dict(ac, pos=alt['cap2']['pos'])
            ax, ay = ac['pos']
            if isnum(ax) and isnum(ay):
                o['pos'] = [rnd(plain(ax)), rnd(plain(ay))]
                why = whys(ax, ay) or set(alt['assumed'])
                hard = sorted(x for x in why if 'taken as 0' not in x)
                o['assumed'] = '; '.join(hard + sorted(x for x in why if 'taken as 0' in x)[:2]) \
                    or 'a value the run cannot know, taken as 0'
                bx, by = ac['spd']
                if o['spd'] is None and isnum(bx) and isnum(by) and (bx or by):
                    o['spd'] = [rnd(plain(bx), 3), rnd(plain(by), 3)]
        tl = timeline(w)
        if tl is None and alt and same_start(w, alt): tl = timeline(alt)
        elif tl is not None and w.get('blind') and alt and same_start(w, alt):
            # its course turned on a test the first run could not decide (taken as false, which
            # ends a piece early): the assuming run's, where that shows it for longer
            ta = timeline(alt)
            if ta is not None and shown_for(ta) > shown_for(tl):
                tl = ta
                o.setdefault('assumed', '; '.join(sorted(x for x in alt['assumed'] if 'taken as 0' not in x)[:3])
                             or 'a value the run cannot know')
        if tl is not None: o['tl'] = tl
        elif never_shown(w) and not (alt and same_start(w, alt) and not never_shown(alt)):
            # made but never shown in the run (Cyclops's mark where the beam meets the ground,
            # which a level beam never does): drawn nowhere
            o['unseen'] = True
        o['track'] = [(plain(a), plain(b)) for a, b in (w['track'] if o['pos'] is not None and 'assumed' not in o
                                                          else (alt or {}).get('track', w['track']))]
        cf, cn = cap['col_flag'], cap['col_no']
        if isnum(cf) and cf == 0:
            o['pal'] = None; o['pal_expr'] = "col_flag 0: the palette lines the sprite data gives"
        elif isnum(cn):
            o['pal'] = int(cn) - PL_COL
        else:
            o['pal'] = None; o['pal_expr'] = col_exprs(code)
        o['layer'], o['layer_note'] = layer_of(cap['prio'], w.get('prio2'), cap.get('sub_prio'))
        # a priority of its own, nearer or further than every player's (prio_z), not one that keeps
        # with its player's: in front of or behind the other fighters too
        if o['layer'] and not o['layer_note'] and int(cap['prio']) in FRONT | BACK: o['layer_all'] = True
        o['prio_raw'] = (plain(cap['prio']) if isnum(cap['prio']) else None, plain(cap.get('sub_prio')) if isnum(cap.get('sub_prio')) else 0)
        o['hits'] = bool(isnum(cap['atck']) and cap['atck'])
        # a piece the code turns its own way (disp_dir), facing away from the player, who faces
        # right in the run (Fatal Claw's slash behind him, shl07_02.c)
        if isnum(cap.get('dir')) and int(cap['dir']) == 0: o['turned'] = True
        # the same piece with the player facing left (the facing run): facing the other way, it
        # faces with him, or against him; facing the same way, the code fixes it (Fatal Claw's
        # slashes, Omega Red's coil). A facing either run cannot work out stays unknown
        # (FACING_UNSURE: one it works out from a value it cannot know for sure)
        dl = getattr(S, 'left_dir', {}).get(w['root'])
        o['dirs'] = (plain(cap['dir']) if isnum(cap.get('dir')) else None, plain(dl) if isnum(dl) else None)
        if isnum(cap.get('dir')) and isnum(dl):
            r, l = int(cap['dir']) & 1, int(dl) & 1
            o['facing'] = 'fixed' if r == l else ('turned' if not r else None)
    else:
        o.update(pos=None, spd=None, pal=None, layer=None, hits=False)
    if w['colors']:
        o['pal_expr'] = '; '.join(filter(None, [o.get('pal_expr'), *w['colors']]))
    o['follows'] = w['follows'] or bool(alt and alt['follows'] and o.get('assumed'))
    o['hit_ever'] = w['hit_ever']
    # the routine that set its first animation: its comment says what the piece is
    desc = None
    for fn in list(reversed(w.get('set_by', []))) + w['fns']:
        if fn.endswith('_main'): continue
        c = comment_before(code.text.get(code.where.get(fn), ''), fn)
        if c and not re.match(r'^(End of File|static|The master)', c): desc = c; break
    o['desc'] = sentence(desc) if desc else None
    first = w['fns'][0] if w['fns'] else None
    o['file'] = os.path.basename(code.where.get(first, ''))[:-2] if first in code.where else None
    o['fns'] = w['fns'][:6]
    return o

def static_effect_anims(setter):
    """the animations an effect file's code sets, as the C has them: ['group 23, animation no', ...]"""
    f = INDEX.get(setter)
    if not f: return None
    code = effect_code(f); out = []
    S = MoveSim(code, {})
    mine = reach(refs_of(code.F), setter)
    text = '\n'.join(M.strip_comments(code.text[f])[a:b] for a, b in func_spans(code.text[f], mine))
    for m in re.finditer(r'\b(?:pl|ef)_char_set2?\(\s*([\w>\-.]+)\s*,\s*([^,]+?)\s*,\s*([^;]+?)\s*(?:,[^,;]*)?\)\s*;', text):
        if re.split(r'->|\.', m.group(1))[-1] in ('pl_w', 'pl'): continue
        try: g = S.ev(M.P(M.tokenize(m.group(2))).expr(), {})
        except Exception: g = None
        t = f'group {g if isnum(g) else m.group(2)}, animation {m.group(3)}'
        if t not in out: out.append(t)
    return out[:8] or None

def func_spans(src, names):
    s = M.strip_comments(src); out = []
    for m in M.FUNC.finditer(s):
        if m.group(1) not in names: continue
        i = m.end(); d = 1
        while d and i < len(s):
            d += {'{': 1, '}': -1}.get(s[i], 0); i += 1
        out.append((m.start(), i))
    return out

def col_exprs(code):
    t = []
    for f, src in code.text.items():
        for m in re.finditer(r'(\w+(?:->\w+)*->col_no\s*[-+]?=\s*[^;]+);', M.strip_comments(src)):
            s = re.sub(r'\s+', ' ', m.group(1))
            if s not in t: t.append(s)
    return '; '.join(t[:4]) or None

# ================================================================ a character's moves

NAMES = {'main': 'Every frame (the character\'s own routine)', 'dash': 'Dash', 'noki': 'Back dash',
         'appear': 'Entrance', 'win': 'Win pose', 't_kick': 'Team jump-in attack', 'upper': 'Launcher',
         'hold': 'Throw hold', 'tlocal_init': 'Set-up'}
SKIP = re.compile(r'(_ck|tbl_set|atck_set|_atck|catch_set|_catch|sp_unison|sp_gattai|sp_assist|sp_zero)$')

def posts_of(F):
    """id(setter call) -> (variable, statement) for every if( ew = xxx_set( ... ) ) statement in
    the functions F: what the caller does to the work the setter made"""
    out = {}
    def walk(n):
        if not isinstance(n, tuple): 
            if isinstance(n, list):
                for x in n: walk(x)
            return
        if n and n[0] == 'if':
            c = n[1]
            if isinstance(c, tuple) and c[0] == 'assign' and c[1] == '=' and c[2][0] == 'id' \
                    and isinstance(c[3], tuple) and c[3][0] == 'call' and c[3][1][0] == 'id' and SETTER.match(c[3][1][1]):
                out[id(c[3])] = (c[2][1], n[2])
        for x in n: walk(x)
    for params, body in F.values(): walk(body)
    return out

def move_state(r, P):
    """the player's act_st while this move plays, as the game sets it when it starts the move"""
    m = r['move']
    if re.search(r'\bhyper\b', r['name'] or '', re.I): return 'N_SUPER'
    if m.startswith(P + 'catch'): return 'N_CATCH'
    if m.startswith(P + 'atck'): return 'N_NML_ATCK'
    if m == P + 'win': return 'N_WIN'
    return 'N_SPECIAL' if m.startswith(P + 'sp_') else None

def roots_of(cid, F, d, names):
    h = '%02x' % cid; P = f'pl{h}_'
    out = []
    defname = {}
    dp = os.path.join(INC, f'pl{h}_def.h')
    if os.path.exists(dp):
        for m in re.finditer(r'#define\s+(pl[0-9a-f]{2}_sp_\w+)\s+(\w+)', open(dp, encoding='utf-8', errors='replace').read()):
            try: defname.setdefault(M.num(m.group(2)), m.group(1))
            except Exception: pass
    done = set()
    for k, fn in enumerate(M.table_of(F, P + 'sp_atck') or []):
        if fn == '?' or fn not in F: continue
        if fn in done and k not in defname: continue
        done.add(fn)
        out.append(dict(move=defname.get(k, f'{P}sp_{k:02x}'), name=names.get(k) or fn, init=None,
                        root=P + 'sp_atck', setup={'pl_sp_type': k, 'routine_1': 0}, fixed={}, fns=[fn]))
    cc = M.table_of(F, P + 'catch') or []
    for k, fn in enumerate(M.table_of(F, P + 'catch_set') or []):
        if fn == '?' or fn not in F: continue
        out.append(dict(move=f'{P}catch_{k:02x}', name=M.throw_name(fn), init=P + 'catch_set', root=P + 'catch',
                        setup={'catch_no': k}, fixed={}, fns=[fn] + ([cc[k]] if k < len(cc) and cc[k] in F else [])))
    tbl = M.table_of(F, P + 'tbl_set') or []
    gl = None
    m = re.search(r'\(\s*\*\s*' + P + r'tbl\s*\[[^\]]*\]\s*\)[^=]*=\s*\{(.*?)\}\s*;', CHAR_TEXT[cid], re.S)
    if m:
        tbl = [re.sub(r'\(.*\)', '', x).strip() for x in M.strip_comments(m.group(1)).split(',')]
        tbl = [re.findall(r'(\w+)\s*$', x)[0] for x in tbl if re.findall(r'(\w+)\s*$', x)]
    for fn in tbl:
        if fn not in F or SKIP.search(fn) or not fn.startswith(P): continue
        kind = fn[len(P):]
        out.append(dict(move=fn, name=NAMES.get(kind, kind.replace('_', ' ')), init=None, root=fn, setup={},
                        fixed={'hit': 'miss'} if kind in ('appear', 'win', 'main') else {}, fns=[fn]))
    if P + 'atck_set' in F and P + 'atck' in F:
        for at, stance, where in ((0, 0, 'Stand'), (0, 1, 'Crouch'), (1, 2, 'Jump'), (2, 2, 'Super jump')):
            for pk in (0, 1):
                for no in (0, 1, 2):
                    out.append(dict(move=f'{P}atck', name=f'{where} {"LMH"[no]}{"PK"[pk]}', init=P + 'atck_set',
                                    root=P + 'atck', fns=[P + 'atck_set', P + 'atck'],
                                    setup={'atck_type': at, 'atck_pk': pk, 'nml_no': no, 'pl_stance': stance,
                                           'sjump_flag': int(at == 2)},
                                    fixed={'air': stance == 2, 'level': 0}))
    return out

CHAR_TEXT = {}

def explore(code, r, want_cg):
    base = {'level': 0, 'air': False, 'hit': 'miss', 'wall': False, 'press': 0}
    base.update(r['fixed'])
    used = set(); res = {}
    def go(sc):
        key = tuple(sorted(sc.items(), key=str))
        if key not in res:
            S = MoveSim(code, sc)
            st = {('pl', k): v for k, v in r['setup'].items()}
            st[('pl', 'disp_dir')] = 1; st[('pl', 'pl_dir')] = 1
            if sc.get('air'): st[('pl', 'pl_stance')] = 2
            try:
                S.play(r['init'], r['root'], st, max_ticks=600)
            except Exception:
                pass
            res[key] = (sc, S)
        return res[key][1]
    for _ in range(3):
        dims = [k for k in M.DIMS if k in used and k not in r['fixed']]
        grew = False
        for combo in __import__('itertools').product(*[levels_of(r) if k == 'level' else M.DIMS[k] for k in dims]):
            for p in (0, M.ALWAYS):
                sc = dict(base); sc.update(zip(dims, combo)); sc['press'] = p
                u = go(sc).used
                if not u <= used: used |= u; grew = True
        if not grew: break
    if want_cg and any(S.cg_read for sc, S in res.values()):
        for lv in (levels_of(r) if 'level' in used and 'level' not in r['fixed'] else [base['level']]):
            for air in ([False, True] if 'air' in used and 'air' not in r['fixed'] else [base['air']]):
                for cg in CG_TRIES:
                    go(dict(base, level=lv, air=air, cg=cg))
    dims = [k for k in M.DIMS if k in used and k not in r['fixed']]
    return list(res.values()), dims

def levels_of(r):
    """the strengths (atck_level) a move can be done at: a special only light (0) or heavy (1), so
    no run makes a strength 2 the game never gives it"""
    return [0, 1] if r['root'].endswith('sp_atck') else M.DIMS['level']

def when_label(scs, dims, r):
    out = []
    lv = sorted({sc['level'] for sc in scs})
    names = 'LH' if levels_of(r) == [0, 1] else 'LMH'
    if 'level' in dims and len(lv) < len(levels_of(r)): out.append('/'.join(names[v] for v in lv))
    air = {sc['air'] for sc in scs}
    if 'air' in dims and len(air) == 1: out.append('air' if True in air else 'ground')
    hit = {sc['hit'] for sc in scs}
    if 'hit' in dims and len(hit) < 3: out.append('/'.join({'miss': 'miss', 'hit': 'hit', 'guard': 'blocked'}[h] for h in sorted(hit)))
    if all(sc.get('press') for sc in scs): out.append('button held')
    return ' '.join(out) or None

def at_of(sp):
    """the event of a spawn: the conditions it was under that depend on the match"""
    ev = []; dep = False
    for text, cat, taken in sp['conds']:
        kind = cond_kind(text)
        if cat or kind:
            if cat or kind in ('event', 'end', 'hit'): dep = True
            t = text if taken else f'!( {text} )'
            if t not in ev: ev.append(t)
    frame = None if dep else sp['tick'] - sp['anim_tick']
    if not ev:
        ev = [f'the state {sp["fn"][-1]} runs' if sp['fn'] else None]
    return frame, '; '.join(x for x in ev if x)[:160] or None

def static_anims(F, d, fn):
    """constant animations the routine with the call sets, or the routine before it in its table"""
    got = M.static_sets(F, d, [fn])
    if got: return got[-1:]
    for n, (params, body) in F.items():
        if body[0] == 'error': continue
        for s in body[1]:
            if s[0] != 'decl': continue
            for nm, init in s[1]:
                if init and init[0] == 'table':
                    items = [x[1] if x[0] == 'id' else (x[1][1] if x[0] == 'cast' and x[1][0] == 'id' else None) for x in (init[1] or [])]
                    if fn in items:
                        k = items.index(fn)
                        for prev in reversed(items[:k]):
                            if prev and prev in F:
                                got = M.static_sets(F, d, [prev])
                                if got: return got[-1:]
    return []

# ================================================================ entries

def entries_for(eff, base):
    """one entry per work an effect run made"""
    out = []
    if not eff:
        e = dict(base); e.update(anims=[], pos=None, pal=None, layer=None, note='the run saw no animation set')
        st = static_effect_anims(base['effect'])
        if st: e['anims_unknown'] = st
        classify(e, {})
        return [e]
    roots = {o['work']: k for k, o in enumerate(eff)}
    for k, o in enumerate(eff):
        e = dict(base)
        e['anims'] = o['anims']
        e['pos'] = o.get('pos')
        e['pal'] = o.get('pal')
        if o.get('pal_expr'): e['pal_expr'] = o['pal_expr']
        e['layer'] = o.get('layer')
        if o.get('layer_all'): e['layer_all'] = True
        if o.get('spd'): e['spd'] = o['spd']
        if o.get('follows'): e['follows'] = True
        if o.get('facing') and base['effect'] not in FACING_UNSURE:
            if o.get('turned'): e['turned'] = True
            if o['facing'] == 'fixed' and base['effect'] in FACING_FIXED: e['fixed'] = True
        if os.environ.get('MOVE_EFFECTS_DIRS') and o.get('dirs') and o['dirs'][0] is not None:
            e['dirs'] = o['dirs']
        notes = []
        if o.get('desc'): notes.append(o['desc'])
        if o.get('hits'): notes.append('hits')
        if o.get('spd'): notes.append('moves %s a frame' % o['spd'])
        if o.get('follows'): notes.append('follows the player')
        if e.get('fixed'): notes.append('faces %s whichever way the player faces (its own disp_dir)' % ('left' if e.get('turned') else 'right'))
        elif e.get('turned'): notes.append('turned away from the player (its own disp_dir)')
        if o.get('layer_note'): notes.append(o['layer_note'])
        if o.get('pos') is None: notes.append('position not worked out')
        if o.get('assumed'):
            e['assumed'] = o['assumed']
            notes.append('placed assuming ' + o['assumed'])
        if base.get('arg_note'): notes.append(base['arg_note'])
        e.pop('arg_note', None)
        e['note'] = '; '.join(notes)
        if o.get('file') and o['file'] != os.path.basename(INDEX.get(base['effect'], ''))[:-2]: e['file'] = o['file']
        if o['parent'] is not None: e['part_of'] = roots.get(o['parent'])
        if o['delay']: e['delay'] = o['delay']
        if o.get('anim_delay'): e['anim_delay'] = o['anim_delay']
        if o.get('hit_anims'): e['hit_anims'] = o['hit_anims']
        if o.get('tl'): e['tl'] = o['tl']
        if o.get('unseen'): e['unseen'] = True
        if o.get('on_hit'): e['on_hit'] = True
        if o.get('anims_unknown'): e['anims_unknown'] = o['anims_unknown']
        if o.get('player_set'): e['player_set'] = o['player_set']
        classify(e, o)
        e['piece'] = k
        out.append(e)
    # the parts of a beam or chain that hits are the attack too, though only some set the hit
    hitting = {e['label'] for e in out if e['kind'] == 'projectile' and not e.get('on_hit')}
    for e in out:
        if e['kind'] == 'particle' and e['label'] in hitting and not e.get('afterimage') and not e.get('on_hit') \
                and re.search(r'beam|chain|part|piece|link|rope|whip|coil', e['label'] + ' ' + e['note'], re.I):
            e['kind'] = 'projectile'
    return out

# ================================================================ what each piece is

HEADERS = {}
def file_header(name):
    if not name: return ''
    if name not in HEADERS:
        f = os.path.join(SRC, name + '.c')
        HEADERS[name] = header(open(f, encoding='utf-8', errors='replace').read()) if os.path.exists(f) else ''
    return HEADERS[name]

# words in the code's comments -> what the piece is called, the first found
NOUNS = [
    (r'after-?images?|ghost images?|trailing images?|images? (before|trail)|frames ago|shadows? of (him|her)', 'after-image'),
    (r'hit ?spark|hit mark|spark of the hit', 'hit spark'),
    (r'shinkuu', 'beam'), (r'\bbeams?\b|\blasers?\b|optic blast|ray\b|rays\b', 'beam'),
    (r'fireballs?|hadou', 'fireball'), (r'missiles?', 'missile'), (r'rockets?', 'rocket'), (r'grenades?', 'grenade'),
    (r'bombs?', 'bomb'), (r'drones?', 'drone'), (r'servbots?|kobun', 'Servbot'), (r'demons?', 'demon'),
    (r'swords?|blades?', 'sword'), (r'\brocks?\b|boulders?|stones?', 'rock'), (r'gems?', 'gem'), (r'cards?', 'card'),
    (r'bullets?|\bshots?\b|pellets?', 'shot'), (r'web', 'web'), (r'\bballs?\b|orbs?|spheres?', 'ball'),
    (r'icicles?|\bice\b|frost|snow', 'ice'), (r'lightning|electric|thunder|spark', 'spark'),
    (r'flames?|\bfire\b|burn', 'flame'), (r'tornado|whirlwind|typhoon|wind', 'wind'), (r'waves?', 'wave'),
    (r'shields?|barrier', 'shield'), (r'aura|glow', 'aura'), (r'smoke|steam|mist', 'smoke'), (r'dust|dirt|sand', 'dust'),
    (r'flash', 'flash'), (r'trail', 'trail'), (r'splash|water|bubble', 'splash'), (r'petals?', 'petal'),
    (r'marks?\b', 'mark'), (r'\bstars?\b', 'star'), (r'shadow', 'shadow'), (r'burst|explo', 'burst'),
]
BODY = re.compile(r"\b(his|her|its) (own )?(arms?|legs?|fists?|hands?|body|armou?r|cape|hair|tail|wings?|limbs?|claws?|head|torso|feet|foot)\b|"
                  r"\bpart of (him|her)\b|\bher hair\b|\bhis body\b|draws? (him|her)\b", re.I)
AFTER = re.compile(NOUNS[0][0], re.I)
PROJ_NOUNS = {'beam', 'fireball', 'missile', 'rocket', 'grenade', 'bomb', 'drone', 'Servbot', 'demon', 'sword',
              'rock', 'gem', 'card', 'shot', 'web', 'ball', 'ice', 'wave', 'wind', 'flame'}

def move_title(name):
    n = re.sub(r'\s*\((hyper|assist|sp_\w+|\w+_set|beam_throw_set)\)', '', name or '').strip()
    n = re.sub(r'\s*\(.*?\)$', '', n) if n.startswith(('pl_', 'engine')) else n
    if re.match(r'pl_\w+ \(', name or ''): n = 'Shared'
    return n[:1].upper() + n[1:] if n else 'Effect'

def classify(e, o):
    """kind (projectile, particle or body), label, afterimage: from what the code does and its comments"""
    head = file_header(o.get('file') or os.path.basename(INDEX.get(e['effect'], ''))[:-2])
    head = re.sub(r"\(character [0-9a-f]+'s (shot|player effect|effect) [0-9a-f]+\)|\b(player )?effect [0-9a-f]{2}\b", '', head)
    desc = o.get('desc') or ''
    text = desc + ' ' + head
    groups = {a[0] for a in e['anims'] + e.get('hit_anims', [])}
    after = bool(AFTER.search(desc)) or bool(re.search(r'after-?images?', head, re.I) and not o.get('hit_ever') and not o.get('hits')
                                         and (not re.search(r'\b(bomb|beam|shot|missile|ball)', head, re.I) or o.get('follows')))
    hits = bool(o.get('hits') or o.get('hit_ever'))
    if after:
        e['afterimage'] = True
        kind = 'particle'
        if e['pos'] is None:
            e['pos'] = [0, 0]; e['assumed'] = 'at the player: an after-image takes the place he had a few frames before'
            e['note'] = re.sub(r'; position not worked out', '', e['note']) + '; placed at the player, as an after-image'
    elif groups and all(g < 20 for g in groups):
        kind = 'body'          # the player's own pictures (his groups 0 to 19): a copy or a part of him
    elif BODY.search(desc) and not hits:
        kind = 'body'
    elif hits:
        kind = 'projectile'
    else:
        kind = 'particle'
    e['kind'] = kind
    # its name: the move's, and what the comments call the piece
    def find(src, want):
        for rx, nm in NOUNS:
            if (want is None or (nm in PROJ_NOUNS) == want) and re.search(rx, src, re.I): return nm
    order = {'projectile': [(desc, True), (head, True), (desc, None), (head, None)],
             'particle': [(desc, False), (head, False), (desc, None)],
             'body': [(desc, None)]}[kind]
    noun = None
    for src, want in order:
        noun = find(src, want)
        if noun: break
    if e.get('on_hit') and kind == 'particle': noun = 'hit spark'
    if noun is None:
        noun = {'projectile': 'shot', 'body': 'part', 'particle': 'effect'}[kind]
    if after: noun = 'after-image'
    move = move_title(e.get('name'))
    if e.get('engine'):
        r = e.get('routine') or ''
        move = ('Entrance' if 'appear' in r else 'Damage' if r.startswith('dm_') or 'dmg' in r or 'caught' in r
                else 'Flight' if 'fly' in r else 'Always-on' if 'char_init' in r else 'Shared')
    lab = move if noun.lower() in move.lower() else f'{move} {noun}'
    e['label'] = lab[:60]

def squash(entries):
    """the same piece made again and again (a beam's parts, a trail) once, with a count"""
    out = []; seen = {}
    for e in entries:
        key = json.dumps({k: v for k, v in e.items() if k not in ('pos', 'delay', 'piece', 'part_of', 'count', 'anim_delay')}, sort_keys=True)
        if key in seen:
            o = seen[key]; o['count'] = o.get('count', 1) + 1
            if o['pos'] != e['pos'] and 'each at its own place' not in o['note']:
                o.setdefault('places', [o['pos']])      # pos stays the first piece's
                o['note'] = re.sub(r'; position not worked out', '', o['note']) + '; each at its own place'
            if 'places' in o and e['pos'] not in o['places'] and len(o['places']) < 16: o['places'].append(e['pos'])
            continue
        seen[key] = e; out.append(e)
    for e in out:
        e.pop('piece', None)
        if e.get('places') and e['pos'] is None:
            e['pos'] = next((p for p in e['places'] if p is not None), None)
    return out

SIGNAL = re.compile(r'ready|_end|end_flag|_near|reach|hold_st|away|warp|double|noki|fire_flag|shot_flag')

def signals_end(setter, signals, waiting=None):
    """whether the setter's effect sets one of the fields its move waits for (waiting: the text of
    the move's own states, when only a signal it tests counts)"""
    f = INDEX.get(setter)
    if not f or not signals: return False
    text = open(f, encoding='utf-8', errors='replace').read()
    return any(re.search(r'->%s\s*(=(?!=)|\+\+|\|=)' % re.escape(x), text)
               and (waiting is None or re.search(r'if\s*\(\s*!?\s*lw->%s\s*\)' % re.escape(x), waiting))
               for x in signals)

def fn_text(cid, names):
    """the source of the character's functions of these names"""
    t = CHAR_TEXT.get(cid, '')
    out = []
    for n in names:
        m = re.search(r'\n(?:static\s+)?\w+\s+%s\s*\([^)]*\)\s*\{' % re.escape(n), t)
        if m:
            e = t.find('\n}', m.end())
            out.append(t[m.start():e if e > 0 else len(t)])
    return '\n'.join(out)

def repeats_on_mark(cid, fn, setter, event):
    """whether a call made when the animation reaches a mark (cg_type, cg_prm) is made at each
    such mark: the branch that makes it neither moves the state on nor sets an animation, so the
    state, still running, makes it again at the next mark (Storm's Lightning Storm: a ring of
    sparks at each mark of 21/4 while timer0 runs)"""
    if not fn or not event or not re.search(r'cg_(type|prm)', event): return False
    t = fn_text(cid, [fn])
    m = re.search(r'\b%s\s*\(' % re.escape(setter), t)
    if not m: return False
    dep, i = 0, m.start()
    while i > 0:
        i -= 1
        if t[i] == '}': dep += 1
        elif t[i] == '{':
            if not dep: break
            dep -= 1
    head = t[max(0, t.rfind('\n', 0, i)):i]
    if not re.search(r'cg_(type|prm)', head): return False      # the block is not the mark's own test
    dep, j = 1, i + 1
    while j < len(t) and dep:
        dep += {'{': 1, '}': -1}.get(t[j], 0); j += 1
    block = t[i:j]
    # a guard the test reads and the block sets (if( cg_type && !lw->done ){ lw->done = 1; ... })
    for f in set(re.findall(r'->\s*(\w+(?:\[[^\]]*\])?)', head)) - {'cg_type', 'cg_prm'}:
        if re.search(r'->\s*%s\s*([-+*|&]?=(?!=)|\+\+|--)|(\+\+|--)\s*\w+->\s*%s' % (re.escape(f), re.escape(f)), block): return False
    return not re.search(r'routine_\d\s*(\+\+|--|[-+]?=(?!=))|(\+\+|--)\s*\w+->routine_\d|pl_char_set|_end\s*\(', block)

def repeats_on_timer(cid, fn, setter):
    """frames between the calls when the call is made each time a timer of the player's runs out
    and the same block starts it again (Magneto's Magnetic Tempest: if( !-- pl_w->timer0 ){
    pl_w->timer0 = 2 ; ... shl2c_01_set ... }): that many, else None"""
    if not fn: return None
    t = fn_text(cid, [fn])
    m = re.search(r'\b%s\s*\(' % re.escape(setter), t)
    if not m: return None
    i = m.start()
    for _ in range(3):              # the block the call is in, or one around it
        dep = 0
        while i > 0:
            i -= 1
            if t[i] == '}': dep += 1
            elif t[i] == '{':
                if not dep: break
                dep -= 1
        if i <= 0: return None
        head = t[max(0, t.rfind('\n', 0, i)):i]
        h = re.search(r'!\s*--\s*\w+->(\w+)\s*\)', head)
        if h:
            dep, j = 1, i + 1
            while j < len(t) and dep:
                dep += {'{': 1, '}': -1}.get(t[j], 0); j += 1
            block = t[i:j]
            n = re.search(r'->%s\s*=\s*(\d+)\s*;' % re.escape(h.group(1)), block)
            if not n or int(n.group(1)) < 1: return None
            if re.search(r'routine_\d\s*(\+\+|--|[-+]?=(?!=))|(\+\+|--)\s*\w+->routine_\d|_end\s*\(', block): return None
            return int(n.group(1))
    return None

def repeats_each_frame(F, fn, setter):
    """whether the call is a statement of its state's routine itself, not under a test, in a
    routine that does not leave the state outright: the state makes it each frame it runs
    (Storm's Hail Storm: hail_hold calls shl2a_03_set every frame, two stones a time)"""
    body = F.get(fn, (None, ('error',)))[1] if fn else ('error',)
    if body[0] != 'block': return False
    found = False
    for st in body[1]:
        if st[0] != 'expr': continue
        x = st[1]
        if x[0] == 'call' and x[1][0] == 'id':
            n = x[1][1]
            if n == setter: found = True
            if n in ('pl_char_set', 'pl_char_set2') or re.search(r'_end$|_ret$|^sp_ret', n): return False
        t = A.text(x)
        if re.search(r'routine_\d\s*(\+\+|--|[-+]?=(?!=))|(\+\+|--)\s*\w+->routine_\d', t): return False
    return found

SEEDS = 6       # runs with the random numbers drawn, for an effect made again and again

def seeded_tls(entries, rerun):
    """each piece's courses in runs with the random numbers drawn (Tempest's rocks, made every
    2 frames, each somewhere else): e['tls'], one per run that differs from the first"""
    runs = [rerun(k) for k in range(1, SEEDS + 1)]
    for e in entries:
        k = e.get('piece')
        if k is None or not e.get('tl'): continue
        seen = {json.dumps(e['tl'], sort_keys=True)}; tls = []
        for eff in runs:
            o = eff[k] if eff and k < len(eff) else None
            tl = o.get('tl') if o else None
            if tl is None: continue
            j = json.dumps(tl, sort_keys=True)
            if j not in seen: seen.add(j); tls.append(tl)
        if tls: e['tls'] = tls
    return entries

def effect_signals(cid, own):
    """the fields of the character's local work that only its effects set (to say they are ready,
    near, ended ...) and that its states wait for: a run of the moves takes them as set"""
    h = '%02x' % cid
    def writes(text):
        names = set(re.findall(r'PL%s_LOCAL_W\s*\*\s*(\w+)' % h, text, re.I)) | {'lw'}
        out = set()
        for n in names:
            for m in re.finditer(r'\b%s->(\w+)\s*([+\-|&^]?=(?!=)|\+\+|--)\s*([^;]*)' % n, text):
                if m.group(2) == '=' and re.match(r'([\w>-]+\s*=\s*)*0$', m.group(3).strip()): continue
                out.add(m.group(1))
        return out
    ef = ''.join(open(f, encoding='utf-8', errors='replace').read()
                 for f in sorted(set(INDEX.values())) if re.match(r'(pls|shl)%s_' % h, os.path.basename(f)))
    e = writes(ef) - writes(own)
    return {f for f in e if SIGNAL.search(f) and re.search(r'if\s*\(\s*!?\s*lw->%s\s*\)' % f, own)}

# spawns the runs cannot reach, read from the code by hand: an effect that makes another one only
# on something the runs do not give it (a button held while it lives). after: the effect whose
# works make it; at: what makes it; args: the setter's own arguments after the work
HAND = {
    5: [dict(after='shl05_00_set', setter='shl05_01_set', args=[0],
             event='an option, while it circles, fires when a punch button is held (lw->shot_timer: every 22 frames)',
             why="fired from an option at its first place around Strider (shl05_00_circle), a punch button held")],
}

def hand_spawns(cid, entries):
    out = []
    for h in HAND.get(cid, []):
        for e in [x for x in entries if x['effect'] == h['after'] and x.get('pos') is not None and 'part_of' not in x]:
            anim = tuple(e['at']['anim']) if e['at'].get('anim') else (None, None)
            eff = run_effect(h['setter'], [M.Ref('pl')] + h['args'], 0, False, anim, {})
            base = {'move': e['move'], 'name': e['name'], 'player': e['player'],
                    'at': {'anim': e['at']['anim'], 'frame': None, 'event': h['event']},
                    'effect': h['setter'], 'call': '%s(ew, %s)' % (h['setter'], ', '.join(map(str, h['args']))),
                    'routine': h['after'], 'hand': True}
            for x in squash(entries_for(eff, base)):
                for k, pl in enumerate([e['pos']] + [p for p in e.get('places', [])[1:] if p]):
                    y = dict(x)
                    if y.get('pos') is not None: y['pos'] = [rnd(y['pos'][0] + pl[0]), rnd(y['pos'][1] + pl[1])]
                    y['assumed'] = '; '.join(filter(None, [h['why'], x.get('assumed')]))
                    y['note'] = y['note'] + '; placed assuming ' + h['why']
                    out.append(y)
    return out

def char_entries(cid):
    CUR['cid'] = cid
    h = '%02x' % cid
    funcs, glob_, d, names, _ = M.load(cid)
    f = os.path.join(SRC, f's_pl{h}.c')
    CHAR_TEXT[cid] = open(f, encoding='utf-8', errors='replace').read()
    code = Code([f], d)
    code.signals = effect_signals(cid, CHAR_TEXT[cid])
    F = code.F
    sites = sites_of(F)
    posts = posts_of(F)
    refs = refs_of(F)
    roots = roots_of(cid, F, d, names)
    hit = set(); groups = {}; order = []
    for r in roots:
        reach_r = set().union(*[reach(refs, fn) for fn in r['fns']])
        mine = [s for s, v in sites.items() if v[0] in reach_r]
        if not mine: continue
        res, dims = explore(code, r, want_cg=True)
        plain = {sp['site'] for sc, S in res if not sc.get('cg') for sp in S.spawns}
        for sc, S in res:
            for sp in S.spawns:
                if sc.get('cg') and sp['site'] in plain: continue
                hit.add(sp['site'])
                k = sp['step']
                if (sp['anim'][0] is None or sp['anim'][1] is None) and k < len(S.steps) and k < len(S.step_ticks) \
                        and S.step_ticks[k] == sp['tick'] and S.steps[k][0] is not None and S.steps[k][1] is not None:
                    sp['anim'] = tuple(S.steps[k][:2])      # the state sets the animation just after the call
                    sp['anim_tick'] = sp['tick']
                skip = sp['tick'] - sp['anim_tick'] if isinstance(sp.get('tick'), int) and isinstance(sp.get('anim_tick'), int) else 0
                # the animations the move goes on to after the call, which effects that watch
                # his animation (Ryu's whirlwinds: only while 22/1 plays) see change
                # (the steps from the call's own on: a state that sets one just after the call)
                t0 = sp.get('tick')
                plan = tuple((t - t0, st[0], st[1]) for st, t in zip(S.steps[k:], S.step_ticks[k:])
                             if isinstance(t0, int) and isinstance(t, int) and t >= t0
                             and st[0] is not None and st[1] is not None)[:16]
                before = S.steps[k - 2][:2] if k >= 2 and k - 1 < len(S.steps) and tuple(S.steps[k - 1][:2]) == tuple(sp['anim']) \
                    else (S.steps[k - 1][:2] if k >= 1 else None)
                plan = stretch_plan(cid, plan, sp['anim'], before, skip)
                if signals_end(sp['setter'], code.signals, fn_text(cid, reach_r)):
                    # the move waits for this effect to say it is done (Zangief's breath sets
                    # lw->breath_end), which the move's run took as said at once: the player
                    # keeps his animation for as long as the effect lasts
                    plan = ()
                act = DEF_NUM.get(move_state(r, 'pl%02x_' % cid))
                post = posts.get(sp['site'])
                post = (post[0], post[1], sp.get('locals', {})) if post else None
                run_args = ((sp['setter'], sp['args'], sc['level'], sc['air'], sp['anim'], sp['snap'], max(0, skip)), dict(plan=plan, act=act, post=post))
                eff = run_effect(*run_args[0], **run_args[1])
                waits = waits_on(eff, code.signals, fn_text(cid, reach_r))
                # runs that differ only in timing (how long the player holds an animation in
                # one scenario or another) are one effect: the first run's timeline is kept
                sig = json.dumps([{k: v for k, v in w.items() if k != 'tl'} if isinstance(w, dict) else w
                                  for w in (eff or [])], sort_keys=True, default=str)
                frame, event = at_of(sp)
                key = (r['move'], r['name'], sp['site'], sp['setter'], sig)
                if key not in groups:
                    groups[key] = dict(r=r, sp=sp, eff=eff, players=[], scs=[], dims=dims, frame=frame, event=event, args=[], waits=waits, run_args=run_args)
                    order.append(key)
                gk = groups[key]
                if sp['anim'] not in gk['players']: gk['players'].append(sp['anim'])
                gk['scs'].append(sc)
                if gk['frame'] != frame: gk['frame'] = None
    out = []
    for key in order:
        g = groups[key]; r = g['r']; sp = g['sp']
        players = [list(a) for a in g['players'] if a[0] is not None and a[1] is not None]
        base = {'move': r['move'], 'name': r['name'], 'player': players,
                'at': {'anim': players[0] if players else None, 'frame': g['frame'], 'event': g['event']},
                'effect': sp['setter'], 'call': sp['call'], 'routine': sp['fn'][-1] if sp['fn'] else None}
        # the move waits for this effect to say it is done: the player holds his animation
        # for as long as it lasts (Chun-Li's Kikoushou, Zangief's breath)
        if g.get('waits'): base['waits'] = g['waits']
        if repeats_on_mark(cid, base['routine'], sp['setter'], g['event']): base['repeat'] = True
        every = repeats_on_timer(cid, base['routine'], sp['setter']) or (1 if repeats_each_frame(code.F, base['routine'], sp['setter']) else None)
        if every: base['every'] = every
        w = when_label(g['scs'], g['dims'], r)
        if w: base['when'] = w
        if any(sc.get('cg') for sc in g['scs']):
            base['cg'] = sorted({max(sc['cg'], 0) for sc in g['scs'] if sc.get('cg')})
        if re.search(r'cg_\w+', ', '.join(A.text(a) for a in sp['node'][2][1:])):
            base['arg_note'] = "an argument comes from the animation's mark (cg_type/cg_prm), so the piece the animation picks"
        es = entries_for(g['eff'], base)
        if every and g['eff']:
            a = g['run_args']
            es = seeded_tls(es, lambda k, a=a: run_effect(*a[0], **dict(a[1], seed=k)))
        out.extend(squash(es))
    out.extend(hand_spawns(cid, out))
    # calls no run reached: from the code alone
    owner = {}
    for r in roots:
        for fn in set().union(*[reach(refs, x) for x in r['fns']]):
            owner.setdefault(fn, r)
    for sid, (fn, setter, node, conds) in sites.items():
        if sid in hit: continue
        r = owner.get(fn)
        S = MoveSim(code, {'level': 0}); S.mem[('pl', 'disp_dir')] = 1; S.mem[('pl', 'pl_dir')] = 1
        args = []
        for a in node[2]:
            try: args.append(S.ev(a, {'pl_w': M.Ref('pl')}))
            except Exception: args.append(None)
        if args: args[0] = M.Ref('pl')
        anims = static_anims(F, d, fn)
        post = posts.get(sid)
        post = (post[0], post[1], {'pl_w': M.Ref('pl')}) if post else None
        act = DEF_NUM.get(move_state(r, 'pl%02x_' % cid)) if r else None
        eff = run_effect(setter, args, 0, False, anims[0] if anims else (None, None), {}, post=post, act=act)
        ev = '; '.join(t if tk else f'!( {t} )' for t, tk in conds)[:160] or f'the routine {fn} runs'
        callers = [n for n, s in refs.items() if fn in s]
        base = {'move': r['move'] if r else fn, 'name': r['name'] if r else (callers[0] if callers else fn),
                'player': [list(a) for a in anims], 'at': {'anim': list(anims[0]) if anims else None, 'frame': None, 'event': ev},
                'effect': setter, 'call': A.text(node), 'routine': fn, 'static': True}
        wt = waits_on(eff, code.signals, fn_text(cid, set().union(*[reach(refs, x) for x in r['fns']]) if r else {fn}))
        if wt: base['waits'] = wt
        if repeats_on_mark(cid, fn, setter, ev): base['repeat'] = True
        every = repeats_on_timer(cid, fn, setter) or (1 if repeats_each_frame(code.F, fn, setter) else None)
        if every: base['every'] = every
        es = entries_for(eff, base)
        if every and eff:
            ra = (setter, args, 0, False, anims[0] if anims else (None, None), {})
            es = seeded_tls(es, lambda k, ra=ra: run_effect(*ra, post=post, act=act, seed=k))
        out.extend(squash(es))
    return out

def engine_entries():
    """effects the shared code starts for one character: {cid: [entries]}"""
    out = {}
    pl_ids = {n: int(v[1]) for n, v in DEFS.items() if n.startswith('PL_') and v[0] == 'num'}
    for f in sorted(glob.glob(os.path.join(SRC, '*.c'))):
        b = os.path.basename(f)
        if re.match(r'(s_pl|pls|shl)[0-9a-f]{2}', b): continue
        text = open(f, encoding='utf-8', errors='replace').read()
        if not re.search(r'\b(pls|shl)[0-9a-f]{2}_[0-9a-f]{2}\w*\s*\(', text): continue
        code = Code([f], dict(DEFS))
        for sid, (fn, setter, node, conds) in sites_of(code.F).items():
            cid = None
            for t, tk in reversed(conds):
                m = re.search(r'pl_type\s*==\s*(PL_\w+)|==\s*(PL_\w+)', t)
                if m and tk and (m.group(1) or m.group(2)) in pl_ids: cid = pl_ids[m.group(1) or m.group(2)]; break
            if cid is None: cid = int(SETTER.match(setter).group(2), 16)
            args = [M.Ref('pl')] + [None] * (len(node[2]) - 1)
            S = MoveSim(code, {'level': 0})
            for k, a in enumerate(node[2][1:], 1):
                try:
                    v = S.ev(a, {})
                    args[k] = v if isnum(v) else None
                except Exception: pass
            eff = run_effect(setter, args, 0, False, (None, None), {})
            ev = '; '.join(t if tk else f'!( {t} )' for t, tk in conds)[:160] or None
            base = {'move': f'engine:{fn}', 'name': f'{fn} ({b}), the shared code', 'player': [],
                    'at': {'anim': None, 'frame': None, 'event': ev}, 'effect': setter, 'call': A.text(node),
                    'routine': fn, 'engine': True, '_eargs': [plain(a) if isnum(a) else None for a in args[1:]]}
            out.setdefault(cid, []).extend(squash(entries_for(eff, base)))
    return out

# ================================================================ what nothing explains

def sprite_data(cid):
    p = os.path.join(ROOT, 'docs', 'sprites', 'PL%02X.js' % cid)
    if not os.path.exists(p): p = os.path.join(ROOT, 'docs', 'sprites', 'PL%02x.js' % cid)
    if not os.path.exists(p): return None
    t = open(p, encoding='utf-8').read()
    return json.loads(t[t.index('=', t.index(']')) + 1:].strip().rstrip(';'))

def unexplained(cid, entries, audit):
    data = sprite_data(cid)
    if not data: return None
    groups = data['groups']; anims = data['anims']
    used = set()
    for e in entries:
        for a in e.get('anims', []) + e.get('player', []) + e.get('hit_anims', []) + e.get('player_set', []):
            used.add(tuple(a))
    for g, i in audit: used.add((g, i))
    off = lambda g, i: groups[g][i] if 0 <= g < len(groups) and 0 <= i < len(groups[g]) else 0
    offs = {off(g, i) for g, i in used} - {0}
    todo = list(offs)
    while todo:          # an animation that runs on into another
        a = anims.get(str(todo.pop()))
        if a and len(a) > 1 and a[1] and a[1] not in offs:
            offs.add(a[1]); todo.append(a[1])
    out = []
    for g in [23, 25] + list(range(27, len(groups))):
        if g >= len(groups): continue
        for i, o in enumerate(groups[g]):
            if o and (g, i) not in used and o not in offs: out.append([g, i])
    return out

def audit_sets(cid, index, engine_starts):
    """every animation anim_audit's reading finds set by the character or its effects, as numbers"""
    h = '%02x' % cid
    d = char_defines(h)
    files = A.char_files(SRC, cid, index, engine_starts.get(cid, ()))
    U = A.Unit(files, d)
    out = set()
    for whose, gv, iv, where, itext, gtext in U.sets():
        if whose in ('self', 'effect') and gv and iv:
            for g in gv:
                for i in iv:
                    if 0 <= g < 32 and 0 <= i < 256: out.add((g, i))
    return out

# ================================================================ output

HEAD = '''/* The effect animations each character's moves play with their own. GENERATED by
   tools/move_effects.py from the NAOMI decompilation of Marvel vs. Capcom 2
   (github.com/gibletto/mvc2-naomi-dc): each move's routines run frame by frame, recording
   every effect setter they call (src/plsXX_YY.c, src/shlXX_YY.c), and each setter run with
   the player at (0, 0) facing right.

   MVC2_EFFECTS[character id] = [ {
     move, name     the move's routine (plXX_sp_... from plXX_def.h, plXX_catch_NN, plXX_upper ...)
                    and its name; engine:fn for an effect the shared code starts
     player         the player's animations [group, no] when the effect is made
     at             {anim, frame, event}: frame counts from the start of that animation when the
                    code makes the effect on a frame it counts itself (a state's start is 0);
                    null when the animation decides (event: the C condition, cg_type the
                    animation's own mark), or when the animation ends (pl_char_move < 0)
     effect, call   the setter and the call's C; routine, the player's routine that makes the call
     anims          the piece's animations [group, no] in the order it sets them; hit_anims the
                    ones it plays only when it hits (on_hit: a piece only a hit makes);
                    anims_unknown those not worked out, as the C has them; player_set the
                    player's own animations the effect sets
     pos            where the piece is when its first animation is set, from the player's
                    position, facing right (x forward, y up), in game units: DOT_X(n) = n * 5/3
                    and DOT_Y(n) = n * 15/7 turn the sprites' dots into them. null: not known
     assumed        when pos rests on what the run cannot know, what it took: the opponent 180
                    units ahead on the ground, the player at the screen's centre, random numbers
                    in the middle of their range, or a value taken as 0
     afterimage     true: a copy that takes the place the player (or a piece) had frames before
     spd            its speed a frame [x, y], when it moves by itself; follows: true when it is
                    placed from the player (or the piece it rides on) again every frame
     pal            palette lines added to the player's first one (col_no - the player's col_no;
                    a character's colour button picks its block of 8 lines); pal_expr the C when
                    not a constant, or the palette calls (ef_color_set ...) that change its lines
     layer          front or back of the players (draw priority 0 and 8-11 nearer, 7 and 12-15
                    further); null at the player's own priority or not known (see note);
                    layer_all: true when the priority is its own, nearer or further than every
                    player's, so it is in front of or behind the other fighters too
     turned         true: the code sets the piece's own facing (disp_dir) and it faces away from
                    the player when he faces right (the slash behind Fatal Claw, shl07_02.c)
     fixed          true: the code fixes the piece's facing whatever the player's (disp_dir a
                    constant: Fatal Claw's slashes, Omega Red's coil); it faces as turned says
                    for him facing right, and so the other way round relative to him facing left
     part_of, delay a piece another piece makes: that piece's index among the same call's, and
                    the frames after the call it appears; anim_delay: frames before its first
                    animation; count: pieces made alike, places: where each is when they differ (pos the first)
     when           the cases the code makes it in (strength: L/H for a special, L/M/H for a
                    normal; ground or air, hit); cg: the
                    animation marks (cg_type values) tried to reach a call the plain runs miss
     file           a piece whose routines are in another effect file than the setter's
     static         true: no run reached the call; read from the code alone
     note           what the code's comments call the piece, and what it does
     kind           'projectile' (it attacks, or is part of a beam or chain that does),
                    'particle' (shown only: sparks, dust, flashes, auras, after-images) or
                    'body' (the player's own pictures, or a part of him)
     label          a short name: the move's and what the piece is ("Hadouken fireball")
     hand           true: a spawn no run reaches, added from the code by hand (see HAND)
   } ]
   MVC2_EFFECTS_UNEXPLAINED[character id] = [[group, no], ...]   animations in groups 23, 25 and
     27 on that no move, effect or other code the tools read plays (nor runs on into)
   MVC2_EFFECTS_UNCALLED = [effect files no code calls]
*/
'''

_W = {}
def _worker_init(path):
    setup(path)
    index = {}
    for f in sorted(glob.glob(os.path.join(SRC, '*.c'))):
        if re.match(r'(pls|shl)', os.path.basename(f)):
            for m in M.FUNC.finditer(M.strip_comments(open(f, encoding='utf-8', errors='replace').read())):
                index.setdefault(m.group(1), f)
    _W['index'] = index
    _W['engine_starts'] = A.started_by_engine(SRC, DEFS)

def anim_len(A, g, i, cap=FRAMES):
    """the frames an animation plays before it first runs past its last frame (or cap)"""
    st = AnimState(A)
    if not st.set(g, i): return 0
    for n in range(1, cap + 1):
        if st.move() < 0: return n
    return cap

def overlays(cid, eng):
    """the effects the shared code starts with the character for the whole round (pl_char_init:
    Magneto's cape, Ken's flames, the copies that show what a frame's cg_rival asks for...), run
    against each of his animations from its start: [{effect, piece, label, layer, pal, anims:
    {'g/i': timeline}}] for the pieces something is shown in"""
    import time
    CUR['cid'] = cid
    A = char_anims(cid)
    if A is None: return []
    out = {}; done = set(); t_end = time.time() + OVERLAY_SECONDS
    rival = lambda p: any(b[16] or b[17] for _, b in A.anims[p][0])
    for e in eng:
        if '_eargs' not in e: continue
        # only what pl_char_init starts lasts the round: an entrance's (pl_appear_move: Strider's
        # marks) or a flight's effects are not with him in his other animations
        if e.get('move') != 'engine:pl_char_init': continue
        k0 = (e['effect'], json.dumps(e['_eargs']))
        if k0 in done: continue
        done.add(k0)
        # what of the player's frames the effect reads: none, and it does the same whatever he
        # plays (not an overlay); only cg_rival, and only the animations that have one matter
        CUR['mfields'] = set()
        try: run_effect(e['effect'], [M.Ref('pl')] + list(e['_eargs']), 0, False, (0, 0), {}, 0, 40, quick=True)
        except Exception: pass
        read = set(CUR['mfields'])
        if not read: continue
        only_rival = read <= {'cg_rival'}
        for g, lst in enumerate(A.groups):
            for i, p in enumerate(lst or []):
                if not p or p not in A.anims: continue
                if only_rival and not rival(p): continue
                if time.time() > t_end: break
                n = anim_len(A, g, i)
                if not n: continue
                try:
                    res = run_effect(e['effect'], [M.Ref('pl')] + list(e['_eargs']), 0, False, (g, i), {}, 0, n, quick=True)
                except Exception:
                    res = None
                for k, o in enumerate(res or []):
                    if not o or not o.get('tl'): continue
                    key = (e['effect'], k0[1], k)
                    if key not in out:
                        lay = o.get('layer')
                        pr, sb = o.get('prio_raw') or (None, 0)
                        if lay is None and pr == PL_PRIO:        # kept at the player's priority
                            lay = layer_of(pr, pr + 2, sb)[0]
                        out[key] = {'effect': e['effect'], 'piece': k, 'label': e.get('label'), 'layer': lay,
                                    'pal': o.get('pal'), 'anims': {}}
                    out[key]['anims']['%d/%d' % (g, i)] = o['tl']
                    out[key].setdefault('_n', {})['%d/%d' % (g, i)] = n
    res = []
    for o in out.values():
        ns = o.pop('_n', {})
        # the same in every animation (each cut at its own length): it does not follow what he
        # plays, it is made once (Mega Man's helper teleports in when the round starts), and
        # starting it over with each animation would show that in every move
        if len(o['anims']) >= 3:
            big = max(o['anims'], key=lambda k: ns.get(k, 0))
            if all(cut_tl(t, ns.get(k, 0)) == cut_tl(o['anims'][big], ns.get(k, 0)) for k, t in o['anims'].items()):
                continue
        res.append(o)
    return res

def cut_tl(tl, n):
    """a timeline's first n frames"""
    out = {'e': [x for x in tl.get('e', []) if x[0] < n],
           'v': [[a, min(b, n)] for a, b in tl.get('v', []) if a < n],
           'p': [x for x in tl.get('p', []) if x[0] < n]}
    if out['p']: out['p'][-1] = out['p'][-1][:3]     # where the run stops, its speed is not kept
    for k in ('z', 's'):
        if tl.get(k): out[k] = [x for x in tl[k] if x[0] < n]
    return json.dumps(out, sort_keys=True)

def one_char(cid, eng):
    """a character's entries (the engine's first), its unexplained animations and a line to print"""
    try:
        mine = char_entries(cid)
        msg = ''
    except Exception as x:
        mine = []; msg = f' (failed: {x!r})'
    es = eng + mine
    try:
        aud = audit_sets(cid, _W['index'], _W['engine_starts'])
    except Exception:
        aud = set()
    u = unexplained(cid, es, aud)
    try:
        ov = overlays(cid, eng)
    except Exception as x:
        ov = []; msg += f' (overlays failed: {x!r})'
    for e in es: e.pop('_eargs', None)
    line = (f'{cid:2d} {len(es):4d} entries, {sum(1 for e in es if e.get("static")):3d} from the code alone, '
            f'{len(u) if u is not None else "-"} unexplained, {sum(len(o["anims"]) for o in ov)} overlay runs' + msg)
    return cid, es, u, line, ov

def main():
    if len(sys.argv) < 2 or not os.path.isdir(os.path.join(sys.argv[1], 'src')):
        sys.exit(__doc__)
    path = sys.argv[1]
    _worker_init(path)
    dest = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'docs', 'move_effects.js')
    only = os.environ.get('MOVE_EFFECTS_ONLY')
    cids = [int(x) for x in only.split(',')] if only else list(range(59))
    eng = engine_entries()
    out = {}; unexp = {}; called = set()
    jobs = int(os.environ.get('MOVE_EFFECTS_JOBS', min(os.cpu_count() or 1, 12)))
    if jobs > 1 and len(cids) > 1:
        # the characters are independent: a process each, in turn
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(jobs, initializer=_worker_init, initargs=(path,)) as ex:
            futs = [ex.submit(one_char, cid, eng.get(cid, [])) for cid in cids]
            results = {}
            for fu in futs:
                cid, es, u, line, ov = fu.result(); results[cid] = (es, u, ov); print(line, flush=True)
    else:
        results = {}
        for cid in cids:
            c, es, u, line, ov = one_char(cid, eng.get(cid, [])); results[cid] = (es, u, ov); print(line, flush=True)
    ovl = {}
    for cid in cids:
        es, u, ov = results[cid]
        if ov: ovl[str(cid)] = ov
        for e in es:
            called.add(os.path.basename(INDEX.get(e['effect'], ''))[:-2])
            if e.get('file'): called.add(e['file'])
        out[str(cid)] = es
        if u is not None: unexp[str(cid)] = u
    files = sorted({os.path.basename(f)[:-2] for f in INDEX.values()})
    uncalled = [f for f in files if f not in called]
    with open(dest, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(HEAD)
        fh.write('window.MVC2_EFFECTS=' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n')
        fh.write('window.MVC2_OVERLAYS=' + json.dumps(ovl, ensure_ascii=False, separators=(',', ':')) + ';\n')
        fh.write('window.MVC2_EFFECTS_UNEXPLAINED=' + json.dumps(unexp, separators=(',', ':')) + ';\n')
        fh.write('window.MVC2_EFFECTS_UNCALLED=' + json.dumps(uncalled) + ';\n')
    n = sum(len(v) for v in out.values())
    print(f'{n} entries for {len(out)} characters, {len(uncalled)} effect files not called -> {os.path.relpath(dest, ROOT) if dest.startswith(ROOT) else os.path.basename(dest)}')

if __name__ == '__main__':
    main()
