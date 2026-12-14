"""Helpers for the parity demos (test_base.py and test_parity_drafts.py)."""


def until_hit(s, label, timeout=30):
    """Side 2's hitstop starts again (a new hit or block)."""
    dz = f'{s.pt[1].dizzy}~=0'
    s.until(f'{s.pt[1].hitstop}==0 or {dz}', timeout, f'{label}: hitstop over')
    s.until(f'{s.pt[1].hitstop}>0 or {dz}', timeout, label)


def dizzy_at(r, tag='w'):
    """(side 2's health drops before the dizzy flag, whether the dizzy counter
    +0x1E1 only fell until then: no reset), or (None, ...) with no dizzy."""
    rows = [d for _, _, d in r.watches.get(tag, [])]
    hits, kept = 0, True
    for a, b in zip(rows, rows[1:]):
        if b['dz']:
            return hits, kept
        if b['hp'] < a['hp']:
            hits += 1
        if b['stun'] > a['stun']:
            kept = False
    return None, kept
