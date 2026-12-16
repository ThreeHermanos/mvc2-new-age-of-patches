"""Collect the wake-up tests' measured results into one JSON file per pair.

Every wake-up cell's check writes one line, RESULT {...}, into its report detail: the
explorer's verdict, the events seen and their frames, the damage each fighter took, the frame
advantage after the first contact (positive: the attacker is free first), the acted-out
consequence (who gained and the frame their follow-up hit), and whether the cell passed.

    python tests/autotest/wakeup_results.py build/autotest_wakeup/report.json

With --video runs, the clips are found from the report's folder: session.log there has each
test's VIDEO line (the vblank filming starts) and its cell:<slug> mark, and the clip is
clips/wakeup/<slug>/fixed.mp4. The report's clip entry (start_vbl: the vblank of frame 1) wins
when present. Clip frame n (0-based) shows vblank start_vbl + n - 1: the screen lags the game
state by one vblank (measured on the slam landing and on a punish's first hit).

When the run recorded clips, each record also gets "clip": the file and the 0-based frame
indexes in it of the slam landing (anchor), Ryu's frame 1, the first contact, the consequence
and the end; a failed cell keeps its clip, marked "failed". Cells with no clip have null.

writes tests/autotest/wakeup_results/<attacker>_<defender>.json, merging over what is there
(a cell run again replaces its old record).

The advantage is measured at two moments. "adv" is at the cell's end: after the follow-up,
when one is acted out. "adv_first" is after the first exchange alone (the block, hit or
throw), from a second run with the follow-ups off (WAKEUP_NOFOLLOW=1), given with --first:

    python tests/autotest/wakeup_results.py build/autotest_wakeup/report.json --first build/autotest_wakeup_first/report.json

After a change to the check itself, `--recheck` reruns it over every stored pair.

"adv_first_after" and "adv_after" say which moment each one follows, for a caption.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'wakeup_results'
DEC = json.JSONDecoder()


LAG = 2
DRAW = 1


def videos(work):
    """{slug: the vblank filming starts} from session.log's VIDEO lines and cell marks."""
    log = work / 'session.log'
    if not log.exists():
        return {}
    out, block = {}, {}
    for line in log.read_text(encoding='utf-8', errors='replace').splitlines():
        p = line.split()
        if len(p) < 3:
            continue
        if p[0] == 'T':
            block = {}
        elif p[0] == 'VIDEO':
            block['video'] = int(p[3])
        elif p[0] == 'M' and p[2].startswith('cell:') and 'video' in block:
            out[p[2][5:]] = block['video']
    return out


def records(report, work):
    vids = videos(work)
    for r in report:
        detail = r.get('detail') or ''
        i = detail.find('RESULT ')
        if i < 0:
            continue
        rec, _ = DEC.raw_decode(detail[i + len('RESULT '):])
        rec['test'] = r.get('test')
        rec['result'] = r.get('result')       # PASS / FAIL: the outcome and the frame together
        c = r.get('clip')
        sl = slug(r.get('test') or '')
        mp4 = work / 'clips' / 'wakeup' / sl / 'fixed.mp4'
        if not c and sl in vids and mp4.exists():
            c = {'path': mp4.relative_to(HERE.parent.parent).as_posix(), 'start_vbl': vids[sl] - LAG + DRAW, 'fps': 60}
        rec['clip'] = clip(c, rec.get('vbl') or {})
        if rec['clip'] and (rec['result'] != 'PASS' or not rec.get('pass')):
            # kept, but marked: the video shows what happened, and this says why it doesn't count
            rec['clip']['failed'] = (rec.get('setup') or {}).get('why') or 'the outcome or its frame missed the explorer'
        yield rec


def slug(title):
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:70]


