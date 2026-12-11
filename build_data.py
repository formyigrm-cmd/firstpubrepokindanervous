#!/usr/bin/env python3
"""Build league database (SQLite + JSON) from fetched Basketball-Reference 2026-27 pages
(data/rawtxt/*.txt) plus the user's fictional Atlanta Hawks (data/hawks.py).

Ratings are DERIVED from per-game stats via shrinkage toward positional priors (stats are a small
~10-game sample). Rating <-> rate mappings are linear (lerp) and shared with the engine (sim/model.py),
so editing a rating in the roster editor changes simulated behaviour.
"""
import json, os, sqlite3, math, hashlib, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from data.hawks import HAWKS_TEAM, HAWKS_PLAYERS, HAWKS_RATING_OVERRIDES
from data.overrides import PRIOR_OVERRIDES, TEAM_META

POS = ['PG', 'SG', 'SF', 'PF', 'C']
# priors: fga36, r3, ftr, p3, p2, ast36, tov36, stl36, blk36, orb36, drb36, ft%, rimshare
PRI = {
 'PG': dict(fga=13.0, r3=.42, ftr=.24, p3=.355, p2=.49, ast=6.0, tov=2.6, stl=1.3, blk=.3, orb=.6, drb=3.8, ft=.80, rim=.36),
 'SG': dict(fga=13.0, r3=.45, ftr=.22, p3=.36, p2=.50, ast=3.4, tov=2.0, stl=1.2, blk=.3, orb=.8, drb=4.0, ft=.80, rim=.38),
 'SF': dict(fga=12.0, r3=.40, ftr=.22, p3=.355, p2=.52, ast=2.7, tov=1.7, stl=1.2, blk=.5, orb=1.1, drb=5.0, ft=.78, rim=.46),
 'PF': dict(fga=12.0, r3=.33, ftr=.24, p3=.35, p2=.55, ast=2.7, tov=1.8, stl=1.0, blk=.8, orb=1.8, drb=7.0, ft=.75, rim=.55),
 'C':  dict(fga=11.5, r3=.12, ftr=.30, p3=.33, p2=.60, ast=2.3, tov=2.0, stl=.8, blk=1.6, orb=3.0, drb=9.0, ft=.68, rim=.68),
}
ORB_SHARE = {'PG': .12, 'SG': .13, 'SF': .20, 'PF': .27, 'C': .31}

def clamp(x, lo=25, hi=99): return max(lo, min(hi, x))
def inv(v, lo, hi): return clamp(40 + 59.0 * (v - lo) / (hi - lo))   # value -> rating (shared mapping)
def num(s):
    s = s.strip()
    if s in ('', '?'): return None
    try: return float(s)
    except ValueError: return None
def ht_in(s):
    try:
        f, i = s.split('-'); return int(f) * 12 + int(i)
    except Exception: return None
def slug(name, team): return (team + '_' + ''.join(c for c in name.lower() if c.isalnum()))[:40]
def noise(name, k):  # deterministic per-player noise in [-1,1]
    h = hashlib.md5((name + k).encode()).digest()[0]
    return (h / 127.5) - 1

def parse_team(path):
    lines = [l.strip() for l in open(path, encoding='utf-8') if l.strip()]
    h = lines[0].split('|')
    meta = dict(abbr=h[0], coach=h[1], record=h[2], pace=num(h[3]), ortg=num(h[4]), drtg=num(h[5]))
    rows = []
    for l in lines[1:]:
        f = l.split('|')
        if len(f) != 21: raise ValueError(f'{path}: bad row {l}')
        rows.append(f)
    return meta, rows

