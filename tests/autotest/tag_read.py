"""What came of a raw tag on wake-up, read from the play: test_pair_tag.py's verdict, and reread() for the plays already
recorded (att_measured.py, cast_measured.py), so a rule changed here reaches their cells without playing them again."""
ACT_CHANGE = 0x1C                        # N_CHANGE: going out, or coming in


def verdict(o):
    """the cell as it came out (allchars.ts Cell: side, short, title, ev), names left as {D} {P} {A}.
    o: tag, the frame the tag starts; in, the partner's first; kick, his kick's contact; over, the frame he lands from it; seen,
    [frame, who, what, life]; free, the attacker's and the partner's first free frames after the kick"""
    at = lambda who, kind, a=-1, b=999: next((f for f, w, k, _ in o['seen'] if w == who and k == kind and a <= f <= b), None)
    if o['tag'] is None:
        h = min((f for f in (at('def', 'hit'), at('def', 'dmg'), at('def', 'thrown')) if f is not None), default=None)
        if h is None:
            return {'side': 'N', 'short': 'no tag', 'title': 'The tag never starts', 'ev': {'k': 'none'}}
        if at('def', 'thrown') == h:
            return {'side': 'M', 'short': 'thrown', 'title': f'Thrown on frame {h}, before the tag can start', 'ev': {'k': 'thrR', 'at': h}}
        return {'side': 'M', 'short': 'hit', 'title': f'Hit on frame {h}, before the tag can start', 'ev': {'k': 'hitR', 'at': h, 'how': 'hi', 'by': 'att'}}
    armour = at('def', 'dmg', -1, o['tag'])
    pre = f'The armour takes the hit on {armour}; ' if armour is not None and at('def', 'hit', -1, o['tag']) is None else ''
    cap = lambda s: s[0].upper() + s[1:]
    # (before anything of the partner's: armour holds the tag in its hit stop, and a later hit that breaks it stops the tag, so nobody comes in)
    late = min((f for f in (at('def', 'hit', o['tag'] + 1), at('def', 'thrown', o['tag'] + 1)) if f is not None), default=None)
    if late is not None:
        taken = [f for f, w, k, _ in o['seen'] if w == 'def' and k == 'dmg' and f < late] if pre else []
        pre = f'The armour takes the hits on {", ".join(map(str, taken[:-1]))} and {taken[-1]}; ' if len(taken) > 1 else pre
        return {'side': 'M', 'short': 'hit', 'title': cap(pre + f'{{D}} is hit on frame {late}, going out'), 'ev': {'k': 'hitR', 'at': late, 'how': 'hi', 'by': 'att'}}
    if o['in'] is None:
        return {'side': 'N', 'short': 'no partner', 'title': 'The partner never comes in', 'ev': {'k': 'none'}}
    k = o['kick']
    fa, fc = o['free']['att'], o['free']['cap']
    if k is None:
        # (the kick meets nobody, and he is as open as after a blocked one)
        hit = at('cap', 'hit', o['in'] + 1)
        if hit is not None:
            return {'side': 'M', 'short': 'punished', 'title': cap(pre + f'the kick misses, and {{A}} hits {{P}} on frame {hit}'), 'ev': {'k': 'punish', 'at': hit, 'from': fa or hit}}
        return {'side': 'N', 'short': 'tag gets out', 'title': cap(pre + '{D} gets out; the kick meets nobody'), 'ev': {'k': 'none', **({'over': o['over']} if o.get('over') else {})}}
    if at('psy', 'hit', k, k) or at('psy', 'dmg', k, k):
        return {'side': 'R', 'short': 'hits Psylocke', 'title': cap(pre + '{P}\'s kick hits Psylocke'), 'ev': {'k': 'hitPsy', 'at': k, 'then': 0}}
    if at('att', 'hit', k, k) or at('att', 'dmg', k, k) and not at('att', 'block', k, k):
        return {'side': 'R', 'short': 'tag hits', 'title': cap(pre + f'{{P}}\'s kick hits {{A}} on frame {k}'), 'ev': {'k': 'hitM', 'at': k, 'by': 'tag'}}
    hit = at('cap', 'hit', k + 1)
    if hit is not None and at('cap', 'dmg', k + 1):
        return {'side': 'M', 'short': 'punished', 'title': cap(pre + f'{{A}} blocks {{P}}\'s kick and hits him on frame {hit}'),
                'ev': {'k': 'punish', 'at': hit, 'blocked': k, 'from': fa or k + 28}}
    return {'side': 'N', 'short': 'block, {A} ahead' if fa and (fc is None or fa < fc) else 'block', 'title': cap(pre + f'{{A}} blocks {{P}}\'s kick on frame {k}'),
            'ev': {'k': 'blk', 'at': k, 'from': k, 'crouch': False, 'by': 'att'}}


def reread(t):
    """a recorded play's verdict by today's rules. Only the ones that say nothing landed are read again: the others rest on
    fields the recording doesn't keep (the free frames)"""
    v = t['verdict']
    if v['side'] != 'N' or v['short'] not in ('no partner', 'tag gets out'):
        return v
    fr = {q[0] - t['f1'] + 1: q[2] for q in t['rows']}
    first = lambda p, a: next((f for f in sorted(fr) if f >= a and p(fr[f])), None)
    came = first(lambda u: u.get('c_be'), 1)
    seen = [[f, *k.split('_', 1), 0] for f, k in t['events']]
    return verdict({'tag': first(lambda u: u['r_act'] == ACT_CHANGE, -3), 'in': came, 'seen': seen,
                    'kick': next((f for f, w, *_ in seen if came and f > came and w in ('att', 'psy')), None),
                    'over': came and first(lambda u: u['c_y'] <= 0, came + 1), 'free': {'att': t.get('follow'), 'cap': None}})
