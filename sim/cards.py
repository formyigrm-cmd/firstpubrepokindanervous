"""Vault: collectible play cards built from the simulated play-by-play.

Mechanics follow Real's public docs (play cards with category / traits / rarity / rating / serial, packs,
prestige = three same plays, player-card levels from owned rating, earnings from player performance).
Real does not publish its rating formula, pack odds or full trait list, so those parts are this game's own
design; every term lives in TRAITS / PACKS / TIERS below so it is easy to rename or retune.

Nothing here touches the sim RNG: shot distance and samples use deterministic side generators.
"""
import json, math, os, random, zlib

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'saves')
RAR = ['common', 'uncommon', 'rare', 'epic', 'legendary']
SUPPLY = [9999, 2500, 600, 150, 25]
DRAW_W = [6.0, 3.0, 1.8, .9, .45]
CATS = ['layup', 'dunk', 'midrange', 'three', 'free throw']
CAT_LABEL = dict(zip(CATS, ['Layup', 'Dunk', 'Midrange', 'Three', 'Free Throws']))
# trait -> rarity tier (0..4). 'confirmed' = wording seen in Real's own docs/app; the rest are this game's.
TRAITS = {
    'game-winning': (4, 'confirmed'), 'buzzer-beater': (2, 'invented'), 'dagger': (3, 'user'), 'bomb': (3, 'user'),
    'snipe': (2, 'confirmed'), 'game-tying': (2, 'confirmed'), 'lead-taking': (1, 'confirmed'), 'off-steal': (1, 'confirmed'),
    'fadeaway': (1, 'confirmed'), 'and-one': (1, 'invented'), 'putback': (1, 'invented'),
}
ORDER = ['game-winning', 'buzzer-beater', 'dagger', 'lead-taking', 'game-tying', 'off-steal', 'and-one', 'putback', 'fadeaway', 'snipe']
PACKS = {  # kind: (label, chips, plays, performances, blurb)
    'starter': ('Starter', 100, 3, 0, '3 plays from recent games'),
    'general': ('General', 200, 5, 1, '5 plays + 1 performance'),
    'yesterday': ('Yesterday', 200, 4, 1, "4 plays + 1 performance from the latest game day"),
    'player': ('Player', 200, 3, 0, '3 plays from one player'),
    'team': ('Team', 300, 3, 1, '3 plays + 1 performance from one team'),
    'game': ('Game', 800, 5, 2, '5 plays + 2 performances from one game'),
}
TIERS = [('General', 0, 1), ('Common', 10, 2), ('Uncommon', 30, 3), ('Rare', 80, 4), ('Epic', 180, 10), ('Legendary', 380, 25)]
START_CHIPS = 1000
POOL_MAX = 9000


def _rng(*k): return random.Random(zlib.crc32('|'.join(map(str, k)).encode()))
def _phi(z): return .5 * (1 + math.erf(z / math.sqrt(2)))


def wp(margin, left):
    """Rough win probability for the team ahead by `margin` with `left` seconds to play."""
    return _phi(margin / (1.73 * math.sqrt(left / 60.0 + .3)))


def distance(zone, style, rng):
    if zone == 'three':
        if style == 'heave': return rng.randint(33, 62)
        if rng.random() < .17: return 22
        return min(40, max(23, int(round(23.75 - math.log(1 - rng.random()) * 1.55))))
    if zone == 'rim':
        return rng.randint(0, 3) if style == 'dunk' else rng.randint(1, 5)
    if style == 'floater': return rng.randint(5, 11)
    return rng.randint(12, 19) if style in ('fade', 'post') else rng.randint(9, 19)


def category(zone, style):
    return 'three' if zone == 'three' else ('dunk' if style == 'dunk' else ('layup' if zone == 'rim' else 'midrange'))


def wording(dist, traits, cat, ft=None):
    t = [x for x in ORDER if x in traits]
    if ft:
        s = ' '.join(t + ['%d/%d free throws' % ft]); return s[0].upper() + s[1:]
    if 'game-winning' in t and 'lead-taking' in t: t.remove('lead-taking')
    word = {'three': 'bomb' if 'bomb' in traits else 'three', 'midrange': 'two', 'layup': 'layup', 'dunk': 'dunk', 'free throw': 'free throw'}[cat]
    s = ' '.join(t + [word]) if t else word
    return "%d' %s" % (dist, s[0].upper() + s[1:])


def rarity(traits, left=1440):
    """Rarest trait sets the tier. Lead changes and ties are common early, so they count for less in the first half and more in the last five minutes."""
    if not traits: return 0
    tt = []
    for t in traits:
        v = TRAITS[t][0]
        if t in ('lead-taking', 'game-tying'): v = max(0, v + (1 if left <= 300 else (-1 if left > 1800 else 0)))
        tt.append(v)
    top = max(tt)
    return min(4, top + (1 if len(traits) >= 3 or (len(traits) == 2 and top >= 2) else 0))


def gmsc(st):
    return (st['pts'] + .4 * st['fgm'] - .7 * st['fga'] - .4 * (st['fta'] - st['ftm']) + .7 * st['orb'] + .3 * st['drb']
            + st['stl'] + .7 * st['ast'] + .7 * st['blk'] - .4 * st['pf'] - st['tov'])


