"""Game engine: setup, clock/period handling, events, box score. Live and quick-sim both call Game.step()."""
import random, math
from .model import Player, TeamState, clamp
from .possession import PossessionMixin, other, K
from .rotation import RotationMixin
from . import commentary
from . import usage as USG

TEMPLATE = [34, 32, 30, 28, 26, 24, 20, 16, 12, 10, 6, 4, 3, 2, 2]

def fmt_clock(sec):
    sec = max(0.0, sec)
    if sec < 60: return '%d.%d' % (int(sec), int((sec - int(sec)) * 10))
    return '%d:%02d' % (int(sec // 60), int(sec % 60))

import os
STSHARE = .35


class Game(PossessionMixin, RotationMixin):
    def __init__(self, league, home, away, seed=None, opts=None, lineups=None):
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        self.rng = random.Random(self.seed)
        self.voice = commentary
        self.opts = dict(injuries=True, home=True, coach_timeouts=True, auto_subs=True)
        self.opts.update(opts or {})
        self.sides = {}
        for side, ab in (('H', home), ('A', away)):
            t = league['teams'][ab]
            pls = [Player(league['players'][pid], side) for pid in t['players']]
            tm = TeamState(t, pls, side)
            self.sides[side] = tm
        self.apply_lineups(lineups or {})
        if self.opts.get('playoffs'):   # tighter playoff rotations: top 8 play more, deep bench less
            for tm in self.sides.values():
                order = sorted([p for p in tm.roster if p.tmin > 0], key=lambda p: -p.tmin)
                for i, p in enumerate(order): p.tmin = min(41.0, p.tmin * 1.08) if i < 8 else p.tmin * .55
        self.usage_on = bool((league.get('meta') or {}).get('usage'))
        if self.usage_on:
            for tm in self.sides.values(): USG.prepare(league, tm)
        for tm in self.sides.values():
            for p in tm.roster:
                p.form = self.rng.gauss(0, .02) * (1.15 - p.R['cons'] / 100.0) + p.d.get('hot', 0.0)       # tonight's touch + the streak he is on
        self.pace_g = (self.sides['H'].pace + self.sides['A'].pace) / 2.0
        self.pace_f = 99.0 / max(90.0, self.pace_g)
        self.score = {'H': 0, 'A': 0}
        self.q = 1; self.clock = 720.0; self.t = 0.0; self.over = False; self.over_ot = False
        self.events = []; self.poss_id = 0; self.seg = None; self.dead = True; self.ctx = 'jump'; self.poss = 'H'
        self.arrow = None; self.run = (None, 0); self.last_reb = None; self.ctx_stealer = None; self.sc_rem = 24.0
        self.tposs = {'H': 0, 'A': 0}; self.cur_second = False; self.tov_start = False; self.ft_last = None
        self._mu_key = None; self._mu = None; self.pending_forced = []; self.injured = []
        self.mto_done = {360.0: False, 180.0: False}; self.to_since = {}
        self.lead_changes = 0; self.ties = 0; self.prev_leader = None; self.q_scores = []; self.shots = []
        self.period_pending = False; self.q_start = {'H': 0, 'A': 0}
        for tm in self.sides.values():
            tm.on = list(tm.starters)
            for p in tm.on: p.on = True; p.first_on = 0.0
        self.tipoff()

    # ------------------------------------------------------------------ setup
    def apply_lineups(self, lu):
        for tm in self.sides.values():
            t = tm.t; spec = lu.get(tm.abbr, {})
            unav = self.opts.get('unavailable') or ()
            avail = lambda p: 'out' not in str(p.d.get('status', '')) and p.id not in unav
            rot = spec.get('rotation')
            if rot:
                ids = [i for i in rot if i in tm.players]
                tmin = [x for x in TEMPLATE[:len(ids)]]; sc = 240.0 / (sum(tmin) or 1)
                for p in tm.roster: p.tmin = 0.0
                for i, m in zip(ids, tmin): tm.players[i].tmin = m * sc
            st = [i for i in (spec.get('starters') or t['starters']) if i in tm.players and avail(tm.players[i])]
            if len(st) < 5:
                for i in (rot or t['rotation']):
                    if i in tm.players and i not in st and avail(tm.players[i]): st.append(i)
                    if len(st) == 5: break
            if len(st) < 5:
                for p in sorted(tm.roster, key=lambda p: -p.ovr):
                    if p.id not in st and avail(p): st.append(p.id)
                    if len(st) == 5: break
            st = st[:5]
            for i in st:
                if tm.players[i].tmin < 10: tm.players[i].tmin = 26.0
            tm.starters = [tm.players[i] for i in st]
            tl = t.get('timeline') or {}
            tm.timeline = None
            if tl.get('on') and tl.get('grid') and not spec.get('rotation'):
                tm.timeline = [[i for i in blk if i in tm.players] for blk in tl['grid']]
                f0 = [i for i in tm.timeline[0] if avail(tm.players[i])]
                if len(f0) == 5: tm.starters = [tm.players[i] for i in f0]
            tm.assign = dict(spec.get('assign', {}))
            freed = 0.0
            for p in tm.roster:  # unavailable players
                if not avail(p):
                    p.out = 'injured'; freed += p.tmin; p.tmin = 0.0
            if freed > 1.0:
                # a missing man's minutes mostly go to the bench, the way real coaches do it (starters pick up about a third), not to the stars
                sid = {p.id for p in tm.starters}
                st_ = [p for p in tm.roster if p.id in sid and p.tmin > 0]
                bn_ = sorted((p for p in tm.roster if p.id not in sid and avail(p)), key=lambda p: (-p.tmin, -p.ovr))[:6]
                give = {p.id: 0.0 for p in st_ + bn_}
                for grp, share, cap in ((bn_, (1 - STSHARE) * freed, 27.0), (st_, STSHARE * freed, 40.0)):
                    w = {p.id: (p.tmin + 8.0) for p in grp}; tw = sum(w.values()) or 1.0
                    for p in grp: give[p.id] += share * w[p.id] / tw
                for p in st_ + bn_:
                    cap = 40.0 if p.id in sid else 27.0
                    p.tmin = min(cap, p.tmin + give[p.id])

    def tipoff(self):
        H, A = self.sides['H'], self.sides['A']
        jh = max(H.on, key=lambda p: p.ht + p.R['vert'] * .05); ja = max(A.on, key=lambda p: p.ht + p.R['vert'] * .05)
        pw = clamp(.5 + .02 * ((jh.ht + jh.R['vert'] * .05) - (ja.ht + ja.R['vert'] * .05)), .25, .75)
        hw = self.rng.random() < pw
        w, l = (H, A) if hw else (A, H); jw, jl = (jh, ja) if hw else (ja, jh)
        self.tip_winner = w.side; self.tip_loser = l.side; self.arrow = l.side
        self.ev('start', 'Tip-off: %s (%s) vs %s (%s). %s wins the opening tip.' % (jh.last, H.abbr, ja.last, A.abbr, jw.last), w.abbr, [jh.id, ja.id])
        self.poss = w.side; self.ctx = 'jump'; self.dead = True
        self.ev('start', 'Starters — %s: %s | %s: %s' % (H.abbr, ', '.join(p.last for p in H.on), A.abbr, ', '.join(p.last for p in A.on)), None, [])

    # ------------------------------------------------------------------ events
    def ev(self, kind, text, team=None, players=(), pts=0, frac=None, **kw):
        if frac is None or self.seg is None:
            clock = self.clock; sc = None
        else:
            clock = max(0.0, self.seg['clock'] - frac * self.seg['el']); sc = max(0.0, self.seg['sc0'] - frac * self.seg['el'])
        e = dict(i=len(self.events), q=self.q, clock=fmt_clock(clock), sec=round(clock, 1), sc=(None if sc is None else int(math.ceil(sc))),
                 team=team, kind=kind, text=text, players=list(players), pts=pts, score=[self.score['H'], self.score['A']], poss=self.poss_id)
        e.update(kw); self.events.append(e); return e

    def track_score(self, side, pts):
        d = self.score['H'] - self.score['A']
        cur = 'H' if d > 0 else ('A' if d < 0 else None)
        if cur and self.prev_leader and cur != self.prev_leader: self.lead_changes += 1
        if cur: self.prev_leader = cur
        if d == 0: self.ties += 1
        for s, tm in self.sides.items():
            tm.stats['largest_lead'] = max(tm.stats['largest_lead'], d if s == 'H' else -d)
        self.run = (side, self.run[1] + pts) if self.run[0] == side else (side, pts)

    def log_shot(self, sh, off, zone, made):
        r = self.rng
        if zone == 'rim': x, y = r.gauss(0, 1.8), r.uniform(4, 8)
        elif zone == 'mid':
            ang = r.uniform(-1.3, 1.3); rad = r.uniform(9, 21); x, y = rad * math.sin(ang), 5 + rad * math.cos(ang)
        else:
            if r.random() < .22: x, y = r.choice([-1, 1]) * 22, r.uniform(4, 13)
            else:
                ang = r.uniform(-1.15, 1.15); x, y = 23.8 * math.sin(ang), 5 + 23.8 * math.cos(ang)
        self.shots.append(dict(p=sh.id, side=off.side, zone=zone, made=bool(made), x=round(x, 1), y=round(y, 1), q=self.q))

    # ------------------------------------------------------------------ periods
    def set_lineup(self, tm, five):
        for p in list(tm.on):
            if p not in five:
                i = tm.on.index(p); inn = [q for q in five if q not in tm.on][0]
                tm.on[i] = inn; p.on = False; inn.on = True; inn.stint = 0.0; p.stint = 0.0
                if inn.first_on is None: inn.first_on = self.t
        self._mu_key = None

    def start_period(self):
        self.period_pending = False
        q = self.q; self.over_ot = q > 4
        self.clock = 720.0 if q <= 4 else 300.0
        self.mto_done = {360.0: False, 180.0: False}; self.to_since = {}
        for tm in self.sides.values():
            tm.fouls_q = 0
            if q == 4: tm.to_q4 = 0; tm.to_last3 = 0
            if q > 4: tm.timeouts = max(tm.timeouts, 2); tm.to_last3 = 0
            if q == 3:  # starters return after halftime
                av = [p for p in tm.starters if not p.dq and not p.out]
                if len(av) == 5: self.set_lineup(tm, av)
            self.q_start[tm.side] = tm.score
            for p in tm.roster: p.q_sec = 0.0
        self.run = (None, 0)
        name = 'Q%d' % q if q <= 4 else 'OT%d' % (q - 4)
        self.ev('period', 'Start of %s.' % name, None, [], kind2='start')
        if q == 1: pass
        elif q in (2, 3): self.poss = self.tip_loser
        elif q == 4: self.poss = self.tip_winner
        else:
            H, A = self.sides['H'], self.sides['A']
            jh = max(H.on, key=lambda p: p.ht); ja = max(A.on, key=lambda p: p.ht)
            w = 'H' if self.rng.random() < .5 else 'A'; self.poss = w
            self.ev('start', 'Jump ball: %s wins the tip for %s.' % ((jh if w == 'H' else ja).last, self.sides[w].abbr), self.sides[w].abbr, [])
        self.ctx = 'dead'; self.dead = True

    def end_period(self):
        q = self.q
        name = 'Q%d' % q if q <= 4 else 'OT%d' % (q - 4)
        self.q_scores.append([self.score['H'] - self.q_start['H'], self.score['A'] - self.q_start['A']])
        self.ev('period', 'End of %s. %s %d, %s %d.' % (name, self.sides['H'].abbr, self.score['H'], self.sides['A'].abbr, self.score['A']), None, [], kind2='end')
        if q >= 4 and self.score['H'] != self.score['A']:
            self.over = True
            self.ev('final', 'FINAL: %s %d, %s %d.' % (self.sides['H'].abbr, self.score['H'], self.sides['A'].abbr, self.score['A']), None, [])
            for tm in self.sides.values():
                for p in tm.on: p.on = False
            return
        self.break_recover(24.0 if q == 2 else (8.0 if q < 4 else 0.0))
        self.q += 1; self.period_pending = True; self.dead = True
        if q == 4 or q > 4: self.ev('period', 'Tied after regulation — overtime!' if q == 4 else 'Still tied — another overtime!', None, [])

    # ------------------------------------------------------------------ stepping
    def step(self):
        """simulate one possession (incl. any stoppage logic before it). Returns the new events."""
        if self.over: return []
        n0 = len(self.events)
        if self.period_pending: self.start_period()
        skip = False
        if not self.dead: skip = bool(self.coach_timeouts())
        if self.dead or self.pending_forced: self.dead_ball_actions(skip_to=skip)
        s0 = self.poss; sc0 = dict(self.score); snap = {sd: list(tm.on) for sd, tm in self.sides.items()}
        self.possession()
        d_off = self.score[s0] - sc0[s0]; d_def = self.score[other(s0)] - sc0[other(s0)]
        self.tposs[s0] += 1
        for p in snap[s0]: p.st['opo'] += 1; p.st['pfo'] += d_off; p.st['pao'] += d_def
        for p in snap[other(s0)]: p.st['dpo'] += 1; p.st['pao'] += d_off; p.st['pfo'] += d_def
        self.check_injuries()
        if self.clock <= 0.01: self.end_period()
        return self.events[n0:]

    def run_until(self, mode):
        out = []
        if mode == 'possession': return self.step()
        q0 = self.q
        guard = 0
        while not self.over and guard < 4000:
            guard += 1
            if mode == 'quarter' and (self.q != q0): break
            if mode == 'half' and self.q >= 3 and (q0 <= 2): break
            if mode == 'half' and q0 >= 3 and self.q != q0: break
            out += self.step()
        return out

    def sim_all(self):
        while not self.over: self.step()
        return self

    # ------------------------------------------------------------------ outputs
    def pstat(self, p):
        s = dict(p.st); s['min'] = round(p.sec / 60.0, 1); s['reb'] = s['orb'] + s['drb']
        return s

    def snapshot(self, full=True):
        teams = {}
        for s, tm in self.sides.items():
            teams[s] = dict(abbr=tm.abbr, name=tm.name, color=tm.color, score=tm.score, timeouts=tm.timeouts, fouls_q=tm.fouls_q,
                            bonus=bool(self.bonus(tm)), on=[p.id for p in tm.on], coach=tm.coach)
        pl = {}
        for tm in self.sides.values():
            for p in tm.roster:
                pl[p.id] = dict(name=p.name, last=p.last, team=tm.abbr, side=tm.side, pos=p.pos, num=p.num, on=p.on, energy=round(p.energy), out=p.out,
                                dq=p.dq, st=self.pstat(p), starter=p in tm.starters, ovr=p.ovr)
        return dict(q=self.q, clock=fmt_clock(self.clock), sec=round(self.clock, 1), over=self.over, poss=self.poss, ot=self.q > 4, score=dict(self.score),
                    teams=teams, players=pl, seed=self.seed, qscores=self.q_scores, lead_changes=self.lead_changes, ties=self.ties, run=self.run,
                    arrow=self.arrow, n_events=len(self.events), injured=self.injured)

    def team_totals(self):
        out = {}
        for s, tm in self.sides.items():
            t = {k: sum(p.st[k] for p in tm.roster) for k in ('pts', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta', 'orb', 'drb', 'ast', 'stl', 'blk', 'tov', 'pf')}
            t['team_reb'] = getattr(tm, 'team_reb', 0)
            t['reb'] = t['orb'] + t['drb'] + t['team_reb'] if False else t['orb'] + t['drb']
            t.update(tm.stats); t['score'] = tm.score; t['timeouts_left'] = tm.timeouts
            out[s] = t
        return out

    def validate(self):
        """reconciliation checks; returns list of problems (empty = clean)."""
        bad = []
        for s, tm in self.sides.items():
            tp = sum(p.st['pts'] for p in tm.roster)
            if tp != tm.score: bad.append('%s points %d != score %d' % (tm.abbr, tp, tm.score))
            for p in tm.roster:
                st = p.st
                calc = 2 * (st['fgm'] - st['tpm']) + 3 * st['tpm'] + st['ftm']
                if calc != st['pts']: bad.append('%s pts calc %d != %d' % (p.name, calc, st['pts']))
                if st['fgm'] > st['fga'] or st['tpm'] > st['tpa'] or st['ftm'] > st['fta'] or st['tpa'] > st['fga']: bad.append('%s makes>attempts' % p.name)
                if st['pf'] > 6: bad.append('%s pf>6' % p.name)
            ast = sum(p.st['ast'] for p in tm.roster); fgm = sum(p.st['fgm'] for p in tm.roster)
            if ast > fgm: bad.append('%s ast %d > fgm %d' % (tm.abbr, ast, fgm))
            mins = sum(p.sec for p in tm.roster) / 60.0
            exp = (2880 + max(0, self.q - 4) * 300) / 60.0 * 5 if self.over else None
            if exp and abs(mins - exp) > 5 * 1.0 + .5 and self.over: bad.append('%s minutes %.1f != %.1f' % (tm.abbr, mins, exp))
            if any(p.sec < 0 for p in tm.roster): bad.append('negative minutes')
        # possessions/rebounds: team rebounds + player rebounds must account for every missed FG/last-FT miss
        pm = sum(p.st['pm'] for tm in self.sides.values() for p in tm.roster)
        if pm != 0: bad.append('plus/minus sums to %d' % pm)
        # play-by-play reconciliation: scoring events' points per side
        ev_pts = {'H': 0, 'A': 0}
        for e in self.events:
            if e.get('pts') and e['team']:
                ev_pts['H' if e['team'] == self.sides['H'].abbr else 'A'] += e['pts']
        for s in 'HA':
            if ev_pts[s] != self.score[s]: bad.append('PBP points %s %d != score %d' % (s, ev_pts[s], self.score[s]))
        return bad
