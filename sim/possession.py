"""Possession state machine: play selection -> actors -> turnover/foul/shot -> block/rebound/free throws.
Every stat is produced by an event decided here; commentary text is created at the same moment."""
import math
from . import commentary as C
from .model import clamp

K = dict(
    hc_mean=15.0, hc_sd=3.8, trans_mean=5.2, early_mean=9.0, second_mean=6.6,
    tov={'TRANS': .076, 'PNR': .120, 'ISO': .085, 'POST': .100, 'DHO': .106, 'SPOT': .091, 'CUT': .086, 'OFFSCR': .097, 'PUTBACK': .042, 'LATE': .093},
    nsfoul=.078, sc_viol=.003,
    foul={'rim': .31, 'mid': .085, 'three': .032},
    shift=.006, shift_rim=0.0,
    blk={'rim': .45, 'mid': .15, 'three': .022},
    oreb_c=.88, team_reb=.03,
    p_trans={'steal': .62, 'dreb': .17, 'make': .035, 'dead': .015, 'jump': .04, 'ft': .02, 'oreb': 0.0},
    base_open={'catch': .50, 'pullup': .22, 'stepback': .20, 'drive': .30, 'post': .20, 'cut': .62, 'dunk': .60, 'putback': .45, 'trans': .55, 'floater': .26, 'fade': .18, 'heave': .0},
    ast_p=dict(rim=.95, mid=.92, three=.98),
    ast_swing={'SPOT': .85, 'OFFSCR': .85, 'PNR': .47, 'ISO': .25, 'POST': .20, 'TRANS': .50, 'CUT': .0, 'DHO': .0},
    ast_swing_zone={'rim': .75, 'mid': .95, 'three': 1.1},
    tech=.0006, flagrant=.0004, home_pct=.006,
)
SHOOTER_PLAYS = ['PNR', 'ISO', 'POST', 'DHO', 'SPOT', 'CUT', 'OFFSCR']

from .usage import tick as USG_tick
def other(s): return 'A' if s == 'H' else 'H'

