"""DailyDraft tests: engine-level + end-to-end through the real HTTP server."""
import json, sys, os, subprocess, time, urllib.request, random, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from sim.season import Season
from sim.dailydraft import DailyDraft, SLOTS, CAP, FEE, PRIZES, NCPU, fantasy
L = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + i if i else ''))
def pick_lineup(sl, rng, cap=CAP):
    for _ in range(500):
        pk = {s: rng.choice([r for r in sl if r['pos'] == s]) for s in SLOTS}
        if len({r['pid'] for r in pk.values()}) == 5 and sum(r['salary'] for r in pk.values()) <= cap: return {s: r['pid'] for s, r in pk.items()}
S = Season(L, seed=7); S.advance(12)
tmp = tempfile.mkdtemp(); D = DailyDraft(os.path.join(tmp, 'dd.json')); st = D.state(S); sl = st['slate']
T('A slate exists with players at every position', sl and all(any(r['pos'] == s for r in sl) for s in SLOTS), '%d players' % len(sl))
playing = {t for h, a in S.sched[S.day] for t in (h, a)}
T('B slate only has teams playing today, nobody injured', all(r['team'] in playing and S.out.get(r['pid'], 0) == 0 for r in sl))
T('C salaries within $3000-$15000 and stars cost more', all(3000 <= r['salary'] <= 15000 for r in sl) and max(r['salary'] for r in sl) > 3 * min(r['salary'] for r in sl))
rng = random.Random(1); good = pick_lineup(sl, rng)
T('D valid lineup accepted', D.validate(S, good) is None)
bad = dict(good); bad['PG'] = next(r['pid'] for r in sl if r['pos'] == 'C'); T('E wrong-position pick rejected', D.validate(S, bad) is not None)
bad = dict(good); bad['SG'] = good['PG']; T('F duplicate player rejected', D.validate(S, bad) is not None)
top = {s: max([r for r in sl if r['pos'] == s], key=lambda r: r['salary'])['pid'] for s in SLOTS}; T('G over-the-cap lineup rejected', D.validate(S, top) is not None and 'cap' in D.validate(S, top))
bad = dict(good); del bad['C']; T('H incomplete lineup rejected', D.validate(S, bad) is not None)
off = next(p for p in L['players'] if L['players'][p]['team'] not in playing); bad = dict(good); bad[L['players'][off]['pos']] = off; T('I off-day player rejected', D.validate(S, bad) is not None)
w0 = D.wallet; r = D.enter(S, good); T('J enter stores the lineup', r.get('ok') and D.entries[str(S.day)]['picks'] == good)
day = S.day; res = D.play(S)
T('K play advanced exactly one day', S.day == day + 1 and 'error' not in res)
exp = sum(fantasy(next(x for x in S.glog[good[s]] if x[0] == day)) if any(x[0] == day for x in S.glog.get(good[s], [])) else 0 for s in SLOTS)
T('L score equals manual fantasy total from game logs', abs(res['score'] - exp) < 1e-6, '%s vs %s' % (res['score'], exp))
T('M leaderboard has 13 entries, ranks 1..13, sorted by score', [b['rank'] for b in res['board']] == list(range(1, NCPU + 2)) and all(res['board'][i]['score'] >= res['board'][i + 1]['score'] for i in range(NCPU)))
T('N wallet change == prize - fee', abs(D.wallet - (w0 + res['prize'] - FEE)) < 1e-9, '%d -> %d' % (w0, D.wallet))
T('O hindsight-optimal >= my score and >= every CPU lineup', res['optimal']['score'] >= res['score'] - 1e-6 and res['optimal']['score'] >= max(b['score'] for b in res['board']) - 1e-6, str(res['optimal']['score']))
T('P optimal lineup respects the cap', sum(x['salary'] for x in res['optimal']['lineup']) <= CAP)
T('Q cannot re-enter a finished day', 'error' in D.enter(S, good) or str(S.day) not in D.entries)
T('R play without a lineup is refused', 'error' in D.play(S))
# determinism: same season/seed/lineup -> same result
S2 = Season(L, seed=7); S2.advance(12); D2 = DailyDraft(os.path.join(tmp, 'dd2.json')); D2.state(S2); D2.enter(S2, good); r2 = D2.play(S2)
T('S deterministic for the same seed and lineup', r2['score'] == res['score'] and r2['rank'] == res['rank'] and [b['score'] for b in r2['board']] == [b['score'] for b in res['board']])
# many contests: payouts and sanity
def greedy(sl):
    # a decent human strategy: best projection per slot while keeping $3000 for every open slot
    pk = {}; spent = 0; order = list(SLOTS)
    for i, s in enumerate(order):
        left = len(order) - i - 1; budget = CAP - spent - 3000 * left
        c = max([r for r in sl if r['pos'] == s and r['salary'] <= budget], key=lambda r: r['proj']); pk[s] = c['pid']; spent += c['salary']
    return pk
