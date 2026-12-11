"""All-Star break + weekend: Team Stars vs Team Stripes vs Team World, plus a 3-point contest and a dunk contest that feed an All-Star Cup."""
import random, copy, math
from .engine import Game

NAMES = {'USA': 'United States', 'FRA': 'France', 'CAN': 'Canada', 'GER': 'Germany', 'AUS': 'Australia', 'ESP': 'Spain', 'SRB': 'Serbia', 'SLO': 'Slovenia', 'GRE': 'Greece', 'TUR': 'Türkiye',
         'LTU': 'Lithuania', 'CMR': 'Cameroon', 'NGR': 'Nigeria', 'BRA': 'Brazil', 'JPN': 'Japan', 'ISR': 'Israel', 'FIN': 'Finland', 'CRO': 'Croatia', 'GEO': 'Georgia', 'MNE': 'Montenegro', 'RUS': 'Russia',
         'BEL': 'Belgium', 'SUI': 'Switzerland', 'AUT': 'Austria', 'CZE': 'Czechia', 'UKR': 'Ukraine', 'ITA': 'Italy', 'CHN': 'China', 'SSD': 'South Sudan', 'COD': 'DR Congo', 'POR': 'Portugal',
         'DOM': 'Dominican Republic', 'PUR': 'Puerto Rico', 'SWE': 'Sweden', 'NED': 'Netherlands', 'GBR': 'Great Britain', 'ARG': 'Argentina', 'NZL': 'New Zealand', 'SEN': 'Senegal', 'MLI': 'Mali', 'POL': 'Poland', 'LAT': 'Latvia', 'BAH': 'Bahamas'}
COUNTRY = {}
for code, names in {
    'FRA': 'Victor Wembanyama;Pacôme Dadiet;Zaccharie Risacher;Alex Sarr;Nolan Traoré;Tidjane Salaün;Rudy Gobert;Bilal Coulibaly;Sidy Cissoko;Noa Essengue;Ousmane Dieng;Rayan Rupert;Mohamed Diawara;Joan Beringer;Moussa Diabaté;Hugo González;Yves Missi',
    'GRE': 'Giannis Antetokounmpo', 'SLO': 'Luka Dončić', 'SRB': 'Nikola Jokić;Bogdan Bogdanović;Nikola Jović', 'CAN': 'Shai Gilgeous-Alexander;Jamal Murray;RJ Barrett;Dillon Brooks;Andrew Wiggins;Bennedict Mathurin;Trey Lyles;Zach Edey;Leonard Miller;Gradey Dick;Ryan Nembhard',
    'CMR': 'Pascal Siakam;Joel Embiid', 'TUR': 'Alperen Şengün', 'ISR': 'Deni Avdija', 'GER': 'Moritz Wagner;Franz Wagner;Dennis Schröder;Tristan Da Silva;Hannes Steinbach', 'ESP': 'Santi Aldama;Aday Mara;Sergio de Larrea',
    'AUS': 'Duop Reath;Josh Giddey;Josh Green', 'BEL': 'Ajay Mitchell', 'LTU': 'Kasparas Jakučionis;Domantas Sabonis', 'FIN': 'Lauri Markkanen', 'CRO': 'Karlo Matković;Ivica Zubac', 'MNE': 'Nikola Vučević',
    'GEO': 'Goga Bitadze;Sandro Mamukelashvili', 'RUS': 'Egor Dëmin', 'BRA': 'Gui Santos', 'AUT': 'Jakob Poeltl', 'SUI': 'Clint Capela', 'JPN': 'Rui Hachimura', 'CZE': 'Vít Krejčí', 'UKR': 'Svi Mykhailiuk',
    'ITA': 'Simone Fontecchio', 'CHN': 'Yang Hansen', 'SSD': 'Khaman Maluach', 'COD': 'Jonathan Kuminga', 'NGR': 'Precious Achiuwa;Josh Okogie;Charles Bassey;Adem Bona', 'POR': 'Neemias Queta',
    'DOM': 'Al Horford', 'PUR': 'Jose Alvarado', 'SWE': 'Pelle Larsson', 'NED': 'Quinten Post'}.items():
    for n in names.split(';'): COUNTRY[n] = code
