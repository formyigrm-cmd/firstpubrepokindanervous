#!/usr/bin/env python3
"""Build data/league.json for the fictional 2025-26 NBA from data/mod_roster.txt.

 - roster file = season-start rosters; the season's trades (TRADES below) are applied, so the output is the May-15-2026 state
 - the 51 players with published season lines (STATS) use them exactly (FG/3P/FT %, PPG, RPG, APG, SPG, BPG, GP)
 - everyone else gets a line generated from archetype letter + talent digit (see ARCH); ratings then come from build_data.derive()
Run: python3 build_mod.py   (then tools/calibrate_players.py to refit engine multipliers)
"""
import json, os, re, sys, hashlib
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import build_data as BD

# archetype: fga36, r3(3PA/FGA), p3, p2, ast36, trb36, stl36, blk36, tov36, ftr(FTA/FGA), ft%
ARCH = {
 'g': (21.0, .38, .372, .530, 7.0, 5.6, 1.4, .4, 3.2, .32, .84), 'p': (13.0, .40, .360, .500, 10.6, 4.0, 1.4, .3, 2.8, .22, .80),
 's': (15.5, .42, .365, .510, 3.6, 4.4, 1.2, .3, 2.1, .26, .82), 'h': (12.5, .66, .385, .510, 2.3, 3.8, 1.0, .3, 1.4, .17, .87),
 'w': (10.0, .56, .360, .520, 2.5, 5.2, 1.4, .6, 1.4, .20, .78), 'l': (13.0, .22, .320, .560, 2.8, 5.5, 1.2, .4, 2.3, .36, .72),
 'm': (14.0, .15, .330, .520, 3.0, 5.5, 1.0, .4, 2.0, .25, .80), 'd': (8.0, .46, .330, .500, 2.5, 4.6, 1.9, .5, 1.4, .20, .72),
 'f': (14.0, .35, .350, .530, 3.6, 7.0, 1.1, .7, 2.0, .27, .78), 't': (12.0, .45, .370, .580, 2.5, 9.0, .7, 1.2, 1.7, .20, .78),
 'b': (12.5, .02, .200, .600, 2.5, 11.0, .8, 1.5, 2.2, .35, .68), 'r': (9.5, .02, .150, .620, 1.8, 11.5, .7, 2.6, 1.7, .32, .62),
 'k': (15.0, .25, .350, .560, 6.2, 10.0, 1.0, 1.4, 2.8, .28, .77), 'x': (11.0, .25, .300, .480, 1.8, 5.5, .9, .6, 2.4, .25, .68)}

