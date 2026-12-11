"""Which animations each character's moves play one after another, for docs/moves.html.

  python tools/move_sequences.py PATH [OUT]

PATH is a checkout of the NAOMI decompilation of Marvel vs. Capcom 2
(git clone https://github.com/gibletto/mvc2-naomi-dc), whose character code (src/s_plXX.c)
matches the Dreamcast game's. Writes docs/move_sequences.js (or OUT). No game data is read
or written: only the decompilation's code.

The animation data links an animation only to its own loop; the move code picks what comes
next. So this parses each character's C (a small parser for what those files use) and runs
each move's state routines, frame by frame, recording every pl_char_set(). What only a
match decides comes from a scenario and a phase:

  phase A  the animation is still playing; its events (cg_type) have happened
  phase B  the animation has ended (pl_char_move() returns -1)
  phase C  ended, and the character has landed (position and speed checks are true)

Each frame tries A, then B if nothing that matters changed, then C. The scenario gives the
strength (L, M, H), ground or air, hit, blocked or missed, a wall ahead, and a button
pressed; only the ones the move's code reads are tried, and each different sequence becomes
a variant labelled by the cases that give it. Moves the code plays as one animation (their
steps are the animation's own events) have no sequence. Throws, whose hold states the
animation picks, list the animations their routines set, in order.

Limits: an animation ends as soon as it starts, so a timer that repeats an animation shows
it once; a move that waits for something outside its code (a projectile, a value set
elsewhere) stops there. Hand-read corrections go in docs/move_sequences_hand.js.
"""
import glob, itertools, json, os, re, sys

sys.setrecursionlimit(5000)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ================================================================ C parser

# ---------------------------------------------------------------- tokens
TOK = re.compile(r'''
 (?P<ws>\s+)
|(?P<num>0[xX][0-9a-fA-F]+[uUlL]*|\d+\.\d*(?:[eE][-+]?\d+)?[fF]?|\.\d+[fF]?|\d+[uUlLfF]*)
|(?P<id>[A-Za-z_]\w*)
|(?P<str>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
|(?P<op><<=|>>=|->|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=|[-+*/%&|^!~<>=?:;,.(){}\[\]])
''', re.X)

def strip_comments(s):
    s = re.sub(r'/\*.*?\*/', lambda m: ' ' * 0 + '\n' * m.group(0).count('\n'), s, flags=re.S)
    s = re.sub(r'//[^\n]*', '', s)
    return s

def tokenize(s):
    out = []
    for m in TOK.finditer(s):
        k = m.lastgroup
        if k == 'ws':
            continue
        out.append((k, m.group(k)))
    return out

def num(t):
    t = t.rstrip('uUlL')
    if t[:2].lower() == '0x':
        return int(t, 16)
    if re.search(r'[.eE]', t) or t.endswith(('f', 'F')):
        return float(t.rstrip('fF'))
    return int(t)

# ---------------------------------------------------------------- parser
TYPEISH = {'int', 'char', 'short', 'long', 'float', 'double', 'void', 'unsigned', 'signed',
           'static', 'const', 'struct', 'register', 'volatile'}

