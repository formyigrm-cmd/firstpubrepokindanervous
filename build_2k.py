#!/usr/bin/env python3
"""Build data/league.json from the 2K League Roster Database (data/raw2k/players.json, exported from the user's Google Sheet).

2K ratings are not GM Lab ratings, so each player is first translated into a per-game stat line (the format GM Lab derives every rating
from, see build_data.derive):
  * letter grades (INS, MID, 3PT, INT D, PER D, PLAY, REB, ATHL, IQ) set the SHAPE of the line: shot mix, shooting percentages, free-throw
    rate, passing, rebounding, steals, blocks.  Height and position scale rebounding/blocks/rim finishing.
  * OVR sets the VOLUME of the line (how much of the offense he carries) and the team's minute order; POT is not used for current ability.
  * every team's total scoring / rebounding / assists is then scaled so the league lands on realistic NBA totals; relative team strength
    is preserved.
Nothing in the sheet is invented: names, positions, heights, weights, ages, jersey numbers and teams are copied.  The only made-up values
are the stat lines (a translation) and the team pace / coach (the sheet has neither).
Run: python3 build_2k.py   then   python3 tools/calibrate_players.py
"""
import json, os, re, sys, hashlib, unicodedata
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import build_data as BD

TEAMS = {  # name: (abbr, city, nick, color, conf, division)
 'Atlanta Hawks': ('ATL', 'Atlanta', 'Hawks', '#E03A3E', 'East', 'Southeast'), 'Boston Celtics': ('BOS', 'Boston', 'Celtics', '#007A33', 'East', 'Atlantic'),
 'Brooklyn Nets': ('BKN', 'Brooklyn', 'Nets', '#9aa0a6', 'East', 'Atlantic'), 'Charlotte Hornets': ('CHA', 'Charlotte', 'Hornets', '#1D8CAB', 'East', 'Southeast'),
 'Chicago Bulls': ('CHI', 'Chicago', 'Bulls', '#CE1141', 'East', 'Central'), 'Cleveland Cavaliers': ('CLE', 'Cleveland', 'Cavaliers', '#860038', 'East', 'Central'),
 'Dallas Mavericks': ('DAL', 'Dallas', 'Mavericks', '#00538C', 'West', 'Southwest'), 'Denver Nuggets': ('DEN', 'Denver', 'Nuggets', '#FEC524', 'West', 'Northwest'),
 'Detroit Pistons': ('DET', 'Detroit', 'Pistons', '#C8102E', 'East', 'Central'), 'Golden State Warriors': ('GSW', 'Golden State', 'Warriors', '#FDB927', 'West', 'Pacific'),
 'Houston Rockets': ('HOU', 'Houston', 'Rockets', '#CE1141', 'West', 'Southwest'), 'Indiana Pacers': ('IND', 'Indiana', 'Pacers', '#FDBB30', 'East', 'Central'),
 'Los Angeles Clippers': ('LAC', 'Los Angeles', 'Clippers', '#C8102E', 'West', 'Pacific'), 'Los Angeles Lakers': ('LAL', 'Los Angeles', 'Lakers', '#FDB927', 'West', 'Pacific'),
 'Memphis Grizzlies': ('MEM', 'Memphis', 'Grizzlies', '#5D76A9', 'West', 'Southwest'), 'Miami Heat': ('MIA', 'Miami', 'Heat', '#98002E', 'East', 'Southeast'),
 'Milwaukee Bucks': ('MIL', 'Milwaukee', 'Bucks', '#00471B', 'East', 'Central'), 'Minnesota Timberwolves': ('MIN', 'Minnesota', 'Timberwolves', '#236192', 'West', 'Northwest'),
 'New Orleans Pelicans': ('NOP', 'New Orleans', 'Pelicans', '#85714D', 'West', 'Southwest'), 'New York Knicks': ('NYK', 'New York', 'Knicks', '#F58426', 'East', 'Atlantic'),
 'Oklahoma City Thunder': ('OKC', 'Oklahoma City', 'Thunder', '#007AC1', 'West', 'Northwest'), 'Orlando Magic': ('ORL', 'Orlando', 'Magic', '#0077C0', 'East', 'Southeast'),
 'Philadelphia 76ers': ('PHI', 'Philadelphia', '76ers', '#006BB6', 'East', 'Atlantic'), 'Phoenix Suns': ('PHX', 'Phoenix', 'Suns', '#E56020', 'West', 'Pacific'),
 'Portland Trail Blazers': ('POR', 'Portland', 'Trail Blazers', '#E03A3E', 'West', 'Northwest'), 'Sacramento Kings': ('SAC', 'Sacramento', 'Kings', '#5A2D81', 'West', 'Pacific'),
 'San Antonio Spurs': ('SAS', 'San Antonio', 'Spurs', '#8A8D8F', 'West', 'Southwest'), 'Toronto Raptors': ('TOR', 'Toronto', 'Raptors', '#CE1141', 'East', 'Atlantic'),
 'Utah Jazz': ('UTA', 'Utah', 'Jazz', '#4B9CD3', 'West', 'Northwest'), 'Washington Wizards': ('WAS', 'Washington', 'Wizards', '#002B5C', 'East', 'Southeast')}