def new_pool(): return dict(pool=[], earn=0.0)


# ---------------------------------------------------------------- extraction (runs once per finished game)
_SKIP = ('sub', 'play', 'timeout', 'shot')


def ft_start(ev, k):
    """True if ev[k] (a free throw) opens a trip rather than continuing one by the same player."""
    pl = (ev[k].get('players') or [None])[0]
    for j in range(k - 1, max(-1, k - 8), -1):
        if ev[j]['kind'] in _SKIP: continue
        return not (ev[j]['kind'] == 'ft' and (ev[j].get('players') or [None])[0] == pl)
    return True


def ft_trip(ev, k):
    pl = (ev[k].get('players') or [None])[0]; out = [ev[k]]
    for j in range(k + 1, min(len(ev), k + 10)):
        if ev[j]['kind'] in _SKIP: continue
        if ev[j]['kind'] == 'ft' and (ev[j].get('players') or [None])[0] == pl: out.append(ev[j]); continue
        break
    return out


def analyze(S, g, h, a, day, po=False, final=True, gid=None):
    """Tag every scoring play of a (finished or in-progress) game: distance, traits, rating, rarity."""
    ev = list(g.events); nm = {}
    for tm in g.sides.values():
        for p in tm.roster: nm[p.id] = (p.name, tm.abbr)
    hs, as_ = g.score['H'], g.score['A']; winner = ('H' if hs > as_ else 'A') if final else None
    ab = {s: tm.abbr for s, tm in g.sides.items()}; side_of = {v: k for k, v in ab.items()}
    gid = gid or '%s%d|%s|%s' % ('p' if po else 'r', day, h, a)
    # margin from the winner's view after each scoring event, for dagger tests
    after = []
    for e in ev:
        if e['kind'] in ('make', 'ft') and e.get('pts'): after.append((e['i'], e['score'][0] - e['score'][1]))
    def left(e): return e['sec'] + (4 - e['q']) * 720 if e['q'] <= 4 else e['sec']
    plays = []
    def tail_min(i, sd):
        m = [(d if sd == 'H' else -d) for j, d in after if j >= i]
        return min(m) if m else 99
    def last_lead_change(sd):
        for j, d in reversed(after):
            if (d if sd == 'H' else -d) <= 0: return j
        return -1
    llc = last_lead_change(winner) if winner else 10 ** 9
    for k, e in enumerate(ev):
        if e['kind'] not in ('make', 'ft') or not e.get('players'): continue
        trip = None
        if e['kind'] == 'ft':
            if not ft_start(ev, k): continue
            trip = ft_trip(ev, k); first = e; e = trip[-1]
            pts = sum(t.get('pts', 0) for t in trip)
            if pts <= 0: continue
        elif not e.get('pts'): continue
        sd = side_of.get(e['team'])
        if sd is None: continue
        if trip is None: pts = e['pts']; first = e
        msc, osc = (e['score'][0], e['score'][1]) if sd == 'H' else (e['score'][1], e['score'][0])
        bef = msc - pts - osc; aft = msc - osc; L = left(e)
        r = _rng(S.seed, gid, first['i'])
        if trip is not None:
            if not (bef <= 0 or aft == 0): continue            # free throw trips only count when they swing the game
            zone, style, cat, dist = 'ft', 'ft', 'free throw', 15
        else:
            zone, style = e.get('zone', 'mid'), e.get('style', 'pullup'); cat = category(zone, style); dist = distance(zone, style, r)
        tr = []
        if bef <= 0 < aft: tr.append('lead-taking')
        if aft == 0 and bef < 0: tr.append('game-tying')
        if sd == winner and bef <= 0 < aft and e['i'] > llc and L <= 90 and e['q'] >= 4: tr.append('game-winning')
        if (e['q'] >= 4 and L <= 180 and sd == winner and 4 <= aft <= 14 and bef <= 9 and tail_min(e['i'], sd) >= 3 and cat != 'free throw'
                and 'game-winning' not in tr): tr.append('dagger')
        if cat == 'three':
            if dist >= 30: tr.append('bomb')
            elif dist >= 28: tr.append('snipe')
        if e.get('and1'): tr.append('and-one')
        if style == 'putback': tr.append('putback')
        if style == 'fade': tr.append('fadeaway')
        if cat != 'free throw' and e['sec'] <= .9: tr.append('buzzer-beater')
        # off-steal: the previous live event is a steal by the other team
        for b in range(k - 1, max(-1, k - 7), -1):
            pe = ev[b]
            if pe['kind'] in ('make', 'ft', 'miss', 'reb', 'foul', 'block'): break
            if pe['kind'] == 'turnover':
                if pe.get('how') == 'steal' and pe['team'] != e['team'] and abs(pe['sec'] - e['sec']) <= 14 and pe['q'] == e['q'] and cat != 'free throw': tr.append('off-steal')
                break
        swing = wp(aft, L) - wp(bef, L)
        rating = max(1, int(round(swing * 100 / 4.5)))
        if L <= 480 and abs(bef) >= 22 and not tr: rating = -1                  # garbage time
        if rating > 0: rating = min(10, rating + (1 if 'game-winning' in tr else 0))
        pid = e['players'][0]; opp = h if ab[sd] == a else a
        plays.append(dict(id='%s#%d' % (gid, first['i']), k='play', pid=pid, n=nm[pid][0], t=nm[pid][1], o=opp, d=day, po=int(po), q=e['q'], c=e['clock'],
                          cat=cat, dist=dist, tr=tr, w=wording(dist, tr, cat, (sum(1 for t in trip if t.get('pts')), len(trip)) if trip else None), rt=rating, ra=rarity(tr, L), pts=pts, sc=[msc, osc], bef=bef, g=gid,
                          home=int(sd == 'H'), z=zone, x=_spot(cat, dist, r)))
    return dict(plays=plays, nm=nm, side_of=side_of, gid=gid, ab=ab, ev=ev)