def derive(name, team, f, tw_stats=None):
    """f: 21 fields. returns player dict."""
    (nm, nu, pos, ht, wt, age, status, G, MP, PTS, TRB, AST, STL, BLK, TOV, FG, FGA, T3, T3A, FT, FTA) = f
    pos = pos.strip() if pos.strip() in POS else 'SF'
    st = dict(G=num(G), MP=num(MP), PTS=num(PTS), TRB=num(TRB), AST=num(AST), STL=num(STL), BLK=num(BLK),
              TOV=num(TOV), FG=num(FG), FGA=num(FGA), T3=num(T3), T3A=num(T3A), FT=num(FT), FTA=num(FTA))
    flags = []
    est = False; zero = False
    ovr = PRIOR_OVERRIDES.get(nm)
    if ovr and (st['G'] or 0) <= 3:
        g_disp = st['G']; st.update(ovr); st['G'] = 25.0; est = True
        flags.append('stats = estimate from prior seasons (only %s games played in 2026-27; not verified)' % (int(num(G) or 0)))
    elif tw_stats: st.update(tw_stats)
    miss = [k for k, v in st.items() if v is None]
    pr = PRI[pos]
    height = ht_in(ht) or {'PG': 74, 'SG': 77, 'SF': 79, 'PF': 82, 'C': 84}[pos]
    weight = int(num(wt) or 210)
    G_ = st['G'] or 0; MP_ = st['MP'] or 0
    mins = G_ * MP_
    if MP_ <= 0 or miss:
        # unusable stat line -> pure prior (flag it)
        flags.append('no usable 2026-27 stat line: ratings from positional prior'); zero = True
        st = dict(G=0, MP=max(MP_, 4), PTS=5, TRB=2, AST=1, STL=.4, BLK=.2, TOV=.8, FG=2, FGA=4.5, T3=.5, T3A=1.5, FT=.8, FTA=1.0)
        mins = 0; MP_ = st['MP']; G_ = 0
    elif G_ < 6 and not est:
        flags.append('small sample: %d games' % G_)
    def r36(v): return v / MP_ * 36
    def shr(own, prior, K):
        w = mins / (mins + K); return own * w + prior * (1 - w)
    fga36 = shr(r36(st['FGA']), pr['fga'], 45)
    fga_tot = G_ * st['FGA']
    r3_own = (st['T3A'] / st['FGA']) if st['FGA'] > 0 else pr['r3']
    w = fga_tot / (fga_tot + 60.0)
    r3 = r3_own * w + pr['r3'] * (1 - w)
    ftr_own = (st['FTA'] / st['FGA']) if st['FGA'] > 0 else pr['ftr']
    ftr = ftr_own * w + pr['ftr'] * (1 - w)
    a3 = G_ * st['T3A']; m3 = G_ * st['T3']
    p3 = (m3 + 90 * pr['p3']) / (a3 + 90)
    a2 = G_ * (st['FGA'] - st['T3A']); m2 = G_ * (st['FG'] - st['T3'])
    p2 = (m2 + 110 * pr['p2']) / (a2 + 110)
    aft = G_ * st['FTA']; mft = G_ * st['FT']
    pft = (mft + 35 * pr['ft']) / (aft + 35)
    ast36 = shr(r36(st['AST']), pr['ast'], 300)
    tov36 = shr(r36(st['TOV']), pr['tov'], 300)
    stl36 = shr(r36(st['STL']), pr['stl'], 400)
    blk36 = shr(r36(st['BLK']), pr['blk'], 400)
    trb36 = r36(st['TRB']); share = ORB_SHARE[pos]
    orb36 = shr(trb36 * share, pr['orb'], 250)
    drb36 = shr(trb36 * (1 - share), pr['drb'], 250)
    rim = clamp(pr['rim'] + (height - {'PG': 74, 'SG': 77, 'SF': 79, 'PF': 82, 'C': 84}[pos]) * .012 + (.04 if blk36 > 1.8 else 0), .2, .85)
    pm = p2 - rim * .24
    pr_ = pm + .24
    R = {}
    R['three'] = inv(p3, .26, .43); R['mid'] = inv(pm, .33, .50); R['fin'] = inv(pr_, .52, .76); R['ft'] = inv(pft, .55, .92)
    R['pass'] = inv(ast36, .4, 11.0); R['sec'] = inv(tov36, 4.4, .8)
    R['stl'] = inv(stl36, .2, 2.4); R['blk'] = inv(blk36, 0.0, 5.0)
    R['orb'] = inv(orb36, .2, 4.2); R['drb'] = inv(drb36, 1.5, 11.5)
    gpos = {'PG': 10, 'SG': 6, 'SF': 0, 'PF': -6, 'C': -20}[pos]
    R['creat'] = clamp(35 + 2.3 * (fga36 - 9) + 1.6 * ast36 + (4 if pos in ('PG', 'SG') else 0))
    R['hand'] = clamp(40 + 2.2 * ast36 + gpos + .4 * (R['creat'] - 50))
    R['playm'] = clamp(.7 * R['pass'] + .3 * 55)
    R['pnr'] = clamp(.6 * R['creat'] + .4 * R['pass'] - (8 if pos in ('PF', 'C') else 0))
    R['spd'] = clamp(80 - (height - 72) * 1.0 - (weight - 190) * .10 + 3 * (stl36 - 1))
    R['acc'] = clamp(R['spd'] + 2 + noise(nm, 'acc') * 3)
    R['str'] = clamp(38 + (weight - 180) * .45)
    R['vert'] = clamp(58 + 4.5 * blk36 + 3 * (stl36 - 1) + (6 if age and num(age) and num(age) < 26 else 0) - (6 if age and num(age) and num(age) > 33 else 0) + noise(nm, 'v') * 6)
    R['ath'] = clamp((R['spd'] + R['vert'] + R['str']) / 3)
    ag = num(age) or 26
    R['stam'] = clamp(58 + (MP_ - 24) * 1.1 - max(0, ag - 33) * 1.2)
    R['dur'] = clamp(72 - max(0, ag - 31) * 1.5 + noise(nm, 'd') * 8)
    R['perd'] = clamp(48 + 15 * (stl36 - 1.0) + {'PG': 3, 'SG': 3, 'SF': 4, 'PF': 0, 'C': -12}[pos])
    R['rimp'] = clamp(38 + 11 * blk36 + 1.5 * (height - 76))
    R['intd'] = clamp(.7 * R['rimp'] + .3 * R['str'])
    R['help'] = clamp(50 + 6 * (stl36 + blk36 - 1.5) + noise(nm, 'h') * 4)
    R['nav'] = clamp(45 + (R['spd'] - 60) * .5 + noise(nm, 'n') * 6)
    R['swt'] = clamp(40 + (R['spd'] - 55) * .5 + (height - 70) * .8 - max(0, height - 83) * 4 + {'PG': 0, 'SG': 2, 'SF': 8, 'PF': 4, 'C': -12}[pos])
    R['aware'] = clamp(50 + 3 * (stl36 + blk36 - 1.5) + noise(nm, 'a') * 6)
    R['fould'] = clamp(62 - 6 * (stl36 - 1.0) - 4 * (blk36 - 1.0) + (ag - 25) * .4 + noise(nm, 'f') * 6, 30, 92)
    R['cont'] = clamp(.4 * R['perd'] + .3 * R['rimp'] + .3 * R['ath'])
    gs36 = r36(st['PTS']) + .4 * r36(st['FG']) - .7 * r36(st['FGA']) - .4 * r36(st['FTA'] - st['FT']) + .7 * orb36 + .3 * drb36 + stl36 + .7 * ast36 + .7 * blk36 - tov36
    ovr = clamp(round(54 + 2.0 * (gs36 - 11)), 40, 99)
    if zero: ovr = 40
    R['iq'] = clamp(50 + .35 * (ovr - 55) + 2 * (ast36 - 3) / 2 + noise(nm, 'iq') * 5)
    R['dec'] = clamp(R['sec'] * .5 + R['iq'] * .5)
    R['clutch'] = clamp(50 + .35 * (ovr - 55) + noise(nm, 'c') * 10)
    R['cons'] = clamp(60 + noise(nm, 'cs') * 12)
    R['disc'] = clamp(.5 * R['fould'] + .5 * R['sec'])
    R['conf'] = clamp(55 + .3 * (ovr - 55) + noise(nm, 'cf') * 8)
    R['post'] = clamp(30 + .3 * (R['str'] - 50) + {'PG': -10, 'SG': -5, 'SF': 2, 'PF': 10, 'C': 14}[pos] + .5 * (R['creat'] - 50) + (R['fin'] - 55) * .3)
    R['catch'] = clamp(R['three'] + 2); R['pull'] = clamp(.5 * R['mid'] + .3 * R['creat'] + .2 * R['three'])
    R['layup'] = clamp(R['fin'] - 2 + (R['hand'] - 50) * .05)
    R['dunk'] = clamp(.5 * R['vert'] + .3 * R['fin'] + .2 * R['str'] + max(0, height - 80) * .8 - 10)
    R['drive'] = clamp(.5 * R['creat'] + .5 * R['spd'])
    R['oaware'] = clamp(R['iq'] + noise(nm, 'oa') * 3)
    R = {k: int(round(v)) for k, v in R.items()}
    # tendencies (raw, editable)
    iso = clamp(R['creat'] - 25, 5, 90) / 90 * (1.3 if pos in ('PG', 'SG', 'SF') else .5)
    T = dict(fga36=round(fga36, 1), r3=round(r3, 3), rimsh=round(rim, 3), ftr=round(ftr, 3),
             iso=round(iso, 2), pnr=round(clamp(R['pnr'] - 20, 5, 90) / 90 * (1.2 if pos in ('PG', 'SG') else .6), 2),
             post=round(clamp(R['post'] - 25, 5, 90) / 90 * (1.0 if pos in ('PF', 'C') else .3), 2),
             spot=round(r3 * 1.5 + .2, 2), cut=round(.3 + (.5 if pos in ('SF', 'PF', 'C') else .2) * (1 - R['creat'] / 120), 2),
             trans=round(.5 + R['spd'] / 150 + (.2 if pos in ('SG', 'SF') else 0), 2), aggr=round(clamp(R['stl'] * .6 + R['fould'] * -.2 + 40, 20, 90) / 100, 2))
    role = []
    if R['creat'] >= 80: role.append('primary creator')
    elif R['creat'] >= 65 and R['pass'] >= 60: role.append('secondary creator')
    if R['three'] >= 75 and R['creat'] < 70: role.append('floor spacer')
    if R['rimp'] >= 80: role.append('rim protector')
    elif R['perd'] >= 72: role.append('perimeter defender')
    if R['orb'] + R['drb'] >= 150: role.append('glass cleaner')
    if R['fin'] >= 72 and R['creat'] < 62 and pos in ('C', 'PF'): role.append('roller/finisher')
    if not role: role.append('rotation piece')
    p = dict(id=slug(nm, team), name=nm, team=team, num=nu, pos=pos, ht=height, wt=weight, age=int(num(age) or 0),
             tw=(status.strip() == 'TW'), status=('two-way' if status.strip() == 'TW' else 'active'),
             mpg=round(st['MP'], 1), g=int(num(G) or 0) if est else int(G_), ovr=int(ovr), ratings=R, tend=T, role=', '.join(role[:2]),
             stats_src=('estimate (prior seasons)' if est else ('2026-27 YTD, %d G' % G_ if G_ else 'positional prior')),
             line=dict(pts=st['PTS'], reb=st['TRB'], ast=st['AST'], stl=st['STL'], blk=st['BLK'], tov=st['TOV'],
                       fg=st['FG'], fga=st['FGA'], tp=st['T3'], tpa=st['T3A'], ft=st['FT'], fta=st['FTA']),
             flags=flags, tmin=0.0)
    return p

