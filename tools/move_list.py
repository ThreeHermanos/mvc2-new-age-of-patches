"""Each character's arcade move list, with the animations the game plays for each move, for
the move viewer's "Move list" view (docs/moves.html).

  python tools/move_list.py PATH [OUT]

PATH is a checkout of the NAOMI decompilation of Marvel vs. Capcom 2
(git clone https://github.com/gibletto/mvc2-naomi-dc), whose character code (src/s_plXX.c)
matches the Dreamcast game's. Writes docs/move_list.js (or OUT). Needs node, to read the
viewer's data files.

Where each part comes from:
  - special moves and hyper combos: the command tables in s_plXX.c (static Uint16 com_x[] =
    { time, kind, special, 0, stick..., buttons }) and the routine that checks each one
    (com_nml_ck, com_tame_ck charge, com_rot_ck turns, com_seq_ck sequence, com_hold_ck,
    com_renda_ck mashing), which sets pl_sp_type and checks the gauge (level 3 when it
    wants three bars); names from include/plXX_def.h
  - what a special plays: the special's routines run by move_sequences.Sim for each strength
    (atck_level 0, light buttons; 1, heavy), ground and air, hit and miss; the sequence in
    docs/move_sequences.js (and the hand-read ones) when there is one
  - normals and command normals: window.MVC2_NORMALS (docs/move_sequences.js); the medium
    strength is the light button pressed again in a chain (the chain tables lp_tbl...)
  - throws: the character's catch_ck routines (stick forward or back, heavy button, close)
  - launcher: pl_cmd_atck_ck (down-forward and the button in chrdef.c cmd_atck_sw_tbl)
  - team moves: sp_assist, sp_gattai (team hyper), sp_zero (variable counter), each by
    assist type (pl_personal 0-2: alpha, beta, gamma); tag (pl_change_ck, both lights or
    both heavies), snapback (pl_snapback_ck), taunt (pl_chouhatsu_ck: start)
  - movement: the shared engine (pl_act.c, pl_fly.c), checked against the character's
    animation table (docs/sprites/PLxx.js, read locally only to see which exist)
  - English names and the usual notation, where the code's differ, from public move lists
    (see WIKI below and SOURCES); those moves are marked source "code+wiki".

Output: window.MVC2_MOVE_LIST = { "<id>": [ {section, name, input, air, level, routine, sp,
anims: [[group, no], ...], seq: [section key, index] or null, variants: [{label, anims}] or
null, source, note} ] }. Variant labels: L and H are the light and heavy buttons (atck_level
0 and 1; level 2, which only the computer and assists use, is left out); then ground or air,
then hit, miss or blocked, where the move differs. anims are the steps in the order the game
plays them, the buttons not pressed: an assist or team move starts with the partner's jump
in (1/1) and an assist ends with its exit (24/4); a step the step before already goes on to
(the animation data's next) is left out.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import move_sequences as MS

# key.h
UP, DOWN, FWD, BACK = 0x2000, 0x1000, 0x0800, 0x0400
LP, HP, A1, LK, HK, A2 = 0x0200, 0x0100, 0x0080, 0x0040, 0x0020, 0x0010
START = 0x8000
# com.h
COM_NO_SW, COM_HYPER, COM_GROUND, COM_AIR, COM_ALL_SW = 0x0080, 0x0100, 0x1000, 0x2000, 0x8000

ASSIST_TYPES = ['α', 'β', 'γ']

SOURCES = [
    'https://www.cheathappens.com/text/mvc2faq.zip.txt  (a Dreamcast move list FAQ: every character\'s move names, inputs and assist types)',
]
# the characters whose whole list of specials, hyper combos, launcher and assists was compared
# move by move with that list (where they differ the note says so; the code's input is kept)
CHECKED = {0, 23, 36, 42, 44, 52}

# ---------------------------------------------------------------- notation

def stick(v):
    v &= 0x3c00
    u, d, f, b = v & UP, v & DOWN, v & FWD, v & BACK
    if u and f: return '↗'
    if u and b: return '↖'
    if d and f: return '↘'
    if d and b: return '↙'
    if u: return '↑'
    if d: return '↓'
    if f: return '→'
    if b: return '←'
    return ''

def buttons(v, all_sw=False):
    v &= 0x83f0
    names = []
    if v & START: names.append('Start')
    p = v & (LP | HP); k = v & (LK | HK); a = v & (A1 | A2)
    if p == LP | HP and k == LK | HK and not all_sw and not a:
        return 'P or K'
    out = []
    if p == LP | HP: out.append('2P' if all_sw else 'P')
    elif p: out.append('LP' if p == LP else 'HP')
    if k == LK | HK: out.append('2K' if all_sw else 'K')
    elif k: out.append('LK' if k == LK else 'HK')
    if a == A1 | A2: out.append('A1 + A2' if all_sw else 'A1 or A2')
    elif a: out.append('A1' if a == A1 else 'A2')
    joiner = ' + ' if all_sw else ' or '
    return ' + '.join(names + ([joiner.join(out)] if out else []))

def seq_step(v):
    s = stick(v); b = buttons(v, all_sw=True)
    return ' + '.join(x for x in (s, b) if x)

def command_input(kind, com):
    attr = com[1]; all_sw = (attr & COM_ALL_SW) == COM_ALL_SW
    if kind == 'nml':
        n = com[0]; lev = ''.join(stick(x) or ' ' for x in com[4:4 + n])
        lev = re.sub(r'(\S) (\S)', r'\1 \2', lev)
        if attr & COM_NO_SW: return lev
        return f'{lev} + {buttons(com[4 + n], all_sw)}'
    if kind == 'tame':
        return f'[{stick(com[4])}] {stick(com[5])} + {buttons(com[6])}'
    if kind == 'rot':
        turn = '360°' if com[0] <= 4 else '720°'
        return f'{turn} + {buttons(com[4], all_sw)}'
    if kind == 'seq':
        n = com[0]
        steps = [seq_step(x) for x in com[4:4 + n]]
        if len(com) > 4 + n: steps.append(seq_step(com[4 + n]))
        return ', '.join(steps)
    if kind == 'hold':
        return f'hold {buttons(com[4])}, release'
    if kind == 'renda':
        return f'{buttons(com[4])} repeatedly'
    return ''

# ---------------------------------------------------------------- the viewer's data, by node

NODE_DUMP = r'''
global.window={};
const path=require('path'), fs=require('fs'), d=process.argv[1];
require(path.join(d,'docs','move_sequences.js'));
const gen=JSON.parse(JSON.stringify(window.MVC2_SEQUENCES));
require(path.join(d,'docs','move_sequences_hand.js'));
require(path.join(d,'docs','anim_audit.js'));
require(path.join(d,'docs','move_names.js'));
require(path.join(d,'docs','sprites','index.js'));
const spr={}, ptrs={};
for(const [id] of window.MVC2_SPRITE_INDEX){
  const f=path.join(d,'docs','sprites','PL'+id.toString(16).toUpperCase().padStart(2,'0')+'.js');
  if(!fs.existsSync(f)) continue;
  require(f);
  const s=window.MVC2_SPRITES[id];
  if(s){ spr[id]=s.groups.map(g=>g?g.map(v=>v?1:0):[]);
    const nx={}; for(const [p,[fr,n]] of Object.entries(s.anims)) nx[p]=n;
    ptrs[id]={g:s.groups.map(g=>g||[]),nx}; }
  delete window.MVC2_SPRITES[id];
}
process.stdout.write(JSON.stringify({seq:window.MVC2_SEQUENCES,normals:window.MVC2_NORMALS,
  audit:window.MVC2_ANIM_AUDIT,names:window.MVC2_MOVE_NAMES,index:window.MVC2_SPRITE_INDEX,sprites:spr,ptrs}));
'''

def load_data():
    out = subprocess.run(['node', '-e', NODE_DUMP, ROOT], capture_output=True, check=True)
    return json.loads(out.stdout.decode('utf-8'))

# ---------------------------------------------------------------- C source helpers

def bodies(src):
    """{function name: its text} from the raw source"""
    out = {}
    for m in re.finditer(r'^[A-Za-z][^\n;=]*?\b(\w+)\s*\([^;{)]*\)\s*\{', src, re.M):
        name = m.group(1)
        if name in ('if', 'while', 'for', 'switch'): continue
        i = m.end(); dep = 1
        while dep and i < len(src):
            c = src[i]; dep += c == '{'; dep -= c == '}'; i += 1
        out.setdefault(name, src[m.start():i])
    return out

class Eval:
    def __init__(self, d):
        self.S = MS.Sim({}, {}, d, {})
    def __call__(self, text):
        text = text.strip()
        try:
            v = self.S.ev(MS.P(MS.tokenize(MS.strip_comments(text))).expr(), {})
            return int(v) if isinstance(v, (int, float)) else None
        except Exception:
            return None

class TeamSim(MS.Sim):
    """runs a team routine (sp_assist...) to read the special and strength it picks"""
    def write(self, root, field, val):
        if root in ('pl', 'lw', 'loc'): self.mem[(root, field)] = val
    def call(self, e, L):
        f = e[1]
        if f[0] == 'id' and f[1] in ('act_st_set', 'pl_act_set'): return 0
        return super().call(e, L)

def table_pick(C, fn, personal):
    """pl_sp_type = tbl[pl_w->pl_personal][0] with tbl a table in the routine or the file"""
    b = C.bod.get(fn, '')
    m = re.search(r'pl_sp_type\s*=\s*(\w+)\s*\[\s*pl_w->pl_personal\s*\]\s*(\[\s*0\s*\])?\s*;', b)
    if not m: return None
    name = m.group(1)
    t = re.search(r'\b%s\s*\[[^\]]*\](\s*\[[^\]]*\])?\s*=\s*\{(.*?)\}\s*;' % name, b, re.S) or \
        re.search(r'\b%s\s*\[[^\]]*\](\s*\[[^\]]*\])?\s*=\s*\{(.*?)\}\s*;' % name, C.src, re.S)
    if not t: return None
    body = re.sub(r'/\*.*?\*/', '', t.group(2), flags=re.S)
    if t.group(1):
        rows = [[C.ev(x) for x in r.split(',') if x.strip()] for r in re.findall(r'\{([^{}]*)\}', body + '}')]
    else:
        rows = [[C.ev(x)] for x in body.split(',') if x.strip()]
    if personal >= len(rows) or not rows[personal]: return None
    r = rows[personal]
    lv = r[1] if len(r) > 1 else None
    if lv is None:
        ml = re.search(r'atck_level\s*=\s*(\d+)\s*;', b)
        lv = int(ml.group(1)) if ml else 0
    return r[0], lv

def team_pick(funcs, glob_, d, fn, personal, C=None):
    if C is not None:
        got = table_pick(C, fn, personal)
        if got and got[0] is not None: return got
    S = TeamSim(funcs, glob_, d, {})
    S.mem[('pl', 'pl_personal')] = personal
    S.mem[('pl', 'atck_level')] = 0
    try: S.run(fn, [MS.Ref('pl')])
    except Exception: pass
    sp = S.mem.get(('pl', 'pl_sp_type')); lv = S.mem.get(('pl', 'atck_level'), 0)
    sp = sp if isinstance(sp, int) and not isinstance(sp, bool) else None
    lv = lv if isinstance(lv, int) and not isinstance(lv, bool) else 0
    return sp, lv

# ---------------------------------------------------------------- animations of a special

def expand_items(items):
    """a sequence's items as the steps it plays without buttons: each repeat at its default
    count, a held animation once; [group, animation] or [group, animation, first frame]"""
    out = []
    for x in items:
        if isinstance(x, list): out.append(list(x))
        elif 'hold' in x: out.append(list(x['hold']))
        elif 'rep' in x:
            for _ in range(max(1, x['def'])): out.extend(expand_items(x['rep']))
        else:
            k = x['counts'].index(x['def']) if x['def'] in x['counts'] else 0
            out.extend(expand_items(x['opts'][k]))
    return out

HIT_ORDER = {'hit': 0, 'miss': 1, 'guard': 2}

def sim_special(funcs, glob_, d, P, k, air_only=False):
    """{(level, air, hit): [steps in order]} for pl_sp_type k, the buttons not pressed (each
    dimension the code does not read is None; a move only done in the air starts in the air)"""
    try:
        res, dims, _ = MS.explore(funcs, glob_, d, None, P + 'sp_atck', {'pl_sp_type': k, 'routine_1': 0},
                                  fixed={'air': True} if air_only else None)
    except Exception:
        return {}
    cases = {}
    for sc, steps, ended in res:
        if sc.get('press', 0): continue
        key = (sc.get('level', 0) if 'level' in dims else None, sc.get('air', False) if 'air' in dims else None,
               sc.get('hit', 'miss') if 'hit' in dims else None)
        items, _, _ = MS.items_of(steps)
        st = [x for x in expand_items(items) if x[0] is not None and x[1] is not None]
        cases[key] = st
    return cases

# ---------------------------------------------------------------- one character

ROWS = ['Standing', 'Crouching', 'Jumping']
BTN = [['LP', 'MP', 'HP'], ['LK', 'MK', 'HK']]

class Char:
    def __init__(self, cid, data, ev_defs):
        self.cid = cid; self.h = '%02x' % cid; self.P = f'pl{self.h}_'
        self.funcs, self.glob, self.d, self.names, _ = MS.load(cid)
        self.src = open(os.path.join(MS.DEC, 'src', f's_pl{self.h}.c'), encoding='utf-8', errors='replace').read()
        self.bod = bodies(self.src)
        self.ev = Eval(self.d)
        self.data = data
        self.groups = data['sprites'].get(str(cid), [])
        self.ptrs = data.get('ptrs', {}).get(str(cid), {'g': [], 'nx': {}})
        self.seq = data['seq'].get(str(cid), {})
        self.normals = data['normals'].get(str(cid), {})
        self.audit = data['audit']['chars'].get(str(cid), {}).get('self', {})
        self.at_names = self.read_at_comments()
        self.read_win_tables()
        self.sp_tbl = MS.table_of(self.funcs, self.P + 'sp_atck') or []
        self.ptbl = self.pl_table()
        self.used_seq = set()
        self.unmapped = []
        self.moves = []
        self.sim_cache = {}

    # -- the win poses: a group 19 animation's use
    def win_kind(self, g, i):
        """None for a KO win pose, else 'taunt', 'Losing pose', 'Draw pose (time over)'..."""
        fs = [w.split(' ', 1)[1] for w in (self.audit.get(str(g), {}).get(str(i)) or []) if ' ' in w and w.startswith('s_pl')]
        fns = ' '.join(fs); dn = self.win_names.get(i, '') if g == 19 else ''
        if 'chouhatsu' in fns: return 'taunt'
        if g == 19 and i in self.win_by_table: return self.win_by_table[i]
        if any(re.search(r'win_(ko|init|set|move|time_ko|\d)|^win$|win\d', f) and not re.search(r'win_time$|win_time_(init|set)', f) for f in fs) or dn.startswith('WIN_KO'):
            return None
        lose = bool(re.search(r'lose', fns) or dn.startswith('LOSE')); draw = bool(re.search(r'draw', fns) or dn.startswith('TM_DRAW'))
        time_only = not re.search(r'lose_time_ko|lose_(ko|init|set)\b|lose_ko', fns)
        if lose and draw: return 'Losing or draw pose' + (' (time over)' if time_only else '')
        if lose: return 'Losing pose' + (' (time over)' if time_only and 'lose_time' in fns else '')
        if draw: return 'Draw pose (time over)'
        if re.search(r'win_time', fns) or dn.startswith('WIN_TIME'): return 'Win pose (time-out win)'
        return None

    def read_win_tables(self):
        self.win_by_table = {}
        ko = re.search(r'win_ko_tbl\[\d*\]\s*=\s*\{([^}]*)\}', self.src); wt = re.search(r'win_tbl\[5\]\s*=\s*\{([^}]*)\}', self.src)
        if ko and wt:
            kov = {int(x) for x in re.findall(r'-?\d+', ko.group(1))}
            for k, v in enumerate(int(x) for x in re.findall(r'-?\d+', wt.group(1))):
                if v not in kov: self.win_by_table.setdefault(v, 'Win pose (time-out win)' if k == 2 else 'Losing or draw pose')
        self.win_names = {}
        hp = os.path.join(MS.DEC, 'include', f'pl{self.h}_def.h')
        if os.path.exists(hp):
            for k, v in re.findall(r'#define\s+CH%s_(\w+)\s+(\d+)' % self.h.upper(), open(hp, encoding='utf-8', errors='replace').read()):
                self.win_names.setdefault(int(v), k)

    # -- small helpers
    def has(self, g, i):
        return 0 <= g < len(self.groups) and 0 <= i < len(self.groups[g]) and bool(self.groups[g][i])

    def exist(self, anims):
        return [a for a in anims if self.has(a[0], a[1])]

    def read_at_comments(self):
        p = os.path.join(MS.DEC, 'include', f'pl{self.h}_def.h')
        out = {}
        if os.path.exists(p):
            for m in re.finditer(r'#define\s+\w+_at_\w+\s+(0x[0-9a-fA-F]+|\d+)[ \t]*/\*\s*(.*?)\s*\*/', open(p, encoding='utf-8', errors='replace').read()):
                out[int(m.group(1), 0)] = m.group(2)
        return out

    def pl_table(self):
        m = re.search(r'\(\s*\*\s*pl%s_tbl\s*\[\s*\d*\s*\]\s*\)[^=]*=\s*\{(.*?)\}\s*;' % self.h, self.src, re.S)
        if not m: return []
        items = [re.sub(r'/\*.*?\*/', '', x, flags=re.S).strip() for x in m.group(1).split(',')]
        return [x.split(')')[-1].strip() for x in items if x.strip()]

    def tbl(self, k):
        return self.ptbl[k] if k < len(self.ptbl) else None

    def sp_name(self, k):
        n = self.names.get(k)
        return n

    def find_seq(self, name, sections=None):
        if not name: return None
        want = name.lower()
        for sec, lst in self.seq.items():
            if sections and sec not in sections: continue
            for i, m in enumerate(lst):
                if m['name'].lower() == want and (sec, i) not in self.used_seq:
                    return (sec, i)
        return None

    def seq_anims(self, ref):
        """(the steps of its first variant, [{label, anims}]): each variant as it plays
        without buttons, in order (a frame to start from kept as a third number)"""
        sec, i = ref
        m = self.seq[sec][i]
        variants = []
        for v in m['variants']:
            lab = relabel(v.get('label', ''))
            if lab is None: continue
            fl = self.dedup([x for x in expand_items(v['steps']) if x[0] != 0])
            if any(json.dumps(fl) == json.dumps(w['anims']) for w in variants): continue
            variants.append({'label': lab, 'anims': fl})
        if not variants:
            return [], []
        # the ground cases first and the light ones first, as special() has them: the first is the
        # one shown, and the one the wake-up explorer reads (Iron Man's Unibeam, Cyclops' Gene Splice)
        variants.sort(key=lambda v: (bool(re.search(r'\bair\b', v['label'])) and 'ground' not in v['label'],
                                     v['label'].startswith('H')))
        out = variants[0]['anims']
        if len(variants) < 2: variants = []
        return out, variants

    def special(self, k, level=None, air=None, hit=None):
        """(the steps of its first case, [{label, anims}] by strength (L, H), ground or air,
        hit, missed or blocked, when they differ, else None); level, air, hit pick cases"""
        if k not in self.sim_cache:
            fn = self.sp_tbl[k] if k < len(self.sp_tbl) else ''
            air_only = bool(re.search(r'in the air|\(air\b', self.sp_name(k) or '', re.I) or re.match(r'sp_j(?!ump|ust)', fn))
            self.sim_cache[k] = sim_special(self.funcs, self.glob, self.d, self.P, k, air_only)
        cases = {kk: self.dedup(v) for kk, v in self.sim_cache[k].items() if v}
        if not cases: return [], None
        lv_all = sorted({c[0] for c in cases if c[0] is not None})
        want_lv = [level] if level is not None else ([l for l in lv_all if l < 2] or lv_all)
        def ok(c):
            return ((c[0] is None or c[0] in want_lv) and (air is None or c[1] is None or c[1] == air)
                    and (hit is None or c[2] is None or c[2] == hit))
        sel = {c: v for c, v in cases.items() if ok(c)} or cases
        order = sorted(sel, key=lambda c: (c[1] or False, c[0] or 0, HIT_ORDER.get(c[2], 0)))
        groups = []
        for c in order:
            for g in groups:
                if g['anims'] == sel[c]: g['cases'].append(c); break
            else: groups.append({'anims': sel[c], 'cases': [c]})
        if len(groups) < 2: return groups[0]['anims'], None
        vals = [sorted({c[j] for c in sel if c[j] is not None}, key=lambda v: HIT_ORDER.get(v, v) if j == 2 else v) for j in range(3)]
        vs = []
        for g in groups:
            parts = []
            for j in range(3):
                got = [v for v in vals[j] if any(c[j] == v for c in g['cases'])]
                if len(vals[j]) < 2 or len(got) == len(vals[j]): continue
                if j == 0: parts.append('/'.join(MS.LV[v] for v in got))
                elif j == 1: parts.append('air' if got == [True] else 'ground')
                else: parts.append('/'.join({'hit': 'hit', 'miss': 'miss', 'guard': 'blocked'}[v] for v in got))
            vs.append({'label': ', '.join(parts), 'anims': g['anims']})
        return groups[0]['anims'], vs

    # -- what the viewer plays: an animation goes on through its next pointer
    def ptr(self, g, i):
        gs = self.ptrs['g']
        return gs[g][i] if 0 <= g < len(gs) and 0 <= i < len(gs[g]) else 0

    def chain_of(self, p):
        out = []
        while p and p not in out:
            out.append(p); p = self.ptrs['nx'].get(str(p), 0)
        return out

    def dedup(self, steps):
        """drop a step the one before already goes on to (the viewer plays an animation
        through its next pointer): 3/0 goes on to 3/1, so 3/0, 3/1 would play 3/1 twice"""
        out = []
        for st in steps:
            st = list(st)
            if out and len(st) < 3 or out and not st[2]:
                a, b = self.ptr(*out[-1][:2]), self.ptr(*st[:2])
                if a and b and a != b and b in self.chain_of(a)[1:]: continue
            out.append(st[:2] if len(st) > 2 and not st[2] else st)
        return out

    def audit_of(self, fnames):
        """animations the audit says these functions set, in group order"""
        out = []
        for g, byno in self.audit.items():
            for no, where in byno.items():
                if any(w.split(' ', 1)[-1] in fnames for w in where):
                    out.append([int(g), int(no)])
        return sorted(out)

    def reach(self, roots):
        """functions reachable from these, by name in the source text"""
        seen = set(); todo = list(roots)
        while todo:
            f = todo.pop()
            if f in seen or f not in self.bod: continue
            seen.add(f)
            for w in re.findall(r'\b([A-Za-z_]\w*)\b', self.bod[f][self.bod[f].find('{'):]):
                if w in self.bod and w not in seen: todo.append(w)
        return seen

    def add(self, section, name, input_, anims, *, air=False, level=None, routine='', sp=None, seq=None,
            variants=None, note='', source='code'):
        anims = [list(a) for a in anims]
        # [group, animation] pairs (a step that starts part-way into its animation, [g, i,
        # frame], is kept as its animation: other tools read these as pairs)
        ok = [a[:2] for a in self.dedup(self.exist(anims))]
        if anims and not ok:
            note = (note + ' ' if note else '') + 'The animations the code sets are not in the character\'s data.'
        elif len(ok) < len(anims):
            pass
        if variants:
            for v in variants: v['anims'] = [a[:2] for a in self.dedup(self.exist(v['anims']))]
            variants = [v for v in variants if v['anims']]
            if len({json.dumps(v['anims']) for v in variants}) < 2: variants = None
        m = {'section': section, 'name': name, 'input': input_, 'air': bool(air), 'level': level,
             'routine': routine, 'sp': sp, 'anims': ok, 'seq': list(seq) if seq else None,
             'variants': variants or None, 'source': source, 'note': note}
        if not ok: self.unmapped.append(f'{section}: {name}')
        self.moves.append(m)
        return m

# ---------------------------------------------------------------- labels

def relabel(label):
    """a sequence's variant label for the move list: the strengths the buttons give (L, H);
    level 2 (assists and the computer) left out, None when the variant is only level 2"""
    parts = [p.strip() for p in label.split(',') if p.strip()]
    out = []
    for p in parts:
        lv = p.split('/')
        if all(x in ('L', 'H', 'level 2') for x in lv):
            got = [x for x in lv if x != 'level 2']
            if not got: return None
            if len(got) == 2: continue
            out.append('/'.join(got))
        else:
            out.append(p)
    return ', '.join(out)

def cap(s):
    return s[:1].upper() + s[1:] if s else s

def clean_name(n):
    n = re.sub(r'\s*\((level 3 )?hyper\)', '', n)
    n = re.sub(r'\s*\((?:air )?hyper\b[^()]*\)', '', n)
    n = re.sub(r'\s*\(air hyper\)', '', n)
    n = re.sub(r'\s*\(ground and air\)', '', n)
    return cap(n.strip())

# ---------------------------------------------------------------- commands

CK = {'com_nml_ck': 'nml', 'com_tame_ck': 'tame', 'com_rot_ck': 'rot', 'com_seq_ck': 'seq',
      'com_hold_ck': 'hold', 'com_renda_ck': 'renda'}

def commands(C):
    """[(array name, values, comment, kind, [checking functions])]"""
    arrs = {}
    for m in re.finditer(r'static\s+Uint16\s+(\w+)\s*\[\s*\]\s*=\s*\{([^}]*)\}\s*;[ \t]*(?:/\*\s*(.*?)\s*\*/)?', C.src):
        vals = [C.ev(x) for x in m.group(2).split(',') if x.strip()]
        if None in vals[:4] or len(vals) < 5: continue
        arrs[m.group(1)] = (vals, m.group(3) or '')
    users = {}
    for fn, body in C.bod.items():
        for m in re.finditer(r'\b(com_(?:nml|tame|rot|seq|hold|renda)_ck)\s*\(\s*pl_w\s*,\s*(\w+)', body):
            ck, arg = m.groups()
            names = [arg] if arg in arrs else re.findall(r'\b%s\s*=\s*(com_\w+)' % re.escape(arg), body)
            for a in names:
                if a in arrs:
                    users.setdefault(a, []).append((CK[ck], fn))
    out = []
    for a, (vals, cmt) in arrs.items():
        if a not in users: continue
        out.append((a, vals, cmt, users[a][0][0], [f for _, f in users[a]]))
    return out

STATE_NAMES = {'elem': 'the element Touki has given him'}   # the state a table of specials is picked by

def check_info(C, arr, vals, fns):
    """the specials (the first the main one, others e.g. the air version), hyper, gauge level
    and how, from the code after each check of the command up to its return 1"""
    sps = []; hyper = bool(vals[1] & COM_HYPER); lvl = None; how = ''
    for fn in fns:
        b = C.bod[fn]
        for m in re.finditer(r'com_\w+_ck\s*\(\s*pl_w\s*,\s*(\w+)', b):
            if m.group(1) != arr and not re.search(r'\b%s\s*=\s*%s\b' % (re.escape(m.group(1)), arr), b): continue
            start = b.rfind('\n', 0, m.start())
            end = b.find('return 1', m.end())
            reg = b[start:end if end > 0 else len(b)]
            if re.search(r'gauge_level\s*\)?\s*(<\s*3|>=\s*3)', reg): lvl = 3
            elif re.search(r'gauge_level\s*\)?\s*(<\s*2|>=\s*2)', reg): lvl = max(lvl or 0, 2)
            elif re.search(r'gauge_level', reg): lvl = lvl or 1
            for mm in re.finditer(r'pl_sp_type\s*=\s*([^;]+);', reg):
                v = mm.group(1).strip()
                cands = []
                if re.fullmatch(r'(com|%s)\[\s*2\s*\]' % arr, v): cands = [vals[2]]
                elif re.fullmatch(r'(\w+)\s*\[.*\]', v):
                    # a table picked by something the command check does not know (an element,
                    # a form): the command's own special first, then the table's others
                    tn = re.match(r'(\w+)', v).group(1)
                    t = re.search(r'\b%s\s*\[[^\]]*\]\s*=\s*\{([^{}]*)\}' % tn, C.src)
                    tv = [x for x in (C.ev(y) for y in t.group(1).split(',') if y.strip()) if x is not None] if t else []
                    cands = ([vals[2]] if vals[2] in tv or not tv else []) + tv
                    by = re.search(r'\[\s*(?:\w+\s*\(\s*pl_w\s*\)\s*->\s*)?(\w+)\s*\]\s*$', v)
                    if tv and by and 'stance' not in by.group(1): how = 'by ' + by.group(1)
                elif re.fullmatch(r'[A-Za-z_]\w*', v) and not re.fullmatch(r'pl\w+_sp_\w+', v):
                    # a local: the constants assigned to it, in order
                    for m3 in re.finditer(r'\b%s\s*=\s*([^;=]+);' % re.escape(v), b):
                        x = C.ev(m3.group(1))
                        if x is not None: cands.append(x)
                else:
                    x = C.ev(v)
                    if x is not None: cands = [x]
                for x in cands:
                    if x not in sps: sps.append(x)
    if vals[2] in sps:
        sps.remove(vals[2]); sps.insert(0, vals[2])
    if not sps:
        # no special set: a command throw or the like that the check function does itself
        sps = [None if vals[2] == 0 else vals[2]]
    if lvl: hyper = True
    return sps, hyper, (lvl or 1) if hyper else None, how

def flies(C, sp):
    """the special's routines start flight (fly_flag = 1)"""
    fn = C.sp_tbl[sp] if sp is not None and sp < len(C.sp_tbl) else None
    return bool(fn) and any(re.search(r'fly_flag\s*=\s*1\b', C.bod.get(f, '')) for f in C.reach([fn]))