ROWS_KEEP_DAYS = 6
_SUF = {'jr.', 'jr', 'sr.', 'sr', 'ii', 'iii', 'iv', 'v'}


def _last(n):
    w = n.split()
    return w[-2] if len(w) > 1 and w[-1].lower() in _SUF else w[-1]


def pbp_rows(S, A, final):
    """The feed: made shots, missed shots, blocks, steals, turnovers, fouls and free-throw trips, in plain words."""
    ev, nm, gid = A['ev'], A['nm'], A['gid']; byi = {p['id'].rsplit('#', 1)[1]: p for p in A['plays']}; rows = []
    lastshot = {}; mono = {}
    def shot_info(e, pid_shooter, tag):
        sh = lastshot.get(e.get('poss')); zone, style = (sh.get('zone', 'mid'), sh.get('style', 'pullup')) if sh else ('mid', 'pullup')
        r = _rng(S.seed, gid, tag, e['i']); cat = category(zone, style); d = distance(zone, style, r)
        return cat, d, _spot(cat, d, r)
    for k, e in enumerate(ev):
        kd = e['kind']
        if kd == 'shot': lastshot[e.get('poss')] = e; continue
        pl = e.get('players') or []
        m = mono.get(e['q'])
        if m is None or e['sec'] <= m[0]: mono[e['q']] = (e['sec'], e['clock']); m = mono[e['q']]
        base = dict(i=e['i'], q=e['q'], c=m[1], t=e.get('team'), sh=e['score'][0], sa=e['score'][1], rt=0, tr=[])
        if kd == 'make' and pl:
            p = byi.get(str(e['i']))
            if not p: continue
            ast = nm[pl[1]][0] if len(pl) > 1 and e.get('ast') else None
            rows.append(dict(base, k='make', x='%s %s%s' % (p['n'], p['w'], ' (assist: %s)' % _last(ast) if ast else ''), rt=p['rt'], tr=p['tr'], ra=p['ra'], p=p['pid'], pts=p['pts'], cat=p['cat'], d=p['dist'], sp=p['x'], m=1, w=p['w']))
        elif kd == 'miss' and pl:
            cat, d, sp = shot_info(e, pl[0], 'm')
            rows.append(dict(base, k='miss', x='%s missed %s' % (nm[pl[0]][0], wording(d, [], cat).lower()), p=pl[0], cat=cat, d=d, sp=sp, m=0))
        elif kd == 'block' and len(pl) > 1:
            cat, d, sp = shot_info(e, pl[1], 'b')
            rows.append(dict(base, k='block', x='%s blocked %s\'s %s' % (nm[pl[0]][0], _last(nm[pl[1]][0]), wording(d, [], cat).lower()), p=pl[1], cat=cat, d=d, sp=sp, m=0))
        elif kd == 'turnover' and pl:
            if e.get('how') == 'steal' and len(pl) > 1:
                rows.append(dict(base, k='steal', x='%s stole the ball from %s' % (nm[pl[1]][0], _last(nm[pl[0]][0])), p=pl[1]))
            else:
                rows.append(dict(base, k='turnover', x='%s turned the ball over' % nm[pl[0]][0], p=pl[0]))
        elif kd == 'foul' and pl:
            rows.append(dict(base, k='foul', x=('%s fouled %s' % (nm[pl[0]][0], _last(nm[pl[1]][0]))) if len(pl) > 1 else 'Foul on %s' % nm[pl[0]][0], p=pl[0]))
        elif kd == 'ft' and pl and ft_start(ev, k):
            trip = ft_trip(ev, k); last = trip[-1]; made = sum(1 for t in trip if t.get('pts')); p = byi.get(str(e['i']))
            row = dict(base, k='ft', x='%s %d/%d free throws' % (nm[pl[0]][0], made, len(trip)), p=pl[0], cat='free throw', d=15, sp=[25, 19], m=int(made > 0), pts=made, sh=last['score'][0], sa=last['score'][1])
            if p: row.update(x='%s %s' % (p['n'], p['w']), rt=p['rt'], tr=p['tr'], ra=p['ra'])
            rows.append(row)
    return rows