class P:
    def __init__(self, toks):
        self.t = toks; self.i = 0
    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else ('eof', '')
    def v(self, k=0): return self.peek(k)[1]
    def eat(self, val=None):
        tok = self.peek()
        if val is not None and tok[1] != val:
            raise SyntaxError(f'want {val!r} got {tok[1]!r} at {self.i}: ' + ' '.join(x[1] for x in self.t[max(0,self.i-8):self.i+8]))
        self.i += 1
        return tok

    # ---- statements
    def block(self):
        self.eat('{'); out = []
        while self.v() != '}':
            out.append(self.stmt())
        self.eat('}')
        return ('block', out)

    def is_decl(self):
        a, b = self.peek(), self.peek(1)
        if a[0] != 'id':
            return False
        if a[1] in TYPEISH:
            return True
        if a[1] in ('return', 'if', 'else', 'while', 'for', 'do', 'switch', 'case', 'default', 'break', 'continue', 'goto', 'sizeof'):
            return False
        if b[0] == 'id':
            return True
        if b[1] == '*' and self.peek(2)[0] == 'id' and self.v(3) in ('=', ';', ',', '['):
            return True
        return False

    def stmt(self):
        v = self.v()
        if v == '{':
            return self.block()
        if v == ';':
            self.eat(); return ('block', [])
        if v == 'if':
            self.eat(); self.eat('('); c = self.expr(); self.eat(')')
            th = self.stmt(); el = None
            if self.v() == 'else':
                self.eat(); el = self.stmt()
            return ('if', c, th, el)
        if v == 'switch':
            self.eat(); self.eat('('); e = self.expr(); self.eat(')')
            self.eat('{'); body = []; labels = {}; dflt = None
            while self.v() != '}':
                if self.v() == 'case':
                    self.eat(); ce = self.cond(); self.eat(':')
                    labels.setdefault(('case', ce), len(body))
                    body.append(('nop',))
                elif self.v() == 'default':
                    self.eat(); self.eat(':'); dflt = len(body); body.append(('nop',))
                else:
                    body.append(self.stmt())
            self.eat('}')
            return ('switch', e, body, [(ce, ix) for (_, ce), ix in labels.items()], dflt)
        if v == 'while':
            self.eat(); self.eat('('); c = self.expr(); self.eat(')')
            return ('while', c, self.stmt())
        if v == 'do':
            self.eat(); b = self.stmt(); self.eat('while'); self.eat('('); c = self.expr(); self.eat(')'); self.eat(';')
            return ('do', b, c)
        if v == 'for':
            self.eat(); self.eat('(')
            a = None if self.v() == ';' else self.expr(); self.eat(';')
            c = None if self.v() == ';' else self.expr(); self.eat(';')
            s = None if self.v() == ')' else self.expr(); self.eat(')')
            return ('for', a, c, s, self.stmt())
        if v == 'return':
            self.eat(); e = None if self.v() == ';' else self.expr(); self.eat(';')
            return ('return', e)
        if v in ('break', 'continue'):
            self.eat(); self.eat(';'); return (v,)
        if v == 'goto':
            self.eat(); n = self.eat()[1]; self.eat(';'); return ('goto', n)
        if self.peek()[0] == 'id' and self.v(1) == ':' and v not in ('default',):
            self.eat(); self.eat(':'); return ('label', v)
        if self.is_decl():
            return self.decl()
        e = self.expr(); self.eat(';')
        return ('expr', e)

    def decl(self):
        # function-pointer table:  static void ( *name[] )( ... ) = { a, b } ;
        start = self.i
        depth = 0; j = self.i
        while True:
            t = self.t[j][1]
            if t in '([{': depth += 1
            elif t in ')]}': depth -= 1
            elif t in ('=', ';') and depth == 0: break
            j += 1
        head = [x[1] for x in self.t[self.i:j]]
        m = None
        if '(' in head and len(head) > 3:
            # ( * name [ ... ] )
            for k in range(len(head) - 2):
                if head[k] == '(' and head[k + 1] == '*' and re.match(r'\w+$', head[k + 2]):
                    m = head[k + 2]; break
        out = []
        if m:
            self.i = j
            init = None
            if self.v() == '=':
                self.eat(); init = self.init_list()
            self.eat(';')
            return ('decl', [(m, ('table', init))])
        # ordinary:  type [*] name [= expr] {, [*] name [= expr]} ;
        while self.peek()[0] == 'id' and (self.v() in TYPEISH or self.peek(1)[0] == 'id' or self.v(1) == '*'):
            if self.v(1) in ('=', ';', ',', '['):
                break
            self.eat()
        while True:
            while self.v() == '*': self.eat()
            name = self.eat()[1]
            dims = 0
            while self.v() == '[':
                self.eat()
                if self.v() != ']': self.expr()
                self.eat(']'); dims += 1
            init = None
            if self.v() == '=':
                self.eat()
                init = ('list', self.init_list()) if self.v() == '{' else self.assign()
            out.append((name, init))
            if self.v() == ',':
                self.eat(); continue
            break
        self.eat(';')
        return ('decl', out)

    def init_list(self):
        self.eat('{'); items = []
        while self.v() != '}':
            if self.v() == '{':
                items.append(('list', self.init_list()))
            else:
                items.append(self.assign())
            if self.v() == ',': self.eat()
        self.eat('}')
        return items

    # ---- expressions (precedence climbing)
    def expr(self):
        e = self.assign()
        while self.v() == ',':
            self.eat(); e = ('comma', e, self.assign())
        return e
    ASG = {'=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>='}
    def assign(self):
        lhs = self.cond()
        if self.v() in self.ASG:
            op = self.eat()[1]
            return ('assign', op, lhs, self.assign())
        return lhs
    def cond(self):
        c = self.binary(0)
        if self.v() == '?':
            self.eat(); a = self.expr(); self.eat(':'); b = self.cond()
            return ('?', c, a, b)
        return c
    BIN = [['||'], ['&&'], ['|'], ['^'], ['&'], ['==', '!='], ['<', '>', '<=', '>='], ['<<', '>>'], ['+', '-'], ['*', '/', '%']]
    def binary(self, lvl):
        if lvl == len(self.BIN):
            return self.unary()
        e = self.binary(lvl + 1)
        while self.v() in self.BIN[lvl] and self.peek()[0] == 'op':
            op = self.eat()[1]
            e = ('bin', op, e, self.binary(lvl + 1))
        return e
    def is_cast(self):
        # ( type [*]* )  followed by something that can start an expression
        if self.v() != '(': return False
        j = self.i + 1; ids = 0
        while self.t[j][0] == 'id' and (self.t[j][1] in TYPEISH or re.match(r'[A-Z]|[a-z]+_t$|PLAYER|PL\w*_W', self.t[j][1])):
            j += 1; ids += 1
        if not ids: return False
        while self.t[j][1] == '*': j += 1
        if self.t[j][1] == '(' and ids and self.t[j+1][1] == '*':   # function pointer cast ( void (*)( ... ) )
            depth = 0
            while True:
                t = self.t[j][1]
                if t == '(': depth += 1
                elif t == ')':
                    depth -= 1
                    if depth < 0: break
                j += 1
            self._castend = j; return True
        if self.t[j][1] != ')': return False
        nxt = self.t[j + 1]
        if nxt[0] in ('id', 'num') or nxt[1] in ('(', '-', '!', '~', '*', '&', '+'):
            # an all-caps macro call like ( HIT_RESET ) is not a cast; types are what is left
            self._castend = j; return True
        return False
    def unary(self):
        v = self.v()
        if v in ('++', '--'):
            self.eat(); return ('pre', v, self.unary())
        if v in ('-', '+', '!', '~', '*', '&') and self.peek()[0] == 'op':
            self.eat(); return ('un', v, self.unary())
        if v == 'sizeof':
            self.eat()
            if self.v() == '(':
                depth = 0
                while True:
                    t = self.eat()[1]
                    if t == '(': depth += 1
                    elif t == ')':
                        depth -= 1
                        if not depth: break
            else:
                self.unary()
            return ('num', 4)
        if self.is_cast():
            ty = self.v(1)
            self.i = self._castend + 1
            return ('cast', self.unary(), ty)
        return self.postfix()
    def postfix(self):
        e = self.primary()
        while True:
            v = self.v()
            if v == '(':
                self.eat(); args = []
                while self.v() != ')':
                    args.append(self.assign())
                    if self.v() == ',': self.eat()
                self.eat(')'); e = ('call', e, args)
            elif v == '[':
                self.eat(); ix = self.expr(); self.eat(']'); e = ('index', e, ix)
            elif v in ('->', '.'):
                self.eat(); e = ('mem', e, self.eat()[1])
            elif v in ('++', '--'):
                self.eat(); e = ('post', v, e)
            else:
                return e
    def primary(self):
        k, v = self.peek()
        if k == 'num':
            self.eat(); return ('num', num(v))
        if k == 'id':
            self.eat(); return ('id', v)
        if k == 'str':
            self.eat(); return ('num', 0)
        if v == '(':
            self.eat(); e = self.expr(); self.eat(')'); return e
        raise SyntaxError(f'unexpected {v!r} at {self.i}: ' + ' '.join(x[1] for x in self.t[max(0,self.i-8):self.i+8]))

# ---------------------------------------------------------------- file
FUNC = re.compile(r'^(?:static\s+)?(?:inline\s+)?[A-Za-z_][\w \t]*?[\s\*]+(\w+)\s*\(([^;{}]*)\)\s*\{', re.M)

def parse_file(src, defines):
    """functions {name: (params, body)}, globals {name: value or list}"""
    src = strip_comments(src)
    # macros in the file itself
    for m in re.finditer(r'^#define\s+(\w+)\s+([^\n]+)$', src, re.M):
        add_define(defines, m.group(1), m.group(2))
    src = re.sub(r'^#[^\n]*$', '', src, flags=re.M)
    funcs = {}; spans = []
    for m in FUNC.finditer(src):
        name = m.group(1)
        if name in ('if', 'while', 'for', 'switch'):
            continue
        i = m.end(); depth = 1
        while depth and i < len(src):
            c = src[i]
            if c == '{': depth += 1
            elif c == '}': depth -= 1
            i += 1
        params = [re.findall(r'(\w+)\s*$', p.strip())[0] for p in m.group(2).split(',') if p.strip() and p.strip() != 'void']
        toks = tokenize(src[m.end() - 1:i])
        try:
            body = P(toks).block()
        except SyntaxError as e:
            body = ('error', str(e))
        funcs[name] = (params, body)
        spans.append((m.start(), i))
    # file-level declarations: tables and arrays (between functions)
    rest = []; last = 0
    for a, b in spans:
        rest.append(src[last:a]); last = b
    rest.append(src[last:])
    glob = {}
    for chunk in rest:
        for m in re.finditer(r'(?:static\s+)?[^;{}()]*?\(\s*\*\s*(\w+)\s*\[[^\]]*\]\s*\)\s*\([^)]*\)\s*=\s*\{([^}]*)\}', chunk):
            glob[m.group(1)] = ('table', [x.strip().split(')')[-1].strip() for x in m.group(2).split(',') if x.strip()])
        for m in re.finditer(r'(?:static\s+)?(?:const\s+)?\w+\s*\*?\s*(\w+)\s*\[[^\]]*\]\s*=\s*\{([^{}]*)\}\s*;', chunk):
            items = [x.strip() for x in m.group(2).split(',') if x.strip()]
            glob.setdefault(m.group(1), ('array', items))
        for m in re.finditer(r'(?:static\s+)?(?:const\s+)?\w+\s*\*\s*(\w+)\s*\[[^\]]*\]\s*=\s*\{([^{}]*)\}\s*;', chunk):
            items = [x.strip() for x in m.group(2).split(',') if x.strip()]
            glob[m.group(1)] = ('ptrs', items)
    return funcs, glob

