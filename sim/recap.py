"""Weekly recap: every game of a 7-day window, each game's best player, injuries, trades, milestones, risers/fallers and the performance of the week.
Pure read of Season state (log, glog, injlog) so any completed week can be rebuilt on demand, in Season and GM Mode alike."""
WEEK = 7

def weeks_done(S):
    """number of completed recap weeks (the last, shorter week counts once the regular season ends)."""
    n = len(S.sched); full = S.day // WEEK
    return full + (1 if S.day >= n and n % WEEK else 0)

def week_total(S): return -(-len(S.sched) // WEEK)

def gmsc(r):          # glog row -> Hollinger game score (rebounds not split, so .5 each)
    return r[5] + .4 * r[12] - .7 * r[13] - .4 * (r[17] - r[16]) + .5 * r[6] + r[8] + .7 * r[7] + .7 * r[9] - .4 * r[11] - r[10]

def _pct(w, l): return w / (w + l) if w + l else .5

def _records(S, upto):
    rec = {t: [0, 0] for t in S.L['teams']}
    for d, h, a, hs, as_, ot in S.log:
        if d >= upto: continue
        rec[h if hs > as_ else a][0] += 1; rec[a if hs > as_ else h][1] += 1
    return rec

def _ranks(S, rec):
    out = {}
    for conf in ('East', 'West'):
        ts = sorted((t for t in rec if S.conf_of[t] == conf), key=lambda t: (-_pct(*rec[t]), t))
        for i, t in enumerate(ts): out[t] = i + 1
    return out

def _streak(S, t, upto):
    s = 0
    for d, h, a, hs, as_, ot in reversed(S.log):
        if d >= upto or t not in (h, a): continue
        w = (hs > as_) == (t == h)
        if s == 0: s = 1 if w else -1
        elif (s > 0) == w: s += 1 if w else -1
        else: break
    return s

def build(S, week, trades=None, date_of=str, my=None):
    n = len(S.sched); total = week_total(S); done = weeks_done(S)
    week = max(1, min(int(week), max(1, done))) if done else 1
    d0, d1 = (week - 1) * WEEK, min(week * WEEK, n)
    L = S.L; P = L['players']; T = L['teams']
    pre = _records(S, d0); post = _records(S, d1); r0 = _ranks(S, pre); r1 = _ranks(S, post)
    def pinfo(pid): p = P.get(pid, {}); return p.get('name', pid), p.get('pos', '')
    # ---- every performance in the window, grouped by game
    games = {}
    for pid, gl in S.glog.items():
        for r in gl:
            if r[19] or not (d0 <= r[0] < d1): continue
            tm = r[20] if len(r) > 20 else P.get(pid, {}).get('team')
            h, a = (tm, r[1]) if r[2] else (r[1], tm)
            games.setdefault((r[0], h, a), []).append((gmsc(r), pid, tm, r))
    rows = []; perf = []; milestones = []; byplayer = {}
    for d, h, a, hs, as_, ot in S.log:
        if not (d0 <= d < d1): continue
        pl = sorted(games.get((d, h, a), []), key=lambda x: -x[0]); top = None
        if pl:
            g, pid, tm, r = pl[0]; nm, pos = pinfo(pid)
            top = dict(pid=pid, name=nm, pos=pos, team=tm, pts=r[5], reb=r[6], ast=r[7], stl=r[8], blk=r[9], fg='%d-%d' % (r[12], r[13]), tp='%d-%d' % (r[14], r[15]), min=r[4], gmsc=round(g, 1))
            if len(pl) > 1: nm2 = pl[1]; r2 = nm2[3]; top['next'] = dict(pid=nm2[1], name=pinfo(nm2[1])[0], team=nm2[2], pts=r2[5], reb=r2[6], ast=r2[7])
        w, l = (h, a) if hs > as_ else (a, h); margin = abs(hs - as_); tags = []
        if ot: tags.append('OT')
        elif margin <= 3: tags.append('THRILLER')
        if margin >= 25: tags.append('BLOWOUT')
        pw, pl_ = _pct(*pre[w]), _pct(*pre[l])
        if sum(pre[w]) >= 5 and sum(pre[l]) >= 5 and pl_ - pw >= .2: tags.append('UPSET')
        rows.append(dict(day=d, date=date_of(d), home=h, away=a, hs=hs, as_=as_, ot=bool(ot), win=w, margin=margin, tags=tags, top=top, mine=my in (h, a) if my else False))
        for g, pid, tm, r in pl:
            opp = a if tm == h else h; nm, pos = pinfo(pid)
            perf.append(dict(pid=pid, name=nm, pos=pos, team=tm, opp=opp, home=bool(r[2]), day=d, date=date_of(d), won=bool(r[3]), score='%d-%d' % ((hs, as_) if tm == h else (as_, hs)), pts=r[5], reb=r[6], ast=r[7], stl=r[8], blk=r[9], tov=r[10], fg='%d-%d' % (r[12], r[13]), tp='%d-%d' % (r[14], r[15]), ft='%d-%d' % (r[16], r[17]), min=r[4], pm=r[18], gmsc=round(g, 1)))
            st = byplayer.setdefault(pid, dict(pid=pid, name=nm, pos=pos, team=tm, gp=0, w=0, g=0.0, pts=0, reb=0, ast=0, stl=0, blk=0)); st['gp'] += 1; st['w'] += int(r[3]); st['g'] += g; st['team'] = tm
            for k, i in (('pts', 5), ('reb', 6), ('ast', 7), ('stl', 8), ('blk', 9)): st[k] += r[i]
            dd = sum(1 for v in (r[5], r[6], r[7], r[8], r[9]) if v >= 10); txt = None
            if r[5] >= 50: txt = '%d points' % r[5]
            elif dd >= 3: txt = 'triple-double: %d/%d/%d' % (r[5], r[6], r[7])
            elif r[5] >= 40: txt = '%d points' % r[5]
            elif r[6] >= 20: txt = '%d rebounds' % r[6]
            elif r[7] >= 15: txt = '%d assists' % r[7]
            elif r[9] >= 6: txt = '%d blocks' % r[9]
            elif r[8] >= 6: txt = '%d steals' % r[8]
            elif r[14] >= 8: txt = '%d threes' % r[14]
            if txt: milestones.append(dict(pid=pid, name=nm, team=tm, opp=opp, day=d, text=txt, big=bool(r[5] >= 50 or dd >= 3 and r[5] >= 25), gmsc=round(g, 1)))
    perf.sort(key=lambda x: -x['gmsc']); milestones.sort(key=lambda x: (-x['big'], -x['gmsc']))
    # ---- player of the week per conference
    potw = {}
    for conf in ('East', 'West'):
        c = [s for s in byplayer.values() if s['gp'] >= 2 and S.conf_of.get(s['team']) == conf]
        if c:
            s = max(c, key=lambda s: s['g'] / s['gp'] + 1.2 * s['w']); gp = s['gp']
            potw[conf] = dict(pid=s['pid'], name=s['name'], pos=s['pos'], team=s['team'], gp=gp, w=s['w'], pts=round(s['pts'] / gp, 1), reb=round(s['reb'] / gp, 1), ast=round(s['ast'] / gp, 1), stl=round(s['stl'] / gp, 1), blk=round(s['blk'] / gp, 1), gmsc=round(s['g'] / gp, 1))
    # ---- team week: records, risers, streaks
    wk = {t: [post[t][0] - pre[t][0], post[t][1] - pre[t][1]] for t in T}
    teams = sorted(({'team': t, 'w': wk[t][0], 'l': wk[t][1], 'rec': '%d-%d' % tuple(post[t]), 'rank': r1[t], 'conf': S.conf_of[t], 'move': r0[t] - r1[t]} for t in T if sum(wk[t])), key=lambda x: (-(x['w'] - x['l']), -x['w'], x['team']))
    movers = sorted(({'team': t, 'move': r0[t] - r1[t], 'from': r0[t], 'to': r1[t], 'rec': '%d-%d' % tuple(post[t])} for t in T if sum(pre[t]) >= 5), key=lambda x: -x['move'])
    risers = [m for m in movers if m['move'] > 0][:3]; fallers = [m for m in reversed(movers) if m['move'] < 0][:3]
    streaks = sorted(({'team': t, 'streak': _streak(S, t, d1)} for t in T), key=lambda x: -abs(x['streak'])); streaks = [x for x in streaks if abs(x['streak']) >= 4][:6]
    perfect = [x['team'] for x in teams if x['l'] == 0 and x['w'] >= 3]; winless = [x['team'] for x in teams if x['w'] == 0 and x['l'] >= 3]
    # ---- injuries
    inj = []
    for i in S.injlog:
        if i.get('po') or not (d0 <= i['day'] < d1): continue
        pid = i['pid']; nm, pos = pinfo(pid); p = P.get(pid, {})
        inj.append(dict(pid=pid, name=i.get('name', nm), pos=pos, team=i.get('team') or p.get('team'), injury=i['injury'], severity=i['severity'], games=i['games'], day=i['day'], date=date_of(i['day']), ovr=p.get('ovr')))
    inj.sort(key=lambda x: (-(x['ovr'] or 0), -x['games']))
    for x in inj: x['out_now'] = x['pid'] in S.out
    tr = [dict(t) for t in (trades or []) if t.get('day') is not None and d0 <= t['day'] < d1]
    for t in tr:
        if not t.get('date'): t['date'] = date_of(t['day'])
    tr.sort(key=lambda t: t['day'])
    for t in tr: t['date'] = date_of(t['day'])
    # ---- headline
    best = perf[0] if perf else None; ng = len(rows)
    pts = sum(r['hs'] + r['as_'] for r in rows)
    head = sub = ''
    if best:
        head = '%s erupts for %d points' % (best['name'], best['pts']) if best['pts'] >= 40 else '%s posts a %d-%d-%d line' % (best['name'], best['pts'], best['reb'], best['ast'])
        sub = 'against %s on %s' % (T[best['opp']]['name'], best['date'])
    stats = dict(games=ng, ppg=round(pts / (2.0 * ng), 1) if ng else 0, ot=sum(1 for r in rows if r['ot']), close=sum(1 for r in rows if r['margin'] <= 5), blowouts=sum(1 for r in rows if 'BLOWOUT' in r['tags']), upsets=sum(1 for r in rows if 'UPSET' in r['tags']),
                 d40=sum(1 for p in perf if p['pts'] >= 40), td=sum(1 for p in perf if sum(1 for k in ('pts', 'reb', 'ast', 'stl', 'blk') if p[k] >= 10) >= 3), inj=len(inj), trades=len(tr))
    big = max(rows, key=lambda r: r['margin']) if rows else None; close = min((r for r in rows if not r['ot']), key=lambda r: r['margin'], default=None)
    mine = None
    if my and my in wk:
        mg = [r for r in rows if r['mine']]; mine = dict(team=my, w=wk[my][0], l=wk[my][1], rec='%d-%d' % tuple(post[my]), rank=r1[my], move=r0[my] - r1[my], games=len(mg))
    return dict(week=week, weeks_done=done, weeks_total=total, day_from=d0, day_to=d1 - 1, date_from=date_of(d0), date_to=date_of(d1 - 1), headline=head, subhead=sub, stats=stats, games=rows, best=best, top=perf[:6], milestones=milestones[:10], potw=potw,
                teams=teams, risers=risers, fallers=fallers, streaks=streaks, perfect=perfect, winless=winless, injuries=inj, trades=tr, biggest=big, closest=close, mine=mine,
                tmeta={t: dict(name=v['name'], color=v['color']) for t, v in T.items()})


# ------------------------------------------------------------------ postseason: one recap per round instead of per week
ROUND_NAME = {0: 'Play-In Tournament', 1: 'First Round', 2: 'Conference Semifinals', 3: 'Conference Finals', 4: 'NBA Finals'}


def rounds_status(S):
    """[{r, name, status: done|live|upcoming, series, games}] for the postseason so far."""
    pd = S.post_days(); cnt = {}
    for d in pd['days']:
        for g in d['games']: cnt[g['round']] = cnt.get(g['round'], 0) + 1
    out = []
    if S.playin:
        gs = S.playin['games']; out.append(dict(r=0, name=ROUND_NAME[0], status='done' if gs and all(g.get('done') for g in gs) else 'live' if cnt.get(0) else 'upcoming', series=0, games=cnt.get(0, 0)))
    for r in (1, 2, 3, 4):
        ss = [s for s in S.series if s['round'] == r]
        st = 'upcoming' if not ss else 'done' if all(s['done'] for s in ss) else 'live'
        out.append(dict(r=r, name=ROUND_NAME[r], status=st, series=len(ss), games=cnt.get(r, 0)))
    return out


def rounds_done(S): return sum(1 for x in rounds_status(S) if x['status'] == 'done')


def build_round(S, rd, date_of=str, my=None, base=0):
    L = S.L; P = L['players']; T = L['teams']; pd = S.post_days(); rs = rounds_status(S)
    avail = [x['r'] for x in rs if x['games']]
    if not avail: return dict(error='The postseason has not started yet.', rounds=rs)
    rd = rd if rd in avail else avail[-1]; info = next(x for x in rs if x['r'] == rd)
    days = [d for d in pd['days'] if any(g['round'] == rd for g in d['games'])]
    gkey = {}; games = []
    for d in days:
        for g in d['games']:
            if g['round'] != rd: continue
            g = dict(g, date=date_of(base + d['day'])); gkey[(g['day'], frozenset((g['home'], g['away'])))] = g; games.append(g)
    seed = lambda t: (S.final_seeds.get(S.conf_of[t], []).index(t) + 1) if t in S.final_seeds.get(S.conf_of[t], []) else None
    # ---- player lines for this round
    rows = []
    for pid, gl in S.glog.items():
        for r in gl:
            if not r[19]: continue
            tm = r[20] if len(r) > 20 else P.get(pid, {}).get('team'); opp = r[1]; g = gkey.get((r[0], frozenset((tm, opp))))
            if g is None: continue
            rows.append((gmsc(r), pid, tm, opp, r, g))
    rows.sort(key=lambda x: -x[0])
    def pn(pid): return P.get(pid, {}).get('name', pid), P.get(pid, {}).get('pos', '')
    perf = []
    for g_, pid, tm, opp, r, g in rows[:12]:
        nm, pos = pn(pid); perf.append(dict(pid=pid, name=nm, pos=pos, team=tm, opp=opp, day=g['day'], date=g['date'], home=bool(r[2]), won=bool(r[3]), score='%d-%d' % ((g['hs'], g['as_']) if tm == g['home'] else (g['as_'], g['hs'])),
                                          pts=r[5], reb=r[6], ast=r[7], stl=r[8], blk=r[9], min=round(r[4]), fg='%d-%d' % (r[12], r[13]), tp='%d-%d' % (r[14], r[15]), gmsc=round(g_, 1), label=g['label'], series=(g['series'] or {}).get('text', '')))
    # ---- round leaders (per-game averages, 2+ games)
    agg = {}
    for g_, pid, tm, opp, r, g in rows:
        a = agg.setdefault(pid, dict(pid=pid, team=tm, gp=0, pts=0, reb=0, ast=0, g=0.0, w=0)); a['gp'] += 1; a['pts'] += r[5]; a['reb'] += r[6]; a['ast'] += r[7]; a['g'] += g_; a['w'] += int(bool(r[3]))
    leaders = []
    for a in sorted((a for a in agg.values() if a['gp'] >= 2), key=lambda a: -(a['g'] / a['gp'] + 1.2 * a['w']))[:6]:
        nm, pos = pn(a['pid']); gp = a['gp']; leaders.append(dict(pid=a['pid'], name=nm, pos=pos, team=a['team'], gp=gp, pts=round(a['pts'] / gp, 1), reb=round(a['reb'] / gp, 1), ast=round(a['ast'] / gp, 1), gmsc=round(a['g'] / gp, 1)))
    # ---- series cards
    series = []
    for s in [s for s in S.series if s['round'] == rd]:
        hi, lo = s['hi'], s['lo']; pair = frozenset((hi, lo)); sg = [g for g in games if g['kind'] == 'series' and frozenset((g['home'], g['away'])) == pair]
        pr = {}
        for g_, pid, tm, opp, r, g in rows:
            if frozenset((tm, opp)) == pair: x = pr.setdefault(pid, dict(pid=pid, team=tm, gp=0, pts=0, reb=0, ast=0, g=0.0)); x['gp'] += 1; x['pts'] += r[5]; x['reb'] += r[6]; x['ast'] += r[7]; x['g'] += g_
        mv = max(pr.values(), key=lambda x: x['g'] / x['gp'], default=None) if pr else None
        top = None
        if mv:
            nm, pos = pn(mv['pid']); gp = mv['gp']; top = dict(pid=mv['pid'], name=nm, pos=pos, team=mv['team'], pts=round(mv['pts'] / gp, 1), reb=round(mv['reb'] / gp, 1), ast=round(mv['ast'] / gp, 1))
        wins = s['wins']; wh, wl = wins.get(hi, 0), wins.get(lo, 0); win = s.get('winner'); los = s.get('loser')
        upset = bool(win) and ((seed(win) or 0) > (seed(los) or 0) if S.conf_of[hi] == S.conf_of[lo] else False)
        series.append(dict(id=s['id'], conf=s['conf'], hi=hi, lo=lo, hi_seed=seed(hi), lo_seed=seed(lo), wh=wh, wl=wl, done=bool(s['done']), winner=win, loser=los, sweep=bool(win) and min(wh, wl) == 0, upset=upset, game7=bool(win) and wh + wl == 7,
                           games=[dict(n=g['n'], day=g['day'], home=g['home'], away=g['away'], hs=g['hs'], as_=g['as_'], ot=g['ot'], winner=g['winner']) for g in sg], mvp=top, mine=bool(my) and my in (hi, lo)))
    series.sort(key=lambda x: (x['conf'] != 'East', x['id']))
    pin = []
    if rd == 0 and S.playin:
        for g in games: pin.append(dict(g))
    # ---- injuries during the round
    ds = {g['day'] for g in games}; inj = []
    for i in S.injlog:
        if not i.get('po') or i['day'] not in ds: continue
        pid = i['pid']; nm, pos = pn(pid); p = P.get(pid, {})
        inj.append(dict(pid=pid, name=i.get('name', nm), pos=pos, team=i.get('team') or p.get('team'), injury=i['injury'], severity=i['severity'], games=i['games'], ovr=p.get('ovr', 0), out_now=pid in S.out))
    inj.sort(key=lambda x: (-(x['ovr'] or 0), -x['games']))
    mg = [g for g in games if my in (g['home'], g['away'])] if my else []
    # ---- headline + stats
    done_s = [s for s in series if s['done']]; best = perf[0] if perf else None
    stats = dict(games=len(games), series=len(series), done=len(done_s), sweeps=sum(1 for s in done_s if s['sweep']), upsets=sum(1 for s in done_s if s['upset']), game7=sum(1 for s in done_s if s['game7']),
                 ot=sum(1 for g in games if g['ot']), close=sum(1 for g in games if abs(g['hs'] - g['as_']) <= 5), ppg=round(sum(g['hs'] + g['as_'] for g in games) / (2.0 * len(games)), 1) if games else 0,
                 d40=sum(1 for x in rows if x[4][5] >= 40), inj=len(inj))
    head = sub = ''
    if best:
        head = '%s erupts for %d points' % (best['name'], best['pts']) if best['pts'] >= 40 else '%s posts a %d-%d-%d line' % (best['name'], best['pts'], best['reb'], best['ast'])
        sub = 'against %s · %s' % (T[best['opp']]['name'], best['label'])
    mine = None
    if my and mg:
        ms = next((s for s in series if s['mine']), None); mine = dict(team=my, games=len(mg), series=ms)
    champ = S.champion if rd == 4 and info['status'] == 'done' else None
    return dict(round=rd, name=ROUND_NAME[rd], status=info['status'], rounds=rs, rounds_done=sum(1 for x in rs if x['status'] == 'done'), date_from=games[0]['date'] if games else '', date_to=games[-1]['date'] if games else '',
                headline=head, subhead=sub, best=best, perfs=perf, leaders=leaders, stats=stats, series=series, playin=pin, games=games, injuries=inj, mine=mine, champion=champ, finals_mvp=S.finals_mvp if champ else None,
                tmeta={t: dict(name=v['name'], color=v['color']) for t, v in T.items()})