# published regular-season lines: GP, PPG, RPG, APG, SPG, BPG, FG%, 3P%, FT%
STATS = """Liam Melli|64 33.1 7.6 8.7 1.4 .6 54.8 38.2 78.1
Ky Parker|73 30.1 6.6 8.0 1.6 .5 57.1 41.3 88.4
Quincy Porter|64 28.9 8.4 5.1 1.5 .4 49.6 37.1 82.3
Adin Durmanenko|58 26.2 13.8 7.1 .9 2.7 54.3 28.4 70.6
Elijah Belmont|64 26.9 6.0 7.5 1.2 .4 56.5 39.7 83.1
Jonah Porter|64 26.7 8.9 4.8 1.1 .7 51.2 36.8 80.4
Ryan Walton|80 27.3 11.2 10.0 .8 1.3 50.1 31.4 74.8
Kylian Laurent|70 24.5 13.1 4.2 1.0 3.1 56.9 34.1 72.3
Benji Waters|52 24.3 7.9 3.4 1.0 .5 49.1 37.6 81.2
Chase Madsen|71 23.8 7.2 4.1 1.1 .6 48.3 35.9 85.6
Jae Oubre|68 23.3 4.5 7.0 1.4 .3 46.8 38.4 88.1
Marty Morris|75 22.4 6.1 4.3 2.8 .5 47.2 36.1 84.7
Aleksei Marjanovic|74 20.2 5.8 3.1 1.6 .4 47.9 39.3 82.6
Loukas Romero|71 21.2 9.8 4.2 1.2 1.1 53.0 33.7 78.4
Joey Walton|51 21.8 12.4 4.8 .7 1.6 55.4 27.1 68.3
Victor Riley|47 20.9 5.2 7.0 .9 .2 46.3 46.1 90.2
Cameron Collier|76 23.9 5.3 3.2 1.3 .3 44.7 37.8 91.4
Joey Walker|82 19.5 11.0 3.5 1.2 1.4 53.8 31.6 72.1
George Brooks|76 18.4 12.0 2.1 1.8 2.3 58.2 0 63.1
Johnathan Clarkson|74 22.1 5.4 3.9 1.3 .4 46.1 35.8 80.9
Tyrese Quickley|79 22.9 5.7 6.4 1.5 .4 47.3 37.6 84.3
Matthias Brandt|73 17.8 8.1 2.4 1.0 .9 51.6 36.4 79.8
Jake Thompson|76 18.6 5.1 3.3 1.1 .4 49.2 40.1 84.6
Caleb Dorsey|78 14.3 6.1 7.4 1.4 .3 43.1 34.6 82.1
Isaac Jones|75 21.6 5.0 8.1 1.8 .3 46.4 36.9 81.7
Dasean Jackson|77 18.9 4.2 9.3 1.6 .3 47.8 37.2 83.4
Michael Tokoto|72 22.3 4.8 3.1 1.2 .3 45.9 43.2 85.1
Roy Mitchell|74 16.4 8.3 3.6 .8 1.1 52.7 36.8 77.3
Vasiliy Gagic|73 19.7 5.1 4.6 1.7 .4 46.3 38.1 82.4
Khris Payne|80 23.1 12.9 2.4 1.7 2.5 52.4 28.1 73.6
Rasheed Washington Jr.|69 18.1 8.6 2.4 1.4 .6 50.3 33.1 74.2
Kane Isaac|71 19.4 4.1 8.9 1.8 .3 45.6 37.4 83.8
Brandon Cooks|72 18.3 4.6 3.8 1.4 .4 46.8 38.6 82.1
Armoni McClain|76 20.4 4.8 7.6 1.9 .4 46.2 37.8 81.6
Florian Meister|59 16.1 8.6 2.3 .7 1.8 50.4 40.3 73.1
Tomas Djedovic|71 18.8 7.4 5.1 1.0 1.2 51.3 35.6 78.4
Josh Livingston|74 21.3 4.4 8.3 1.9 .3 46.9 36.2 82.7
Elijah Ellis|71 14.1 8.2 1.8 .7 2.8 60.1 37.4 74.3
Ty'shon Moore|61 17.6 4.3 7.2 2.2 .5 47.4 38.9 84.1
Jayden Quickley|75 20.1 7.8 4.1 1.2 .6 48.1 36.4 80.6
Chance Pearson|72 17.8 11.3 2.1 1.0 1.3 54.2 22.1 68.4
Joshua Brown Jr.|78 21.7 4.3 3.6 1.3 .3 43.8 34.9 80.3
Caden Black|79 16.8 4.1 7.6 1.6 .3 46.3 37.6 81.9
Dojkic Nesterovic|66 16.2 5.1 8.4 1.4 .4 46.8 37.1 80.3
Chuma Akwegbu|74 13.4 9.1 1.6 .8 1.9 61.3 0 67.8
Marshon Myers|78 14.8 7.9 1.4 .6 2.1 57.6 0 64.3
Toni Petrovic|76 14.1 2.8 2.3 1.1 .2 46.1 43.8 88.4
Andrew Phillips|67 17.3 9.4 3.1 .8 1.8 53.6 27.3 74.1
Cameron Ellis|23 14.3 7.7 2.9 1.0 1.4 55.0 36.0 78.0"""
STATS = {l.split('|')[0]: [float(x) for x in l.split('|')[1].split()] for l in STATS.split('\n')}

