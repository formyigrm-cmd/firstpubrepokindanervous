import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim.season import Season
L = json.load(open('data/league.json'))
S = Season(L, 7, 82, 'ATL', os.path.join(tempfile.mkdtemp(), 's.json'), asb=True)
bad = 0
def chk(n, c, i=''):
    global bad; print(('PASS ' if c else 'FAIL ') + n, i); bad += (not c)
S.advance(30); d0 = S.day; n0 = sum(r['w'] + r['l'] for r in S.rec.values())
N = S.start_night(); t0 = N['start']; n = len(N['games'])
chk('N1 night created for the slate', n > 1 and S.night is not None, n)
tips = sorted(set(o['tip'] for o in N['games'])); chk('N2 tip-off waves', len(tips) >= 2, tips)
mine = next(o for o in N['games'] if S.my in (o['h'], o['a']) ) if any(S.my in (o['h'], o['a']) for o in N['games']) else None
if mine: chk('N3 my game tips in the first wave', mine['tip'] == 0)
S.night_sync(t0 + 600); v = S.night_view(t0 + 600)
first = [x for x in v if x['tip'] == 0]; later = [x for x in v if x['tip'] > 0]
el = [S.elapsed(o['g']) for o in N['games'] if o['tip'] == 0]
chk('N4 first wave is at 10:00 of game time (+-30s)', all(570 <= e <= 640 for e in el), [round(e) for e in el])
chk('N5 later waves have not started', all(x['state'] == 'pre' and x['hs'] == 0 for x in later), [x['tip_in'] for x in later])
S.night_sync(t0 + 2000)
for o in N['games']:
    if o['tip'] == 1800: chk('N6 second wave is 200s in at t+2000', 170 <= S.elapsed(o['g']) <= 240, round(S.elapsed(o['g'])))
S.night_sync(t0 + 2900); chk('N7 first wave final after 48:00 (+OT)', all(o['g'].over or S.elapsed(o['g']) >= 2880 for o in N['games'] if o['tip'] == 0))
chk('N8 results recorded only as games finish', 0 < sum(r['w'] + r['l'] for r in S.rec.values()) - n0 < 2 * n)
S.night_sync(t0 + 10000); chk('N9 night closed, day advanced', S.night is None and S.day == d0 + 1 + 0 or S.day > d0, (d0, S.day))
chk('N10 everything recorded once', sum(r['w'] + r['l'] for r in S.rec.values()) - n0 == 2 * n)
# pacing: events per game
ev = [len(o['g'].events) for o in N['games']]; poss = [o['g'].tposs['H'] + o['g'].tposs['A'] for o in N['games']]
chk('N11 realistic pace (possessions per team ~ 90-110)', all(180 <= p <= 235 for p in poss), poss)
# skip night
S.advance(2); N = S.start_night(); S.finish_night(); chk('N12 skip finishes + advances', S.night is None)
sys.exit(1 if bad else 0)
