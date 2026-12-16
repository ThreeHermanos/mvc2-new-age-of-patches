"""Which of each character's animations the game's code can play, for docs/moves.html.

  python tools/anim_audit.py PATH [OUT]

PATH is a checkout of the NAOMI decompilation of Marvel vs. Capcom 2
(git clone https://github.com/gibletto/mvc2-naomi-dc). Writes docs/anim_audit.js (or OUT).
No game data is read or written: only the decompilation's code.

Every call that sets an animation (pl_char_set, pl_char_set2, ef_char_set and the like) is
read, and the animation number it can pass is worked out: a number, a name for one, a sum
of a known range (the strength is 0 to 2), a value from a table in the code, or a value a
caller passes in. Calls are counted for the work they set:

  the character itself   its own file (src/s_plXX.c) and the engine code every character
                         shares (src/pl_act.c, pl_dm.c and the rest)
  its effect objects     the shots and after-images its code starts (src/plsYY_ZZ.c,
                         src/shlYY_ZZ.c), which copy its animation data (CHAR_PART_COPY)
  the opponent           a throw sets the thrown character's animation (group 16 and others)
                         in their data, so those count for every character

A number the reading cannot work out (a timer, a value kept from earlier) is listed with
its group, so an animation not found may still be played that way. The page adds what only
the animation data shows: entries that point at the same animation, and animations another
one continues into.
"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import move_sequences as M

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTERS = {'pl_char_set': (0, 1, 2), 'pl_char_set2': (0, 1, 2), 'ef_char_set': (0, 1, 2), 'ef_char_set2': (0, 1, 2)}
SELF = {'pl_w', 'dm_w', 'pl'}
EFFECT = {'ew', 'nw', 'w', 'ef_w', 'tw'}
OPP = {'em', 'em_w', 'catch_w', 'target_w'}
# fields whose values the game keeps in a known range
DOMAIN = {'atck_level': range(3), 'nml_no': range(3), 'atck_pk': range(2), 'pl_stance': range(3),
          'dm_dir': range(32),    # a direction in 32nds of a turn
          'pl_no': range(2)}      # player 1 or 2
INCLUDES = []
INT_TYPES = r'(?:Uint8|Sint8|Uint16|Sint16|Uint32|Sint32|int|char|short|unsigned|signed|u8|s8|u16|s16)'
CAP = 64

def text(e):
    """C text for an expression, for the notes"""
    if not isinstance(e, tuple): return str(e)
    k = e[0]
    if k == 'num': return str(int(e[1])) if float(e[1]).is_integer() else str(e[1])
    if k == 'id': return e[1]
    if k == 'mem': return text(e[1]) + ('->' if e[1][0] == 'id' else '.') + e[2]
    if k == 'index': return f'{text(e[1])}[{text(e[2])}]'
    if k == 'bin': return f'{text(e[2])} {e[1]} {text(e[3])}'
    if k == 'un': return e[1] + text(e[2])
    if k == 'cast': return text(e[1])
    if k == 'call': return text(e[1]) + '(' + ', '.join(text(a) for a in e[2]) + ')'
    if k == 'assign': return f'{text(e[2])} {e[1]} {text(e[3])}'
    if k == '?': return f'{text(e[1])} ? {text(e[2])} : {text(e[3])}'
    if k in ('pre', 'post'): return text(e[2]) + e[1] if k == 'post' else e[1] + text(e[2])
    return '…'

def walk(node, fn):
    if isinstance(node, tuple):
        fn(node)
        for x in node[1:]: walk(x, fn)
    elif isinstance(node, list):
        for x in node: walk(x, fn)

def root_name(e):
    """the work an expression names: pl_w, em, ew, pl_w->target_w ..."""
    while e and e[0] == 'cast': e = e[1]
    if not e: return None
    if e[0] == 'id': return e[1]
    if e[0] == 'mem': return e[2]
    return None

class Unit:
    """the code read for one character (or the shared engine): files, functions, callsites"""
    def __init__(self, files, defines):
        self.d = defines
        self.funcs = {}       # name -> (file, params, body)
        self.src = {}         # file -> source text (comments stripped)
        self.calls = {}       # callee -> [(file, caller, args)]
        self.errors = 0
        for f in files:
            s = open(f, encoding='utf-8', errors='replace').read()
            self.src[f] = M.strip_comments(s)
            fs, _ = M.parse_file(s, self.d)
            for n, (params, body) in fs.items():
                if body[0] == 'error': self.errors += 1
                self.funcs.setdefault(n, (f, params, body))
        self.fields = {}      # (file, var, field) -> [(fn, op, rhs)]: what the code stores in a field
        for n, (f, params, body) in self.funcs.items():
            def see(node, n=n, f=f):
                if node[0] == 'call' and node[1][0] == 'id':
                    self.calls.setdefault(node[1][1], []).append((f, n, node[2]))
                elif node[0] in ('assign', 'pre', 'post'):
                    lhs = node[2]
                    if lhs[0] == 'mem' and lhs[1][0] == 'id':
                        self.fields.setdefault((f, lhs[1][1], lhs[2]), []).append((n, node[1], node[3] if node[0] == 'assign' else None))
            walk(body, see)
        self.locals = {}; self.busy = set(); self.partial = False
        # struct layouts: typedef struct { Uint8 a, b ; Sint16 c ; } NAME ;  field names in order
        self.structs = {}
        texts = list(self.src.values()) + [M.strip_comments(open(h, encoding='utf-8', errors='replace').read()) for h in INCLUDES]
        for t in texts:
            for m in re.finditer(r'typedef\s+struct\s*\w*\s*\{([^{}]*)\}\s*(\w+)\s*;', t):
                names = []
                for decl in m.group(1).split(';'):
                    decl = decl.strip()
                    if not decl: continue
                    parts = re.sub(r'^\s*(?:const\s+)?\w+\s+', '', decl).split(',')
                    for p in parts:
                        nm = re.findall(r'(\w+)\s*(?:\[[^\]]*\])?\s*$', p.strip())
                        names.append(nm[0] if nm else '?')
                self.structs.setdefault(m.group(2), names)

    # ---- the values an expression can have: a set of ints, or None when unknown
    def vals(self, e, fn, depth=0):
        if depth > 6: return None
        k = e[0]
        if k == 'num':
            try: return {int(e[1])}
            except Exception: return None
        if k == 'id':
            n = e[1]
            if fn in self.funcs:
                f, params, body = self.funcs[fn]
                if n in params: return self.param_vals(fn, params.index(n), depth)
                loc = self.local_vals(fn, n, depth)
                if loc is not False: return loc
            if n in self.d and self.d[n] != e: return self.vals(self.d[n], fn, depth + 1)
            return None
        if k == 'cast': return self.vals(e[1], fn, depth)
        if k == 'mem':
            if e[2] in DOMAIN: return set(DOMAIN[e[2]])
            if e[1][0] == 'index' and e[1][1][0] == 'id' and fn in self.funcs:
                # tbl[...].field: that column of a table of structs (SonSon's pos_tbl[sub_type].no)
                v = self.struct_column(self.funcs[fn][0], e[1][1][1], e[2], depth)
                if v is not False: return v
            if e[2] == 'no' and e[1][0] == 'mem' and e[1][2] == 'b':
                # what this function stored there before setting it; else the animation
                # already playing (nothing new)
                return self.stores(fn, lambda l: l[0] == 'mem' and l[2] == 'no' and l[1][0] == 'mem' and l[1][2] == 'b', depth)
            if e[1][0] == 'id' and fn in self.funcs:
                v = self.struct_vals(e[1][1], e[2], fn, depth)
                if v is not False: return v
                return self.field_vals(self.funcs[fn][0], e[1][1], e[2], depth)
            return None
        if k == 'assign':
            if e[1] == '^=' and self.vals(e[3], fn, depth + 1) == {1}: return {0, 1}
            if e[1] == '=': return self.vals(e[3], fn, depth + 1)
            return None
        if k == '?':
            a, b = self.vals(e[2], fn, depth + 1), self.vals(e[3], fn, depth + 1)
            return None if a is None or b is None else a | b
        if k == 'un':
            v = self.vals(e[2], fn, depth + 1)
            if v is None: return None
            if e[1] == '-': return {-x for x in v}
            if e[1] == '+': return v
            return None
        if k == 'bin':
            op = e[1]
            b = self.vals(e[3], fn, depth + 1)
            if op in ('&', '%') and b and len(b) == 1:
                m = next(iter(b))
                a = self.vals(e[2], fn, depth + 1)
                if a is None:
                    if op == '&' and m > 0 and bin(m).count('1') <= 6:
                        bits = [1 << k for k in range(m.bit_length()) if m >> k & 1]
                        out = {0}
                        for b_ in bits: out |= {x | b_ for x in out}
                        return out
                    top = m if op == '&' else m - 1
                    return set(range(top + 1)) if 0 <= top < CAP else None
                return {(x & m) if op == '&' else (x % m) for x in a} if m else None
            a = self.vals(e[2], fn, depth + 1)
            if a is None or b is None: return None
            out = set()
            for x in a:
                for y in b:
                    try:
                        out.add({'+': x + y, '-': x - y, '*': x * y, '<<': x << y, '>>': x >> y, '|': x | y,
                                 '^': x ^ y, '&': x & y, '/': x // y if y else 0}[op])
                    except (KeyError, ValueError): return None
            return out if len(out) <= CAP else None
        if k == 'index':
            if e[1][0] == 'id' and fn in self.funcs and self.local_vals(fn, e[1][1], depth) is not False:
                nm = e[1][1]
                # a static table declared in the function (Bison's pls26_00_tbl[] = { 8, 8, 9, 10 })
                if self.local_table(fn, nm): return self.table_vals(e, fn, depth)
                # a pointer to a row of a table (anm = pls1f_00_anm_tbl[no] ; ... anm[0])
                row = self.row_vals(fn, nm, e[2], depth)
                if row is not False: return row
                # an element of a local array: what the function stores in it; nothing stored
                # is a number not worked out, not an animation never set
                v = self.stores(fn, lambda l: l[0] == 'index' and l[1] == ('id', nm), depth)
                return v or None
            return self.table_vals(e, fn, depth)
        return None

    def stores(self, fn, match, depth):
        """the values the function assigns to places match() picks; a value it cannot work out
        is noted (self.partial) and left out"""
        if fn not in self.funcs: return set()
        out = set(); later = []
        def see(node):
            if node[0] == 'assign' and match(node[2]):
                if node[1] == '=':
                    v = self.vals(node[3], fn, depth + 1)
                    if v is None: self.partial = True
                    else: out.update(v)
                else: later.append((node[1][:-1], node[3]))
            elif node[0] in ('pre', 'post') and match(node[2]):
                later.append((node[1][0], ('num', 1)))
        walk(self.funcs[fn][2], see)
        return self.compound(out, later, fn, depth)

    def compound(self, out, later, fn, depth):
        """+= 2, ++, |= 4 ...: each may or may not have happened"""
        for op, rhs in later:
            k = self.vals(rhs, fn, depth + 1)
            if not k or len(k) != 1 or op not in ('+', '-', '|', '^', '&'):
                self.partial = True; continue
            k = next(iter(k))
            out |= {{'+': x + k, '-': x - k, '|': x | k, '^': x ^ k, '&': x & k}[op] for x in out}
        return out

    def field_vals(self, f, var, field, depth):
        """var->field: every value the file's code stores there (a count up or down: unknown)"""
        key = (f, var, field)
        if key in self.busy: return None
        stores = self.fields.get(key)
        if not stores: return None
        self.busy.add(key)
        try:
            out = set()
            for fn, op, rhs in stores:
                if op == '=':
                    v = self.vals(rhs, fn, depth + 1)
                elif op == '^=' and rhs is not None and self.vals(rhs, fn, depth + 1) == {1}:
                    v = {0, 1}
                else:
                    v = None
                if v is None: return None
                out |= v
            return out if len(out) <= CAP else None
        finally:
            self.busy.discard(key)

    def struct_vals(self, var, field, fn, depth):
        """p->field where p = &table[...] (or table + ...): that column of the table; False if p is not such"""
        f, params, body = self.funcs[fn]
        src = []
        def see(node):
            if node[0] == 'assign' and node[1] == '=' and node[2] == ('id', var): src.append(node[3])
            if node[0] == 'decl':
                for n, init in node[1]:
                    if n == var and init is not None and init[0] not in ('list', 'table', 'struct'): src.append(init)
        walk(body, see)
        if not src: return False
        out = set()
        for a in src:
            while a[0] in ('un', 'cast', 'bin', 'index') and a[0] != 'id':
                a = a[2] if a[0] == 'un' else a[1]
            if a[0] != 'id': return False
            v = self.struct_column(f, a[1], field, depth)
            if v is False: return None
            if v is None: return None
            out |= v
        return out

    def struct_column(self, f, tname, field, depth):
        """every value of one field in a table of structs (TYPE tname[] = { { ... }, ... });
        False when tname is not such a table in the file"""
        m = re.search(r'\b(\w+)\s+' + re.escape(tname) + r'\s*(?:\[[^\]]*\]\s*)+=\s*\{', self.src[f])
        if not m or m.group(1) not in self.structs: return False
        names = self.structs[m.group(1)]
        if field not in names: return None
        col = names.index(field)
        i = m.end(); d = 1; start = i
        while d and i < len(self.src[f]):
            d += {'{': 1, '}': -1}.get(self.src[f][i], 0); i += 1
        out = set()
        for row in re.findall(r'\{([^{}]*)\}', self.src[f][start:i - 1]):
            items = [x.strip() for x in row.split(',') if x.strip()]
            if len(items) != len(names): return None
            try:
                v = self.vals(M.P(M.tokenize(items[col])).expr(), None, depth + 1)
            except Exception:
                return None
            if v is None: return None
            out |= v
        return out

    def local_table(self, fn, name):
        """whether the function declares name as a table with its values (static Uint8 t[] = {...})"""
        found = [False]
        def see(node):
            if node[0] == 'decl':
                for n, init in node[1]:
                    if n == name and init is not None and init[0] in ('list', 'table'): found[0] = True
        walk(self.funcs[fn][2], see)
        return found[0]

    def row_vals(self, fn, name, ix, depth):
        """p[k] where the function sets p = tbl[...] and tbl is a table of rows (Uint8 tbl[62][2]):
        column k of every row; False when p is not set so"""
        f, params, body = self.funcs[fn]
        src = []
        def see(node):
            if node[0] == 'assign' and node[1] == '=' and node[2] == ('id', name): src.append(node[3])
            if node[0] == 'decl':
                for n, init in node[1]:
                    if n == name and init is not None and init[0] not in ('list', 'table', 'struct'): src.append(init)
        walk(body, see)
        if not src: return False
        ks = self.vals(ix, fn, depth + 1)
        if not ks: return None
        out = set()
        for a in src:
            while a[0] in ('cast', 'un') and a[0] != 'id': a = a[1] if a[0] == 'cast' else a[2]
            if a[0] != 'index' or a[1][0] != 'id': return False
            t = a[1][1]
            m = re.search(r'\b' + re.escape(t) + r'\s*\[[^\]]*\]\s*\[\s*(\d+)\s*\]\s*=\s*\{', self.src[f])
            if not m: return None
            w = int(m.group(1))
            seq = self.leaves(t, f, fn, depth, ordered=True)
            if not seq or len(seq) % w: return None
            for k in ks:
                if not 0 <= k < w: return None
                out |= set(seq[k::w])
        return out

    def param_vals(self, fn, ix, depth):
        out = set()
        sites = self.calls.get(fn, [])
        if not sites: return None
        for f, caller, args in sites:
            if ix >= len(args): return None
            v = self.vals(args[ix], caller, depth + 1)
            if v is None: return None
            out |= v
        return out

    def local_vals(self, fn, name, depth):
        """values given to a local in its function; False when it is not a local"""
        key = (fn, name)
        if key in self.locals: return self.locals[key]
        self.locals[key] = None      # a loop through itself: unknown
        f, params, body = self.funcs[fn]
        found = [False]; out = set(); bad = [False]; loops = {}
        def see(node):
            if node[0] == 'decl':
                for n, init in node[1]:
                    if n == name:
                        found[0] = True
                        if init is not None and init[0] not in ('list', 'table', 'struct'):
                            v = self.vals(init, fn, depth + 1)
                            if v is None: bad[0] = True
                            else: out.update(v)
            elif node[0] == 'for':
                a, c = node[1], node[2]
                if a and a[0] == 'expr': a = a[1]
                if a and a[0] == 'assign' and a[2] == ('id', name) and c and c[0] == 'bin' and c[2] == ('id', name) and c[1] in ('<', '<='):
                    lo, hi = self.vals(a[3], fn, depth + 1), self.vals(c[3], fn, depth + 1)
                    if lo and hi:
                        top = max(hi) - (c[1] == '<')
                        if top - min(lo) < CAP:
                            loops[id(a)] = True; out.update(range(min(lo), top + 1)); return
                    bad[0] = True
            elif node[0] == 'assign' and node[2] == ('id', name) and id(node) not in loops:
                if node[1] == '=':
                    v = self.vals(node[3], fn, depth + 1)
                    if v is None: bad[0] = True
                    else: out.update(v)
                elif node[1] == '^=' and self.vals(node[3], fn, depth + 1) == {1}: out.update({0, 1})
                else: later.append((node[1][:-1], node[3]))
            elif node[0] in ('pre', 'post') and node[2] == ('id', name):
                later.append((node[1][0], ('num', 1)))   # a loop counter's range comes from the for
        later = []
        walk(body, see)
        if not loops and found[0] and not bad[0]:
            was = self.partial; self.partial = False
            out = self.compound(out, later, fn, depth)
            if self.partial: bad[0] = True
            self.partial = was
        r = False if not found[0] else (None if bad[0] else out)
        self.locals[key] = r
        return r

    def table_vals(self, e, fn, depth):
        """tbl[...]: every whole number in the table's initialiser (in the function, else the file)"""
        base = e
        while base[0] == 'index': base = base[1]
        if base[0] != 'id': return None
        name = base[1]
        if fn in self.funcs:
            f, params, body = self.funcs[fn]
            if name in params:
                # a table passed in: what the callers pass
                out = set()
                for cf, caller, args in self.calls.get(fn, []):
                    ix = params.index(name)
                    if ix >= len(args): return None
                    a = args[ix]
                    while a[0] in ('un', 'bin', 'index', 'cast') and a[0] != 'id':
                        a = a[2] if a[0] == 'un' else a[1]
                    if a[0] != 'id': return None
                    v = self.leaves(a[1], cf, caller, depth)
                    if v is None: return None
                    out |= v
                return out
            return self.leaves(name, f, fn, depth)
        return None

    def leaves(self, name, f, fn, depth, ordered=False):
        src = self.src[f]
        m = None
        if fn in self.funcs:
            # the function's own text first
            fm = re.search(r'\b' + re.escape(fn) + r'\s*\([^;{}]*\)\s*\{', src)
            if fm:
                m = re.search(INT_TYPES + r'\s+' + re.escape(name) + r'\s*(?:\[[^\]]*\]\s*)+=\s*\{', src[fm.end():])
                if m: m = (fm.end() + m.start(), fm.end() + m.end())
        if not m:
            mm = re.search(INT_TYPES + r'\s+' + re.escape(name) + r'\s*(?:\[[^\]]*\]\s*)+=\s*\{', src)
            if not mm: return None
            m = (mm.start(), mm.end())
        i = m[1]; depth_b = 1
        while depth_b and i < len(src):
            depth_b += {'{': 1, '}': -1}.get(src[i], 0); i += 1
        out = set(); seq = []
        for item in re.split(r'[{},]', src[m[1]:i - 1]):
            item = item.strip()
            if not item: continue
            try:
                v = self.vals(M.P(M.tokenize(item)).expr(), None, depth + 1)
            except Exception:
                return None
            if v is None or (ordered and len(v) != 1): return None
            out |= v; seq.append(next(iter(v)) if ordered else None)
        if ordered: return seq
        return out if len(out) <= 255 else None

    def zipped(self, g, i, fn):
        """pl_char_set( pl_w, char_group[no], char_no[no] ): two tables read at the same place
        give pairs, not every group with every number"""
        if not (g[0] == 'index' and i[0] == 'index' and g[1][0] == 'id' and i[1][0] == 'id' and g[2] == i[2]): return None
        if fn not in self.funcs: return None
        f = self.funcs[fn][0]
        a = self.leaves(g[1][1], f, fn, 0, ordered=True); b = self.leaves(i[1][1], f, fn, 0, ordered=True)
        if not a or not b or len(a) != len(b): return None
        ix = self.vals(g[2], fn)
        keep = range(len(a)) if ix is None else [k for k in ix if 0 <= k < len(a)]
        return [(a[k], b[k]) for k in keep]

    # ---- char_no.b.grp / .b.no stored by hand, along each path through the function
    def pairs(self, fn):
        """[(group values or None, number values or None, whose)] for each store to char_no.b.no,
        with the group stored last on the way there. A number stored before any group on its
        path waits for the group stored next, before the next animation set (Captain America's
        wins: b.no = 7 ... b.grp = Char_Win ; pl_char_set( pl_w, b.grp, b.no ))"""
        out = []
        isf = lambda l, fld: l[0] == 'mem' and l[2] == fld and l[1][0] == 'mem' and l[1][2] == 'b'
        def owner(l):
            w = root_name(l[1][1]); return 'self' if w in SELF else 'effect' if w in EFFECT else 'opp' if w in OPP else 'self'
        # cur: (group values or None, whose, numbers waiting for a group) or None
        def expr(e, cur):
            if not isinstance(e, tuple): return cur
            if e[0] == 'assign' and e[1] == '=':
                cur = expr(e[3], cur)
                if isf(e[2], 'grp'):
                    g = self.vals(e[3], fn)
                    for v, w in (cur[2] if cur else ()):
                        out.append((g, v, w))
                    return (g, owner(e[2]), ())
                if isf(e[2], 'no'):
                    v = self.vals(e[3], fn)
                    out.append((cur[0] if cur else None, v, owner(e[2])))
                    if not cur or cur[0] is None:
                        return (None, cur[1] if cur else None, (cur[2] if cur else ()) + ((v, owner(e[2])),))
                return cur
            for x in e[1:]:
                if isinstance(x, tuple): cur = expr(x, cur)
                elif isinstance(x, list):
                    for y in x: cur = expr(y, cur)
            if e[0] == 'call' and e[1][0] == 'id' and e[1][1] in SETTERS and cur and cur[2]:
                cur = (cur[0], cur[1], ())       # set: the numbers waiting are used up
            return cur
        def join(a, b):
            if a is None or b is None: return a or b
            pend = a[2] + tuple(x for x in b[2] if x not in a[2])
            if a[0] is None or b[0] is None: return (a[0] if b[0] is None else b[0], a[1] or b[1], pend)
            return (a[0] | b[0], a[1], pend)
        def st(node, cur):
            if not isinstance(node, tuple) or not node: return cur
            k = node[0]
            if k == 'block':
                for x in node[1]: cur = st(x, cur)
                return cur
            if k == 'if':
                cur = expr(node[1], cur)
                return join(st(node[2], cur), st(node[3], cur) if node[3] else cur)
            if k == 'switch':
                cur = expr(node[1], cur); start = cur; ends = [] if node[4] is not None else [cur]
                starts = {ix for _, ix in node[3]} | ({node[4]} if node[4] is not None else set())
                c = start
                for ix, x in enumerate(node[2]):
                    if ix in starts: ends.append(c); c = start
                    c = st(x, c)
                ends.append(c)
                r = ends[0]
                for e in ends[1:]: r = join(r, e)
                return r
            if k in ('while', 'for', 'do'):
                body = node[2] if k == 'while' else node[4] if k == 'for' else node[1]
                return join(cur, st(body, cur))
            if k in ('expr', 'return'):
                return expr(node[1], cur) if node[1] is not None else cur
            if k == 'decl':
                for n, init in node[1]:
                    if init is not None and init[0] != 'struct': cur = expr(init, cur)
                return cur
            return cur
        st(self.funcs[fn][2], None)
        return out

    # ---- every animation set
    def sets(self):
        """[(whose, group values, number values, where, number text, group text)]"""
        out = []
        self._sets_parsed(out)
        # functions the small parser could not read: their calls with plain numbers, by text
        for f, t in self.src.items():
            heads = [(m.start(), m.group(1)) for m in M.FUNC.finditer(t)]
            for m in re.finditer(r'\b((?:pl|ef)_char_set2?)\s*\(\s*([\w>\-.]+)\s*,\s*(\w+)\s*,\s*([\w ]+?)\s*[,)]', t):
                fn = ([h for h in heads if h[0] < m.start()] or [(0, '?')])[-1][1]
                if fn in SETTERS or (fn in self.funcs and self.funcs[fn][2][0] != 'error'): continue
                who = re.split(r'->|\.', m.group(2))[-1]
                whose = 'self' if who in SELF else 'effect' if who in EFFECT else 'opp' if who in OPP else None
                if whose is None: continue
                try:
                    gv = self.vals(M.P(M.tokenize(m.group(3))).expr(), None); iv = self.vals(M.P(M.tokenize(m.group(4))).expr(), None)
                except Exception:
                    continue
                if gv and iv: out.append((whose, gv, iv, f'{os.path.basename(f)} {fn}', m.group(4), m.group(3)))
        return out

    def _sets_parsed(self, out):
        for n, (f, params, body) in self.funcs.items():
            if n in SETTERS: continue        # the setters themselves
            grp_assign = []; no_assign = []
            def see(node, n=n, f=f):
                if node[0] == 'call' and node[1][0] == 'id' and node[1][1] in SETTERS and len(node[2]) >= 3:
                    w, g, i = (node[2][k] for k in SETTERS[node[1][1]])
                    who = root_name(w)
                    whose = 'self' if who in SELF else 'effect' if who in EFFECT else 'opp' if who in OPP else None
                    if node[1][1].startswith('ef_'): whose = 'effect' if who not in SELF else 'self'
                    if whose is None: return
                    z = self.zipped(g, i, n)
                    if z is not None:
                        for gg, ii in z: out.append((whose, {gg}, {ii}, f'{os.path.basename(f)} {n}', text(i), text(g)))
                        return
                    self.partial = False
                    gv = self.vals(g, n); iv = self.vals(i, n)
                    out.append((whose, gv, iv, f'{os.path.basename(f)} {n}', text(i), text(g)))
                    if self.partial and gv is not None:
                        out.append((whose, gv, None, f'{os.path.basename(f)} {n}', text(i) + ' (also a value not worked out)', text(g)))
                elif node[0] == 'assign' and node[1] == '=' and node[2][0] == 'mem' and node[2][1][0] == 'mem' and node[2][1][2] == 'b':
                    (grp_assign if node[2][2] == 'grp' else no_assign if node[2][2] == 'no' else []).append(node)
            walk(body, see)
            # pl_w->char_no.b.grp = G ; pl_w->char_no.b.no = N ; then a set (or the move code's own
            # pl_char_set( pl_w, pl_w->char_no.b.grp, pl_w->char_no.b.no )): each pair on its path
            if grp_assign or no_assign:
                for gv, iv, whose in self.pairs(n):
                    if gv is None: continue          # the group already playing: its number is checked there
                    out.append((whose, gv, iv, f'{os.path.basename(f)} {n}', 'char_no.b.no', 'char_no.b.grp'))