G = {'A+': 98, 'A': 94, 'A-': 91, 'B+': 87, 'B': 83, 'B-': 79, 'C+': 75, 'C': 71, 'C-': 67, 'D+': 63, 'D': 59, 'D-': 55, 'F': 48}
def clamp(x, lo, hi): return max(lo, min(hi, x))
def f(x, n=1): return str(round(x, n))
def hn(name, k): return int(hashlib.md5((name + k).encode()).hexdigest()[:6], 16) / 0xffffff
def ht_in(s):
    m = re.match(r"(\d+)'(\d+)", s); return int(m.group(1)) * 12 + int(m.group(2))

ADJ_KEYS = ['three', 'mid', 'fin', 'pass', 'sec', 'perd', 'rimp', 'intd', 'help', 'stl', 'blk', 'iq', 'dec', 'aware', 'cons']
_calp = os.path.join(ROOT, 'data/cal.json')
CAL = json.load(open(_calp)).get('players', {}) if os.path.exists(_calp) else {}
_adj = os.path.join(ROOT, 'data/team_adj.json')
ADJ = json.load(open(_adj)) if os.path.exists(_adj) else {}
MIN_W = [34, 33, 32, 30, 28, 26, 22, 17, 11, 4, 2]               # minute weights by rank inside a team (scaled to 240)

def tov_of(pts, ast, mpg): return .13 * ast + .055 * pts + .4 * min(1, mpg / 30)

def translate(r):
    """one sheet row -> (stat line dict per 36 minutes)"""
    g = {k: G.get(r[k], 70) for k in ('INS', 'MID', '3PT', 'INT D', 'PER D', 'PLAY', 'REB', 'ATHL', 'IQ')}
    o = int(r['OVR']); h = ht_in(r['Height']); pos = r['Pos']; age = int(r['Age'])
    rim = {'PG': -.012, 'SG': -.008, 'SF': 0.0, 'PF': .018, 'C': .035}[pos] + .004 * clamp(h - 78, -6, 8)
    off = sorted([g['INS'], g['MID'], g['3PT']], reverse=True); offs = (off[0] * .6 + off[1] * .4)           # scoring skill
    pts36 = 7.0 + (o - 67) * .78                                                                              # volume from overall
    pts36 *= .78 + .42 * clamp((offs + .25 * g['PLAY'] - 70 - 20) / 28.0, 0, 1)                               # a non-scorer carries less volume
    r3 = clamp(.62 * (g['3PT'] - 55) / 43.0, 0.0, .68) * (1.0 - .35 * clamp((g['INS'] - g['3PT']) / 30.0, 0, 1))
    if pos == 'C' and g['3PT'] < 75: r3 *= .35
    p3 = clamp(.265 + .135 * (g['3PT'] - 55) / 43.0 + .0010 * (o - 80) + .01 * (g['IQ'] - 83) / 15.0, .20, .405) - .025
    sk2 = .55 * g['INS'] + .25 * g['MID'] + .20 * g['ATHL']
    p2 = clamp(.455 + .14 * (sk2 - 60) / 38.0 + .0016 * (o - 80) + rim, .42, .62) - .030
    ft = clamp(.56 + .32 * ((g['MID'] + g['3PT']) / 2.0 - 55) / 43.0 + (.015 if pos in ('PG', 'SG') else 0), .52, .93)
    ftr = clamp(.14 + .21 * (g['INS'] - 60) / 38.0 + .06 * (g['ATHL'] - 70) / 28.0 + (.04 if pos == 'C' else 0), .12, .46) * .93
    ppa = (1 - r3) * 2 * p2 + r3 * 3 * p3 + ftr * ft                                                          # points per FGA
    ppa = min(ppa, 1.33)                                                                                      # the engine cannot reproduce better efficiency than this, so it is capped in the translation
    fga36 = clamp(pts36 / ppa, 4.0, 24.0); pts36 = fga36 * ppa
    ast36 = .66 * (1.1 + 9.8 * clamp((g['PLAY'] - 60) / 38.0, 0, 1) ** 1.35) * (.78 + .5 * (o - 67) / 32.0) * (1.0 + .04 * (g['IQ'] - 83) / 15.0)
    if pos in ('PF', 'C'): ast36 *= .85
    trb36 = (3.0 + 9.6 * clamp((g['REB'] - 55) / 43.0, 0, 1) ** 1.2) * (1 + .028 * clamp(h - 78, -7, 8)) * (.55 + .45 * (1.0 if pos in ('PF', 'C') else .85))
    stl36 = .45 + 1.55 * clamp((g['PER D'] - 55) / 43.0, 0, 1) ** 1.5 + .35 * clamp((g['ATHL'] - 70) / 28.0, 0, 1) + .12 * (g['IQ'] - 83) / 15.0
    blk36 = .12 + 3.1 * clamp((g['INT D'] - 55) / 43.0, 0, 1) ** 1.9 * clamp((h - 72) / 12.0, .3, 1.25) + .15 * clamp((g['ATHL'] - 75) / 23.0, 0, 1)
    return dict(pts36=pts36, fga36=fga36, r3=r3, p3=p3, p2=p2, ft=ft, ftr=ftr, ast36=ast36, trb36=trb36, stl36=stl36, blk36=blk36, ovr=o)

