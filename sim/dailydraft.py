"""DailyDraft: a daily-fantasy game on top of season mode.
Each day with games you draft ONE player at each position (PG/SG/SF/PF/C) under a salary cap. The day is simulated, lineups are scored with
DraftKings-style fantasy scoring, and you are ranked against 12 CPU managers in a 13-entry contest. Entry fee / prizes use a separate DailyDraft wallet."""
import json, os, random, time
from . import dprops as DP
SLOTS = ['PG', 'SG', 'SF', 'PF', 'C']
CAP = 40000; FEE = 1000; START = 10000; REFILL = 5000; NCPU = 12
PRIZES = [5000, 3000, 2000, 1500]          # 13 entries x 1000 = 13000 pool, 11500 paid out
CPU_NAMES = ['HoopsGuru', 'DimeDropper', 'TheCapSpace', 'PaintPatrol', 'SplashBro', 'GarbageTimeGary', 'LateGameLarry', 'BoxScoreBandit', 'ChalkCity', 'FadeTheStars', 'ValueHunter', 'SweatEquity']

def fantasy(r):
    """r = glog row: [day,opp,home,won,min,pts,reb,ast,stl,blk,tov,pf,fgm,fga,tpm,...]"""
    pts, reb, ast, stl, blk, tov, tpm = r[5], r[6], r[7], r[8], r[9], r[10], r[14]
    fp = pts + 1.25 * reb + 1.5 * ast + 2 * stl + 2 * blk - .5 * tov + .5 * tpm
    cats = sum(1 for v in (pts, reb, ast, stl, blk) if v >= 10)
    return round(fp + (1.5 if cats >= 2 else 0) + (3 if cats >= 3 else 0), 2)