COUNTRY['Nasir Tolbert'] = 'CAN'
COUNTRY['Jalen Kasongo'] = 'COD'
INTL_CODES = ['FRA', 'CAN', 'GER', 'AUS', 'ESP', 'SRB', 'GRE', 'TUR', 'LTU', 'NGR', 'BRA', 'JPN', 'SLO', 'ITA', 'CMR', 'CRO', 'FIN', 'SEN', 'ARG', 'GBR', 'NZL', 'LAT', 'POL']
INTL_CLUBS = ['Real Madrid', 'FC Barcelona', 'Partizan', 'ASVEL', 'Paris Basketball', 'Crvena Zvezda', 'Olimpia Milano', 'Bayern Munich', 'Alba Berlin', 'NBL Next Stars', 'Fenerbahçe', 'Žalgiris', 'Baskonia', 'Joventut', 'Anadolu Efes', 'Monaco']
TEAMS = {'STR': ('Team Stars', '#ffcb47'), 'STP': ('Team Stripes', '#ff4d6d'), 'WLD': ('Team World', '#19d3ff')}
def country_of(p): return p.get('country') or COUNTRY.get(p['name']) or 'USA'
def is_intl(p): return country_of(p) != 'USA'
def gen_country(rng):
    """prospect nationality: roughly a quarter of the class is international."""
    if rng.random() < .26:
        c = rng.choices(INTL_CODES, [9, 8, 7, 6, 6, 5, 5, 4, 4, 4, 3, 2, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1])[0]
        return c, rng.choice(INTL_CLUBS)
    return 'USA', None

def _val(S, pid, st):
    gp = st['gp']; pts = st['pts'] / gp; reb = (st['orb'] + st['drb']) / gp; ast = st['ast'] / gp; stl = st['stl'] / gp; blk = st['blk'] / gp; tov = st['tov'] / gp
    fga, fta = st['fga'], st['fta']; ts = st['pts'] / (2 * (fga + .44 * fta)) if fga + fta else .5
    return pts + .55 * reb + .9 * ast + 1.2 * stl + 1.0 * blk - .8 * tov + (ts - .56) * 28


class ASGame(Game):
    """10-minute All-Star game: four 2:30 periods, OT of 2 minutes."""
    def start_period(self):
        super().start_period(); self.clock = 150.0 if self.q <= 4 else 120.0
    def frac(self): return min(1.25, self.t / 600.0)


def select(S):
    L = S.L; P = L['players']; rng = random.Random(S.seed * 911 + 3)
    gpmax = max([t['w'] + t['l'] for t in S.rec.values()] or [1])
    rows = []
    for pid, st in S.pst.items():
        p = P.get(pid)
        if not p or p.get('team') not in L['teams'] or not st.get('gp'): continue
        mpg = st['sec'] / 60.0 / st['gp']; r = S.rec[p['team']]; wp = r['w'] / max(1, r['w'] + r['l'])
        rows.append(dict(pid=pid, p=p, gp=st['gp'], mpg=mpg, score=_val(S, pid, st) + .2 * p['ovr'] + 6 * wp, elig=st['gp'] >= max(5, .5 * gpmax) and mpg >= 18))
    rows.sort(key=lambda r: -r['score'])
    def take(lst, n, intl):
        out = []
        for relax in (False, True):
            for r in lst:
                if len(out) >= n: break
                if is_intl(r['p']) != intl or r in out or (r['elig'] is False and not relax): continue
                out.append(r)
        return out
    world = take(rows, 8, True); us = take(rows, 16, False)
    if len(world) < 8:                                      # a league without enough internationals: Team World is filled with the next best players
        for r in [x for x in rows if x not in us and x not in world and x['elig']][:8 - len(world)]: r['fill'] = True; world.append(r)
    sel = us + world; replaced = []
    def inw(r): return is_intl(r['p']) or bool(r.get('fill'))
    hurt = [r for r in sel if S.out.get(r['pid'], 0) >= 1]
    for r in hurt:                                          # injured selections are honored but replaced on the floor
        pool = [x for x in rows if inw(x) == inw(r) and x not in sel and S.out.get(x['pid'], 0) < 1 and x['gp'] >= 5]
        if pool: n = pool[0]; sel[sel.index(r)] = n; replaced.append(dict(pid=r['pid'], name=r['p']['name'], team=r['p']['team'], by=n['p']['name'], by_pid=n['pid'], games=S.out[r['pid']]))
    us = [r for r in sel if not inw(r)]; world = [r for r in sel if inw(r)]
    us.sort(key=lambda r: -r['score']); world.sort(key=lambda r: -r['score'])
    assign = {}; draft = []; order = ['STR', 'STP', 'STP', 'STR'] * 4        # captains pick: snake
    for i, r in enumerate(us): assign[r['pid']] = order[i]; draft.append(dict(pick=i + 1, team=order[i], pid=r['pid'], name=r['p']['name']))
    for r in world: assign[r['pid']] = 'WLD'
    out = []
    for r in us + world:
        st = S.pst[r['pid']]; gp = st['gp']; p = r['p']
        out.append(dict(pid=r['pid'], name=p['name'], pos=p['pos'], team=p['team'], country=country_of(p), age=p.get('age'), ovr=p['ovr'], asg=assign[r['pid']], score=round(r['score'], 1),
                        pts=round(st['pts'] / gp, 1), reb=round((st['orb'] + st['drb']) / gp, 1), ast=round(st['ast'] / gp, 1), gp=gp))
    for t in ('STR', 'STP', 'WLD'):
        grp = sorted([x for x in out if x['asg'] == t], key=lambda x: -x['score'])
        for i, x in enumerate(grp): x['role'] = 'starter' if i < 5 else 'reserve'; x['cap'] = (i == 0 and t != 'WLD') or (i == 0 and t == 'WLD')
    return out, draft, replaced, assign


