"""GM Lab economy: salary cap, contracts, market values.  Money is in $ millions.

A contract is  p['ctr'] = {'s': [salary_this_season, salary_next_season, ...]}  (guaranteed, per year).
The first entry always belongs to the season being played (or, in the offseason, the upcoming season).
Teams carry  t['dead'] = [{'name', 's': [...]}]  for waived players whose money still counts.
Modders can hand-set any player's contract in league.json with  "ctr": {"s": [35.0, 37.5]}  and the league's
economy with  "capcfg": {"base": 165.0, "growth": 0.03, "ratios": {"tax": 1.2175, ...}}.
"""
import bisect, math, zlib

CAP_BASE = 165.0                 # salary cap in the first season ($M)
CAP_GROWTH = 0.03                # yearly growth of the cap
RAT = dict(tax=1.2175, apron1=1.27, apron2=1.34, floor=.90, maxc=.30, minc=.0143, mle=.091, tmle=.037)   # fractions of the cap
RAISE = .05                      # yearly raise built into new contracts
K_RANK = .23                     # steepness of the market curve (fraction of league size)
TAX_RATE = 1.5                   # $ of tax per $ over the tax line


def cap_cfg(L):
    c = dict(base=CAP_BASE, growth=CAP_GROWTH); c.update({k: v for k, v in (L.get('capcfg') or {}).items() if k in ('base', 'growth', 'ratios')}); return c


def lines(L, idx):
    """the cap numbers for season number idx (1 = first season)."""
    c = cap_cfg(L); cap = float(c['base']) * (1 + float(c['growth'])) ** (max(1, idx) - 1)
    r = dict(RAT); r.update({k: float(v) for k, v in (c.get('ratios') or {}).items() if k in r})
    return dict(cap=round(cap, 1), tax=round(cap * r['tax'], 1), apron1=round(cap * r['apron1'], 1), apron2=round(cap * r['apron2'], 1), floor=round(cap * r['floor'], 1),
                max=round(cap * r['maxc'], 1), min=round(cap * r['minc'], 1), mle=round(cap * r['mle'], 1), tmle=round(cap * r['tmle'], 1))


def mv(p):
    """market value rating: ovr, a little of the upside for young players, a penalty for old ones."""
    o = p['ovr']; a = p.get('age') or 27; pot = p.get('pot', o)
    return o + (.30 * max(0, pot - o) if a <= 25 else 0.0) - (.55 * (a - 30) if a > 30 else 0.0)


def _noise(pid): return ((zlib.crc32(str(pid).encode()) % 1000) / 1000.0 - .5) * .12          # +-6 %, stable per player


class Market:
    """rank-based pay scale fitted so the average team payroll sits ~3 % above the cap."""
    def __init__(self, L, idx):
        self.ln = lines(L, idx); ps = list(L['players'].values()); self.n = max(1, len(ps)); self.asc = sorted(mv(p) for p in ps)
        K = K_RANK * self.n; mx, mn = self.ln['max'], self.ln['min']; F = 1.0; target = max(1, len(L['teams'])) * self.ln['cap'] * 1.03
        for _ in range(10):
            tot = sum(min(mx, max(mn, mx * F * math.exp(-r / K))) for r in range(self.n))
            F = max(.25, min(4.0, F * target / tot))
        self.F, self.K = F, K

    def rank(self, v): return self.n - bisect.bisect_right(self.asc, v)
    def sal(self, v): return min(self.ln['max'], max(self.ln['min'], self.ln['max'] * self.F * math.exp(-self.rank(v) / self.K)))
    def ask(self, p):
        a = self.sal(mv(p)) * (1 + _noise(p['id'])) * p.get('askm', 1.0)
        return round(min(self.ln['max'], max(self.ln['min'], a)), 1)


def years_pref(p):
    a = p.get('age') or 27
    if a <= 24: return 4
    if a <= 29: return 4 if p['ovr'] >= 60 else 3
    if a <= 31: return 3
    if a <= 33: return 2
    return 1


def make_ctr(sal, yrs, raise_=RAISE): return dict(s=[round(sal * (1 + raise_) ** i, 1) for i in range(max(1, int(yrs)))])
def cur_sal(p): c = p.get('ctr'); return c['s'][0] if c and c.get('s') else 0.0
def yrs_left(p): c = p.get('ctr'); return len(c['s']) if c and c.get('s') else 0


def payroll(L, ab):
    t = L['teams'][ab]; tot = sum(cur_sal(L['players'][i]) for i in t['players'])
    return round(tot + sum(d['s'][0] for d in t.get('dead', []) if d.get('s')), 2)