def box_rows(g, h, a, margin):
    out = {}
    fac = 1.25 if margin <= 5 else (.8 if margin >= 20 else 1.0)
    for sd, tm in g.sides.items():
        rs = []
        for p in tm.roster:
            if p.sec <= 0 and not p.st['pf']: continue
            st = p.st; sc = gmsc(st)
            rs.append([p.id, p.name, getattr(p, 'pos', ''), round(p.sec / 60.0, 1), st['pts'], st['orb'] + st['drb'], st['ast'], st['stl'], st['blk'], st['tov'], st['pf'], st['fgm'], st['fga'], st['tpm'], st['tpa'], st['ftm'], st['fta'], st['pm'], int(p in tm.starters), int(round(sc / 3.0 * (fac if sc > 0 else 1)))])
        out[sd] = rs
    return out


def momentum(ev):
    out = []
    for e in ev:
        if e['kind'] in ('make', 'ft') and e.get('pts'):
            el = (e['q'] - 1) * 720 + (720 - e['sec']) if e['q'] <= 4 else 2880 + (e['q'] - 5) * 300 + (300 - e['sec'])
            out.append([int(el), e['score'][0] - e['score'][1]])
    return out


def on_game(S, g, h, a, day, po=False):
    V = getattr(S, 'vault', None)
    if V is None: V = S.vault = new_pool()
    V.setdefault('games', {})
    A = analyze(S, g, h, a, day, po); plays = A['plays']; gid = A['gid']
    hs, as_ = g.score['H'], g.score['A']
    G = dict(id=gid, h=h, a=a, d=day, po=int(po), hs=hs, as_=as_, qs=[list(x) for x in g.q_scores], ot=int(g.q > 4), box=box_rows(g, h, a, abs(hs - as_)), mom=momentum(A['ev']), pbp=pbp_rows(S, A, True))
    V['games'][gid] = G
    for o in V['games'].values():
        if o.get('pbp') and o['po'] == 0 and not po and day - o['d'] > ROWS_KEEP_DAYS: o['pbp'] = None
    W = REG_WALLET.get(S.seed)
    if W is not None: W.resolve_polls(S, G, g)
    # keep the notable ones plus a few plain samples
    plays.sort(key=lambda x: (-(x['ra'] * 3 + abs(x['rt'])), x['id']))
    keep = [x for x in plays if x['tr'] or abs(x['rt']) >= 3][:10]
    plain = [x for x in plays if x not in keep]; _rng(S.seed, gid, 'plain').shuffle(plain); keep += plain[:3]
    for x in keep: x['wp'] = round(abs(x['rt']), 0)
    V['pool'].extend(keep)
    # performances
    for sd, tm in g.sides.items():
        for p in tm.roster:
            if p.sec <= 0: continue
            sc = gmsc(p.st); st = p.st
            if sc >= 14:
                V['pool'].append(dict(id='%s#perf%s' % (gid, p.id), k='perf', pid=p.id, n=p.name, t=tm.abbr, o=(a if tm.abbr == h else h), d=day, po=int(po), q=4, c='',
                                      cat='performance', dist=0, tr=[], w='%d PTS · %d REB · %d AST' % (st['pts'], st['orb'] + st['drb'], st['ast']) + (' · %d STL' % st['stl'] if st['stl'] >= 3 else '') + (' · %d BLK' % st['blk'] if st['blk'] >= 3 else ''),
                                      rt=max(1, min(14, int(round((sc - 8) / 3.0)))), ra=0 if sc < 20 else (1 if sc < 28 else (2 if sc < 36 else (3 if sc < 44 else 4))),
                                      pts=st['pts'], sc=[g.score[sd], g.score['A' if sd == 'H' else 'H']], bef=0, g=gid, home=int(sd == 'H'), z='', x=[25, 20]))
    if len(V['pool']) > POOL_MAX: V['pool'] = V['pool'][-POOL_MAX:]
    # earnings for owned player cards
    if W is not None:
        mult = W.mults(S.seed)
        if mult:
            for tm in g.sides.values():
                for p in tm.roster:
                    m = mult.get(p.id)
                    if m and p.sec > 0: V['earn'] += max(0, int(round(gmsc(p.st) / 3.0))) * m * (2 if po else 1)


def _spot(cat, dist, r):
    if cat == 'free throw': return [25, 19]
    if cat == 'three' and dist == 22: return [3 if r.random() < .5 else 47, round(r.uniform(2, 12), 1)]
    th = (-1 if r.random() < .5 else 1) * r.uniform(8 if cat == 'three' else 5, 72 if cat == 'three' else 80) * math.pi / 180
    return [round(min(48, max(2, 25 + math.sin(th) * dist)), 1), round(min(34, max(1, 5.25 + math.cos(th) * dist)), 1)]


# ---------------------------------------------------------------- wallet
REG_WALLET = {}      # season seed -> Wallet that owns cards from it (so earnings can be credited while games run)