# ---------------------------------------------------------------- building a character's list

def build_char(cid, data, wiki):
    C = Char(cid, data, None)
    W = wiki.get(cid, {})
    # ---- movement
    mv = lambda name, inp, anims, **kw: C.add('Movement', name, inp, anims, **kw)
    mv('Stand', '', [[0, 0]], routine='pl_act.c act_stand')
    mv('Walk forward', '→', [[0, 2]], routine='pl_act.c act_walk')
    mv('Walk back', '←', [[0, 3]], routine='pl_act.c act_walk')
    mv('Crouch', '↓', [[3, 0], [3, 1], [3, 2]], routine='pl_act.c act_crouch')
    mv('Neutral jump', '↑', [[1, 0], [1, 9], [1, 3]], air=True, routine='pl_act.c act_jump')
    mv('Forward jump', '↗', [[1, 1], [1, 9], [1, 4]], air=True, routine='pl_act.c act_jump')
    mv('Back jump', '↖', [[1, 2], [1, 9], [1, 5]], air=True, routine='pl_act.c act_jump')
    mv('Super jump', '↓ ↑ (or ↓ ↗, ↓ ↖)', [[1, 6]], air=True, routine='pl_act.c act_sjump',
       variants=[{'label': l, 'anims': [[1, n]]} for l, n in (('up', 6), ('forward', 7), ('back', 8))])
    tj = C.tbl(22)
    if tj and tj in C.funcs and C.audit_of(C.reach([tj])):
        mv('Double jump', '↑ in the air', C.audit_of(C.reach([tj])), air=True, routine=tj)
    dash = [[2, 0]] + [a for a in C.audit_of(C.reach([C.tbl(4)] if C.tbl(4) else [])) if a[0] == 2 and a != [2, 0]]
    mv('Dash forward', '→ → or 2P', dash, routine=C.tbl(4) or 'pl_act.c act_dash')
    back = [[2, 1]] + [a for a in C.audit_of(C.reach([C.tbl(5)] if C.tbl(5) else [])) if a[0] == 2 and a != [2, 1]]
    if cid != 1:
        mv('Dash back', '← ← or ← + 2P', back, routine=C.tbl(5) or 'pl_act.c act_back_dash')
    if re.search(r'pl_air_dash(_sw)?_ck', C.src):
        ad = C.tbl(21)
        an = [a for a in C.audit_of(C.reach([ad])) if a[0] in (2, 20, 26)] if ad in C.funcs else []
        if not an:
            an = [[2, 4]] if C.has(2, 4) else [[26, 2]]
        dirs = {46: 'any direction', 51: 'any direction', 20: '→ or ←', 53: '→ or ←'}.get(cid, '→')
        mv('Air dash', f'{dirs} {dirs.split()[0]} or 2P in the air' if dirs != 'any direction' else 'a direction twice or a direction + 2P in the air',
           an, air=True, routine=ad or 'pl_fly.c pl_fly_start')
    mv('Guard', '← (stick away)', [[5, 0]], routine='pl_act.c act_guard')
    mv('Crouching guard', '↙', [[5, 4]], routine='pl_act.c act_guard')
    mv('Air guard', '← in the air', [[6, 0]], air=True, routine='pl_act.c act_air_guard')
    mv('Turn around', '', [[4, 0]], routine='pl_act.c act_turn',
       variants=[{'label': 'standing', 'anims': [[4, 0]]}, {'label': 'crouching', 'anims': [[4, 1]]}] if C.has(4, 1) else None)
    gu = [[17, 0]] + [[17, n] for n in (2, 3) if C.has(17, n)]
    mv('Get up', '(after a knockdown; → or ← to roll)', [[17, 0]], routine='pl_act.c act_get_up',
       variants=[{'label': {0: 'in place', 2: 'roll forward', 3: 'roll back'}[a[1]], 'anims': [a]} for a in gu] if len(gu) > 1 else None)
    ap = C.tbl(6)
    ref = C.find_seq('Entrance', ['18'])
    if ref:
        C.used_seq.add(ref); an, vs = C.seq_anims(ref)
    else:
        an, vs = C.audit_of(C.reach([ap])) if ap else [], None
        an = [a for a in an if a[0] == 18] or an
    mv('Entrance', '(at the start of a round)', an or [[18, 0]], routine=ap or '', seq=ref, variants=vs)
    wn = C.tbl(7)
    wins = [a for a in C.audit_of(C.reach([wn])) if a[0] == 19] if wn else []
    wins += [[19, int(i)] for i in sorted(C.audit.get('19', {}), key=int) if [19, int(i)] not in wins]
    # a pose picked at random: pl_char_set(pl_w, Char_Win, no) after no = nlRand(); no &= 1
    for f in sorted(C.reach([wn])) if wn else []:
        b = C.bod.get(f, '')
        for v in re.findall(r'pl_char_set\s*\(\s*pl_w\s*,\s*Char_Win\s*,\s*([a-z_]\w*)\s*\)', b):
            mm = re.search(r'\b%s\s*&=\s*(\d+)\s*;|\b%s\s*=\s*\w*[Rr]a?nd\w*\s*\(\s*\)\s*&\s*(\d+)\s*;' % (v, v), b)
            if mm:
                n = int(mm.group(1) or mm.group(2))
                if n < 8: wins += [[19, i] for i in range(n + 1) if [19, i] not in wins]
    if not wins: wins = [[19, n] for n in range(8) if C.has(19, n)]
    wins = [a for a in wins if C.has(*a)]
    # what each group 19 animation is for, by the routines that set it (win_ko, lose_time_ko,
    # draw_time...), the win tables and the plXX_def.h names (as tools/anim_groups.py reads them)
    kinds = {}
    for a in wins:
        k = C.win_kind(*a)
        if k == 'taunt': continue
        kinds.setdefault(k or 'Win pose', []).append(a)
    seen_p = set()
    for kind in ['Win pose', 'Win pose (time-out win)'] + sorted(k for k in kinds if not k.startswith('Win pose')):
        lst = []
        for a in kinds.get(kind, []):
            p_ = C.ptr(*a)
            if p_ and p_ in seen_p: continue
            seen_p.add(p_); lst.append(a)
        if not lst: continue
        inp = {'Win pose': '(after a win; the buttons held pick one)', 'Win pose (time-out win)': '(winning when time runs out)'}.get(kind, '(at the end of a round)')
        mv(kind, inp, lst[:1], routine=wn or '',
           variants=[{'label': f'pose {k + 1}', 'anims': [a]} for k, a in enumerate(lst)] if len(lst) > 1 else None)
    # ---- normals
    chain = {}
    for m in re.finditer(r'static\s+Sint8\s+(\w*?)(l[pk])_tbl\s*\[\s*4\s*\]\s*=\s*\{([^}]*)\}', C.src):
        try: chain[(m.group(1), m.group(2))] = [int(x) for x in m.group(3).split(',')]
        except ValueError: pass
    def medium(row, pk):
        pre = {0: '', 1: '', 2: 'j_'}[row]
        col = 0 if pk == 0 else 2
        for src in ('lp', 'lk'):
            t = chain.get((pre, src))
            if t and t[col] == 1:
                return f'{src.upper()}, {"LP" if pk == 0 else "LK"}'
        return None
    cmd_normals = []
    for row in (range(3) if C.normals else ()):
        for pk in range(2):
            for no in range(3):
                ent = C.normals.get(f'{row}/{pk}/{no}')
                btn = BTN[pk][no]
                name = f'{ROWS[row]} {btn}'
                if no == 1:
                    md = medium(row, pk)
                    inp = (md + ' (chain)') if md else f'{BTN[pk][0]}, {BTN[pk][0]} (chain)'
                else:
                    inp = btn
                if row == 1: inp = '↓ + ' + inp
                elif row == 2: inp = inp + ' (in the air)'
                if not ent:
                    C.add('Normals', name, inp, [], air=row == 2, routine='atck_set', note='No animation worked out for this button.')
                    continue
                st, g, i, rec = ent[0]
                ref = C.find_seq(f'{["Stand", "Crouch", "Jump"][row]} {btn}', ['normals'])
                if ref: C.used_seq.add(ref)
                an = [[g, i]]; vs = None
                if ref:
                    sa, svs = C.seq_anims(ref)
                    if sa and sa[0] == [g, i]: an = sa; vs = svs if len(svs) > 1 else None
                C.add('Normals', name, inp, an, air=row == 2, routine=C.P + 'atck_set', seq=ref, variants=vs,
                      note=(f'Hit record 0x{rec:02x}.' if rec >= 0 else ''))
                for st2, g2, i2, rec2 in ent[1:]:
                    cmd_normals.append((row, pk, no, st2, g2, i2, rec2))
    # ---- command normals
    up = C.tbl(15)
    sw = CMD_ATCK_SW[cid] if cid < len(CMD_ATCK_SW) else HP
    ref = C.find_seq('Launcher', ['20', '21', '22'])
    if ref:
        C.used_seq.add(ref); an, vs = C.seq_anims(ref)
    else:
        an = C.audit_of(C.reach([up])) if up else []; vs = None
    if C.normals: C.add('Command normals', 'Launcher', f'↘ + {buttons(sw)}', an, routine=up or '', seq=ref, variants=vs,
          note='The down-forward attack (pl_cmd_atck_ck); it launches the opponent for an air combo.')
    for row, pk, no, st2, g2, i2, rec2 in cmd_normals:
        btn = BTN[pk][no]
        sj = st2.startswith('super jump')
        s = st2.replace('super jump', '').strip()
        base = ROWS[row] if not sj else 'Super jump'
        if no == 1:
            md = medium(row, pk); b = (md + ' (chain)') if md else btn
        else: b = btn
        if row == 1 and not s.startswith('↓') and not s.startswith('↘') and not s.startswith('↙'): s = '↓' + s
        inp = (f'{s} + {b}' if s else b) + (' (in a super jump)' if sj else (' (in the air)' if row == 2 else ''))
        cm = C.at_names.get(rec2, '')
        nick = re.search(r'\(([^()]*)\)', cm)
        nick = nick.group(1) if nick and not re.search(r'pl\w*_|shl|cg_|0x|nml_no|stand_|jump_|crouch_|atck', nick.group(1)) else ''
        name = f'{base} {s} + {btn}' if s else f'{base} {btn}'
        if nick and len(nick) < 40: name += f' ({nick})'
        C.add('Command normals', name, inp, [[g2, i2]], air=row == 2, routine=C.P + 'atck_set',
              note=(f'Hit record 0x{rec2:02x}' + (f': {cm}.' if cm else '.')) if rec2 >= 0 else '')
    # ---- throws
    throws(C)
    # ---- specials and hypers
    coms = commands(C)
    done_sp = set()
    for arr, vals, cmt, kind, fns in coms:
        sps, hyper, lvl, how = check_info(C, arr, vals, fns)
        air_only = bool(vals[1] & COM_AIR); ground = bool(vals[1] & COM_GROUND)
        base_inp = command_input(kind, vals)
        # the check asks for two buttons at once (sw_on_ck 0x0300: both punches, 0x0060: both kicks)
        both = {m for fn_ in fns for m in re.findall(r'sw_on_ck\s*\(\s*pl_w\s*,\s*(0x0300|0x0060)\b', C.bod.get(fn_, ''))}
        if both:
            two = ' or '.join(b for b, k in (('2P', '0x0300'), ('2K', '0x0060')) if k in both)
            base_inp = re.sub(r' \+ [^+]*$', ' + ' + two, base_inp)
        for n_sp, sp in enumerate(sps):
            if sp is None:
                an = C.audit_of(C.reach(fns))
                for fn_ in fns:
                    mc = re.search(r'catch_no\s*=\s*([^;]+);', C.bod[fn_])
                    no = C.ev(mc.group(1)) if mc else None
                    if no is None: continue
                    no &= 0x7f
                    st_ = MS.table_of(C.funcs, C.tbl(10)) or []; ct_ = MS.table_of(C.funcs, C.tbl(11)) or []
                    got = []
                    for x in MS.static_sets(C.funcs, C.d, [t[no] for t in (st_, ct_) if no < len(t)]):
                        if list(x) not in got: got.append(list(x))
                    if not got:
                        got = [a for a in C.audit_of(C.reach([t[no] for t in (st_, ct_) if no < len(t)])) if a[0] == 15]
                    if got: an = got; break
                C.add('Special moves', clean_name(cmt or arr), base_inp + (' (in the air)' if air_only else ''), an, air=air_only,
                      routine=', '.join(fns), note='Done by the command check itself (' + ', '.join(fns) + '), with no special move number.')
                continue
            nm = C.sp_name(sp) or (cmt if n_sp == 0 else '') or (C.sp_tbl[sp] if sp < len(C.sp_tbl) else arr)
            name = clean_name(nm)
            this_air = air_only or re.search(r'in the air|\(air\b|air hyper', nm, re.I) is not None
            inp = base_inp + (' (in the air)' if this_air else '')
            fn = C.sp_tbl[sp] if sp is not None and sp < len(C.sp_tbl) else ''
            key = (sp, inp)
            if key in done_sp: continue
            done_sp.add(key)
            ref = C.find_seq(cap(C.sp_name(sp) or fn), ['20', '21', '22', '15', '18'])
            if ref:
                C.used_seq.add(ref); an, vs = C.seq_anims(ref)
                if len(vs) < 2: vs = None
                _, svs = C.special(sp, air=True if this_air else None) if sp is not None else ([], None)
                if not vs and svs: vs = svs
            else:
                an, vs = C.special(sp, air=True if this_air else None) if sp is not None else ([], None)
            section = 'Hyper combos' if hyper else 'Special moves'
            if re.search(r'\bflight\b|\bfly\b|\bfloat\b', name, re.I) or (not hyper and flies(C, sp) and not an[:1] == []
                                                                         and re.search(r'flight|fly|float', name, re.I)):
                section = 'Movement'
            note = ''
            if not ground and not this_air: note = 'On the ground or in the air.'
            if how.startswith('by ') and len(sps) > 1:
                # one command, a special picked by the character's state (Silver Samurai's element)
                others = [clean_name(C.sp_name(x) or '') for x in sps if x != sp]
                note = (f'The same command; which one it does is picked by {STATE_NAMES.get(how[3:], how[3:])} '
                        f'({", ".join(a for a in others if a)} otherwise).')
            elif len(sps) > 1 and n_sp == 0 and not this_air:
                alt = [clean_name(C.sp_name(x) or '') for x in sps[1:]]
                note = (note + ' In the air it is ' + ', '.join(a for a in alt if a) + '.').strip() if any(alt) else note
            C.add(section, name, inp, an, air=this_air, level=lvl, routine=f'{C.P}sp_atck: {fn}' if fn else ', '.join(fns),
                  sp=sp, seq=ref, variants=vs, note=note)
    button_specials(C)
    referenced = {m['sp'] for m in C.moves if m['sp'] is not None}
    # ---- team and assist
    tm = lambda *a, **kw: C.add('Team and assist', *a, **kw)
    for slot, label, inp, note in ((18, 'Assist', 'A1 or A2 (calls the partner in that slot)', 'The partner jumps in and does this; the assist type is picked at character select.'),
                                   (17, 'Team hyper combo', 'A1 + A2 (1 bar a character)', 'Every partner comes in and does this hyper combo at once.'),
                                   (19, 'Variable counter', '←↙↓ + A1 or A2 while guarding (1 bar)', 'The partner comes in with this move.')):
        fn = C.tbl(slot)
        if not fn or fn not in C.funcs: continue
        picks = [team_pick(C.funcs, C.glob, C.d, fn, p, C) for p in range(3)]
        for p, (sp, lv) in enumerate(picks):
            if sp is None: continue
            same = [q for q in range(3) if picks[q][0] == sp]
            nm = clean_name(C.sp_name(sp) or (C.sp_tbl[sp] if sp < len(C.sp_tbl) else str(sp)))
            hyper = slot == 17
            # the partner jumps in (pl_main.c act_change_assist, _hyper, _zero: 1/1, the forward
            # jump), lands and does the move on the ground; an assist then leaves (24/4,
            # act_change_assist_end)
            an, _ = C.special(sp, level=None if hyper else lv, air=False)
            sref = C.find_seq(cap(C.sp_name(sp) or ''), ['20', '21', '22'])
            if sref and not an:
                an, _ = C.seq_anims(sref)
            types = '/'.join(ASSIST_TYPES[q] for q in same)
            if slot == 17 and len(same) == 3: types = ''
            if p != same[0]: continue
            pre = [[1, 1]] if C.has(1, 1) else []
            post = [[24, 4]] if slot == 18 and C.has(24, 4) else []
            tm(f'{label}{" " + types if types else ""}: {nm}', inp, pre + an + post, level=1 if slot in (17, 19) else None,
               routine=fn, sp=sp, seq=None, note=note + (f' Light version.' if slot != 17 and lv == 0 else '') )
    # tag and the team jump-in attack
    tk = C.tbl(14)
    ref = C.find_seq('Team jump-in attack', ['20', '21', '22'])
    if ref:
        C.used_seq.add(ref); an, vs = C.seq_anims(ref)
    else:
        an = C.audit_of(C.reach([tk])) if tk else []; vs = None
    tag_in = [[24, 0]] if C.has(24, 0) else []
    tm('Tag in (variable attack)', 'LP + LK (partner 1) or HP + HK (partner 2)', an + tag_in, routine=tk or 'pl_com.c pl_change_ck', seq=ref,
       variants=vs, note='The partner jumps in with an attack (t_kick); the one leaving jumps off.')
    if C.has(24, 3): tm('Calling a partner', 'A1 or A2', [[24, 3]], routine='pl_main.c act_stand (act_change_call)',
                        note='The point character\'s pose while calling a partner in as an assist (delay_change_flag). The assist\'s own jump in (1/1) and exit (24/4) are in the assist moves.')
    if C.has(24, 1): tm('Variable counter call', '←↙↓ + A1 or A2 while guarding (1 bar)', [[24, 1]], routine='pl_main.c act_change_vcounter',
                        note='The guarding character\'s pose as the partner comes in with the variable counter; it then leaves.')
    # snapback, taunt
    for k, fn in enumerate(C.sp_tbl):
        if fn.endswith('snapback') and k not in referenced:
            an, vs = C.special(k)
            tm('Snapback', '↓↘→ + A1 or A2 (1 bar)', an, level=1, routine=f'{C.P}sp_atck: {fn}', sp=k,
               note='Knocks the opponent out and brings in the partner in that slot.')
            referenced.add(k); break
    for k, fn in enumerate(C.sp_tbl):
        if 'chouhatsu' in fn and k not in referenced:
            an, vs = C.special(k)
            C.add('Movement', 'Taunt', 'Start', an, routine=f'{C.P}sp_atck: {fn}', sp=k, variants=vs,
                  note='On the Dreamcast, Start + LK by default.' + (' Also in the air (rising).' if cid == 35 else ''))
            referenced.add(k); break
    # ---- other specials the code has a name for but no command
    for k, fn in enumerate(C.sp_tbl):
        if k in referenced or fn == '?' or fn not in C.funcs: continue
        nm = C.sp_name(k)
        if not nm: continue
        if any(m['sp'] == k for m in C.moves): continue
        if C.sp_tbl.index(fn) != k and C.sp_name(C.sp_tbl.index(fn)): continue
        ref = C.find_seq(cap(nm), ['20', '21', '22', '15', '18'])
        if ref:
            C.used_seq.add(ref); an, vs = C.seq_anims(ref)
            vs = vs if len(vs) > 1 else None
        else:
            an, vs = C.special(k)
        C.add('Other', clean_name(nm), '', an, routine=f'{C.P}sp_atck: {fn}', sp=k, seq=ref, variants=vs,
              note='A special move with no command of its own: it comes from another move, an assist or a team move.')
    apply_wiki(C, W)
    order = ['Movement', 'Normals', 'Command normals', 'Throws', 'Special moves', 'Hyper combos', 'Team and assist', 'Other']
    C.moves.sort(key=lambda m: order.index(m['section']))
    return C