def add_define(d, name, val):
    val = val.strip()
    if '(' in name: return
    try:
        e = P(tokenize(strip_comments(val))).expr()
    except Exception:
        return
    d[name] = e

def load_defines(paths):
    d = {}
    for p in paths:
        s = strip_comments(open(p, encoding='utf-8', errors='replace').read())
        for m in re.finditer(r'^#define\s+(\w+)[ \t]+([^\n]+)$', s, re.M):
            add_define(d, m.group(1), m.group(2))
        # enums: name [= value], ...
        for m in re.finditer(r'enum\s*\w*\s*\{([^}]*)\}', s):
            k = 0
            for item in m.group(1).split(','):
                item = item.strip()
                if not item: continue
                if '=' in item:
                    n, v = [x.strip() for x in item.split('=', 1)]
                    try: k = num(v)
                    except Exception: pass
                else: n = item
                d[n] = ('num', k); k += 1
    return d


# ================================================================ interpreter

class EndMove(Exception): pass
class Return(Exception):
    def __init__(self, v): self.v = v
class Break(Exception): pass
class Continue(Exception): pass
class Goto(Exception):
    def __init__(self, l): self.l = l
class Stall(Exception): pass

class Op:
    """a value the simulation does not know: its truth comes from the scenario"""
    __slots__ = ('cat', 'neg')
    def __init__(self, cat, neg=False): self.cat = cat; self.neg = neg
    def __repr__(self): return f'Op({self.cat}{",not" if self.neg else ""})'

class Ref:
    """a pointer to a struct: 'pl' the character, 'lw' its own work, 'em' the opponent"""
    __slots__ = ('root',)
    def __init__(self, root): self.root = root
    def __repr__(self): return f'Ref({self.root})'

class Fn:
    __slots__ = ('name',)
    def __init__(self, n): self.name = n

EVENT_FIELDS = {'cg_type', 'cg_prm', 'cg_ctr', 'cg_flag', 'cg_no'}
LAND_FIELDS = re.compile(r'^(pos|spd|acc)\.[xyz]$|^ground_y$')
END_CALLS = re.compile(r'^(pl_(stand|jump|crouch|fall|down|air|guard|nml|land)_ret|pl_land_set|act_st_set|pl_damage_set|pl_fall_set|pl_catch_end|pl_hold_end|pl_noki_set|pl_win_end)$')
BUTTON_CALLS = re.compile(r'renda|_sw_|sw_ck|lever|key_|_btn|button|push_ck|atck_ck$|_press', re.I)
HIT_CALLS = re.compile(r'(^|_)hit_(ck|ok)|catch_ck|^pl_hit|guard_ck', re.I)
WALL_CALLS = re.compile(r'wall', re.I)
LAND_CALLS = re.compile(r'land_ck|ground_ck|_land$', re.I)
BUTTON_FIELDS = re.compile(r'^(pl_sw_now|pl_stop_now|pl_new_lvbt|pl_sw_new|pl_lever|pl_sw|sw_now|sw_new|atck_lever|lever|pl_new_sw|pl_old_sw|pl_lv\w*|pl_new\w*|pl_now\w*)$')
PRESSED = 0x03f0      # the six buttons (key.h KEY_BUTTON); the stick stays in the middle
ALWAYS = 1 << 30      # 'press': held for this many frames
HIT_FIELDS = {'hit_flag'}
WALL_FIELDS = {'wall_flag'}

def truth(x, S):
    if isinstance(x, Op):
        t = S.policy(x.cat)
        return (not t) if x.neg else t
    if isinstance(x, (Ref, Fn)):
        return True
    return bool(x)

def as_num(x):
    if isinstance(x, bool): return int(x)
    if isinstance(x, (int, float)): return x
    return 0

def fn_table(items):
    out = []
    for x in items:
        if x[0] == 'id': out.append(Fn(x[1]))
        elif x[0] == 'cast' and x[1][0] == 'id': out.append(Fn(x[1][1]))
        elif x[0] == 'list': out.append(fn_table(x[1]))
        else: out.append(0)
    return out

