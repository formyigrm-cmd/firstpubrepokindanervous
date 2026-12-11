"""Weekly recap: week boundaries, contents, trades/injuries land in the right week, survives save/load."""
import json, sys, os, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import sim.gm as G, sim.recap as RC, server
from sim.season import Season
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
BASE = json.load(open(os.path.join(ROOT, 'data', 'league.json')))
S = Season(BASE, seed=9, my_team='NYK')
T('R0 no recap before a full week', RC.weeks_done(S) == 0)
S.advance(6); T('R1 6 days is not a week', RC.weeks_done(S) == 0)
S.advance(1); T('R2 7 days = week 1', RC.weeks_done(S) == 1 and RC.week_total(S) >= 19, (RC.weeks_done(S), RC.week_total(S)))
S.advance(14)
r = RC.build(S, 2, [], server.date_of, 'NYK'); r1 = RC.build(S, 1, [], server.date_of, 'NYK')
days = {g['day'] for g in r['games']}
T('R3 week 2 games all fall inside days 7-13', days and min(days) >= 7 and max(days) <= 13, sorted(days))
T('R4 every game has a best player whose team is one of the two', all(g['top'] and g['top']['team'] in (g['home'], g['away']) for g in r['games']))
T('R5 game scores are consistent (winner has the higher score)', all((g['hs'] > g['as_']) == (g['win'] == g['home']) for g in r['games']))
T('R6 performance of the week is the max game score of the week', r['best']['gmsc'] >= max(p['gmsc'] for p in r['top']) - 1e-9 and r['best']['pid'] == r['top'][0]['pid'])
T('R7 weeks differ', r['best']['pid'] != r1['best']['pid'] or r['best']['day'] != r1['best']['day'])
T('R8 injuries are dated inside the week', all(i['date'] in {g['date'] for g in r['games']} for i in r['injuries']) and len(r['injuries']) > 0, len(r['injuries']))
T('R9 the week totals match the game list', r['stats']['games'] == len(r['games']))
T('R10 my team is flagged and has a record', r['mine'] and r['mine']['w'] + r['mine']['l'] == sum(1 for g in r['games'] if g['mine']))
tr = [dict(idx=1, day=9, date='x', team_name='A', my_name='B', gave=['p'], got=['q'])]
T('R11 a trade made on day 9 shows in week 2 only', len(RC.build(S, 2, tr, server.date_of, 'NYK')['trades']) == 1 and len(RC.build(S, 1, tr, server.date_of, 'NYK')['trades']) == 0)
T('R12 recap is JSON-serialisable', bool(json.dumps(r)))
# save/load round trip
p = os.path.join(tempfile.mkdtemp(), 's.json'); S.save.__func__  # exists
import inspect
try:
    S.path = p
except Exception: pass
S.save() if len(inspect.signature(S.save).parameters) == 0 else S.save(p)
pp = getattr(S, 'path', None) or p
S2 = Season.load(BASE, pp)
T('R13 recap identical after save/load', S2 is not None and json.dumps(RC.build(S2, 2, [], server.date_of, 'NYK'), sort_keys=True) == json.dumps(r, sort_keys=True))
print('ALL PASS' if all(ok) else 'SOME FAIL')