def button_specials(C):
    """specials the command check starts on buttons alone (sw_now_ck( pl_w, buttons, ...)),
    not on a command table: Drill Claw, Lightning Attack, Smart Bomb..."""
    root = C.P + 'com_ck'
    if root not in C.bod: return
    have = {m['sp'] for m in C.moves if m['sp'] is not None}
    called = re.findall(r'\b(\w+)\s*\(\s*pl_w\s*\)', C.bod[root])
    for fn in called:
        b = C.bod.get(fn)
        if not b or re.search(r'com_\w+_ck\s*\(|pl_snapback_ck|pl_chouhatsu_ck', b): continue
        m = re.search(r'sw_(?:now|on)_ck\s*\(\s*pl_w\s*,\s*(0x[0-9a-fA-F]+|\w+)', b)
        if not m: continue
        sps = []
        for mm in re.finditer(r'pl_sp_type\s*=\s*([^;]+);', b):
            x = C.ev(mm.group(1))
            if x is not None and x not in sps: sps.append(x)
        mask = C.ev(m.group(1))
        if not sps or mask is None: continue
        sp = sps[0]
        if sp in have: continue
        have.add(sp)
        nm = C.sp_name(sp) or fn
        air = bool(re.search(r'pl_stance\s*!=\s*STANCE_AIR\s*\)\s*return 0', b))
        lever = 'stick direction + ' if re.search(r'KEY_LEVER|0x3c00|stick_tbl', b) else ''
        inp = lever + buttons(mask, all_sw=True) + (' (in the air)' if air else '')
        hyper = bool(re.search(r'gauge_level', b))
        an, vs = C.special(sp, air=True if air else None)
        C.add('Hyper combos' if hyper else 'Special moves', clean_name(nm), inp, an, air=air, level=1 if hyper else None,
              routine=f'{C.P}sp_atck: {C.sp_tbl[sp]}' if sp < len(C.sp_tbl) else fn, sp=sp, variants=vs,
              note='Started by the buttons together (' + fn + '), not a motion.')

