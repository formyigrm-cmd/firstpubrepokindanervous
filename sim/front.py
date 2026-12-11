"""GM Lab front office layer (GM Mode only): owner goals and job security, player morale and trade demands,
the trading block, extensions and contract options, and draft scouting uncertainty.

Everything here is stored on the career / player dicts that already get saved, so no new files are needed.
Player flags:  mood (0-100, your players only), block (on your trading block), demand (season idx of a trade demand),
dnp ('block' | 'demand': the coach sits him), ext_idx, opt_pending.  Contract option: ctr['opt'] = {type, yr}.
"""
import random
import zlib
from . import cap
from . import trade as TR

SEC_START = 65.0
FIRE_AT = 20.0
GRACE = 2                      # seasons in a job before the owner can fire you
SCOUT_PTS = 12
ROUND_NAME = {0: 'Miss the playoffs', 1: 'Make the playoffs', 2: 'Win a playoff round', 3: 'Reach the conference finals', 4: 'Reach the Finals', 5: 'Win the title'}


def clamp(v, lo, hi): return max(lo, min(hi, v))
def h01(key): return (zlib.crc32(str(key).encode()) % 2001) / 1000.0 - 1.0          # stable noise in [-1, 1]


# ------------------------------------------------------------------ owner
def owner_label(sec):
    return 'Thrilled' if sec >= 80 else 'Happy' if sec >= 60 else 'Concerned' if sec >= 40 else 'Unhappy' if sec >= 25 else 'On the hot seat'


def new_owner(C):
    o = dict(sec=SEC_START, tenure=0, fired=False, offers=[], reviews=[], goals=None, jobs=[C.my])
    C.owner = o; set_goals(C); return o