def started_by_engine(src, defs):
    """effects the shared code starts for one character: case PL_RYU : pls00_00_set( pl_w ) ;"""
    out = {}
    for f in glob.glob(os.path.join(src, '*.c')):
        if re.match(r'(s_pl|pls|shl)[0-9a-f]{2}', os.path.basename(f)): continue
        t = M.strip_comments(open(f, encoding='utf-8', errors='replace').read())
        for m in re.finditer(r'case\s+(PL_\w+)\s*:(.*?)(?=case\s|default\s*:|\}\s*\n)', t, re.S):
            e = defs.get(m.group(1))
            if not e or e[0] != 'num': continue
            for name in re.findall(r'\b((?:pls|shl)[0-9a-f]{2}_[0-9a-f]{2}\w*)\s*\(', m.group(2)):
                out.setdefault(int(e[1]), set()).add(name)
    return out

def char_files(src, cid, index, extra=()):
    """the character's file and the effect files its code starts, and theirs, and so on"""
    first = os.path.join(src, f's_pl{cid:02x}.c')
    files = [first]; seen = {first}
    for name in extra:
        f = index.get(name)
        if f and f not in seen: seen.add(f); files.append(f)
    i = 0
    while i < len(files):
        s = open(files[i], encoding='utf-8', errors='replace').read()
        for name in set(re.findall(r'\b((?:pls|shl)[0-9a-f]{2}_[0-9a-f]{2}\w*)', M.strip_comments(s))):
            f = index.get(name)
            if f and f not in seen: seen.add(f); files.append(f)
        i += 1
    return files

