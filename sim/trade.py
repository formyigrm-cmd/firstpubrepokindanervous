"""GM Lab trades: draft-pick ledger, asset valuation, AI decisions, legality, execution.

Assets are players (a pid string) and picks (a pick id 'y|rd|orig_fid').
All values are in one unit ("trade value"): roughly the multi-year surplus a player gives over his salary,
with a convex curve so one star is worth much more than several role players.
"""
import math
from . import cap

TRADE_MIN = 11                       # in-season: nobody may drop below this many players
AGE_BASE = {19: 3.4, 20: 2.9, 21: 2.4, 22: 1.8, 23: 1.2, 24: .7, 25: .3, 26: 0.0, 27: -.2, 28: -.5, 29: -.9, 30: -1.3, 31: -1.8, 32: -2.3, 33: -2.8}
DELTA = dict(contend=.80, mid=.86, rebuild=.93)
NEED = 1.5                           # an AI team wants to come out at least this far ahead


def U(m): return 10.0 * (max(m, 0.0) / 10.0) ** 1.4


def pick_id(y, rd, orig): return '%d|%d|%s' % (y, rd, orig)
def parse_pick(s): y, rd, o = s.split('|'); return int(y), int(rd), o


def ensure_picks(L, idx, ahead=4):
    """keep a ledger of every first- and second-round pick for the next `ahead` drafts (draft y happens after season y)."""
    lg = L.setdefault('picks', []); have = {(p['y'], p['rd'], p['orig']) for p in lg}
    for y in range(idx, idx + ahead):
        for rd in (1, 2):
            for t in L['teams'].values():
                f = t['fid']
                if (y, rd, f) not in have: lg.append(dict(y=y, rd=rd, orig=f, own=f))


def fid_key(L):  return {t['fid']: ab for ab, t in L['teams'].items()}


def team_rating(L, ab):
    o = sorted((L['players'][i]['ovr'] for i in L['teams'][ab]['players']), reverse=True)[:8]
    return sum(o) / max(1, len(o))


def strength_rank(C):
    """team -> 0 (weakest) .. n-1 (strongest), from roster quality blended with the standings once the season is under way."""
    L = C.L; abs_ = list(L['teams']); score = {ab: team_rating(L, ab) for ab in abs_}; S = C.S
    if C.phase == 'season' and S and S.phase == 'regular':
        for ab in abs_:
            g = S.rec[ab]['w'] + S.rec[ab]['l']
            if g >= 10: w = min(.7, g / 60.0); score[ab] = (1 - w) * score[ab] + w * (S.rec[ab]['w'] / g) * 40 + w * 30 * 0     # win% 0..1 -> ~0..40 (comparable spread to ovr)
    order = sorted(abs_, key=lambda a: score[a]); return {ab: i for i, ab in enumerate(order)}, score


