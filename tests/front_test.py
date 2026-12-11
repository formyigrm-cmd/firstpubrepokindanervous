"""GM Mode front office: owner/firing, morale + trade demands, trading block DNPs, extensions + options, scouting fog."""
import json, sys, os, tempfile, random
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import sim.gm as G, sim.front as F, sim.cap as cap
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
BASE = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); G.SAVE_DIR = tempfile.mkdtemp()
c = G.Career.create(1, BASE, 'BOS', seasons=4, seed=21); L = c.L; S = c.S; my = L['teams']['BOS']
st = c.state()
T('F1 owner goals exist from day one', st['owner']['goals']['wins'] >= 22 and st['owner']['sec'] == 65 and not st['owner']['fired'], st['owner']['goals'])
opts = [p for p in L['players'].values() if (p.get('ctr') or {}).get('opt')]
T('F2 some contracts carry player or team options', len(opts) > 20 and {o['ctr']['opt']['type'] for o in opts} == {'player', 'team'}, len(opts))
# ---- trading block
top = sorted(my['players'], key=lambda i: -L['players'][i]['ovr']); star, role = top[2], top[6]
F.block_set(c, role, True)
T('F3 block flags him as DNP', L['players'][role]['block'] and L['players'][role]['dnp'] == 'block' and role in S.unavailable('BOS'))
S.advance(14)
gp = lambda pid: S.pst.get(pid, {}).get('gp', 0)
T('F4 blocked player gets no minutes while others do (team GP %d)' % (S.rec['BOS']['w'] + S.rec['BOS']['l']), gp(role) == 0 and gp(star) > 0)
F.block_set(c, role, False); T('F5 taking him off the block returns him', role not in S.unavailable('BOS') and not L['players'][role].get('block'))
F.block_set(c, role, True); dl = int(len(S.sched) * .65)
while S.day < dl + 2: S.advance(min(7 - S.day % 7, dl + 2 - S.day)); c.week_tick()
T('F6 after the deadline the block ends and he plays again', not L['players'][role].get('block') and role not in S.unavailable('BOS'))
# ---- morale + demand
c2 = G.Career.create(2, BASE, 'WAS', seasons=3, seed=7); L2 = c2.L; S2 = c2.S; w = L2['teams']['WAS']
S2.advance(21); c2.week_tick(); moods = [L2['players'][i].get('mood') for i in w['players']]
T('F7 morale tracks every player on your roster', all(m is not None and 0 <= m <= 100 for m in moods), sorted(moods)[:3])
dem = None
for i in sorted(w['players'], key=lambda i: -L2['players'][i]['ovr'])[:6]: L2['players'][i]['mood'] = 5
for k in range(8):
    for i in sorted(w['players'], key=lambda i: -L2['players'][i]['ovr'])[:6]: L2['players'][i]['mood'] = min(L2['players'][i].get('mood', 5), 5)   # keep them unhappy: mood drifts up when WAS wins
    S2.advance(7); c2.week_tick()
    dem = next((i for i in w['players'] if L2['players'][i].get('demand')), None)
    if dem: break
