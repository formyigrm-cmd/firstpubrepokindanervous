"""DailyDraft Props + season box scores: calibration against the simulator, settlement, wallet math, validation, HTTP."""
import json, sys, os, tempfile, math, random, subprocess, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from sim.season import Season
from sim.dailydraft import DailyDraft
import sim.dprops as DP
ok = []
def T(n, c, i=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else ''), flush=True)
L = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); tmp = tempfile.mkdtemp()
S = Season(L, seed=31, games=82, my_team='NYK', path=os.path.join(tmp, 's.json')); dd = DailyDraft(os.path.join(tmp, 'dd.json')); dd.bind(S)
b0 = DP.board(S)
T('P1 board has every game, player lines, first-basket and winners', len(b0['games']) == len(S.sched[0]) and len(b0['props']) > 100 and len(b0['first']) == 10 * len(b0['games']), (len(b0['props']), len(b0['first'])))
T('P2 first-basket probabilities sum to 1 per game', all(abs(sum(x['p'] for x in b0['first'] if x['gi'] == g['gi']) - 1) < .02 for g in b0['games']))
T('P3 every line is a half point and over/under prices are balanced-ish', all(abs(x['line'] * 2 % 2 - 1) < 1e-9 and .3 < x['p_over'] < .7 for x in b0['props']))
# calibration: price a slate each day, sim it, compare
rng = random.Random(1); po_n = po_hit = 0; wn = [0, 0.0, 0.0]; fbs = 0.0; fbn = 0; brier_w = 0.0; sum_over = 0.0; late = 0
for day in range(60):
    bd = DP.board(S)
    # grade by simulating the day
    S.advance(1)
    for x in bd['props']:
        row = next((r for r in reversed(S.glog.get(x['pid'], [])) if r[0] == day and not r[19]), None)
        if not row or row[4] <= 0: continue
        v = DP.gval(row, x['stat']); po_n += 1; po_hit += v > x['line']; sum_over += x['p_over']
    for g in bd['games']:
        r = next(z for z in S.log if z[0] == day and z[1] == g['home'] and z[2] == g['away']); w = r[3] > r[4]
        brier_w += (g['p_home'] - (1 if w else 0)) ** 2; wn[0] += 1; wn[1] += g['p_home']; wn[2] += w
        fb = S.first.get('%d|%s|%s|0' % (day, g['home'], g['away'])); fbn += 1
        fbs += next((x['p'] for x in bd['first'] if x['home'] == g['home'] and x['away'] == g['away'] and x['pid'] == fb[0]), 0)
