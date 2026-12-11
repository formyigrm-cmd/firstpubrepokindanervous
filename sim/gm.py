"""GM Lab career engine: multi-season GM mode (pick any team, up to 80 seasons).
A career owns a private deep copy of the league (data/league.json is never written by the game), a Season, an offseason pipeline
(progression/aging -> retirements -> draft lottery + draft -> free agency/roster -> next season), editable prospects and names,
roster import/export, and franchise relocation (GM mode only)."""
import copy, json, math, os, random, re, time
from .season import Season, DIVS, league_divs, ROOKIE_SET, norm
from . import cap, trade as TR, front as F, usage as USG, timeline as TL

MAX_SEASONS = 80
FIRST_YEAR = 2026
ROSTER_MAX, ROSTER_MIN, CPU_MAX, CPU_MIN = 18, 13, 16, 14
POS = ('PG', 'SG', 'SF', 'PF', 'C')
ATH = {'spd', 'acc', 'str', 'vert', 'ath', 'stam', 'dur'}
MENTAL = {'aware', 'fould', 'cont', 'iq', 'dec', 'clutch', 'cons', 'disc', 'conf', 'oaware'}
LOTTERY_ODDS = [14, 14, 14, 12.5, 10.5, 9, 7.5, 6, 4.5, 3, 2, 1.5, 1, .5]
CLASS_SIZE = 76                       # prospects per class (60 picks + undrafted)
FMT_ROSTER, FMT_PROSPECTS, FMT_LEAGUE = 'gmlab.roster', 'gmlab.prospects', 'gmlab.league'
SAVE_DIR = os.environ.get('GMLAB_SAVES') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'saves')
SLOTS = (1, 2, 3)

# (lat, lon) used to suggest conference/division for a relocated franchise
CITY_XY = {'KC': (39.1, -94.6), 'SD': (32.7, -117.2), 'LAS': (34.05, -118.25), 'ATL': (33.7, -84.4), 'BOS': (42.4, -71.1), 'BKN': (40.7, -74.0), 'CHA': (35.2, -80.8), 'CHI': (41.9, -87.6), 'CLE': (41.5, -81.7), 'DAL': (32.8, -96.8),
           'DEN': (39.7, -105.0), 'DET': (42.3, -83.0), 'GSW': (37.8, -122.4), 'HOU': (29.8, -95.4), 'IND': (39.8, -86.2), 'LAC': (34.0, -118.3), 'LAL': (34.1, -118.2),
           'MEM': (35.1, -90.0), 'MIA': (25.8, -80.2), 'MIL': (43.0, -87.9), 'MIN': (45.0, -93.3), 'NOP': (30.0, -90.1), 'NYK': (40.8, -74.0), 'OKC': (35.5, -97.5),
           'ORL': (28.5, -81.4), 'PHI': (40.0, -75.2), 'PHX': (33.4, -112.1), 'POR': (45.5, -122.7), 'SAC': (38.6, -121.5), 'SAS': (29.4, -98.5), 'TOR': (43.6, -79.4),
           'UTA': (40.8, -111.9), 'WAS': (38.9, -77.0)}
MARKETS = [  # city, nickname, abbr, color, lat, lon
    ('Seattle', 'SuperSonics', 'SEA', '#00653A', 47.6, -122.3), ('Las Vegas', 'Aces', 'LVA', '#B3282D', 36.1, -115.2), ('Vancouver', 'Grizzlies', 'VAN', '#00B2A9', 49.3, -123.1),
    ('Montreal', 'Royals', 'MTL', '#0033A0', 45.5, -73.6), ('Mexico City', 'Aztecs', 'MEX', '#006847', 19.4, -99.1), ('Kansas City', 'Monarchs', 'KCM', '#C8102E', 39.1, -94.6),
    ('St. Louis', 'Spirits', 'STL', '#002F6C', 38.6, -90.2), ('Pittsburgh', 'Ironmen', 'PIT', '#FFB612', 40.4, -80.0), ('Louisville', 'Colonels', 'LOU', '#8B0000', 38.3, -85.8),
    ('San Diego', 'Clippers', 'SDG', '#1D428A', 32.7, -117.2), ('Baltimore', 'Bullets', 'BAL', '#0F2B5B', 39.3, -76.6), ('Nashville', 'Stars', 'NSH', '#E0A526', 36.2, -86.8),
    ('Austin', 'Armadillos', 'AUS', '#BF5700', 30.3, -97.7), ('Columbus', 'Hounds', 'CMH', '#CE1126', 40.0, -83.0), ('Cincinnati', 'Royals', 'CIN', '#C8102E', 39.1, -84.5),
    ('Tampa Bay', 'Rays', 'TPA', '#092C5C', 27.9, -82.5), ('Portland Metro', 'Rip City', 'PDX', '#E03A3E', 45.5, -122.7), ('Honolulu', 'Waves', 'HNL', '#006BA6', 21.3, -157.8),
    ('Toronto East', 'Huskies', 'TOE', '#5B2C83', 43.7, -79.3), ('Oakland', 'Warriors', 'OAK', '#FDB927', 37.8, -122.3), ('Charlotte Metro', 'Hornets', 'CLT', '#1D1160', 35.2, -80.8),
    ('Virginia Beach', 'Mariners', 'VBH', '#005F73', 36.9, -76.0), ('Albuquerque', 'Suns', 'ABQ', '#E56020', 35.1, -106.6), ('Oklahoma City', 'Thunder', 'OKX', '#007AC1', 35.5, -97.5),
    ('Omaha', 'Stockmen', 'OMA', '#7A1F2B', 41.3, -96.0), ('Jacksonville', 'Jaguars', 'JAX', '#006778', 30.3, -81.7), ('Birmingham', 'Magic City', 'BHM', '#9D2235', 33.5, -86.8),
    ('Sacramento Valley', 'Kings', 'SCV', '#5A2D81', 38.6, -121.5), ('Salt Lake', 'Stars', 'SLC', '#4B2E83', 40.8, -111.9)]
FIRST_X = ('Aiden Amir Andre Aaron Bryce Brandon Caleb Cam Carter Chase Cole Dante Darius Deion DeShawn Devin Diego Eli Elijah Emeka Ethan Gabe Hakeem Isaiah Ja Jabari Jalen Jamal Jaylen Jaxon '
           'Jordan Josiah Kai Kameron Keyon Khalil Kobe Kofi Lamar Landon Marcus Marquis Micah Miles Mo Nate Nico Noah Omar Quincy Rashad Reggie Rico Rodney Sage Seth Tariq Terrell Tre Trey Tyrese '
           'Tyson Ty Victor Wes Xavier Zach Zion Mateo Luka Nikola Dario Bogdan Rui Yuki Kenji Tomas Anders Mikael Sekou Moussa Ousmane Bam Chuma Tacko').split()
LAST_X = ('Abara Adebayo Akins Alexander Armstrong Bailey Banks Barnes Beasley Bell Benson Bethune Booker Boyd Bridges Brooks Burke Cabral Carr Cherry Coleman Cooper Crawford Cross Dean '
          'Diallo Dixon Dunn Edwards Ellis Fields Fleming Fofana Foster Fuller Gaines Gentry Gill Grant Gray Hairston Hampton Haynes Hicks Holloway Hurt Ibaka Iverson Jeffries Joiner Keita '
          'Kamara Knox Lacey Langford Lyles Mabry Marshall Mayo McCoy Mendez Merrill Moody Murray Nance Noel Okafor Oladipo Osei Pace Pickett Pruitt Quarles Ramsey Reid Rhodes Rowe Rutledge '
          'Sampson Sanders Sidibe Spears Stokes Sutton Tatum Thorne Tillman Turner Underwood Vance Wade Wallace Watkins Weems Whitfield Wilkins Yates Younger Zeller Zimmerman').split()
ORIGINS = ['Duke', 'Kansas', 'Kentucky', 'UNC', 'UConn', 'Arizona', 'Gonzaga', 'Houston', 'Baylor', 'Texas', 'Tennessee', 'Auburn', 'Purdue', 'Michigan State', 'Villanova', 'UCLA', 'USC', 'Alabama',
           'Florida', 'Illinois', 'Creighton', 'Marquette', 'Syracuse', 'Memphis', 'Oregon', 'Arkansas', 'Iowa State', 'Ohio State', 'Wake Forest', 'Virginia', 'Maryland', 'Louisville', 'Indiana',
           'Wisconsin', 'Stanford', 'Cal', 'Colorado', 'Utah', 'G League Ignite', 'Overtime Elite', 'France', 'Serbia', 'Spain', 'Australia', 'Germany', 'Lithuania', 'Canada', 'Nigeria',
           'Brazil', 'Greece', 'Turkey', 'Japan', 'Slovenia', 'Croatia', 'Italy', 'Cameroon', 'Senegal']

def clamp(v, lo, hi): return max(lo, min(hi, v))
def slug(s): return re.sub(r'[^a-z0-9]', '', norm(s).replace(' ', '')) or 'player'
def clean_name(s, default='Player'):
    s = re.sub(r"[^\w .'\-]", '', str(s or ''), flags=re.UNICODE).strip()[:36]
    return s or default
def label(idx): y = FIRST_YEAR + idx - 1; return '%d-%02d' % (y, (y + 1) % 100)
def now(): return time.strftime('%Y-%m-%d %H:%M')

# ======================================================================= league prep
def rating_slopes(L):
    """per-rating slope against ovr (least squares) - drives progression and prospect generation."""
    P = [p for p in L['players'].values() if p.get('g') and p.get('ratings')]; keys = list(P[0]['ratings'])
    mo = sum(p['ovr'] for p in P) / len(P); vo = sum((p['ovr'] - mo) ** 2 for p in P) or 1.0
    out = {}
    for k in keys:
        mk = sum(p['ratings'][k] for p in P) / len(P)
        out[k] = round(clamp(sum((p['ratings'][k] - mk) * (p['ovr'] - mo) for p in P) / vo, .15, 1.3), 3)
    return out

def minute_template(L):
    """mean effective minutes weight by ovr-rank within a team (already includes the calibrated minute multiplier)."""
    rows = []
    for t in L['teams'].values():
        ps = sorted((L['players'][i] for i in t['players']), key=lambda p: -p['ovr'])
        rows.append([p.get('tmin', 0) for p in ps])
    n = 16; tpl = []
    for r in range(n):
        v = [row[r] for row in rows if len(row) > r]; tpl.append(round(sum(v) / len(v), 2) if len(v) >= 6 else 0.0)
    tpl = sorted(tpl, reverse=True)           # smooth: strictly non-increasing by rank
    return tpl