# (team_from, team_to, [players]) in date order -- all 2025-26 in-season trades from the dissertation
TRADES = [('PHI', 'HOU', ['Ian Newman', 'David Oliver']), ('HOU', 'PHI', ['Johnathan Clarkson']),
          ('MIN', 'DAL', ['Lamar Brewer', 'Micah Fultz']), ('DAL', 'MIN', ['Keion Gordon', 'Jontay Evans Jr.']),
          ('CLE', 'BKN', ['Gabe Goodwin', 'Alejandro Ribas']), ('BKN', 'CLE', ['Noah Roddy', 'Mason Prowell']),
          ('WAS', 'SAC', ['Han Xu']), ('DET', 'WAS', ['Dojkic Nesterovic']), ('SAC', 'DET', ['Trayce Johnson', 'Coby Morrison']),
          ('ORL', 'DAL', ['Jake Labissiere', 'Ross Erickson']), ('DAL', 'ORL', ['Dawson Nealy', 'Fredrick Gordon']),
          ('HOU', 'BOS', ['Cole Gilyard', 'Jacob Walsh']), ('BOS', 'HOU', ['Jorge Garza', 'Clay Lewis']),
          ('MEM', 'SAS', ['Cory Harris', 'Byron Teague']), ('SAS', 'MEM', ['Deshawn Valentine', 'Ian Walker']),
          ('NYK', 'IND', ['Sean Owens', 'Ted Neal']), ('IND', 'NYK', ['Bennedict Miller', 'Damian Roy']),
          ('DEN', 'PHX', ['Chance Pearson']), ('ATL', 'DEN', ['Jay Watanabe']), ('PHX', 'ATL', ['Gabriel Waiters', 'Drew White'])]
ROOKIES = {'AJ White', 'Zack Hampton', 'Noah McCain', 'Jordan Jackson-Davis', 'Dmitri Velickovic', 'Kam Shepherd', 'Caden Edwards', 'Timothé Badji',
           'Blake Walton', 'Caleb Dorsey', 'Jahari Easley', 'Tyler Smith', 'Isaac Rackley', 'Melo Woodard', 'Florian Meister', 'Cameron King',
           'Troy Fall', 'Ethan Hill', 'Joey Walker', 'Bobby Newell'}
OUT = {'Cameron Ellis': 'torn ACL (Nov 29) -- recovery ongoing'}
FLAGS = {'Elijah Belmont': 'high ankle sprain (season over, 2025-26)', 'Brandon Cooks': 'broken finger (season over, 2025-26)',
         "Ty'shon Moore": 'lower-leg stress fracture (season over, 2025-26)', 'Adin Durmanenko': 'torn MCL (season over, 2025-26)',
         'Keion Gordon': 'lower right leg stress fracture (season over, 2025-26)', 'Jacque Dadiet': 'ruptured left Achilles (season over, 2025-26)',
         'Ryan Walton': 'hyperextended right shoulder (playoffs, 2025-26)'}

ADJ_KEYS = ['three', 'mid', 'fin', 'pass', 'sec', 'perd', 'rimp', 'intd', 'help', 'stl', 'blk', 'iq', 'dec', 'aware', 'cons']
ADJ_DEF = ['perd', 'rimp', 'intd', 'help', 'stl', 'blk', 'iq', 'dec', 'aware']
_adj = os.path.join(ROOT, 'data/team_adj.json')
ADJ = json.load(open(_adj)) if os.path.exists(_adj) else {}

COUNTRY = {}
for _c, _n in {'UKR': 'Adin Durmanenko;Mirko Medvedenko;Oleksandr Bilous', 'FRA': 'Kylian Laurent;Dmitri Velickovic', 'SRB': 'Tomas Djedovic;Dojkic Nesterovic;Vasiliy Gagic;Aleksei Marjanovic;Aleksandar Vasic;Aleksej Zigeranovic;Dorka Gurovic',
               'CHN': 'Han Xu;Xu Lai;Qi Geng;Ha Li;Shao Huang;Ha Sun', 'GER': 'Florian Meister;Matthias Brandt', 'GRE': 'Loukas Romero', 'CRO': 'Bruno Rancic;Toni Petrovic',
               'RUS': 'Alexi Kozlov;Dmitri Kasparov;Aleksei Volkov', 'JPN': 'Yuta Lu', 'NGR': 'Olumide Minaya;Ndudi Bouyea;Emeka Nwosu', 'SEN': "Mouhamed N'Diaye",
               'TUR': 'Furkan Demuncyk', 'LTU': 'Kris Brazdeikis', 'CAN': 'Ryan Walton;Mitchell Nance;Andre Livingston;Jordan Beckett;Nathan Laettner', 'AUS': 'Liam Merrill;Drew Timme'}.items():
    for _x in _n.split(';'): COUNTRY[_x] = _c