T('F8 an unhappy rotation player demands a trade', dem is not None)
d0 = S2.pst.get(dem, {}).get('gp', 0); S2.advance(10)
T('F9 a demanding player does not play for you', S2.pst.get(dem, {}).get('gp', 0) == d0 and dem in S2.unavailable('WAS'))
ab = next(a for a in L2['teams'] if a not in ('WAS',)); p = L2['players'][dem]
G.TR.execute(c2, ab, [dem], [])
d1 = S2.pst.get(dem, {}).get('gp', 0); S2.advance(10)
T('F10 traded midseason he plays for his new team', p['team'] == ab and not p.get('demand') and S2.pst.get(dem, {}).get('gp', 0) > d1 and 'dnp' not in p)
# ---- extensions
c3 = G.Career.create(3, BASE, 'BOS', seasons=3, seed=3); L3 = c3.L; b = L3['teams']['BOS']
last = next(i for i in b['players'] if len(L3['players'][i]['ctr']['s']) == 1); multi = next(i for i in b['players'] if len(L3['players'][i]['ctr']['s']) >= 3)
T('F11 only final-year players are extension-eligible', F.ext_info(c3, last)['ok'] and not F.ext_info(c3, multi)['ok'])
inf = F.ext_info(c3, last); r = F.ext_do(c3, last, inf['ask'] * .7, 3)
T('F12 a lowball extension gets a counter', not r['ok'] and r['counter'] >= inf['ask'] - .1, r)
n0 = len(L3['players'][last]['ctr']['s']); r = F.ext_do(c3, last, inf['ask'], 3, 'player')
cs = L3['players'][last]['ctr']
T('F13 a fair extension adds years and a player option', r['ok'] and len(cs['s']) == n0 + 3 and cs['opt']['type'] == 'player' and cs['opt']['yr'] == len(cs['s']) - 1)
T('F14 cannot extend twice in a year', not F.ext_info(c3, last)['ok'])
# options resolve in the offseason
pl = next(i for i in b['players'] if len(L3['players'][i]['ctr']['s']) >= 2 and i != last)
L3['players'][pl]['ctr']['opt'] = dict(type='team', yr=1); L3['players'][pl]['ctr']['s'] = L3['players'][pl]['ctr']['s'][:2]
c3.S.advance_to_end(); c3.S.po_step('end'); res = c3.begin_offseason()
pend = F.pending_options(c3)
T('F15 your team options wait for your decision', any(x['pid'] == pl for x in pend), [x['name'] for x in pend])
r = F.option_decide(c3, pl, False)
T('F16 declining a team option releases him with Bird rights', not r['kept'] and next(q for q in L3['fa'] if q['id'] == pl).get('bird') == b['fid'])
# ---- owner review ran + save/load
rv = c3.owner['reviews'][-1]
T('F17 the owner graded the season', rv['grade'] in ('A+', 'A', 'B', 'C', 'D', 'F') and 'parts' in rv, rv)
c3.save(); d = G.Career.load(3)
T('F18 owner, morale, options survive save/load', d.owner['reviews'] and d.owner['sec'] == c3.owner['sec'] and d.scout_pts == c3.scout_pts)
# ---- scouting
pr = c3.L['prospects']; safe = True
for p in pr:
    f = F.fogged(p); safe &= f['ovr_r'][0] <= p['ovr'] <= f['ovr_r'][1] and f['pot_r'][0] <= p.get('pot', p['ovr']) <= f['pot_r'][1]
T('F19 every fogged range contains the true rating', safe)
p0 = pr[0]; w0 = F.fogged(p0)['pot_r']; pts = c3.scout_pts
F.scout_do(c3, p0['id']); F.scout_do(c3, p0['id']); F.scout_do(c3, p0['id']); w3 = F.fogged(p0)['pot_r']
T('F20 scouting narrows the range and spends points', (w3[1] - w3[0]) < (w0[1] - w0[0]) and c3.scout_pts == pts - 3, (w0, w3))
try: F.scout_do(c3, p0['id']); T('F21 max scouting level is enforced', False)
except ValueError: T('F21 max scouting level is enforced', True)
# ---- firing
c4 = G.Career.create(1, BASE, 'WAS', seasons=5, seed=9); c4.owner['sec'] = 22; c4.owner['tenure'] = 1
c4.owner['goals'].update(wins=62, round=4, round_name='Reach the Finals')
c4.S.advance_to_end(); c4.S.po_step('end'); res = c4.begin_offseason()
T('F22 a bad season on a low job-security meter gets you fired', c4.owner['fired'] and len(c4.owner['offers']) >= 3, c4.owner['reviews'][-1])
offer = c4.owner['offers'][0]['abbr']
F.take_job(c4, offer)
T('F23 taking a new job switches your team and resets security', c4.my == offer and c4.S.my == offer and not c4.owner['fired'] and c4.owner['sec'] == 55 and c4.owner['goals'])
# ---- safety valve: demands + block + injuries can never leave you with fewer than 8 healthy players
c5 = G.Career.create(2, BASE, 'BOS', seasons=2, seed=4); L5 = c5.L; pl5 = L5['teams']['BOS']['players']
for i in pl5[:6]: L5['players'][i]['dnp'] = 'demand'
for i in pl5[6:9]: L5['players'][i]['dnp'] = 'block'
for i in pl5[9:11]: c5.S.out[i] = 20
T('F24 a team always keeps at least 8 healthy players', len(pl5) - len(c5.S.unavailable('BOS')) >= 8, len(pl5) - len(c5.S.unavailable('BOS')))
try:
    for i in pl5[:4]: L5['players'][i].pop('dnp'); L5['players'][i].pop('block', None)
    for i in pl5[:3]: L5['players'][i]['block'] = True
    F.block_set(c5, pl5[3], True); T('F25 at most 3 players on the block', False)
except ValueError: T('F25 at most 3 players on the block', True)
c5.S.advance(30); T('F26 a stacked roster still plays a month without crashing', c5.S.day >= 30)
print('ALL PASS' if all(ok) else 'SOME FAIL', sum(ok), '/', len(ok))
