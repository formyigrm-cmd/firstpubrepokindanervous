"""Coach logic: substitutions/rotations, timeouts (incl. TV timeouts) and injuries."""
import math
from .model import clamp
from .possession import other

K_INJ = 0.00026
MINOR = ['ankle tweak', 'finger jam', 'bruised thigh', 'back tightness', 'hamstring tightness', 'knee soreness', 'eye poke']
MODERATE = ['ankle sprain', 'hamstring strain', 'calf strain', 'thigh strain', 'shoulder sprain', 'knee sprain', 'sprained finger', 'groin strain']
SERIOUS = ['torn ACL', 'torn Achilles', 'fractured foot', 'torn meniscus', 'fractured hand']

class RotationMixin:
    # ------------------------------------------------------------------ situational flags
    def lead(self): return abs(self.score['H'] - self.score['A'])
    def clutch_time(self):
        return 1 if ((self.q >= 4) and self.clock <= 300 and self.lead() <= 8) else 0
    def garbage(self):
        L = self.lead(); t = self.clock
        return (self.q == 4 and ((t <= 480 and L >= 22) or (t <= 300 and L >= 16))) or (self.q >= 3 and L >= 32 and self.q == 4)
    def frac(self): return min(1.25, self.t / 2880.0)
    def ahead(self, p): return p.sec - p.tmin * 60.0 * self.frac()

    # ------------------------------------------------------------------ energy
    def adv(self, el):
        if el <= 0: return
        self.clock = max(0.0, self.clock - el); self.t += el
        pf = (self.pace_g / 99.0)
        for tm in self.sides.values():
            for p in tm.roster:
                if p.on:
                    p.sec += el; p.stint += el; p.q_sec += el
                    p.energy = max(5.0, p.energy - (3.3 / 60.0) * (1.35 - .6 * p.R['stam'] / 99.0) * pf * el)
                    p.bench = 0.0
                else:
                    p.bench += el
                    p.energy = min(100.0, p.energy + (2.2 / 60.0) * (.8 + p.R['stam'] / 250.0) * el)

    def break_recover(self, amount):
        for tm in self.sides.values():
            for p in tm.roster:
                p.energy = min(100.0, p.energy + amount * (1.0 if not p.on else .8))

    # ------------------------------------------------------------------ dead-ball actions
    def dead_ball_actions(self, skip_to=False):
        self.mto_check()
        if not skip_to: self.coach_timeouts()
        for tm in self.sides.values(): self.process_forced(tm)
        self.returning_check()
        for tm in (self.sides[other(self.poss)], self.sides[self.poss]): self.subs(tm)

    def mto_check(self):
        if self.over_ot: return
        for thr in (360.0, 180.0):
            if self.clock <= thr and not self.mto_done[thr]:
                self.mto_done[thr] = True
                if not self.to_since.get(thr):
                    self.ev('timeout', 'Official TV timeout.', None, [], kind2='tv')
                    for tm in self.sides.values():
                        for p in tm.on: p.energy = min(100.0, p.energy + 3.0)
                    self.dead = True; self.run = (None, 0)

    def can_timeout(self, tm):
        if tm.timeouts <= 0: return False
        if self.q >= 4 and tm.to_q4 >= 4 and not self.over_ot: return False
        if self.q >= 4 and self.clock <= 180 and tm.to_last3 >= 2: return False
        return True

    def want_timeout(self, tm):
        opp = self.sides[other(tm.side)]
        diff = tm.score - opp.score
        eager = tm.cc.get('timeout_eager', .5)
        run_side, run_pts = self.run
        opp_run = run_pts if run_side == opp.side else 0
        pr = 0.0
        if opp_run >= 8 and self.clock < 660: pr = max(pr, (.28 + .07 * (opp_run - 8)) * (.6 + eager))
        late = self.q >= 4 and self.clock <= 150
        had = self.ctx == 'make' and self.poss == tm.side
        if late and -10 <= diff < 0 and had: pr = max(pr, (.55 if self.clock > 45 else .8))
        if late and -3 <= diff <= 3 and had and self.clock <= 45: pr = max(pr, .6)
        if self.q >= 4 and self.clock <= 24 and 0 < diff <= 3 and self.poss != tm.side: pr = max(pr, .25)
        if self.poss == tm.side and not self.dead and self.clock <= 8 and diff <= 3 and self.ctx in ('dreb', 'steal'): pr = max(pr, .85)   # advance the ball
        if self.q <= 3 and self.clock <= 18 and self.poss == tm.side and self.ctx in ('dreb', 'steal') and tm.timeouts >= 5: pr = max(pr, .4)
        avg_e = sum(p.energy for p in tm.on) / 5.0
        if avg_e < 46 and tm.timeouts >= 4: pr = max(pr, .30)
        if tm.timeouts <= 2 and self.q >= 4 and self.clock > 180 and opp_run < 12: pr *= .25
        if tm.timeouts == 1 and self.clock > 90: pr *= .4
        return self.rng.random() < pr

    def coach_timeouts(self):
        if not self.opts.get('coach_timeouts', True): return False
        for tm in (self.sides[self.poss], self.sides[other(self.poss)]):
            if not self.can_timeout(tm): continue
            if not self.dead and tm.side != self.poss: continue
            if self.want_timeout(tm):
                return self.call_timeout(tm)
        return False

    def call_timeout(self, tm, reason=None):
        if not self.can_timeout(tm): return False
        tm.timeouts -= 1
        if self.q >= 4 and not self.over_ot: tm.to_q4 += 1
        if self.q >= 4 and self.clock <= 180: tm.to_last3 += 1
        for thr in (360.0, 180.0):
            if self.clock <= thr: self.to_since[thr] = True
        self.ev('timeout', 'TIMEOUT %s. (%d remaining)' % (tm.name, tm.timeouts), tm.abbr, [], kind2='team', remaining=tm.timeouts)
        for t2 in self.sides.values():
            for p in t2.on: p.energy = min(100.0, p.energy + 3.0)
        self.run = (None, 0); self.dead = True
        return True

    # ------------------------------------------------------------------ forced substitutions
    def process_forced(self, tm):
        keep = []
        for (t, p, why) in self.pending_forced:
            if t is not tm: keep.append((t, p, why)); continue
            if p.on:
                cand = self.best_replacement(tm, p, forced=True)
                if cand: self.swap(tm, p, cand, why)
        self.pending_forced = [x for x in keep]

    def available(self, tm):
        return [p for p in tm.roster if not p.on and not p.dq and not p.out and p.d.get('status', 'active') not in ('out',) and 'out' not in str(p.d.get('status', ''))]

    def best_replacement(self, tm, out_p, forced=False, need_rest=True):
        bench = self.available(tm)
        if not bench: return None
        pool = [q for q in bench if (q.tmin > 0 or self.garbage())] or bench
        def val(q):
            v = q.ovr * (.6 + .4 * q.energy / 100.0)
            v += 6 if q.grp == out_p.grp else (2 if abs('GWB'.index(q.grp) - 'GWB'.index(out_p.grp)) == 1 else 0)
            v -= .02 * max(0.0, self.ahead(q))
            if q.bench < 60 and not forced: v -= 8
            return v
        # keep a big and a ball handler on the floor
        lineup = [x for x in tm.on if x is not out_p]
        need_big = not any(x.grp == 'B' for x in lineup) and any(q.grp == 'B' for q in pool)
        need_hnd = not any(x.R['hand'] >= 60 for x in lineup) and any(q.R['hand'] >= 60 for q in pool)
        cands = pool
        if need_big: cands = [q for q in cands if q.grp == 'B'] or cands
        if need_hnd: cands = [q for q in cands if q.R['hand'] >= 60] or cands
        return max(cands, key=val)

    def swap(self, tm, out_p, in_p, why='rotation'):
        i = tm.on.index(out_p); tm.on[i] = in_p
        out_p.on = False; in_p.on = True; out_p.stint = 0.0; in_p.stint = 0.0; out_p.bench = 0.0
        if in_p.first_on is None: in_p.first_on = self.t
        self._mu_key = None
        tag = {'foul': ' (foul trouble)', 'injury': ' (injury)', 'foulout': ' (fouled out)', 'garbage': '', 'clutch': ''}.get(why, '')
        self.ev('sub', '%s enters for %s%s.' % (in_p.name, out_p.name, tag), tm.abbr, [in_p.id, out_p.id], why=why)

    # ------------------------------------------------------------------ voluntary substitutions
    def trouble(self, p):
        f = p.st['pf']; q = self.q
        if f >= 6: return True
        lim = {1: 1, 2: 2, 3: 3}.get(q, 4)
        if q == 2 and self.clock < 150: lim = 3
        if q >= 4 and self.clutch_time() and p.ovr >= 70: lim = 5
        return f > lim

    def want_out(self, tm, p):
        sc = 0
        if self.trouble(p): sc += 5
        if p.energy < 54: sc += 1.5
        if p.energy < 42: sc += 2.5
        a = self.ahead(p)
        if a > 100: sc += 1
        if a > 150: sc += 1.2
        if a > 260: sc += 1
        if p.stint < 150 and p.energy > 45 and not self.trouble(p): return False
        return sc >= 2.0

    def subs(self, tm):
        if not tm.cc.get('auto', True) and not self.opts.get('auto_subs', True): return
        if self.opts.get('manual_hold', {}).get(tm.side): return
        n = 0
        if getattr(tm, 'timeline', None) and self.q <= 4 and not self.garbage():
            return self.timeline_subs(tm)
        if self.clutch_time() and tm.cc.get('clutch_pull', True):
            self.clutch_lineup(tm); return
        gt = self.garbage()
        if gt:
            # both benches: sit starters, play the deep bench
            for p in list(tm.on):
                if p in tm.starters or p.tmin >= 14:
                    c = self.pick_garbage(tm, p)
                    if c: self.swap(tm, p, c, 'garbage')
            return
        # starters return when game tightens after garbage
        outs = [p for p in tm.on if self.want_out(tm, p)]
        outs.sort(key=lambda p: -(self.ahead(p) + (100 - p.energy) * 2))
        top2 = sorted(tm.roster, key=lambda p: -p.ovr)[:2]
        for p in outs:
            if n >= 3: break
            # stagger: do not sit both of the two best players together unless forced
            if p in top2 and all((q is p) or (q not in tm.on) for q in top2 if q is not p) is False:
                pass
            others_top = [q for q in top2 if q is not p and not q.on and not q.dq and not q.out]
            if p in top2 and others_top and p.energy > 40 and not self.trouble(p) and self.garbage() is False: continue
            c = self.best_replacement(tm, p)
            if not c: continue
            if c.energy < 55 and p.energy > 35 and not self.trouble(p): continue
            if self.ahead(c) > 80 and p.energy > 40 and not self.trouble(p): continue
            self.swap(tm, p, c, 'foul' if self.trouble(p) else 'rotation'); n += 1
        # bring back rested players who are behind schedule
        if n < 3:
            for q in sorted(self.available(tm), key=lambda q: self.ahead(q)):
                if q.tmin < 6 or q.energy < 72 or q.bench < 90: continue
                if self.ahead(q) > -80: continue
                if self.trouble(q): continue
                worst = max(tm.on, key=lambda p: self.ahead(p) - 2 * (p.ovr - q.ovr) - (150 if p.stint < 120 else 0))
                if worst.stint < 120 or self.ahead(worst) < self.ahead(q) + 60: continue
                if worst.grp != q.grp and (worst.grp == 'B' and sum(1 for x in tm.on if x.grp == 'B') == 1): continue
                if q.ovr + 8 < worst.ovr and worst.energy > 60: continue
                self.swap(tm, worst, q, 'rotation'); n += 1
                if n >= 3: break

    def timeline_subs(self, tm):
        """GM-mode rotation timeline: put the five named for this 3-minute block on the floor (injured / fouled-out men are replaced by the next man up)."""
        blk = min(len(tm.timeline) - 1, int(self.t // 180.0))
        ok = lambda p: not p.dq and not p.out
        want = [tm.players[i] for i in tm.timeline[blk] if ok(tm.players[i])]
        if len(want) < 5:
            for p in sorted((p for p in tm.roster if ok(p) and p not in want), key=lambda p: (-(p.tmin > 0), -p.tmin, -p.ovr)):
                want.append(p)
                if len(want) == 5: break
        want = want[:5]
        outs = [p for p in tm.on if p not in want]; ins = [p for p in want if not p.on]
        for o, i in zip(outs, ins): self.swap(tm, o, i, 'rotation')

    def pick_garbage(self, tm, p):
        bench = [q for q in self.available(tm) if q.tmin < 14 and q not in tm.starters]
        if not bench: return None
        bench.sort(key=lambda q: (q.grp != p.grp, q.tmin))
        return bench[0]

    def clutch_lineup(self, tm):
        elig = [p for p in tm.roster if not p.dq and not p.out and p.energy >= 38 and p.tmin > 0]
        if len(elig) < 5: return
        best = sorted(elig, key=lambda p: -(p.ovr * (.7 + .3 * p.energy / 100) - (30 if self.trouble(p) and p.st['pf'] >= 5 and self.q >= 4 and False else 0)))[:5]
        if sum(1 for p in best if p.grp == 'B') == 0:
            bigs = [p for p in elig if p.grp == 'B']
            if bigs: best[-1] = max(bigs, key=lambda p: p.ovr)
        if not any(p.R['hand'] >= 60 for p in best):
            hs = [p for p in elig if p.R['hand'] >= 60]
            if hs: best[-1 if best[-1].grp != 'B' else -2] = max(hs, key=lambda p: p.ovr)
        outs = [p for p in tm.on if p not in best]; ins = [p for p in best if not p.on]
        for o, i in zip(outs, ins): self.swap(tm, o, i, 'clutch')

    def returning_check(self):
        for tm in self.sides.values():
            for p in tm.roster:
                if p.out == 'returning' and (self.t - p.out_t) > 360:
                    p.out = None; p.inj_mult = .95
                    self.ev('injury', '%s returns to the game after being evaluated.' % p.name, tm.abbr, [p.id], kind2='return')

    # ------------------------------------------------------------------ injuries
    def check_injuries(self):
        if not self.opts.get('injuries', True): return
        rng = self.rng
        for tm in self.sides.values():
            for p in tm.on:
                pr = K_INJ * (1 + (70 - p.R['dur']) / 150.0) * (1 + .7 * (100 - p.energy) / 150.0) * self.opts.get('injury_rate', 1.0)
                if rng.random() < pr: self.injure(tm, p)

    def injure(self, tm, p):
        rng = self.rng; r = rng.random()
        if r < .62:
            sev = 'minor'; inj = MINOR[rng.randrange(len(MINOR))]; games = 0 if rng.random() < .7 else 1
        elif r < .94:
            sev = 'moderate'; inj = MODERATE[rng.randrange(len(MODERATE))]; games = max(1, int(rng.lognormvariate(1.1, .75)))
        else:
            sev = 'serious'; inj = SERIOUS[rng.randrange(len(SERIOUS))]; games = rng.randint(25, 82)
        self.ev('injury', '%s is down on the court clutching a %s.' % (p.name, inj.split(' ', 1)[-1] if sev != 'minor' else inj), tm.abbr, [p.id], kind2='injury', sev=sev)
        if sev == 'minor' and rng.random() < .45:
            p.inj_mult = .96
            self.ev('injury', 'Trainers check on %s; he stays in the game (%s).' % (p.name, inj), tm.abbr, [p.id], kind2='stays')
            return
        p.out_t = self.t
        if sev == 'minor': p.out = 'returning'; self.ev('injury', '%s heads to the locker room for evaluation (%s). Questionable to return.' % (p.name, inj), tm.abbr, [p.id], kind2='eval')
        else:
            p.out = 'injured'; self.ev('injury', '%s is helped off the floor (%s). He will not return.' % (p.name, inj), tm.abbr, [p.id], kind2='out')
            self.injured.append(dict(pid=p.id, name=p.name, team=tm.abbr, injury=inj, severity=sev, games=games))
        self.pending_forced.append((tm, p, 'injury'))
        self.dead = True