# usage trims for players that stay ~2-3 ppg hot after calibration (measured over 2-4 seeds)
TRIM = {'Ky Parker': .82, 'Liam Melli': .93, 'Quincy Porter': .93, 'Jake Thompson': .88, 'Florian Meister': .86, 'Elijah Ellis': .86, "Ty'shon Moore": .89, 'Marshon Myers': .84}

def hn(name, k):
    return int(hashlib.md5((name + k).encode()).hexdigest()[:6], 16) / 0xffffff      # 0..1
def ht_str(s): return '%s-%s' % (s[0], s[1:])
def clamp(x, lo, hi): return max(lo, min(hi, x))
def f(x, n=1): return str(round(x, n))

def parse():
    teams, order = {}, []
    cur = None
    for ln in open(os.path.join(ROOT, 'data/mod_roster.txt'), encoding='utf-8'):
        ln = ln.rstrip('\n')
        if re.match(r'^#[A-Z]{2,3}\|', ln):
            h = ln[1:].split('|'); cur = dict(abbr=h[0], city=h[1], nick=h[2], color=h[3], conf=h[4], coach=h[5], pace=float(h[6]), record=h[7], rows=[])
            teams[h[0]] = cur; order.append(h[0])
        elif ln and not ln.startswith('#'):
            n, age, ht, wt, pos, code = ln.split('|'); cur['rows'].append(dict(name=n, age=int(age), ht=ht, wt=wt, pos=pos, a=code[0], d=int(code[1:])))
    return teams, order

TOV_BONUS = {'Caleb Dorsey': 1.0}                       # dissertation: 'extremely inconsistent with turnovers'
def tov_of(n, pts, ast, mpg):
    """realistic turnovers: ~0.15/assist + 0.06/point + small baseline; keeps ast:tov >= ~1.5 for creators."""
    return .13 * ast + .055 * pts + .4 * min(1, mpg / 30) + TOV_BONUS.get(n, 0)

def line(r):
    """per-game stat line (strings in build_data.derive order)."""
    n, a, d = r['name'], r['a'], r['d']
    fga36, r3, p3, p2, ast36, trb36, stl36, blk36, tov36, ftr, ftp = ARCH[a]
    if n in STATS:
        gp, pts, reb, ast, stl, blk, fgp, tpp, ftpp = STATS[n]; fgp /= 100; tpp /= 100; ftpp /= 100
        mpg = min(35.5, 16 + 0.7 * pts) if pts > 0 else 20
        if tpp == 0: r3 = 0
        elif tpp >= .40: r3 = max(r3, .58)
        fga = pts / (2 * fgp + r3 * tpp + ftr * ftpp)
        tpa = r3 * fga; tpm = tpa * tpp; fgm = fgp * fga
        fta = ftr * fga; ftm = fta * ftpp
        tov = tov_of(n, pts, ast, mpg)
        return gp, mpg, [pts, reb, ast, stl, blk, tov, fgm, fga, tpm, tpa, ftm, fta]
    u = lambda k: hn(n, k) - .5
    mpg = clamp(6 + 3.2 * d + u('m') * 3, 4.5, 33.5)
    gp = int(62 + 18 * hn(n, 'g')) if d >= 3 else int(38 + 30 * hn(n, 'g'))
    fga = fga36 * (0.80 + 0.04 * d) * mpg / 36 * (1 + u('u') * .16)
    tpa = r3 * fga; ft = clamp(ftp + u('f') * .08, .5, .93)
    ptm = clamp(p3 + .009 * (d - 4) + u('3') * .04, .15, .46) if tpa > 0 else 0
    pt2 = clamp(p2 + .012 * (d - 4) + u('2') * .05, .38, .68)
    tpm = tpa * ptm; fgm = (fga - tpa) * pt2 + tpm
    fta = ftr * fga; ftm = fta * ft; k = mpg / 36
    pts = 2 * (fgm - tpm) + 3 * tpm + ftm
    ast = ast36 * k * (0.82 + .045 * d) * (1 + u('a') * .2) * 1.15
    return gp, mpg, [pts, trb36 * k * (0.9 + .03 * d) * (1 + u('r') * .2), ast,
                     stl36 * k * (1 + u('s') * .3), blk36 * k * (1 + u('b') * .3), tov_of(n, pts, ast, mpg), fgm, fga, tpm, tpa, ftm, fta]