def throw_cases(C, ck):
    """{catch_no: (stance, pk)} from running the character's catch check with each stance
    (0 standing, 2 in the air) and button (heavy punch, heavy kick), the stick forward and
    the opponent close"""
    found = {}
    for st, phase in ((0, 'A'), (2, 'A'), (2, 'C')):
        for pk in (0, 1):
            S = TeamSim(C.funcs, C.glob, C.d, {'hit': 'hit', 'lever': FWD, 'air': st == 2})
            for k, v in {'pl_stance': st, 'atck_pk': pk, 'atck_level': 1, 'atck_lever': FWD, 'sjump_flag': 0,
                         'catch_no': -1}.items():
                S.mem[('pl', k)] = v
            S.phase = phase      # C: high enough, the height checks pass
            try: r = S.run(ck, [MS.Ref('pl')])
            except Exception: r = None
            no = S.mem.get(('pl', 'catch_no'))
            if isinstance(no, int) and not isinstance(no, bool) and no >= 0 and r not in (0, None):
                cs = found.setdefault(no & 0x7f, [])
                if (st, pk) not in cs: cs.append((st, pk))
    return found

def throws(C):
    ck = C.tbl(9); cs = C.tbl(10)
    found = throw_cases(C, ck) if ck in C.funcs else {}
    set_tbl = MS.table_of(C.funcs, cs) or []
    catch_tbl = MS.table_of(C.funcs, C.tbl(11)) or []
    if not set_tbl and cs in C.bod:
        an = [a for a in C.audit_of(C.reach([cs, C.tbl(11) or '', C.tbl(12) or ''])) if a[0] == 15]
        if not an: return
        btns = sorted({pk for cs in found.values() for st, pk in cs}) or [0, 1]
        air = any(st == 2 for cs in found.values() for st, pk in cs)
        inp = '→ or ← + ' + ' or '.join(['HP', 'HK'][p] for p in btns) + ' (close)' + (', also in the air' if air else '')
        C.add('Throws', 'Throw', inp, an, routine=cs,
              variants=[{'label': f'15/{a[1]}', 'anims': [a]} for a in an] if len(an) > 1 else None,
              note='One throw routine for every button and stance; the code picks the animation by button and stance.')
        return
    for no, fn in enumerate(set_tbl):
        if fn == '?' or fn not in C.funcs: continue
        if found and no not in found: continue
        nm = MS.throw_name(fn)
        if not found and nm.startswith('Throw ('): continue
        cs = found.get(no) or [(2 if fn.startswith(('jump', 'air')) else 0, 1 if '_k' in fn else 0)]
        st, pk = cs[0]
        air = st == 2
        both = len({s_ for s_, p_ in cs}) > 1
        if nm.startswith('Throw (') or nm.startswith('Air throw ('):
            nm = ('Air ' if air else '') + ('punch' if pk == 0 else 'kick') + ' throw'
            nm = cap(nm)
        btn = 'HP' if pk == 0 else 'HK'
        inp = f'→ or ← + {btn} (close)' + (', also in the air' if both else ' in the air' if air else '')
        if air and 'Air' not in nm: nm = 'Air ' + nm[0].lower() + nm[1:]
        ref = C.find_seq(MS.throw_name(fn), ['15'])
        by_no = re.search(r'pl_char_set\s*\(\s*pl_w\s*,\s*Char_Catch\s*,\s*pl_w\s*->\s*catch_no\s*\)', C.bod.get(fn, ''))
        if by_no:
            # one routine for every throw (Spider-Man's throw_set): the animation is the
            # throw's number, then what its grip routine sets
            an = [[15, no]]
            for x in (MS.static_sets(C.funcs, C.d, [catch_tbl[no]]) if no < len(catch_tbl) else []):
                if list(x) not in an: an.append(list(x))
            vs = None
        elif ref:
            C.used_seq.add(ref); an, vs = C.seq_anims(ref)
            vs = vs if len(vs) > 1 else None
        else:
            seq = MS.static_sets(C.funcs, C.d, [fn]) + (MS.static_sets(C.funcs, C.d, [catch_tbl[no]]) if no < len(catch_tbl) else [])
            an = []
            for x in seq:
                if list(x) not in an: an.append(list(x))
            if not an: an = [a for a in C.audit_of(C.reach([fn] + ([catch_tbl[no]] if no < len(catch_tbl) else []))) if a[0] == 15]
            vs = None
        C.add('Throws', nm, inp, an, air=air, routine=fn, seq=ref, variants=vs)