class Sim:
    def __init__(self, funcs, glob, defines, scen, phase_order='ABC'):
        self.F = funcs; self.G = glob; self.D = defines
        self.scen = scen
        self.mem = {}          # (root, field) -> value
        self.steps = []        # (group, index, frame, setter, phase)
        self.cur_fn = []       # stack of state-routine names
        self.phase = 'A'
        self.used = set()      # scenario dimensions the code looked at
        self.pl_char_move_called = False
        self.dcache = {}
        self.tickno = 0

    # ---- scenario
    def policy(self, cat):
        if cat == 'event':
            return True
        if cat == 'land':
            self.used.add('land')
            return self.phase == 'C'
        if cat == 'button':
            self.used.add('press'); p = self.scen.get('press', 0)
            return bool(p) if isinstance(p, bool) else self.tickno < p
        if cat == 'hit':
            self.used.add('hit'); return self.scen.get('hit', 'miss') != 'miss'
        if cat == 'wall':
            self.used.add('wall'); return self.scen.get('wall', False)
        return False

    # ---- memory
    def read(self, root, field):
        if root == 'pl':
            if field in EVENT_FIELDS: return Op('event')
            if LAND_FIELDS.match(field): return Op('land')
            if field == 'hit_flag':
                self.used.add('hit')
                h = self.scen.get('hit', 'miss')
                return 0 if h == 'miss' else (0x81 if h == 'guard' else 0x80)
            if field == 'wall_flag':
                self.used.add('wall'); return 2 if self.scen.get('wall') else 0
            if field == 'atck_level': self.used.add('level')
            if field == 'pl_stance' and (root, field) not in self.mem: self.used.add('air')
            if BUTTON_FIELDS.match(field):
                if 'lever' in field: return self.scen.get('lever', 0)
                return PRESSED if self.policy('button') else 0
        if root == 'em':
            if field == 'routine_1':
                self.used.add('hit')
                return 3 if self.scen.get('hit', 'miss') == 'hit' else 0
            if LAND_FIELDS.match(field): return Op('land')
        if root == 'other' and field == 'vs_st': return 99
        if (root, field) in self.mem:
            return self.mem[(root, field)]
        if root == 'pl':
            if field == 'atck_level': return self.scen.get('level', 0)
            if field == 'pl_stance': return 2 if self.scen.get('air') else 0
            if field == 'tlocal': return Ref('lw')
            if field.endswith('_w') or field in ('em', 'catch_w', 'dm_hit_w', 'em_w', 'partner', 'tm_w'):
                return Ref('em')
        if root == 'lw' and field.endswith('_w') or field == 'em_w':
            return Ref('em')
        return 0

    def write(self, root, field, val):
        if root == 'pl':
            if field in EVENT_FIELDS or LAND_FIELDS.match(field) or field in HIT_FIELDS or field in WALL_FIELDS:
                return
            if field == 'routine_1':
                raise EndMove('routine_1')
        if root not in ('pl', 'lw', 'loc'):
            return
        self.mem[(root, field)] = val

    # ---- lvalues: (store, key) where store is 'mem' (root, field) or a local dict
    def lval(self, e, L):
        k = e[0]
        if k == 'id':
            n = e[1]
            if n in L: return ('loc', L, n)
            return ('glob', None, n)
        if k == 'mem':
            path = []
            x = e
            while x[0] == 'mem':
                path.append(x[2]); x = x[1]
            path.reverse()
            base = self.ev(x, L) if x[0] != 'un' else self.ev(x[1], L)
            if isinstance(base, Ref):
                return ('mem', base.root, '.'.join(path))
            return ('mem', 'other', '.'.join(path))
        if k == 'index':
            arr = self.ev(e[1], L); ix = self.ev(e[2], L)
            return ('arr', arr, ix)
        if k == 'un' and e[1] == '*':
            return self.lval(e[2], L)
        if k == 'cast':
            return self.lval(e[1], L)
        return ('none', None, None)

    def get(self, lv):
        kind, a, b = lv
        if kind == 'loc': return a[b]
        if kind == 'mem': return self.read(a, b)
        if kind == 'glob': return self.ev(('id', b), {})
        if kind == 'arr':
            if isinstance(a, list) and isinstance(b, int) and 0 <= b < len(a):
                return a[b]
            return 0
        return 0

    def put(self, lv, v):
        kind, a, b = lv
        if kind == 'loc': a[b] = v
        elif kind == 'mem': self.write(a, b, v)
        elif kind == 'arr' and isinstance(a, list) and isinstance(b, int) and 0 <= b < len(a):
            a[b] = v

    # ---- expressions
    def const(self, n):
        if n in self.dcache: return self.dcache[n]
        v = None
        if n in self.D:
            self.dcache[n] = 0
            v = self.ev(self.D[n], {})
        self.dcache[n] = v
        return v

    def ev(self, e, L):
        k = e[0]
        if k == 'num': return e[1]
        if k == 'id':
            n = e[1]
            if n in L: return L[n]
            if n in self.F: return Fn(n)
            if n in self.G:
                g = self.G[n]
                if g[0] == 'table': return [Fn(x) for x in g[1]]
                if g[0] == 'ptrs': return [self.ev(('id', x), {}) for x in g[1]]
                if g[0] == 'array':
                    out = []
                    for x in g[1]:
                        try: out.append(self.ev(P(tokenize(x)).expr(), {}))
                        except Exception: out.append(0)
                    self.G[n] = ('vals', out)
                    return out
                if g[0] == 'vals': return g[1]
            c = self.const(n)
            if c is not None: return c
            return 0
        if k == 'mem':
            return self.get(self.lval(e, L))
        if k == 'index':
            arr = self.ev(e[1], L); ix = self.ev(e[2], L)
            if isinstance(ix, Op):
                return Op(ix.cat)
            if isinstance(arr, list) and isinstance(ix, (int, float)) and 0 <= int(ix) < len(arr):
                return arr[int(ix)]
            return 0
        if k == 'call': return self.call(e, L)
        if k == 'cast':
            v = self.ev(e[1], L)
            ty = e[2] if len(e) > 2 else ''
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                bits = {'Sint8': 8, 'Uint8': 8, 'Sint16': 16, 'Uint16': 16, 'Sint32': 32, 'Uint32': 32, 'int': 32}.get(ty)
                if bits:
                    v = int(v) & ((1 << bits) - 1)
                    if ty[0] == 'S' or ty == 'int':
                        if v >= 1 << (bits - 1): v -= 1 << bits
            return v
        if k == 'pre' or k == 'post':
            lv = self.lval(e[2], L); old = self.get(lv)
            if isinstance(old, Op): return old
            new = as_num(old) + (1 if e[1] == '++' else -1)
            if lv[0] == 'mem' and lv[2] in ('type', 'hold_st') or (lv[0] == 'mem' and lv[1] == 'pl' and lv[2].startswith('timer')):
                pass
            self.put(lv, new)
            return new if k == 'pre' else old
        if k == 'un':
            op = e[1]
            if op == '&': return self.ev(e[2], L) if e[2][0] != 'id' or e[2][1] not in L else ('addr', e[2][1])
            if op == '*': return self.get(self.lval(e[2], L))
            v = self.ev(e[2], L)
            if op == '!':
                if isinstance(v, Op): return Op(v.cat, not v.neg)
                return int(not truth(v, self))
            if isinstance(v, Op): return v
            v = as_num(v)
            return -v if op == '-' else (~int(v) if op == '~' else v)
        if k == 'bin':
            op = e[1]
            if op == '&&':
                a = self.ev(e[2], L)
                if not truth(a, self): return 0
                return int(truth(self.ev(e[3], L), self))
            if op == '||':
                a = self.ev(e[2], L)
                if truth(a, self): return 1
                return int(truth(self.ev(e[3], L), self))
            a = self.ev(e[2], L); b = self.ev(e[3], L)
            if isinstance(a, Op) or isinstance(b, Op):
                o = a if isinstance(a, Op) else b
                other = b if o is a else a
                if op == '==' and not isinstance(other, Op) and as_num(other) == 0:
                    return Op(o.cat, not o.neg)
                if op == '<' and o is a and as_num(other) == 0 and o.cat == 'event':
                    return Op(o.cat, o.neg)
                return Op(o.cat, o.neg)
            if isinstance(a, Ref) or isinstance(b, Ref):
                return int(op == '!=') if op in ('==', '!=') and not (isinstance(a, Ref) and isinstance(b, Ref) and a.root == b.root) else int(op == '==')
            a = as_num(a); b = as_num(b)
            try:
                if op == '+': return a + b
                if op == '-': return a - b
                if op == '*': return a * b
                if op == '/': return (a / b if isinstance(a, float) or isinstance(b, float) else int(a / b)) if b else 0
                if op == '%': return a % b if b else 0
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
                return 0
        if k == 'assign':
            op = e[1]; lv = self.lval(e[2], L); v = self.ev(e[3], L)
            if op != '=':
                old = self.get(lv)
                if isinstance(old, Op) or isinstance(v, Op):
                    v = old if isinstance(old, Op) else v
                else:
                    v = self.ev(('bin', op[:-1], ('num', as_num(old)), ('num', as_num(v))), {})
            # Uint8/Sint8 fields wrap: keep type/hold_st style flags small
            self.put(lv, v)
            return v
        if k == '?':
            return self.ev(e[2] if truth(self.ev(e[1], L), self) else e[3], L)
        if k == 'comma':
            self.ev(e[1], L); return self.ev(e[2], L)
        return 0

    def call(self, e, L):
        f = e[1]
        # jump tables: name[index]( args )
        if f[0] == 'index':
            tbl = self.ev(f[1], L); ix = self.ev(f[2], L)
            if isinstance(ix, Op) or not isinstance(tbl, list):
                return 0
            ix = int(as_num(ix))
            if not (0 <= ix < len(tbl)) or not isinstance(tbl[ix], Fn):
                return 0
            return self.run(tbl[ix].name, [self.ev(a, L) for a in e[2]])
        if f[0] == 'cast': f = f[1]
        if f[0] != 'id':
            v = self.ev(f, L)
            if isinstance(v, Fn):
                return self.run(v.name, [self.ev(a, L) for a in e[2]])
            return 0
        n = f[1]
        if n in L and isinstance(L[n], Fn):
            return self.run(L[n].name, [self.ev(a, L) for a in e[2]])
        args = e[2]
        if n in ('pl_char_set', 'pl_char_set2'):
            who = self.ev(args[0], L)
            if isinstance(who, Ref) and who.root == 'pl':
                g = self.ev(args[1], L); i = self.ev(args[2], L)
                fr = self.ev(args[3], L) if n == 'pl_char_set2' and len(args) > 3 else 0
                g = g if isinstance(g, int) else None
                i = int(i) if isinstance(i, (int, float)) and not isinstance(i, bool) or isinstance(i, bool) else None
                fn = self.cur_fn[-1] if self.cur_fn else ''
                snap = {f'{r}.{k}': v for (r, k), v in self.mem.items()
                        if r in ('pl', 'lw') and isinstance(v, (int, float)) and not isinstance(v, bool)}
                st = (g, i, int(as_num(fr)), fn, self.phase, snap)
                # an animation set again mid-animation by the same routine (an event that the
                # simulation fires every frame) is the same animation still playing
                if not (self.steps and self.phase == 'A' and self.steps[-1][:4] == st[:4]):
                    self.steps.append(st)
                if i is not None: self.mem[('pl', 'char_no.b.no')] = i
                if g is not None: self.mem[('pl', 'char_no.b.grp')] = g
                if len(self.steps) > 120: raise Stall('steps')
            return 0
        if n == 'pl_char_move':
            return -1 if self.phase in 'BC' else 0
        if n in self.F:
            return self.run(n, [self.ev(a, L) for a in args])
        # evaluate the arguments for their side effects ( ++x in a call )
        vals = [self.ev(a, L) for a in args]
        if END_CALLS.match(n):
            raise EndMove(n)
        if LAND_CALLS.search(n): return Op('land')
        if WALL_CALLS.search(n): return Op('wall')
        if HIT_CALLS.search(n): return Op('hit')
        if 'lever' in n.lower(): return 0
        if BUTTON_CALLS.search(n): return Op('button')
        if n in self.D:     # a function-like macro such as DOT_X( n ): the argument
            return vals[0] if vals else 0
        if re.match(r'^[A-Z_0-9]+$', n):
            return vals[0] if vals else 0
        return 0

    # ---- statements
    def run(self, name, args):
        params, body = self.F[name]
        if body[0] == 'error':
            return 0
        L = {}
        for k, p in enumerate(params):
            L[p] = args[k] if k < len(args) else 0
        self.cur_fn.append(name)
        self.depth = getattr(self, 'depth', 0) + 1
        if self.depth > 40:
            self.depth -= 1; self.cur_fn.pop(); return 0
        try:
            stmts = body[1]
            pc = 0
            while True:
                try:
                    while pc < len(stmts):
                        self.exec(stmts[pc], L); pc += 1
                    return 0
                except Goto as g:
                    labels = [k for k, s in enumerate(stmts) if s[0] == 'label' and s[1] == g.l]
                    if not labels: return 0
                    pc = labels[0] + 1
        except Return as r:
            return r.v
        finally:
            self.cur_fn.pop(); self.depth -= 1

    def exec(self, s, L):
        k = s[0]
        if k == 'block':
            for x in s[1]: self.exec(x, L)
        elif k == 'expr':
            self.ev(s[1], L)
        elif k == 'if':
            if truth(self.ev(s[1], L), self): self.exec(s[2], L)
            elif s[3] is not None: self.exec(s[3], L)
        elif k == 'decl':
            for n, init in s[1]:
                if init is None: L[n] = 0
                elif init[0] == 'table': L[n] = fn_table(init[1] or [])
                elif init[0] == 'list': L[n] = [self.ev(x, L) for x in init[1]]
                else: L[n] = self.ev(init, L)
        elif k == 'return':
            raise Return(self.ev(s[1], L) if s[1] is not None else 0)
        elif k == 'switch':
            v = self.ev(s[1], L)
            start = s[4]
            if not isinstance(v, Op):
                for ce, ix in s[3]:
                    if as_num(self.ev(ce, L)) == as_num(v): start = ix; break
            else:
                start = None
            if start is None: return
            try:
                for x in s[2][start:]:
                    if x[0] != 'nop': self.exec(x, L)
            except Break:
                pass
        elif k == 'while':
            n = 0
            try:
                while truth(self.ev(s[1], L), self) and n < 64:
                    n += 1
                    try: self.exec(s[2], L)
                    except Continue: pass
            except Break: pass
        elif k == 'do':
            n = 0
            try:
                while True:
                    n += 1
                    try: self.exec(s[1], L)
                    except Continue: pass
                    if not truth(self.ev(s[2], L), self) or n >= 64: break
            except Break: pass
        elif k == 'for':
            if s[1]: self.ev(s[1], L)
            n = 0
            try:
                while (s[2] is None or truth(self.ev(s[2], L), self)) and n < 64:
                    n += 1
                    try: self.exec(s[4], L)
                    except Continue: pass
                    if s[3]: self.ev(s[3], L)
            except Break: pass
        elif k == 'break': raise Break()
        elif k == 'continue': raise Continue()
        elif k == 'goto': raise Goto(s[1])
        # label, nop: nothing

    # ---- a move
    def sig(self):
        return (self.mem.get(('pl', 'routine_2')), self.mem.get(('pl', 'routine_3')), len(self.steps))

    def tick(self, root, args):
        before = self.sig()
        for ph in 'ABC':
            self.phase = ph
            self.run(root, args)
            if self.sig() != before:
                return True
        return False

    def play(self, init, root, setup, max_ticks=1500):
        """init: routine run once first (or None); root: run every tick"""
        for (r, f), v in setup.items(): self.mem[(r, f)] = v
        me = [Ref('pl')]
        ended = None; seen = {}
        try:
            if init:
                self.phase = 'A'; self.run(init, me)
            idle = 0
            for t in range(max_ticks):
                self.tickno = t
                moved = self.tick(root, me)
                idle = 0 if moved else idle + 1
                if idle > 400: ended = 'stall'; break
                key = (self.sig()[:2], self.steps[-1][:2] if self.steps else None,
                       tuple(sorted((k, v) for k, v in self.mem.items() if isinstance(v, (int,)) and not isinstance(v, bool))))
                if moved:
                    if key in seen: ended = 'loop'; break
                    seen[key] = t
            else:
                ended = 'ticks'
        except EndMove as e:
            ended = 'end:' + str(e)
        except Stall:
            ended = 'stall'
        except RecursionError:
            ended = 'recursion'
        return self.steps, ended


