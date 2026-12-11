"""GM-mode usage system, role comfort, rotation timelines and AI trade volume."""
import json, sys, os, tempfile, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sim.gm as G, sim.usage as U, sim.timeline as TL
from sim.engine import Game
bad = 0
def T(n, c, i=''):
    global bad
    print(('PASS ' if c else 'FAIL ') + n + ('  ' + str(i) if i else '')); bad += 0 if c else 1
G.SAVE_DIR = tempfile.mkdtemp()
BASE = json.load(open('data/league.json'))
c = G.Career.create(1, BASE, 'KC', seasons=3, seed=11); L = c.L; S = c.S
T('U1 GM leagues turn the usage system on', L['meta'].get('usage') is True)
# a star moves to KC
t = L['teams']; t['NOP']['players'].remove('NOP_jonahporter'); t['KC']['players'].append('NOP_jonahporter'); L['players']['NOP_jonahporter']['team'] = 'KC'
G.rebuild_rotation(L, 'NOP'); G.rebuild_rotation(L, 'KC')
v = c.strategy()['usage']; por = next(p for p in v['players'] if p['id'] == 'NOP_jonahporter')
T('U2 auto volume comes from his past stats (not ratings): ~19 FGA/36', 17 < por['base'] < 22 and por['src'] != 'tendencies', por)
T('U3 auto keeps him as an option on his new team', por['opt'] in (1, 2, 3))
def sim(n, ab='KC'):
    acc = {}
    for k in range(n):
        g = Game(L, ab, 'BOS', seed=k); g.sim_all(); U.after_game(g)
        for p in g.sides['H'].roster:
            if p.sec > 0: a = acc.setdefault(p.id, [0, 0.0, 0, 0]); a[0] += 1; a[1] += p.sec / 60; a[2] += p.st['fga']; a[3] += p.st['pts']
    return acc
a = sim(30)['NOP_jonahporter']; fga36 = a[2] / a[1] * 36
T('U4 a traded star keeps his shot volume (>= 15 FGA/36, was ~9 before the system)', fga36 >= 15, round(fga36, 1))
# manual: bench player to option 1
c.set_usage('manual', ['KC_jahariEasley'.lower().replace('jahari', 'jahari') if False else next(i for i in t['KC']['players'] if i.endswith('jahariEasley'.lower())), 'NOP_jonahporter', 'KC_matthiasbrandt'])
v2 = {p['id']: p for p in c.strategy()['usage']['players']}; e = next(p for p in v2.values() if p['opt'] == 1)
T('U5 manual Option 1 gets the first-option slot', e['tgt'] > e['base'] + 5, (e['base'], e['tgt']))
T('U6 jump shows as lost comfort', e['adapt'] < 60, e['adapt'])
col = v2['KC_cameroncollier']; T('U7 a former top scorer left out of the options stops being a volume shooter', col['opt'] == 0 and col['tgt'] < col['base'] - 3, (col['base'], col['tgt']))
# comfort efficiency: same player, comfortable vs forced
g = Game(L, 'KC', 'BOS', seed=1); pe = next(p for p in g.sides['H'].roster if p.id == e['id'])
T('U8 forced role lowers his make probability in game', pe.comf > .02 and pe.tv > 0, round(pe.comf, 3))
for _ in range(40): S.advance(1) if S.day < 40 else None
for k in range(25):
    gg = Game(L, 'KC', 'BOS', seed=500 + k); gg.sim_all(); U.after_game(gg)
u = L['players'][e['id']]['usg']; T('U9 each game in the role makes him more comfortable (usual volume rises)', u['u'] > e['base'] + 1.5, (e['base'], round(u['u'], 1)))
# bad team inflation
weak = min(L['teams'], key=lambda ab: U.top5(L, ab)); rows = [dict(id=i, tmin=L['players'][i].get('tmin') or 0, d=L['players'][i]) for i in L['teams'][weak]['players']]
pl, a3 = U.plan(L, weak, rows); T('U10 weakest roster inflates its top options', all(pl[i]['tgt'] >= pl[i]['base'] * 1.0 for i in a3) and any(pl[i]['tgt'] > pl[i]['base'] * 1.02 for i in a3), weak)
# timeline
c.set_usage('auto'); c.set_timeline(True, None, True); tl = L['teams']['KC']['timeline']
T('U11 timeline: 16 blocks x 5, minutes total 240', len(tl['grid']) == 16 and all(len(set(b)) == 5 for b in tl['grid']) and abs(sum(L['players'][i]['tmin'] for i in t['KC']['players']) - 240) < .1)
g = Game(L, 'KC', 'BOS', seed=3); starters = [p.id for p in g.sides['H'].starters]
T('U12 first block = starters', set(starters) == set(tl['grid'][0]))
sec = {}
for k in range(6):
    gg = Game(L, 'KC', 'BOS', seed=70 + k); gg.sim_all()
    for p in gg.sides['H'].roster: sec[p.id] = sec.get(p.id, 0) + p.sec / 60 / 6
want = TL.minutes(tl['grid']); err = [abs(sec.get(i, 0) - want.get(i, 0)) for i in want if want[i] > 0]
T('U13 engine plays each man close to his timeline minutes (mean error < 6)', sum(err) / len(err) < 6, round(sum(err) / len(err), 1))
try: c.set_timeline(None, [tl['grid'][0]] * 16 if False else [['x'] * 5] * 16); T('U14 bad grid rejected', False)
except ValueError: T('U14 bad grid rejected', True)
c.set_lineup(tmin={'KC_cameroncollier': 39}); T('U15 editing minutes regenerates the timeline', L['teams']['KC']['timeline']['on'] and L['players']['KC_cameroncollier']['tmin'] >= 36)
c.set_lineup(auto=True); T('U16 auto rotation drops the timeline', 'timeline' not in L['teams']['KC'])
# trades
S.advance(21); n0 = len(c.cpu_trades); out = c.cpu_trade_burst(n=12, force=True, slack=12.0); T('U17 a forced burst can complete several AI trades', len(out) >= 4, len(out))
# season mode (non-GM league) is untouched
g = Game(BASE, 'KC', 'BOS', seed=3); T('U18 plain Season mode does not use the usage system', not g.usage_on)
print('ALL PASS' if not bad else 'SOME FAIL')
