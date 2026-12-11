"""GM Mode rotation timelines: a 48-minute game cut into 16 blocks of 3 minutes, five names per block.
Minutes and the timeline are two views of the same plan: set minutes and the timeline is generated from them; edit the timeline and
the minutes follow (3 minutes per block played).  The engine substitutes at the next dead ball so the right five are on the floor."""
NB, BL = 16, 3.0


def minutes(grid):
    m = {}
    for blk in grid:
        for i in blk: m[i] = m.get(i, 0.0) + BL
    return m


def generate(players, starters):
    """players: [dict(id, tmin, pos, ovr)], starters: five ids. Returns a 16 x 5 grid that honours each man's minutes."""
    ps = [p for p in players if (p.get('tmin') or 0) > .4]
    if len(ps) < 5: ps = sorted(players, key=lambda p: -p['ovr'])[:max(5, len(players))]
    tot = sum(p['tmin'] for p in ps) or 1.0
    need = {p['id']: p['tmin'] * (NB * 5) / tot for p in ps}          # blocks each man should play (sums to 80)
    pos = {p['id']: p['pos'] for p in players}; ovr = {p['id']: p['ovr'] for p in players}
    grid = []; streak = {i: 0 for i in need}; rest = {i: 9 for i in need}
    st = [s for s in starters if s in need][:5]
    for b in range(NB):
        left = NB - b
        def score(i):
            s = need[i] / left * 10.0 + ovr[i] * .02
            if b == 0 and i in st: s += 100
            if b == 8 and i in st: s += 14                                   # starters open the second half
            if streak[i] >= 3: s -= 3.5 * (streak[i] - 2)                    # nobody plays 12+ straight minutes
            if rest[i] >= 2 and streak[i] == 0: s += 1.2
            if need[i] <= .01: s -= 100
            if b in (3, 4, 7, 11, 12) and i in st[:2] and streak[i] >= 2: s -= 4    # stagger the two best starters' rests
            return s
        pick = sorted(need, key=lambda i: -score(i))[:5]
        for grp, k in (('B', 1), ('G', 2)):                                  # keep a big and two guards on the floor when the roster allows
            inn = lambda i: (pos[i] in ('PF', 'C')) if grp == 'B' else (pos[i] in ('PG', 'SG'))
            while sum(1 for i in pick if inn(i)) < k:
                cand = [i for i in need if i not in pick and inn(i) and need[i] > .5]
                vic = [i for i in pick if not inn(i) and sum(1 for j in pick if (pos[j] in ('PF', 'C')) == (pos[i] in ('PF', 'C'))) > 1]
                if not cand or not vic: break
                pick[pick.index(min(vic, key=score))] = max(cand, key=score)
        for i in need:
            if i in pick: need[i] -= 1; streak[i] += 1; rest[i] = 0
            else: streak[i] = 0; rest[i] += 1
        grid.append(pick)
    return grid


def view(L, ab):
    t = L['teams'][ab]; tl = t.get('timeline') or {}
    return dict(on=bool(tl.get('on')), grid=tl.get('grid') or [], block=BL, starters=list(t['starters']))