def build_team(abbr, meta, rows, tmeta, hawks=False, record_games=None):
    players = []
    for f in rows:
        if hawks:
            players.append(f)  # already player dicts
        else:
            players.append(derive(f[0], abbr, f))
    return players

def finish_team(abbr, tm, players, coach, record, pace, ortg, drtg, extra_notes=None):
    # games played by team (from record)
    try:
        w, l = [int(x) for x in record.split('-')]; tg = w + l
    except Exception:
        tg = 12
    for p in players:
        if p['status'] == 'two-way' and p['mpg'] < 5: pass
        if tg and p['g'] and p['g'] < 0.5 * tg and p['mpg'] >= 15 and 'small sample' not in ' '.join(p['flags']):
            p['flags'].append('missed %d of %d team games' % (tg - p['g'], tg))
        elif tg and p['g'] and p['g'] < 0.6 * tg and p['mpg'] >= 12:
            p['flags'].append('missed %d of %d team games (availability uncertain)' % (tg - p['g'], tg))
    players = [p for p in players if True]
    order = sorted(players, key=lambda p: -p['mpg'])
    top = [p for p in order if p['status'] != 'out']
    # starters: top-5 by minutes, guarantee a guard and a big
    st = top[:5]
    if not any(p['pos'] in ('PG', 'SG') for p in st):
        g = next((p for p in top[5:] if p['pos'] in ('PG', 'SG')), None)
        if g: st[-1] = g
    # minutes targets: top 10 scaled to 240, cap 37
    pool = [p for p in order if p['mpg'] >= 4][:11]
    tot = sum(p['mpg'] for p in pool) or 1
    for p in order: p['tmin'] = 0.0
    scale = 240.0 / tot
    for p in pool: p['tmin'] = round(min(37.0, p['mpg'] * scale), 1)
    # redistribute capped excess
    for _ in range(3):
        ex = 240 - sum(p['tmin'] for p in pool)
        if abs(ex) < .5: break
        free = [p for p in pool if p['tmin'] < 36]
        s = sum(p['tmin'] for p in free) or 1
        for p in free: p['tmin'] = round(min(37.0, p['tmin'] * (1 + ex / s)), 1)
    rot = [p['id'] for p in sorted(pool, key=lambda p: -p['tmin'])]
    starters = [p['id'] for p in st]
    # identity
    core = sorted(pool, key=lambda p: -p['tmin'])[:8]
    avg = lambda k: sum(p['tend'][k] for p in core) / len(core)
    pace_s = 99.0 + 0.6 * ((pace or 99.0) - 99.0)
    st5 = [p for p in players if p['id'] in starters]
    swt_n = sum(1 for p in st5 if p['ratings']['swt'] >= 58)
    big = max(core, key=lambda p: p['ratings']['rimp'])
    drop = big['ratings']['rimp'] >= 72 and big['pos'] == 'C'
    guards = sum(1 for p in core if p['ratings']['pnr'] >= 62)
    creators = sum(1 for p in core if p['ratings']['creat'] >= 78)
    ident = dict(pace=round(pace_s, 1), three=round(avg('r3'), 3), pnr=round(.25 + .04 * guards, 2), iso=round(.06 + .035 * creators, 2),
                 post=round(.05 + .02 * sum(1 for p in core if p['ratings']['post'] >= 60), 2), dho=.07, trans=round(.9 + (pace_s - 99) * .03, 2),
                 scheme=('switch' if swt_n >= 3 else ('drop' if drop else 'hedge')), zone=.04, help=.5, dreb=1.0, oreb=1.0)
    notes = ['Player stats: Basketball-Reference 2026-27 YTD (' + str(tg) + ' team games), shrunk toward positional priors']
    if extra_notes: notes += extra_notes
    t = dict(abbr=abbr, name=tm['name'], city=tm['city'], nick=tm['nick'], color=tm['color'], conf=tm['conf'], coach=coach,
             record=record, ortg=ortg, drtg=drtg, identity=ident, starters=starters, rotation=rot, notes=notes,
             coach_cfg=coach_cfg(abbr, pace_s), players=[p['id'] for p in players])
    return t