def status(L, ab, idx):
    ln = lines(L, idx); pay = payroll(L, ab)
    tag = 'under the cap' if pay <= ln['cap'] else 'over the cap' if pay <= ln['tax'] else 'in the tax' if pay <= ln['apron1'] else 'over the first apron' if pay <= ln['apron2'] else 'over the second apron'
    dead = round(sum(d['s'][0] for d in L['teams'][ab].get('dead', []) if d.get('s')), 2)
    return dict(payroll=pay, space=round(ln['cap'] - pay, 1), dead=dead, tag=tag, tax_bill=tax_bill(L, pay, idx), **ln)


def tax_bill(L, pay, idx):
    ln = lines(L, idx); return round(max(0.0, pay - ln['tax']) * TAX_RATE, 1)


def rookie_scale(L, idx, n):
    """rookie contract for draft slot n (1-60) in the season numbered idx."""
    ln = lines(L, idx)
    if n <= 30: return make_ctr(max(ln['min'] * 1.25, ln['cap'] * .0836 * (.955 ** (n - 1))), 4)
    return make_ctr(ln['min'], 2)


def init_contracts(L, rng, idx=1):
    """give every rostered player without a contract one that looks like a real league: roughly market pay with spread, mixed lengths."""
    mk = Market(L, idx); ln = mk.ln
    rooks = sorted([p for p in L['players'].values() if p.get('rookie') and not p.get('ctr')], key=lambda p: -p['ovr'])
    for n, p in enumerate(rooks, 1): p['ctr'] = rookie_scale(L, idx, n)
    for ab, t in L['teams'].items():
        for i in t['players']:
            p = L['players'][i]
            if p.get('ctr') and p['ctr'].get('s'): continue
            if p.get('tw'): p['ctr'] = make_ctr(round(ln['min'] * .6, 1), 2); continue
            a = p.get('age') or 27; base = mk.ask(p) * math.exp(rng.gauss(0, .20))
            ys = (1, 2, 3, 4) if a <= 24 else (1, 2, 3, 4, 5) if a <= 28 else (1, 2, 3, 4) if a <= 31 else (1, 2)
            yrs = rng.choice(ys) if base < ln['max'] * .5 else rng.choice([y for y in ys if y >= 2] or ys)
            p['ctr'] = make_ctr(min(ln['max'], max(ln['min'], round(base, 1))), yrs)
        t.setdefault('dead', [])
    pays = {ab: payroll(L, ab) for ab in L['teams']}; mean = sum(pays.values()) / len(pays)       # compress the spread so payrolls look like a real league
    for ab, t in L['teams'].items():
        r = pays[ab] / ln['cap']; r2 = min(1.26, max(.84, 1.03 + .72 * (r - mean / ln['cap']))); f = r2 / r
        for i in t['players']:
            c = L['players'][i]['ctr']; c['s'] = [round(min(ln['max'], max(ln['min'] * .6, s_ * f)), 1) for s_ in c['s']]


def sign_how(L, idx, ab, sal, bird, mle_used):
    """which exception lets this team add `sal` of salary?  returns (how, note) with how=None when it can't."""
    ln = lines(L, idx); pay = payroll(L, ab)
    if bird: return 'bird', 'Bird rights: re-sign over the cap'
    if sal <= ln['min'] * 1.15: return 'min', 'Minimum contract exception'
    if pay + sal > ln['apron2']: return None, 'This would put the payroll over the second apron (%.1f).' % ln['apron2']
    if pay + sal <= ln['cap']: return 'cap', 'Cap space'
    if mle_used: return None, 'Over the cap and the mid-level exception is already used.'
    if pay + sal <= ln['apron1'] and sal <= ln['mle']: return 'mle', 'Mid-level exception (up to %.1f)' % ln['mle']
    if pay > ln['apron1'] and pay + sal <= ln['apron2'] and sal <= ln['tmle']: return 'mle', 'Taxpayer mid-level exception (up to %.1f)' % ln['tmle']
    return None, 'Not enough cap space (%.1f free) and the ask (%.1f) is above your exception.' % (max(0.0, ln['cap'] - pay), sal)


def trade_salary_ok(L, idx, ab, out_sal, in_sal):
    """CBA-style matching.  returns (ok, reason)."""
    ln = lines(L, idx); pay = payroll(L, ab); after = pay - out_sal + in_sal
    if in_sal <= out_sal + 1e-9: return True, ''                              # taking back no more than you send is always fine
    if after <= ln['cap']: return True, ''
    if after > ln['apron2']: return False, 'would end up over the second apron (%.1f)' % ln['apron2']
    if after > ln['apron1']:
        return False, 'over the first apron: cannot take back more salary than it sends (%.1f in vs %.1f out)' % (in_sal, out_sal)
    if in_sal <= out_sal * 1.25 + .1: return True, ''
    return False, 'over the cap: incoming %.1f is more than 125%% of outgoing %.1f (+0.1)' % (in_sal, out_sal)