def prepare_league(L, rng):
    """one-time conversion of a base league (data/league.json) into a GM league."""
    L['gm'] = True; L['meta']['usage'] = True; L.setdefault('divs', {d: ts.split() for d, ts in DIVS.items()})
    for p in L['players'].values():
        cal = p.get('cal') or {}
        if cal:                      # fold the calibrated minute multiplier into tmin (engine only ever uses the product)
            p['tmin'] = round(min(40.0, p.get('tmin', 0) * cal.get('mn', 1.0)), 3); cal['mn'] = 1.0
        p['rookie'] = bool(p.get('rookie_mod')) or norm(p['name']) in ROOKIE_SET
        p.setdefault('hist', []); p.setdefault('honors', [])
        age = p.get('age') or 25
        p['dev'] = round(rng.gauss(0, 1), 2)
        p['pot'] = int(clamp(p['ovr'] + max(0, 25 - age) * 1.35 + rng.gauss(0, 2.5) * (age <= 24), p['ovr'], 99))
    for ab, t in L['teams'].items(): t.setdefault('fid', ab); t['auto_rot'] = True; t['record'] = '0-0'
    L['meta']['slopes'] = rating_slopes(L); L['meta']['min_tpl'] = minute_template(L)
    L['meta']['talent'] = talent_index(L)
    L['meta']['templates'] = [dict(pos=p['pos'], ht=p['ht'], wt=p['wt'], ovr=p['ovr'], ratings=dict(p['ratings']), tend=dict(p['tend'])) for p in L['players'].values() if p.get('g') and (p.get('age') or 30) <= 29 and p.get('ratings')]
    L['meta']['cal_pool'] = [dict(pos=p['pos'], ovr=p['ovr'], fga36=p['tend']['fga36'], pas=p['ratings']['pass'], cal=dict(p['cal'])) for p in L['players'].values() if p.get('cal') and p.get('g')]
    L.setdefault('fa', []); L.setdefault('retired', []); L.setdefault('prospects', [])
    cap.init_contracts(L, rng, 1); TR.ensure_picks(L, 1)
    return L

def talent_index(L):
    ov = sorted((p['ovr'] for p in L['players'].values()), reverse=True)[:240]
    return round(sum(ov) / len(ov), 2)

# ======================================================================= people
class Names:
    def __init__(self, L, rng):
        self.rng = rng; first = {}; last = {}
        for p in L['players'].values():
            w = p['name'].split()
            if len(w) >= 2: first[w[0]] = 1; last[' '.join(w[1:])] = 1
        self.first = sorted(set(list(first) + FIRST_X)); self.last = sorted(set(list(last) + LAST_X))
        self.used = {norm(p['name']) for p in L['players'].values()} | {norm(p['name']) for p in L.get('fa', [])} | {norm(p['name']) for p in L.get('prospects', [])}
    def new(self):
        for _ in range(200):
            n = '%s %s' % (self.rng.choice(self.first), self.rng.choice(self.last))
            if norm(n) not in self.used: self.used.add(norm(n)); return n
        return 'Player %d' % self.rng.randint(1000, 9999)

def role_for(R, T, pos):
    if R.get('creat', 0) >= 78 and R.get('pass', 0) >= 65: return 'primary creator'
    if R.get('three', 0) >= 72: return 'floor spacer'
    if pos in ('C', 'PF') and R.get('rimp', 0) >= 65: return 'rim protector'
    if pos in ('C', 'PF'): return 'big'
    return 'wing' if pos in ('SF', 'SG') else 'guard'

def nearest_cal(L, p, k=5):
    """borrow calibration multipliers from the most similar calibrated veterans (position group, ovr, usage, passing)."""
    grp = lambda q: 'G' if q in ('PG', 'SG') else ('B' if q in ('PF', 'C') else 'W')
    c = []
    for q in L['meta']['cal_pool']:
        if 'ug' not in (q.get('cal') or {}): continue                  # players who never played in calibration (no minutes) have no multipliers to lend
        d = abs(q['ovr'] - p['ovr']) / 8.0 + abs(q['fga36'] - p['tend']['fga36']) / 4.0 + abs(q['pas'] - p['ratings']['pass']) / 18.0 + (0 if grp(q['pos']) == grp(p['pos']) else 1.0)
        c.append((d, q['cal']))
    c.sort(key=lambda x: x[0]); near = [x[1] for x in c[:k]]
    return {key: round(sum(n[key] for n in near) / len(near), 3) for key in ('ug', 'ag', 'tv', 'rb', 'sl', 'bk')} | {'mn': 1.0}

def gen_prospect(L, rng, names, target_ovr, age=None, pot=None):
    slopes = L['meta']['slopes']
    tp = rng.choice(L['meta']['templates']); d = target_ovr - tp['ovr']
    R = {k: int(clamp(round(v + slopes.get(k, .5) * d + rng.gauss(0, 3.2) - (2 if k in ATH and d < 0 else 0)), 25, 99)) for k, v in tp['ratings'].items()}
    T = dict(tp['tend']); T['fga36'] = round(clamp(T['fga36'] * (1 + .01 * d) + rng.gauss(0, .8), 5, 30), 1)
    age = age or rng.choices([19, 20, 21, 22], [.3, .32, .22, .16])[0]
    pot = int(clamp(pot if pot is not None else target_ovr + max(0, rng.gauss(13 - 2.6 * (age - 19), 4.2)), int(round(target_ovr)), 99))
    ht = int(clamp(tp['ht'] + rng.choice([-2, -1, 0, 0, 1, 2]), 68, 90)); wt = int(clamp(tp['wt'] + rng.randint(-10, 10), 160, 290))
    o = rng.choice(ORIGINS); name = names.new(); from . import allstar as _as; cty, club = _as.gen_country(rng)
    if club: o = club
    pid = 'PR_%s_%04d' % (slug(name), rng.randint(0, 9999))
    return dict(id=pid, name=name, team=None, num='0', pos=tp['pos'], ht=ht, wt=wt, age=age, tw=False, status='active', mpg=0, g=0, ovr=int(round(target_ovr)), pot=pot, ratings=R, tend=T,
                role=role_for(R, T, tp['pos']), origin=o, country=cty, bio='%s prospect out of %s.' % (role_for(R, T, tp['pos']).capitalize(), o), flags=[], tmin=0, rookie=True, hist=[], honors=[], dev=round(rng.gauss(0, 1), 2), stats_src='prospect')

def gen_class(L, rng, size=CLASS_SIZE):
    names = Names(L, rng); out = []
    star = rng.random() < .22
    for i in range(size):
        base = 67 - .42 * i if i < 30 else 54.4 - .27 * (i - 30)
        t = base + rng.gauss(0, 2.3) + (6 if (i == 0 and star) else 0)
        out.append(gen_prospect(L, rng, names, clamp(t, 36, 80)))
    out.sort(key=lambda p: -(p['ovr'] * .6 + p['pot'] * .4)); return out

def scout(p): return p['ovr'] * .55 + p.get('pot', p['ovr']) * .45

def value(p): return p['ovr'] + .5 * max(0, p.get('pot', p['ovr']) - p['ovr']) * (p.get('age', 25) <= 24) - .6 * max(0, (p.get('age') or 25) - 31)

# ======================================================================= rotation
def rebuild_rotation(L, ab, keep_starters=False):
    t = L['teams'][ab]; ps = [L['players'][i] for i in t['players']]
    if not ps: return
    for p in ps:
        if str(p.get('status', 'active')).startswith('out'): p['status'] = 'active'
    ps.sort(key=lambda p: -p['ovr'])
    if not (keep_starters and len(t['starters']) == 5 and all(s in t['players'] for s in t['starters'])):
        pick = ps[:5]; G, B = ('PG', 'SG'), ('PF', 'C')
        def cnt(grp): return sum(1 for q in pick if q['pos'] in grp)
        for grp, need, other, oneed in ((G, 2, B, 1), (B, 1, G, 2)):
            while cnt(grp) < need:
                cand = next((q for q in ps if q not in pick and q['pos'] in grp), None)
                vic = next((q for q in reversed(pick) if q['pos'] not in grp and (cnt(other) - (q['pos'] in other)) >= oneed), None)
                if not cand or not vic: break
                pick[pick.index(vic)] = cand
        t['starters'] = [q['id'] for q in sorted(pick, key=lambda q: -q['ovr'])]
    tpl = L['meta']['min_tpl']
    if t.get('auto_rot', True):
        order = sorted(ps, key=lambda p: (p['id'] not in t['starters'], -p['ovr']))
        for i, p in enumerate(order):
            p['tmin'] = float(tpl[i]) if i < len(tpl) else 0.0
    t['rotation'] = [p['id'] for p in sorted(ps, key=lambda p: (p['id'] not in t['starters'], -p.get('tmin', 0), -p['ovr']))]

def validate_league(d):
    """accept a GM Lab league file (wrapped) or a raw league.json; returns the league dict or raises ValueError."""
    L = d.get('league') if isinstance(d, dict) and d.get('format') == FMT_LEAGUE else d
    if not isinstance(L, dict) or 'teams' not in L or 'players' not in L: raise ValueError('That file is not a league (needs "teams" and "players").')
    if len(L['teams']) != 30: raise ValueError('GM Lab needs exactly 30 teams (found %d).' % len(L['teams']))
    for ab, t in L['teams'].items():
        for k in ('name', 'city', 'nick', 'color', 'players', 'starters', 'rotation', 'identity', 'coach_cfg', 'conf'):
            if k not in t: raise ValueError('Team %s is missing "%s".' % (ab, k))
        if not (5 <= len(t['players']) <= 25): raise ValueError('Team %s needs 5-25 players.' % ab)
        for pid in t['players']:
            p = L['players'].get(pid)
            if not p: raise ValueError('Team %s lists unknown player %s.' % (ab, pid))
            for k in ('name', 'pos', 'ratings', 'tend', 'ovr', 'age', 'ht', 'wt', 'num'):
                if k not in p: raise ValueError('Player %s is missing "%s".' % (pid, k))
            p['team'] = ab
    return L

# ======================================================================= career
STAR_OVR = 76

