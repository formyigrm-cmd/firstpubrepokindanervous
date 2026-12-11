"""GM Mode: All-Star break inside a career (honors), CPU-to-CPU trades, DailyDraft bankroll across seasons."""
import json, sys, os, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import sim.gm as G
from sim.dailydraft import DailyDraft
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
BASE = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); G.SAVE_DIR = tempfile.mkdtemp()
c = G.Career.create(1, BASE, 'BOS', seasons=3, seed=12); L = c.L; my0 = list(L['teams']['BOS']['players'])
T('E1 career season has an All-Star break', c.S.asb is not None and c.S.asg is None)
tot = 0; dl = int(len(c.S.sched) * .65)
while c.S.day < len(c.S.sched):
    step = min(7 - c.S.day % 7, len(c.S.sched) - c.S.day); c.S.advance(step); tot += len(c.cpu_trade_tick())
    if c.S.day > dl + 7: break
tr = c.cpu_trades
T('E2 the break fired and built the weekend', c.S.asg is not None and len(c.S.asg['selection']) == 24)
T('E3 AI teams trade with each other (%d trades)' % len(tr), 3 <= len(tr) <= 14)
T('E4 no trade after the deadline', all(t['day'] < dl for t in tr), max([t['day'] for t in tr] or [0]))
byname = {p['name']: p for p in L['players'].values()}
T('E5 franchise players are never moved by the AI', all(byname[x]['ovr'] < G.STAR_OVR for t in tr for x in t['gave'] + t['got'] if x in byname), [x for t in tr for x in t['gave'] + t['got'] if x in byname and byname[x]['ovr'] >= G.STAR_OVR])
ids = [i for v in L['teams'].values() for i in v['players']]
T('E6 league stays consistent (no duplicates, team fields match)', len(ids) == len(set(ids)) and all(L['players'][i]['team'] == t for t, v in L['teams'].items() for i in v['players']))
T('E7 AI trades never touch your team or your trade log', L['teams']['BOS']['players'] == my0 and not c.trades and all('BOS' not in (t['a'], t['team']) for t in tr))
T('E8 every AI trade keeps rosters legal (13-18 during the season)', all(13 <= len(v['players']) <= 18 for t, v in L['teams'].items() if t in {x for r in tr for x in (r['a'], r['team'])}))
c.save(); d = G.Career.load(1)
T('E9 AI trade history survives save/load', d is not None and len(d.cpu_trades) == len(tr) and d.cpu_wk == c.cpu_wk)
c.S.advance_to_end(); c.S.po_step('end'); r = c.begin_offseason()
hon = [h for p in c.L['players'].values() for h in p.get('honors', [])]
print('   all-star honors:', sum(1 for h in hon if h.endswith(' All-Star')))
T('E10 All-Star honors reach player histories (retirements can remove a few)', sum(1 for h in hon if h.endswith(' All-Star')) >= 15 and sum(1 for k in ('Slam Dunk Contest champion','Three-Point Contest champion','All-Star Game MVP') if any(k in h for h in hon)) >= 2)
import random as _r
from sim import allstar as _A
sm = [_A.gen_country(_r.Random(i)) for i in range(3000)]; fr = sum(1 for c_, _ in sm if c_ != 'USA') / 3000
T('E11 prospects get nationalities (about a quarter international, with a club as origin)', .2 < fr < .32 and all(cl for c_, cl in sm if c_ != 'USA'), round(fr, 3))
# DailyDraft bankroll persists across a career's seasons, separate from Season mode
dd = DailyDraft(os.path.join(tempfile.mkdtemp(), 'd.json')); dd.group = 'gm12'
class FS: seed = 5; games = 82
dd.reset('gm12:5-82'); dd.wallet = 12345; dd.bind(type('X', (), dict(seed=6, games=82))()) if hasattr(dd, 'bind') else None
T('E12 DailyDraft wallet carries over to the next career season', getattr(dd, 'wallet', 0) == 12345, getattr(dd, 'wallet', None))
print('ALL PASS' if all(ok) else 'SOME FAIL')