class Wallet:
    def __init__(self, group):
        self.group = group; self.path = os.path.join(DIR, 'vault_%s.json' % group)
        self.chips = START_CHIPS; self.cards = []; self.seasons = {}; self.untouch = []; self.ledger = []; self.opened = 0; self.stip = {}
        self.dirty = False; self.pcard = {}; self.karma = 0; self.kpaid = 0; self.klog = []; self.polls = {}; self.rx = {}; self.cm = {}; self.kday = dict(rx=-1, cm=-1, view=[], pick=[])
        if os.path.exists(self.path):
            try:
                d = json.load(open(self.path)); self.__dict__.update({k: d[k] for k in ('chips', 'cards', 'seasons', 'untouch', 'ledger', 'opened', 'stip', 'karma', 'kpaid', 'klog', 'polls', 'rx', 'cm', 'kday', 'pcard') if k in d})
            except Exception: pass
        for sd in self.seasons: REG_WALLET[int(sd)] = self

    def save(self):
        try:
            os.makedirs(DIR, exist_ok=True)
            json.dump(dict(chips=self.chips, cards=self.cards, seasons=self.seasons, untouch=self.untouch, ledger=self.ledger[-60:], opened=self.opened, stip=self.stip, karma=self.karma, kpaid=self.kpaid, klog=self.klog[-40:], polls=self.polls, rx=self.rx, cm=self.cm, kday=self.kday, pcard=self.pcard), open(self.path, 'w'))
        except Exception: pass

    def bind(self, S, label):
        self.seasons[str(S.seed)] = label; REG_WALLET[S.seed] = self; self.stip.setdefault(str(S.seed), S.day)

    def owned(self): return {c['id'] for c in self.cards}

    def levels(self, seed=None):
        tot = {}
        for c in self.cards:
            if seed is not None and c['season'] != str(seed): continue
            tot[(c['season'], c['pid'])] = tot.get((c['season'], c['pid']), 0) + abs(c['rt'])
        return tot

    def earn_karma(self, n, why, day=0):
        self.karma = max(0, self.karma + n); self.klog.append([day, n, why]); self.dirty = True

    def resolve_polls(self, S, G, g):
        pl = self.polls.get(G['id'])
        if not pl or pl.get('res'): return
        res = {}; margin = G['hs'] - G['as_']
        qs = G['qs']; h2 = sum(q[0] - q[1] for q in qs[2:]); q4 = (qs[3][0] - qs[3][1]) if len(qs) > 3 else 0
        sp = pl.get('spread')
        if sp:
            if sp['fav'] == 'H': cover = 'H' if margin > sp['line'] else 'A'
            else: cover = 'A' if -margin > sp['line'] else 'H'
            ok = sp['pick'] == cover; d = sp['wager'] if ok else -sp['wager']; res['spread'] = dict(ok=ok, d=d, cover=cover)
            self.earn_karma(d, 'Spread poll', G['d'])
        tp = pl.get('top')
        if tp:
            best = max(r[4] for sd in G['box'].values() for r in sd)
            ok = any(r[0] == tp['pid'] and r[4] == best for sd in G['box'].values() for r in sd); d = tp['pay'] if ok else 0
            res['top'] = dict(ok=ok, d=d, best=best)
            if d: self.earn_karma(d, 'Top scorer poll', G['d'])
        for k, v in (('h2', h2), ('q4', q4)):
            q = pl.get(k)
            if q and v != 0:
                ok = q['pick'] == ('H' if v > 0 else 'A'); d = 20 if ok else 0; res[k] = dict(ok=ok, d=d)
                if d: self.earn_karma(d, 'Second-half poll' if k == 'h2' else 'Fourth-quarter poll', G['d'])
        pl['res'] = res; pl['final'] = [G['hs'], G['as_']]

    def mults(self, seed):
        out = {}
        for (sd, pid), t in self.levels(seed).items(): out[pid] = tier_of(t)[2]
        return out


def tier_of(total):
    cur = TIERS[0]
    for t in TIERS:
        if total >= t[1]: cur = t
    return cur


def collect(S, W):
    V = getattr(S, 'vault', None) or new_pool(); S.vault = V
    k = str(S.seed); last = W.stip.get(k)
    if last is not None and S.day > last:
        W.chips += 40 * min(S.day - last, 30); W.ledger.append(['stipend', 40 * min(S.day - last, 30), S.day])
    if last is not None: W.stip[k] = S.day
    kn = W.karma // 1000 - W.kpaid
    if kn > 0: W.chips += 100 * kn; W.kpaid += kn; W.ledger.append(['karma', 100 * kn, S.day])
    n = int(V.get('earn', 0))
    if n > 0: W.chips += n; V['earn'] = V['earn'] - n; W.ledger.append(['earn', n, S.day])
    return n


def available(S, V):
    return [x for x in V['pool'] if (x['d'] < S.day if not x['po'] else x['d'] < S.po_day) or getattr(S, 'phase', '') in ('done', 'offseason')]


def draw(items, n, rng):
    items = list(items); out = []
    while items and len(out) < n:
        w = [DRAW_W[x['ra']] * (1.6 if x['k'] == 'play' and not x['tr'] else 1) for x in items]
        pick = rng.choices(range(len(items)), weights=w)[0]; out.append(items.pop(pick))
    return out