def main():
    if len(sys.argv) < 2 or not os.path.isdir(os.path.join(sys.argv[1], 'src')):
        sys.exit(__doc__)
    path = sys.argv[1]; src = os.path.join(path, 'src')
    defs = M.load_defines(glob.glob(os.path.join(path, 'include', '*.h')))
    INCLUDES[:] = glob.glob(os.path.join(path, 'include', '*.h'))
    allc = sorted(glob.glob(os.path.join(src, '*.c')))
    is_char = lambda f: re.match(r'(s_pl|pls|shl)[0-9a-f]{2}', os.path.basename(f))
    shared_files = [f for f in allc if not is_char(f) and re.search(r'\b(pl|ef)_char_set2?\s*\(', open(f, encoding='utf-8', errors='replace').read())]
    index = {}
    for f in allc:
        if re.match(r'(pls|shl)', os.path.basename(f)):
            for m in M.FUNC.finditer(M.strip_comments(open(f, encoding='utf-8', errors='replace').read())):
                index.setdefault(m.group(1), f)

    engine_starts = started_by_engine(src, defs)

    def collect(sets, into, unknown, keep):
        for whose, gv, iv, where, itext, gtext in sets:
            if whose not in keep: continue
            tgt = keep[whose]
            if gv is None and itext.endswith('char_no.b.no'): continue   # the same animation again
            if gv is None:
                unknown.append({'g': None, 'where': where, 'expr': f'group {gtext}, animation {itext}', 'who': whose}); continue
            for g in gv:
                if not 0 <= g < 32: continue
                if iv is None:
                    unknown.append({'g': g, 'where': where, 'expr': itext, 'who': whose}); continue
                for i in iv:
                    if 0 <= i < 256:
                        lst = into.setdefault(tgt, {}).setdefault(str(g), {}).setdefault(str(i), [])
                        if where not in lst and len(lst) < 4: lst.append(where)

    out = {'shared': {}, 'opp': {}, 'chars': {}, 'unknown': {'shared': []}, 'counts': {}}
    U = Unit(shared_files, dict(defs))
    sh = {}; collect(U.sets(), sh, out['unknown']['shared'], {'self': 'self', 'opp': 'opp'})
    out['shared'] = sh.get('self', {}); opp = sh.get('opp', {})
    errors = U.errors
    for cid in range(59):
        d = dict(defs)
        dp = os.path.join(path, 'include', f'pl{cid:02x}_def.h')
        if os.path.exists(dp):
            for m in re.finditer(r'#define\s+(\w+)\s+([^\n]+)', M.strip_comments(open(dp, encoding='utf-8', errors='replace').read())):
                M.add_define(d, m.group(1), m.group(2))
        files = char_files(src, cid, index, engine_starts.get(cid, ()))
        U = Unit(files, d); errors += U.errors
        got = {}; unk = []
        collect(U.sets(), got, unk, {'self': 'self', 'effect': 'effect', 'opp': 'opp'})
        for g, ix in got.get('opp', {}).items():
            for i, w in ix.items():
                lst = opp.setdefault(g, {}).setdefault(i, [])
                if len(lst) < 4: lst.extend(x for x in w if x not in lst)
        out['chars'][str(cid)] = {'self': got.get('self', {}), 'effect': got.get('effect', {}),
                                  'files': [os.path.basename(f) for f in files]}
        out['unknown'][str(cid)] = [u for u in unk if u['who'] != 'opp']
        out['unknown']['shared'] += [u for u in unk if u['who'] == 'opp' and u not in out['unknown']['shared']]
    out['opp'] = opp
    dest = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'docs', 'anim_audit.js')
    head = '''/* Which animations the game's code can play, by character. GENERATED by tools/anim_audit.py
   from the NAOMI decompilation of Marvel vs. Capcom 2 (github.com/gibletto/mvc2-naomi-dc):
   every pl_char_set() and the like, with the animation numbers it can pass.

   MVC2_ANIM_AUDIT = {
     shared: {group: {animation: [where]}}   the engine code every character runs
     opp:    {group: {animation: [where]}}   set on the opponent (a throw's victim): every character
     chars:  {id: {self: {...}, effect: {...}, files: [...]}}   its own code; its effect objects
     unknown: {id or 'shared': [{g, where, expr}]}   numbers the reading could not work out
   }
   Used by moves.html, which adds shared entries and continuations from the animation data. */
window.MVC2_ANIM_AUDIT='''
    with open(dest, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(head + json.dumps(out, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + ';\n')
    nun = sum(len(v) for v in out['unknown'].values())
    print(f'{len(shared_files)} shared files, {errors} functions not parsed, {nun} numbers not worked out -> {dest}')

if __name__ == '__main__':
    main()