def _box(g, sd):
    tm = g.sides[sd]; rows = []
    for p in sorted(tm.roster, key=lambda p: -p.st['pts']):
        s = p.st
        rows.append(dict(pid=p.id, name=p.name, min=round(p.sec / 60.0, 1), pts=s['pts'], reb=s['orb'] + s['drb'], ast=s['ast'], stl=s['stl'], blk=s['blk'], tov=s['tov'], fg='%d-%d' % (s['fgm'], s['fga']), tp='%d-%d' % (s['tpm'], s['tpa'])))
    return rows


def play_game(S, sel, a, b, seed, final=False):
    L = S.L; T0 = next(iter(L['teams'].values()))
    AL = dict(teams={}, players=L['players'], meta=L.get('meta', {}))
    for k in (a, b):
        ids = [x['pid'] for x in sel if x['asg'] == k and S.out.get(x['pid'], 0) < 1]
        t = copy.deepcopy(T0); t.update(abbr=k, name=TEAMS[k][0], city='', nick=TEAMS[k][0], color=TEAMS[k][1], coach='All-Star Staff', players=ids, starters=ids[:5], rotation=ids)
        t['identity'] = dict(t['identity'], pace=101.0); t['pace_cal'] = 1.0; AL['teams'][k] = t
    g = ASGame(AL, a, b, seed=seed, opts=dict(injuries=False, home=False, coach_timeouts=False))
    for tm in g.sides.values():
        for p in tm.roster: p.tmin = 6.5; p.d = dict(p.d); p.form = g.rng.gauss(0, .012)
    guard = 0
    while not g.over and guard < 3000: g.step(); guard += 1
    return dict(h=a, a=b, hs=g.score['H'], as_=g.score['A'], ot=g.q > 4, final=final, box={a: _box(g, 'H'), b: _box(g, 'A')})


def _p_three(p, rng): return max(.2, min(.72, .27 + .0072 * (p['ratings']['three'] - 50) + .0015 * (p['ratings'].get('cons', 60) - 60) * 0 + rng.gauss(0, .035)))