def open_pack(S, W, kind, p, label):
    if kind not in PACKS: return dict(error='Unknown pack.')
    name, price, np_, nf, _ = PACKS[kind]
    if W.chips < price: return dict(error='Not enough chips (%d needed).' % price)
    V = getattr(S, 'vault', None) or new_pool(); S.vault = V
    own = W.owned(); av = [x for x in available(S, V) if x['id'] not in own]
    plays = [x for x in av if x['k'] == 'play']; perfs = [x for x in av if x['k'] == 'perf']
    if kind == 'yesterday':
        days = {(x['po'], x['d']) for x in av}
        if not days: return dict(error='No plays are in circulation yet. Sim a game day first.')
        last = max(days, key=lambda z: (z[0], z[1])); plays = [x for x in plays if (x['po'], x['d']) == last]; perfs = [x for x in perfs if (x['po'], x['d']) == last]
    elif kind == 'player':
        plays = [x for x in plays if x['pid'] == p.get('pid')]; perfs = []
    elif kind == 'team':
        plays = [x for x in plays if x['t'] == p.get('team')]; perfs = [x for x in perfs if x['t'] == p.get('team')]
    elif kind == 'game':
        plays = [x for x in plays if x['g'] == p.get('game')]; perfs = [x for x in perfs if x['g'] == p.get('game')]
    if not plays and not perfs: return dict(error='No plays in circulation for that pack yet. Plays enter circulation the day after the game.')
    r = random.Random(zlib.crc32(('%s|%s|%d' % (S.seed, kind, W.opened)).encode()))
    got = draw(plays, np_, r) + draw(perfs, nf, r)
    W.chips -= price; W.opened += 1; W.bind(S, label); out = []
    for x in got:
        c = dict(x); c['season'] = str(S.seed); c['slabel'] = label; c['sup'] = SUPPLY[c['ra']]
        c['sn'] = max(1, int(r.random() ** (2.2 if c['ra'] >= 3 else 1.4) * c['sup'])); c['got'] = S.day; c['pres'] = 0
        W.cards.append(c); out.append(c)
    W.ledger.append(['pack', -price, S.day, name]); W.save()
    return dict(cards=out, chips=W.chips, short=len(got) < np_ + nf)


def prestige(W, ids):
    if len(set(ids)) != 3: return dict(error='Pick exactly three cards.')
    cs = [c for c in W.cards if c['id'] in ids]
    if len(cs) != 3: return dict(error='Card not found.')
    if any(c['pres'] or c['k'] != 'play' for c in cs): return dict(error='Only plain play cards can be combined.')
    key = {(c['pid'], c['season'], c['cat'], tuple(sorted(c['tr']))) for c in cs}
    if len(key) != 1: return dict(error='Prestige needs three of the same play: same player, category and traits.')
    best = max(cs, key=lambda c: abs(c['rt'])); new = dict(best); new['id'] = best['id'] + '*P'; new['pres'] = 1; new['rt'] = 3 * abs(best['rt']); new['sn'] = min(c['sn'] for c in cs)
    W.cards = [c for c in W.cards if c['id'] not in ids] + [new]; W.untouch = [u for u in W.untouch if u not in ids]; W.save()
    return dict(card=new, chips=W.chips)


def combinable(W):
    g = {}
    for c in W.cards:
        if c['pres'] or c['k'] != 'play': continue
        g.setdefault((c['pid'], c['season'], c['cat'], tuple(sorted(c['tr']))), []).append(c)
    return [dict(n=v[0]['n'], w=v[0]['w'], cat=v[0]['cat'], ids=[c['id'] for c in v[:3]], have=len(v)) for v in g.values() if len(v) >= 3]


def players_view(W):
    ed = W.pcard
    lv = W.levels(); by = {}
    for c in W.cards: by.setdefault((c['season'], c['pid']), []).append(c)
    out = []
    for (sd, pid), cs in by.items():
        t = lv[(sd, pid)]; tier = tier_of(t); nxt = next((x for x in TIERS if x[1] > t), None)
        out.append(dict(pid=pid, n=cs[0]['n'], t=cs[0]['t'], season=sd, slabel=cs[0]['slabel'], total=t, tier=tier[0], mult=tier[2], next=(nxt[1] if nxt else None), nexttier=(nxt[0] if nxt else None), count=len(cs), edit=ed.get('%s|%s' % (sd, pid), {})))
    out.sort(key=lambda x: -x['total']); return out


def achievements(W, teams):
    have = {}
    for c in W.cards:
        if c['k'] == 'play': have.setdefault(c['t'], set()).add(c['cat'])
    return [dict(team=t, cats=[cat in have.get(t, ()) for cat in CATS]) for t in teams]


# ---------------------------------------------------------------- game center (Real-style feed, polls, rankings)
def _fc(c): return __import__('sim.engine', fromlist=['fmt_clock']).fmt_clock(c)
def net(L, ab): t = L['teams'][ab]; return (t.get('ortg') or 110) - (t.get('drtg') or 110)