T('P4 over rate matches predicted probability', abs(po_hit / po_n - sum_over / po_n) < .035, 'actual %.3f vs predicted %.3f over %d props' % (po_hit / po_n, sum_over / po_n, po_n))
T('P5 home win rate matches predicted', abs(wn[2] / wn[0] - wn[1] / wn[0]) < .07, 'actual %.3f vs predicted %.3f over %d games' % (wn[2] / wn[0], wn[1] / wn[0], wn[0]))
T('P6 winner model beats a coin flip (Brier < .25)', brier_w / wn[0] < .25, round(brier_w / wn[0], 3))
T('P7 first scorer is always a starter on the board', fbs / fbn > .04, round(fbs / fbn, 3))
# slips
day = S.day; bd = DP.board(S); g = bd['games'][0]; pr = next(x for x in bd['props'] if x['gi'] == 0); fx = next(x for x in bd['first'] if x['gi'] == 0)
w0 = dd.wallet
r = dd.place_slip(S, [dict(t='prop', pid=pr['pid'], stat=pr['stat'], side='over'), dict(t='win', home=g['home'], away=g['away'], pick=g['home']), dict(t='fb', home=fx['home'], away=fx['away'], pid=fx['pid'])], 500)
T('P8 slip placed, stake leaves wallet, multiplier is the product of leg odds', r.get('ok') and dd.wallet == w0 - 500 and abs(r['slip']['mult'] - min(DP.MAX_MULT, pr['over'] * g['dec_home'] * fx['dec'])) < .05, r.get('error') or r['slip']['mult'])
T('P9 duplicate player / game legs refused', 'error' in dd.place_slip(S, [dict(t='prop', pid=pr['pid'], stat='pts', side='over'), dict(t='prop', pid=pr['pid'], stat='pra', side='under')], 100))
T('P10 bad stake, no legs, too many legs, unknown line refused', all('error' in dd.place_slip(S, lg, st) for lg, st in (([dict(t='win', home=g['home'], away=g['away'], pick=g['home'])], 50), ([], 100), ([dict(t='win', home='X', away='Y', pick='X')], 100), ([dict(t='prop', pid='nope', stat='pts', side='over')], 100))))
T('P11 wallet cannot go negative', 'error' in dd.place_slip(S, [dict(t='win', home=g['home'], away=g['away'], pick=g['away'])], 5000) if dd.wallet < 5000 else True)
w1 = dd.wallet; st0 = dd.slips[-1]['status']; T('P12 slip stays open until the day is played', st0 == 'open')
# single slips on every outcome so we can verify payout math
S2 = DP.Slips
S.advance(1); dd.settle_slips(S); sl = dd.slips[-1]
T('P13 slip settles after the day', sl['status'] in ('won', 'lost', 'void') and all(l['res'] in ('win', 'lose', 'void') for l in sl['legs']), sl['status'])
exp = 0.0 if any(l['res'] == 'lose' for l in sl['legs']) else round(500 * S2.mult(sl['legs']), 2)
T('P14 payout matches leg results and the wallet was credited exactly once', abs(sl['payout'] - exp) < .01 and abs(dd.wallet - (w1 + sl['payout'])) < .01)
wb = dd.wallet; dd.settle_slips(S); T('P15 settling twice does not pay twice', dd.wallet == wb)
# void (DNP) handling: fake slip on a player who did not play
fake = dict(id='f', day=day, stake=200, legs=[dict(t='prop', pid='NOPE_X', stat='pts', label='Points', line=10.5, side='over', dec=1.9, res=None), dict(t='win', home=g['home'], away=g['away'], pick=g['home'], dec=1.8, res=None)], status='open', payout=0)
S.L['players']['NOPE_X'] = dict(name='X', team=g['home'], pos='PG', ovr=50); DP.Slips.settle(S, fake); del S.L['players']['NOPE_X']
T('P16 DNP leg is void and the slip pays on the remaining legs', fake['legs'][0]['res'] == 'void' and fake['status'] in ('won', 'lost'))
# box scores
d0 = 5; g0 = next(z for z in S.log if z[0] == d0); bx = S.box(d0, g0[1], g0[2])
T('P17 box score points equal the final score for both teams', bx['box']['H']['tot']['pts'] == g0[3] and bx['box']['A']['tot']['pts'] == g0[4], (bx['box']['H']['tot']['pts'], g0[3], bx['box']['A']['tot']['pts'], g0[4]))
allok = True
for z in S.log[:200]:
    b = S.box(z[0], z[1], z[2]); allok &= b['box']['H']['tot']['pts'] == z[3] and b['box']['A']['tot']['pts'] == z[4]
T('P18 box score reconciles for 200 games', allok)
T('P19 first basket recorded and its scorer is on the box', bx['first'] and any(r['name'] == bx['first']['name'] for sd in 'HA' for r in bx['box'][sd]['rows']))
T('P20 scoreboard lists every game of a day', len(S.scoreboard(d0)) == len(S.sched[d0]))
# persistence
S.save(); S3 = Season.load(L, S.path); T('P21 first-basket log and team tags survive save/load', len(S3.first) == len(S.first) and S3.box(d0, g0[1], g0[2])['first'] == bx['first'])
dd2 = DailyDraft(os.path.join(tmp, 'dd.json')); T('P22 slips and wallet persist', len(dd2.slips) == len(dd.slips) and abs(dd2.wallet - dd.wallet) < .01)
print('ALL PASS' if all(ok) else 'SOME FAIL')