def three_contest(S, sel, assign, rng):
    P = S.L['players']; cand = []
    for pid, st in S.pst.items():
        p = P.get(pid)
        if not p or p.get('team') not in S.L['teams'] or S.out.get(pid, 0) >= 1 or st['tpa'] < 40: continue
        cand.append((p['ratings']['three'] * .6 + 100 * st['tpm'] / max(1, st['tpa']) * .4 + min(st['tpa'] / st['gp'], 9) * 1.2, p))
    cand.sort(key=lambda x: -x[0]); field = [p for _, p in cand[:8]]
    ranked = {x['pid']: i for i, x in enumerate(sel)}
    def team_of(p, k): return assign.get(p['id']) or ('WLD' if is_intl(p) else ('STR', 'STP')[k % 2])
    cont = [dict(pid=p['id'], name=p['name'], team=p['team'], country=country_of(p), asg=team_of(p, i), three=p['ratings']['three']) for i, p in enumerate(field)]
    def shoot(pid):
        p = P[pid]; racks = []; money = rng.randrange(5)
        # the money-ball rack goes on the shooter's hot spot (random here); last ball of each other rack is worth two
        for r in range(5):
            tot = 0; balls = []
            for b in range(5):
                v = 2 if (r == money or b == 4) else 1; made = rng.random() < _p_three(p, rng); balls.append((v, made)); tot += v if made else 0
            racks.append(dict(pts=tot, balls=''.join(('M' if m else 'x') if v == 1 else ('$' if m else 'o') for v, m in balls), money=(r == money)))
        return racks
    rounds = []; names = {c['pid']: c for c in cont}
    r1 = []
    for c in cont: rk = shoot(c['pid']); r1.append(dict(pid=c['pid'], racks=rk, total=sum(x['pts'] for x in rk)))
    r1s = sorted(r1, key=lambda x: (-x['total'], rng.random())); rounds.append(dict(name='First round', rows=r1s))
    adv = [x['pid'] for x in r1s[:3]]
    r2 = []
    for pid in adv: rk = shoot(pid); r2.append(dict(pid=pid, racks=rk, total=sum(x['pts'] for x in rk)))
    r2s = sorted(r2, key=lambda x: (-x['total'], rng.random())); rounds.append(dict(name='Final', rows=r2s))
    # ties are settled by a one-rack shoot-off (recorded as part of the final)
    return dict(contestants=cont, rounds=rounds, champ=r2s[0]['pid'], order=[x['pid'] for x in r2s])


DUNKS = [(0, 'Two-hand slam'), (1, 'One-hand tomahawk'), (2, 'Reverse jam'), (3, 'Windmill'), (4, 'Between-the-legs'), (5, 'Off the backboard, 360'), (6, 'Free-throw-line jump'), (7, 'Over a courtside car'), (8, 'Between-the-legs windmill from the line'), (9, '540 reverse, over a teammate')]
def _dunk_comp(p):
    R = p['ratings']; return .45 * R['dunk'] + .25 * R['vert'] + .15 * R['ath'] + .15 * R.get('creat', 60)


def dunk_contest(S, sel, assign, rng):
    P = S.L['players']; cand = []
    hot = {x['pid'] for x in sel[:6]}
    for pid, p in P.items():
        if p.get('team') not in S.L['teams'] or S.out.get(pid, 0) >= 1 or p.get('age', 27) > 29 or pid in hot: continue
        cand.append((_dunk_comp(p), p))
    cand.sort(key=lambda x: -x[0]); field = [p for _, p in cand[:4]]
    def team_of(p, k): return assign.get(p['id']) or ('WLD' if is_intl(p) else ('STR', 'STP')[k % 2])
    cont = [dict(pid=p['id'], name=p['name'], team=p['team'], country=country_of(p), asg=team_of(p, i), comp=round(_dunk_comp(p), 1)) for i, p in enumerate(field)]
    def dunk(pid, n):
        p = P[pid]; c = _dunk_comp(p); tries = 0; lvl = max(0, min(9, int((c - 55) / 4.2 + rng.gauss(0, 1.3) + n * .4)))
        while True:
            tries += 1
            if rng.random() < .55 + (c - 60) * .006 - (lvl * .028) - (tries - 1) * -.1 or tries >= 3: break
        made = tries < 3 or rng.random() < .5
        base = 7.4 + (lvl - 3) * .26 + rng.gauss(0, .38); judges = [int(max(5, min(10, round(base + rng.gauss(0, .55))))) for _ in range(5)]
        if not made: judges = [int(max(4, j - 3)) for j in judges]
        elif tries == 2: judges = [max(5, j - 1) for j in judges]
        return dict(name=DUNKS[lvl][1], judges=judges, score=sum(judges), tries=tries, made=made)
    rounds = []
    r1 = []
    for c in cont: d = [dunk(c['pid'], 0), dunk(c['pid'], 1)]; r1.append(dict(pid=c['pid'], dunks=d, total=sum(x['score'] for x in d)))
    r1s = sorted(r1, key=lambda x: (-x['total'], rng.random())); rounds.append(dict(name='First round', rows=r1s))
    fin = []
    for x in r1s[:2]: d = [dunk(x['pid'], 2), dunk(x['pid'], 3)]; fin.append(dict(pid=x['pid'], dunks=d, total=sum(y['score'] for y in d)))
    fs = sorted(fin, key=lambda x: (-x['total'], rng.random())); rounds.append(dict(name='Final', rows=fs))
    return dict(contestants=cont, rounds=rounds, champ=fs[0]['pid'], order=[x['pid'] for x in fs])


