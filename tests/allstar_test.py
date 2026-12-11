"""All-Star break + weekend: roster rules (internationals on World), game/contest integrity, Cup scoring, honors, save/load, DailyDraft across the break."""
import json, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from sim.season import Season, ASB_DAYS
from sim import allstar as AS
from sim.dailydraft import DailyDraft
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
L = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); P = L['players']
S = Season(L, seed=5, my_team='NYK', asb=True)
T('A1 break is five empty days starting on a Wednesday', S.asb is not None and all(not S.sched[S.asb + i] for i in range(ASB_DAYS)) and S.sched[S.asb + ASB_DAYS] and S.asb % 7 == 1, S.asb)
S.advance(S.asb - 1); T('A2 nothing happens before the break', S.asg is None); S.advance(1); T('A3 the weekend is built when the break starts', S.asg is not None and S.day == S.asb)
A = S.asg; sel = A['selection']
T('A4 24 All-Stars, 8 per team', len(sel) == 24 and all(sum(1 for x in sel if x['asg'] == t) == 8 for t in ('STR', 'STP', 'WLD')))
T('A5 Team World is internationals only, and every international All-Star is on World', all((x['country'] != 'USA') == (x['asg'] == 'WLD') for x in sel))
T('A6 World has real stars (Wembanyama/Doncic/Jokic/Giannis-class players are on it)', sum(1 for x in sel if x['asg'] == 'WLD' and x['ovr'] >= 70) >= 4, [x['name'] for x in sel if x['asg'] == 'WLD'])
T('A7 no duplicate All-Stars', len({x['pid'] for x in sel}) == 24)
T('A8 injured selections are replaced, not played', all(x['pid'] not in S.out for x in sel) and all(r['pid'] not in {x['pid'] for x in sel} for r in A['replaced']))
T('A9 snake draft is balanced (8 each, no one drafted twice)', len(A['draft']) == 16 and sum(1 for d in A['draft'] if d['team'] == 'STR') == 8 and abs(sum(x['score'] for x in sel if x['asg'] == 'STR') - sum(x['score'] for x in sel if x['asg'] == 'STP')) < 40)
G = A['game']; allg = G['rr'] + [G['final']]
T('A10 round robin has three games and a final between the top two', len(G['rr']) == 3 and {G['final']['h'], G['final']['a']} == {G['table'][0]['team'], G['table'][1]['team']})
T('A11 scores are basketball-sized and never tied', all(25 <= max(g['hs'], g['as_']) <= 110 and g['hs'] != g['as_'] for g in allg), [(g['hs'], g['as_']) for g in allg])
T('A12 box scores add up to the final scores', all(sum(r['pts'] for r in g['box'][g['h']]) in (g['hs'], g['hs'] - 1) and sum(r['pts'] for r in g['box'][g['a']]) in (g['as_'], g['as_'] - 1) for g in allg))
T('A13 MVP plays for the tournament champion', G['mvp']['pid'] in {x['pid'] for x in sel if x['asg'] == G['champion']})
for nm, c in (('three', A['three']), ('dunk', A['dunk'])):
    T('A14 %s contest: champion is the top of the final' % nm, c['champ'] == c['rounds'][1]['rows'][0]['pid'] and c['champ'] in {x['pid'] for x in c['contestants']})
T('A15 3-point contest: 8 shooters, 5 racks of 5, 3 reach the final, totals add up', len(A['three']['contestants']) == 8 and len(A['three']['rounds'][1]['rows']) == 3 and all(len(r['racks']) == 5 and r['total'] == sum(k['pts'] for k in r['racks']) <= 34 for rd in A['three']['rounds'] for r in rd['rows']))
T('A16 dunk contest: 4 dunkers, 2 in the final, judges score 5 to 10 (4 on a miss)', len(A['dunk']['contestants']) == 4 and len(A['dunk']['rounds'][1]['rows']) == 2 and all(len(d['judges']) == 5 and all(4 <= j <= 10 for j in d['judges']) for rd in A['dunk']['rounds'] for r in rd['rows'] for d in r['dunks']))
T('A17 contestants represent a team; internationals represent World', all((c['country'] != 'USA') == (c['asg'] == 'WLD') for c in A['three']['contestants'] + A['dunk']['contestants']))
cr = {r['team']: r for r in A['cup']['rows']}
T('A18 Cup math: contest + game points add up, winner has the most', all(r['total'] == r['three'] + r['dunk'] + r['game'] for r in cr.values()) and A['cup']['winner'] == max(cr.values(), key=lambda r: r['total'])['team'] and sum(r['three'] for r in cr.values()) == 6 and sum(r['dunk'] for r in cr.values()) == 5)
# determinism + persistence
S.path = '/tmp/asg_t.json'; S.save(); S2 = Season.load(L, S.path)
T('A19 save/load keeps the break and the whole weekend', S2.asb == S.asb and S2.asg == S.asg and len(S2.sched) == len(S.sched))
S3 = Season(L, seed=5, my_team='NYK', asb=True); S3.advance(S3.asb); T('A20 same seed gives the same weekend', S3.asg['cup'] == A['cup'] and [x['pid'] for x in S3.asg['selection']] == [x['pid'] for x in sel])
# play through the break; DailyDraft must survive empty days
dd = DailyDraft('/tmp/dd_asg.json'); dd.reset('x'); day0 = S.day
r = dd.state(S) if S.day < len(S.sched) else None
T('A21 DailyDraft state on an empty break day does not crash', r is not None and r.get('slate') == [] and r.get('games') == [], str(r)[:120] if r else '')
d_ = dd.play(S); T('A22 DailyDraft refuses to run on a no-games day', 'All-Star break' in d_.get('error', ''), str(d_)[:100])
S.advance(ASB_DAYS); T('A23 games resume after the break', S.day == day0 + ASB_DAYS and any(S.sched[S.day]) and S.asg == A)
# no break on old saves
Sold = Season(L, seed=5, my_team='NYK'); T('A24 older seasons without a break are untouched', Sold.asb is None and len(Sold.sched) == len(S.sched) - ASB_DAYS)
# nationality data
T('A25 players carry nationality (known internationals resolve, Americans default)', AS.country_of(P['SAS_victorwembanyama']) == 'FRA' and AS.country_of(P['LAL_lukadončić'] if 'LAL_lukadončić' in P else next(p for p in P.values() if p['name'] == 'Luka Dončić')) == 'SLO' and AS.country_of(next(p for p in P.values() if p['name'] == 'Stephen Curry')) == 'USA')
print('ALL PASS' if all(ok) else 'SOME FAIL')