class Ctx:
    def __init__(self, C):
        self.C = C; self.L = C.L; self.idx = C.cidx(); self.mk = cap.Market(C.L, self.idx); self.rank, self.score = strength_rank(C); n = len(self.rank)
        self.n = n
        self.mode = {ab: ('rebuild' if r < n * .36 else 'contend' if r >= n * .60 else 'mid') for ab, r in self.rank.items()}
        self.fk = fid_key(C.L)

    def slot(self, pk):
        """projected overall draft slot (1-60) of a pick."""
        C = self.C; y, rd, orig = parse_pick(pk) if isinstance(pk, str) else (pk['y'], pk['rd'], pk['orig'])
        ab = self.fk.get(orig) or orig
        r = self.rank.get(ab, self.n // 2) + 1                                # 1 = weakest team -> slot 1
        ahead = max(0, y - C.idx)                                             # drafts into the future regress to the middle
        s = (self.n + 1) / 2.0 + (r - (self.n + 1) / 2.0) * (.6 ** ahead) if C.phase == 'season' or ahead else r
        s = max(1.0, min(float(self.n), s))
        return s if rd == 1 else self.n + s


def proj_ovr(p, y):
    o = float(p['ovr']); a = p.get('age') or 27; pot = p.get('pot', o)
    for i in range(y):
        a2 = a + i + 1; o += AGE_BASE.get(a2, 3.4 if a2 < 19 else -3.3) + (pot - o) * .10 * (a2 <= 25)
    return o


def pval(ctx, p, mode):
    """what this player is worth to a team in `mode`: discounted surplus over the remaining contract."""
    c = p.get('ctr'); s = c['s'] if c and c.get('s') else []
    if not s: return 0.0
    H = min(len(s), 4); d = DELTA[mode]; tot = 0.0; a = p.get('age') or 27
    for y in range(H):
        o = proj_ovr(p, y); q = dict(id=p['id'], ovr=o, age=a + y, pot=max(o, p.get('pot', o)))
        M = ctx.mk.sal(cap.mv(q)); tot += (d ** y) * (U(M) - .6 * U(s[y]))
    f = 1.0
    if mode == 'rebuild': f = 1.25 if a <= 23 else (.7 if a >= 29 else 1.0)
    elif mode == 'contend': f = 1.1 if a >= 28 else (.9 if a <= 21 and p['ovr'] < 55 else 1.0)
    return (tot * f if tot > 0 else tot) * (1.0 if p['ovr'] >= 45 else .6)


def pkval(ctx, pk, mode):
    sl = ctx.slot(pk); y = pk['y'] if isinstance(pk, dict) else parse_pick(pk)[0]
    v = 80.0 * math.exp(-.0833 * (sl - 1)) if sl <= ctx.n else 3.0 * math.exp(-.025 * (sl - ctx.n - 1))
    v *= .9 ** max(0, y - ctx.C.idx)
    return v * (1.25 if mode == 'rebuild' else .8 if mode == 'contend' else 1.0)


def asset_val(ctx, a, mode):
    if isinstance(a, str) and '|' in a:
        pk = next((p for p in ctx.L['picks'] if pick_id(p['y'], p['rd'], p['orig']) == a), None)
        return pkval(ctx, pk, mode) if pk else 0.0
    pl = ctx.L['players'][a]; v = pval(ctx, pl, mode)
    return v * .85 if pl.get('demand') and v > 0 else v


def describe(ctx, a):
    L = ctx.L
    if isinstance(a, str) and '|' in a:
        y, rd, o = parse_pick(a); ab = ctx.fk.get(o, o); return '%d round-%d pick (%s)' % (2026 + y, rd, L['teams'][ab]['name'] if ab in L['teams'] else o)
    return L['players'][a]['name']


# ------------------------------------------------------------------ legality
def window(C):
    """is the trade market open?  returns (open, reason, deadline_day)."""
    if C.phase in ('draft', 'fa'): return True, '', None
    if C.phase == 'season' and C.S:
        S = C.S; dl = int(len(S.sched) * .65)
        if S.phase != 'regular': return False, 'Trades are closed during the playoffs.', dl
        if S.day >= dl: return False, 'The trade deadline has passed.', dl
        return True, '', dl
    return False, 'Trades are closed.', None


def owner_of(C, a, ab_user, ab_ai):
    L = C.L
    if isinstance(a, str) and '|' in a:
        pk = next((p for p in L.get('picks', []) if pick_id(p['y'], p['rd'], p['orig']) == a), None)
        if not pk: return None
        return fid_key(L).get(pk['own'])
    p = L['players'].get(a); return p['team'] if p else None


def check(C, ab, give, get, ctx=None):
    """validate a proposed trade.  give = user's assets -> AI team ab; get = AI's assets -> user.  returns a list of problems."""
    L = C.L; me = C.my; errs = []
    ok, why, _ = window(C)
    if not ok: return [why]
    if ab == me or ab not in L['teams']: return ['Pick another team to trade with.']
    if not give and not get: return ['Add at least one asset.']
    if len(set(give)) != len(give) or len(set(get)) != len(get): return ['An asset is listed twice.']
    out_s = {me: 0.0, ab: 0.0}; in_s = {me: 0.0, ab: 0.0}; n_out = {me: 0, ab: 0}; n_in = {me: 0, ab: 0}
    for side, assets, src, dst in ((give, give, me, ab), (get, get, ab, me)):
        for a in assets:
            if owner_of(C, a, me, ab) != src: errs.append('%s is not owned by %s.' % (describe(ctx or Ctx(C), a), L['teams'][src]['name'])); continue
            if isinstance(a, str) and '|' in a:
                y, rd, _o = parse_pick(a)
                if C.draft is not None and y == C.idx: errs.append('The %d draft is already under way; its picks cannot be traded.' % (2026 + y))
            else:
                p = L['players'][a]
                if p.get('lock') and C.phase in ('draft', 'fa'): errs.append('%s was just signed and cannot be traded until the season starts.' % p['name'])
                out_s[src] += cap.cur_sal(p); in_s[dst] += cap.cur_sal(p); n_out[src] += 1; n_in[dst] += 1
    if errs: return errs
    in_season = C.phase == 'season'
    for t in (me, ab):
        n = len(L['teams'][t]['players']) - n_out[t] + n_in[t]
        if n > 18: errs.append('%s would have %d players (max 18).' % (L['teams'][t]['name'], n))
        if in_season and n < TRADE_MIN: errs.append('%s would drop to %d players (minimum %d during the season).' % (L['teams'][t]['name'], n, TRADE_MIN))
    cx = C.cidx()
    for t in (me, ab):
        ok2, why2 = cap.trade_salary_ok(L, cx, t, out_s[t], in_s[t])
        if not ok2: errs.append('%s %s.' % (L['teams'][t]['name'], why2))
    return errs


# ------------------------------------------------------------------ AI decision
def evaluate(C, ab, give, get, ctx=None):
    ctx = ctx or Ctx(C); L = C.L; mode = ctx.mode[ab]
    v_in = sum(asset_val(ctx, a, mode) for a in give)               # what the AI receives
    v_out = sum(asset_val(ctx, a, mode) for a in get)               # what the AI loses
    lost = v_out * 1.08 if v_out > 0 else v_out
    gain = v_in - lost
    # taxes: AI teams hate adding luxury-tax payroll
    ln = ctx.mk.ln; out_s = sum(cap.cur_sal(L['players'][a]) for a in get if '|' not in a); in_s = sum(cap.cur_sal(L['players'][a]) for a in give if '|' not in a)
    pay_after = cap.payroll(L, ab) - out_s + in_s
    base_after_out = cap.payroll(L, ab) - out_s
    if pay_after > ln['tax'] and in_s > out_s: gain -= max(0.0, pay_after - max(ln['tax'], base_after_out)) * .6
    neutral_in = sum(asset_val(ctx, a, 'mid') for a in get); neutral_out = sum(asset_val(ctx, a, 'mid') for a in give)
    return dict(ok=gain >= NEED, gain=round(gain, 1), ai_receives=round(v_in, 1), ai_gives=round(v_out, 1), mode=mode,
                you_receive=round(neutral_in, 1), you_send=round(neutral_out, 1), need=NEED)


def tradable_assets(C, ab, ctx=None):
    """everything team ab could put on the table right now (players with contracts that aren't locked, picks not in an active draft)."""
    ctx = ctx or Ctx(C); L = C.L; out = []
    for i in L['teams'][ab]['players']:
        p = L['players'][i]
        if p.get('ctr') and p['ctr'].get('s') and not (p.get('lock') and C.phase in ('draft', 'fa')): out.append(i)
    fk = L['teams'][ab]['fid']
    for pk in L.get('picks', []):
        if pk['own'] == fk and not (C.draft is not None and pk['y'] == C.idx): out.append(pick_id(pk['y'], pk['rd'], pk['orig']))
    return out


def _salary_need(C, t, send, recv):
    """how much more outgoing salary team t needs to make the matching rules work (0 if legal)."""
    L = C.L; out_s = sum(cap.cur_sal(L['players'][a]) for a in send if '|' not in a); in_s = sum(cap.cur_sal(L['players'][a]) for a in recv if '|' not in a)
    ok, _ = cap.trade_salary_ok(L, C.cidx(), t, out_s, in_s)
    if ok: return 0.0
    ln = cap.lines(L, C.cidx()); after = cap.payroll(L, t) - out_s + in_s
    need = in_s if after > ln['apron1'] else (in_s - .1) / 1.25
    return max(.1, need - out_s)


def fix_salary(C, ab, give, get, ctx, notes):
    """add salary filler so both sides satisfy the cap rules: the AI sends its least-wanted contracts, you send yours."""
    L = C.L; me = C.my; mode = ctx.mode[ab]
    for _ in range(4):
        for t, send, recv, who in ((ab, get, give, 'ai'), (me, give, get, 'me')):
            need = _salary_need(C, t, send, recv)
            if need <= 0: continue
            pool = [i for i in L['teams'][t]['players'] if i not in send and L['players'][i].get('ctr') and not (L['players'][i].get('lock') and C.phase in ('draft', 'fa'))]
            if not pool: continue
            cover = [i for i in pool if cap.cur_sal(L['players'][i]) >= need]
            pick = min(cover, key=lambda i: asset_val(ctx, i, mode)) if cover else max(pool, key=lambda i: cap.cur_sal(L['players'][i]))
            send.append(pick); notes.append('%s add%s %s to match salaries.' % ('They' if who == 'ai' else 'You', 's' if who == 'ai' and False else '', describe(ctx, pick)))
            break
        else: break
    return give, get


def balance(C, ab, give, get, ctx=None):
    """ask the AI to make the deal work: if it needs more, it asks for assets from you; if you overpay, it adds from its side."""
    ctx = ctx or Ctx(C); give = list(give); get = list(get); notes = []; me = C.my; mode = ctx.mode[ab]
    fix_salary(C, ab, give, get, ctx, notes)
    for _ in range(4):
        ev = evaluate(C, ab, give, get, ctx)
        if ev['ok']: break
        short = NEED - ev['gain']
        pool = [a for a in tradable_assets(C, me, ctx) if a not in give]
        cand = sorted(((asset_val(ctx, a, mode), a) for a in pool), key=lambda x: x[0])
        cand = [(v, a) for v, a in cand if v > 0]
        pick = next(((v, a) for v, a in cand if v >= short and not check(C, ab, give + [a], get, ctx)), None)
        if not pick:
            for v, a in reversed(cand):
                if not check(C, ab, give + [a], get, ctx): pick = (v, a); break
        if not pick: notes.append('Nothing else you own would make this work.'); break
        give.append(pick[1]); notes.append('They also ask for %s.' % describe(ctx, pick[1]))
    ev = evaluate(C, ab, give, get, ctx)
    if ev['ok'] and ev['gain'] > NEED + 6:                              # overpaying: let the AI add something back
        for _ in range(3):
            ev = evaluate(C, ab, give, get, ctx); excess = ev['gain'] - NEED - 1.0
            if excess < 3: break
            pool = [a for a in tradable_assets(C, ab, ctx) if a not in get]
            cand = sorted(((asset_val(ctx, a, mode), a) for a in pool), key=lambda x: -x[0])
            pick = next(((v, a) for v, a in cand if 0 < v <= excess and not check(C, ab, give, get + [a], ctx) and evaluate(C, ab, give, get + [a], ctx)['ok']), None)
            if not pick: break
            get.append(pick[1]); notes.append('They add %s.' % describe(ctx, pick[1]))
    ev = evaluate(C, ab, give, get, ctx)
    return dict(give=give, get=get, notes=notes, eval=ev, problems=check(C, ab, give, get, ctx))


def offers(C, give, limit=8):
    """trading block: what would each AI team give for `give`?"""
    ctx = Ctx(C); out = []
    for ab in C.L['teams']:
        if ab == C.my: continue
        r = balance(C, ab, give, [], ctx)
        if r['problems'] or not r['eval']['ok'] or not r['get'] or len(r['give']) != len(give): continue
        out.append(dict(team=ab, name=C.L['teams'][ab]['name'], color=C.L['teams'][ab]['color'], get=r['get'], get_names=[describe(ctx, a) for a in r['get']], value=r['eval']['you_receive'], eval=r['eval']))
    out.sort(key=lambda o: -o['value']); return out[:limit]


# ------------------------------------------------------------------ execution
def execute(C, ab, give, get):
    from . import front as F_
    L = C.L; me = C.my; fk = fid_key(L); ctx = Ctx(C); names_give = [describe(ctx, a) for a in give]; names_get = [describe(ctx, a) for a in get]
    for assets, src, dst in ((give, me, ab), (get, ab, me)):
        for a in assets:
            if '|' in a:
                y, rd, o = parse_pick(a); pk = next(p for p in L['picks'] if p['y'] == y and p['rd'] == rd and p['orig'] == o); pk['own'] = L['teams'][dst]['fid']
            else:
                p = L['players'][a]; ts = L['teams'][src]; td = L['teams'][dst]
                ts['players'].remove(a)
                for k in ('starters', 'rotation'):
                    if a in ts[k]: ts[k].remove(a)
                used = {L['players'][i]['num'] for i in td['players']}
                if p['num'] in used: p['num'] = next(str(x) for x in range(1, 100) if str(x) not in used)
                p['team'] = dst; td['players'].append(a); F_.traded_away(p, new_team_is_mine=(dst == me))
    from .gm import rebuild_rotation, ROSTER_MIN, CPU_MIN
    for t in (me, ab):
        if L['teams'][t]['players']: rebuild_rotation(L, t, keep_starters=(t == me))
    rec = dict(season=C.label(), idx=C.idx, phase=C.phase, day=(C.S.day if C.phase == 'season' and getattr(C, 'S', None) else None), mine=me, my_name=L['teams'][me]['name'], team=ab, team_name=L['teams'][ab]['name'], gave=names_give, got=names_get)
    C.trades.append(rec); C.trades = C.trades[-60:]; C.edits += 1
    C.news('Trade with %s: sent %s; received %s.' % (L['teams'][ab]['name'], ', '.join(names_give) or 'nothing', ', '.join(names_get) or 'nothing'))
    if C.phase == 'season': C.cpu_fill(ab)
    return rec