def coach_cfg(abbr, pace):
    # rotation philosophy defaults; derived from pace. depth 9-11 players, starter minute cap, timeout propensity
    return dict(depth=10 if pace > 100 else 9, starter_cap=36 if pace < 100 else 34, timeout_eager=0.5, hack=False, clutch_pull=True)

def main():
    league = {'teams': {}, 'players': {}, 'meta': {}}
    for fn in sorted(os.listdir(os.path.join(ROOT, 'data/rawtxt'))):
        abbr = fn[:-4]
        meta, rows = parse_team(os.path.join(ROOT, 'data/rawtxt', fn))
        tm = TEAM_META[abbr]
        pls = [derive(f[0], abbr, f) for f in rows]
        coach = meta['coach'] if meta['coach'] != '?' else tm.get('coach', 'Head coach (unverified)')
        t = finish_team(abbr, tm, pls, coach, meta['record'], meta['pace'], meta['ortg'], meta['drtg'])
        league['teams'][abbr] = t
        for p in pls: league['players'][p['id']] = p
    # fictional Atlanta Hawks (user's Phoenix Suns roster file)
    tm = TEAM_META['ATL']
    pls = []
    for hp in HAWKS_PLAYERS:
        f = hp['row']
        p = derive(hp['name'], 'ATL', f)
        p['status'] = hp.get('status', p['status']); p['stats_src'] = 'ESTIMATE from scouting report (fictional player)'
        p['bio'] = hp.get('bio', '')
        p['flags'] = ['fictional player; stat line is an estimate built from the scouting report (Tolbert 28.3/11 and Williams 17/9 are your stated season numbers)']
        p['tw'] = hp.get('tw', False)
        for k, v in HAWKS_RATING_OVERRIDES.get(hp['name'], {}).items():
            k = k.rstrip('_')
            if k in p['ratings']: p['ratings'][k] = v
            elif k in p['tend']: p['tend'][k] = v
        pls.append(p)
    ht = HAWKS_TEAM
    t = finish_team('ATL', tm, pls, ht['coach'], ht['record'], ht['pace'], None, None, extra_notes=ht['notes'])
    t['starters'] = ht['starters_names']; t['rotation'] = ht['rotation_names']
    name2id = {p['name']: p['id'] for p in pls}
    t['starters'] = [name2id[n] for n in ht['starters_names']]
    t['rotation'] = [name2id[n] for n in ht['rotation_names']]
    t['identity'].update(ht['identity']); t['coach_cfg'].update(ht['coach_cfg'])
    for p in pls:
        p['tmin'] = ht['tmin'].get(p['name'], 0.0)
    league['teams']['ATL'] = t
    for p in pls: league['players'][p['id']] = p
    league['meta'] = dict(built='2026-11-13', season='2026-27', note='29 real teams = Basketball-Reference 2026-27 pages (YTD ~10-13 games). ATL = fictional Hawks (user roster file). '
                          'Ratings are model-derived, not official. Low-sample stars use labelled estimates.')
    try:   # keep the engine calibration (tools/calibrate_players.py) across rebuilds
        cal = json.load(open(os.path.join(ROOT, 'data/cal.json')))
        for pid, c in cal.get('players', {}).items():
            if pid in league['players']: league['players'][pid]['cal'] = c
        for ab, v in cal.get('pace', {}).items():
            if ab in league['teams']: league['teams'][ab]['pace_cal'] = v
    except Exception: pass
    json.dump(league, open(os.path.join(ROOT, 'data/league.json'), 'w'), ensure_ascii=False, indent=1)
    # SQLite
    dbp = os.path.join(ROOT, 'data/league.db')
    if os.path.exists(dbp): os.remove(dbp)
    con = sqlite3.connect(dbp)
    con.execute('create table teams(abbr text primary key, json text)')
    con.execute('create table players(id text primary key, team text, json text)')
    con.execute('create table injuries(pid text primary key, injury text, games_out int, note text)')
    con.execute('create table meta(k text primary key, v text)')
    for a, t in league['teams'].items(): con.execute('insert into teams values(?,?)', (a, json.dumps(t, ensure_ascii=False)))
    for i, p in league['players'].items(): con.execute('insert into players values(?,?,?)', (i, p['team'], json.dumps(p, ensure_ascii=False)))
    con.execute('insert into meta values(?,?)', ('meta', json.dumps(league['meta'])))
    con.commit(); con.close()
    print('teams', len(league['teams']), 'players', len(league['players']))

if __name__ == '__main__':
    main()