class Career:
    def __init__(self):
        self.slot = None; self.L = None; self.S = None; self.my = None; self.max_seasons = 10; self.idx = 1; self.phase = 'season'; self.seed = 1
        self.hist = []; self.draft = None; self.log = []; self.created = now(); self.reloc = []; self.edits = 0
        self.trades = []; self.mle_used = False; self.fa_week = 0; self.cpu_mle = []; self.cpu_trades = []; self.cpu_wk = -1
        self.owner = None; self.scout_pts = F.SCOUT_PTS

    # ---- paths
    def path(self): return os.path.join(SAVE_DIR, 'gm_slot%d.json' % self.slot)
    def spath(self): return os.path.join(SAVE_DIR, 'gm_slot%d_season.json' % self.slot)
    @staticmethod
    def exists(slot): return os.path.exists(os.path.join(SAVE_DIR, 'gm_slot%d.json' % slot))

    @classmethod
    def create(cls, slot, base_league, my, seasons=10, seed=None, custom=False):
        c = cls(); c.slot = slot; c.my = my; c.max_seasons = int(clamp(int(seasons), 1, MAX_SEASONS)); c.seed = seed if seed is not None else random.randint(1, 10 ** 6)
        L = copy.deepcopy(base_league)
        if my not in L['teams']: raise ValueError('Unknown team.')
        rng = random.Random(c.seed); prepare_league(L, rng); F.seed_options(L, random.Random(c.seed + 5)); c.L = L
        L['prospects'] = gen_class(L, random.Random(c.seed * 7 + 1))
        c.S = Season(L, c.seed * 1000 + 1, 82, my, c.spath(), asb=True); c.news('Career started with the %s.' % L['teams'][my]['name']); F.new_owner(c); c.save(); return c

    def label(self): return label(self.idx)
    def cidx(self):
        """the season number that the contracts' first salary belongs to (offseason: the upcoming season)."""
        return self.idx + (1 if self.phase in ('draft', 'fa') else 0)
    def migrate(self):
        """saves from before contracts existed get contracts, a pick ledger and cap settings on load."""
        L = self.L
        if 'picks' not in L and any(not (p.get('ctr') or {}).get('s') for t in L['teams'].values() for p in (L['players'][i] for i in t['players'])):
            cap.init_contracts(L, random.Random(self.seed + 17), self.cidx())
        for t in L['teams'].values(): t.setdefault('dead', [])
        L['meta']['usage'] = True
        TR.ensure_picks(L, self.idx)
        if not L.get('opt_seeded') and any((p.get('ctr') or {}).get('s') for p in L['players'].values()): F.seed_options(L, random.Random(self.seed + 5))
        if not self.owner: F.new_owner(self)
    def news(self, msg): self.log.append(dict(t=now(), idx=self.idx, msg=msg)); self.log = self.log[-80:]

    # ---- persistence
    def save(self):
        os.makedirs(SAVE_DIR, exist_ok=True)
        d = dict(v=1, slot=self.slot, my=self.my, max=self.max_seasons, idx=self.idx, phase=self.phase, seed=self.seed, hist=self.hist, draft=self.draft, log=self.log, created=self.created,
                 reloc=self.reloc, edits=self.edits, trades=self.trades, mle_used=self.mle_used, fa_week=self.fa_week, cpu_mle=self.cpu_mle, cpu_trades=self.cpu_trades, cpu_wk=self.cpu_wk, owner=self.owner, comm=getattr(self, 'comm', None), scout_pts=self.scout_pts, league=self.L, saved=now())
        tmp = self.path() + '.tmp'; json.dump(d, open(tmp, 'w')); os.replace(tmp, self.path())
        if self.S: self.S.path = self.spath(); self.S.save()
    @classmethod
    def load(cls, slot):
        d = json.load(open(os.path.join(SAVE_DIR, 'gm_slot%d.json' % slot))); c = cls(); c.slot = slot
        c.my, c.max_seasons, c.idx, c.phase, c.seed, c.hist, c.draft, c.log, c.created, c.reloc, c.edits, c.L = (d['my'], d['max'], d['idx'], d['phase'], d['seed'], d['hist'], d['draft'], d['log'], d['created'], d.get('reloc', []), d.get('edits', 0), d['league'])
        c.trades, c.mle_used, c.fa_week, c.cpu_mle = d.get('trades', []), d.get('mle_used', False), d.get('fa_week', 0), d.get('cpu_mle', []); c.cpu_trades, c.cpu_wk = d.get('cpu_trades', []), d.get('cpu_wk', -1); c.owner, c.scout_pts = d.get('owner'), d.get('scout_pts', F.SCOUT_PTS); c.comm = d.get('comm')
        sp0 = c.spath(); c.S = None; c.migrate()
        sp = c.spath()
        c.S = Season.load(c.L, sp) if os.path.exists(sp) and c.phase == 'season' else (Season(c.L, c.seed * 1000 + c.idx, 82, c.my, sp, asb=True) if c.phase == 'season' else Season.load(c.L, sp) if os.path.exists(sp) else None)
        return c
    def delete(self):
        for p in (self.path(), self.spath()):
            try: os.remove(p)
            except OSError: pass
    @classmethod
    def summaries(cls):
        out = []
        for s in SLOTS:
            if not cls.exists(s): out.append(dict(slot=s, empty=True)); continue
            try:
                d = json.load(open(os.path.join(SAVE_DIR, 'gm_slot%d.json' % s))); t = d['league']['teams'][d['my']]
                out.append(dict(slot=s, empty=False, team=d['my'], name=t['name'], color=t['color'], idx=d['idx'], max=d['max'], season=label(d['idx']), phase=d['phase'], saved=d.get('saved'), titles=sum(1 for h in d['hist'] if h.get('champ_fid') == t.get('fid')), seasons_played=len(d['hist'])))
            except Exception: out.append(dict(slot=s, empty=False, broken=True))
        return out

    # ---- state
    def state(self):
        L, S = self.L, self.S; t = L['teams'][self.my]
        out = dict(slot=self.slot, my=self.my, name=t['name'], color=t['color'], idx=self.idx, max=self.max_seasons, season=self.label(), phase=self.phase, titles=sum(1 for h in self.hist if h.get('champ_fid') == t.get('fid')),
                   seasons_played=len(self.hist), reloc=self.reloc, log=self.log[-12:], talent=talent_index(L), roster=len(t['players']), roster_min=ROSTER_MIN, roster_max=ROSTER_MAX, prospects=len(L.get('prospects', [])), fa=len(L.get('fa', [])))
        if S and self.phase == 'season':
            out.update(season_phase=S.phase, season_done=S.complete(), status=S.my_status() if hasattr(S, 'my_status') else '', day=S.day, days=len(S.sched), record='%d-%d' % (S.rec[self.my]['w'], S.rec[self.my]['l']))
        from . import commish as COM
        out['comm'] = dict(lock=COM.ensure(self)['lock'], spectate=self.comm['spectate'])
        out['can_offseason'] = bool(self.phase == 'season' and S and S.complete())
        ok, why, dl = TR.window(self)
        out['fin'] = cap.status(L, self.my, self.cidx()); out['trade_open'] = ok; out['trade_note'] = why; out['trade_deadline_day'] = dl; out['mle_used'] = self.mle_used; out['fa_week'] = self.fa_week
        out['final'] = self.phase == 'complete'
        out['owner'] = F.owner_view(self); out['scout_pts'] = self.scout_pts; out['opts_pending'] = len(F.pending_options(self)) if self.phase in ('draft', 'fa') else 0
        out['divs'] = L['divs']
        return out

    # ---- end of season -> offseason
    def finish_season(self):
        S, L = self.S, self.L; lab = self.label(); A = S.awards(); reach = {}
        for s in S.series:
            for tm in (s['hi'], s['lo']): reach[tm] = max(reach.get(tm, 0), s['round'])
        if S.champion: reach[S.champion] = 5
        awards = {k: A[k] for k in A if k in ('MVP', 'DPOY', 'ROY', '6MOY')}
        pn = lambda v: (v.get('name') if isinstance(v, dict) else (L['players'][v]['name'] if v in L['players'] else '?'))
        teams = {ab: [r['w'], r['l'], reach.get(ab, 0)] for ab, r in S.rec.items()}
        entry = dict(idx=self.idx, label=lab, champ=S.champion, champ_fid=(L['teams'][S.champion].get('fid') if S.champion else None), my_fid=L['teams'][self.my].get('fid'), champ_name=L['teams'][S.champion]['name'] if S.champion else None, finals_mvp=(pn(S.finals_mvp) if S.finals_mvp else None),
                     teams=teams, mine=dict(team=self.my, w=S.rec[self.my]['w'], l=S.rec[self.my]['l'], result=S.my_status()), awards=self._award_names(A), names={ab: L['teams'][ab]['name'] for ab in L['teams']})
        ln = cap.lines(L, self.idx); bills = {}; floor_pay = {}
        for ab in L['teams']:
            pay = cap.payroll(L, ab); bills[ab] = cap.tax_bill(L, pay, self.idx)
            if pay < ln['floor']: floor_pay[ab] = round(ln['floor'] - pay, 1)
        entry['tax'] = {k: v for k, v in bills.items() if v > 0}; entry['mine']['payroll'] = cap.payroll(L, self.my); entry['mine']['tax'] = bills.get(self.my, 0.0)
        entry['cap'] = ln; entry['floor_pay'] = floor_pay
        if bills.get(self.my): self.news('%s: you paid %.1fM in luxury tax.' % (lab, bills[self.my]))
        F.owner_review(self, entry, reach)
        try: entry['wrap'] = self.build_wrap(A, entry)
        except Exception as ex: entry['wrap'] = None; self.news('Season wrap-up could not be built (%s).' % ex)
        self.hist.append(entry)
        for h_ in self.hist[:-12]: h_.pop('wrap', None)                  # keep full wrap-ups for the last 12 seasons so long saves stay small
        for pid, st in S.pst.items():                    # career stat lines
            p = L['players'].get(pid)
            if not p or not st.get('gp'): continue
            gp = st['gp']; fga = st.get('fga', 0) or 1; fta = st.get('fta', 0) or 1; tpa = st.get('tpa', 0) or 1
            ln_ = self._line(st) or {}; po_ = self._line(S.pst_po.get(pid, {})) if S.pst_po.get(pid, {}).get('gp') else None
            p.setdefault('hist', []).append([lab, p['team'], gp, round(st.get('sec', 0) / 60.0 / gp, 1), round(st['pts'] / gp, 1), round((st['orb'] + st['drb']) / gp, 1), round(st['ast'] / gp, 1), round(st['stl'] / gp, 1), round(st['blk'] / gp, 1), round(st['tov'] / gp, 1),
                                         round(100.0 * st['fgm'] / fga, 1), round(100.0 * st['tpm'] / tpa, 1), round(100.0 * st['ftm'] / fta, 1), p['ovr'],
                                         ln_.get('ts'), ln_.get('efg'), ln_.get('pm'), ([po_['gp'], po_['pts'], po_['reb'], po_['ast'], po_['ts']] if po_ else None), p.get('age'), ln_.get('fga')])
        for k, v in entry['awards'].items():
            for ln in v:
                if ln.get('pid') in L['players']: L['players'][ln['pid']].setdefault('honors', []).append('%s %s' % (lab, k))
        w_ = entry.get('wrap') or {}; names_ = ['First Team', 'Second Team', 'Third Team']
        def hon(pid, txt):
            q = L['players'].get(pid)
            if q: q.setdefault('honors', []).append('%s %s' % (lab, txt))
        for k, ts in (w_.get('teams') or {}).items():
            for ti, t in enumerate(ts):
                for r in t: hon(r['pid'], '%s %s' % (k, names_[ti]))
        if getattr(S, 'asg', None):
            from . import allstar
            for pid_, txt_ in allstar.honors(S.asg): hon(pid_, txt_)
        if w_.get('finals_mvp'): hon(w_['finals_mvp']['pid'], 'Finals MVP')
        if S.champion:
            for pid in L['teams'][S.champion]['players']:
                if S.pst.get(pid, {}).get('gp'): hon(pid, 'NBA Champion')
        for cat, ttl in (('Points', 'Scoring title'), ('Rebounds', 'Rebounding title'), ('Assists', 'Assists title'), ('Steals', 'Steals title'), ('Blocks', 'Blocks title')):
            if (w_.get('leaders') or {}).get(cat): hon(w_['leaders'][cat][0]['pid'], ttl)
        self.news('%s: %s win the title.' % (lab, entry['champ_name'])); return entry

    # ---- the season wrap-up screen
    @staticmethod
    def _line(st):
        """per-game line and shooting splits from raw season totals."""
        gp = st.get('gp') or 0
        if not gp: return None
        fga, fta, tpa = st.get('fga', 0), st.get('fta', 0), st.get('tpa', 0); mp = st.get('sec', 0) / 60.0
        pct = lambda a, b: round(100.0 * a / b, 1) if b else 0.0
        return dict(gp=gp, min=round(mp / gp, 1), pts=round(st['pts'] / gp, 1), reb=round((st['orb'] + st['drb']) / gp, 1), ast=round(st['ast'] / gp, 1), stl=round(st['stl'] / gp, 1), blk=round(st['blk'] / gp, 1), tov=round(st['tov'] / gp, 1),
                    fg=pct(st['fgm'], fga), tp=pct(st['tpm'], tpa), ft=pct(st['ftm'], fta), ts=pct(st['pts'], 2 * (fga + .44 * fta)), efg=pct(st['fgm'] + .5 * st['tpm'], fga), fga=round(fga / gp, 1), tpa=round(tpa / gp, 1), fta=round(fta / gp, 1),
                    pm=round(st.get('pm', 0) / gp, 1), per36=round(st['pts'] * 36.0 / mp, 1) if mp else 0.0)

    def _wl(self, pid, score=None):
        S, L = self.S, self.L; p = L['players'].get(pid)
        if not p or pid not in S.pst: return None
        d = dict(pid=pid, name=p['name'], team=p['team'], pos=p['pos'], age=p.get('age'), ovr=p['ovr'], rookie=bool(p.get('rookie'))); d.update(self._line(S.pst[pid]) or {})
        if score is not None: d['score'] = round(score, 1)
        return d

    def build_wrap(self, A, entry):
        S, L = self.S, self.L; w = {}
        ev = lambda rows: [x for x in (self._wl(r['pid'], r.get('score')) for r in rows) if x]
        w['awards'] = {k: ev(A[k]) for k in ('MVP', 'DPOY', 'ROY', '6MOY') if isinstance(A.get(k), list)}
        w['teams'] = {k: [ev(t) for t in A[k][:3 if k == 'All-NBA' else 2]] for k in ('All-NBA', 'All-Defense', 'All-Rookie') if isinstance(A.get(k), list)}
        cs = S.candidates(); lead = {}
        def top(name, key, pool, n=6, rev=True):
            rows = sorted(pool, key=lambda r: -r[key] if rev else r[key])[:n]; lead[name] = [dict(pid=r['pid'], name=r['name'], team=r['team'], v=r[key], gp=r['gp'], pts=r['pts'], reb=r['reb'], ast=r['ast']) for r in rows]
        lines = [x for x in (self._wl(pid) for pid, _, _ in cs) if x]
        top('Points', 'pts', lines); top('Rebounds', 'reb', lines); top('Assists', 'ast', lines); top('Steals', 'stl', lines); top('Blocks', 'blk', lines)
        top('True shooting %', 'ts', [r for r in lines if r['fga'] + r['fta'] * .44 >= 8]); top('3-point %', 'tp', [r for r in lines if r['tpa'] >= 3.0]); top('Free throw %', 'ft', [r for r in lines if r['fta'] >= 3.0]); top('Plus / minus', 'pm', [r for r in lines if r['min'] >= 24])
        w['leaders'] = lead
        fm = S.finals_mvp
        if fm and fm.get('pid') in L['players']:
            po = self._line(S.pst_po.get(fm['pid'], {})) or {}; fin = self._line(S.pst_fin.get(fm['pid'], {})) or {}
            w['finals_mvp'] = dict(pid=fm['pid'], name=fm['name'], team=fm['team'], playoffs=po, finals=fin)
        rounds = {}
        for sr in S.series:
            rounds.setdefault(sr['round'], []).append(dict(conf=sr['conf'], hi=sr['hi'], lo=sr['lo'], hw=sr['wins'].get(sr['hi'], 0), lw=sr['wins'].get(sr['lo'], 0), winner=sr['winner']))
        w['playoffs'] = [dict(round=r, name={1: 'First round', 2: 'Conference semifinals', 3: 'Conference finals', 4: 'Finals'}.get(r, 'Round %d' % r), series=v) for r, v in sorted(rounds.items())]
        recs = sorted(S.rec.items(), key=lambda kv: -(kv[1]['w'] / max(1, kv[1]['w'] + kv[1]['l'])))
        gm = lambda r: max(1, r['w'] + r['l'])
        w['teams_rank'] = dict(best=[dict(team=a, w=r['w'], l=r['l']) for a, r in recs[:5]], worst=[dict(team=a, w=r['w'], l=r['l']) for a, r in recs[-3:]],
                               offense=[dict(team=a, v=round(r['pf'] / gm(r), 1)) for a, r in sorted(S.rec.items(), key=lambda kv: -kv[1]['pf'] / gm(kv[1]))[:3]], defense=[dict(team=a, v=round(r['pa'] / gm(r), 1)) for a, r in sorted(S.rec.items(), key=lambda kv: kv[1]['pa'] / gm(kv[1]))[:3]])
        mine = [x for x in (self._wl(i) for i in L['teams'][self.my]['players']) if x]; mine.sort(key=lambda r: -(r.get('pts') or 0))
        honors = []
        for k, v in w['awards'].items():
            for i, r in enumerate(v[:1]):
                if r['team'] == self.my: honors.append('%s winner: %s' % (k, r['name']))
        for k, ts in w['teams'].items():
            for ti, t in enumerate(ts):
                for r in t:
                    if r['team'] == self.my: honors.append('%s %s: %s' % (k, ['First Team', 'Second Team', 'Third Team'][ti], r['name']))
        w['mine'] = dict(team=self.my, players=mine, honors=honors)
        return w

    def wrap(self, idx):
        h = next((x for x in self.hist if x['idx'] == idx), None)
        if not h or not h.get('wrap'): raise ValueError('No wrap-up for that season.')
        return dict(entry={k: v for k, v in h.items() if k != 'wrap'}, wrap=h['wrap'])

    def _award_names(self, A):
        out = {}
        for k in ('MVP', 'DPOY', 'ROY', '6MOY'):
            v = A.get(k)
            if isinstance(v, list) and v: out[k] = [dict(pid=v[0].get('pid'), name=v[0].get('name'), team=v[0].get('team'))] if isinstance(v[0], dict) else []
            elif isinstance(v, dict): out[k] = [dict(pid=v.get('pid'), name=v.get('name'), team=v.get('team'))]
        return out

    def begin_offseason(self, rng=None):
        if self.phase != 'season' or not self.S or not self.S.complete(): raise ValueError('The season is not over yet.')
        L = self.L; rng = rng or random.Random(self.seed * 31 + self.idx)
        entry = self.finish_season()
        if self.idx >= self.max_seasons:
            self.phase = 'complete'; self.news('Career complete after %d seasons.' % self.idx); self.save(); return dict(final=True, entry=entry)
        prog = self.progress_players(rng)
        if entry.get('wrap'): entry['wrap']['movers'] = prog.get('movers', []); entry['wrap']['retired'] = prog.get('retired', 0)
        self.phase = 'draft'; self.mle_used = False; self.fa_week = 0; self.cpu_mle = []; prog['contracts'] = self.tick_contracts(rng); TR.ensure_picks(L, self.idx); self.start_draft(rng); self.save()
        return dict(final=False, entry=entry, progression=prog)

    # ---- progression & retirement
    def progress_players(self, rng):
        L = self.L; slopes = L['meta']['slopes']; moved = []; retired = []
        anchor = clamp((L['meta']['talent'] - talent_index(L)) * .35, -1.2, 1.2)        # keeps league talent from drifting over 80 seasons
        everyone = list(L['players'].values()) + L.get('fa', [])
        for p in everyone:
            old = p['ovr']; age = (p.get('age') or 25) + 1; p['age'] = age; pot = p.get('pot', old)
            base = {19: 3.4, 20: 2.9, 21: 2.4, 22: 1.8, 23: 1.2, 24: .7, 25: .3, 26: 0.0, 27: -.2, 28: -.5, 29: -.9, 30: -1.3, 31: -1.8, 32: -2.3, 33: -2.8}.get(age, 3.4 if age < 19 else -3.3)
            d = base + (pot - old) * .10 * (age <= 25) + p.get('dev', 0) * .8 + rng.gauss(0, 1.5 + .4 * (age < 24)) + anchor
            if old > 84: d -= (old - 84) * .12
            if old < 48 and age < 29: d += (48 - old) * .05
            new = int(clamp(round(old + d), 35, 99)); real = new - old
            for k, v in p['ratings'].items():
                dr = slopes.get(k, .5) * real + rng.gauss(0, .9)
                if k in ATH and age >= 27: dr -= (age - 26) * .28
                elif k in MENTAL and age <= 31: dr += .25
                p['ratings'][k] = int(clamp(round(v + dr), 25, 99))
            if real: p['tend']['fga36'] = round(clamp(p['tend']['fga36'] * (1 + .008 * real), 4, 31), 1)
            p['ovr'] = new; p['pot'] = int(clamp(max(new, pot if age <= 25 else new), new, 99)); p['rookie'] = False
            if real >= 5 or real <= -5: moved.append((p['id'], p['name'], p['team'], old, new))
        for pid in list(L['players']):                                                     # retirements
            p = L['players'][pid]; age = p['age']
            pr = 0.0 if age < 33 else .09 * (age - 32) + max(0, 50 - p['ovr']) * .03
            if age >= 40: pr = 1.0
            if age < 33 and p['ovr'] < 42 and age >= 29: pr = .25
            if rng.random() < pr:
                tm = L['teams'].get(p['team'])
                if tm and pid in tm['players']: tm['players'].remove(pid)
                if p['ovr'] >= 62:
                    p['retired'] = True; L['retired'].append(dict(name=p['name'], age=age, ovr=p['ovr'], team=p['team'], year=label(self.idx), honors=len(p.get('honors', [])), p=dict(p)))
                    for r_ in L['retired'][:-60]: r_.pop('p', None)         # keep full cards only for the last 60 retirees
                retired.append(p['name']); del L['players'][pid]
        L['fa'] = [p for p in L['fa'] if not ((p['age'] >= 36) or (p['age'] >= 31 and p['ovr'] < 42))]
        L['retired'] = L['retired'][-200:]
        for t in L['teams'].values():
            t['starters'] = [i for i in t['starters'] if i in t['players']]; t['rotation'] = [i for i in t['rotation'] if i in t['players']]
        self.news('%d players retired; %d saw big rating changes.' % (len(retired), len(moved)))
        moved.sort(key=lambda m: -abs(m[4] - m[3])); return dict(retired=len(retired), movers=moved[:12])

    # ---- draft
    def standings_order(self):
        S = self.S; rec = {t: (r['w'] / max(1, r['w'] + r['l']), r['pf'] - r['pa']) for t, r in S.rec.items()}
        playoff = {tm for s in S.series for tm in (s['hi'], s['lo'])}
        return rec, playoff

    def start_draft(self, rng):
        L = self.L; rec, playoff = self.standings_order()
        worst = sorted([t for t in rec if t not in playoff], key=lambda t: rec[t])[:14]
        rest = sorted([t for t in rec if t in playoff or t not in worst], key=lambda t: rec[t])
        lot = list(worst); top = []; pool = list(range(len(worst)))
        for _ in range(4):
            w = [LOTTERY_ODDS[i] for i in pool]; i = rng.choices(pool, w)[0]; pool.remove(i); top.append(worst[i])
        order1 = top + [t for t in worst if t not in top] + [t for t in rest if t not in worst]
        order = order1 + sorted(rec, key=lambda t: rec[t])
        if not L.get('prospects') or len(L['prospects']) < 60: L['prospects'] = (L.get('prospects') or []) + gen_class(L, rng, 76 - len(L.get('prospects') or []))
        orig = order[:60]; fk = TR.fid_key(L); own = {(pk['rd'], pk['orig']): fk.get(pk['own']) for pk in L.get('picks', []) if pk['y'] == self.idx}
        owners = [own.get((1 if i < 30 else 2, L['teams'][t]['fid']), t) or t for i, t in enumerate(orig)]
        self.draft = dict(order=owners, orig=orig, pos=0, picks=[], lottery=dict(teams=lot, top4=top, odds=LOTTERY_ODDS[:len(lot)]), done=False)

    def best_available(self, team, rng):
        L = self.L; ps = L['prospects']
        if team == self.my: return max(ps, key=lambda p: F.scout_est(p))['id']
        return max(ps, key=lambda p: scout(p) + rng.gauss(0, 2.2))['id']

    def on_clock(self): d = self.draft; return None if not d or d['done'] else d['order'][d['pos']]
    def make_pick(self, pid):
        d = self.draft; L = self.L; tm = self.on_clock()
        p = next((q for q in L['prospects'] if q['id'] == pid), None)
        if not p: raise ValueError('That prospect is not available.')
        L['prospects'].remove(p); n = d['pos'] + 1; p['team'] = tm; p['rookie'] = True; p['mpg'] = 0; p['g'] = 0
        used = {q['num'] for q in (L['players'][i] for i in L['teams'][tm]['players'])}
        p['num'] = next((str(x) for x in list(range(0, 100)) if str(x) not in used and x not in (0,)) , '0') if p['num'] in used or p['num'] == '0' else p['num']
        p['cal'] = nearest_cal(L, p); p['stats_src'] = 'drafted %s #%d' % (label(self.idx), n); p['tmin'] = 0.0; p['ctr'] = cap.rookie_scale(L, self.cidx(), n); p['askm'] = 1.0
        L['players'][p['id']] = p; L['teams'][tm]['players'].append(p['id'])
        d['picks'].append(dict(n=n, rd=1 if n <= 30 else 2, team=tm, orig=d['orig'][n - 1], pid=p['id'], name=p['name'], pos=p['pos'], ovr=p['ovr'], pot=p['pot'], age=p['age'])); d['pos'] += 1
        if d['pos'] >= len(d['order']): self.finish_draft()
        return d['picks'][-1]

    def sim_draft(self, to='mine', rng=None):
        rng = rng or random.Random(self.seed * 77 + self.idx + (self.draft['pos'] if self.draft else 0)); made = []
        while self.draft and not self.draft['done']:
            tm = self.on_clock()
            if to == 'mine' and tm == self.my: break
            made.append(self.make_pick(self.best_available(tm, rng)))
        return made

    def finish_draft(self):
        d = self.draft; L = self.L
        d['done'] = True; left = L['prospects']
        for p in left: p['team'] = None; p['status'] = 'active'; p['rookie'] = False; p['stats_src'] = 'undrafted %s' % label(self.idx)
        L['fa'] = (L.get('fa') or []) + [q for q in left if q['ovr'] >= 36]; L['prospects'] = []
        L['fa'].sort(key=lambda p: -value(p)); L['fa'] = L['fa'][:140]
        L['picks'] = [pk for pk in L.get('picks', []) if pk['y'] != self.idx]
        for ab in L['teams']:
            if ab != self.my: self.cpu_trim(ab)
        self.fa_week = 0; self.news('The %s draft is complete. Free agency is open.' % label(self.idx)); self.phase = 'fa'

    # ---- roster management
    def ensure_fa(self, n, rng):
        L = self.L; names = Names(L, rng)
        while len(L['fa']) < n:
            p = gen_prospect(L, rng, names, rng.uniform(38, 46), age=rng.randint(22, 27), pot=None); p['pot'] = p['ovr']; p['id'] = 'FA_' + p['id'][3:]; p['rookie'] = False; p['stats_src'] = 'free agent'
            p['cal'] = nearest_cal(L, p); p['ctr'] = None; L['fa'].append(p)

    # ---- contracts
    def tick_contracts(self, rng):
        """a season is over: one year comes off every contract.  Expired players hit free agency (yours keep Bird rights); CPU teams re-sign some."""
        L = self.L; mk = cap.Market(L, self.cidx()); mine = []; resigned = 0; released = 0
        for ab, t in L['teams'].items():
            for d in t.get('dead', []):
                if d.get('s'): d['s'].pop(0)
            t['dead'] = [d for d in t.get('dead', []) if d.get('s')]
            top8 = {q['id'] for q in sorted((L['players'][i] for i in t['players']), key=lambda q: -q['ovr'])[:8]}
            for pid in list(t['players']):
                p = L['players'][pid]; c = p.get('ctr')
                if c and c.get('s'): c['s'].pop(0)
                if c and c.get('s') and c.get('opt') and F.option_step(self, ab, pid, p, c, mk, rng) == 'out': c['s'] = []
                if c and c.get('s'): continue
                if ab == self.my:                                                     # your expiring players: Bird rights until someone else signs them
                    self.release(pid, bird=t['fid']); mine.append(pid); continue
                ask = mk.ask(p); pay = cap.payroll(L, ab); ln = mk.ln
                prob = .92 if (pid in top8 and p['ovr'] >= 56) else .5 if p['ovr'] >= 50 else .15
                if pay + ask > ln['tax'] and pid not in top8: prob = 0.0
                if pay + ask > ln['apron1']: prob = 0.0                                  # CPU front offices never re-sign past the first apron
                if p.get('age', 25) >= 35: prob *= .3
                if rng.random() < prob:
                    p['ctr'] = cap.make_ctr(ask, cap.years_pref(p), .08); p['lock'] = self.idx; resigned += 1
                else: self.release(pid); released += 1
        L['fa'].sort(key=lambda q: (not q.get('bird'), -value(q))); L['fa'] = L['fa'][:160]
        self.news('Contracts expire: %d of your players are free agents with Bird rights.' % len(mine))
        return dict(mine=mine, cpu_resigned=resigned, cpu_released=released)

    def release(self, pid, bird=None):
        """take a player off a roster with no dead money (expired contract, import swap)."""
        L = self.L; p = L['players'].pop(pid); tm = L['teams'][p['team']]; tm['players'].remove(pid)
        for k in ('starters', 'rotation'):
            if pid in tm[k]: tm[k].remove(pid)
        p['ctr'] = None; p['team'] = None; p['tmin'] = 0.0; p.pop('lock', None); p['askm'] = 1.0; F.traded_away(p)
        if bird: p['bird'] = bird
        else: p.pop('bird', None)
        if self.S: self.S.out.pop(pid, None)
        L['fa'].append(p); return p

    def roster_move_ok(self):
        if self.phase in ('draft', 'fa'): return
        if self.phase == 'season' and self.S and self.S.phase == 'regular': return
        raise ValueError('Roster moves are closed during the playoffs.')

    def cut(self, pid, dead=True):
        """waive: the player goes to free agency but his guaranteed money stays on the books."""
        L = self.L; p = L['players'][pid]; tm = L['teams'][p['team']]; c = p.get('ctr')
        if dead and c and c.get('s'): tm.setdefault('dead', []).append(dict(name=p['name'], s=list(c['s'])))
        self.release(pid)
        L['fa'].sort(key=lambda q: -value(q)); L['fa'] = L['fa'][:160]; return p

    def fa_ask(self, p, mk=None):
        return (mk or cap.Market(self.L, self.cidx())).ask(p)

    def sign(self, pid, ab, yrs=None, cpu=False, sal=None):
        L = self.L; p = next((q for q in L['fa'] if q['id'] == pid), None)
        if not p: raise ValueError('That free agent is gone.')
        tm = L['teams'][ab]
        if len(tm['players']) >= ROSTER_MAX: raise ValueError('Roster is full (%d). Waive someone first.' % ROSTER_MAX)
        cx = self.cidx(); sal = sal if sal is not None else cap.Market(L, cx).ask(p); bird = p.get('bird') == tm['fid']
        if not cpu:
            self.roster_move_ok()
            if not bird and self.phase == 'draft': raise ValueError('Free agency opens after the draft. (You can re-sign your own free agents now.)')
            how, note = cap.sign_how(L, cx, ab, sal, bird, self.mle_used)
            if not how: raise ValueError(note)
            yrs = int(clamp(int(yrs or cap.years_pref(p)), 1, 5 if bird else 4))
            if how == 'min': yrs = min(yrs, 2)
            if how == 'mle': self.mle_used = True
        else: yrs = int(yrs or cap.years_pref(p))
        L['fa'].remove(p); p['team'] = ab; used = {L['players'][i]['num'] for i in tm['players']}
        if p['num'] in used or p['num'] in ('', '0'): p['num'] = next(str(x) for x in range(1, 100) if str(x) not in used)
        p['ctr'] = cap.make_ctr(sal, yrs, .08 if bird else cap.RAISE); p.pop('bird', None); p['askm'] = 1.0
        if self.phase in ('draft', 'fa'): p['lock'] = self.idx
        p['cal'] = p.get('cal') or nearest_cal(L, p); L['players'][pid] = p; tm['players'].append(pid)
        if self.phase == 'season' and ab == self.my: rebuild_rotation(L, ab, keep_starters=True)
        return p

    def fa_list(self):
        """the free-agent pool with asking prices and whether the user could sign each player right now."""
        L = self.L; cx = self.cidx(); mk = cap.Market(L, cx); t = L['teams'][self.my]; out = []
        for p in L['fa']:
            ask = mk.ask(p); bird = p.get('bird') == t['fid']
            how, note = cap.sign_how(L, cx, self.my, ask, bird, self.mle_used)
            if not bird and self.phase == 'draft': how, note = None, 'Free agency opens after the draft.'
            out.append(dict(p, ask=ask, yrs=cap.years_pref(p), bird=bird, how=how, note=note))
        out.sort(key=lambda q: (not q['bird'], -value(q))); return out

    def cpu_fa_week(self, rng=None):
        """one week of free agency for the 29 CPU teams: stars go to teams with room; unsigned players' asks cool off."""
        L = self.L; rng = rng or random.Random(self.seed * 53 + self.idx * 7 + self.fa_week); cx = self.cidx(); mk = cap.Market(L, cx); ln = mk.ln
        cpus = [ab for ab in L['teams'] if ab != self.my]; rng.shuffle(cpus); busy = set(); done = []
        for p in sorted(L['fa'], key=lambda q: -value(q))[:70]:
            if p['ovr'] < 44: continue
            ask = mk.ask(p); elig = []
            for ab in cpus:
                tm = L['teams'][ab]; n = len(tm['players'])
                if ab in busy or n >= CPU_MAX: continue
                pay = cap.payroll(L, ab); nth = sorted((L['players'][i]['ovr'] for i in tm['players']), reverse=True)
                helps = n < 13 or p['ovr'] >= (nth[8] if len(nth) > 8 else 0) - 1
                if not helps: continue
                if ask <= ln['min'] * 1.15: elig.append((0, ab, 'min'))
                elif pay + ask <= ln['cap']: elig.append((2, ab, 'cap', ln['cap'] - pay))
                elif ab not in self.cpu_mle and ask <= ln['mle'] and pay + ask <= min(ln['apron1'], ln['tax']): elig.append((1, ab, 'mle'))
            if not elig: continue
            best = max(elig, key=lambda e: (e[0], e[3] if len(e) > 3 else 0, rng.random()))
            if rng.random() < (.85 if p['ovr'] >= 65 else .6):
                ab = best[1]; busy.add(ab)
                if best[2] == 'mle': self.cpu_mle.append(ab)
                self.sign(p['id'], ab, yrs=cap.years_pref(p), cpu=True, sal=ask); done.append((p['name'], ab, p['ovr'], ask))
        for p in L['fa']: p['askm'] = max(.7, p.get('askm', 1.0) * .93)               # the market cools
        self.fa_week += 1
        big = [d for d in done if d[2] >= 60]
        for nm, ab, o, a in sorted(big, key=lambda d: -d[3])[:4]: self.news('FA: %s signs with %s (%.1fM).' % (nm, L['teams'][ab]['name'], a))
        return done

    def advance_fa(self):
        if self.phase != 'fa': raise ValueError('Free agency opens after the draft.')
        if self.fa_week >= 4: raise ValueError('The free-agent period is over.')
        r = self.cpu_fa_week(); self.cpu_trade_burst(rng=None, n=6)
        return r

    def cpu_trim(self, ab):
        L = self.L; tm = L['teams'][ab]
        while len(tm['players']) > CPU_MAX:
            worst = min((L['players'][i] for i in tm['players']), key=lambda p: value(p) - (6 if p.get('rookie') else 0)); self.cut(worst['id'])

    def cpu_fill(self, ab, rng=None):
        L = self.L; tm = L['teams'][ab]; rng = rng or random.Random(self.seed + hash(ab) % 997 + self.idx); self.ensure_fa(30, rng); cx = self.cidx(); mk = cap.Market(L, cx); ln = mk.ln
        while len(tm['players']) < CPU_MIN:
            have = [L['players'][i] for i in tm['players']]
            need = 'G' if sum(1 for p in have if p['pos'] in ('PG', 'SG')) < 4 else ('B' if sum(1 for p in have if p['pos'] in ('PF', 'C')) < 4 else None)
            cand = [p for p in L['fa'] if need is None or (p['pos'] in ('PG', 'SG')) == (need == 'G') or (need == 'B' and p['pos'] in ('PF', 'C'))] or L['fa']
            pay = cap.payroll(L, ab); ok = [p for p in cand if mk.ask(p) <= ln['min'] * 1.15 or pay + mk.ask(p) <= ln['cap']]
            pick = max(ok, key=value) if ok else min(cand, key=lambda p: mk.ask(p))
            self.sign(pick['id'], ab, yrs=1 if mk.ask(pick) <= ln['min'] * 1.15 else cap.years_pref(pick), cpu=True, sal=mk.ask(pick))
        rebuild_rotation(L, ab, keep_starters=False)

    def cpu_roster(self, ab, rng=None): self.cpu_trim(ab); self.cpu_fill(ab, rng)

    def validate_user_roster(self):
        n = len(self.L['teams'][self.my]['players'])
        if n > ROSTER_MAX: return 'Your roster has %d players; the maximum is %d. Waive %d.' % (n, ROSTER_MAX, n - ROSTER_MAX)
        if n < ROSTER_MIN: return 'Your roster has %d players; you need at least %d. Sign %d.' % (n, ROSTER_MIN, ROSTER_MIN - n)
        return None

    def start_next_season(self):
        if self.phase not in ('fa', 'draft'): raise ValueError('Not in the offseason.')
        if self.phase == 'draft' and not self.draft['done']: raise ValueError('Finish the draft first.')
        err = self.validate_user_roster()
        if err: raise ValueError(err)
        L = self.L
        while self.fa_week < 4: self.cpu_fa_week()
        for ab in L['teams']:
            if ab != self.my: self.cpu_trim(ab); self.cpu_fill(ab)
        for p in L['players'].values():
            if p.get('opt_pending'): p.pop('opt_pending'); (p.get('ctr') or {}).pop('opt', None)
        self.idx += 1
        for p in L['players'].values(): p.pop('lock', None)
        F.season_rollover(self)
        for ab in L['teams']:
            rebuild_rotation(L, ab, keep_starters=(ab == self.my))
            L['teams'][ab]['record'] = '0-0'
        for p in L['fa']: p['askm'] = 1.0
        TR.ensure_picks(L, self.idx)
        L['prospects'] = gen_class(L, random.Random(self.seed * 7 + self.idx)); self.draft = None; self.phase = 'season'; self.mle_used = False; self.fa_week = 0; self.cpu_mle = []; self.scout_pts = F.SCOUT_PTS; F.set_goals(self)
        self.S = Season(L, self.seed * 1000 + self.idx, 82, self.my, self.spath(), asb=True); self.news('%s season tips off.' % self.label()); self.save(); return self.state()

    # ---- CPU-to-CPU trades
    def cpu_trade_one(self, rng, slack=7.0):
        """two AI front offices swap players. Each side must pass the same valuation, cap and roster rules a trade with you does (the engine's 'me' is swapped to each team in turn)."""
        L = self.L; ok, why, _ = TR.window(self)
        if not ok: return None
        from . import commish as COM
        spec = COM.ensure(self)['spectate']
        others = [t for t in L['teams'] if spec or t != self.my]; me0 = self.my; blk = [i for i in COM.blocked_pids(self) if L['players'][i]['team'] != me0 or spec]
        try:
            for _ in range(45):
                a, b = rng.sample(others, 2)
                self.my = a; ctx = TR.Ctx(self)
                pool = sorted((L['players'][i] for i in L['teams'][a]['players'] if (L['players'][i].get('ctr') or {}).get('s') and L['players'][i]['ovr'] < STAR_OVR and not (L['players'][i].get('lock') and self.phase in ('draft', 'fa'))), key=lambda p: -p['ovr'])[2:10]
                if blk and rng.random() < .8:
                    bl = [L['players'][i] for i in blk if L['players'][i]['team'] == a and (L['players'][i].get('ctr') or {}).get('s')]
                    if bl: pool = bl
                if not pool: continue
                x = rng.choice(pool)
                r = TR.balance(self, b, [x['id']], [], ctx)
                if r['problems'] or not r['eval']['ok'] or not r['get'] or not r['give'] or len(r['give']) > 3 or len(r['get']) > 3: continue
                nr_, ns_ = r['eval']['you_receive'], r['eval']['you_send']
                if nr_ <= 0 or ns_ <= 0 or min(nr_, ns_) / max(nr_, ns_) < .5: continue          # both sides must be a fair swap on neutral values, not just pass the AI's own bias
                if any('|' not in k and L['players'][k]['ovr'] >= STAR_OVR and not L['players'][k].get('cblock') for k in r['give'] + r['get']): continue     # franchise players do not get moved between AI teams
                self.my = b; ctx2 = TR.Ctx(self)
                if TR.check(self, a, r['get'], r['give'], ctx2): continue
                ev = TR.evaluate(self, a, r['get'], r['give'], ctx2)
                if ev['gain'] < -slack: continue            # close is good enough: front offices do not need a surplus to make a swap
                gave = [TR.describe(ctx, i) for i in r['give']]; got = [TR.describe(ctx, i) for i in r['get']]; self.my = me0
                for src, dst, ids in ((a, b, r['give']), (b, a, r['get'])):
                    for pid in ids:
                        if '|' in pid:
                            y, rd, o = TR.parse_pick(pid); pk = next(p for p in L['picks'] if p['y'] == y and p['rd'] == rd and p['orig'] == o); pk['own'] = L['teams'][dst]['fid']; continue
                        p = L['players'][pid]; ts = L['teams'][src]; td = L['teams'][dst]; ts['players'].remove(pid)
                        for k in ('starters', 'rotation'):
                            if pid in ts[k]: ts[k].remove(pid)
                        used = {L['players'][i]['num'] for i in td['players']}
                        if p['num'] in used: p['num'] = next(str(n) for n in range(1, 100) if str(n) not in used)
                        p['team'] = dst; td['players'].append(pid); COM.clear_moved(p)
                for t in (a, b): rebuild_rotation(L, t, keep_starters=False)
                if self.phase == 'season':
                    self.cpu_fill(a); self.cpu_fill(b)
                rec = dict(season=self.label(), idx=self.idx, phase=self.phase, day=(self.S.day if self.phase == 'season' and self.S else None), date=None, cpu=True, mine=None, my_name=L['teams'][a]['name'], team=b, team_name=L['teams'][b]['name'], a=a, gave=gave, got=got)
                self.cpu_trades.append(rec); self.cpu_trades = self.cpu_trades[-80:]
                self.news('League trade: %s send %s to %s for %s.' % (L['teams'][a]['name'], ', '.join(gave), L['teams'][b]['name'], ', '.join(got)))
                return rec
        finally: self.my = me0
        return None

    def cpu_trade_burst(self, rng=None, n=2, force=False, slack=7.0):
        if not force and sum(1 for t in self.cpu_trades if t.get('idx') == self.idx) >= 40: return []
        rng = rng or random.Random(self.seed * 977 + self.idx * 31 + len(self.cpu_trades) + (self.S.day if self.S else 0))
        out = []
        for _ in range(n):
            if force or rng.random() < .92:
                r = self.cpu_trade_one(rng, slack)
                if r: out.append(r)
        return out

    def week_tick(self):
        """once per week in GM mode: AI-AI trades, your players' morale (and trade demands), the end of the trading block at the deadline."""
        from . import commish as COM
        if COM.locked(self): return []
        r = self.cpu_trade_tick(); F.morale_tick(self); F.block_tick(self); COM.deadline_clear(self); COM.weekly(self, random.Random(self.seed * 13 + (self.S.day if self.S else 0))); return r

    def cpu_trade_tick(self):
        """called as days pass: about one or two AI-AI trades a week until the deadline."""
        if self.phase != 'season' or not self.S or self.S.phase != 'regular': return []
        ok, why, dl = TR.window(self); out = []
        if ok and dl and self.S.day >= dl - 4 and self.L['meta'].get('dl_burst') != self.idx:
            # the deadline rush: contenders and sellers all move at once in the last days before the deadline
            self.L['meta']['dl_burst'] = self.idx; rng = random.Random(self.seed * 313 + self.idx * 7 + self.S.day)
            out += self.cpu_trade_burst(rng=rng, n=12, force=True, slack=12.0)
            if out: self.news('Trade deadline rush: %d trades around the league.' % len(out))
        wk = self.S.day // 7
        if wk == self.cpu_wk: return out
        self.cpu_wk = wk; return out + self.cpu_trade_burst(n=2)

    # ---- trades
    def trade_assets(self, ab):
        ctx = TR.Ctx(self); L = self.L; t = L['teams'][ab]; fk = TR.fid_key(L); players = []
        for i in t['players']:
            p = L['players'][i]; c = p.get('ctr') or {}
            players.append(dict(id=i, name=p['name'], pos=p['pos'], age=p['age'], ovr=p['ovr'], pot=p.get('pot', p['ovr']), s=c.get('s') or [], sal=cap.cur_sal(p), yrs=cap.yrs_left(p), val=round(TR.pval(ctx, p, 'mid'), 1),
                                locked=bool(p.get('lock') and self.phase in ('draft', 'fa')), rookie=bool(p.get('rookie'))))
        players.sort(key=lambda q: -q['val']); picks = []
        for pk in L.get('picks', []):
            if pk['own'] != t['fid']: continue
            ab_o = fk.get(pk['orig'], pk['orig']); locked = self.draft is not None and pk['y'] == self.idx
            picks.append(dict(id=TR.pick_id(pk['y'], pk['rd'], pk['orig']), year=FIRST_YEAR + pk['y'], rd=pk['rd'], orig=ab_o, orig_name=L['teams'][ab_o]['name'] if ab_o in L['teams'] else ab_o, own_orig=pk['orig'] == t['fid'],
                              slot=round(ctx.slot(pk)), val=round(TR.pkval(ctx, pk, 'mid'), 1), locked=locked))
        picks.sort(key=lambda q: (q['year'], q['rd'], q['slot']))
        return dict(abbr=ab, name=t['name'], color=t['color'], mode=ctx.mode[ab], fin=cap.status(L, ab, self.cidx()), players=players, picks=picks, roster=len(t['players']))

    def _trade_pay(self, ab, give, get):
        L = self.L; out_s = {}; in_s = {}
        for t_ab, send, recv in ((self.my, give, get), (ab, get, give)):
            out_s[t_ab] = sum(cap.cur_sal(L['players'][a]) for a in send if '|' not in a); in_s[t_ab] = sum(cap.cur_sal(L['players'][a]) for a in recv if '|' not in a)
        ln = cap.lines(L, self.cidx())
        return {t_ab: dict(before=cap.payroll(L, t_ab), after=round(cap.payroll(L, t_ab) - out_s[t_ab] + in_s[t_ab], 1), cap=ln['cap'], tax=ln['tax'], apron1=ln['apron1'], apron2=ln['apron2']) for t_ab in (self.my, ab)}

    def trade_eval(self, ab, give, get):
        ctx = TR.Ctx(self); problems = TR.check(self, ab, give, get, ctx); ev = TR.evaluate(self, ab, give, get, ctx) if not (set(give) | set(get)) == set() else None
        verdict = 'invalid' if problems else ('accept' if ev['ok'] else ('close' if ev['gain'] > TR.NEED - 12 else 'reject'))
        return dict(problems=problems, eval=ev, verdict=verdict, pay=self._trade_pay(ab, give, get) if not problems or True else None)

    def trade_do(self, ab, give, get):
        ctx = TR.Ctx(self); problems = TR.check(self, ab, give, get, ctx)
        if problems: raise ValueError(' '.join(problems))
        ev = TR.evaluate(self, ab, give, get, ctx)
        if not ev['ok']: raise ValueError('%s turned the offer down.' % self.L['teams'][ab]['name'])
        rec = TR.execute(self, ab, give, get); return rec

    def trade_balance(self, ab, give, get): return TR.balance(self, ab, give, get)
    def trade_offers(self, give): return TR.offers(self, give)

    # ---- editing
    def _find(self, pid):
        L = self.L
        if pid in L['players']: return L['players'][pid]
        for p in L.get('prospects', []) + L.get('fa', []):
            if p['id'] == pid: return p
        for r in L.get('retired', []):
            if r.get('p') and r['p'].get('id') == pid: return r['p']
        raise ValueError('Unknown player.')

    def edit_player(self, pid, f):
        p = self._find(pid); pros = any(q is p for q in self.L.get('prospects', []))
        if 'name' in f: p['name'] = clean_name(f['name'], p['name'])
        if 'num' in f and re.fullmatch(r'\d{1,2}', str(f['num'])): p['num'] = str(int(f['num']))
        if 'pos' in f and f['pos'] in POS: p['pos'] = f['pos']
        if 'ht' in f: p['ht'] = int(clamp(int(f['ht']), 60, 96))
        if 'wt' in f: p['wt'] = int(clamp(int(f['wt']), 120, 400))
        if 'origin' in f: p['origin'] = clean_name(f['origin'], p.get('origin', ''))
        if pros:
            sl = self.L['meta']['slopes']
            if 'age' in f: p['age'] = int(clamp(int(f['age']), 17, 30))
            if 'ratings' in f:
                dv = 0.0; den = sum(v * v for v in sl.values()) or 1.0
                for k, v in f['ratings'].items():
                    if k in p['ratings']:
                        nv = int(clamp(int(v), 25, 99)); dv += sl.get(k, .5) * (nv - p['ratings'][k]); p['ratings'][k] = nv
                if f.get('ratings'): p['ovr'] = int(clamp(round(p['ovr'] + dv / den * len(sl) * .55), 30, 99))
            if 'ovr' in f:
                new = int(clamp(int(f['ovr']), 30, 99)); d = new - p['ovr']
                for k in p['ratings']: p['ratings'][k] = int(clamp(round(p['ratings'][k] + sl.get(k, .5) * d), 25, 99))
                p['ovr'] = new
            if 'pot' in f: p['pot'] = int(clamp(int(f['pot']), p['ovr'], 99))
            p['pot'] = max(p['pot'], p['ovr']); p['role'] = role_for(p['ratings'], p['tend'], p['pos'])
        self.edits += 1; return p

    def edit_team(self, ab, f):
        t = self.L['teams'][ab]
        if 'nick' in f: n = clean_name(f['nick'], t['nick']); t['nick'] = n; t['name'] = '%s %s' % (t['city'], n)
        if 'color' in f and re.fullmatch(r'#[0-9A-Fa-f]{6}', str(f['color'])): t['color'] = f['color'].upper()
        if 'coach' in f: t['coach'] = clean_name(f['coach'], t['coach'])
        self.edits += 1; return t

    def add_prospect(self, rng=None):
        rng = rng or random.Random(time.time()); L = self.L
        p = gen_prospect(L, rng, Names(L, rng), rng.uniform(44, 58)); L['prospects'].append(p); return p
    def delete_prospect(self, pid):
        L = self.L; p = next((q for q in L['prospects'] if q['id'] == pid), None)
        if not p: raise ValueError('Unknown prospect.')
        L['prospects'].remove(p)
    def regen_class(self, rng=None):
        rng = rng or random.Random(time.time()); self.L['prospects'] = gen_class(self.L, rng); return self.L['prospects']

    # ---- import / export
    def export_roster(self, ab):
        L = self.L; t = L['teams'][ab]
        return dict(format=FMT_ROSTER, version=1, game='GM Lab', exported=now(), team={k: t[k] for k in ('abbr', 'name', 'city', 'nick', 'color', 'conf', 'coach', 'identity', 'coach_cfg') if k in t},
                    starters=t['starters'], players=[L['players'][i] for i in t['players']])
    def export_prospects(self): return dict(format=FMT_PROSPECTS, version=1, game='GM Lab', exported=now(), prospects=self.L['prospects'])
    def export_league(self): return dict(format=FMT_LEAGUE, version=1, game='GM Lab', exported=now(), league=self.L)

    @staticmethod
    def check_player(p):
        if not isinstance(p, dict): raise ValueError('Player entry is not an object.')
        for k in ('name', 'pos', 'ratings'):
            if k not in p: raise ValueError('Player missing "%s".' % k)
        if p['pos'] not in POS: raise ValueError('%s: position must be one of %s.' % (p.get('name'), '/'.join(POS)))
        if not isinstance(p['ratings'], dict) or not p['ratings']: raise ValueError('%s: ratings must be an object.' % p['name'])

    def import_roster(self, ab, data, mode='replace'):
        if not isinstance(data, dict) or data.get('format') != FMT_ROSTER: raise ValueError('This is not a GM Lab roster file.')
        ps = data.get('players') or []
        if not (1 <= len(ps) <= 30): raise ValueError('A roster file needs 1-30 players.')
        L = self.L; t = L['teams'][ab]; ref = next(iter(L['players'].values())); default_r = {k: 50 for k in ref['ratings']}; new = []
        for raw in ps:
            self.check_player(raw); p = copy.deepcopy(raw)
            R = dict(default_r); R.update({k: int(clamp(int(v), 25, 99)) for k, v in p['ratings'].items() if k in default_r}); p['ratings'] = R
            T = dict(ref['tend']); T.update({k: float(v) for k, v in (p.get('tend') or {}).items() if k in T}); p['tend'] = T
            p['name'] = clean_name(p['name']); p['age'] = int(clamp(int(p.get('age', 25)), 17, 45)); p['ht'] = int(clamp(int(p.get('ht', 78)), 60, 96)); p['wt'] = int(clamp(int(p.get('wt', 215)), 120, 400))
            p['ovr'] = int(clamp(int(p.get('ovr', 55)), 30, 99)); p['pot'] = int(clamp(int(p.get('pot', p['ovr'])), p['ovr'], 99)); p['num'] = str(p.get('num', '0'))[:2]
            p['status'] = 'active'; p['tw'] = bool(p.get('tw', False)); p.setdefault('role', role_for(R, T, p['pos'])); p.setdefault('hist', []); p.setdefault('honors', []); p['mpg'] = p.get('mpg', 0); p['g'] = p.get('g', 0) if p.get('line') else 0
            p['dev'] = p.get('dev', 0); p['rookie'] = bool(p.get('rookie', False)); p['team'] = ab; p['tmin'] = 0.0; p.setdefault('flags', []); p.setdefault('stats_src', 'imported')
            p['cal'] = p.get('cal') if isinstance(p.get('cal'), dict) and 'ug' in p['cal'] else None
            c = p.get('ctr'); p['ctr'] = dict(s=[round(float(x), 1) for x in c['s'][:6] if float(x) >= 0]) if isinstance(c, dict) and isinstance(c.get('s'), list) and c['s'] else None
            p.pop('lock', None); p.pop('bird', None); new.append(p)
        if mode == 'replace':
            for pid in list(t['players']): self.release(pid)
        elif len(t['players']) + len(new) > ROSTER_MAX: raise ValueError('That would put the roster over %d players.' % ROSTER_MAX)
        slug_used = set(L['players']) | {p['id'] for p in L['fa']}
        for p in new:
            base = '%s_%s' % (ab, slug(p['name'])); pid = base; k = 2
            while pid in slug_used: pid = '%s%d' % (base, k); k += 1
            slug_used.add(pid); p['id'] = pid; p['cal'] = p['cal'] or nearest_cal(L, p); L['players'][pid] = p; t['players'].append(pid)
        if isinstance(data.get('team'), dict) and mode == 'replace':
            c = data['team'].get('coach')
            if c: t['coach'] = clean_name(c, t['coach'])
        mk = cap.Market(L, self.cidx())
        for p in new:
            if not (p.get('ctr') or {}).get('s'): p['ctr'] = cap.make_ctr(mk.ask(p), cap.years_pref(p))
        t['starters'] = []; rebuild_rotation(L, ab); self.edits += 1; self.news('Imported %d players into the %s.' % (len(new), t['name'])); return len(new)

    def import_prospects(self, data):
        if not isinstance(data, dict) or data.get('format') != FMT_PROSPECTS: raise ValueError('This is not a GM Lab prospects file.')
        L = self.L; ref = next(iter(L['players'].values())); used = {p['id'] for p in L['prospects']} | set(L['players']); out = []; names = Names(L, random.Random(1))
        for raw in data.get('prospects') or []:
            self.check_player(raw); p = copy.deepcopy(raw); R = {k: 50 for k in ref['ratings']}; R.update({k: int(clamp(int(v), 25, 99)) for k, v in p['ratings'].items() if k in R}); p['ratings'] = R
            T = dict(ref['tend']); T.update({k: float(v) for k, v in (p.get('tend') or {}).items() if k in T}); p['tend'] = T
            p['name'] = clean_name(p['name']); p['age'] = int(clamp(int(p.get('age', 20)), 17, 30)); p['ht'] = int(clamp(int(p.get('ht', 78)), 60, 96)); p['wt'] = int(clamp(int(p.get('wt', 215)), 120, 400))
            p['ovr'] = int(clamp(int(p.get('ovr', 50)), 30, 99)); p['pot'] = int(clamp(int(p.get('pot', p['ovr'])), p['ovr'], 99)); p.update(team=None, num='0', status='active', mpg=0, g=0, rookie=True, tmin=0, tw=False)
            p.setdefault('role', role_for(R, T, p['pos'])); p.setdefault('origin', 'Unknown'); p.setdefault('hist', []); p.setdefault('honors', []); p.setdefault('flags', []); p.setdefault('dev', 0); p['stats_src'] = 'prospect'
            pid = p.get('id') if p.get('id', '').startswith('PR_') and p['id'] not in used else 'PR_%s_%04d' % (slug(p['name']), random.randint(0, 9999))
            used.add(pid); p['id'] = pid; out.append(p)
        if not (5 <= len(out) <= 150): raise ValueError('A prospects file needs 5-150 prospects.')
        self.L['prospects'] = out; self.edits += 1; return len(out)

    # ---- relocation (GM mode only; the user's own franchise, offseason only)
    def reloc_options(self):
        L = self.L; used = set(L['teams']); mine = L['teams'][self.my]
        mk = [dict(city=c, nick=n, abbr=a, color=col, lat=la, lon=lo) for c, n, a, col, la, lo in MARKETS if a not in used and c != mine['city']]
        for m in mk: m['suggest'] = self.suggest_div(m['lat'], m['lon'])
        return dict(allowed=self.phase in ('draft', 'fa') and self.idx < self.max_seasons, phase=self.phase, markets=mk, divs=L['divs'], current=dict(abbr=self.my, city=mine['city'], nick=mine['nick'], color=mine['color'], conf=mine['conf']))
    def suggest_div(self, lat, lon):
        L = self.L; d = sorted(((lat - CITY_XY.get(t, (39, -95))[0]) ** 2 + ((lon - CITY_XY.get(t, (39, -95))[1]) * .8) ** 2, t) for t in L['teams'] if t != self.my)[:4]
        div_of, _ = league_divs(L); cnt = {}
        for _, t in d: cnt[div_of[t]] = cnt.get(div_of[t], 0) + 1
        return max(cnt, key=cnt.get)

    def relocate(self, city, nick, abbr, color, division, lat=None, lon=None):
        if self.phase not in ('draft', 'fa'): raise ValueError('Franchises can only relocate in the offseason.')
        if self.idx >= self.max_seasons: raise ValueError('The career is over.')
        L = self.L; old = self.my; t = L['teams'][old]
        city = clean_name(city, ''); nick = clean_name(nick, ''); abbr = re.sub(r'[^A-Za-z]', '', str(abbr)).upper()
        if not city or not nick: raise ValueError('City and nickname are required.')
        if not (2 <= len(abbr) <= 4): raise ValueError('Abbreviation must be 2-4 letters.')
        if abbr != old and abbr in L['teams']: raise ValueError('The abbreviation %s is already used by another team.' % abbr)
        if division not in L['divs']: raise ValueError('Unknown division.')
        if not re.fullmatch(r'#[0-9A-Fa-f]{6}', str(color)): raise ValueError('Color must look like #C8102E.')
        div_of, _ = league_divs(L); swap = None
        if division != div_of[old]:                              # realign: swap with the closest-by-geography team in the destination division
            others = [x for x in L['divs'][division] if x != old]
            if lat is None: pick = sorted(others)[0]
            else:
                pick = max(others, key=lambda x: (lat - CITY_XY.get(x, (39, -95))[0]) ** 2 + (lon - CITY_XY.get(x, (39, -95))[1]) ** 2)
            swap = pick; L['divs'][div_of[old]] = [pick if x == old else x for x in L['divs'][div_of[old]]]
            L['divs'][division] = [old if x == pick else x for x in L['divs'][division]]
        # rename the franchise key everywhere
        t.update(city=city, nick=nick, name='%s %s' % (city, nick), color=color.upper(), abbr=abbr)
        if abbr != old:
            L['teams'][abbr] = L['teams'].pop(old)
            for p in L['players'].values():
                if p['team'] == old: p['team'] = abbr
            for d in L['divs']: L['divs'][d] = [abbr if x == old else x for x in L['divs'][d]]
            self.my = abbr
            if self.draft:                                   # keep the live draft board pointing at the renamed franchise
                sw = lambda x: abbr if x == old else x
                self.draft['order'] = [sw(x) for x in self.draft['order']]; self.draft['orig'] = [sw(x) for x in self.draft.get('orig', [])]; self.draft['lottery']['teams'] = [sw(x) for x in self.draft['lottery']['teams']]; self.draft['lottery']['top4'] = [sw(x) for x in self.draft['lottery']['top4']]
                for pk in self.draft['picks']: pk['team'] = sw(pk['team'])
        div_of, conf_of = league_divs(L); L['teams'][abbr]['conf'] = conf_of[abbr]
        if swap: L['teams'][swap]['conf'] = conf_of[swap]
        self.reloc.append(dict(season=self.label(), idx=self.idx, frm=old, to=abbr, city=city, nick=nick, division=division, swapped=swap)); self.edits += 1
        self.news('The franchise relocates: now the %s %s (%s).' % (city, nick, division)); return dict(my=self.my, swapped=swap)

    # ---- queries for the UI
    def roster_view(self, ab):
        L = self.L; t = L['teams'][ab]; out = []
        for i in t['players']:
            p = L['players'][i]; last = p['hist'][-1] if p.get('hist') else None; c = (p.get('ctr') or {}).get('s') or []
            out.append(dict(id=i, name=p['name'], num=p['num'], pos=p['pos'], ht=p['ht'], wt=p['wt'], age=p['age'], ovr=p['ovr'], pot=p.get('pot', p['ovr']), tmin=round(p.get('tmin', 0), 1), starter=i in t['starters'], rookie=p.get('rookie', False),
                            last=dict(gp=last[2], pts=last[4], reb=last[5], ast=last[6]) if last else None, status=p.get('status', 'active'), honors=len(p.get('honors', [])), role=p.get('role'), sal=c[0] if c else 0.0, yrs=len(c), s=c, locked=bool(p.get('lock') and self.phase in ('draft', 'fa')),
                            mood=(round(F.mood_of(p)) if ab == self.my else None), mood_label=(F.mood_label(F.mood_of(p)) if ab == self.my else None), block=bool(p.get('block')), demand=bool(p.get('demand')), dnp=p.get('dnp'), opt=(p.get('ctr') or {}).get('opt'), opt_pending=bool(p.get('opt_pending')), ext_idx=p.get('ext_idx')))
        out.sort(key=lambda p: (not p['starter'], -p['ovr']))
        return dict(abbr=ab, name=t['name'], city=t['city'], nick=t['nick'], color=t['color'], coach=t['coach'], conf=t['conf'], auto_rot=t.get('auto_rot', True), players=out, mine=ab == self.my, fin=cap.status(L, ab, self.cidx()), dead=t.get('dead', []))

    def set_lineup(self, starters=None, tmin=None, auto=None):
        L = self.L; t = L['teams'][self.my]
        if starters is not None:
            if len(set(starters)) != 5 or any(s not in t['players'] for s in starters): raise ValueError('Pick exactly five of your players as starters.')
            t['starters'] = list(starters)
        if auto is not None:
            t['auto_rot'] = bool(auto)
            if auto: t.pop('timeline', None)
        if tmin:
            t['auto_rot'] = False
            for pid, v in tmin.items():
                if pid in t['players']: L['players'][pid]['tmin'] = float(clamp(float(v), 0, 60))
        if t.get('auto_rot', True): rebuild_rotation(L, self.my, keep_starters=True)
        else:
            t['rotation'] = [p['id'] for p in sorted((L['players'][i] for i in t['players']), key=lambda p: (p['id'] not in t['starters'], -p.get('tmin', 0), -p['ovr']))]
            if (t.get('timeline') or {}).get('on'): self.build_timeline()          # minutes changed: the timeline follows suit

    # ---- strategy: usage + rotation timeline
    def build_timeline(self):
        L = self.L; t = L['teams'][self.my]
        ps = [dict(id=i, tmin=L['players'][i].get('tmin') or 0.0, pos=L['players'][i]['pos'], ovr=L['players'][i]['ovr']) for i in t['players'] if not str(L['players'][i].get('status', '')).startswith('out')]
        grid = TL.generate(ps, t['starters']); t['timeline'] = dict(on=True, grid=grid)
        self._timeline_minutes(grid)

    def _timeline_minutes(self, grid):
        L = self.L; t = L['teams'][self.my]; m = TL.minutes(grid)
        for i in t['players']: L['players'][i]['tmin'] = float(m.get(i, 0.0))

    def strategy(self):
        L = self.L; t = L['teams'][self.my]
        return dict(usage=USG.view(L, self.my), timeline=TL.view(L, self.my), auto_rot=t.get('auto_rot', True), starters=list(t['starters']),
                    players=[dict(id=i, name=L['players'][i]['name'], pos=L['players'][i]['pos'], ovr=L['players'][i]['ovr'], tmin=round(L['players'][i].get('tmin') or 0.0, 1), status=L['players'][i].get('status', 'active')) for i in sorted(t['players'], key=lambda i: -L['players'][i]['ovr'])])

    def set_usage(self, mode, opts=None):
        L = self.L; t = L['teams'][self.my]
        if mode == 'auto': t['usage'] = dict(mode='auto', opts=[])
        elif mode == 'manual':
            opts = [i for i in (opts or []) if i]
            if len(set(opts)) != len(opts): raise ValueError('Each scoring option has to be a different player.')
            if any(i not in t['players'] for i in opts): raise ValueError('Scoring options must be on your roster.')
            if not opts: raise ValueError('Pick at least your first option.')
            t['usage'] = dict(mode='manual', opts=opts[:3])
        else: raise ValueError('Unknown usage mode.')

    def set_timeline(self, on=None, grid=None, regenerate=False):
        L = self.L; t = L['teams'][self.my]
        if grid is not None:
            if len(grid) != TL.NB or any(len(set(b)) != 5 or any(i not in t['players'] for i in b) for b in grid): raise ValueError('Every block needs five different players from your roster.')
            t['timeline'] = dict(on=True, grid=[list(b) for b in grid]); t['auto_rot'] = False; t['starters'] = list(grid[0]); self._timeline_minutes(grid)
            t['rotation'] = [p['id'] for p in sorted((L['players'][i] for i in t['players']), key=lambda p: (p['id'] not in t['starters'], -p.get('tmin', 0), -p['ovr']))]
        elif regenerate or on:
            t['auto_rot'] = False; self.build_timeline()
        if on is False: t.pop('timeline', None)

    def history(self):
        L = self.L; champs = [dict(idx=h['idx'], has_wrap=bool(h.get('wrap')), label=h['label'], champ=h['champ'], champ_name=h['champ_name'], finals_mvp=h['finals_mvp'], awards=h['awards'], mine=h['mine']) for h in self.hist]
        titles = {}
        for h in self.hist:
            if h['champ']: titles[h['champ']] = titles.get(h['champ'], 0) + 1
        return dict(seasons=champs, titles=titles, retired=[{k: v for k, v in r.items() if k != 'p'} for r in L['retired'][-30:]], reloc=self.reloc, trades=self.trades[::-1][:40], finance=[dict(label=h['label'], payroll=h['mine'].get('payroll'), tax=h['mine'].get('tax', 0)) for h in self.hist], rec=dict(w=sum(h['mine']['w'] for h in self.hist), l=sum(h['mine']['l'] for h in self.hist)))