def clip(c, vbl):
    """The cell's clip, with the moments as 0-based frame indexes into it. `c` is the run
    report's clip entry for the test: its file and the vblank of its first frame (one video
    frame per vblank; with speed_rate pinned to 0, one game frame per vblank)."""
    if not c or not c.get('path'):
        return None
    start = c.get('start_vbl')
    n = c.get('frames')
    # DRAW: the picture of vblank v is clip frame v - start + 1 (0-based): the screen shows a
    # frame's game state one vblank later. Measured on tech vs bait: Ryu's y reaches 0 on index 24
    # and the frame shows him touching the floor on 25; the s.LP hit is logged on 139 and its
    # blast reaches him on 140 (spark 141)
    idx = lambda v: None if v is None or start is None or v < start or (n and v - start + DRAW >= n) else v - start + DRAW
    return {'path': c['path'], 'fps': c.get('fps', 60), 'frames': n, 'f1': idx(vbl.get('f1')),
            'contact': idx(vbl.get('contact')), 'consequence': idx(vbl.get('consequence')),
            'anchor': idx(vbl.get('anchor')),
            # the last frame filmed (the test's end lands one past it)
            'end': idx(vbl.get('end')) if idx(vbl.get('end')) is not None or not n else n - 1}


# hits and throws by who takes them: this test's names (Magneto vs Ryu) and the all-pairs
# test's generic ones (test_wakeup_all.py: def_ the defender, att_ the attacker or his assist)
DEF_HURT = {'ryu_hit', 'ryu_thrown', 'def_hit', 'def_thrown'}
ATT_HURT = {'mag_hit', 'mag_thrown', 'psy_hit', 'att_hit', 'att_thrown'}


def consistency(c):
    """-> problems: where the verdict disagrees with the cell's own measurements. The consequence
    rule: a side gains only if its follow-up lands, so a gain shows as damage to the loser, and an
    even cell shows no damage and no usable advantage (or says why the advantage can't be used).
    Side M is the attacker's gain, R the defender's; adv is the defender's free frame minus the
    attacker's (positive: the attacker is free first)."""
    if c.get('result') != 'PASS':
        return []   # a failed cell is reported as failed: its verdict isn't what was played
    A, D = c.get('attacker') or 'magneto', c.get('defender') or 'ryu'
    an, dn = A.replace('_', ' ').title(), D.replace('_', ' ').title()
    side = (c.get('explorer') or {}).get('side')
    dmg = c.get('damage') or {}
    ev = {k for _, k in c.get('events') or []}
    # the defender's damage key; in a mirror match the defender's is marked (the names collide)
    dk = f'{D} (defender)' if A == D else D
    # damage counts from hits and throws only: chip on a block takes life but gains nothing
    to_d = (dmg.get(dk) or 0) if ev & DEF_HURT else 0
    to_a = sum(v or 0 for k, v in dmg.items() if k != dk) if ev & ATT_HURT else 0
    # a hit the attacker's armour takes (Sentinel, Hulk, Juggernaut) still does its damage, only
    # without hitstun: counted as damage, kept apart as 'absorbed' (written on the cell). Where
    # the attacker was also really hit the two can't be told apart and it all counts as a hit.
    absorbed = sum(v or 0 for k, v in dmg.items() if k != dk) if 'att_armour' in ev and not ev & ATT_HURT else 0
    c['absorbed'] = {A: absorbed} if absorbed else None
    adv = c.get('adv')
    out = []
    trade = (c.get('explorer') or {}).get('short') == 'trade'
    why = ((c.get('explorer') or {}).get('ev') or {}).get('why') or ''
    # absorbed damage passes only where the reason names the armour (and what went on after it)
    if absorbed and 'armour' not in why.lower():
        out.append(f"{an}'s armour absorbed {absorbed} damage, and no reason recorded names the armour")
    if side == 'M' and not to_d:
        out.append(f'{an} gains, but {dn} took no damage')
    if side == 'M' and to_a and not trade:
        out.append(f'{an} gains, but took {to_a} damage')
    if side == 'R' and not to_a and not absorbed:
        out.append(f'{dn} gains, but {an} took no damage')
    if side == 'R' and to_d and not trade:
        out.append(f'{dn} gains, but took {to_d} damage')
    if trade and not (to_d and to_a):
        out.append(f'a trade, but only one side took damage ({dn} {to_d}, {an} {to_a})')
    if side == 'N' and not trade and (to_d or to_a):
        out.append(f'even, but damage was done ({dn} {to_d}, {an} {to_a})')
    # one sign everywhere: the defender's free frame minus the attacker's. Free frames are keyed
    # by name, or "defender"/"attacker" (the only keys in a mirror match)
    for a_k, f_k in (('adv', 'free'), ('adv_first', 'free_first')):
        a, f = c.get(a_k), c.get(f_k) or {}
        fd = f.get('defender') if A == D or D not in f else f.get(D)
        fa = f.get('attacker') if A == D or A not in f else f.get(A)
        if a is not None and (fd is None or fa is None or fd - fa != a):
            out.append(f"{a_k} {a} is not {dn}'s free frame minus {an}'s ({f or None})")
    # (adv_first_why, written by the all-pairs test: the measured reason there is none, e.g. no
    # contact before the follow-up, or the follow-up hit before the loser was free)
    if adv is not None and 'adv_first' in c and c['adv_first'] is None and not c.get('adv_first_why'):
        out.append('an advantage at the end, but none measured after the first exchange')
    # a lead called out of reach must have been played out with every approach the leader has
    fol = ((c.get('explorer') or {}).get('ev') or {}).get('follow') or {}
    if fol.get('miss'):
        tried = c.get('approaches') or {}
        for k in fol.get('try') or []:
            if k != 'walk' and (tried.get(k) or {}).get('result') != 'PASS':
                out.append(f"called out of reach, but the {k} approach {'landed' if k in tried else 'was not played out'}")
    if trade and not why:
        out.append('a trade with no reason recorded for who comes out ahead')
    if side == 'N' and adv and not why:
        out.append(f"even, but {an if adv > 0 else dn} is {abs(adv)} frame{'s' if abs(adv) > 1 else ''} ahead with no reason recorded")
    if side in ('M', 'R') and adv and (adv > 0) != (side == 'M') and not why:
        out.append(f"{an if side == 'M' else dn} gains, but {an if adv > 0 else dn} is {abs(adv)} ahead afterwards with no reason recorded")
    return out


