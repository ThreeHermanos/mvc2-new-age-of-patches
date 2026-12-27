"""Ryu parries every hit of Iron Man's Proton Cannon and Ken's Shoryu Reppa that reaches him, then punishes
(tools/autotest/parry_scenes.py). Each scene also runs with the taps left out, and with the same taps on a
build without Parry: there the hyper hits him."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'autotest'))
from dsl import test, VS_STOP  # noqa: E402
from parry_scenes import SCENES, parries, seq, taps  # noqa: E402

def scene_test(key, kind):
    sc = SCENES[key]
    on = kind != 'Parry off'
    title = {'demo': f"Ryu parries {sc['name']}", 'no taps': f"{sc['name']} with no taps",
             'Parry off': f"{sc['name']} with the same taps and Parry off",
             'guarded': f"{sc['name']} parried, then the punish against a foe holding back"}[kind]

    @test('parry_demo', title, features=['quick_training'] + (['parry'] if on else []), p1=sc['p1'], p2=sc['p2'],
          timeout=3000)
    def _(s):
        p, q = s.pt[0], s.pt[1]
        s.neutral()
        s.place(-sc['gap'] / 2, sc['gap'] / 2)
        s.wait(20)
        s.clip_start()
        s.wait(30)
        s.sync_speed()
        s.watch('w', hp=p.health, act=p.act, hurt=p.r1, stop=p.hitstop, guard=p.guard_timer, lever=p.lever,
                held=p.held, x=p.x, foe_hp=q.health, foe_act=q.act, foe_stop=q.hitstop, foe_x=q.x, foe_y=q.y,
                flash=f'u8({VS_STOP})', tap=f"u8({s.sym('parry.table')})" if on else '0')
        s.mark('go')
        s.p2.seq(sc['foe'] + [(5, [], 1)], wait=False)
        if kind != 'no taps':
            s.p1.seq(seq(taps(sc)), wait=False)
        t = 0
        if kind in ('demo', 'guarded'):
            t = sc['punish'][0][0]
            if kind == 'guarded':
                s.wait(60)
                s.p2.guard('stand')
                t -= 60
            s.wait(t)
            s.p1.seq(seq(sc['punish'], sc['punish'][0][0]), wait=False)
            t = sc['punish'][0][0]
        s.wait(sc['length'] - t)
        s.unwatch('w')
        s.clip_stop()

        def dump(r):
            out = os.environ.get('PARRY_LOG')
            if out:
                go = r.marks['go'][0]
                (Path(out) / f'{key}-{kind}.json'.replace(' ', '_')).write_text(json.dumps(
                    {'go': go, 'clip': r.clip, 'rows': [[v, d] for v, _, d in r.watches['w']]}))
            return True
        s.check('log', dump)
        if kind in ('demo', 'guarded'):
            s.check('every hit parried', lambda r: r.eq([x[0] for x in parries(r.watches['w'], r.marks['go'][0])],
                                                        sc['hits'], 'frames of the parries'))
            s.check('no damage or chip', lambda r: r.eq(r.drops('w', 'hp'), [], 'damage to Ryu'))
            s.check('never hit', lambda r: r.eq(max(r.values('w', 'hurt')), 0, "Ryu's hitstun state (+0x05)"))
            s.check('never in block stun', lambda r: r.eq(max(r.values('w', 'guard')), 0, 'guard timer (+0x1DE)'))
            s.check("the parry's freeze", lambda r: r.true(
                all(a >= 14 and (key != 'ken' or b == a + 8) for _, a, b in parries(r.watches['w'], r.marks['go'][0])),
                'freeze of (Ryu, attacker) at each parry', '15 game frames for Ryu whatever the hit, Ken 8 longer',
                [(a, b) for _, a, b in parries(r.watches['w'], r.marks['go'][0])]))
            s.check('punish', lambda r: r.true(bool(r.drops('w', 'foe_hp')), 'damage to the attacker', 'some',
                                               r.drops('w', 'foe_hp')))
        else:
            s.check('it hits him', lambda r: r.true(len(r.drops('w', 'hp')) >= 5 and not parries(
                r.watches['w'], r.marks['go'][0]), 'damage to Ryu', 'the hyper hits', r.drops('w', 'hp')))


for _k in SCENES:
    for _kind in ('demo', 'no taps', 'Parry off', 'guarded'):
        scene_test(_k, _kind)