TEAM_TARGET = dict(pts=113.5, reb=44.0, ast=27.0)           # per-team totals the rotation lines should add up to
def normalize_team(rows, LN):
    """generated players are scaled so the team's lines are realistic in total (240 min, ~113 pts, 44 reb, 27 ast);
    players with published lines are never touched."""
    gen = [i for i, r in enumerate(rows) if r['name'] not in STATS]; pub = [i for i, r in enumerate(rows) if r['name'] in STATS]
    if not gen: return
    pm = sum(LN[i][1] for i in pub); gm = sum(LN[i][1] for i in gen)
    fm = clamp((240 - pm) / gm, .35, 1.15)
    for i in gen:
        LN[i][1] *= fm; LN[i][2] = [x * fm for x in LN[i][2]]
    def per_min(i): return LN[i][1] / 36.0
    for idx, keys in ((0, (0, 6, 7, 8, 9, 10, 11)), (1, (1,)), (2, (2,))):          # pts(+shot columns), reb, ast
        name = ('pts', 'reb', 'ast')[idx]
        tot_pub = sum(LN[i][2][idx] * LN[i][1] / max(LN[i][1], 1) for i in pub)         # per-game values already
        # team total counts only players' per-game numbers (sum of per-game stats = team per-game total)
        tot_gen = sum(LN[i][2][idx] for i in gen)
        sc = clamp((TEAM_TARGET[name] - tot_pub) / tot_gen, .55, 1.6) if tot_gen > 0 else 1
        for i in gen:
            for k in keys: LN[i][2][k] *= sc
    for i in gen:
        v = LN[i][2]; v[5] = tov_of(rows[i]['name'], v[0], v[2], LN[i][1])

def build_hawks(T):
    """Atlanta Hawks = the user's own roster (data/hawks.py); ratings hand-tuned from his scouting reports. Names are never changed."""
    from data.hawks import HAWKS_PLAYERS, HAWKS_TEAM, HAWKS_RATING_OVERRIDES
    tm = dict(name='Atlanta Hawks', city='Atlanta', nick='Hawks', color=T['color'], conf=T['conf'])
    pls = []
    for hp in HAWKS_PLAYERS:
        p = BD.derive(hp['name'], 'ATL', hp['row'])
        p['status'] = hp.get('status', p['status']); p['stats_src'] = 'estimate from scouting report (user-created player)'
        p['bio'] = hp.get('bio', '')
        p['flags'] = ['user-created player; stat line is an estimate built from the scouting report']
        p['tw'] = hp.get('tw', False)
        for k, v in HAWKS_RATING_OVERRIDES.get(hp['name'], {}).items():
            k = k.rstrip('_')
            if k in p['ratings']: p['ratings'][k] = v
            elif k in p['tend']: p['tend'][k] = v
        pls.append(p)
    dlt = ADJ.get('ATL', 0.0)                          # league-balance offset (tools/fit_team_adj.py); 0 = your ratings untouched
    if dlt:
        for p in pls:
            for k in ADJ_KEYS: p['ratings'][k] = int(round(clamp(p['ratings'][k] + dlt, 25, 99)))
            p['ovr'] = int(round(clamp(p['ovr'] + dlt * .6, 40, 99)))
    ht = HAWKS_TEAM
    t = BD.finish_team('ATL', tm, pls, ht['coach'], T['record'], ht['pace'], None, None, extra_notes=ht['notes'])
    n2i = {p['name']: p['id'] for p in pls}
    t['starters'] = [n2i[n] for n in ht['starters_names']]; t['rotation'] = [n2i[n] for n in ht['rotation_names']]
    t['identity'].update(ht['identity']); t['coach_cfg'].update(ht['coach_cfg'])
    for p in pls: p['tmin'] = ht['tmin'].get(p['name'], 0.0)
    return pls, t

