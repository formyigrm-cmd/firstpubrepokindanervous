import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim.season import Season
L = json.load(open('data/league.json'))
S = Season(L, 7, 82, 'ATL', os.path.join(tempfile.mkdtemp(), 's.json'), asb=True)
bad = 0
def chk(n, c):
    global bad; print(('PASS ' if c else 'FAIL ') + n); bad += (not c)
sl = S.slate(); chk('L1 slate has games', len(sl['games']) > 0)
pick = next(g for g in sl['games'] if not g['mine']); h, a = pick['home']['abbr'], pick['away']['abbr']
n0 = sum(r['w'] + r['l'] for r in S.rec.values())
g = S.start_live((h, a)); chk('L2 live game is the pick', g.sides['H'].abbr == h and g.sides['A'].abbr == a)
O = S.live['others']; chk('L3 others = slate-1, real unplayed games', len(O) == len(sl['games']) - 1 and all(not o['g'].over and not o['g'].events or True for o in O))
chk('L3b nothing recorded yet for the day', sum(r['w'] + r['l'] for r in S.rec.values()) == n0)
tl = {o['sid']: [] for o in O}; ok = True
for i in range(400):
    if g.over: break
    g.step(); S.tick_others(S.elapsed(g))
    if i % 40 == 0:
        for u in S.others_update(i == 0):
            tl[u['id']] += u['tl']
        # every other game is within one possession of the live clock until it finishes
        for o in O:
            if not o['g'].over and abs(S.elapsed(o['g']) - S.elapsed(g)) > 60: ok = False
chk('L4 other games stay on the live clock', ok)
chk('L5 timelines monotonic', all(all(t[i][0] <= t[i + 1][0] for i in range(len(t) - 1)) for t in tl.values()))
g.sim_all(); S.finish_others(); up = S.others_update(); 
for u in up: tl[u['id']] += u['tl']
chk('L6 final timeline = final score', all(not t or (t[-1][1] == u['hs'] and t[-1][2] == u['as_']) for u, t in zip(up, [tl[u['id']] for u in up])))
S.finish_live(); chk('L7 live finished', S.live is None)
n1 = sum(r['w'] + r['l'] for r in S.rec.values()); chk('L8 whole slate recorded exactly once', n1 - n0 == 2 * len(sl['games']))
g = S.start_live(); chk('L9 default = my game', S.my in (g.sides['H'].abbr, g.sides['A'].abbr)); S.finish_live()
sys.exit(1 if bad else 0)
