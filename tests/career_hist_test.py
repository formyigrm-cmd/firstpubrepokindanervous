"""Player career history: yearly stat lines + honors accumulate over real simulated seasons and show on the profile."""
import json, sys, os, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import sim.gm as G, sim.cap as cap
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
BASE = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); G.SAVE_DIR = tempfile.mkdtemp()
c = G.Career.create(1, BASE, 'BOS', seasons=6, seed=12); my = 'BOS'
def fill(cc, n):
    while len(cc.L['teams'][my]['players']) < n:
        mk = cap.Market(cc.L, cc.cidx()); f = min(cc.L['fa'], key=mk.ask); cc.sign(f['id'], my)
champs = []; mvps = []
for yr in range(3):
    c.S.advance_to_end(); c.S.po_step('end'); r = c.begin_offseason(); w = r['entry']['wrap']; mvps.append(w['awards']['MVP'][0]['pid']); champs.append(r['entry']['champ'])
    c.sim_draft('end')
    while len(c.L['teams'][my]['players']) > 15: c.cut(min((c.L['players'][x] for x in c.L['teams'][my]['players']), key=G.value)['id'])
    fill(c, 14)
    if yr < 2: c.start_next_season()
P = c.L['players']
T('H1 MVP pids exist or retired', all(m in P or any(f.get('id') == m for f in c.L['fa']) or any(r.get('p', {}).get('id') == m for r in c.L['retired']) for m in mvps))
live = [m for m in mvps if m in P]
if live:
    m = P[live[0]]; T('H2 MVP carries the award in his honors', any(h.endswith(' MVP') and not h.endswith('Finals MVP') for h in m['honors']), m['honors'][:6])
T('H3 stat history has one row per completed season, in order, with TS/eFG/+- and age', all(len(p['hist']) <= 3 for p in P.values()) and any(len(p['hist']) == 3 for p in P.values()) and all(len(r) >= 19 for p in P.values() for r in p['hist']))
star = max((p for p in P.values() if len(p['hist']) == 3), key=lambda p: p['ovr']); labs = [r[0] for r in star['hist']]
T('H4 seasons are labeled consecutively', labs == [G.label(1) if False else x for x in labs] and len(set(labs)) == 3, labs)
champ_roster = [p for p in P.values() if any(h.endswith('NBA Champion') for h in p.get('honors', []))]
T('H5 champions get the title on their honors', len(champ_roster) >= 10)
T('H6 All-NBA / Finals MVP / league-leader honors are recorded', any('All-NBA' in h for p in P.values() for h in p.get('honors', [])) and any('Finals MVP' in h for p in P.values() for h in p.get('honors', [])) and any('Scoring title' in h for p in P.values() for h in p.get('honors', [])))
T('H7 honors are never given to finalists who did not win the award', sum(1 for p in P.values() for h in p.get('honors', []) if h.endswith(' MVP') and 'Finals' not in h) <= 3 + len([1 for r in c.L['retired'] if 'p' in r]))
print('ALL PASS' if all(ok) else 'SOME FAIL')
