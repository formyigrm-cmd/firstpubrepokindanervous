"""Season mode: schedule, standings, persistent injuries & player season stats, awards (MVP/DPOY/ROY/6MOY, All-NBA/Defense/Rookie)."""
import json, os, random, re
from . import usage as USG
from . import cards as CARDS
from .engine import Game
from .props import val

DIVS = {'Atlantic': 'BOS BKN NYK PHI TOR', 'Central': 'CHI CLE DET IND MIL', 'Southeast': 'ATL KC MIA ORL WAS',
        'Northwest': 'DEN MIN OKC POR UTA', 'Pacific': 'SD LAS LAL PHX SAC', 'Southwest': 'DAL HOU MEM NOP SAS'}
DIV_OF = {t: d for d, ts in DIVS.items() for t in ts.split()}
CONF_OF = {t: ('East' if d in ('Atlantic', 'Central', 'Southeast') else 'West') for t, d in DIV_OF.items()}
# 2026 first-round class (Rotowire) -- rookies are matched by name against the league file
ROOKIE_NAMES = """AJ Dybantsa|Darryn Peterson|Cameron Boozer|Caleb Wilson|Keaton Wagler|Mikel Brown|Darius Acuff|Kingston Flemings|Morez Johnson|Brayden Burries|Yaxel Lendeborg|Aday Mara|Nate Ament|Hannes Steinbach|Dailyn Swain|Bennett Stirtz|Ebuka Okorie|Christian Anderson|Allen Graves|Jayden Quaintance|Karim Lopez|Labaron Philon|Zuby Ejiofor|Cameron Carr|Sergio de Larrea|Tarris Reed|Chris Cenac|Joshua Jefferson|Alex Karaban|Koa Peat""".split('|')
SUF = {'jr', 'sr', 'ii', 'iii', 'iv'}
def norm(n): return ' '.join(t for t in re.sub(r"[^a-z ]", '', n.lower().replace('ë', 'e').replace('č', 'c')).split() if t not in SUF)
ROOKIE_SET = {norm(n) for n in ROOKIE_NAMES}
SEASON_KEYS = ['pts', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta', 'orb', 'drb', 'ast', 'stl', 'blk', 'tov', 'pf', 'pm', 'opo', 'dpo', 'pfo', 'pao']
TOT_KEYS = ['pts', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta', 'orb', 'drb', 'ast', 'stl', 'blk', 'tov', 'pf']

def league_divs(league):
    """(div_of, conf_of) for a league; GM Lab leagues carry their own 'divs' so relocated/realigned teams work."""
    divs = league.get('divs') or {d: ts.split() for d, ts in DIVS.items()}
    div_of = {t: d for d, ts in divs.items() for t in ts}
    return div_of, {t: ('East' if d in ('Atlantic', 'Central', 'Southeast') else 'West') for t, d in div_of.items()}

# big-holiday doubleheaders (v3): opening night (Tue Oct 20), Thanksgiving (Nov 26), Christmas (Dec 25), New Year's Day (Jan 1), MLK Day (Jan 18)
HOLIDAY_DAYS = (0, 37, 66, 73, 90)

def build_schedule(teams, seed, games=82, div_of=None, conf_of=None, v=3):
    if v < 2: return build_schedule_v1(teams, seed, games, div_of, conf_of)
    div_of = div_of or DIV_OF; conf_of = conf_of or CONF_OF
    rng = random.Random(seed); T = sorted(teams); cnt = {}
    for i, a in enumerate(T):
        for b in T[i + 1:]:
            cnt[(a, b)] = 4 if div_of[a] == div_of[b] else (3 if conf_of[a] == conf_of[b] else 2)
    for _ in range(max(0, games - 76)):
        for _try in range(200):
            order = T[:]; rng.shuffle(order)
            pairs = [tuple(sorted((order[i], order[i + 1]))) for i in range(0, len(order), 2)]
            if all(cnt[p] < 6 for p in pairs): break
        for p in pairs: cnt[p] += 1
    g = []
    for (a, b), n in cnt.items():
        hs = [a] * (n // 2) + [b] * (n // 2) + ([rng.choice((a, b))] if n % 2 else [])
        for h in hs: g.append((h, b if h == a else a))
    rng.shuffle(g)
    # NBA-style calendar: ~2.05 days per game of a team's schedule (82 games -> ~168 game days, Oct 20 to ~Apr 11), back-to-backs
    # allowed but capped (about 12-15 a team, never three in a row, never a back-to-back on the second night of a 3-in-4)
    D = int(round(games * 2.05)); rem = {t: 0 for t in T}
    for h, a in g: rem[h] += 1; rem[a] += 1
    cap_b2b = {t: rng.randint(11, 15) for t in T}; b2b = {t: 0 for t in T}
    played = {t: [] for t in T}; pend = g[:]; days = []; d = 0
    while pend:
        left = max(1, D - d); want = max(3, min(15, int(round(len(pend) / left + rng.uniform(-1.6, 1.6)))))
        if d >= D: want = 15
        if v >= 3 and d in HOLIDAY_DAYS: want = 2
        def elig(t):
            p = played[t]
            if not p or p[-1] < d - 1: return 0 if not p or p[-1] < d - 2 else 1       # 0 = rested (2+ days), 1 = one day off
            if len(p) >= 2 and p[-2] == d - 2: return None                              # would be 3 straight
            if len(p) >= 3 and p[-3] >= d - 3: return None                              # 3 in 4 already
            if b2b[t] >= cap_b2b[t] and d < D + 10: return None
            return 2                                                                    # back-to-back
        cand = []
        for i, (h, a) in enumerate(pend):
            eh, ea = elig(h), elig(a)
            if eh is None or ea is None: continue
            need = (rem[h] + rem[a]) / (2.0 * left)                                     # how far behind the pace each team is
            pen = (.3 if eh == 2 else 0) + (.3 if ea == 2 else 0) + .25 * ((eh == 1) + (ea == 1))
            cand.append((-(need * 3.0) + pen + rng.random() * .8, i, h, a, eh, ea))
        cand.sort(); today = []; used = set(); take = set()
        for sc, i, h, a, eh, ea in cand:
            if len(today) >= want: break
            if h in used or a in used: continue
            today.append((h, a)); used |= {h, a}; take.add(i)
            for t, e in ((h, eh), (a, ea)):
                if e == 2: b2b[t] += 1
        for h, a in today:
            played[h].append(d); played[a].append(d); rem[h] -= 1; rem[a] -= 1
        pend = [x for i, x in enumerate(pend) if i not in take]; days.append(today); d += 1
        if d > D + 40: days.append(pend); break
    return days

def build_schedule_v1(teams, seed, games=82, div_of=None, conf_of=None):
    div_of = div_of or DIV_OF; conf_of = conf_of or CONF_OF
    rng = random.Random(seed); T = sorted(teams); cnt = {}
    for i, a in enumerate(T):
        for b in T[i + 1:]:
            if div_of[a] == div_of[b]: n = 4
            elif conf_of[a] == conf_of[b]: n = 3
            else: n = 2
            cnt[(a, b)] = n
    extra = games - 76                                 # fill to season length with random matchings (approximate NBA balance)
    for _ in range(max(0, extra)):
        for _try in range(200):
            order = T[:]; rng.shuffle(order)
            pairs = [tuple(sorted((order[i], order[i + 1]))) for i in range(0, len(order), 2)]
            if all(cnt[p] < 6 for p in pairs): break
        for p in pairs: cnt[p] += 1
    g = []
    for (a, b), n in cnt.items():
        hs = [a] * (n // 2) + [b] * (n // 2) + ([rng.choice((a, b))] if n % 2 else [])
        for h in hs: g.append((h, b if h == a else a))
    rng.shuffle(g)
    pend = g[:]; days = []; last = {t: -9 for t in T}; d = 0
    while pend:
        rng.shuffle(pend); used = set(); today = []; rest = []
        cap = rng.randint(6, 14)
        for h, a in pend:
            ok = len(today) < cap and h not in used and a not in used and d - last[h] >= (1 if rng.random() < .22 else 2) and d - last[a] >= (1 if rng.random() < .22 else 2)
            if ok: today.append((h, a)); used |= {h, a}; last[h] = last[a] = d
            else: rest.append((h, a))
        pend = rest; days.append(today); d += 1
    return days

ASB_DAYS = 5

class Season:
    def __init__(self, league, seed=2026, games=82, my_team='ATL', path=None, asb=None, sv=3):
        self.L = league; self.seed = seed; self.games = games; self.my = my_team; self.path = path
        self.div_of, self.conf_of = league_divs(league)
        self.sv = sv; self.sched = build_schedule(list(league['teams']), seed, games, self.div_of, self.conf_of, sv)
        # All-Star break: five empty days (Wed-Sun) about 58% through the schedule. asb=True builds it, an int restores a saved one, None = no break (older saves)
        self.asb = None; self.asg = None
        if asb is not None and asb is not False:
            bd = int(len(self.sched) * (.58 if sv < 2 else .66)) if asb is True else int(asb)
            if asb is True:
                while bd < len(self.sched) - 1 and (not self.sched[bd] or bd % 7 != 1): bd += 1      # break starts on a Wednesday, so the weekend lands Fri-Sun
            self.sched[bd:bd] = [[] for _ in range(ASB_DAYS)]; self.asb = bd
        self.day = 0; self.gid = 0; self.live = None
        self.rec = {t: dict(w=0, l=0, pf=0, pa=0, hw=0, hl=0, aw=0, al=0, last10=[], streak=0) for t in league['teams']}
        self.pst = {}          # pid -> season totals
        self.out = {}          # pid -> games remaining injured
        self.log = []          # results: [day, home, away, hs, as, ot]
        self.injlog = []
        self.phase = 'regular'; self.pst_po = {}; self.pst_fin = {}; self.glog = {}; self.playin = None; self.series = []; self.seeds = {}; self.champion = None; self.finals_mvp = None
        self.gap = None; self.vault = CARDS.new_pool(); self.po_games = 0; self.po_day = 0; self.po_log = []; self.first = {}; self.qlog = {}; self.night = None; self.tt = False
        if not league.get('gm'):          # GM Lab careers track rookies themselves
            for p in league['players'].values():
                p['rookie'] = bool(p.get('rookie_mod')) or norm(p['name']) in ROOKIE_SET

    # ---------------------------------------------------------------- playing
    def unavailable(self, team):
        L = self.L; tp = L['teams'][team]['players']; s = {pid for pid in self.out if pid in tp and self.out[pid] > 0}
        dl = int(len(self.sched) * .65)
        sat = []
        for pid in tp:                                   # GM Mode: trade demands sit for the year, trading-block players sit until the deadline
            d = L['players'][pid].get('dnp')
            if d == 'demand' or (d == 'block' and self.day < dl): s.add(pid); sat.append((d == 'demand', pid))
            if L['players'][pid].get('susp'): s.add(pid)
        for _, pid in sorted(sat):                       # safety valve: a team always keeps at least 8 healthy bodies (block first, then demands)
            if len(tp) - len(s) >= 8: break
            s.discard(pid)
        if len(tp) - len(s) < 5:                         # injuries alone left fewer than 5: the least-injured come back
            for pid in sorted((x for x in s if x in self.out), key=lambda x: self.out[x]):
                if len(tp) - len(s) >= 5: break
                s.discard(pid)
        return s

    def make_game(self, h, a, gid, playoffs=False):
        opts = dict(unavailable=self.unavailable(h) | self.unavailable(a), playoffs=playoffs)
        return Game(self.L, h, a, seed=self.seed * 100003 + gid, opts=opts)

    def record(self, g, h, a, day, po=False, fin=False):
        hr = getattr(self, '_hr', None)
        if hr is None: hr = self._hr = random.Random(self.seed * 53 + 7)
        for tm in g.sides.values():                     # streaks: form carries from game to game and fades (about 3-4 games of memory)
            for p in tm.roster:
                if p.sec > 0: p.d['hot'] = round(.72 * p.d.get('hot', 0.0) + hr.gauss(0, .026), 4)
        try: CARDS.on_game(self, g, h, a, day, po)
        except Exception: pass
        if not po and (self.L.get('meta') or {}).get('usage'): USG.after_game(g)
        played = set()
        for tm in g.sides.values():
            opp = a if tm.abbr == h else h
            won = g.score[tm.side] > g.score['A' if tm.side == 'H' else 'H']
            for p in tm.roster:
                if p.sec > 0 or p.st['pf'] or p.st['fga']:
                    for d in ((self.pst_po if po else self.pst),) + ((self.pst_fin,) if fin else ()):
                        s = d.setdefault(p.id, dict(gp=0, gs=0, sec=0.0, **{k: 0 for k in SEASON_KEYS}))
                        s['gp'] += 1; s['gs'] += p in tm.starters; s['sec'] += p.sec
                        for k in SEASON_KEYS: s[k] += p.st[k]
                    st = p.st
                    self.glog.setdefault(p.id, []).append([day, opp, int(tm.abbr == h), int(won), round(p.sec / 60.0, 1), st['pts'], st['orb'] + st['drb'], st['ast'], st['stl'], st['blk'], st['tov'], st['pf'],
                                                           st['fgm'], st['fga'], st['tpm'], st['tpa'], st['ftm'], st['fta'], st['pm'], int(po), tm.abbr, st['orb'], int(p in tm.starters)])
        hs, as_ = g.score['H'], g.score['A']
        self.qlog['%d|%s|%s|%d' % (day, h, a, int(po))] = [list(x) for x in g.q_scores]
        fe = next((e for e in g.events if e['kind'] == 'make' and e.get('players')), None)
        if fe: self.first['%d|%s|%s|%d' % (day, h, a, int(po))] = [fe['players'][0], fe['team']]
        if not po:
            for t, pf, pa, home in ((h, hs, as_, True), (a, as_, hs, False)):
                r = self.rec[t]; w = pf > pa
                r['w' if w else 'l'] += 1; r['pf'] += pf; r['pa'] += pa
                r[('h' if home else 'a') + ('w' if w else 'l')] += 1
                r['last10'] = (r['last10'] + ['W' if w else 'L'])[-10:]
                r['streak'] = (r['streak'] + 1 if r['streak'] > 0 else 1) if w else (r['streak'] - 1 if r['streak'] < 0 else -1)
            self.log.append([day, h, a, hs, as_, g.q > 4])
            TT = g.team_totals(); mins = sum(q.sec for q in g.sides['H'].roster) / 60.0
            for sd, t in (('H', h), ('A', a)):
                od = 'A' if sd == 'H' else 'H'; r = self.rec[t]
                T = r.setdefault('T', {k: 0 for k in TOT_KEYS}); O = r.setdefault('O', {k: 0 for k in TOT_KEYS})
                for k in TOT_KEYS: T[k] += TT[sd][k]; O[k] += TT[od][k]
                r['poss'] = r.get('poss', 0) + g.tposs[sd]; r['oposs'] = r.get('oposs', 0) + g.tposs[od]
                r['mp'] = r.get('mp', 0.0) + sum(q.sec for q in g.sides[sd].roster) / 60.0
        else: self.po_log.append([day, h, a, hs, as_, g.q > 4])
        if not po:
            for p in self.L['players'].values():
                s_ = p.get('susp')
                if s_ and p['team'] in (h, a):
                    s_['n'] -= 1
                    if s_['n'] <= 0: p.pop('susp')
        for pid in list(self.out):
            if self.L['players'][pid]['team'] in (h, a):
                self.out[pid] -= 1
                if self.out[pid] <= 0: del self.out[pid]
        for inj in g.injured:
            if inj['games'] > 0: self.out[inj['pid']] = inj['games']; self.injlog.append(dict(day=day, po=po, **inj))

    def sim_game(self, h, a, day):
        self.gid += 1; g = self.make_game(h, a, self.gid); g.sim_all(); self.record(g, h, a, day)

    # ---- live games: the other games of the day are real Game objects that run on the clock of the game being played
    @staticmethod
    def elapsed(g):
        """seconds of game time played (a quarter that just ended shows the next quarter at 0.0 left: that is still the end of the previous one)."""
        if g.over: return 1e9
        z = g.clock <= 0.05
        return (g.q - 1) * 720 + (0 if z else 720 - g.clock) if g.q <= 4 else 2880 + (g.q - 5) * 300 + (0 if z else 300 - g.clock)

    def _record_other(self, o):
        if o['done']: return
        o['done'] = True; g = o['g']
        if o.get('item'): self.po_record(o['item'], g)
        else: self.record(g, o['h'], o['a'], o['day'])

    def tick_others(self, target):
        """advance every other game of the day until it has played as much game time as the live game."""
        if not self.live: return
        for o in self.live['others']:
            g = o['g']
            while not o['done'] and not g.over and self.elapsed(g) < target: g.step()
            if g.over: self._record_other(o)

    def finish_others(self):
        if not self.live: return
        for o in self.live['others']:
            if not o['done']: o['g'].sim_all(); self._record_other(o)

    def others_update(self, first=False):
        """compact state for the scoreboard + the scoring plays since the last call: [elapsed, home, away, side, points, scorer]."""
        T = self.L['teams']; out = []
        def el(q, sec): return (q - 1) * 720 + (720 - sec) if q <= 4 else 2880 + (q - 5) * 300 + (300 - sec)
        for o in self.live['others']:
            g = o['g']; tl = []; prev = o['prev']
            for e in g.events[o['sent']:]:
                sc = e.get('score')
                if not sc or (sc[0] == prev[0] and sc[1] == prev[1]): continue
                side = 'H' if sc[0] != prev[0] else 'A'; pid = (e.get('players') or [None])[0]
                nm = (self.L['players'].get(pid, {}).get('name') or '').split(' ')[-1] if pid else ''
                lt = max(o.get('lt', 0.0), el(e['q'], e['sec'])); o['lt'] = lt; tl.append([round(lt, 1), sc[0], sc[1], side, abs(sc[0] - prev[0]) + abs(sc[1] - prev[1]), nm]); prev = [sc[0], sc[1]]
            o['sent'] = len(g.events); o['prev'] = prev
            d = dict(id=o['sid'], hs=g.score['H'], as_=g.score['A'], q=g.q, clock=round(g.clock, 1), over=g.over, ot=g.q > 4, tl=tl, total=(2880 if g.q <= 4 else 2880 + (g.q - 4) * 300) if g.over else None)
            if first:
                def side(ab): return dict(abbr=ab, name=T[ab]['name'], color=T[ab]['color'], rec='%d-%d' % (self.rec[ab]['w'], self.rec[ab]['l']))
                d.update(home=side(o['h']), away=side(o['a']))
            out.append(d)
        return out

    def finish_day(self, d, skip=None, keep=None):
        for h, a in self.sched[d]:
            if skip and (h, a) == skip: continue
            if keep is not None:
                self.gid += 1; keep.append(dict(g=self.make_game(h, a, self.gid), h=h, a=a, day=d, item=None, done=False, sent=0, prev=[0, 0], sid='S%d-%s-%s' % (self.gid, h, a))); continue
            self.sim_game(h, a, d)

    def finish_live(self):
        self.finish_night()
        if not self.live: return
        L = self.live; g = L['g']; g.sim_all(); self.finish_others(); self.live = None
        if L.get('item'): self.po_record(L['item'], g); self.po_day += 1
        else: self.record(g, L['h'], L['a'], L['day'])


    def advance(self, days):
        """sim `days` calendar days (all games)."""
        self.finish_live()
        n = 0
        while n < days and self.day < len(self.sched):
            self.finish_day(self.day); self.day += 1; n += 1
            if self.asb is not None and self.day == self.asb and self.asg is None: self.run_asg()
        if self.day >= len(self.sched) and self.phase == 'regular': self.begin_postseason()
        self.save()

    def run_asg(self):
        from . import allstar
        self.asg = allstar.run(self)

    def scoreboard(self, day, po=False):
        """final scores of every game played on `day`."""
        lg = self.po_log if po else self.log
        return [dict(day=d, home=h, away=a, hs=hs, as_=as_, ot=bool(ot)) for d, h, a, hs, as_, ot in lg if d == day]

    def box(self, day, h, a, po=False):
        """box score rebuilt from the per-game logs: {H:{abbr,name,score,rows,tot}, A:{...}, first}."""
        lg = self.po_log if po else self.log; g = next((x for x in lg if x[0] == day and x[1] == h and x[2] == a), None)
        if not g: raise ValueError('That game has not been played.')
        out = {}
        for side, tm, opp in (('H', h, a), ('A', a, h)):
            rows = []
            for pid, gl in self.glog.items():
                for r in gl:
                    if r[0] != day or r[1] != opp or bool(r[19]) != bool(po): continue
                    if (r[20] if len(r) > 20 else self.L['players'][pid]['team']) != tm: continue
                    p = self.L['players'].get(pid, {})
                    rows.append(dict(pid=pid, name=p.get('name', pid), pos=p.get('pos', ''), min=r[4], pts=r[5], reb=r[6], ast=r[7], stl=r[8], blk=r[9], tov=r[10], pf=r[11], fgm=r[12], fga=r[13], tpm=r[14], tpa=r[15], ftm=r[16], fta=r[17], pm=r[18]))
            rows.sort(key=lambda x: -x['min'])
            tot = {k: sum(x[k] for x in rows) for k in ('pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'pf', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta')}
            out[side] = dict(abbr=tm, name=self.L['teams'][tm]['name'], color=self.L['teams'][tm]['color'], score=g[3] if side == 'H' else g[4], rows=rows, tot=tot)
        fb = self.first.get('%d|%s|%s|%d' % (day, h, a, int(po)))
        if fb: fb = dict(name=self.L['players'].get(fb[0], {}).get('name', fb[0]), team=fb[1])
        return dict(day=day, home=h, away=a, ot=bool(g[5]), box=out, first=fb, po=bool(po))

    def advance_to_end(self): self.advance(len(self.sched) - self.day)

    def next_my_game(self):
        if self.phase == 'regular':
            for d in range(self.day, len(self.sched)):
                for h, a in self.sched[d]:
                    if self.my in (h, a): return d, h, a
            return None
        for it in self.po_today():
            if self.my in (it['home'], it['away']): return self.po_day, it['home'], it['away']
        return None

    def _side(self, ab):
        T = self.L['teams']; return dict(abbr=ab, name=T[ab]['name'], color=T[ab]['color'], rec='%d-%d' % (self.rec[ab]['w'], self.rec[ab]['l']))

    def _slate_items(self):
        """(day, [(home, away, item)]) for the games that are next on the schedule (regular season: the next day with games; postseason: today's games)."""
        if self.phase == 'regular':
            d = self.day
            while d < len(self.sched) and not self.sched[d]: d += 1
            if d >= len(self.sched): return None, []
            return d, [(h, a, None) for h, a in self.sched[d]]
        its = self.po_today()
        return self.po_day, [(it['home'], it['away'], it) for it in its]

    def _ctx(self, it):
        if not it: return ''
        if it['kind'] == 'series':
            r = it['ref']; w = r['wins']; hi, lo = r['hi'], r['lo']
            return 'Game %d \u00b7 %s' % (len(r['games']) + 1, ('series tied %d-%d' % (w[hi], w[lo])) if w[hi] == w[lo] else ('%s leads %d-%d' % (hi if w[hi] > w[lo] else lo, max(w[hi], w[lo]), min(w[hi], w[lo]))))
        return 'Play-in'

    def slate(self):
        """today's slate. Without a night running every game can be played live; with one (True Time) each game carries its tip-off countdown and live score."""
        if self.night:
            v = self.night_view()
            return dict(day=self.night['day'], night=True, tt=self.tt, games=[dict(home=self._side(x['h']), away=self._side(x['a']), mine=self.my in (x['h'], x['a']), ctx=x.get('ctx', ''), sid=x['sid'], state=x['state'], tip_in=x['tip_in'], hs=x['hs'], as_=x['as_'], q=x['q'], clock=x['clock'], ot=x['ot']) for x in v])
        d, items = self._slate_items()
        if d is None or (self.phase != 'regular' and not items): return dict(day=None, night=False, tt=self.tt, games=[])
        return dict(day=d, night=False, tt=self.tt, games=[dict(home=self._side(h), away=self._side(a), mine=self.my in (h, a), ctx=self._ctx(it)) for h, a, it in items])

    # ---- True Time: the slate plays on the wall clock (1 game second = 1 real second, 48 real minutes of regulation), games tip in waves like a real NBA night
    WAVES = (0, 1800, 3600, 5400)

    def start_night(self):
        self.finish_live()
        while self.phase == 'regular' and self.day < len(self.sched) and not self.sched[self.day]:        # the All-Star break has no games: walk through it
            self.day += 1
            if self.asb is not None and self.day == self.asb and self.asg is None: self.run_asg()
        d, items = self._slate_items()
        if d is None or not items: return None
        order = sorted(range(len(items)), key=lambda i: (self.my not in items[i][:2], i)); n = len(items); cuts = [max(1, -(-n * f // 10)) for f in (4, 3, 2)]
        wave = {}
        for rank, i in enumerate(order): wave[i] = 0 if rank < cuts[0] else 1 if rank < cuts[0] + cuts[1] else 2 if rank < sum(cuts) else 3
        games = []
        for i, (h, a, it) in enumerate(items):
            self.gid += 1
            games.append(dict(g=self.make_game(h, a, self.gid, bool(it)), h=h, a=a, day=d, item=it, done=False, sent=0, prev=[0, 0], sid='N%d-%s-%s' % (self.gid, h, a), tip=self.WAVES[wave[i]], ctx=self._ctx(it)))
        if not self.tt: self.tt = True
        self.night = dict(day=d, start=__import__('time').time(), games=games)
        return self.night

    def night_sync(self, now=None):
        """bring every night game to the wall-clock time; record the ones that finished; close the night when all are done."""
        N = self.night
        if not N: return
        t = (now if now is not None else __import__('time').time()) - N['start']
        for o in N['games']:
            g = o['g']; tg = t - o['tip']
            if tg < 0 or o['done']: continue
            while not g.over and self.elapsed(g) < tg: g.step()
            if g.over: self._record_other(o)
        if all(o['done'] for o in N['games']): self._close_night()

    def _close_night(self):
        N = self.night; self.night = None
        if self.phase == 'regular':
            self.day = N['day'] + 1
            if self.asb is not None and self.day == self.asb and self.asg is None: self.run_asg()
            if self.day >= len(self.sched): self.begin_postseason()
        else: self.po_day += 1
        self.save()

    def finish_night(self):
        N = self.night
        if not N: return
        for o in N['games']:
            if not o['done']: o['g'].sim_all(); self._record_other(o)
        self._close_night()

    def game_state(self, h, a):
        """'pre' | 'live' | 'final' for a game of tonight's night (anything else is 'pre')."""
        N = self.night
        if not N: return 'pre'
        t = __import__('time').time() - N['start']
        for o in N['games']:
            if o['h'] == h and o['a'] == a: return 'final' if o['g'].over else ('pre' if t - o['tip'] < 0 else 'live')
        return 'pre'

    def game_states(self):
        return {'%s@%s' % (x['a'], x['h']): x['state'] for x in self.night_view()} if self.night else {}

    def night_game(self, h, a):
        for o in (self.night or {}).get('games', []):
            if o['h'] == h and o['a'] == a: return o['g']
        return None

    def slate_day(self):
        if self.night: return self.night['day']
        d = self.day
        while d < len(self.sched) and not self.sched[d]: d += 1
        return d

    def night_view(self, now=None):
        N = self.night; t = (now if now is not None else __import__('time').time()) - N['start']; out = []
        for o in N['games']:
            g = o['g']; tg = t - o['tip']
            st = 'final' if g.over else ('pre' if tg < 0 else 'live')
            out.append(dict(sid=o['sid'], h=o['h'], a=o['a'], ctx=o['ctx'], tip=o['tip'], state=st, tip_in=max(0, int(o['tip'] - t)) if tg < 0 else 0, hs=g.score['H'], as_=g.score['A'], q=g.q, clock=round(g.clock, 1), ot=g.q > 4, mine=self.my in (o['h'], o['a'])))
        return out

    def start_live(self, pick=None):
        """sim everything up to the chosen game (default: my next game), play the rest of that day alongside it, and hand back a live Game.
        The other games of the day become real Game objects that play on the live game's clock (tick_others) and are recorded as they finish."""
        self.finish_live(); others = []
        if self.phase != 'regular':
            items = self.po_today()
            mine = next((i for i in items if (pick and (i['home'], i['away']) == tuple(pick)) or (not pick and self.my in (i['home'], i['away']))), None)
            if not mine: return None
            for it in items:
                if it is not mine:
                    self.gid += 1; others.append(dict(g=self.make_game(it['home'], it['away'], self.gid, True), h=it['home'], a=it['away'], day=self.po_day, item=it, done=False, sent=0, prev=[0, 0], sid='S%d-%s-%s' % (self.gid, it['home'], it['away'])))
            self.gid += 1; g = self.make_game(mine['home'], mine['away'], self.gid, True)
            self.live = dict(g=g, h=mine['home'], a=mine['away'], day=self.po_day, item=mine, others=others); return g
        if pick:
            nxt = next(((d, h, a) for d in range(self.day, len(self.sched)) for h, a in self.sched[d] if (h, a) == tuple(pick)), None)
        else: nxt = self.next_my_game()
        if not nxt:
            if self.day >= len(self.sched): self.begin_postseason()
            return None
        d, h, a = nxt
        while self.day < d: self.finish_day(self.day); self.day += 1
        self.finish_day(d, skip=(h, a), keep=others)
        self.gid += 1
        g = self.make_game(h, a, self.gid)
        self.live = dict(g=g, h=h, a=a, day=d, others=others); self.day = d + 1
        return g

    # ---------------------------------------------------------------- postseason
    def begin_postseason(self):
        st = self.standings(); self.seeds = {c: [r['team'] for r in st[c]] for c in st}
        self.phase = 'playin'; self.playin = {'stage': 1, 'games': []}
        for c, s in self.seeds.items():
            self.playin['games'] += [dict(id=c + '78', conf=c, kind='7v8', stage=1, home=s[6], away=s[7], done=False), dict(id=c + '910', conf=c, kind='9v10', stage=1, home=s[8], away=s[9], done=False)]
        self.po_day = 0

    def _series(self, conf, rnd, idx, hi, lo):
        return dict(id='%s-%d-%d' % (conf, rnd, idx), conf=conf, round=rnd, idx=idx, hi=hi, lo=lo, wins={hi: 0, lo: 0}, games=[], done=False, winner=None)

    def po_today(self):
        if self.phase == 'playin':
            return [dict(kind='playin', ref=g, home=g['home'], away=g['away']) for g in self.playin['games'] if g['stage'] == self.playin['stage'] and not g['done']]
        if self.phase == 'playoffs':
            out = []
            for s in self.series:
                if s['done']: continue
                n = len(s['games']) + 1; hi_home = n in (1, 2, 5, 7)
                out.append(dict(kind='series', ref=s, home=s['hi'] if hi_home else s['lo'], away=s['lo'] if hi_home else s['hi']))
            return out
        return []

    def post_days(self):
        """the postseason as a daily schedule: every playoff / play-in game grouped by day, with its series context."""
        key = lambda h, a: frozenset((h, a)); ser = {key(x['hi'], x['lo']): x for x in self.series}; cnt = {}; used = set(); days = {}
        pin = list(self.playin['games']) if self.playin else []
        for d, h, a, hs, as_, ot in self.po_log:
            k = key(h, a); g = dict(home=h, away=a, hs=hs, as_=as_, ot=bool(ot), winner=h if hs > as_ else a)
            pg = next((x for x in pin if x.get('done') and id(x) not in used and key(x['home'], x['away']) == k), None)
            if pg is not None:
                used.add(id(pg)); g.update(kind='playin', conf=pg['conf'], label={'7v8': '7 vs 8 · winner is the 7 seed', '9v10': '9 vs 10 · loser is eliminated', 'final': 'Final · winner is the 8 seed'}.get(pg['kind'], 'Play-in'), round=0, series=None)
            else:
                sr = ser.get(k); n = cnt[k] = cnt.get(k, 0) + 1
                if sr is None or n > len(sr['games']): g.update(kind='other', conf='', label='', round=0, series=None)
                else:
                    wins = {sr['hi']: 0, sr['lo']: 0}
                    for x in sr['games'][:n]: wins[x['winner']] += 1
                    hi, lo = sr['hi'], sr['lo']; wh, wl = wins[hi], wins[lo]; lead, trail = (hi, lo) if wh >= wl else (lo, hi); mx, mn = max(wh, wl), min(wh, wl)
                    clinch = mx == 4
                    txt = ('%s win the series %d-%d' % (lead, mx, mn)) if clinch else ('Series tied %d-%d' % (mx, mn)) if mx == mn else ('%s lead %d-%d' % (lead, mx, mn))
                    g.update(kind='series', conf=sr['conf'], round=sr['round'], n=n, label='Game %d' % n, series=dict(text=txt, hi=hi, lo=lo, wh=wh, wl=wl, clinch=clinch, id=sr['id']))
            days.setdefault(d, []).append(dict(g, day=d))
        out = []
        for d in sorted(days):
            gs = days[d]; rd = max(x['round'] for x in gs)
            out.append(dict(day=d, stage=('Play-in' if all(x['kind'] == 'playin' for x in gs) else 'NBA Finals' if rd == 4 else ['', 'Round 1', 'Conference semifinals', 'Conference finals'][rd] if rd < 4 else ''), games=gs))
        up = []
        if self.phase in ('playin', 'playoffs'):
            for it in self.po_today():
                if it['kind'] == 'series':
                    r = it['ref']; hi, lo = r['hi'], r['lo']; wh, wl = r['wins'][hi], r['wins'][lo]; mx = max(wh, wl); lead = hi if wh >= wl else lo
                    up.append(dict(home=it['home'], away=it['away'], kind='series', conf=r['conf'], round=r['round'], label='Game %d' % (len(r['games']) + 1), series=('Series tied %d-%d' % (mx, mx)) if wh == wl else '%s lead %d-%d' % (lead, mx, min(wh, wl))))
                else:
                    g = it['ref']; up.append(dict(home=it['home'], away=it['away'], kind='playin', conf=g['conf'], round=0, label={'7v8': '7 vs 8', '9v10': '9 vs 10', 'final': 'Final'}.get(g['kind'], 'Play-in'), series=None))
        return dict(days=out, upcoming=up, next_day=self.po_day + 1, phase=self.phase, champion=self.champion)

    def po_play(self, it):
        self.gid += 1; g = self.make_game(it['home'], it['away'], self.gid, True); g.sim_all(); self.po_record(it, g)

    def po_record(self, it, g):
        h, a = it['home'], it['away']; hs, as_ = g.score['H'], g.score['A']; w = h if hs > as_ else a
        fin = it['kind'] == 'series' and it['ref']['round'] == 4
        self.record(g, h, a, self.po_day, po=True, fin=fin)
        ref = it['ref']
        if it['kind'] == 'playin': ref.update(done=True, hs=hs, as_=as_, winner=w, loser=(a if w == h else h), ot=g.q > 4)
        else:
            ref['games'].append(dict(n=len(ref['games']) + 1, home=h, away=a, hs=hs, as_=as_, winner=w, ot=g.q > 4)); ref['wins'][w] += 1
            if ref['wins'][w] == 4: ref['done'] = True; ref['winner'] = w; ref['loser'] = ref['lo'] if w == ref['hi'] else ref['hi']
        self.po_games += 1
        self._after_item()

    def _after_item(self):
        if self.phase == 'playin':
            P = self.playin; cur = [g for g in P['games'] if g['stage'] == P['stage']]
            if all(g['done'] for g in cur):
                if P['stage'] == 1:
                    P['stage'] = 2
                    for c in ('East', 'West'):
                        g78 = next(g for g in P['games'] if g['id'] == c + '78'); g910 = next(g for g in P['games'] if g['id'] == c + '910')
                        P['games'].append(dict(id=c + 'F', conf=c, kind='final', stage=2, home=g78['loser'], away=g910['winner'], done=False))
                else: self._start_playoffs()
        elif self.phase == 'playoffs': self._advance_bracket()

    def _start_playoffs(self):
        P = self.playin; self.phase = 'playoffs'; self.series = []; self.po_day = 0
        self.final_seeds = {}
        for c in ('East', 'West'):
            s = self.seeds[c][:6] + [next(g for g in P['games'] if g['id'] == c + '78')['winner'], next(g for g in P['games'] if g['id'] == c + 'F')['winner']]
            self.final_seeds[c] = s
            for i, (a, b) in enumerate(((0, 7), (3, 4), (2, 5), (1, 6))): self.series.append(self._series(c, 1, i, s[a], s[b]))

    def _advance_bracket(self):
        def get(c, r, i): return next((s for s in self.series if s['conf'] == c and s['round'] == r and s['idx'] == i), None)
        def have(c, r, i): return get(c, r, i) is not None
        for c in ('East', 'West'):
            for r, pairs in ((2, ((0, 1), (2, 3))), (3, ((0, 1),))):
                for i, (x, y) in enumerate(pairs):
                    sx, sy = get(c, r - 1, x), get(c, r - 1, y)
                    if sx and sy and sx['done'] and sy['done'] and not have(c, r, i):
                        seed = lambda t: self.final_seeds[c].index(t)
                        a, b = sx['winner'], sy['winner']; hi, lo = (a, b) if (self._pct(a), -seed(a)) > (self._pct(b), -seed(b)) else (b, a)
                        self.series.append(self._series(c, r, i, hi, lo))
        e, w = get('East', 3, 0), get('West', 3, 0)
        if e and w and e['done'] and w['done'] and not have('Finals', 4, 0):
            a, b = e['winner'], w['winner']; hi, lo = (a, b) if self._pct(a) >= self._pct(b) else (b, a)
            self.series.append(self._series('Finals', 4, 0, hi, lo))
        f = get('Finals', 4, 0)
        if f and f['done']:
            self.phase = 'done'; self.champion = f['winner']; self._finals_mvp()

    def _pct(self, t): r = self.rec[t]; return r['w'] / max(1, r['w'] + r['l'])

    def _finals_mvp(self):
        best = None
        for pid, s in self.pst_fin.items():
            if self.L['players'][pid]['team'] != self.champion or s['gp'] < 3: continue
            g = s['gp']; gm = (s['pts'] + .4 * s['fgm'] - .7 * s['fga'] - .4 * (s['fta'] - s['ftm']) + .7 * s['orb'] + .3 * s['drb'] + s['stl'] + .7 * s['ast'] + .7 * s['blk'] - .4 * s['pf'] - s['tov']) / g
            sc = gm + .25 * s['pts'] / g
            if not best or sc > best[0]: best = (sc, pid, s)
        if best: self.finals_mvp = dict(pid=best[1], name=self.L['players'][best[1]]['name'], team=self.champion, pts=round(best[2]['pts'] / best[2]['gp'], 1), reb=round((best[2]['orb'] + best[2]['drb']) / best[2]['gp'], 1), ast=round(best[2]['ast'] / best[2]['gp'], 1))

    def po_step(self, mode='day'):
        """mode: day | round | end"""
        self.finish_live()
        if self.phase == 'regular':
            if self.day >= len(self.sched): self.begin_postseason()
            else: return
        start_round = None if self.phase != 'playoffs' else min((s['round'] for s in self.series if not s['done']), default=None)
        guard = 0
        while self.phase in ('playin', 'playoffs') and guard < 400:
            guard += 1
            for it in self.po_today(): self.po_play(it)
            self.po_day += 1
            if mode == 'day': break
            if mode == 'round':
                if self.phase == 'playin' and self.playin['stage'] == 2 and False: break
                if self.phase == 'playoffs' and start_round is not None and all(s['done'] for s in self.series if s['round'] == start_round): break
                if self.phase == 'playoffs' and start_round is None: start_round = min((s['round'] for s in self.series if not s['done']), default=None)
        self.save()

    def my_status(self):
        t = self.my
        if self.phase == 'regular': return 'regular season'
        if self.phase == 'playin':
            return 'in the play-in' if any(t in (g['home'], g['away']) and not (g['done'] and g.get('loser') == t and g['kind'] != '7v8') for g in self.playin['games']) else ('clinched (seeds 1-6)' if any(t in self.seeds[c][:6] for c in self.seeds) else 'did not qualify')
        if self.phase == 'playoffs':
            for s in self.series:
                if t in (s['hi'], s['lo']) and not s['done']: return 'alive'
            return 'eliminated' if any(t in (s['hi'], s['lo']) for s in self.series) else 'did not qualify'
        return 'champion' if self.champion == t else 'season over'

    def complete(self): return self.phase == 'done'

    # ---------------------------------------------------------------- standings
    def standings(self):
        out = {}
        for conf in ('East', 'West'):
            rows = []
            for t, r in self.rec.items():
                if self.conf_of[t] != conf: continue
                gp = r['w'] + r['l']
                rows.append(dict(team=t, name=self.L['teams'][t]['name'], div=self.div_of[t], w=r['w'], l=r['l'], pct=r['w'] / gp if gp else 0.0,
                                 pf=round(r['pf'] / gp, 1) if gp else 0, pa=round(r['pa'] / gp, 1) if gp else 0, diff=round((r['pf'] - r['pa']) / gp, 1) if gp else 0,
                                 home='%d-%d' % (r['hw'], r['hl']), away='%d-%d' % (r['aw'], r['al']), l10='%d-%d' % (r['last10'].count('W'), r['last10'].count('L')),
                                 strk=('W%d' % r['streak'] if r['streak'] > 0 else 'L%d' % -r['streak']) if r['streak'] else '-'))
            rows.sort(key=lambda x: (-x['pct'], -x['diff']))
            lead = rows[0]['w'] - rows[0]['l'] if rows else 0
            for i, x in enumerate(rows): x['seed'] = i + 1; x['gb'] = ((lead - (x['w'] - x['l'])) / 2.0)
            out[conf] = rows
        return out

    # ---------------------------------------------------------------- stats & awards
    def per_game(self, pid):
        s = self.pst.get(pid)
        if not s or not s['gp']: return None
        gp = s['gp']; mp = s['sec'] / 60.0
        o = {k: s[k] / gp for k in SEASON_KEYS}; o['reb'] = (s['orb'] + s['drb']) / gp; o['min'] = mp / gp; o['gp'] = gp; o['gs'] = s['gs']
        o['fg%'] = s['fgm'] / s['fga'] if s['fga'] else 0; o['3p%'] = s['tpm'] / s['tpa'] if s['tpa'] else 0; o['ft%'] = s['ftm'] / s['fta'] if s['fta'] else 0
        o['ts'] = s['pts'] / (2 * (s['fga'] + .44 * s['fta'])) if s['fga'] + s['fta'] else 0
        gmsc = (s['pts'] + .4 * s['fgm'] - .7 * s['fga'] - .4 * (s['fta'] - s['ftm']) + .7 * s['orb'] + .3 * s['drb'] + s['stl'] + .7 * s['ast'] + .7 * s['blk'] - .4 * s['pf'] - s['tov'])
        o['gmsc'] = gmsc / gp; o['mp_total'] = mp
        o['per36'] = {k: s[k] * 36.0 / mp if mp else 0 for k in ('pts', 'ast', 'stl', 'blk', 'drb')}
        o['per36']['reb'] = (s['orb'] + s['drb']) * 36.0 / mp if mp else 0
        return o

    def team_games(self, t): r = self.rec[t]; return r['w'] + r['l']

    def candidates(self, min_share=.65):
        """players that satisfy the games-played rule (65% of team games, like the NBA's 65-game rule)."""
        out = []
        for pid, p in self.L['players'].items():
            pg = self.per_game(pid)
            if not pg: continue
            tg = self.team_games(p['team'])
            if tg == 0: continue
            if pg['gp'] < min_share * tg: continue
            out.append((pid, p, pg))
        return out

    def awards(self):
        cs = self.candidates()
        if not cs: return dict(note='no qualifying players yet')
        lg_pa = sum(r['pa'] for r in self.rec.values()) / max(1, sum(r['w'] + r['l'] for r in self.rec.values()))
        def winp(t): r = self.rec[t]; g = r['w'] + r['l']; return r['w'] / g if g else .5
        def mvp(pid, p, pg): return pg['gmsc'] * (.55 + .9 * winp(p['team'])) * min(1.0, pg['min'] / 30.0) ** .5 + 8 * (pg['ts'] - .56)
        def dscore(pid, p, pg):
            r = self.rec[p['team']]; g = max(1, r['w'] + r['l']); tdef = (lg_pa - r['pa'] / g)
            R = p['ratings']; film = (R['perd'] + R['rimp'] + R['intd'] + R['help']) / 4.0
            pl = pg['per36']; stats = 2.6 * pl['stl'] + 2.4 * pl['blk'] + .45 * pl['drb']
            return (stats + .06 * (film - 50) * 2.0 + .35 * tdef) * min(1.0, pg['min'] / 28.0) ** .6
        def val_all(pid, p, pg): return mvp(pid, p, pg)
        def row(pid, p, pg, sc, extra=None):
            d = dict(pid=pid, name=p['name'], team=p['team'], pos=p['pos'], score=round(sc, 2), gp=pg['gp'], pts=round(pg['pts'], 1), reb=round(pg['reb'], 1), ast=round(pg['ast'], 1),
                     stl=round(pg['stl'], 1), blk=round(pg['blk'], 1), min=round(pg['min'], 1), record='%d-%d' % (self.rec[p['team']]['w'], self.rec[p['team']]['l']))
            if extra: d.update(extra)
            return d
        ranked = sorted(cs, key=lambda c: -mvp(*c))
        def top(lst, f, n=5): return [row(pid, p, pg, f(pid, p, pg)) for pid, p, pg in sorted(lst, key=lambda c: -f(*c))[:n]]
        A = {}
        A['MVP'] = top(cs, mvp)
        A['DPOY'] = top(cs, dscore)
        rook = [c for c in self.candidates(.4) if c[1].get('rookie') and c[2]['min'] >= 12]
        A['ROY'] = top(rook, lambda pid, p, pg: pg['gmsc'] * min(1.0, pg['min'] / 28.0) ** .5 + 2 * winp(p['team']))
        sixth = [c for c in self.candidates(.5) if c[2]['gs'] <= .25 * c[2]['gp'] and c[2]['min'] >= 18]
        A['6MOY'] = top(sixth, lambda pid, p, pg: pg['gmsc'] + .15 * pg['pts'])
        # teams
        def teams_of(lst, f, n_teams, size=5):
            order = sorted(lst, key=lambda c: -f(*c)); out = []
            for i in range(n_teams):
                chunk = order[i * size:(i + 1) * size]
                if len(chunk) < size and i > 0 and not chunk: break
                out.append([row(pid, p, pg, f(pid, p, pg)) for pid, p, pg in chunk])
            return out
        nba_pool = ranked  # positionless since 2023-24
        A['All-NBA'] = teams_of(nba_pool, mvp, 3)
        # All-Defense: positionless pool but require at least two bigs and two guards/wings across each team via greedy balance
        order = sorted(cs, key=lambda c: -dscore(*c)); taken = set(); ad = []
        for _ in range(3):
            team = []; 
            for c in order:
                if c[0] in taken: continue
                big = sum(1 for t in team if t['pos'] in ('C', 'PF'))
                if c[1]['pos'] in ('C', 'PF') and big >= 3: continue
                if c[1]['pos'] not in ('C', 'PF') and len(team) - big >= 3: continue
                team.append(row(c[0], c[1], c[2], dscore(*c))); taken.add(c[0])
                if len(team) == 5: break
            ad.append(team)
        A['All-Defense'] = ad
        rp = sorted(self.candidates(.2), key=lambda c: -(c[2]['gmsc'] * min(1.0, c[2]['min'] / 28.0) ** .5))
        rp = [c for c in rp if c[1].get('rookie') and c[2]['min'] >= 4]
        A['All-Rookie'] = teams_of(rp, lambda pid, p, pg: pg['gmsc'] * min(1.0, pg['min'] / 28.0) ** .5, 3)
        return A

    def leaders(self, stat='pts', n=15):
        rows = []
        for pid, p in self.L['players'].items():
            pg = self.per_game(pid)
            if not pg or pg['gp'] < max(1, .5 * self.team_games(p['team'])) or pg['min'] < 12: continue
            rows.append(dict(pid=pid, name=p['name'], team=p['team'], gp=pg['gp'], v=round(pg[stat], 3 if '%' in stat else 1), pts=round(pg['pts'], 1), reb=round(pg['reb'], 1), ast=round(pg['ast'], 1)))
        rows.sort(key=lambda r: -r['v']); return rows[:n]

    def team_players(self, t):
        out = []
        for pid in self.L['teams'][t]['players']:
            pg = self.per_game(pid)
            if pg: out.append(dict(pid=pid, name=self.L['players'][pid]['name'], gp=pg['gp'], gs=pg['gs'], min=round(pg['min'], 1), pts=round(pg['pts'], 1), reb=round(pg['reb'], 1), ast=round(pg['ast'], 1),
                                   stl=round(pg['stl'], 1), blk=round(pg['blk'], 1), tov=round(pg['tov'], 1), fg=round(100 * pg['fg%'], 1), tp=round(100 * pg['3p%'], 1), ft=round(100 * pg['ft%'], 1), out=self.out.get(pid, 0)))
        out.sort(key=lambda r: -r['min']); return out

    # ---------------------------------------------------------------- player cards
    @staticmethod
    def _line(s):
        gp = s['gp']; mp = s['sec'] / 60.0
        if not gp: return None
        fga, fta = s['fga'], s['fta']
        o = dict(gp=gp, gs=s['gs'], min=round(mp / gp, 1), pts=round(s['pts'] / gp, 1), reb=round((s['orb'] + s['drb']) / gp, 1), orb=round(s['orb'] / gp, 1), drb=round(s['drb'] / gp, 1),
                 ast=round(s['ast'] / gp, 1), stl=round(s['stl'] / gp, 1), blk=round(s['blk'] / gp, 1), tov=round(s['tov'] / gp, 1), pf=round(s['pf'] / gp, 1), pm=round(s['pm'] / gp, 1),
                 fgm=round(s['fgm'] / gp, 1), fga=round(fga / gp, 1), fg=round(100.0 * s['fgm'] / fga, 1) if fga else 0, tpm=round(s['tpm'] / gp, 1), tpa=round(s['tpa'] / gp, 1),
                 tp=round(100.0 * s['tpm'] / s['tpa'], 1) if s['tpa'] else 0, ftm=round(s['ftm'] / gp, 1), fta=round(fta / gp, 1), ft=round(100.0 * s['ftm'] / fta, 1) if fta else 0,
                 ts=round(100.0 * s['pts'] / (2 * (fga + .44 * fta)), 1) if fga + fta else 0, efg=round(100.0 * (s['fgm'] + .5 * s['tpm']) / fga, 1) if fga else 0,
                 ast_tov=round(s['ast'] / s['tov'], 2) if s['tov'] else s['ast'])
        o['per36'] = {k: round(v * 36.0 / mp, 1) if mp else 0 for k, v in (('pts', s['pts']), ('reb', s['orb'] + s['drb']), ('ast', s['ast']), ('stl', s['stl']), ('blk', s['blk']), ('tov', s['tov']))}
        o['totals'] = {k: s[k] for k in ('pts', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta', 'orb', 'drb', 'ast', 'stl', 'blk', 'tov', 'pf', 'pm')}; o['totals']['min'] = round(mp)
        o['totals']['reb'] = s['orb'] + s['drb']
        gm = (s['pts'] + .4 * s['fgm'] - .7 * fga - .4 * (fta - s['ftm']) + .7 * s['orb'] + .3 * s['drb'] + s['stl'] + .7 * s['ast'] + .7 * s['blk'] - .4 * s['pf'] - s['tov'])
        o['gmsc'] = round(gm / gp, 1)
        return o

    def player_card(self, pid):
        p = self.L['players'][pid]; reg = self.pst.get(pid); po = self.pst_po.get(pid)
        card = dict(regular=self._line(reg) if reg else None, playoffs=self._line(po) if po else None, injured_games=self.out.get(pid, 0),
                    log=[dict(day=r[0], opp=r[1], home=r[2], won=r[3], min=r[4], pts=r[5], reb=r[6], ast=r[7], stl=r[8], blk=r[9], tov=r[10], pf=r[11], fg='%d-%d' % (r[12], r[13]), tp='%d-%d' % (r[14], r[15]), ft='%d-%d' % (r[16], r[17]), pm=r[18], po=r[19])
                         for r in self.glog.get(pid, [])[-40:]][::-1],
                    injuries=[dict(day=i['day'], injury=i['injury'], severity=i['severity'], games=i['games'], po=i.get('po', False)) for i in self.injlog if i['pid'] == pid])
        # league ranks (qualified players)
        ranks = {}
        if reg:
            pool = []
            for q in self.L['players']:
                pg = self.per_game(q)
                if pg and pg['gp'] >= max(1, .5 * self.team_games(self.L['players'][q]['team'])) and pg['min'] >= 12: pool.append((q, pg))
            for k in ('pts', 'reb', 'ast', 'stl', 'blk', 'ts', 'gmsc'):
                order = sorted(pool, key=lambda x: -x[1][k]); idx = next((i for i, x in enumerate(order) if x[0] == pid), None)
                if idx is not None: ranks[k] = idx + 1
        card['ranks'] = ranks
        # honors from the current award calc
        honors = []
        key = (self.gid, self.po_games)
        if getattr(self, '_aw_key', None) != key: self._aw = self.awards(); self._aw_key = key
        A = self._aw
        if isinstance(A, dict) and 'MVP' in A:
            for k in ('MVP', 'DPOY', 'ROY', '6MOY'):
                for i, r in enumerate(A[k]):
                    if r['pid'] == pid: honors.append('%s race: #%d' % (k, i + 1))
            for k in ('All-NBA', 'All-Defense', 'All-Rookie'):
                for i, t in enumerate(A[k]):
                    if any(r['pid'] == pid for r in t): honors.append('%s %s Team (projected)' % (k, ['First', 'Second', 'Third'][i]) if self.phase == 'regular' else '%s %s Team' % (k, ['First', 'Second', 'Third'][i]))
        if self.champion and p['team'] == self.champion and pid in self.pst_po: honors.append('NBA Champion')
        if self.finals_mvp and self.finals_mvp['pid'] == pid: honors.append('Finals MVP')
        card['honors'] = honors
        return card

    # ---------------------------------------------------------------- persistence
    def save(self):
        if not self.path: return
        json.dump(dict(sv=self.sv, seed=self.seed, games=self.games, my=self.my, day=self.day, gid=self.gid, rec=self.rec, pst=self.pst, out=self.out, log=self.log, injlog=self.injlog, phase=self.phase, pst_po=self.pst_po, pst_fin=self.pst_fin, glog=self.glog, playin=self.playin, series=self.series, seeds=self.seeds, champion=self.champion, finals_mvp=self.finals_mvp, po_games=self.po_games, po_day=self.po_day, po_log=self.po_log, first=self.first, final_seeds=getattr(self, 'final_seeds', {}), gid2=self.gid, asb=self.asb, asg=self.asg, qlog=self.qlog, tt=self.tt, gap=getattr(self, 'gap', None), vault=getattr(self, 'vault', None)), open(self.path, 'w'))

    @classmethod
    def load(cls, league, path):
        d = json.load(open(path)); s = cls(league, d['seed'], d['games'], d['my'], path, asb=d.get('asb'), sv=d.get('sv', 1))
        s.day, s.gid, s.rec, s.pst, s.out, s.log, s.injlog = d['day'], d['gid'], d['rec'], d['pst'], d['out'], d['log'], d['injlog']
        known = set(league['players'])
        for dd in (s.pst, s.out, s.glog):
            for k in [k for k in dd if k not in known]: del dd[k]
        for k in ('phase', 'pst_po', 'pst_fin', 'glog', 'playin', 'series', 'seeds', 'champion', 'finals_mvp', 'po_games', 'po_day', 'po_log', 'first', 'final_seeds', 'asg', 'qlog', 'tt', 'gap', 'vault'):
            if k in d: setattr(s, k, d[k])
        return s
