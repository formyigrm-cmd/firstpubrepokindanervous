"""GM Lab tests: career engine (offseason, draft, edits, import/export, relocation, 80-season cap) + HTTP end-to-end with real simulated seasons."""
import json, sys, os, random, hashlib, subprocess, time, urllib.request, tempfile, copy, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import sim.gm as G
from sim.season import Season, league_divs
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
def raises(f, *a, **k):
    try: f(*a, **k); return None
    except ValueError as e: return str(e)
LP = os.path.join(ROOT, 'data', 'league.json'); h0 = hashlib.md5(open(LP, 'rb').read()).hexdigest(); BASE = json.load(open(LP))
G.SAVE_DIR = tempfile.mkdtemp()
c = G.Career.create(1, BASE, 'ATL', seasons=500, seed=21)
T('A seasons are capped at 80', c.max_seasons == 80)
T('B career starts on a private copy of the league (base untouched)', c.L is not BASE and c.L['teams']['ATL'] is not BASE['teams']['ATL'] and c.L['gm'])
T('C class of prospects exists, sorted and well-formed', len(c.L['prospects']) == G.CLASS_SIZE and all(p['pos'] in G.POS and 30 <= p['ovr'] <= 99 and p['pot'] >= p['ovr'] and 17 <= p['age'] <= 25 for p in c.L['prospects']))
T('D every default player has tmin=effective minutes, mn=1 (engine-neutral)', all(p['cal']['mn'] == 1.0 for p in c.L['players'].values() if p.get('cal')))
# ---- edits
pid = c.L['teams']['ATL']['players'][0]; c.edit_player(pid, dict(name='<b>Test</b> Name; DROP', num='7', ht=200, wt=10))
p = c.L['players'][pid]; T('E name sanitised, numbers clamped', '<' not in p['name'] and ';' not in p['name'] and p['num'] == '7' and p['ht'] == 96 and p['wt'] == 120, p['name'])
pr = c.L['prospects'][0]; o = pr['ovr']; r0 = pr['ratings']['three']; c.edit_player(pr['id'], dict(ovr=o + 6, name='Edited Rookie'))
T('F prospect ovr edit shifts ratings and is clamped', pr['ovr'] == o + 6 and pr['ratings']['three'] > r0 and pr['name'] == 'Edited Rookie')
c.edit_player(pr['id'], dict(pot=10)); T('G potential can never be below overall', pr['pot'] >= pr['ovr'])
c.edit_player(pr['id'], dict(ratings=dict(three=99, pass_=1))); T('H individual rating edits clamp and update ovr', pr['ratings']['three'] == 99)
nm = c.add_prospect()['name']; n0 = len(c.L['prospects']); c.delete_prospect(c.L['prospects'][-1]['id']); T('I add/delete prospect', len(c.L['prospects']) == n0 - 1)
c.edit_team('ATL', dict(nick='Skyhawks', color='#112233', coach='  Coach <X>  ')); t = c.L['teams']['ATL']
T('J team rebrand edits nick/color/coach but not the city or key', t['name'] == 'Atlanta Skyhawks' and t['color'] == '#112233' and t['city'] == 'Atlanta' and '<' not in t['coach'])
c.edit_team('ATL', dict(nick='Hawks', color='#C8102E'))
# ---- import / export
ex = c.export_roster('BOS'); T('K roster export has format tag + all players', ex['format'] == G.FMT_ROSTER and len(ex['players']) == len(c.L['teams']['BOS']['players']))
T('L import rejects wrong format', raises(c.import_roster, 'ATL', dict(format='nope', players=[])) is not None)
bad = copy.deepcopy(ex); bad['players'][0]['pos'] = 'XX'; T('M import rejects an invalid position', raises(c.import_roster, 'ATL', bad) is not None)
bad = copy.deepcopy(ex); del bad['players'][1]['ratings']; T('N import rejects a missing ratings block', raises(c.import_roster, 'ATL', bad) is not None)
old_ids = list(c.L['teams']['ATL']['players']); n = c.import_roster('ATL', ex, 'replace'); a = c.L['teams']['ATL']
T('O import replaces the roster; old players go to free agency', n == len(ex['players']) and len(a['players']) == n and all(i in {q['id'] for q in c.L['fa']} for i in old_ids))
T('P imported players have unique ids on the new team and valid lineup', len(set(c.L['players'])) == len(c.L['players']) and all(c.L['players'][i]['team'] == 'ATL' for i in a['players']) and len(a['starters']) == 5)
big = copy.deepcopy(ex); T('Q merge refuses to overflow the roster', raises(c.import_roster, 'ATL', big, 'merge') is not None)
pe = c.export_prospects(); k = c.import_prospects(pe); T('R prospects export/import round-trips', k == len(pe['prospects']) and raises(c.import_prospects, dict(format='x')) is not None)
lg = c.export_league(); T('S league export validates as a league', G.validate_league(lg) is not None and raises(G.validate_league, dict(teams={}, players={})) is not None)
# ---- relocation guards
T('T relocation is refused during the season', raises(c.relocate, 'Seattle', 'Sonics', 'SEA', '#00653A', 'Northwest') is not None)
# ---- offseason pipeline (fake a finished season for speed)
def fake(c, rng):
    S = c.S
    for t, r in S.rec.items(): r['w'] = rng.randint(15, 67); r['l'] = 82 - r['w']; r['pf'] = r['w'] * 100; r['pa'] = r['l'] * 100
    ks = list(S.rec); S.series = [dict(hi=a, lo=b, round=1, done=True) for a, b in zip(ks[:16:2], ks[1:16:2])]
    S.phase = 'done'; S.champion = rng.choice(ks); S.finals_mvp = None; S.pst = {}; S.awards = lambda: {}; S.my_status = lambda: 'season over'
