"""Player / team runtime models. Ratings (0-99) map linearly to the probabilities and per-36 rates the engine uses,
so editing a rating in the roster editor changes behaviour."""
import math
SUFFIX = {'Jr.', 'Sr.', 'II', 'III', 'IV'}
POSIDX = {'PG': 0, 'SG': 1, 'SF': 2, 'PF': 3, 'C': 4}
STAT_KEYS = ['pts', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta', 'orb', 'drb', 'ast', 'stl', 'blk', 'tov', 'pf', 'pm', 'opo', 'dpo', 'pfo', 'pao']

def clamp(x, lo, hi): return lo if x < lo else hi if x > hi else x
def lerp(r, lo, hi): return lo + (r - 40) / 59.0 * (hi - lo)
def surname(n):
    p = n.split()
    if len(p) >= 2 and p[-1] in SUFFIX: return p[-2] + ' ' + p[-1]
    return p[-1]

class Player:
    def __init__(s, d, side):
        s.d = d; s.id = d['id']; s.name = d['name']; s.last = surname(d['name']); s.pos = d['pos']; s.ht = d['ht']; s.wt = d['wt']
        s.num = d['num']; s.team = d['team']; s.side = side; s.age = d.get('age', 26)
        R = d['ratings']; T = d['tend']; s.R = R; s.T = T
        s.p3 = clamp(lerp(R['three'], .26, .43), .15, .50); s.pm = clamp(lerp(R['mid'], .33, .50), .2, .6)
        s.pr = clamp(lerp(R['fin'], .52, .76), .35, .85); s.pft = clamp(lerp(R['ft'], .55, .92), .3, .97)
        s.ast36 = max(.2, lerp(R['pass'], .4, 11.0)); s.tov36 = max(.5, lerp(R['sec'], 4.4, .8))
        s.stl36 = max(.05, lerp(R['stl'], .2, 2.4)); s.blk36 = max(.0, lerp(R['blk'], 0, 5.0))
        s.orb36 = max(.1, lerp(R['orb'], .2, 4.2)); s.drb36 = max(.5, lerp(R['drb'], 1.5, 11.5))
        s.fga36 = max(.5, T['fga36']); s.r3 = clamp(T['r3'] * ((d.get('cal') or {}).get('r3c', 1.0)), 0, .9); s.rim = clamp(T['rimsh'], .1, .9); s.ftr = max(.02, T['ftr'])
        cal = d.get('cal') or {}
        s.cal = cal; s.ef = cal.get('ef', 0.0); s.e3 = cal.get('e3', 0.0); s.fga36 *= cal.get('ug', 1.0); s.orb36 *= cal.get('rb', 1.0); s.drb36 *= cal.get('rb', 1.0)
        s.stl36 *= cal.get('sl', 1.0); s.blk36 *= cal.get('bk', 1.0); s.ag = cal.get('ag', 1.0); s.tv = cal.get('tv', 1.0)
        s.tmin = d.get('tmin', 0.0) * cal.get('mn', 1.0); s.ovr = d['ovr']; s.grp = 'G' if s.pos in ('PG', 'SG') else ('W' if s.pos == 'SF' else 'B')
        s.size = s.ht + .08 * s.wt
        s.tgt36 = None; s.comf = 0.0; s.fga_base = s.fga36; s.ugc = 1.0          # GM-mode usage system (sim/usage.py)
        s.reset()
        s.form = 0.0

    def reset(s):
        s.xm = 0.0; s.energy = 100.0; s.st = {k: 0 for k in STAT_KEYS}; s.sec = 0.0; s.stint = 0.0; s.bench = 0.0
        s.on = False; s.dq = False; s.out = None; s.inj_mult = 1.0; s.q_sec = 0.0; s.first_on = None

    def eff(s):  # fatigue multiplier on skill 0.88..1
        return 1.0 - 0.12 * (100.0 - s.energy) / 100.0

class TeamState:
    def __init__(s, t, players, side, lineup=None):
        s.t = t; s.abbr = t['abbr']; s.name = t['name']; s.side = side; s.color = t['color']; s.coach = t['coach']
        s.id = t['identity']; s.cc = t['coach_cfg']; s.players = {p.id: p for p in players}
        s.roster = list(players)
        s.score = 0; s.fouls_q = 0; s.timeouts = 7; s.to_q4 = 0; s.to_last3 = 0
        s.pace = s.id['pace'] * t.get('pace_cal', 1.0); s.assign = {}
        s.stats = dict(paint=0, fb=0, second=0, off_tov=0, bench=0, largest_lead=0, tov_pts=0)
        s.on = []; s.starters = []; s.run_pts = 0
        s.clutch_five = None