# ================================================================ moves

DEC = None; DEFS = None

def setup(path):
    global DEC, DEFS
    DEC = path
    DEFS = load_defines(glob.glob(os.path.join(path, 'include', '*.h')))

DIMS = {'level': [0, 1, 2], 'air': [False, True], 'hit': ['miss', 'hit', 'guard'], 'wall': [False, True]}

def load(cid):
    h = '%02x' % cid
    src = open(os.path.join(DEC, 'src', f's_pl{h}.c'), encoding='utf-8', errors='replace').read()
    d = dict(DEFS)
    dp = os.path.join(DEC, 'include', f'pl{h}_def.h')
    names = {}
    if os.path.exists(dp):
        ds = open(dp, encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'#define\s+(\w+)\s+(\w+)[ \t]*(?:/\*\s*(.*?)\s*\*/)?', ds):
            add_define(d, m.group(1), m.group(2))
            if '_sp_' in m.group(1) and m.group(3):
                try: names[num(m.group(2))] = m.group(3)
                except Exception: pass
    funcs, glob_ = parse_file(src, d)
    return funcs, glob_, d, names, h

def table_of(funcs, fname):
    """the first local jump table in a function"""
    if fname not in funcs: return None
    body = funcs[fname][1]
    if body[0] == 'error': return None
    for s in body[1]:
        if s[0] == 'decl':
            for n, init in s[1]:
                if init and init[0] == 'table':
                    items = init[1]
                    if items and items[0][0] == 'list':      # one row per pl_personal: the first
                        items = items[0][1]
                    return [x[1] if x[0] == 'id' else (x[1][1] if x[0] == 'cast' else '?') for x in items]
    return None