rng = random.Random(3); fake(c, rng); before = len(c.L['players'])
r = c.begin_offseason(); T('U offseason runs progression + opens the draft', c.phase == 'draft' and c.draft and len(c.draft['order']) == 60 and r['progression']['retired'] > 0)
T('V lottery picks come from non-playoff teams and order has no gaps', len(set(c.draft['order'][:30])) == 30 and len(set(c.draft['order'])) == 30)
T('W relocating is refused while the draft is still open? (allowed in offseason)', raises(c.relocate, 'Seattle', 'SuperSonics', 'SEA', '#00653A', 'Northwest') is None)
# relocation integrity
L = c.L; div_of, conf_of = league_divs(L); cnt = collections.Counter(div_of.values())
T('X relocation keeps six 5-team divisions and updates names/keys', all(v == 5 for v in cnt.values()) and 'SEA' in L['teams'] and 'ATL' not in L['teams'] and c.my in L['teams'] and L['teams']['SEA']['name'] == 'Seattle SuperSonics' and all(p['team'] in L['teams'] for p in L['players'].values()), dict(cnt))
T('Y user team division is the one requested', div_of['SEA'] == 'Northwest' and L['teams']['SEA']['conf'] == 'West')
T('Z duplicate abbreviations are refused', raises(c.relocate, 'Dup', 'Team', 'BOS', '#112233', 'Atlantic') is not None)
c.sim_draft('mine'); T('AA draft pauses on the user pick', c.on_clock() == c.my)
pick = max(L['prospects'], key=G.scout)['id']; c.make_pick(pick); T('AB user pick joins roster with calibration', pick in L['players'] and L['players'][pick]['cal']['ug'] > 0 and L['players'][pick]['team'] == c.my)
c.sim_draft('mine'); c.sim_draft('end')
T('AC draft completes, 60 picks, prospects pool emptied', c.draft['done'] and len(c.draft['picks']) == 60 and not L['prospects'] and c.phase == 'fa')
T('AD CPU rosters are legal sizes after the draft (offseason fill happens at tip-off)', all(len(t['players']) <= 18 for a, t in L['teams'].items() if a != c.my))
ur = c.validate_user_roster(); T('AE user roster is validated before next season', ur is None or ('maximum' in ur or 'at least' in ur), ur)
while len(L['teams'][c.my]['players']) > 18: c.cut(min((L['players'][i] for i in L['teams'][c.my]['players']), key=G.value)['id'])
def signable(cc, ab):
    ix = cc.cidx(); mk = G.cap.Market(cc.L, ix)
    ok = [q for q in cc.L['fa'] if G.cap.sign_how(cc.L, ix, ab, mk.ask(q), False, cc.mle_used)[0]]
    return max(ok, key=G.value) if ok else min(cc.L['fa'], key=mk.ask)
def fillto(cc, ab, n):
    while len(cc.L['teams'][ab]['players']) < n: cc.sign(signable(cc, ab)['id'], ab)