class PossessionMixin:
    # ------------------------------------------------------------------ helpers
    def wc(self, items, fn):
        ws = [max(0.0, fn(i)) for i in items]
        tot = sum(ws)
        if tot <= 0: return items[self.rng.randrange(len(items))]
        r = self.rng.random() * tot
        for it, w in zip(items, ws):
            r -= w
            if r <= 0: return it
        return items[-1]

    def mu(self, off, de):
        """matchup map: offensive player id -> primary defender (auto by size, star-stopper, user overrides)."""
        key = (tuple(p.id for p in off.on), tuple(p.id for p in de.on))
        if self._mu_key == key: return self._mu
        o = sorted(off.on, key=lambda p: p.size); d = sorted(de.on, key=lambda p: p.size)
        m = {a.id: b for a, b in zip(o, d)}
        # star stopper: best perimeter defender guards the opponent's most dangerous non-big creator
        star = max(off.on, key=lambda p: p.R['creat'] + p.fga36 * 1.5 - (12 if p.grp == 'B' else 0))
        stop = max(de.on, key=lambda p: p.R['perd'] * .7 + p.R['swt'] * .3 - (30 if p.grp == 'B' else 0))
        if star.grp != 'B' and stop.R['perd'] >= 60 and m[star.id] is not stop:
            cur = m[star.id]; other_o = [k for k, v in m.items() if v is stop][0]
            m[star.id] = stop; m[other_o] = cur
        for did, oid in (de.assign or {}).items():  # user override: defender -> offensive player
            dd = de.players.get(did)
            if dd and dd.on and oid in m:
                prev = m[oid]; k2 = [k for k, v in m.items() if v is dd]
                if k2: m[k2[0]] = prev
                m[oid] = dd
        self._mu_key = key; self._mu = m
        return m

    def zone(self, p, w3=1.0, wr=1.0, wm=1.0):
        a = p.r3 * w3; b = (1 - p.r3) * p.rim * wr; c = (1 - p.r3) * (1 - p.rim) * wm
        r = self.rng.random() * (a + b + c + 1e-9)
        return 'three' if r < a else ('rim' if r < a + b else 'mid')

    # ------------------------------------------------------------------ main loop
    def possession(self):
        s = self.poss; off = self.sides[s]; de = self.sides[other(s)]
        self.poss_id += 1
        self.tov_start = self.ctx in ('steal',)
        ctx = self.ctx; second = False; sc0 = 24.0
        self.last_reb = None
        if self.usage_on: USG_tick(off)
        while True:
            res = self.segment(off, de, ctx, second, sc0)
            if self.clock <= 0.01 and res != 'end':
                res = 'end'  # buzzer
            if res == 'oreb':
                second = True; sc0 = 14.0; ctx = 'oreb'; continue
            if res == 'cont':
                ctx = 'dead'; sc0 = max(14.0, self.sc_rem); continue
            break

    def end_poss(self, next_side, ctx, dead):
        self.poss = next_side; self.ctx = ctx; self.dead = dead

    # ------------------------------------------------------------------ play selection
    def pick_play(self, off, de, ctx, second, diff):
        rng = self.rng
        if second: return 'PUTBACK' if (self.last_reb and rng.random() < .62) else 'SPOT'
        tr = K['p_trans'].get(ctx, .02) * off.id['trans']
        if self.q >= 4 and self.clock < 120 and diff < 0: tr *= 1.25
        if rng.random() < tr: return 'TRANS'
        on = off.on
        bigs = [p for p in on if p.grp == 'B']; hand = max(p.R['hand'] for p in on)
        w = {'PNR': off.id['pnr'] * (1 if bigs else .55), 'ISO': .7 * off.id['iso'] * (1 + .3 * (max(p.R['creat'] for p in on) > 88)),
             'POST': off.id['post'] * (1 if max(p.R['post'] * (p.grp == 'B' or p.R['str'] > 80) for p in on) >= 55 else .25),
             'DHO': off.id['dho'], 'SPOT': .2 + .3 * off.id['three'], 'CUT': .11, 'OFFSCR': .09 + .25 * off.id['three']}
        return self.wc(list(w), lambda k: w[k])

    def draw_el(self, play, off, de, ctx, second, diff, sc0):
        rng = self.rng; pf = self.pace_f
        if second: el = rng.gauss(K['second_mean'], 3.0)
        elif play == 'TRANS': el = rng.gauss(K['trans_mean'], 1.8)
        elif ctx in ('dreb', 'steal') and rng.random() < .22: el = rng.gauss(K['early_mean'], 2.6) * pf
        else: el = rng.gauss(K['hc_mean'], K['hc_sd']) * pf + (1.0 if ctx == 'make' else 0)
        t = self.clock
        late_q = self.q >= 4 or self.over_ot
        if late_q and diff > 0 and t < 150 and play != 'TRANS':        # leader milks the clock
            el = max(el, sc0 - rng.uniform(1.0, 4.0))
        elif late_q and diff < 0 and t < 120 and play != 'TRANS':      # trailing: hurry
            el = rng.gauss(8.5 if t > 30 else 5.5, 2.5)
        elif t < 60 and 34 < t and rng.random() < .55 and play != 'TRANS':  # two-for-one
            el = rng.gauss(9.0, 2.0)
        if t <= 24.0 and not second:                                   # hold for the last shot
            el = max(el, t - rng.uniform(1.0, 3.5)) if (diff <= 3 or self.q < 4) else el
        el = clamp(el, 1.4 if play != 'TRANS' else 2.0, sc0 - .2 if rng.random() > K['sc_viol'] else sc0 + 1.0)
        return el

    # ------------------------------------------------------------------ actors
    def build_actors(self, play, off, de, ctx, mu, late, diff):
        rng = self.rng; on = off.on; V = self.voice
        a = dict(play=play, handler=None, shooter=None, creator=None, zone='three', style='catch', lines=[], cover=None, defender=None, ast_p=1.0, opts={})
        w3 = 1.0
        if self.q >= 4 and self.clock < 30 and diff in (-2, -3) or (self.clock < 6 and diff == -2): w3 = 2.2
        if play == 'TRANS':
            if self.ctx_stealer and ctx == 'steal' and self.ctx_stealer.on: h = self.ctx_stealer
            elif self.last_reb and ctx == 'dreb':
                h = self.last_reb if self.last_reb.grp != 'B' else self.wc([p for p in on if p is not self.last_reb], lambda p: p.R['hand'] ** 2)
            else: h = self.wc(on, lambda p: p.R['hand'] ** 2 * (1.5 if p.grp == 'G' else 1))
            a['handler'] = h
            fin = self.wc(on, lambda p: (1.3 if p is h else .6) * p.R['spd'] * (p.R['fin'] ** 1.3 / 300) * p.fga36 ** .5)
            a['shooter'] = fin; a['creator'] = h if fin is not h else None
            a['zone'] = self.zone(fin, w3 * .9, 1.9, .35); a['style'] = 'trans'
            if a['zone'] == 'rim' and fin.R['dunk'] > 68 and rng.random() < .38: a['style'] = 'dunk'
            a['lines'] = [(.05, V.push(rng, h.last))]
            if fin is not h: a['lines'].append((.55, V.kick(rng, h.last, fin.last, 'lane').replace('kicks it', 'throws ahead').replace('in the lane', '')))
        elif play == 'PNR':
            h = self.wc(on, lambda p: (.12 + p.T['pnr']) * (p.R['hand'] / 60) ** 2 * (p.fga36 + .6 * p.ast36 * p.ag) / 15)
            sc = self.wc([p for p in on if p is not h], lambda p: .1 + {'PG': .05, 'SG': .1, 'SF': .3, 'PF': .75, 'C': 1.0}[p.pos] * (p.R['str'] / 60))
            d1, d2 = mu[h.id], mu[sc.id]
            sch = de.id['scheme']
            cover = {'switch': 'switch' if rng.random() < .7 else 'drop', 'drop': 'drop' if rng.random() < .8 else 'hedge', 'hedge': 'hedge' if rng.random() < .6 else 'under'}[sch]
            if h.R['creat'] >= 88 and rng.random() < .07: cover = 'blitz'
            a['cover'] = cover; a['handler'] = h; a['opts'] = dict(screener=sc)
            a['lines'] = [(.08, V.bring_up(rng, h.last)), (.3, V.screen(rng, sc.last, h.last))]
            defender = d1
            if cover == 'switch': defender = d2; a['lines'].append((.4, V.cov(rng, 'switch', d2.last, h.last, sc.last)))
            elif cover in ('drop', 'hedge', 'blitz', 'under'): a['lines'].append((.4, V.cov(rng, cover, d1.last, h.last, sc.last)))
            a['defender'] = defender
            mism = 1.0 + (.25 if cover == 'switch' and defender.R['perd'] < 50 else 0)
            psh = {'drop': .58, 'switch': .54 * mism, 'hedge': .42, 'under': .55, 'blitz': .10}[cover]
            psh += clamp((h.fga36 - 16) / 45.0, -.10, .26) / (1 + .1 * (h.ag - 1)) - .10 * (h.ast36 * h.ag > 7) + .03 * (h.R['creat'] > 85) - .25
            if rng.random() < clamp(psh, .06, .85):
                a['shooter'] = h
                a['zone'] = self.zone(h, w3, 1.0 if cover != 'drop' else .8, 1.25 if cover == 'drop' else .9)
                a['style'] = {'three': 'pullup' if rng.random() < .65 else 'stepback', 'mid': 'pullup', 'rim': 'drive' if rng.random() > .18 else 'floater'}[a['zone']]
                if a['zone'] == 'rim' and a['style'] == 'floater': a['zone'] = 'mid'
                if rng.random() < .22 and cover not in ('blitz',): a['lines'].insert(2, (.5, V.reject(rng, h.last)))
            else:
                def tw(p):
                    if p is sc:
                        pop = sc.R['three'] >= 60 and sc.r3 > .2
                        return 1.5 * (.4 + sc.R['fin'] / 100) * (1.8 if cover in ('hedge', 'blitz') else 1) if not pop else .9 + sc.r3 * 2
                    return (.25 + p.R['catch'] / 100) * p.fga36 ** .8 * (1.4 if cover in ('blitz', 'hedge') else 1)
                t = self.wc([p for p in on if p is not h], tw)
                a['shooter'] = t; a['creator'] = h; a['style'] = 'catch'
                if t is sc:
                    if sc.R['three'] >= 60 and sc.r3 > .2 and rng.random() < .6: a['zone'] = 'three' if rng.random() < .6 else 'mid'
                    else:
                        a['zone'] = 'rim'; a['style'] = 'dunk' if (sc.R['dunk'] > 65 and rng.random() < .5) else 'cut'
                        a['lines'].append((.6, V.lob(rng, h.last, sc.last)))
                else:
                    a['zone'] = self.zone(t, w3 * 1.5, .5, .4); a['lines'].append((.6, V.kick(rng, h.last, t.last)))
        elif play == 'ISO':
            h = self.wc(on, lambda p: p.T['iso'] * p.fga36 * (p.R['creat'] / 70) ** 2)
            d = mu[h.id]; a['handler'] = h; a['shooter'] = h; a['defender'] = d
            a['lines'] = [(.1, V.bring_up(rng, h.last)), (.3, V.iso(rng, h.last, d.last))]
            a['zone'] = self.zone(h, w3, 1.0, 1.2)
            a['style'] = {'three': 'stepback' if rng.random() < .5 else 'pullup', 'mid': 'pullup', 'rim': 'drive'}[a['zone']]
            if rng.random() < min(.40, .04 + .025 * h.ag):       # drive-and-kick: the iso creator hands the shot to a teammate
                t = self.wc([q for q in on if q is not h], lambda q: (.25 + q.R['catch'] / 100) * q.fga36 ** .8 * (q.r3 + .2))
                a['shooter'] = t; a['creator'] = h; a['style'] = 'catch'; a['defender'] = mu[t.id]; a['zone'] = self.zone(t, w3 * 1.4, .5, .5)
                a['lines'].append((.6, V.kick(rng, h.last, t.last)))
        elif play == 'POST':
            p = self.wc(on, lambda q: (q.T['post'] + .02) * q.R['post'] * q.fga36 / 20)
            d = mu[p.id]; a['handler'] = p; a['shooter'] = p; a['defender'] = d
            a['lines'] = [(.2, V.post(rng, p.last, d.last))]
            if rng.random() < de.id['help'] * .12 * (p.R['post'] / 70):
                t = self.wc([q for q in on if q is not p], lambda q: (.2 + q.R['catch'] / 100) * q.r3 * q.fga36)
                a['shooter'] = t; a['creator'] = p; a['zone'] = 'three'; a['style'] = 'catch'; a['defender'] = mu[t.id]
                a['lines'].append((.55, '%s is doubled and kicks it out to %s.' % (p.last, t.last)))
            else:
                a['zone'] = 'rim' if rng.random() < .6 + .1 * (p.pos == 'C') else 'mid'
                a['style'] = 'post' if a['zone'] == 'rim' else 'fade'
        elif play == 'DHO':
            h = self.wc(on, lambda p: p.R['pass'] * p.ag * (.6 + p.R['hand'] / 100) * (1.4 if p.grp == 'B' else 1))
            r = self.wc([p for p in on if p is not h], lambda p: (p.R['spd'] + p.R['catch']) * p.fga36 ** .8 * (.6 if p.grp == 'B' else 1))
            a['handler'] = h; a['shooter'] = r; a['creator'] = h; a['defender'] = mu[r.id]
            a['lines'] = [(.2, V.dho(rng, h.last, r.last))]
            a['zone'] = self.zone(r, w3, .9, .8); a['style'] = 'catch' if a['zone'] != 'rim' else 'drive'
            if a['zone'] != 'rim' and rng.random() < .3: a['style'] = 'pullup'
        elif play == 'OFFSCR':
            h = self.wc(on, lambda p: p.R['pass'] * p.ag * (.5 + p.R['hand'] / 100))
            sh = self.wc(on, lambda p: (p.R['catch'] + p.R['spd']) * p.fga36 ** .9 * p.r3 ** .5 * (1.0 if p is not h else 1.4))
            sc = self.wc([p for p in on if p is not h and p is not sh], lambda p: .3 + (p.grp == 'B') * 1.0)
            a['handler'] = h; a['shooter'] = sh; a['creator'] = h if sh is not h else None; a['defender'] = mu[sh.id]
            a['lines'] = [(.2, V.offscr(rng, sc.last, sh.last))] if sh is not h else [(.1, V.bring_up(rng, h.last)), (.3, V.iso(rng, h.last, mu[h.id].last))]
            a['zone'] = self.zone(sh, w3, .4, .8); a['style'] = 'catch'
        elif play == 'CUT':
            h = self.wc(on, lambda p: p.R['pass'] * p.ag * (.5 + p.R['hand'] / 100))
            c = self.wc([p for p in on if p is not h], lambda p: p.T['cut'] * (p.R['fin'] / 60) ** 2 * (p.R['ath'] / 60) * p.fga36 ** .6)
            a['handler'] = h; a['shooter'] = c; a['creator'] = h; a['defender'] = mu[c.id]; a['zone'] = 'rim'
            a['style'] = 'dunk' if (c.R['dunk'] > 70 and rng.random() < .4) else 'cut'
            a['lines'] = [(.2, V.cut(rng, c.last, h.last))]
        elif play == 'PUTBACK':
            r = self.last_reb; a['handler'] = r; a['shooter'] = r; a['defender'] = mu[r.id]
            a['zone'] = 'rim' if rng.random() < .8 else 'mid'; a['style'] = 'putback'
        else:  # SPOT / ball movement
            h = self.wc(on, lambda p: p.R['pass'] * p.ag * (.5 + p.R['hand'] / 100))
            sh = self.wc(on, lambda p: p.T['spot'] * p.fga36 ** .9 * (p.R['catch'] / 60) ** 1.5 * (1.0 if p is not h else 1.6))
            a['handler'] = h; a['shooter'] = sh; a['creator'] = h if sh is not h else None; a['defender'] = mu[sh.id]
            a['lines'] = [(.1, V.bring_up(rng, h.last)), (.5, V.swing(rng, h.last, sh.last))] if sh is not h else [(.1, V.bring_up(rng, h.last)), (.5, V.iso(rng, h.last, mu[h.id].last))]
            a['zone'] = self.zone(sh, w3 * 1.15, .7, .6); a['style'] = 'catch' if a['zone'] != 'rim' else 'drive'
            if play == 'SPOT' and ctx == 'oreb':
                a['lines'] = [(.2, '%s kicks it back out to %s.' % (self.last_reb.last if self.last_reb else h.last, sh.last))]
        if late and play != 'TRANS':
            h = self.wc(on, lambda p: (p.R['creat'] / 70) ** 3 * p.fga36)
            a['handler'] = h; a['shooter'] = h; a['creator'] = None; a['defender'] = mu[h.id]; a['cover'] = None
            a['zone'] = self.zone(h, w3 * 1.3, .7, .9)
            a['style'] = 'stepback' if a['zone'] != 'rim' else 'drive'
            a['lines'] = [(.1, V.bring_up(rng, h.last)), (.8, 'The shot clock is winding down, %s has to create.' % h.last)]
            a['late'] = True
        if a['defender'] is None: a['defender'] = mu[a['shooter'].id]
        return a

    # ------------------------------------------------------------------ one segment
    def segment(self, off, de, ctx, second, sc0):
        rng = self.rng; V = self.voice
        self.cur_second = second
        diff = off.score - de.score
        if not second and ctx != 'oreb' and self.should_foul(off, de, diff):
            return self.intentional_foul(off, de)
        mu = self.mu(off, de)
        play = self.pick_play(off, de, ctx, second, diff)
        el = self.draw_el(play, off, de, ctx, second, diff, sc0)
        violation = el > sc0
        if el >= self.clock: el = self.clock
        late = (sc0 - el) < 4.5 and play != 'TRANS' and not second and not violation
        self.seg = dict(clock=self.clock, sc0=sc0, el=el)
        self.sc_rem = sc0
        a = self.build_actors(play, off, de, ctx, mu, late, diff)
        h = a['handler']; home = off.side == 'H' and self.opts.get('home', True)
        # ----- turnovers
        d_h = mu[h.id] if h else None
        tov_base = K['tov'].get('LATE' if a.get('late') else play, .1)
        pt = tov_base * (h.tov36 / 2.2) ** .85 * h.tv * (1 + (d_h.R['stl'] - 55) / 220 + (d_h.R['perd'] - 55) / 400) * (1 + .5 * (100 - h.energy) / 100) * (.96 if home else 1.03)
        if play in ('PNR',) and a['cover'] == 'blitz': pt *= 1.6
        if violation:
            self.shot_clock_violation(off, de, a, el); return 'end'
        if rng.random() < clamp(pt, .015, .4):
            self.set_el(el * rng.uniform(.3, .85))
            return self.turnover(off, de, a, mu)
        # ----- non-shooting defensive foul
        if rng.random() < K['nsfoul'] * (1.04 if home else 1.0):
            return self.pre_shot_foul(off, de, a, el, sc0, mu)
        # ----- technical / flagrant (rare)
        if rng.random() < K['tech']:
            self.technical(off, de)
        # ----- shot
        for fr, txt in a['lines']: self.ev('play', txt, off.abbr, [h.id] if h else [], frac=fr)
        return self.shot(off, de, a, mu, el, second, ctx, home)

    def set_el(self, el):
        self.seg['el'] = el

    # ------------------------------------------------------------------ shooting
    def contest_quality(self, sh, d, zone, style):
        """returns (attacker skill, defender skill) used for openness/contest."""
        if zone == 'rim':
            att = (sh.R['ath'] + sh.R['fin']) / 2.0; df = ((d.R['intd'] + d.R['rimp']) / 2.0 + d.R['cont']) / 2 * d.eff()
        else:
            att = sh.R['catch'] * .6 + sh.R['spd'] * .4 if style == 'catch' else sh.R['creat'] * .45 + sh.R['spd'] * .25 + sh.R['hand'] * .3
            df = (d.R['perd'] * .5 + d.R['nav'] * .2 + d.R['spd'] * .15 + d.R['cont'] * .15) * d.eff()
        return att, df

    def make_prob(self, off, de, sh, d, zone, style, openness, late, a):
        if zone == 'three': p = sh.p3 + (.011 if style == 'catch' else -.011 if style in ('pullup', 'stepback') else 0)
        elif zone == 'mid': p = sh.pm + (.012 if style == 'catch' else -.006 if style in ('pullup', 'stepback') else 0) + (.04 if style == 'floater' else 0)
        else:
            p = sh.pr + {'dunk': .11, 'cut': .035, 'trans': .045, 'putback': .03, 'post': -.005, 'drive': -.012, 'catch': .0}.get(style, 0)
        # defender impact
        att, df = self.contest_quality(sh, d, zone, style)
        if zone == 'rim':
            others = [x for x in de.on if x is not d]
            rp = max((x.R['rimp'] * x.eff() for x in others), default=50)
            p -= .062 * (df - 55) / 45.0 + .050 * (rp - 55) / 45.0 * (.7 + .5 * de.id['help'])
        else:
            p -= .058 * (df - 55) / 45.0
        p += {'open': .030 if zone != 'rim' else .034, 'contested': -.012, 'tight': -.040 if zone != 'rim' else -.055}[openness]
        p -= .09 * (100 - sh.energy) / 100.0 + sh.comf + sh.ef + (sh.e3 if zone == 'three' else 0.0)          # sh.ef: calibration handicap for players the engine over-scores; # sh.comf: accuracy lost by a player shooting more than he is used to
        p += sh.form + (K['home_pct'] if (off.side == 'H' and self.opts.get('home', True)) else 0)
        if late: p -= .045
        if self.clutch_time(): p += (sh.R['clutch'] - 60) / 45.0 * .012
        p *= sh.inj_mult
        p += K['shift'] + (K['shift_rim'] if zone == 'rim' else 0)
        if sh.st['fga'] >= 4:                                  # a cold night has a floor: a shooter 1+ makes behind his expected total gets easier looks (he cannot go 0-for-18)
            behind = sh.xm - sh.st['fgm'] - .6
            if behind > 0: p += clamp(.042 * behind, 0.0, .17)
        if a.get('heave'): p = .05
        return clamp(p, .03, .88)

    def draw_openness(self, sh, d, zone, style, late, a, de):
        base = K['base_open'].get(style, .3)
        att, df = self.contest_quality(sh, d, zone, style)
        po = base + .0055 * (att - df)
        if a.get('cover') == 'drop' and zone != 'rim': po += .05
        if a.get('cover') == 'switch' and d.R['swt'] < 50: po += .06
        if a.get('cover') in ('hedge', 'blitz'): po += .07 if zone == 'three' else .0
        if a['play'] in ('SPOT', 'OFFSCR', 'DHO') and de.id['scheme'] == 'switch': po -= .03
        if late: po -= .22
        po = clamp(po, .04, .92)
        r = self.rng.random()
        if r < po: return 'open'
        return 'tight' if self.rng.random() < .33 else 'contested'

    def shot(self, off, de, a, mu, el, second, ctx, home):
        rng = self.rng; V = self.voice
        sh = a['shooter']; d = a['defender']; zone = a['zone']; style = a['style']; late = a.get('late', False)
        # end-of-period heave
        if self.clock - el <= 1.2 and el >= self.clock - .01 and (self.clock < 3.0 or el >= self.clock) and self.clock < 3.5 and rng.random() < .35:
            zone = 'three'; style = 'heave'; a['heave'] = True; a['zone'] = zone
        openness = self.draw_openness(sh, d, zone, style, late, a, de)
        p = self.make_prob(off, de, sh, d, zone, style, openness, late, a); self._lastp = p
        pts = 3 if zone == 'three' else 2
        # shooting foul?
        pf = K['foul'][zone] * (sh.ftr / .26) ** .85 * (1 + (55 - d.R['fould']) / 150.0) * (1.04 if home else 1.0)
        pf *= {'open': .55, 'contested': 1.0, 'tight': 1.25}[openness] * {'drive': 1.2, 'post': 1.25, 'dunk': 1.0, 'catch': .6, 'cut': 1.1, 'putback': 1.1, 'floater': 1.0}.get(style, 1.0)
        if a.get('heave') or late: pf *= .6
        pf = clamp(pf, 0, .55)
        # shot-attempt call
        cr = a['creator']
        self.ev('shot', V.shot(rng, zone, style, sh.last), off.abbr, [sh.id], frac=.93, zone=zone, style=style)
        if rng.random() < pf:
            fouler = d if rng.random() < .75 else self.wc([x for x in de.on if x is not d], lambda x: 100 - x.R['fould'])
            made_thru = rng.random() < p * .52
            self.commit_foul(de, fouler, 'shooting', off, sh)
            if made_thru:
                self.record_fg(off, sh, zone, style, a, second, made=True, assisted=False)
                self.ev('make', V.made(rng, zone, pts) + ' And the foul!', off.abbr, [sh.id, fouler.id], pts=pts, frac=1.0, zone=zone, style=style, and1=True)
                self.free_throws(off, de, sh, 1, 'and-one')
            else:
                self.ev('foul', 'Shooting foul on %s.' % fouler.last, de.abbr, [fouler.id, sh.id], frac=1.0)
                n = 3 if zone == 'three' else 2
                self.free_throws(off, de, sh, n, 'shooting')
            self.set_el(max(el, .5))
            self.finish_segment(el)
            return self.after_free_throws(off, de, sh)
        made = rng.random() < p
        if made:
            ast = None
            if cr is not None and cr is not sh and rng.random() < K['ast_p'][zone] * a.get('ast_p', 1.0): ast = cr
            elif cr is None and a['play'] in K['ast_swing'] and style not in ('putback',) and not a.get('late') and rng.random() < min(.97, 1.15 * K['ast_swing'][a['play']] * K['ast_swing_zone'][zone]):
                mates = [q for q in off.on if q is not sh]   # ball-movement assist: the pass before the shot
                if mates: ast = self.wc(mates, lambda q: q.R['pass'] * q.ag * (.5 + q.R['hand'] / 100))
            self.record_fg(off, sh, zone, style, a, second, made=True, assisted=ast)
            self.ev('make', V.made(rng, zone, pts, ast.last if ast else None), off.abbr, [sh.id] + ([ast.id] if ast else []), pts=pts, frac=1.0, zone=zone, style=style, ast=bool(ast))
            self.finish_segment(el)
            self.end_poss(de.side, 'make', True)
            return 'end'
        # miss
        self.record_fg(off, sh, zone, style, a, second, made=False, assisted=False)
        # block?
        tb = sum(x.blk36 * (1.5 if x is d else 1.0) for x in de.on) / 5.0 * 4.0 / 4.0
        pb = K['blk'][zone] * (tb / 1.05) * (.35 if style == 'dunk' else 1) * (.5 if style == 'heave' else 1) * (sh.R['ath'] > 85 and .8 or 1)
        blocker = None
        if rng.random() < clamp(pb, 0, .4):
            blocker = self.wc(de.on, lambda x: x.blk36 ** 1.3 * (1.5 if x is d else 1) * (1.0 if zone == 'rim' else .5 if x.grp == 'B' else 1))
            blocker.st['blk'] += 1
            self.ev('block', V.block(rng, blocker.last), de.abbr, [blocker.id, sh.id], frac=1.0)
        else:
            self.ev('miss', V.missed(rng, zone), off.abbr, [sh.id], frac=1.0)
        self.finish_segment(el)
        return self.rebound(off, de, zone, blocker is not None, ft=False, shooter=sh)

    def record_fg(self, off, sh, zone, style, a, second, made, assisted):
        st = sh.st; st['fga'] += 1; sh.xm += getattr(self, '_lastp', .45)
        if zone == 'three': st['tpa'] += 1
        self.log_shot(sh, off, zone, made)
        if made:
            pts = 3 if zone == 'three' else 2
            st['fgm'] += 1
            if zone == 'three': st['tpm'] += 1
            if assisted: assisted.st['ast'] += 1
            paint = zone == 'rim' or (style in ('floater', 'post') and zone == 'mid' and self.rng.random() < .5)
            self.add_points(off, sh, pts, paint=paint, fb=(a['play'] == 'TRANS'), second=second)

    def add_points(self, off, p, pts, paint=False, fb=False, second=False, ft=False):
        de = self.sides[other(off.side)]
        p.st['pts'] += pts; off.score += pts; self.score[off.side] = off.score
        if paint: off.stats['paint'] += pts
        if fb: off.stats['fb'] += pts
        if second: off.stats['second'] += pts
        if self.tov_start: off.stats['off_tov'] += pts
        if p not in off.starters: off.stats['bench'] += pts
        for x in off.on: x.st['pm'] += pts
        for x in de.on: x.st['pm'] -= pts
        self.track_score(off.side, pts)

    def finish_segment(self, el):
        self.adv(el)

    # ------------------------------------------------------------------ free throws
    def free_throws(self, off, de, shooter, n, reason):
        rng = self.rng; V = self.voice
        self.ft_last = None
        for i in range(n):
            p = shooter.pft + .02 - .1 * (100 - shooter.energy) / 100 * .5 + (.004 if (off.side == 'H' and self.opts.get('home', True)) else 0) + (shooter.R['clutch'] - 60) / 45 * .01 * self.clutch_time()
            shooter.st['fta'] += 1
            if rng.random() < clamp(p, .2, .98):
                shooter.st['ftm'] += 1
                self.add_points(off, shooter, 1, second=self.cur_second, ft=True)
                self.ev('ft', 'Free throw %d of %d: GOOD.' % (i + 1, n) if reason != 'and-one' else 'Free throw: GOOD.', off.abbr, [shooter.id], pts=1)
                self.ft_last = True
            else:
                self.ev('ft', 'Free throw %d of %d: no good.' % (i + 1, n) if reason != 'and-one' else 'Free throw: no good.', off.abbr, [shooter.id])
                self.ft_last = False
        self.dead = True

    def after_free_throws(self, off, de, sh):
        if self.ft_last:
            self.end_poss(de.side, 'ft', True); return 'end'
        return self.rebound(off, de, 'ft', False, ft=True, shooter=sh)

    # ------------------------------------------------------------------ rebounding
    def rebound(self, off, de, zone, blocked, ft, shooter):
        rng = self.rng; V = self.voice
        self.cur_second = False
        if self.clock <= 0.01:
            self.end_poss(de.side, 'dead', True); return 'end'
        t = rng.uniform(.8, 2.0)
        if not ft:
            t = min(t, self.clock)
            if self.clock - t <= .01 and not blocked:
                pass
        O = sum(p.orb36 * p.eff() for p in off.on) * off.id['oreb']
        D = sum(p.drb36 * p.eff() for p in de.on) * de.id['dreb']
        p_o = O / (O + K['oreb_c'] * D) * {'rim': 1.07, 'mid': 1.0, 'three': .93, 'ft': .50}[zone]
        if rng.random() < .008 and not ft:      # held ball / jump ball -> possession arrow
            side = self.arrow; self.arrow = other(side)
            self.ev('jump', 'Held ball! Possession arrow goes to %s.' % self.sides[side].abbr, self.sides[side].abbr, frac=1.0)
            self.adv(t)
            if side == off.side: self.cur_second = True; self.last_reb = None; return 'oreb'
            self.end_poss(side, 'dead', True); return 'end'
        if ft: self.adv(0)
        else: self.adv(t)
        if self.clock <= 0.01 and not ft:
            # buzzer: period over after the miss
            self.end_poss(de.side, 'dead', True); return 'end'
        # team rebound (ball out of bounds)
        if rng.random() < K['team_reb'] * (1.5 if blocked else 1.0) and not ft:
            to_off = rng.random() < p_o
            tm = off if to_off else de
            tm.team_reb = getattr(tm, 'team_reb', 0) + 1
            self.ev('reb', 'Team rebound (%s).' % tm.abbr, tm.abbr, frac=1.0, teamreb=True)
            if to_off: self.last_reb = None; self.cur_second = True; return 'oreb'
            self.end_poss(de.side, 'dead', True); return 'end'
        if rng.random() < p_o:
            r = self.wc(off.on, lambda p: p.orb36 * p.eff())
            r.st['orb'] += 1; self.last_reb = r; self.cur_second = True
            self.ev('reb', V.reb(rng, r.last, True), off.abbr, [r.id], frac=1.0, off=True)
            return 'oreb'
        r = self.wc(de.on, lambda p: p.drb36 * p.eff())
        r.st['drb'] += 1; self.last_reb = r; self.ctx_stealer = None
        self.ev('reb', V.reb(rng, r.last, False), de.abbr, [r.id], frac=1.0)
        if rng.random() < .0035:
            self.loose_ball_foul(off, de)
        self.end_poss(de.side, 'dreb', False)
        return 'end'

    def loose_ball_foul(self, off, de):
        pass

    # ------------------------------------------------------------------ turnovers
    def turnover(self, off, de, a, mu):
        rng = self.rng; V = self.voice
        h = a['handler']; d = mu[h.id]
        kinds = [('bad pass', .33), ('lost ball', .20), ('traveling', .09), ('offensive foul', .12), ('out of bounds', .08), ('3-second violation', .025), ('double dribble', .02), ('stepped on the line', .03), ('illegal screen', .03)]
        ps = clamp(.46 * (d.stl36 / 1.1) ** .6, .22, .75)
        steal = rng.random() < ps
        if steal:
            by = d if rng.random() < .55 else self.wc(de.on, lambda x: x.stl36 ** 1.2)
            by.st['stl'] += 1; h.st['tov'] += 1
            how = 'bad pass' if rng.random() < .5 else 'lost ball'
            if how == 'bad pass': txt = '%s throws it away, stolen by %s!' % (h.last, by.last)
            else: txt = '%s has the ball poked loose by %s!' % (h.last, by.last)
            self.ev('turnover', txt, off.abbr, [h.id, by.id], frac=1.0, how='steal')
            self.ctx_stealer = by
            self.finish_segment(self.seg['el'])
            self.end_poss(de.side, 'steal', False); return 'end'
        k = self.wc([x for x in kinds if x[0] not in ('bad pass', 'lost ball')] + [('bad pass', .22), ('lost ball', .12)], lambda x: x[1])[0]
        h.st['tov'] += 1
        txt = {'bad pass': '%s throws a bad pass out of bounds.' % h.last, 'lost ball': '%s loses the handle, out of bounds.' % h.last,
               'traveling': 'Traveling on %s.' % h.last, 'offensive foul': 'Offensive foul on %s.' % h.last, 'out of bounds': '%s steps out of bounds.' % h.last,
               '3-second violation': 'Defensive... no, offensive 3-second violation on %s.' % h.last, 'double dribble': 'Double dribble on %s.' % h.last,
               'stepped on the line': '%s steps on the line.' % h.last, 'illegal screen': 'Illegal screen called on %s.' % h.last}[k]
        if k == 'illegal screen' and a.get('opts', {}).get('screener'): h = a['opts']['screener']; h.st['tov'] += 0
        if k in ('offensive foul', 'illegal screen'):
            ph = h
            ph.st['pf'] += 1; self.check_foul_out(off, ph)
            txt = 'Offensive foul on %s.' % ph.last if k == 'offensive foul' else 'Illegal screen on %s.' % ph.last
        self.ev('turnover', txt, off.abbr, [h.id], frac=1.0, how=k)
        self.finish_segment(self.seg['el'])
        self.end_poss(de.side, 'dead', True); return 'end'

    def shot_clock_violation(self, off, de, a, el):
        h = a['handler']; h.st['tov'] += 1
        self.set_el(self.seg['sc0'])
        self.ev('turnover', 'SHOT CLOCK VIOLATION on %s.' % off.name.split()[-1], off.abbr, [h.id], frac=1.0, how='shot clock')
        self.finish_segment(self.seg['el'] if self.seg['el'] < self.clock else self.clock)
        self.end_poss(de.side, 'dead', True)

    # ------------------------------------------------------------------ fouls
    def commit_foul(self, de, fouler, kind, off=None, victim=None):
        fouler.st['pf'] += 1
        if kind != 'technical': de.fouls_q += 1
        self.check_foul_out(de, fouler)

    def check_foul_out(self, team, p):
        if p.st['pf'] >= 6 and not p.dq:
            p.dq = True; self.pending_forced.append((team, p, 'foul'))
            self.ev('foul', '%s has fouled out.' % p.name, team.abbr, [p.id])
            self.process_forced(team)

    def bonus(self, de):
        f = de.fouls_q
        if self.clock <= 120.0 and f < 4: f = 4
        return f >= 4

    def pre_shot_foul(self, off, de, a, el, sc0, mu):
        rng = self.rng; V = self.voice
        h = a['handler']; d = mu[h.id]
        fouler = d if rng.random() < .55 else self.wc(de.on, lambda x: 100 - x.R['fould'] + 10 * x.T.get('aggr', .5))
        kinds = ['reach-in', 'loose ball', 'holding', 'hand-check', 'illegal contact']
        k = kinds[rng.randrange(len(kinds))]
        el2 = el * rng.uniform(.25, .75)
        self.set_el(el2)
        for fr, txt in a['lines'][:1]: self.ev('play', txt, off.abbr, [h.id], frac=fr * .5)
        bon = self.bonus(de)
        self.commit_foul(de, fouler, 'personal', off, h)
        self.ev('foul', 'Personal foul (%s) on %s. Team foul %d.' % (k, fouler.last, de.fouls_q), de.abbr, [fouler.id, h.id], frac=1.0)
        self.adv(el2)
        if bon:
            victim = self.wc(off.on, lambda x: x.fga36 * (x is h) * 2 + x.fga36 * .3)
            self.cur_second = False
            self.free_throws(off, de, victim, 2, 'bonus')
            return self.after_free_throws(off, de, victim)
        self.dead = True
        self.sc_rem = max(14.0, sc0 - el2)
        return 'cont'

    def technical(self, off, de):
        rng = self.rng
        side = de if rng.random() < .5 else off
        p = self.wc(side.on, lambda x: 100 - x.R['disc'])
        self.ev('foul', 'TECHNICAL foul on %s.' % p.name, side.abbr, [p.id])
        shooter_team = de if side is off else off
        sh = max(shooter_team.on, key=lambda x: x.pft)
        self.free_throws(shooter_team, side, sh, 1, 'technical')

    def should_foul(self, off, de, diff):
        if not (self.q >= 4): return False
        if diff <= 0 or diff > 10: return False
        t = self.clock
        if t > 10 + 4.8 * diff: return False
        if diff <= 3 and t <= 4: return False
        return self.rng.random() < .93

    def intentional_foul(self, off, de):
        rng = self.rng
        fouler = self.wc(de.on, lambda x: 7 - x.st['pf'] + .01)
        victim = self.wc(off.on, lambda x: (1.08 - x.pft) ** 2 * (.4 + x.R['hand'] / 100) + .02)
        t = rng.uniform(.8, 3.0); t = min(t, self.clock)
        self.seg = dict(clock=self.clock, sc0=24.0, el=t)
        bon = self.bonus(de)
        self.commit_foul(de, fouler, 'personal', off, victim)
        self.ev('foul', 'Intentional foul: %s fouls %s. Team foul %d.' % (fouler.last, victim.last, de.fouls_q), de.abbr, [fouler.id, victim.id], frac=1.0)
        self.adv(t)
        self.cur_second = False
        if bon:
            self.free_throws(off, de, victim, 2, 'bonus')
            return self.after_free_throws(off, de, victim)
        self.dead = True; self.sc_rem = 24.0
        return 'cont'