def run_one(funcs, glob_, d, init, root, setup, scen):
    S = Sim(funcs, glob_, d, scen)
    st = {('pl', k): v for k, v in setup.items()}
    if scen.get('air'):
        st[('pl', 'pl_stance')] = 2
    steps, ended = S.play(init, root, st)
    return steps, ended, S.used

def explore(funcs, glob_, d, init, root, setup, fixed=None):
    """run every case the code reads; returns ([(scenario, steps, ended)], dims, pressed)

    Buttons: 'press' is how many frames from the start of the move they are held (0 never,
    ALWAYS always). Each case is run with 0, 1, 2 ... frames until the result is the same as
    always pressed, so every count of repeats the game can give is seen."""
    fixed = fixed or {}
    base = {'level': 0, 'air': False, 'hit': 'miss', 'wall': False, 'press': 0}
    base.update(fixed)
    used = set(); results = {}
    def go(sc):
        key = tuple(sorted(sc.items(), key=str))
        if key not in results:
            steps, ended, u = run_one(funcs, glob_, d, init, root, setup, sc)
            results[key] = (sc, steps, ended, u)
        return results[key]
    for _ in range(3):
        dims = [k for k in DIMS if k in used and k not in fixed]
        grew = False
        for combo in itertools.product(*[DIMS[k] for k in dims]):
            sc = dict(base); sc.update(zip(dims, combo))
            for p in (0, ALWAYS):
                sc2 = dict(sc, press=p)
                u = go(sc2)[3]
                if not u <= used: used |= u; grew = True
        if not grew: break
    pressed = 'press' in used
    if pressed:
        dims = [k for k in DIMS if k in used and k not in fixed]
        for combo in itertools.product(*[DIMS[k] for k in dims]):
            sc = dict(base); sc.update(zip(dims, combo))
            full = [x[:2] for x in go(dict(sc, press=ALWAYS))[1]]
            for n in range(1, 400):
                if [x[:2] for x in go(dict(sc, press=n))[1]] == full: break
    used.discard('land'); used.discard('press')
    return [r[:3] for r in results.values()], [k for k in DIMS if k in used and k not in fixed], pressed

LV = ['L', 'M', 'H']
def label(scs, dims):
    parts = []
    for k in dims:
        vals = sorted({sc[k] for sc in scs}, key=str)
        if len(vals) == len(DIMS[k]): continue
        if k == 'level': parts.append('/'.join(LV[v] for v in sorted(vals)))
        elif k == 'air': parts.append('air' if vals == [True] else 'ground')
        elif k == 'hit': parts.append('/'.join({'miss': 'miss', 'hit': 'hit', 'guard': 'blocked'}[v] for v in vals))
        elif k == 'wall': parts.append('wall' if vals == [True] else '')
    return ', '.join(p for p in parts if p)

def items_of(steps):
    """the steps of one run as items, with the routine that set each; a run of one animation
    set again and again becomes a hold: {'hold': step, 'frames': timer} when a field counts
    down by 2 a frame (phase A and B: a timer of frames), else a count kept as it is"""
    raw = [(tuple([g, i] + ([fr] if fr else [])), f'{g}/{i} {fn}', snap) for g, i, fr, fn, ph, snap in steps
           if g is not None and i is not None]
    while raw and raw[0][0][0] == 0: raw.pop(0)
    while raw and raw[-1][0][0] == 0: raw.pop()
    items = []; by = []; held = False
    i = 0
    while i < len(raw):
        j = i
        while j + 1 < len(raw) and raw[j + 1][0] == raw[i][0]: j += 1
        n = j - i + 1
        if n > 3:
            frames = None
            keys = set(raw[i][2]) & set(raw[j][2])
            for k in sorted(keys, key=lambda k: (not k.startswith('pl.'), k)):
                vals = [raw[x][2].get(k) for x in range(i, j + 1)]
                if None in vals or not all(isinstance(v, int) for v in vals): continue
                diffs = [vals[x] - vals[x + 1] for x in range(len(vals) - 1)]
                if vals[-1] > 2 or vals[0] <= vals[-1] or min(diffs) < 0: continue
                if all(dd == 1 for dd in diffs):
                    frames = 'count'          # one less each time the animation ends: a count
                    break
                if max(diffs) == 2 and min(diffs) >= 0:
                    # one less every frame (phase A and B each run a frame): a timer; the
                    # frames that pass are two a step, and what is left at the last one
                    # (the first step can fall by 1: the animation was set before that frame's count)
                    frames = 2 * (len(vals) - 1) + vals[-1] + 1 - (2 - diffs[0] if diffs[0] in (0, 1) else 0)
                    break
            if frames == 'count':
                items.extend(list(x[0]) for x in raw[i:j + 1]); by.extend(x[1] for x in raw[i:j + 1])
            else:
                items.append({'hold': list(raw[i][0]), 'frames': frames}); by.append(raw[i][1]); held = True
        else:
            items.extend(list(x[0]) for x in raw[i:j + 1]); by.extend(x[1] for x in raw[i:j + 1])
        i = j + 1
    return items, by, held

def shape(items):
    """an item list without the timers' lengths, to compare runs"""
    return json.dumps([{'hold': x['hold']} if isinstance(x, dict) else x for x in items])