def poll_card(S, L, h, a):
    x = net(L, h) - net(L, a) + 2.5
    fav = 'H' if x >= 0 else 'A'; line = int(abs(x)) + .5
    cands = []
    for ab in (h, a):
        for pid, p in L['players'].items():
            if p['team'] != ab or p.get('status') not in (None, 'active'): continue
            pst = (S.pst.get(pid) or {}); gp = pst.get('gp', 0)
            cands.append((pst.get('pts', 0) / gp if gp >= 3 else (p.get('mpg', 20) * .55 + (p.get('ovr', 60) - 60) * .25), pid, p['name'], ab))
    cands.sort(reverse=True); top = [dict(pid=c[1], n=c[2], t=c[3], ppg=round(c[0], 1), pay=10 * (i + 1)) for i, c in enumerate(cands[:5])]
    return dict(fav=fav, line=line, top=top)


def slate(S):
    """Today's slate: list of dict(sid, h, a, day, po, g|None, state)."""
    out = []
    if getattr(S, 'night', None):
        N = S.night; t = __import__('time').time() - N['start']
        for o in N['games']:
            g = o['g']; st = 'final' if g.over else ('pre' if t - o['tip'] < 0 else 'live')
            out.append(dict(sid=o['sid'], h=o['h'], a=o['a'], day=o['day'], po=int(bool(o.get('item'))), g=g, state=st))
        return out
    lv = getattr(S, 'live', None)
    if lv:
        for i, (g, h, a) in enumerate([(lv['g'], lv['h'], lv['a'])] + [(o['g'], o['h'], o['a']) for o in lv.get('others', [])]):
            out.append(dict(sid='LV%d-%s-%s' % (i, h, a), h=h, a=a, day=lv['day'], po=int(bool(lv.get('item'))), g=g, state=('final' if g.over else 'live')))
        return out
    try: d, items = S._slate_items()
    except Exception: return out
    if d is None: return out
    for h, a, it in items: out.append(dict(sid='U%d-%s-%s' % (d, h, a), h=h, a=a, day=d, po=int(bool(it)), g=None, state='pre'))
    return out


def gid_of(po, day, h, a): return '%s%d|%s|%s' % ('p' if po else 'r', day, h, a)


def home(S, W, env):
    V = S.vault; G = V.get('games', {}); sl = slate(S); L = env['L']
    days = sorted({(o['po'], o['d']) for o in G.values()}, reverse=True)
    sd = sl[0]['day'] if sl else None; spo = sl[0]['po'] if sl else 0
    cur = env.get('cur')
    if cur is None: cur = (spo, sd) if sl else (days[0] if days else None)
    games = []
    if cur is not None:
        if sl and cur == (spo, sd):
            for o in sl:
                gid = gid_of(o['po'], o['day'], o['h'], o['a']); fin = G.get(gid)
                if fin: games.append(dict(gid=gid, h=o['h'], a=o['a'], hs=fin['hs'], as_=fin['as_'], state='final', q=4 + fin['ot'], clock='', ot=fin['ot']))
                elif o['g'] is not None and o['state'] != 'pre':
                    g = o['g']; games.append(dict(gid=o['sid'], h=o['h'], a=o['a'], hs=g.score['H'], as_=g.score['A'], state=('final' if g.over else 'live'), q=g.q, clock=_fc(g.clock), ot=int(g.q > 4)))
                else: games.append(dict(gid=o['sid'], h=o['h'], a=o['a'], state='pre', hs=0, as_=0, q=0, clock='', ot=0, poll=gid in W.polls))
        else:
            for o in G.values():
                if (o['po'], o['d']) == cur: games.append(dict(gid=o['id'], h=o['h'], a=o['a'], hs=o['hs'], as_=o['as_'], state='final', q=4 + o['ot'], clock='', ot=o['ot']))
    for gm in games:
        gm['hr'] = '%d-%d' % (S.rec[gm['h']]['w'], S.rec[gm['h']]['l']); gm['ar'] = '%d-%d' % (S.rec[gm['a']]['w'], S.rec[gm['a']]['l'])
        gm['hc'] = L['teams'][gm['h']]['color']; gm['ac'] = L['teams'][gm['a']]['color']
    ds = [dict(po=a, d=b, date=env['date_of'](b) if not a else 'Playoffs G%d' % (b + 1)) for a, b in days[:70]]
    if sl and (spo, sd) not in days: ds.insert(0, dict(po=spo, d=sd, date=env['date_of'](sd) if not spo else 'Playoffs G%d' % (sd + 1), today=True))
    return dict(days=ds, cur=dict(po=cur[0], d=cur[1]) if cur else None, games=games)


def poll_pack(S, W, env, o):
    gid = gid_of(o['po'], o['day'], o['h'], o['a']); pc = poll_card(S, env['L'], o['h'], o['a'])
    return dict(gid=gid, card=pc, mine=W.polls.get(gid), h=o['h'], a=o['a'])