CMD_ATCK_SW = []

def read_cmd_atck(dec):
    s = open(os.path.join(dec, 'src', 'chrdef.c'), encoding='utf-8', errors='replace').read()
    m = re.search(r'cmd_atck_sw_tbl\s*\[\s*59\s*\]\s*=\s*\{([^}]*)\}', s)
    return [int(x, 0) for x in m.group(1).split(',') if x.strip()] if m else []

# ---------------------------------------------------------------- names and inputs from public move lists

# Names and inputs from public move lists where the code's own differ: the usual English name
# (when the code has a Japanese, a descriptive or no name), the full input when the command
# table leaves part of it to other code, and which form or condition a move needs. Keyed by
# the code's name, or "name|input" when one name has several commands. Facts (names,
# inputs) only. Sources: SOURCES above, chiefly the GameFAQs/Cheat Happens move list FAQ.
def _w(name=None, input=None, note=None, drop=False, section=None):
    return {k: v for k, v in (('name', name), ('input', input), ('note', note), ('drop', drop), ('section', section)) if v}

DRAIN = ('Never runs in the game: Power Drain sets the drained character\'s id in power_type, but power_set writes '
         'Rogue\'s own id back before this move\'s check reads it.')
DARK = 'Dark Sakura only.'
WIKI = {
 1: {'Flying Powerbomb (Atomic Suplex up close)': _w('Flying Power Bomb', note='Atomic Suplex when close.'),
     'A command throw': _w('Launching Throw', note='Close.'),
     'Iron Body: Mecha Zangief and back': _w('Iron Body (Mecha Zangief)', note='The same command turns him back.'),
     'Siberian Blizzard (Mecha Zangief\'s hyper)': _w('Siberian Blizzard', note='Mecha Zangief only.'),
     'Vodka Fire': _w('Siberian Flame (Vodka Fire)', note='Mecha Zangief only.'),
     'Double Lariat': _w(input='2P (also in the air)'),
     'Quick Double Lariat': _w(input='2K')},
 2: {},
 4: {'Coffin Dance': _w('Coffin Drop', note='Also in the air.'), 'Coffin Fall': _w('Dance of the Coffins'),
     'Royal Judgement': _w('Pharaoh Judgment')},
 5: {'Kabe Hari Tsuki': _w('Wall Cling'), 'Warp': _w('Teleport'), 'Sp_formation_b_shot': _w(drop=True),
     'Excalibur (in the air)': _w('Excalibur')},
 6: {'Rapid Punches': _w('Optic Combo'), 'Running Neckbreaker': _w('Bum Rush'), 'A command throw': _w('Optic Crush', note='Close.')},
 7: {'Drill Claw': _w(input='stick direction + HP + LK (also in the air)'), 'Berserker Charge': _w(note='Called Berserker Mode in some move lists.')},
 8: {'Kocho-Gakure': _w('Butterfly Hide'), 'A leaping slash, LP then back and HK; not in the move list': _w('Leaping slash (hidden)', note='Not in the published move lists.')},
 9: {'Ice Beam, in the air': _w('Ice Beam (air)')},
 10: {'Screw Piledriver, Zangief\'s power': _w('Screw Piledriver (stolen, never runs)', note=DRAIN),
      'Ken\'s power: a leap forward and down': _w('Leap (stolen from Ken, never runs)', note=DRAIN),
      'Berserker Barrage, Wolverine\'s power': _w('Berserker Barrage (stolen, never runs)', note=DRAIN),
      'Cannon Spike, Cammy\'s power': _w('Cannon Spike (stolen, never runs)', note=DRAIN),
      'Shun Goku Satsu, Akuma\'s power': _w('Shun Goku Satsu (stolen, never runs)', note=DRAIN),
      'Goodnight Sugah': _w('Goodnight Sugar'),
      'Berserker Barrage X, Wolverine\'s power (team hyper)': _w('Berserker Barrage X (stolen, never runs)', note=DRAIN),
      'Shoryu-Reppa, Ken\'s power (team hyper)': _w('Shoryu-Reppa (stolen, never runs)', note=DRAIN)},
 11: {'Roll': _w('Cartwheel')},
 13: {'Gamma Charge, upward': _w('Gamma Charge (anti-air)')},
 14: {'Sp_gamma': _w('Launcher')},
 16: {'Kobun Launch': _w('Servbot Launcher'), 'King Kobun': _w('King Servbot'), 'A throw (assist)': _w('Throw'),
      'A kick (assist)': _w('Flamethrower kick'), 'Gustaff\'s fire (assist)': _w('Gustaff\'s fire')},
 17: {'The heal: vital back for the partner on the point (assist)': _w('Heal (herb)'),
      'Tyrant Escape|↓↙← + 2K': _w('Code T-002 (Tyrant)'), 'Tyrant Escape|↓↘→ + K': _w('Code T-002: shoot the Tyrant', input='↓↘→ + 2K (while the Tyrant is out)')},
 19: {'A throw that carries the opponent (assist)': _w('Chain Trap'), 'A power-up for the partner (assist)': _w('Strength Up (Mystic Orb)')},
 20: {'The assist\'s healing peach': _w('Fruit Gift (heal)'), 'Fuusetsu Zan': _w(note='Also in the air.')},
 21: {'Daichi no Kodomo (capture)': _w('Child of the Ground (grab)'), 'Daichi no Kodomo (punch/kick)': _w('Child of the Ground (ram)'),
      'Midori no Kanki': _w('Joy of Green'), 'Kaze no Sakebi': _w('Shout of the Wind'), 'Taiyou no Megumi': _w('Boon of the Sun'),
      'Shokubutsu no Okite': _w('Rule of the Plants'), 'A bite (assist)': _w('Fruit')},
 24: {'Launcher': _w(drop=True), 'Dash forward': _w(drop=True), 'Dash back': _w(drop=True)},
 25: {'Launcher': _w(drop=True), 'Dash forward': _w(drop=True), 'Dash back': _w(drop=True)},
 26: {'Launcher': _w(drop=True), 'Dash forward': _w(drop=True), 'Dash back': _w(drop=True)},
 28: {'Weapon Activation': _w('Item Attack'),
      'Summon power-up (Rockball, Leaf Shield, Tornado Hold)|↓↘→ + K': _w('Item Change: Rock Ball'),
      'Summon power-up (Rockball, Leaf Shield, Tornado Hold)|→↓↘ + K': _w('Item Change: Tornado Hold'),
      'Summon power-up (Rockball, Leaf Shield, Tornado Hold)|↓↙← + K': _w('Item Change: Leaf Shield'),
      'Hyper Mega Man': _w(note='Also in the air.')},
 29: {'Weapon Activation': _w('Item Attack'), 'Flowers': _w('Bouquet Toss'),
      'Summon power-up (Rockball, Leaf Shield, Tornado Hold)|↓↘→ + K': _w('Item Change: Rock Ball'),
      'Summon power-up (Rockball, Leaf Shield, Tornado Hold)|→↓↘ + K': _w('Item Change: Tornado Hold'),
      'Summon power-up (Rockball, Leaf Shield, Tornado Hold)|↓↙← + K': _w('Item Change: Leaf Shield')},
 30: {'Jigoku Guruma': _w(note='Close; a command throw.')},
 34: {'Shououken|→↓↘ + P': _w('Shououken (Dark Sakura)', note=DARK), 'Shououken in the air|→↓↘ + P (in the air)': _w('Shououken in the air (Dark Sakura)', note=DARK),
      'Hadouken|↓↘→ + P': _w('Hadouken (Dark Sakura)', note=DARK), 'Hadouken in the air|↓↘→ + P (in the air)': _w('Hadouken in the air (Dark Sakura)', note=DARK),
      'Midare Zakura|↓↘→ + 2K': _w('Midare Zakura (Dark Sakura)', note=DARK), 'Shinkuu Hadouken, dark form': _w('Shinkuu Hadouken (Dark Sakura)', note=DARK),
      'The change to and from the dark form (level 3)': _w('Dark Sakura mode', note='The same command changes her back.'),
      'Shun Goku Satsu': _w(input='LP, LP, →, LK, HP', note=DARK),
      'Ashura Senkuu forward': _w(note=DARK), 'Ashura Senkuu back': _w(note=DARK)},
 23: {'Psimitar': _w(note='Scimitar in the FAQ.'), 'Crackdown': _w(note='Plasma Rush in the FAQ.'), 'Psy-Charge': _w(note='Shock Therapy in the FAQ; close.')},
 36: {'Spiral Arrow': _w(note='Cannon Drill on the ground in the FAQ.'), 'Launcher': _w(note='The FAQ also gives ↘ + HP; the code checks HK only.')},
 37: {'The command throw': _w('Yoga Noogie', note='Close.'), 'Yoga Float': _w('Yoga Flight')},
 40: {'Crouching heavy punch launcher: the gamma assist and the gamma variable counter': _w('Launcher')},
 42: {'Typhoon': _w(note='The FAQ gives half-circle forward + P; the game\'s command table has ↓↘→ + K.'),
      'Double Typhoon': _w(note='The FAQ gives half-circle back + P; the game\'s command table has half-circle back + K.'),
      'Lightning Storm': _w(note='The FAQ gives half-circle back; the game\'s command table has half-circle forward.'),
      'Hail Storm': _w(note='Ice Storm in the FAQ, given as ↓↙← + 2K; the game\'s command table has ↓↙← + 2P.'),
      'Lightning Attack': _w(input='stick direction + HP + LK (in the air)'), 'Lightning Attack, as an assist': _w('Lightning Attack'),
      'Lightning Sphere (air)': _w('Lightning Sphere (Ball Lightning)')},
 43: {'Birdie': _w('Birdie Call'), 'Hyper Birdie': _w('Hyper Birdie Call'), 'Crouching heavy punch (gamma assist)': _w('Launcher')},
 44: {'Magnetic Forcefield: catches the one who hits it': _w('Magnetic Forcefield'), 'Crouching heavy punch (gamma assist)': _w('Launcher')},
 46: {'Smart Bomb': _w(input='HP + LK (← or → for range; also in the air)'), 'Shoulder Cannon, crouching': _w('Shoulder Cannon (low)')},
 47: {'Running Hyakuretsutou': _w(input='→ → (no button)'), 'Crouching heavy punch (gamma assist)': _w('Launcher'),
      'Bushin: a chain of after-images; its command is never checked': _w('Bushin (unused)'),
      'Toki-Hyo (LK, ice) and Toki-En (HK, fire)': _w('Touki: Mizu (LK, ice) and Honoo (HK, fire)'),
      'Toki-Rai (lightning element, hyper)': _w('Touki: Ikazuchi (lightning)')},
 48: {'Kuuchuu Carbonadium Coil (air, kick)|↓↘→ + P (in the air)': _w('Carbonadium Coil (air)'),
      'Kuuchuu Carbonadium Coil (air, kick)|↓↘→ + 2P (in the air)': _w('Carbonadium Coil, both punches (air)'),
      'Kuuchuu Carbonadium Coil (air, kick)|↓↘→ + K (in the air)': _w('Omega Strike (air)'),
      'Kuuchuu Carbonadium Coil (air, kick)|↓↘→ + 2K (in the air)': _w('Omega Strike, both kicks (air)'),
      'Burrowing Coil (gamma assist)': _w('Burrowing Coil')},
 49: {'Dancing Sword: the swords come out': _w('Dancing Swords'), 'Tsurugi Tobashi': _w('Sword Throw (Circle Throw, Expanding Circle, Six-Way Throw)'),
      'Teleport Dance': _w('Teleport'), 'Six-hand Grapple': _w('Spiral Catch', note='Close.'),
      'Metamorphose: the speed up, then a punch\'s hyper throw': _w('Metamorphosis'),
      'The swords out and fired at once (alpha and beta assist and counter)': _w('Dancing Swords'),
      'Standing heavy punch (gamma assist)': _w('Six-Armed Pummel (standing HP)')},
 50: {'Standing heavy kick (gamma assist and counter)': _w('Launcher')},
 51: {'Smart Bomb': _w(input='HP + LK (← or → for range; also in the air)'), 'Standing heavy kick (gamma assist and counter)': _w('Launcher')},
 52: {'Rocket Punch|→↓↘ + P': _w('Rocket Punch (upward)'), 'Rocket Punch|→↓↘ + P (in the air)': _w('Rocket Punch (upward, air)'),
      'Rocket Punch|↓↘→ + P (in the air)': _w('Rocket Punch (air)'), 'Standing heavy kick (beta assist and counter)': _w('Launcher')},
 53: {'The gamma assist\'s and counter\'s attack': _w('Launcher')},
 54: {'Death Sphere': _w('Bubble Trap'), 'Power Gem': _w('Gauntlet Power'), 'Soul Gem': _w('Gauntlet Soul'), 'Uppercut (assist)': _w('Launcher')},
 56: {'Commando Strike|↓↘→ + HP + LK': _w('Commando Strike (Hoover)'), 'Commando Strike|↓↘→ + K': _w('Commando Strike (Sho, Genity)')},
 57: {'Standing heavy punch (alpha assist)': _w('2-Claw Slash (standing HP)'), 'Standing heavy kick (beta assist)': _w('Launcher'),
      'Sliding Claw (gamma assist)': _w('Claw Slide'), 'Drill Claw': _w(input='stick direction + HP + LK (also in the air)')},
 58: {'Kobun Fire': _w('Fire Breath', note='Also in the air.'), 'Engo Kougeki, punch': _w('Call Servbot (punch)'), 'Engo Kougeki, kick': _w('Call Helibot (kick)'),
      'Bull Mover': _w('Mech Attack'), 'Paper Planes': _w('Paper Airplane'), 'King Kobun': _w('King Servbot')},
}