def period(m):
    for p in range(1, len(m) + 1):
        if len(m) % p == 0 and m == m[:p] * (len(m) // p):
            return m[:p]
    return m

def merge_runs(runs):
    """runs: [(press, items, by, ended)] of one case. Returns (items, by, ended, how) with the
    part that buttons change as one repeatable item"""
    runs = sorted(runs, key=lambda r: r[0])
    # timers: the same shape with different lengths gives a range of frames
    shapes = {}
    for press, items, by, ended in runs:
        shapes.setdefault(shape(items), []).append((press, items, by, ended))
    merged = []
    for sh, rs in shapes.items():
        press, items, by, ended = rs[0]
        items = json.loads(json.dumps(items))
        for k, x in enumerate(items):
            if isinstance(x, dict):
                fs = [r[1][k]['frames'] for r in rs if isinstance(r[1][k].get('frames'), int)]
                x['frames'] = [min(fs), max(fs)] if fs else None
        merged.append((press, items, by, ended))
    base = merged[0]
    if len(merged) == 1:
        return base[1], base[2], base[3], 'held' if any(isinstance(x, dict) and x['frames'] and x['frames'][0] != x['frames'][1] for x in base[1]) else ''
    seqs = [m[1] for m in merged]
    key = lambda x: json.dumps(x)
    lo = min(len(q) for q in seqs)
    pre = 0
    while pre < lo and all(key(q[pre]) == key(seqs[0][pre]) for q in seqs): pre += 1
    suf = 0
    while suf < lo - pre and all(key(q[len(q) - 1 - suf]) == key(seqs[0][len(seqs[0]) - 1 - suf]) for q in seqs): suf += 1
    mids = [q[pre:len(q) - suf] for q in seqs]
    # one middle per count, fewest first; the run without buttons is the default
    order = sorted(range(len(mids)), key=lambda k: len(mids[k]))
    longest = max(mids, key=len)
    blk = period([key(x) for x in longest])
    periodic = all(len(m) % len(blk) == 0 and [key(x) for x in m] == blk * (len(m) // len(blk)) for m in mids)
    if periodic:
        counts = sorted({len(m) // len(blk) for m in mids})
        dflt = len(mids[0]) // len(blk)
        # copies of the block just before it are part of the count: 1-4 times, not 1 and 0-3 more
        while pre >= len(blk) and [key(x) for x in seqs[0][pre - len(blk):pre]] == blk:
            pre -= len(blk); counts = [c + 1 for c in counts]; dflt += 1
        r = {'rep': [json.loads(x) for x in blk], 'counts': counts, 'def': dflt}
    else:
        opts = []; counts = []
        for k in order:
            if len(mids[k]) in counts: continue
            opts.append(mids[k]); counts.append(len(mids[k]))
        r = {'opts': opts, 'counts': counts, 'def': len(mids[0])}
    longest_run = max(merged, key=lambda m: len(m[1]))
    items = seqs[0][:pre] + [r] + seqs[0][len(seqs[0]) - suf:]
    return items, longest_run[2], base[3], 'press'

def variants(results, dims):
    cases = {}
    for sc, steps, ended in results:
        items, by, held = items_of(steps)
        ck = tuple((k, sc[k]) for k in dims)
        cases.setdefault(ck, []).append((sc.get('press', 0), items, by, ended))
    groups = {}
    for ck, runs in cases.items():
        items, by, ended, how = merge_runs(runs)
        sc = dict(ck)
        g = groups.setdefault(json.dumps(items), {'scs': [], 'items': items, 'by': by, 'ended': ended, 'how': how})
        g['scs'].append(sc)
    out = []
    for info in groups.values():
        flat = flat_steps(info['items'])
        if len({(x[0], x[1]) for x in flat}) < 2: continue
        out.append({'label': label(info['scs'], dims), 'steps': info['items'], 'by': info['by'],
                    'ended': info['ended'], 'how': info['how'], 'n': len(info['scs'])})
    out.sort(key=lambda v: (-v['n'], len(v['steps'])))
    return out

def flat_steps(items):
    """every animation the items can play (each repeatable part at its longest)"""
    out = []
    for x in items:
        if isinstance(x, dict):
            if 'hold' in x: out.append(x['hold'])
            elif 'rep' in x: out.extend(flat_steps(x['rep']))
            else: out.extend(flat_steps(x['opts'][-1]))
        else: out.append(x)
    return out

def character(cid):
    funcs, glob_, d, names, h = load(cid)
    P = f'pl{h}_'
    moves = []
    sp = table_of(funcs, P + 'sp_atck') or []
    for k, fn in enumerate(sp):
        if fn == '?' or fn not in funcs: continue
        res, dims, _ = explore(funcs, glob_, d, None, P + 'sp_atck', {'pl_sp_type': k, 'routine_1': 0})
        moves.append(('sp', k, names.get(k) or fn, fn, variants(res, dims)))
    cs = table_of(funcs, P + 'catch_set') or []
    cc = table_of(funcs, P + 'catch') or []
    for k, fn in enumerate(cs):
        res, dims, _ = explore(funcs, glob_, d, P + 'catch_set', P + 'catch', {'catch_no': k})
        vs = variants(res, dims)
        if not vs and k < len(cc):
            # the hold's states are picked by the animation (cg_type), which this cannot run:
            # read the animations the throw's routines set, in the order the code has them
            seq = static_sets(funcs, d, [fn]) + static_sets(funcs, d, [cc[k]])
            seen = []
            for x in seq:
                if x not in seen: seen.append(x)
            if len(seen) >= 2:
                vs = [{'label': '', 'steps': [list(x) for x in seen], 'by': [f'{g}/{i}' for g, i in seen], 'ended': 'static', 'how': '', 'n': 1}]
        moves.append(('catch', k, throw_name(fn), fn, vs))
    for root, kind, nm in ((P + 't_kick', 't_kick', 'Team jump-in attack'), (P + 'upper', 'upper', 'Launcher'), (P + 'appear', 'appear', 'Entrance')):
        if root in funcs:
            res, dims, _ = explore(funcs, glob_, d, None, root, {}, fixed={'hit': 'miss'} if kind == 'appear' else None)
            moves.append((kind, 0, nm, root, variants(res, dims)))
    # normals: ground (stand, crouch), jump, super jump; punch/kick; L/M/H
    if P + 'atck_set' in funcs and P + 'atck' in funcs:
        for at, stance, where in ((0, 0, 'Stand'), (0, 1, 'Crouch'), (1, 2, 'Jump'), (2, 2, 'Super jump')):
            for pk in (0, 1):
                for no in (0, 1, 2):
                    setup = {'atck_type': at, 'atck_pk': pk, 'nml_no': no, 'pl_stance': stance, 'sjump_flag': int(at == 2)}
                    res, dims, _ = explore(funcs, glob_, d, P + 'atck_set', P + 'atck', setup, fixed={'air': stance == 2, 'level': 0})
                    moves.append(('nml', (at, stance, pk, no), f'{where} {"LMH"[no]}{"PK"[pk]}', '', variants(res, dims)))
    return moves

def normal_buttons(cid):
    """what each normal's button plays, from the character's atck_set routine with each stick
    direction: {'row/pk/no': [[stick, group, animation, hit record], ...]}, row 0 stand, 1 crouch,
    2 jump (and super jump, when it differs); the first entry is the stick at rest (down when
    crouching). An animation the code also plays on another stick direction is listed once."""
    funcs, glob_, d, names, h = load(cid)
    root = f'pl{h}_atck_set'
    if root not in funcs: return None
    U, D_, F, B = 0x2000, 0x1000, 0x0800, 0x0400        # key.h KEY_UP, KEY_DOWN, KEY_FORWARD, KEY_BACK
    sticks = {0: [('', 0), ('→', F), ('←', B)], 1: [('↓', D_), ('↘', D_ | F), ('↙', D_ | B)],
              2: [('', 0), ('→', F), ('←', B), ('↑', U), ('↓', D_), ('↗', U | F), ('↖', U | B), ('↘', D_ | F), ('↙', D_ | B)]}
    def run(button):
        out = {}
        for row, (at, stance) in enumerate(((0, 0), (0, 1), (2, 2))):
            for pk in (0, 1):
                for no in (0, 1, 2):
                    got = one(at, stance, row, pk, button(row, pk, no))
                    if got: out[f'{row}/{pk}/{no}'] = got
        return out
    def one(at, stance, row, pk, no):
        got = []
        for sj in ((0, 1) if row == 2 else (0,)):
            for name, lv in sticks[row]:
                S = Sim(funcs, glob_, d, {'lever': lv, 'air': stance == 2})
                for k, v in {'atck_type': at, 'atck_pk': pk, 'nml_no': no, 'pl_stance': stance, 'sjump_flag': sj,
                             'jump_atk_cnt': 0x11}.items():
                    S.mem[('pl', k)] = v
                try: S.run(root, [Ref('pl')])
                except Exception: pass
                if not S.steps or S.steps[0][0] is None or S.steps[0][1] is None: continue
                g, i = S.steps[0][:2]
                rec = S.mem.get(('pl', 'atck_no'))
                rec = rec if isinstance(rec, int) and not isinstance(rec, bool) else -1
                stick = ('super jump ' if sj else '') + name
                if not any(x[1:3] == [g, i] for x in got): got.append([stick, g, i, rec])
        return got
    out = run(lambda row, pk, no: no)
    # Abyss's first two forms number the twelve buttons (nml_no 0-5 crouching punches and kicks,
    # 6-11 standing): with 0-2 every row plays the crouching punches
    k = lambda r, pk, no: [x[1:3] for x in out.get(f'{r}/{pk}/{no}', [])]
    if all(k(0, 0, n) == k(1, 0, n) == k(0, 1, n) == k(1, 1, n) for n in (0, 1, 2)):
        out = run(lambda row, pk, no: (0 if row == 1 else 6) + pk * 3 + no)
    return out

def static_sets(funcs, d, roots):
    """constant pl_char_set( pl_w, G, N ) calls in these routines and the ones they reach, in order"""
    out = []; seen = set()
    S = Sim(funcs, {}, d, {})
    def walk(node):
        if isinstance(node, tuple):
            if node and node[0] == 'call' and node[1][0] == 'id':
                n = node[1][1]
                if n in ('pl_char_set', 'pl_char_set2') and node[2] and node[2][0] == ('id', 'pl_w'):
                    try:
                        g = S.ev(node[2][1], {}); i = S.ev(node[2][2], {})
                        if isinstance(g, int) and isinstance(i, int): out.append((g, i))
                    except Exception: pass
                elif n in funcs: visit(n)
            if node and node[0] == 'decl':
                for nm, init in node[1]:
                    if init and init[0] == 'table':
                        for x in init[1] or []:
                            if x[0] == 'id' and x[1] in funcs: visit(x[1])
            for x in node[1:]: walk(x)
        elif isinstance(node, list):
            for x in node: walk(x)
    def visit(n):
        if n in seen: return
        seen.add(n); walk(funcs[n][1])
    for r in roots:
        if r in funcs: visit(r)
    return out

def throw_name(fn):
    m = {'nml_p': 'Punch throw', 'nml_k': 'Kick throw', 'jump_p': 'Air punch throw', 'jump_k': 'Air kick throw',
         'air_p': 'Air punch throw', 'air_k': 'Air kick throw'}
    for k, v in m.items():
        if fn.startswith(k): return v
    return 'Throw (' + fn + ')'


# ================================================================ output

SECTIONS = {15, 18, 20, 21, 22}

def chain_text(by):
    out = []
    for b in by:
        a, _, fn = b.partition(' ')
        out.append(f'{a} ({fn})' if fn else a)
    return ' → '.join(out)

def short(steps):
    s = [f'{x[0]}/{x[1]}' for x in flat_steps(steps)]
    return ' → '.join(s) if len(s) <= 3 else f'{s[0]} … {s[-1]}'

def build():
    data = {}
    for cid in range(59):
        mv = character(cid)
        secs = {}
        for kind, k, name, fn, vs in mv:
            vv = []; seen = set()
            for v in vs:
                steps, by = v['steps'], v['by']
                if len({(x[0], x[1]) for x in flat_steps(steps)}) < 2: continue
                key = json.dumps(steps)
                if key in seen: continue
                seen.add(key)
                note = 'Set by: ' + chain_text(by) + '.'
                if v['how'] == 'press': note += ' Pressing buttons during the move changes how far it goes: the repeatable part lists only the counts the code allows, and without pressing it plays the first.'
                if any(isinstance(x, dict) and 'hold' in x for x in steps): note += ' A held animation plays again and again while a timer runs (its length in frames is from the code, so how many times depends on the animation\'s length).'
                if v['ended'] in ('stall', 'ticks'): note += ' The code goes on to wait for something the move code does not decide (a timer set elsewhere, a projectile, the opponent), so the sequence may continue in a match.'
                if v['ended'] == 'static': note = 'Set by the throw\'s routines, in the order the code has them: ' + ' → '.join(by) + '. Which hold state runs is picked by the animation, so the second plays when the hold ends.'
                vv.append({'label': v['label'], 'steps': steps, 'note': note})
            if not vv: continue
            if len(vv) == 1 and not vv[0]['label']: vv[0]['label'] = short(vv[0]['steps'])
            for v in vv:
                if not v['label']: v['label'] = 'basic'
            nm = name[:1].upper() + name[1:]
            if kind == 'nml': sec = 'normals'; src = 'the normal attack routines'
            elif kind == 'catch': sec = 15; src = f'{fn} and the throw routines'
            elif kind == 'appear': sec = 18; src = fn
            elif kind == 'upper': sec = 20; src = fn
            else:
                g = flat_steps(vv[0]['steps'])[0][0]
                sec = g if g in SECTIONS and g != 15 else (22 if 'hyper' in name.lower() else 21)
                src = fn
            secs.setdefault(sec, []).append({'name': nm, 'note': f'Read from the move code ({src}, s_pl{cid:02x}.c): the animations in the order its state routines set them.', 'variants': vv})
        if secs: data[cid] = secs
    return data

def main():
    if len(sys.argv) < 2 or not os.path.isdir(os.path.join(sys.argv[1], 'src')):
        sys.exit(__doc__)
    setup(sys.argv[1])
    data = build()
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'docs', 'move_sequences.js')
    head = '''/* Animations the game's code plays one after another, by character. GENERATED by
   tools/move_sequences.py: do not edit; hand-read corrections go in move_sequences_hand.js.

   The animation data only links an animation to its own loop; the move code picks the next
   one (when an animation ends, on a hit, on landing, at a wall, or when a button is
   pressed). The tool runs each move's state routines from the NAOMI decompilation of
   Marvel vs. Capcom 2 (github.com/gibletto/mvc2-naomi-dc, src/s_plXX.c) and records the
   animations they set, trying the cases the code checks (strength, ground or air, hit,
   blocked or missed, a wall, a button pressed).

   MVC2_SEQUENCES[character id][section] = [ {name, note, variants: [{label, steps, note}]} ]
   section: 'normals' or an animation group (15 throws, 18 entrance, 20, 21, 22).
   A step is [group, animation] or [group, animation, first frame], or a part that repeats:
     {hold: step, frames: [least, most] or null}  one animation played again and again while
         a timer of that many frames runs (pressing buttons can add frames)
     {rep: [steps], counts: [...], def: n}  these steps played n times, n one of counts (what
         the code allows; pressing buttons gives the higher ones); def without pressing
     {opts: [[steps], ...], counts: [...], def: n}  the same when the part is not one block
         repeated: opts[k] is the part for counts[k] animations

   MVC2_NORMALS[character id]['row/pk/strength'] = [[stick, group, animation, hit record], ...]
   what each normal's button plays (row 0 standing, 1 crouching, 2 jumping; pk 0 punch, 1 kick;
   strength 0-2 L/M/H), read from the character's atck_set routine with each stick direction.
   The first is the stick at rest (down when crouching); the others are the directions the code
   checks that play another animation ('super jump' when only a super jump plays it). The hit
   record is the atck_no the code sets (-1: not worked out).
   Used by moves.html. */
window.MVC2_SEQUENCES='''
    s = json.dumps({str(k): v for k, v in data.items()}, ensure_ascii=False, separators=(',', ':'))
    s = s.replace('},{"name"', '},\n{"name"').replace(']},"', ']},\n"').replace('}],"', '}],\n"')
    nb = {}
    for cid in range(59):
        r = normal_buttons(cid)
        if r: nb[str(cid)] = r
    s += ';\nwindow.MVC2_NORMALS=' + json.dumps(nb, ensure_ascii=False, separators=(',', ':')).replace('},"', '},\n"')
    open(out, 'w', encoding='utf-8').write(head + s + ';\n')
    n = sum(len(x) for c in data.values() for x in c.values())
    print(len(data), 'characters', n, 'moves', sum(len(m['variants']) for c in data.values() for x in c.values() for m in x), 'variants;',
          len(nb), 'characters\' normals,', sum(len(v) - 1 for c in nb.values() for v in c.values()), 'stick variants')


if __name__ == '__main__':
    main()