FIRST = {'ryu_block': 'after the block', 'mag_block': 'after the block', 'psy_block': 'after the block',
         'ryu_hit': 'after the hit', 'mag_hit': 'after the hit', 'psy_hit': 'after the hit on Psylocke',
         'ryu_thrown': 'after the throw', 'mag_thrown': 'after the throw',
         # test_wakeup_all.py's and test_sentinel.py's names: att_ the attacker, def_ the defender
         'def_block': 'after the block', 'att_block': 'after the block',
         'def_hit': 'after the hit', 'att_hit': 'after the hit', 'att_armour': 'after the hit on the armour',
         'def_thrown': 'after the throw', 'att_thrown': 'after the throw'}


def first_contact(events):
    for _, k in events or []:
        if k in FIRST:
            return FIRST[k]
    return 'with no contact'


def firsts(path):
    """{(a, d, tr): (adv, events, free)} from a run with the follow-ups off"""
    out = {}
    for r in json.loads(Path(path).read_text(encoding='utf-8')):
        d = r.get('detail') or ''
        i = d.find('RESULT ')
        if i >= 0:
            rec, _ = DEC.raw_decode(d[i + len('RESULT '):])
            out[(rec['a'], rec['d'], rec['tr'])] = (rec.get('adv'), rec.get('events'), rec.get('free'))
    return out


