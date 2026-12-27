"""Traces of wake-up explorer cells, Magneto vs Ryu, for the media simulation (tools/simulate.py).

Each test plays one cell of test_wakeup.py's matrix exactly as that file does (the knockdown, the
setup, both sides' options and the follow-up), and logs, every frame, what each side shows and
where: the animation (+0x159 group, +0x158 entry), the sprite drawn (+0x144), the frame's
remaining time (+0x142), the facing it is drawn with (+0x130), the position, the hit-stop
(+0x1A0), the action (+0x1D0) and the sound the animation frame asks for (+0x14C), the hyper
combo and snapback stop (vs_sys_work.game_stop, each side's hyper_stop_flag, stop_move_flag), and
the camera's eye (eye_now, 8C1F9CD8). Every game frame is a row, frozen ones included. The check
writes the log to build/sim/trace_<cell>.json, where tools/simulate.py reads it to score a
simulated scene against the game, frame by frame.

  set WAKEUP_NOCP=1
  python tools/autotest/run.py --file sim_trace --video        traces and the game's own footage
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402
from dsl import test  # noqa: E402

# test_wakeup.py's setup and log reading; importing it registers its cells, so they are taken back out
_n = len(dsl.REGISTRY)
import test_wakeup as W  # noqa: E402
del dsl.REGISTRY[_n:]

OUT = HERE.parents[1] / 'build' / 'sim'
SIDES = {'r': W.RYU, 'm': W.MAG, 'p': W.PSY, 'c': W.CAP}


def fields(s):
    out = {}
    for k, slot in SIDES.items():
        c = s.c[slot]
        out.update({f'{k}_g': c.field(0x159), f'{k}_i': c.field(0x158), f'{k}_spr': c.field(0x144, 's32'),
                    f'{k}_ctr': c.field(0x142, 's8'), f'{k}_dd': c.field(0x130, 's16'), f'{k}_x': c.x,
                    f'{k}_y': c.y, f'{k}_hs': c.hitstop, f'{k}_act': c.act, f'{k}_se': c.field(0x14C),
                    f'{k}_be': c.be,
                    # the hyper combo / snapback stop: its side's bit (+0x248), the frames into it
                    # (+0x249), and whether this work moves through its own side's stop (+0x3F0)
                    f'{k}_hsf': c.field(0x248), f'{k}_hst': c.field(0x249, 's8'), f'{k}_smv': c.field(0x3F0),
                    # the draw priority pl_prio_set gave it (+0x024, 1 front to 6 back), its animation
                    # frame's cg_prio (+0x148), its routine_1 (+0x005), its side (pl_no +0x002), its place
                    # in its team (team_no +0x411) and among the six player works (work_no +0x1A4), its
                    # stance (+0x1F9, 2 in the air) and prio_ofs (+0x325)
                    f'{k}_pr': c.field(0x024, 's8'), f'{k}_cgp': c.field(0x148, 's8'), f'{k}_r1': c.field(0x005),
                    f'{k}_pn': c.field(0x002), f'{k}_tn': c.field(0x411), f'{k}_wn': c.field(0x1A4),
                    f'{k}_st': c.field(0x1F9), f'{k}_po': c.field(0x325)})
    # the fight's stop (vs_sys_work.game_stop, 8C2895F6: a bit for each side whose flash holds the
    # game) and the hyper background showing (hyper_bg_req, 8C289666). The log has a row for every
    # game frame, frozen ones included: a trace's frame numbers count the stop's frames
    out.update({'stop': dsl.read_expr('0x8C2895F6', 'u8'), 'hbg': dsl.read_expr('0x8C289666', 'u8')})
    # the camera's eye (scr.c's eye_now, copied into scr_work.eye[0] every frame): x across, y up
    out.update({'cam_x': dsl.read_expr('0x8C1F9CD8', 'f32'), 'cam_y': dsl.read_expr('0x8C1F9CDC', 'f32')})
    return out


def name(a, d, tr, call):
    """the trace's file name stem: trace_<attack>_<defence>[_tr][_call]"""
    return f'trace_{a}_{d}' + ('_tr' if tr else '') + ('_call' if call else '')