def apply_wiki(C, W):
    for m in C.moves:
        pre, rest = '', m['name']
        mm = re.match(r'^((?:Assist|Team hyper combo|Variable counter)[^:]*: )(.*)$', m['name'])
        if mm: pre, rest = mm.groups()
        w = W.get(f"{rest}|{m['input']}") or W.get(rest)
        if not w: continue
        if w.get('drop'):
            m['section'] = None; continue
        if w.get('name') and w['name'] != rest:
            m['note'] = (f"In the code: {rest}. " + m['note']).strip(); m['name'] = pre + w['name']
        if w.get('input') and not pre: m['input'] = w['input']
        if w.get('section'): m['section'] = w['section']
        if w.get('note'): m['note'] = (m['note'] + ' ' + w['note']).strip()
        m['source'] = 'code+wiki'
    C.moves = [m for m in C.moves if m['section']]
    if C.cid in CHECKED:
        for m in C.moves:
            if m['section'] in ('Special moves', 'Hyper combos', 'Team and assist') or m['name'] == 'Launcher' or (m['section'] == 'Movement' and m['sp'] is not None):
                if m['name'].startswith(('Tag in', 'Called as')): continue
                m['source'] = 'code+wiki'

# ---------------------------------------------------------------- main

def main():
    if len(sys.argv) < 2 or not os.path.isdir(os.path.join(sys.argv[1], 'src')):
        sys.exit(__doc__)
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    MS.setup(sys.argv[1])
    CMD_ATCK_SW[:] = read_cmd_atck(sys.argv[1])
    data = load_data()
    out = {}; report = []
    for cid, cname in data['index']:
        C = build_char(cid, data, WIKI)
        out[str(cid)] = C.moves
        report.append((cid, cname, len(C.moves), [f"{m['section']}: {m['name']}" for m in C.moves if not m['anims']]))
    path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'docs', 'move_list.js')
    head = '''/* Each character's arcade move list, with the animations the game plays for each move.
   GENERATED by tools/move_list.py: do not edit. Read from the NAOMI decompilation of Marvel vs.
   Capcom 2 (github.com/gibletto/mvc2-naomi-dc): the command tables and move routines in
   src/s_plXX.c, with the animation sequences of move_sequences.js; English names and the
   usual notation checked against public move lists (source "code+wiki"):
''' + ''.join(f'     {s}\n' for s in SOURCES) + '''
   MVC2_MOVE_LIST[character id] = [ {section, name, input, air, level, routine, sp, anims,
     seq, variants, source, note} ]
   section: Movement, Normals, Command normals, Throws, Special moves, Hyper combos,
     Team and assist, Other.
   input: ↓↘→ + P; P any punch, K any kick, 2P both punches, [←] → a charge; A1, A2 assists.
   air: done in the air only. level: bars a hyper combo needs (null otherwise).
   routine: the code that runs it; sp: its special move number (pl_sp_type) or null.
   anims: [group, animation] it plays, the first the one to show.
   seq: [section, index] of its sequence in MVC2_SEQUENCES, or null.
   variants: [{label, anims}] when the light (L) and heavy (H) buttons, ground and air, or
     hit and miss play different animations; null otherwise.
   Used by moves.html. */
window.MVC2_MOVE_LIST='''
    s = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    s = s.replace('},{"section"', '},\n{"section"').replace('],"', '],\n"')
    open(path, 'w', encoding='utf-8').write(head + s + ';\n')
    tot = sum(r[2] for r in report)
    print(f'{len(report)} characters, {tot} moves, {sum(len(r[3]) for r in report)} without an animation')
    for cid, cname, n, un in report:
        print(f'{cid:2d} {cname:18s} {n:3d}' + (f'  no animation: {"; ".join(un)}' if un else ''))

if __name__ == '__main__':
    main()
