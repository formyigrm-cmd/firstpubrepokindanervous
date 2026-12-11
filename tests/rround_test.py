"""Postseason round recaps + scoreboard records."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim.season import Season; from sim import recap as R
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''))
L = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'league.json')))
S = Season(L, seed=8, my_team='BOS', asb=True); S.advance_to_end()
T('Q1 no round recap before the postseason has games', 'error' in R.build_round(S, 1, str, 'BOS'))
S.po_step('day'); S.po_step('day')
rs = R.rounds_status(S); T('Q2 live rounds are reported', any(x['games'] for x in rs), [(x['r'], x['status']) for x in rs])
S.po_step('end')
rs = R.rounds_status(S); T('Q3 every round is done after the Finals', all(x['status'] == 'done' for x in rs) and len(rs) == 5)
tot = 0
for r in range(5):
    b = R.build_round(S, r, str, 'BOS'); tot += b['stats']['games']
    T('Q4.%d round %d recap has games, best performance and injuries list' % (r, r), b['stats']['games'] > 0 and b['best'] and isinstance(b['injuries'], list))
    if r: T('Q5.%d round %d series all complete with a winner' % (r, r), all(s['done'] and s['winner'] for s in b['series']) and all(len(s['games']) == s['wh'] + s['wl'] for s in b['series']))
T('Q6 round games add up to every postseason game', tot == len(S.po_log), (tot, len(S.po_log)))
f = R.build_round(S, 4, str, 'BOS'); T('Q7 Finals recap names the champion and Finals MVP', f['champion'] == S.champion and f['finals_mvp'])
T('Q8 series carry seeds, sweeps and a series star', all(s['hi_seed'] for s in R.build_round(S, 1, str)['series']) and all(s['mvp'] for s in R.build_round(S, 1, str)['series']))
rec = R._records(S, 20); T('Q9 records after a day add up', sum(w for w, l in rec.values()) == sum(l for w, l in rec.values()))
print('ALL PASS' if all(ok) else 'SOME FAIL', sum(ok), '/', len(ok))