def set_goals(C):
    """expectations for the season that is about to start, from roster strength (rank 0 weakest .. n-1 strongest)."""
    rank, score = TR.strength_rank(C); n = max(2, len(rank)); r = rank.get(C.my, n // 2)
    tw = int(round(clamp(41 + (r - (n - 1) / 2.0) * 1.35, 22, 62)))
    rd = 0 if tw < 38 else 1 if tw < 48 else 2 if tw < 54 else 3 if tw < 58 else 4
    tax = 0.0 if r < n * .5 else 12.0 if r < n * .85 else 25.0
    g = dict(idx=C.idx, label=C.label(), wins=tw, round=rd, round_name=ROUND_NAME[rd], tax=tax, rank=n - r)
    C.owner['goals'] = g; return g


def owner_view(C):
    o = C.owner; S = C.S; g = o.get('goals') or {}
    out = dict(sec=round(o['sec']), label=owner_label(o['sec']), tenure=o['tenure'], fired=o['fired'], offers=o.get('offers', []), goals=g, reviews=o['reviews'][-10:], grace=GRACE, fire_at=FIRE_AT)
    if C.phase == 'season' and S and S.phase == 'regular' and g:
        r = S.rec[C.my]; gp = r['w'] + r['l']
        if gp >= 5:
            pace = r['w'] / gp * 82; out['pace'] = round(pace); out['pace_note'] = 'on pace' if pace >= g['wins'] - 1 else 'behind pace'
    return out


def owner_review(C, entry, reach):
    """end of season: grade the year against the goals and move job security.  Returns the review dict."""
    o = C.owner; g = o.get('goals') or {}
    if not g: return None
    S = C.S; r = S.rec[C.my]; w = r['w']; rch = reach.get(C.my, 0); bill = entry['mine'].get('tax', 0.0) or 0.0
    d_w = clamp((w - g['wins']) * .9, -14, 14); d_r = clamp((rch - g['round']) * 6.0, -12, 18)
    d_t = -min(10.0, max(0.0, bill - g['tax']) * .5)
    d_c = 10.0 if rch == 5 else 0.0
    delta = d_w + d_r + d_t + d_c; before = o['sec']
    o['sec'] = clamp(before + delta + (60 - before) * .08, 0, 100); o['tenure'] += 1
    grade = 'A+' if delta >= 20 else 'A' if delta >= 12 else 'B' if delta >= 4 else 'C' if delta >= -4 else 'D' if delta >= -12 else 'F'
    rv = dict(idx=C.idx, label=C.label(), team=C.my, wins=w, target_wins=g['wins'], reach=rch, target_round=g['round'], tax=round(bill, 1), tax_limit=g['tax'], grade=grade, delta=round(delta, 1), sec=round(o['sec']),
              parts=dict(wins=round(d_w, 1), playoffs=round(d_r, 1), tax=round(d_t, 1), title=d_c))
    o['reviews'].append(rv); o['reviews'] = o['reviews'][-40:]; entry['owner'] = rv
    C.news('Owner review %s: grade %s, job security %d (%s).' % (C.label(), grade, round(o['sec']), owner_label(o['sec'])))
    if C.idx < C.max_seasons and o['sec'] <= FIRE_AT and o['tenure'] >= GRACE and not (getattr(C, 'comm', None) or {}).get('spectate'):
        o['fired'] = True; o['offers'] = job_offers(C); rv['fired'] = True
        C.news('You were fired by the %s ownership. Pick a new job from the offers.' % C.L['teams'][C.my]['name'])
    return rv


def job_offers(C):
    rank, score = TR.strength_rank(C); n = len(rank); rng = random.Random(C.seed * 13 + C.idx)
    pool = [ab for ab in C.L['teams'] if ab != C.my]; pool.sort(key=lambda a: rank[a]); weak = pool[:max(8, n // 2)]
    pick = rng.sample(weak, min(4, len(weak))); out = []
    for ab in pick:
        t = C.L['teams'][ab]; ov = sorted((C.L['players'][i]['ovr'] for i in t['players']), reverse=True)
        out.append(dict(abbr=ab, name=t['name'], color=t['color'], top=ov[0] if ov else 0, avg8=round(sum(ov[:8]) / max(1, min(8, len(ov))), 1), payroll=cap.payroll(C.L, ab)))
    return out


def take_job(C, ab):
    o = C.owner
    if not o.get('fired'): raise ValueError('You have not been fired.')
    if ab not in [x['abbr'] for x in o.get('offers', [])]: raise ValueError('That team did not offer you the job.')
    L = C.L
    for p in L['players'].values():
        for k in ('block', 'demand', 'dnp', 'mood', 'opt_pending'): p.pop(k, None)
    C.my = ab
    if C.S: C.S.my = ab
    o.update(sec=55.0, tenure=0, fired=False, offers=[]); o.setdefault('jobs', []).append(ab); C.mle_used = False
    C.news('You are the new head of basketball operations for the %s.' % L['teams'][ab]['name'])
    if C.phase in ('draft', 'fa'): pass
    set_goals(C); return C.state()


# ------------------------------------------------------------------ morale, demands, block
def expected_min(rank): return [34, 32, 30, 28, 26, 22, 18, 14, 10, 6][rank] if rank < 10 else 3


def mood_of(p): return p.get('mood', 60.0)


def mood_label(m): return 'Happy' if m >= 70 else 'Content' if m >= 50 else 'Restless' if m >= 35 else 'Unhappy'


def morale_tick(C):
    """weekly: drift every player on your roster toward his target mood; unhappy rotation players may demand a trade."""
    if C.phase != 'season' or not C.S or C.S.phase != 'regular': return
    L, S = C.L, C.S; t = L['teams'][C.my]; r = S.rec[C.my]; gp = r['w'] + r['l']
    win = (r['w'] / gp - .5) if gp else 0.0
    mk = cap.Market(L, C.cidx()); order = sorted(t['players'], key=lambda i: -L['players'][i]['ovr']); demands = 0
    active = sum(1 for i in t['players'] if L['players'][i].get('demand'))
    for rk, pid in enumerate(order):
        p = L['players'][pid]; m = mood_of(p); tgt = 56.0 + h01(pid + 'm') * 5
        star = rk < 2
        tgt += win * 30 * (1.4 if star else 1.0)
        st = S.pst.get(pid, {}); pg = st.get('gp', 0)
        if pg >= 6 and rk < 9 and S.out.get(pid, 0) <= 0:
            mins = st.get('sec', 0) / 60.0 / pg; tgt += clamp((mins - expected_min(rk)) * .9, -18, 10)
        ask = mk.ask(p) or 1.0; tgt += clamp((cap.cur_sal(p) / ask - 1) * 20, -10, 6)
        if p.get('block'): tgt -= 14
        if p.get('ext_idx') == C.idx: tgt += 6
        p['mood'] = round(clamp(m + (tgt - m) * .3, 0, 100), 1)
        if (p['mood'] <= 28 and rk < 9 and gp >= 14 and S.day < len(S.sched) * .88 and not p.get('demand') and not p.get('block') and demands < 1 and active < 2
                and random.Random(C.seed * 977 + S.day * 31 + zlib.crc32(pid.encode())).random() < .3):
            p['demand'] = C.idx; p['dnp'] = 'demand'; demands += 1
            C.news('%s has demanded a trade and will not play for you the rest of the season unless he is traded.' % p['name'])
    return demands


def block_tick(C):
    """after the deadline the block ends: anybody still on it is back in the rotation, a little bitter."""
    if C.phase != 'season' or not C.S: return
    ok, why, dl = TR.window(C)
    if ok or (dl is not None and C.S.day < dl and C.S.phase == 'regular'): return
    for i in C.L['teams'][C.my]['players']:
        p = C.L['players'][i]
        if p.get('block'):
            p.pop('block'); p['mood'] = clamp(mood_of(p) - 8, 0, 100)
            if p.get('dnp') == 'block': p.pop('dnp')
            C.news('%s stayed on the block past the deadline. He is back in the rotation.' % p['name'])


def block_set(C, pid, on):
    L = C.L
    if pid not in L['teams'][C.my]['players']: raise ValueError('That player is not on your roster.')
    ok, why, dl = TR.window(C)
    if not ok: raise ValueError(why or 'The trade market is closed.')
    p = L['players'][pid]
    if on:
        if sum(1 for i in L['teams'][C.my]['players'] if L['players'][i].get('block')) >= 3 and not p.get('block'): raise ValueError('You can shop at most 3 players at a time.')
        if p.get('demand'): raise ValueError('He already demanded a trade. Trade him.')
        p['block'] = True; p['dnp'] = 'block'
        C.news('%s is on the trading block and will sit until he is traded, you take him off, or the deadline passes.' % p['name'] if C.phase == 'season' else '%s is on the trading block.' % p['name'])
    else:
        p.pop('block', None)
        if p.get('dnp') == 'block': p.pop('dnp')
    return p


def traded_away(p, new_team_is_mine=False):
    """called when a player changes teams (trade, release): flags tied to your team end."""
    for k in ('block', 'demand', 'dnp', 'opt_pending'): p.pop(k, None)
    p['mood'] = 60.0 if new_team_is_mine else p.get('mood', 60.0)
    if not new_team_is_mine: p.pop('mood', None)


def season_rollover(C):
    for p in C.L['players'].values():
        if p.get('demand'):
            p.pop('demand'); p.pop('dnp', None); p['mood'] = 45.0
        if p.get('dnp') == 'demand': p.pop('dnp')
        if p.get('opt_pending'): p.pop('opt_pending'); (p.get('ctr') or {}).pop('opt', None)


# ------------------------------------------------------------------ extensions and options
def ext_info(C, pid):
    L = C.L; p = L['players'].get(pid)
    if not p or p['team'] != C.my: raise ValueError('That player is not on your roster.')
    c = p.get('ctr') or {}; yl = len(c.get('s') or [])
    if C.phase == 'season' and not (C.S and C.S.phase == 'regular'): why = 'Extensions are closed during the playoffs.'
    elif yl > 1: why = 'Only players in the final year of a deal can be extended.'
    elif p.get('ext_idx') == C.idx: why = 'He was already extended this year.'
    elif p.get('demand'): why = 'He has demanded a trade and will not negotiate.'
    elif mood_of(p) < 35: why = 'He is too unhappy to talk about a new deal (morale %d).' % mood_of(p)
    else: why = ''
    mk = cap.Market(L, C.cidx()); ask = mk.ask(p); m = mood_of(p)
    ask = round(min(mk.ln['max'], ask * (1 + max(0, 55 - m) / 100.0)), 1)
    return dict(pid=pid, name=p['name'], age=p['age'], ovr=p['ovr'], mood=round(m), mood_label=mood_label(m), sal=cap.cur_sal(p), yrs_left=yl, ask=ask, yrs_pref=cap.years_pref(p), ok=not why, why=why,
                min_sal=mk.ln['min'], max_sal=mk.ln['max'], player_opt_disc=.05, team_opt_prem=.05)


def ext_do(C, pid, sal, yrs, opt='none'):
    info = ext_info(C, pid)
    if not info['ok']: raise ValueError(info['why'])
    yrs = int(clamp(int(yrs), 1, 5)); sal = float(sal); opt = opt if opt in ('player', 'team') and yrs >= 2 else 'none'
    req = info['ask'] * (.95 if opt == 'player' else 1.05 if opt == 'team' else 1.0)
    req = min(info['max_sal'], round(req, 1))
    if sal > info['max_sal'] + 1e-6: raise ValueError('The maximum salary is $%.1fM.' % info['max_sal'])
    if sal < req - 1e-6:
        return dict(ok=False, counter=req, msg='%s wants at least $%.1fM a year for that deal.' % (info['name'], req))
    p = C.L['players'][pid]; c = p['ctr']; old = len(c['s'])
    c['s'] += [round(sal * (1 + cap.RAISE) ** i, 1) for i in range(yrs)]
    if opt != 'none': c['opt'] = dict(type=opt, yr=old + yrs - 1)
    p['ext_idx'] = C.idx; p['mood'] = round(clamp(mood_of(p) + 8, 0, 100), 1)
    C.news('Extension: %s signed %d more year%s at $%.1fM%s.' % (p['name'], yrs, '' if yrs == 1 else 's', sal, ' (%s option on the last year)' % opt if opt != 'none' else ''))
    return dict(ok=True, sal=sal, yrs=yrs, opt=opt)


def seed_options(L, rng):
    """some contracts start with a player or team option on the last year (never overwrites an existing option)."""
    for p in L['players'].values():
        c = p.get('ctr')
        if not c or not c.get('s') or len(c['s']) < 2 or c.get('opt'): continue
        r = rng.random()
        if r < .10 and p.get('age', 25) >= 25: c['opt'] = dict(type='player', yr=len(c['s']) - 1)
        elif r < .17: c['opt'] = dict(type='team', yr=len(c['s']) - 1)
    L['opt_seeded'] = True


def option_step(C, ab, pid, p, c, mk, rng):
    """called after a year comes off a contract that carries an option.  Returns 'out' if the contract ends now."""
    o = c['opt']; o['yr'] -= 1
    if o['yr'] > 0: return None
    c.pop('opt', None)                               # the option year is the upcoming season: resolve it now
    ask = mk.ask(p); sal = cap.cur_sal(p)
    if o['type'] == 'player':
        stay = sal >= ask * .93 or p.get('age', 25) >= 33
        if stay: return None
        C.news('%s declined his player option.' % p['name'] if ab == C.my else '%s (%s) declined his player option.' % (p['name'], ab)) if ab == C.my or p['ovr'] >= 60 else None
        return 'out'
    if ab == C.my:
        c['opt'] = o; p['opt_pending'] = True; return None
    return None if (p['ovr'] >= 44 and sal <= ask * 1.25) else 'out'


def option_decide(C, pid, keep):
    p = C.L['players'].get(pid)
    if not p or p['team'] != C.my or not p.get('opt_pending'): raise ValueError('There is no team option to decide on that player.')
    c = p['ctr']; p.pop('opt_pending'); c.pop('opt', None)
    if keep: C.news('You exercised the team option on %s.' % p['name']); return dict(kept=True)
    C.release(pid, bird=C.L['teams'][C.my]['fid']); C.news('You declined the team option on %s. He is a free agent with Bird rights.' % p['name']); return dict(kept=False)


def pending_options(C):
    L = C.L
    return [dict(pid=i, name=L['players'][i]['name'], ovr=L['players'][i]['ovr'], age=L['players'][i]['age'], sal=cap.cur_sal(L['players'][i]), ask=cap.Market(L, C.cidx()).ask(L['players'][i]))
            for i in L['teams'][C.my]['players'] if L['players'][i].get('opt_pending')]


# ------------------------------------------------------------------ scouting
FOG_OVR, FOG_POT = 5.0, 9.0


def fog_rem(p, base):
    lv = p.get('scout', 0); age = p.get('age', 20)
    return base * (1 + clamp((21 - age) * .08, -.2, .3)) * (1 - lv / 3.5)


def fogged(p):
    """what your scouts report for a prospect: an estimate inside a range that always contains the truth."""
    fo, fp = fog_rem(p, FOG_OVR), fog_rem(p, FOG_POT); pid = p['id']
    eo = int(round(p['ovr'] + h01(pid + 'o') * fo)); ep = int(round(p.get('pot', p['ovr']) + h01(pid + 'p') * fp))
    q = dict(p); q['ovr'], q['pot'] = eo, max(eo, ep); fo_i, fp_i = int(round(fo + .49)), int(round(fp + .49))
    q['ovr_r'] = [max(1, eo - fo_i), min(99, eo + fo_i)]; q['pot_r'] = [max(1, q['pot'] - fp_i), min(99, q['pot'] + fp_i)]; q['lvl'] = p.get('scout', 0)
    for k in ('ratings', 'tend', 'cal'): q.pop(k, None)
    return q


def scout_est(p): f = fogged(p); return f['ovr'] * .55 + f['pot'] * .45


def scout_do(C, pid):
    p = next((q for q in C.L['prospects'] if q['id'] == pid), None)
    if not p: raise ValueError('That prospect is not on the board.')
    if p.get('scout', 0) >= 3: raise ValueError('Your scouts already know everything they can about him.')
    if C.scout_pts < 1: raise ValueError('No scouting points left for this class.')
    C.scout_pts -= 1; p['scout'] = p.get('scout', 0) + 1
    return fogged(p)