# every cell of the explorer's main matrix that test_wakeup.py plays: True Reversals only on the
# Shoryuken row, and each with and without Ryu's assist call
for cell in W.MATRIX['cells']:
    a, d, tr, call = cell['a'], cell['d'], cell['tr'], cell.get('call', False)
    if (tr and d != 'srk') or d == 'tag':
        continue                          # (the raw tag's are test_wakeup_tag.py's)
    title = f'{d} vs {a}' + (' (True Reversals)' if tr else '') + (' (call)' if call else '')

    def body(s, a=a, d=d, tr=tr, call=call, cell=cell, title=title):
        conseq = W.CONSEQ.get((d, a, tr))
        follow = conseq[2] if conseq else ()
        if call:
            follow = list(conseq[2]) if conseq and conseq[0] == 'M' else \
                [(max(20, max(e[0] for e in W.magneto(a)[1]) + 2), 2, 'hold', 1)]
            follow += W.CALL
        elif not conseq and cell['side'] == 'M' and cell['ev'].get('k') == 'hitR':
            follow = [(cell['ev']['at'] + 2, 2, 'hold', 4 if d == 'tech' else 1)]
        s.watch('sim', **fields(s))
        W.setup(s, a, 'srk_f2' if d == 'srk' and not tr else d, at=cell['ev'].get('at'), follow=follow,
                cell_id=W.slug(title), cap=call)
        s.unwatch('sim')

        def save(r):
            o = W.observe(r)
            OUT.mkdir(parents=True, exist_ok=True)
            rows = [[v, g, dd] for v, g, dd in r.watches.get('sim', [])]
            (OUT / (name(a, d, tr, call) + '.json')).write_text(json.dumps({
                'cell': {'a': a, 'd': d, 'tr': tr, 'call': call, 'short': cell['short']}, 'title': title,
                'slug': W.slug(title), 'anchor': r.marks.get('anchor', (None,))[0], 'f1': o and o.get('f1'),
                'clip': r.clip, 'rows': rows}), encoding='utf-8')
            return r.true(bool(rows) and o is not None and o.get('f1') is not None, 'the trace',
                          'a log with frame 1', f'{len(rows)} rows')
        s.check('trace written', save)

    test('sim_trace', title, features=['true_reversal'] if tr else [], p1=W.P1_ASSIST if call else W.P1,
         p2=W.P2, timeout=2400)(body)


# Ryu's "↑ on frame 1, then a move" rows (truelow.json) against each setup: no verdict is held against them, they are
# read from these traces (cast_measured.py). Magneto guards once his setup is done, as test_wakeup_all.py has him
for r in W.UP.values():
    for a in W.ATK:
        title = f"{r['id']} vs {a}"

        def body(s, a=a, r=r, title=title):
            last = max(e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in W.magneto(a)[1]) + 1
            follow = [] if a == 'bait' else [(last, 2, 'hold', 1)]
            s.watch('sim', **fields(s))
            W.setup(s, a, r['id'], at=40, follow=follow, cell_id=W.slug(title))
            s.unwatch('sim')

            def save(q):
                o = W.observe(q)
                rows = [[v, g, dd] for v, g, dd in q.watches.get('sim', [])]
                f1 = o and o.get('f1')
                OUT.mkdir(parents=True, exist_ok=True)
                (OUT / (name(a, r['id'], False, False) + '.json')).write_text(json.dumps({
                    'cell': {'a': a, 'd': r['id'], 'tr': False, 'call': False, 'short': ''}, 'title': title, 'slug': W.slug(title),
                    'anchor': q.marks.get('anchor', (None,))[0], 'f1': f1, 'events': [[f, k] for f, k in (o or {}).get('events', [])], 'rows': rows}), encoding='utf-8')
                return q.true(bool(rows) and f1 is not None, 'the trace', 'a log with frame 1', f'{len(rows)} rows')

            def played(q):
                o = W.observe(q)
                good, why = W.setup_ok(q, o, a)
                q.say(f"seen (frame: event): {', '.join(f'{f}: {k}' for f, k in o['events']) or 'nothing'}")
                began = next((v - o['f1'] + 1 for v, d in o['log'] if v >= o['f1'] and d['r_act'] in (21, 28, 29, 30)), None)
                stopped = min((o[k] for k in ('ryu_hit', 'ryu_thrown', 'ryu_block') if o.get(k, 0) >= 1), default=None)
                return q.true(good and (began == r['starts'] or (began is None and stopped is not None and stopped <= r['starts'])),
                              'the setup, and the move on its frame', f"on {r['starts']}, or stopped by then", f'{began}, stopped {stopped}; {why}')
            s.check('trace written', save)
            s.check('played', played)

        test('sim_trace', title, features=[], p1=W.P1, p2=W.P2, timeout=2400)(body)