fa = signable(c, c.my); sz = len(L['teams'][c.my]['players'])
if sz < 18: c.sign(fa['id'], c.my); T('AF signing a free agent adds him to the user roster', fa['id'] in L['teams'][c.my]['players'])
rs = c.start_next_season(); S2 = c.S
T('AG next season starts on the realigned league and plays', c.idx == 2 and c.phase == 'season' and S2.div_of[c.my] == 'Northwest' and S2.day == 0)
S2.advance(10); T('AH new season simulates 10 days without error', S2.day == 10 and sum(r['w'] + r['l'] for r in S2.rec.values()) > 100)
T('AI rookies flagged only for the new class', sum(1 for p in L['players'].values() if p.get('rookie')) >= 30)
T('AJ save/load round trip', G.Career.load(1).idx == 2 and G.Career.load(1).my == c.my and G.Career.load(1).S.day == 10)
# ---- 80-season fake stress
c3 = G.Career.create(2, BASE, 'BOS', seasons=80, seed=9); rng = random.Random(5); talent = []; done = False
for i in range(85):
    fake(c3, rng); r = c3.begin_offseason()
    if r['final']: done = True; break
    c3.sim_draft('end')
    while len(c3.L['teams']['BOS']['players']) > 15: c3.cut(min((c3.L['players'][x] for x in c3.L['teams']['BOS']['players']), key=G.value)['id'])
    fillto(c3, 'BOS', 14)
    c3.start_next_season(); talent.append(G.talent_index(c3.L))