def game_view(S, W, env, gid):
    V = S.vault; G = V.get('games', {}).get(gid); L = env['L']; live = None
    if G is None:
        o = next((x for x in slate(S) if x['sid'] == gid), None)
        if o is None: return None
        g = o['g']
        if g is None:
            G = dict(id=gid, h=o['h'], a=o['a'], d=o['day'], po=o['po'], pbp=[], box={'H': [], 'A': []}, mom=[], qs=[], hs=0, as_=0, ot=0)
            live = 'pre'
        else:
            A = analyze(S, g, o['h'], o['a'], o['day'], bool(o['po']), final=g.over, gid=gid)
            G = dict(id=gid, h=o['h'], a=o['a'], d=o['day'], po=o['po'], hs=g.score['H'], as_=g.score['A'], qs=[list(x) for x in g.q_scores], ot=int(g.q > 4), box=box_rows(g, o['h'], o['a'], abs(g.score['H'] - g.score['A'])), mom=momentum(A['ev']), pbp=pbp_rows(S, A, g.over))
            live = 'final' if g.over else 'live'; G['q'] = g.q; G['clock'] = _fc(g.clock)
            if live == 'live' and gid not in W.kday['view']: W.kday['view'].append(gid); W.earn_karma(10, 'Watched a live game', S.day)
    G = dict(G); G['state'] = live or 'final'
    own = W.owned(); inpool = {x['id'] for x in V['pool'] if x['g'] == gid}
    G['pbp'] = [dict(r) for r in (G.get('pbp') or [])]
    for r in G['pbp']:
        pid_ = '%s#%d' % (gid, r['i']); r['id'] = pid_; r['my'] = W.rx.get(pid_); r['n'] = len(W.cm.get(pid_, [])); r['own'] = int(pid_ in own); r['pk'] = int(pid_ in inpool)
    G['hc'] = L['teams'][G['h']]['color']; G['ac'] = L['teams'][G['a']]['color']; G['hn'] = L['teams'][G['h']]['name']; G['an'] = L['teams'][G['a']]['name']
    G['hr'] = '%d-%d' % (S.rec[G['h']]['w'], S.rec[G['h']]['l']); G['ar'] = '%d-%d' % (S.rec[G['a']]['w'], S.rec[G['a']]['l'])
    G['date'] = env['date_of'](G['d']) if not G['po'] else 'Playoffs'
    G['gid'] = gid; G['comments'] = {k: v for k, v in W.cm.items() if k.startswith(gid + '#')}
    if live == 'pre': G['poll'] = poll_pack(S, W, env, dict(po=G['po'], day=G['d'], h=G['h'], a=G['a']))
    elif W.polls.get(gid): G['poll'] = dict(gid=gid, mine=W.polls[gid], h=G['h'], a=G['a'], card=None)
    return G


def rankings(S, win, kind):
    G = list(S.vault.get('games', {}).values()); now = max([g['d'] for g in G if not g['po']] or [0])
    lo = now - win + 1 if win else -1; tot = {}; nm = {}
    for g in G:
        if win and g['d'] < lo and not g['po']: continue
        for sd in ('H', 'A'):
            tm = g['h'] if sd == 'H' else g['a']
            for r in g['box'][sd]:
                key = r[0] if kind == 'players' else tm; t = tot.setdefault(key, [0, 0, 0]); t[0] += r[19]; t[1] += 1; t[2] += r[4]
                nm[key] = (r[1], tm)
    rows = sorted(tot.items(), key=lambda kv: -kv[1][0])[:30]
    return [dict(id=k, n=nm[k][0] if kind == 'players' else k, t=nm[k][1], rating=v[0], gp=v[1], pts=v[2]) for k, v in rows]


def standings(S, L):
    out = {}
    for ab, t in L['teams'].items():
        r = S.rec[ab]; l10 = r.get('last10') or []
        out.setdefault(t['conf'], []).append(dict(abbr=ab, name=t['name'], w=r['w'], l=r['l'], color=t['color'], last10=sum(1 for x in l10[-10:] if x in ('W', 1, True))))
    for c in out: out[c].sort(key=lambda x: (-x['w'] / max(1, x['w'] + x['l']), -x['w']))
    return out


PC_FIELDS = dict(name=40, nick=40, num=3, pos=6, color=9, note=140)


def edit_pcard(W, season, pid, body):
    if not any(c['pid'] == pid and c['season'] == season for c in W.cards): return dict(error='You do not own a card for that player.')
    k = '%s|%s' % (season, pid)
    if body.get('reset'): W.pcard.pop(k, None); W.save(); return dict(edit={})
    cur = dict(W.pcard.get(k, {}))
    for f, n in PC_FIELDS.items():
        if f in body: v = str(body[f] or '').strip()[:n]; cur[f] = v if v else None
    if cur.get('color') and not (len(cur['color']) in (4, 7) and cur['color'][0] == '#' and all(c in '0123456789abcdefABCDEF' for c in cur['color'][1:])): cur['color'] = None
    if 'img' in body:
        im = body['img']
        if im is None or im == '': cur['img'] = None
        elif isinstance(im, str) and im.startswith('data:image/') and len(im) < 260000: cur['img'] = im
        else: return dict(error='Photo too large or not an image.')
    cur = {a: b for a, b in cur.items() if b}
    if cur: W.pcard[k] = cur
    else: W.pcard.pop(k, None)
    W.save(); return dict(edit=cur)