def run(S, date_of=None):
    """build the whole weekend once, at the start of the break. Pure function of the season state."""
    rng = random.Random(S.seed * 7919 + 11)
    sel, draft, replaced, assign = select(S)
    bd = S.asb
    # Sunday game: round robin then final
    pairs = [('STR', 'WLD'), ('STP', 'WLD'), ('STR', 'STP')]; rr = []
    for i, (a, b) in enumerate(pairs):
        g = play_game(S, sel, a, b, S.seed * 31 + i + 1)
        if g['hs'] == g['as_']: g['as_'] += 1
        rr.append(g)
    tab = {k: dict(team=k, w=0, l=0, pf=0, pa=0) for k in TEAMS}
    for g in rr:
        h, a = g['h'], g['a']; tab[h]['pf'] += g['hs']; tab[h]['pa'] += g['as_']; tab[a]['pf'] += g['as_']; tab[a]['pa'] += g['hs']
        w, l = (h, a) if g['hs'] > g['as_'] else (a, h); tab[w]['w'] += 1; tab[l]['l'] += 1
    st = sorted(tab.values(), key=lambda r: (-r['w'], -(r['pf'] - r['pa']), -r['pf'])); fa, fb = st[0]['team'], st[1]['team']
    fg = play_game(S, sel, fa, fb, S.seed * 31 + 9, True)
    if fg['hs'] == fg['as_']: fg['as_'] += 1
    champ = fg['h'] if fg['hs'] > fg['as_'] else fg['a']
    # MVP: best performer on the champion across the games they played
    agg = {}
    for g in rr + [fg]:
        if champ in g['box']:
            for r in g['box'][champ]: a = agg.setdefault(r['pid'], dict(r, pts=0, reb=0, ast=0, stl=0, blk=0, tov=0)); [a.__setitem__(k, a[k] + r[k]) for k in ('pts', 'reb', 'ast', 'stl', 'blk', 'tov')]
    mvp = max(agg.values(), key=lambda r: r['pts'] + .7 * r['reb'] + 1.1 * r['ast'] + 1.5 * (r['stl'] + r['blk']) - r['tov'])
    three = three_contest(S, sel, assign, rng); dunk = dunk_contest(S, sel, assign, rng)
    cup = {k: dict(team=k, name=TEAMS[k][0], color=TEAMS[k][1], three=0, dunk=0, game=0, total=0) for k in TEAMS}
    cont3 = {c['pid']: c for c in three['contestants']}; cont_d = {c['pid']: c for c in dunk['contestants']}
    for pts, pid in zip((3, 2, 1), three['order']): cup[cont3[pid]['asg']]['three'] += pts
    for pts, pid in zip((3, 2), dunk['order']): cup[cont_d[pid]['asg']]['dunk'] += pts
    for g in rr: cup[g['h'] if g['hs'] > g['as_'] else g['a']]['game'] += 1
    cup[champ]['game'] += 3
    for c in cup.values(): c['total'] = c['three'] + c['dunk'] + c['game']
    cs = sorted(cup.values(), key=lambda c: (-c['total'], c['team'] != champ))
    return dict(v=1, day=bd, selection=sel, draft=draft, replaced=replaced, teams={k: dict(name=v[0], color=v[1]) for k, v in TEAMS.items()},
                game=dict(rr=rr, table=st, final=fg, champion=champ, mvp=mvp), three=three, dunk=dunk, cup=dict(rows=cs, winner=cs[0]['team']))


def honors(asg):
    """[(pid, text)] for the season's honors list."""
    out = [(x['pid'], 'All-Star') for x in asg['selection']] + [(r['pid'], 'All-Star') for r in asg.get('replaced', [])]
    out.append((asg['game']['mvp']['pid'], 'All-Star Game MVP')); out.append((asg['three']['champ'], 'Three-Point Contest champion')); out.append((asg['dunk']['champ'], 'Slam Dunk Contest champion'))
    return out