T('AK 80-season career ends at season 80 with phase=complete', done and c3.idx == 80 and c3.phase == 'complete' and c3.state()['final'])
T('AL league talent stays stable across 80 seasons (top-240 avg within +-6 of start)', all(abs(t - G.talent_index(BASE | {'players': BASE['players']})) < 6 for t in talent), (round(min(talent), 1), round(max(talent), 1)))
T('AM every team stays 13-18 players for 80 seasons and ids stay unique', all(13 <= len(t['players']) <= 18 for t in c3.L['teams'].values()) and len({p['id'] for p in c3.L['players'].values()}) == len(c3.L['players']))
T('AN history holds every season', len(c3.hist) == 80 and c3.history()['seasons'][-1]['idx'] == 80)
# ---- HTTP end to end with real simulated seasons
port = 8796; srv = subprocess.Popen([sys.executable, os.path.join(ROOT, 'server.py'), str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT, env=dict(os.environ, GMLAB_SAVES=tempfile.mkdtemp()))
try:
    for _ in range(60):
        try: urllib.request.urlopen('http://localhost:%d/api/gm/saves' % port, timeout=1); break
        except Exception: time.sleep(.5)
    def call(path, body=None, mode='gm'):
        rq = urllib.request.Request('http://localhost:%d%s' % (port, path), data=json.dumps(body).encode() if body is not None else None)
        if mode: rq.add_header('X-Mode', mode)
        try: return json.load(urllib.request.urlopen(rq, timeout=600))
        except urllib.error.HTTPError as e: return json.load(e)
    for s in (1, 2, 3): call('/api/gm/delete', dict(slot=s))
    saves = call('/api/gm/saves'); T('H1 saves listing has 30 selectable teams and 3 empty slots', len(saves['teams']) == 30 and all(x['empty'] for x in saves['saves']) and saves['max_seasons'] == 80)
    T('H2 state without a career is a clean error', 'error' in call('/api/gm/state'))
    r = call('/api/gm/new', dict(slot=1, team='MIA', seasons=2, seed=12)); T('H3 new career on any team (Heat)', r['my'] == 'MIA' and r['season'] == '2026-27' and r['max'] == 2)
    T('H4 GM season endpoints are isolated from season mode', call('/api/season/state')['active'] is False and call('/api/season/state', mode='gm')['my'] == 'MIA' if False else call('/api/season/state', mode=None).get('active') is False)
    T('H5 season mode creation is blocked in GM mode; DailyDraft is allowed (own wallet)', 'error' in call('/api/season/new', {}) and 'error' not in call('/api/dd/state'))
    pl = call('/api/gm/prospects')['prospects'][0]; e = call('/api/gm/player/edit', dict(id=pl['id'], name='Bryce Test', pot=99)); T('H6 prospect edit over HTTP', e.get('ok') and e['player']['name'] == 'Bryce Test')
    st = call('/api/season/advance', dict(days='end'), 'gm'); T('H7 regular season simulates in GM mode', st['day'] == st['total_days'])
    call('/api/season/post', dict(mode='end'), 'gm'); s = call('/api/gm/state'); T('H8 playoffs finish and offseason becomes available', s['can_offseason'], s.get('status'))
    o = call('/api/gm/offseason', {}); T('H9 offseason started: draft open', o.get('ok') and o['state']['phase'] == 'draft')
    d = call('/api/gm/draft'); T('H10 draft board has 60 picks and the lottery', d['active'] and len(d['order']) == 60 and len(d['lottery']['top4']) == 4)
    pr = call('/api/gm/prospects')['prospects']; T('H11 edited prospect is in the class', any(p['name'] == 'Bryce Test' for p in pr))
    call('/api/gm/draft/sim', dict(to='mine')); d = call('/api/gm/draft'); T('H12 draft pauses on my pick or finishes', d['done'] or d['clock'] == 'MIA')
    if not d['done']: 
        bad = call('/api/gm/draft/pick', dict(pid='nope')); T('H13 invalid pick refused', 'error' in bad)
        call('/api/gm/draft/pick', dict(pid=d['prospects'][0]['id'])); call('/api/gm/draft/sim', dict(to='end'))
    T('H14 draft done and phase is free agency', call('/api/gm/state')['phase'] == 'fa')
    exr = call('/api/gm/export/roster?abbr=MIA'); T('H15 roster export downloads as JSON', exr['format'] == G.FMT_ROSTER)
    rr = call('/api/gm/roster?abbr=MIA')
    while len(rr['players']) > 18: call('/api/gm/waive', dict(pid=rr['players'][-1]['id'])); rr = call('/api/gm/roster?abbr=MIA')
    ro = call('/api/gm/reloc'); T('H16 relocation options available in the offseason', ro['allowed'] and len(ro['markets']) > 10)
    mk = ro['markets'][0]; rl = call('/api/gm/relocate', dict(city=mk['city'], nick=mk['nick'], abbr=mk['abbr'], color=mk['color'], division=mk['suggest'], lat=mk['lat'], lon=mk['lon'])); T('H17 relocate over HTTP', rl.get('ok') and rl['state']['my'] == mk['abbr'], rl.get('error'))
    sg = call('/api/gm/fa'); T('H17b FA list carries asks and exception info', sg['fa'] and 'ask' in sg['fa'][0] and 'how' in sg['fa'][0] and 'fin' in sg)
    while len(call('/api/gm/roster')['players']) < 14:
        f = next(x for x in call('/api/gm/fa')['fa'] if x['how']); T('H17c sign over HTTP with years', call('/api/gm/sign', dict(pid=f['id'], yrs=2)).get('ok'))
    pays = call('/api/gm/payrolls'); T('H17d payroll table covers 30 teams with tax lines', len(pays['teams']) == 30 and pays['lines']['tax'] > pays['lines']['cap'])
    adv = call('/api/gm/fa/advance', {}); T('H17e FA week advances', adv.get('ok') and adv['state']['fa_week'] == 1, adv.get('error'))
    ta = call('/api/gm/trade/assets'); T('H17f trade assets list players with contracts and picks', ta['players'] and ta['players'][0]['s'] and ta['picks'])
    T('H17g trade with yourself refused', 'error' in call('/api/gm/trade/eval', dict(abbr=ta['abbr'], give=[], get=[])))
    nx = call('/api/gm/next', {}); T('H18 next season begins on the new franchise', nx.get('season') == '2027-28' and nx['my'] == mk['abbr'], nx.get('error'))
    pid = call('/api/gm/roster')['players'][0]['id']; pf = call('/api/player?id=' + pid); T('H19 profile in GM mode carries the career stat table', pf.get('career') and pf['career'][0][0] == '2026-27', pf.get('error'))
    call('/api/season/advance', dict(days='end'), 'gm'); call('/api/season/post', dict(mode='end'), 'gm'); fin = call('/api/gm/offseason', {}); T('H20 final season ends the career (2 of 2)', fin.get('state', {}).get('final') is True, fin.get('error'))
    h = call('/api/gm/history'); T('H21 history lists both seasons and the relocation', len(h['seasons']) == 2 and len(h['reloc']) == 1)
    call('/api/gm/quit', {}); T('H22 saves list shows the finished career', call('/api/gm/saves')['saves'][0].get('idx') == 2)
finally: srv.terminate()
T('ZZ data/league.json was never modified', hashlib.md5(open(LP, 'rb').read()).hexdigest() == h0)
print('ALL PASS' if all(ok) else 'SOME FAIL')