def build():
    rows = json.load(open(os.path.join(ROOT, 'data', 'raw2k', 'players.json'), encoding='utf-8'))
    by = {}
    for r in rows: by.setdefault(r['Team'], []).append(r)
    assert set(by) == set(TEAMS), set(by) ^ set(TEAMS)
    lines = {}
    for tn, rs in by.items():
        rs.sort(key=lambda r: (-int(r['OVR']), -int(G.get(r['POT'], 70)), r['Player Name']))
        w = (MIN_W + [0] * 20)[:len(rs)]; k = 240.0 / sum(w)
        for i, r in enumerate(rs):
            tr = translate(r); mpg = w[i] * k if w[i] else 0.0
            if mpg < 4: mpg = 0.0 if i >= 10 else 4.0
            mpg = min(mpg, 35.0)
            mp_ = max(mpg, 24.0); kk = mp_ / 36.0
            fga = tr['fga36'] * kk; tpa = tr['r3'] * fga; tpm = tpa * tr['p3']; fgm = (fga - tpa) * tr['p2'] + tpm
            fta = tr['ftr'] * fga; ftm = fta * tr['ft']; pts = 2 * (fgm - tpm) + 3 * tpm + ftm
            ast = tr['ast36'] * kk; reb = tr['trb36'] * kk
            lines[(tn, r['Player Name'], r['Jersey #'])] = dict(mpg=mpg, mp=mp_, v=[pts, reb, ast, tr['stl36'] * kk, tr['blk36'] * kk, 0.0, fgm, fga, tpm, tpa, ftm, fta], r=r)
    # league-level scaling so totals are NBA-like (team strength differences stay)
    tot = {i: 0.0 for i in (0, 1, 2, 3, 4)}
    for d in lines.values():
        for i in tot: tot[i] += d['v'][i] * d['mpg'] / d['mp']
    nt = len(by); tgt = {0: 114.0, 1: 44.0, 2: 26.5, 3: 7.6, 4: 5.0}
    sc = {i: tgt[i] * nt / tot[i] for i in tot}
    print('scale pts/reb/ast/stl/blk', {i: round(s, 3) for i, s in sc.items()})
    for d in lines.values():
        d['v'][0] *= sc[0]
        for j in (6, 7, 8, 9, 10, 11): d['v'][j] *= sc[0]
        d['v'][1] *= sc[1]; d['v'][2] *= sc[2]; d['v'][3] *= sc[3]; d['v'][4] *= sc[4]
        d['v'][5] = tov_of(d['v'][0], d['v'][2], d['mpg'])
    # expected record: minute-weighted roster strength from the sheet's own OVR, spread like a real NBA season (SD about 11 wins)
    strength = {}
    for tn, rs in by.items():
        ov = sorted((int(r['OVR']) for r in rs), reverse=True)[:11]; w = (MIN_W + [0] * 20)[:len(ov)]
        strength[tn] = sum(a * b for a, b in zip(ov, w)) / sum(w)
    mu = sum(strength.values()) / len(strength); sd = (sum((x - mu) ** 2 for x in strength.values()) / len(strength)) ** .5
    wins = {tn: int(round(clamp(41 + 11.0 * (x - mu) / sd, 17, 66))) for tn, x in strength.items()}
    league = {'teams': {}, 'players': {}, 'meta': {}, 'divs': {}}
    for tn, rs in by.items():
        ab, city, nick, color, conf, div = TEAMS[tn]; league['divs'].setdefault(div, []).append(ab)
        pls = []
        for i, r in enumerate(rs):
            d = lines[(tn, r['Player Name'], r['Jersey #'])]; v = d['v']; gp = int(clamp(60 + 22 * hn(r['Player Name'], 'g'), 50, 82)) if d['mpg'] >= 15 else int(40 + 30 * hn(r['Player Name'], 'g'))
            ht = ht_in(r['Height']); wt = re.sub(r'\D', '', r['Weight'])
            mp = d['mp']; vv = v
            row = [r['Player Name'], r['Jersey #'].lstrip('#'), r['Pos'], '%d-%d' % (ht // 12, ht % 12), wt, r['Age'], '', '70', f(mp), f(vv[0]), f(vv[1]), f(vv[2]), f(vv[3], 2), f(vv[4], 2), f(vv[5]),
                   f(vv[6], 2), f(vv[7], 2), f(vv[8], 2), f(vv[9], 2), f(vv[10], 2), f(vv[11], 2)]
            p = BD.derive(r['Player Name'], ab, row)
            ratio = d['mpg'] / mp
            p['line'] = {kk: vv_ * ratio for kk, vv_ in p['line'].items()}; p['mpg'] = round(d['mpg'], 1); p['g'] = gp
            dlt = ADJ.get(ab, 0.0)
            if dlt:
                for k in ADJ_KEYS: p['ratings'][k] = int(round(clamp(p['ratings'][k] + dlt, 25, 99)))
            p['ovr_line'] = p['ovr']; o = int(r['OVR']); p['ovr'] = int(round(clamp(99 - (99 - o) * 1.5, 40, 99))); p['ovr_2k'] = o
            p['stats_src'] = 'translated from 2K ratings (see build_2k.py)'
            p['flags'] = ['translated from 2K ratings; stat line is a translation, not a real season']
            p['sec_pos'] = r['Sec Pos'] if r['Sec Pos'] != 'NA' else ''
            p['archetype'] = r['Archetype'] if r['Archetype'] != 'N/A' else ''
            p['badges'] = r['Badges']
            p['pot_grade'] = r['POT']
            pls.append(p)
        tm = dict(name='%s %s' % (city, nick), city=city, nick=nick, color=color, conf=conf)
        t = BD.finish_team(ab, tm, pls, 'Head Coach (not in source sheet)', '%d-%d' % (wins[tn], 82 - wins[tn]), 99.0, None, None, extra_notes=['Roster from the user\'s 2K League Roster Database; stat lines are a translation of 2K ratings.'])
        league['teams'][ab] = t
        for p in pls: league['players'][p['id']] = p
    league['meta'] = dict(built='2026-11-28', season='2026-27', note='2K League mod. Rosters = the user\'s Google Sheet (316 players). Stat lines are translated from 2K ratings; GM Lab ratings are derived from them.')
    cal = os.path.join(ROOT, 'data/cal.json')
    if os.path.exists(cal):
        c = json.load(open(cal))
        for pid, v in c.get('players', {}).items():
            if pid in league['players']: league['players'][pid]['cal'] = dict(v)
        for ab, v in c.get('pace', {}).items():
            if ab in league['teams']: league['teams'][ab]['pace_cal'] = v
    json.dump(league, open(os.path.join(ROOT, 'data/league.json'), 'w'), ensure_ascii=False, indent=1)
    print('teams', len(league['teams']), 'players', len(league['players']))

if __name__ == '__main__':
    build()