def main(path, first=None):
    report = json.loads(Path(path).read_text(encoding='utf-8'))
    fst = firsts(first) if first else {}
    OUT.mkdir(exist_ok=True)
    by_pair = {}
    for rec in records(report, Path(path).resolve().parent):
        by_pair.setdefault(f"{rec['attacker']}_{rec['defender']}", []).append(rec)
    for pair, recs in by_pair.items():
        # an approach run (a lead called out of reach, played out with one way of closing in) goes
        # on its cell as evidence, not as the cell
        variants = [c for c in recs if (c.get('consequence') or {}).get('approach')]
        recs = [c for c in recs if not (c.get('consequence') or {}).get('approach')]
        f = OUT / f'{pair}.json'
        old = json.loads(f.read_text(encoding='utf-8'))['cells'] if f.exists() else []
        key = lambda c: (c['a'], c['d'], c['tr'])
        cells = {key(c): c for c in old}
        for c in recs:
            o = cells.get(key(c))
            # (only for a record without its own: the all-pairs test measures its first exchange
            # itself, and a fresh value must not be overwritten by a stale one)
            if o and 'adv_first' not in c and o.get('events') == c.get('events') and 'adv_first' in o:
                for k in ('adv_first', 'events_first', 'free_first'):
                    if k in o:
                        c[k] = o[k]
            # a rerun without --video keeps the clip it last had, if the cell played out the same
            if not c.get('clip') and o and o.get('clip') and o.get('events') == c.get('events'):
                c['clip'] = o['clip']
            if o and o.get('approaches') and 'approaches' not in c:
                c['approaches'] = o['approaches']
            cells[key(c)] = c
        for v in variants:
            m = cells.get(key(v))
            if m:
                m.setdefault('approaches', {})[v['consequence']['approach']] = {
                    k: v.get(k) for k in ('test', 'result', 'events', 'damage', 'consequence', 'clip')}
        for c in cells.values():
            if key(c) in fst:
                c['adv_first'], c['events_first'], c['free_first'] = fst[key(c)]
            if 'adv_first' in c and 'events_first' in c:
                c['adv_first_after'] = first_contact(c['events_first'])
                # the end differs from the first exchange where something more happened after it
                # "after the follow-up" only where one landed after the first exchange: a guard held
                # after a hit changes nothing to measure from
                cq = c.get('consequence') or {}
                first_at = next((f for f, k in c['events_first'] or [] if k in FIRST), None)
                c['adv_after'] = ('after the follow-up' if cq.get('hit') is not None and first_at is not None
                                  and cq['hit'] > first_at else c['adv_first_after'])
        # every cell of the file, not only the new ones: a stored result from an older check
        # would otherwise be printed as if current
        for c in cells.values():
            c['consistency'] = consistency(c) or None
        out = {'note': 'Measured by the wake-up tests; written by tests/autotest/wakeup_results.py.',
               'cells': sorted(cells.values(), key=lambda c: (c['tr'], c['d'], c['a']))}
        f.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        n = sum(1 for c in out['cells'] if c.get('result') == 'PASS')
        print(f'{f.relative_to(HERE.parent.parent)}: {len(out["cells"])} cells, {n} pass')
        bad = [c for c in out['cells'] if c.get('consistency')]
        print(f'  {len(bad)} cells whose verdict disagrees with their own measurements:')
        for c in bad:
            print(f"  - {c['test']}: {c['explorer']['side']} {c['explorer']['short']!r}: " + '; '.join(c['consistency']))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['--recheck']:
        # the check alone, over every stored pair (after the check itself changed)
        for f in sorted(OUT.glob('*.json')):
            d = json.loads(f.read_text(encoding='utf-8'))
            for c in d['cells']:
                c['consistency'] = consistency(c) or None
            f.write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
            bad = [c for c in d['cells'] if c['consistency']]
            print(f'{f.name}: {len(d["cells"])} cells, {len(bad)} flagged')
        sys.exit(0)
    first = None
    if '--first' in a:
        i = a.index('--first')
        first = a[i + 1]
        del a[i:i + 2]
    main(a[0] if a else str(HERE.parent.parent / 'build' / 'autotest_wakeup' / 'report.json'), first)