def main():
    teams, order = parse()
    for src, dst, names in TRADES:                         # apply in-season trades
        for nm in names:
            r = next(x for x in teams[src]['rows'] if x['name'] == nm)
            teams[src]['rows'].remove(r); teams[dst]['rows'].append(r)
    league = {'teams': {}, 'players': {}, 'meta': {}}
    for ab in sorted(teams):
        T = teams[ab]
        T['rows'].sort(key=lambda r: -(r['d'] if r['name'] not in STATS else r['d'] + .5))
        T['rows'] = T['rows'][:15]                         # 15-man roster cap (drops lowest-talent tail)
        pls = []
        LN = [list(line(r)) for r in T['rows']]; normalize_team(T['rows'], LN)
        for i, r in enumerate(T['rows']):
            gp, mpg, v = LN[i]
            pts, reb, ast, stl, blk, tov, fg, fga, t3, t3a, ft, fta = v
            row = [r['name'], str(i + 1), r['pos'], ht_str(r['ht']), r['wt'], str(r['age']), '', str(int(gp)), f(mpg), f(pts), f(reb), f(ast), f(stl, 2), f(blk, 2), f(tov),
                   f(fg, 2), f(fga, 2), f(t3, 2), f(t3a, 2), f(ft, 2), f(fta, 2)]
            p = BD.derive(r['name'], ab, row)
            dlt = ADJ.get(ab, 0.0)                         # team-strength fit (tools/fit_team_adj.py)
            if dlt:
                for k in (ADJ_KEYS if r['name'] not in STATS else ADJ_DEF): p['ratings'][k] = int(round(clamp(p['ratings'][k] + dlt, 25, 99)))   # published-line players keep their offense
                p['ovr'] = int(round(clamp(p['ovr'] + dlt * .6, 40, 99)))
            p['stats_src'] = '2025-26 dissertation line' if r['name'] in STATS else 'generated from archetype (fictional player)'
            p['flags'] = [] if r['name'] in STATS else ['fictional player; stat line generated from archetype %s%d' % (r['a'], r['d'])]
            if r['name'] in FLAGS: p['flags'].append('injury history: ' + FLAGS[r['name']])
            if r['name'] in OUT: p['status'] = 'out'; p['flags'].append('out: ' + OUT[r['name']])
            if r['name'] in COUNTRY: p['country'] = COUNTRY[r['name']]
            if r['name'] in ROOKIES: p['rookie_mod'] = True
            pls.append(p)
        tm = dict(name='%s %s' % (T['city'], T['nick']), city=T['city'], nick=T['nick'], color=T['color'], conf=T['conf'])
        if ab == 'ATL':
            pls, t = build_hawks(T)                        # the user's own team replaces the generated Atlanta roster
        else:
            t = BD.finish_team(ab, tm, pls, T['coach'], T['record'], T['pace'], None, None, extra_notes=['fictional 2025-26 league; record = final 2025-26 regular season'])
        league['teams'][ab] = t
        for p in pls: league['players'][p['id']] = p
    league['meta'] = dict(built='2026-05-15', season='2025-26', note='Fictional NBA (dissertation mod). Rosters = May-15-2026 state after all in-season trades. '
                          '51 players use published season lines; the rest are generated from archetype + talent. Ratings model-derived.')
    cal = os.path.join(ROOT, 'data/cal.json')
    if os.path.exists(cal):
        c = json.load(open(cal))
        for pid, v in c.get('players', {}).items():
            if pid in league['players']:
                league['players'][pid]['cal'] = dict(v)
                t = TRIM.get(league['players'][pid]['name'])
                if t and 'ug' in v: league['players'][pid]['cal']['ug'] = round(max(.1, v['ug'] * t), 3)
        for ab, v in c.get('pace', {}).items():
            if ab in league['teams']: league['teams'][ab]['pace_cal'] = v
    json.dump(league, open(os.path.join(ROOT, 'data/league.json'), 'w'), ensure_ascii=False, indent=1)
    print('teams', len(league['teams']), 'players', len(league['players']))

if __name__ == '__main__':
    main()