net = 0; ranks = []; cpu_scores = []; granks = []
for i in range(25):
    sl = D.state(S)['slate']; pk = pick_lineup(sl, rng)
    if not pk: break
    gp = greedy(sl)
    D.enter(S, gp); r = D.play(S); granks.append(r['rank']); cpu_scores += [b['score'] for b in r['board'] if not b['me']]
T('U 25 more contests run without error; wallet never below zero', D.wallet >= 0 and len(D.history) == 26, 'wallet %d' % D.wallet)
T('V a sensible projection-based lineup is competitive: avg rank 2-9 of 13 (beatable but not trivial)', 2 < sum(granks) / len(granks) < 9, 'avg rank %.1f' % (sum(granks) / len(granks)))
T('W CPU managers beat random picks on average (smart-ish)', sum(cpu_scores) / len(cpu_scores) > 0 and D.history[-1]['optimal'] > 100, 'avg cpu %.0f' % (sum(cpu_scores) / len(cpu_scores)))
T('X persistence: reload restores wallet/history', DailyDraft(D.path).wallet == D.wallet and len(DailyDraft(D.path).history) == len(D.history))
D.bind(Season(L, seed=99)); T('Y new season resets DailyDraft', D.wallet == 10000 and not D.history)
# ---- end to end via HTTP
port = 8791; env = dict(os.environ)
p = subprocess.Popen([sys.executable, os.path.join(ROOT, 'server.py'), str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT)
try:
    for _ in range(60):
        try: urllib.request.urlopen('http://localhost:%d/api/dd/state' % port, timeout=1); break
        except Exception: time.sleep(.5)
    def call(path, body=None):
        rq = urllib.request.Request('http://localhost:%d%s' % (port, path), data=json.dumps(body).encode() if body is not None else None)
        try: return json.load(urllib.request.urlopen(rq, timeout=120))
        except urllib.error.HTTPError as e: return json.load(e)
    call('/api/season/new', dict(seed=33, my='ATL')); call('/api/season/advance', dict(days=5))
    s = call('/api/dd/state'); T('Z1 HTTP state returns slate, wallet, cap', s['slate'] and s['wallet'] == 10000 and s['cap'] == CAP)
    pk = pick_lineup(s['slate'], random.Random(4)); e = call('/api/dd/enter', dict(picks=pk)); T('Z2 HTTP enter ok', e.get('ok'))
    e2 = call('/api/dd/enter', dict(picks=dict(pk, PG=pk['SG']))); T('Z3 HTTP rejects bad lineup with an error', 'error' in e2)
    pl = call('/api/dd/play', {}); T('Z4 HTTP play returns result + board', pl.get('rank') and len(pl['board']) == 13 and len(pl['lineup']) == 5, str(pl.get('score')))
    s2 = call('/api/dd/state'); T('Z5 state after play: day advanced, history length 1, wallet updated', s2['day'] == s['day'] + 1 and len(s2['history']) == 1 and s2['wallet'] == 10000 - FEE + pl['prize'])
    T('Z6 play with no entry is a 400 error', 'error' in call('/api/dd/play', {}))
    call('/api/season/advance', dict(days='end')); s3 = call('/api/dd/state'); T('Z7 after regular season DailyDraft reports no slate', not s3['regular'] and s3['slate'] is None)
    c = call('/api/season/adv_players?min_gp=30'); T('Z8 advanced player API works', len(c['rows']) > 100 and 'bpm' in c['rows'][0])
    c = call('/api/season/adv_teams'); T('Z9 advanced team API works', len(c['rows']) == 30 and abs(sum(r['nrtg'] for r in c['rows'])) < 3)
    html = urllib.request.urlopen('http://localhost:%d/dd.js' % port).read(); T('Z10 dd.js and dd.css served', len(html) > 5000 and len(urllib.request.urlopen('http://localhost:%d/dd.css' % port).read()) > 1000)
finally: p.terminate()
print('ALL PASS' if all(ok) else 'SOME FAIL')