class DailyDraft:
    def __init__(self, path):
        self.path = path; self.reset()
        try:
            d = json.load(open(path)); self.__dict__.update({k: d[k] for k in ('key', 'wallet', 'entries', 'history', 'best', 'slips', 'group') if k in d})
        except Exception: pass
    def reset(self, key=None):
        self.key = key; self.wallet = START; self.entries = {}; self.history = []; self.best = 0; self.slips = []; self.group = getattr(self, 'group', None)
    def save(self):
        try: json.dump(dict(key=self.key, wallet=self.wallet, entries=self.entries, history=self.history, best=self.best, slips=self.slips, group=getattr(self, 'group', None)), open(self.path, 'w'))
        except Exception: pass
    def bind(self, S):
        key = '%s-%s' % (S.seed, S.games if hasattr(S, 'games') else '')
        g = getattr(self, 'group', None)
        if g: key = '%s:%s' % (g, key)
        if self.key != key:
            g = getattr(self, 'group', None)
            if g and self.key and self.key.startswith(g + ':'):      # GM career: same career, new season -> keep the bankroll and history
                self.key = key; self.entries = {}; self.slips = []
            else: self.reset(key)
            self.save()

    # ---- pricing
    def proj(self, S, pid, before=None):
        p = S.L['players'][pid]; ln = p.get('line') or {}
        prior = ln.get('pts', 0) + 1.25 * ln.get('reb', 0) + 1.5 * ln.get('ast', 0) + 2 * (ln.get('stl', 0) + ln.get('blk', 0)) - .5 * ln.get('tov', 0) + .5 * ln.get('tpm', 0)
        mpg = p.get('mpg') or 0; prior = prior if p.get('g') else max(0, (p.get('tmin') or 0) * .8)
        rows = [r for r in S.glog.get(pid, []) if not r[19] and (before is None or r[0] < before)]
        if not rows: return prior, 0, None
        avg = sum(fantasy(r) for r in rows) / len(rows); w = len(rows) / (len(rows) + 12.0)
        return w * avg + (1 - w) * prior, len(rows), avg
    @staticmethod
    def salary(proj): return int(round(max(3000, min(15000, 3000 + max(0, proj - 8) * 230)) / 100.0) * 100)

    def slate(self, S, day=None):
        """players on teams playing on the slate day (regular season only). `day` lets a finished day be re-priced as it stood before it was played."""
        d = S.day if day is None else day
        if S.phase != 'regular' and day is None or d >= len(S.sched): return None
        games = S.sched[d]; opp = {}
        for h, a in games: opp[h] = (a, 1); opp[a] = (h, 0)
        rows = []
        for pid, p in S.L['players'].items():
            t = p['team']
            if t not in opp or S.out.get(pid, 0) > 0 or (p.get('tmin') or 0) < 8 and not S.glog.get(pid): continue
            pj, g, avg = self.proj(S, pid, d if day is not None else None)
            if pj < 6: continue
            rows.append(dict(pid=pid, name=p['name'], pos=p['pos'], team=t, opp=opp[t][0], home=opp[t][1], salary=self.salary(pj), proj=round(pj, 1), avg=None if avg is None else round(avg, 1), gp=g, ovr=p['ovr'],
                             last5=[fantasy(r) for r in [x for x in S.glog.get(pid, []) if day is None or x[0] < day][-5:]]))
        rows.sort(key=lambda r: -r['salary'])
        return rows

    def validate(self, S, picks):
        sl = self.slate(S)
        if sl is None: return 'DailyDraft runs on regular-season days only.'
        by = {r['pid']: r for r in sl}
        if not isinstance(picks, dict) or set(picks) != set(SLOTS): return 'Pick exactly one player for each of PG, SG, SF, PF and C.'
        ids = [picks[s] for s in SLOTS]
        if len(set(ids)) != 5: return 'You cannot draft the same player twice.'
        for s in SLOTS:
            r = by.get(picks[s])
            if not r: return 'That player is not on today\'s slate (no game, injured, or unknown).'
            if r['pos'] != s: return '%s plays %s, not %s.' % (r['name'], r['pos'], s)
        if S.tt:
            for i in ids:
                r = by[i]; h, a = (r['team'], r['opp']) if r['home'] else (r['opp'], r['team'])
                if S.game_state(h, a) != 'pre': return '%s\'s game has already tipped off. With True Time on, a player is locked once his game starts.' % r['name']
        tot = sum(by[i]['salary'] for i in ids)
        if tot > CAP: return 'Lineup costs $%d, over the $%d cap.' % (tot, CAP)
        return None

    def state(self, S):
        self.bind(S); self.auto_settle(S); self.settle_slips(S); sl = self.slate(S); d = S.day
        e = self.entries.get(str(d))
        return dict(day=d, date_idx=d, slate=sl, games=[dict(home=h, away=a) for h, a in S.sched[d]] if sl is not None else [], slots=SLOTS, cap=CAP, fee=FEE, prizes=PRIZES, wallet=self.wallet,
                    entry=e, history=self.history[-30:], best=self.best, cpu=NCPU, record=self.record(), regular=S.phase == 'regular' and S.day < len(S.sched), tt=S.tt, locks=S.game_states())
    def record(self):
        h = self.history
        if not h: return dict(entries=0, wins=0, cashes=0, profit=0, avg=0)
        return dict(entries=len(h), wins=sum(1 for x in h if x['rank'] == 1), cashes=sum(1 for x in h if x['prize'] > 0), profit=sum(x['prize'] - FEE for x in h), avg=round(sum(x['score'] for x in h) / len(h), 1))

    def enter(self, S, picks):
        self.bind(S); err = self.validate(S, picks)
        if err: return dict(error=err)
        if str(S.day) in self.entries and self.entries[str(S.day)].get('scored'): return dict(error='Today\'s contest is already finished.')
        if self.wallet < FEE: self.wallet += REFILL      # bailout so the game is never stuck
        self.entries[str(S.day)] = dict(picks={s: picks[s] for s in SLOTS}); self.save()
        return dict(ok=True, entry=self.entries[str(S.day)])

    # ---- CPU managers
    def cpu_lineup(self, S, sl, rng, k):
        style = k % 3      # 0 chalk (follows projection) 1 value 2 chaos
        picks = {}; spent = 0; rem = list(SLOTS); rng.shuffle(rem)
        for i, s in enumerate(rem):
            pool = [r for r in sl if r['pos'] == s and r['pid'] not in picks.values()]
            left = len(rem) - i - 1; budget = CAP - spent - 3000 * left
            pool = [r for r in pool if r['salary'] <= budget] or sorted([r for r in sl if r['pos'] == s], key=lambda r: r['salary'])[:1]
            def val(r):
                base = r['proj'] if style == 0 else (r['proj'] / r['salary'] * 1000 if style == 1 else r['proj'] * rng.uniform(.5, 1.5))
                return base * rng.uniform(.9, 1.1)
            c = max(pool, key=val); picks[s] = c['pid']; spent += c['salary']
        return picks
    def optimal(self, by, rows_fp):
        """hindsight best lineup under the cap (knapsack over 5 slots, $100 steps)."""
        best = {0: (0.0, [])}      # spent units -> (score, picks)
        cap = CAP // 100
        for s in SLOTS:
            nb = {}
            for u, (sc, pk) in best.items():
                for r in by[s]:
                    nu = u + r['salary'] // 100
                    if nu > cap: continue
                    v = sc + rows_fp[r['pid']]
                    if nu not in nb or v > nb[nu][0]: nb[nu] = (v, pk + [r['pid']])
            # prune dominated
            ks = sorted(nb); out = {}; top = -1
            for u in ks:
                if nb[u][0] > top: out[u] = nb[u]; top = nb[u][0]
            best = out
        sc, pk = max(best.values(), key=lambda x: x[0]); return sc, pk

    def play(self, S):
        """simulate today's slate and score the contest (True Time off). With True Time on the contest settles by itself when the night's last game ends."""
        self.bind(S); day = S.day; e = self.entries.get(str(day))
        if S.phase != 'regular' or day >= len(S.sched): return dict(error='No DailyDraft slate today.')
        if not S.sched[day]: return dict(error='No games today (All-Star break). DailyDraft is back when the games resume.')
        if not e: return dict(error='Lock in a lineup first.')
        if S.tt: return dict(error='True Time is on: the games play in real time and your contest settles automatically when the last game ends.' if S.night else 'True Time is on: start tonight\'s game night; your contest settles automatically when the last game ends.')
        sl = self.slate(S)          # slate as it stood before the games
        S.advance(1)
        return self._score(S, day, e, sl)

    def auto_settle(self, S):
        """True Time: score every entered contest whose day has been played out."""
        for k, e in list(self.entries.items()):
            if not S.tt or e.get('scored') or int(k) >= S.day: continue
            sl = self.slate(S, int(k))
            if sl: self.last_result = self._score(S, int(k), e, sl)

    def _score(self, S, day, e, sl):
        by_pid = {r['pid']: r for r in sl}
        fp = {}; line = {}
        for r in sl:
            row = next((x for x in reversed(S.glog.get(r['pid'], [])) if x[0] == day), None)
            fp[r['pid']] = fantasy(row) if row else 0.0
            line[r['pid']] = dict(pts=row[5], reb=row[6], ast=row[7], stl=row[8], blk=row[9], tov=row[10], tpm=row[14], min=row[4]) if row else None
        def score(p): return round(sum(fp.get(p[s], 0) for s in SLOTS), 2)
        me = score(e['picks']); rng = random.Random(S.seed * 1000 + day)
        board = [dict(name='You', score=me, me=True, picks=e['picks'])]
        for k in range(NCPU):
            pk = self.cpu_lineup(S, sl, rng, k); board.append(dict(name=CPU_NAMES[k], score=score(pk), me=False, picks=pk, salary=sum(by_pid[pk[s]]['salary'] for s in SLOTS)))
        board.sort(key=lambda b: (-b['score'], not b['me']))
        for i, b in enumerate(board): b['rank'] = i + 1
        mine = next(b for b in board if b['me']); prize = PRIZES[mine['rank'] - 1] if mine['rank'] <= len(PRIZES) else 0
        self.wallet += prize - FEE; self.best = max(self.best, me)
        bypos = {s: [r for r in sl if r['pos'] == s] for s in SLOTS}
        osc, opk = self.optimal(bypos, fp)
        res = dict(day=day, score=me, rank=mine['rank'], prize=prize, fee=FEE, wallet=self.wallet, optimal=dict(score=round(osc, 2), picks=opk), field=NCPU + 1)
        e['scored'] = True; e['result'] = dict(score=me, rank=mine['rank'], prize=prize)
        self.history.append(dict(day=day, score=me, rank=mine['rank'], prize=prize, optimal=round(osc, 2))); self.save()
        res['lineup'] = [dict(slot=s, pid=e['picks'][s], name=by_pid[e['picks'][s]]['name'], team=by_pid[e['picks'][s]]['team'], salary=by_pid[e['picks'][s]]['salary'], proj=by_pid[e['picks'][s]]['proj'], fp=fp[e['picks'][s]], line=line[e['picks'][s]]) for s in SLOTS]
        names = lambda pk: [dict(slot=s, name=by_pid[pk[s]]['name'], fp=fp[pk[s]]) for s in SLOTS]
        res['board'] = [dict(rank=b['rank'], name=b['name'], score=b['score'], me=b['me'], lineup=names(b['picks'])) for b in board]
        res['optimal']['lineup'] = [dict(slot=s, name=by_pid[opk[i]]['name'], fp=fp[opk[i]], salary=by_pid[opk[i]]['salary']) for i, s in enumerate(SLOTS)]
        res['wallet_after'] = self.wallet
        return res


    # ---- props
    def settle_slips(self, S):
        changed = False
        for sl in self.slips:
            if sl['status'] == 'open' and DP.Slips.settle(S, sl): self.wallet = round(self.wallet + sl['payout'], 2); changed = True
        if changed: self.save()

    def props_state(self, S):
        self.bind(S); self.settle_slips(S); bd = DP.board(S)
        rec = [x for x in self.slips if x['status'] != 'open']
        return dict(board=bd, wallet=self.wallet, slips=self.slips[-40:][::-1], day=S.day, limits=dict(legs=DP.MAX_LEGS, min=DP.MIN_STAKE, max=DP.MAX_STAKE, mult=DP.MAX_MULT),
                    record=dict(slips=len(rec), won=sum(1 for x in rec if x['status'] == 'won'), staked=sum(x['stake'] for x in rec if x['status'] != 'void'), returned=round(sum(x['payout'] for x in rec if x['status'] != 'void'), 2)))

    def place_slip(self, S, legs, stake):
        self.bind(S); self.settle_slips(S); bd = DP.board(S)
        if not bd: return dict(error='Props run on regular-season days only.')
        try: stake = int(stake)
        except Exception: return dict(error='Enter a stake.')
        if not DP.MIN_STAKE <= stake <= DP.MAX_STAKE: return dict(error='Stake must be between $%d and $%d.' % (DP.MIN_STAKE, DP.MAX_STAKE))
        if stake > self.wallet: return dict(error='Not enough in your wallet ($%d).' % self.wallet)
        try: pl = DP.Slips.build(bd, legs)
        except ValueError as e: return dict(error=str(e))
        for l in pl: l['res'] = None
        sl = dict(id='%d-%d' % (S.day, int(time.time() * 1000) % 10**9), day=S.day, stake=stake, legs=pl, status='open', payout=0.0, mult=DP.Slips.mult(pl), placed=len(self.slips) + 1)
        self.wallet -= stake; self.slips.append(sl); self.save(); return dict(ok=True, slip=sl, wallet=self.wallet)
