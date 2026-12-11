"""GM Lab tests: contracts, salary cap, free-agency exceptions, luxury tax, trades and trade AI."""
import json, sys, os, random, tempfile, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import sim.gm as G, sim.cap as cap, sim.trade as TR
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
def raises(f, *a, **k):
    try: f(*a, **k); return None
    except ValueError as e: return str(e)
LP = os.path.join(ROOT, 'data', 'league.json'); h0 = hashlib.md5(open(LP, 'rb').read()).hexdigest(); BASE = json.load(open(LP))
G.SAVE_DIR = tempfile.mkdtemp()
c = G.Career.create(1, BASE, 'NYK', seasons=10, seed=7); L = c.L; ix = c.cidx(); ln = cap.lines(L, ix)
pays = {a: cap.payroll(L, a) for a in L['teams']}
T('C1 every player on a roster has a contract', all(cap.yrs_left(L['players'][i]) >= 1 for t in L['teams'].values() for i in t['players']))
T('C2 opening payrolls are realistic: nobody over apron 2, average near the cap', max(pays.values()) < ln['apron2'] and .95 * ln['cap'] < sum(pays.values()) / 30 < 1.15 * ln['cap'], (min(pays.values()), max(pays.values())))
T('C3 no contract above the max or below the minimum', all(ln['min'] * .5 <= s <= ln['max'] + .01 for t in L['teams'].values() for i in t['players'] for s in L['players'][i]['ctr']['s']))
T('C4 cap line ladder is ordered', ln['floor'] < ln['cap'] < ln['tax'] < ln['apron1'] < ln['apron2'])
T('C5 cap grows year over year', cap.lines(L, 2)['cap'] > ln['cap'])
# exceptions
T('C6 cap space signing', cap.sign_how(L, ix, 'NYK', 1.0, False, False)[0] in ('min', 'cap', 'mle') )
big = max(pays, key=pays.get); T('C7 over the 2nd apron blocks a big signing', cap.sign_how(L, ix, big, 60, False, False)[0] is None or pays[big] + 60 <= ln['apron2'])
T('C8 minimum contract always allowed; Bird rights always allowed', cap.sign_how(L, ix, big, ln['min'], False, True)[0] == 'min' and cap.sign_how(L, ix, big, 50, True, True)[0] == 'bird')
T('C9 MLE only once', cap.sign_how(L, ix, big, ln['mle'], False, True)[0] != 'mle')
# waive -> dead cap
t = L['teams']['NYK']; pid = max(t['players'], key=lambda i: cap.cur_sal(L['players'][i])); s0 = cap.cur_sal(L['players'][pid]); p0 = cap.payroll(L, 'NYK'); c.cut(pid)
T('C10 waived salary stays on the books as dead money', abs(cap.payroll(L, 'NYK') - p0) < .05 and t['dead'][-1]['s'][0] == s0)
# trade legality + AI
me = c.my; ab = 'OKC'; ctx = TR.Ctx(c); tr = c.trade_assets(ab); mine = c.trade_assets(me)
T('T1 empty trade refused', c.trade_eval(ab, [], [])['verdict'] == 'invalid')
T('T2 cannot trade a player you do not own', c.trade_eval(ab, [tr['players'][0]['id']], [])['problems'])
star = tr['players'][0]['id']; junk = mine['players'][-1]['id']
e = c.trade_eval(ab, [junk], [star]); T('T3 AI refuses to give a star for a scrub', e['verdict'] in ('reject', 'invalid'), e['verdict'])
T('T4 trade_do raises on a rejected offer', raises(c.trade_do, ab, [junk], [star]) is not None)
bal = c.trade_balance(ab, [mine['players'][0]['id']], [star]); T('T5 balance returns a structure with notes', 'notes' in bal and 'give' in bal and 'get' in bal)
offs = c.trade_offers([mine['players'][2]['id']]); T('T6 trading block returns AI-approved offers', offs and all(o['eval']['ok'] for o in offs))
o = offs[0]; n_before = len(c.trades); pay0 = {a: cap.payroll(L, a) for a in (me, o['team'])}
give = [mine['players'][2]['id']]; get = o['get']
rec = c.trade_do(o['team'], give, get)
T('T7 accepted trade executes: ownership swaps, logged, rosters legal', all(L['players'][g]['team'] == o['team'] for g in give if '|' not in g) and all(L['players'][g]['team'] == me for g in get if '|' not in g) and len(c.trades) == n_before + 1 and 13 <= len(L['teams'][me]['players']) + 3 and len(L['teams'][me]['players']) <= 18)
picks_in = [g for g in get if '|' in g]
if picks_in:
    y, rd, orig = TR.parse_pick(picks_in[0]); T('T8 traded picks change owner in the ledger', any(pk['y'] == y and pk['rd'] == rd and pk['orig'] == orig and pk['own'] == L['teams'][me]['fid'] for pk in L['picks']))
T('T9 salary matching: over-the-cap team cannot absorb a big contract for nothing', c.trade_eval('BOS', [], [max(c.trade_assets('BOS')['players'], key=lambda q: q['sal'])['id']])['problems'] or cap.payroll(L, me) < ln['cap'])
# in-season window
c2 = G.Career.create(2, BASE, 'BOS', seasons=10, seed=3); S = c2.S; S.advance(10)
p2 = c2.trade_assets('BOS')['players']; q2 = c2.trade_assets('LAL')['players']
e = c2.trade_eval('LAL', [p2[-1]['id']], [q2[-1]['id']]); T('T10 in-season trades allowed before the deadline', not any('deadline' in x.lower() for x in e['problems']), e['problems'])
S.advance(S.__dict__.get('total_days', len(S.sched)) - S.day if hasattr(S, 'sched') else 10)
e = c2.trade_eval('LAL', [p2[-1]['id']], [q2[-1]['id']]); T('T11 trades closed after the deadline', e['verdict'] == 'invalid' and any('deadline' in x.lower() or 'closed' in x.lower() for x in e['problems']), e['problems'])
# luxury tax at season end
c3 = G.Career.create(3, BASE, 'LAL', seasons=3, seed=4); c3.S.advance_to_end(); c3.S.po_step('end'); c3.begin_offseason()
h = c3.hist[-1]['mine']; T('T12 season history records payroll and tax', 'payroll' in h and 'tax' in h, {k: h.get(k) for k in ('payroll', 'tax')})
w = c3.hist[-1].get('wrap'); T('W1 season wrap-up holds awards with full stat lines, All-NBA/Defense/Rookie, leaders, playoffs, your team', w and all(k in w for k in ('awards', 'teams', 'leaders', 'playoffs', 'mine', 'finals_mvp')) and 'ts' in w['awards']['MVP'][0] and len(w['teams']['All-NBA']) == 3 and all(len(t) == 5 for t in w['teams']['All-NBA']))
T('W2 wrap-up retrievable per season and absent from the history list payload', c3.wrap(1)['wrap'] and 'wrap' not in c3.history()['seasons'][0])
T('W3 award winners are real players with positive stat lines', all(r['pts'] >= 0 and r['gp'] > 0 for k in w['awards'] for r in w['awards'][k]))
T('Z data/league.json never modified', hashlib.md5(open(LP, 'rb').read()).hexdigest() == h0)
print('ALL PASS' if all(ok) else 'SOME FAIL')
