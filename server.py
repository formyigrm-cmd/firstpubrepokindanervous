#!/usr/bin/env python3
"""GM Lab server (Public Beta). stdlib only.  python3 server.py [port]   ->  http://localhost:8765
Default teams live in data/league.json: edit that file to mod the game. The game itself never writes to it."""
import json, os, sys, threading, time, random, traceback
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
from sim.engine import Game
from sim.props import PropBook, grade, payout, STATS, COMBOS, LABEL
from sim.season import Season, DIV_OF
from sim import adv as ADV
from sim.dailydraft import DailyDraft
from sim import gm as GMX
from sim import front as FO
from sim import hw as HW
from sim import commish as COM
from sim import cards as CARDS
import collections, io, zipfile
REQLOG = collections.deque(maxlen=60); ERRLOG = collections.deque(maxlen=25)
import datetime

JSON_PATH = os.path.join(ROOT, 'data', 'league.json')
LEAGUE = json.load(open(JSON_PATH)); JSON_LEAGUE = LEAGUE; LOCK = threading.RLock()
GAMES = {}; BOOKS = {}; BETS = {}; BANK = {'bankroll': 1000.0, 'history': []}
STATIC = os.path.join(ROOT, 'static'); SEASON_PATH = os.path.join(ROOT, 'data', 'season.json'); SEASON = None
if os.path.exists(SEASON_PATH):
    try: SEASON = Season.load(LEAGUE, SEASON_PATH)
    except Exception: SEASON = None

CAREER = None            # active GM Lab career (GM mode only)
MAIN = {}

@contextmanager
def mode_ctx(mode):
    """GM requests (header X-Mode: gm) run against the career's private league + season; everything else against data/league.json."""
    global LEAGUE, SEASON, DD
    with LOCK:
        if mode == 'gm' and CAREER:
            saved = (LEAGUE, SEASON, DD); LEAGUE, SEASON = CAREER.L, CAREER.S; DD = DD_GM; DD_GM.group = 'gm%s' % CAREER.seed
            COM.set_gap(SEASON)
            try: yield
            finally: CAREER.S = SEASON; LEAGUE, SEASON, DD = saved; COM.CUR_GAP[0] = None
        else: yield

def live_sid(g):
    return next((k for k, v in GAMES.items() if v is g), None)

def hw_ctx(mode=None):
    gm = mode == 'gm' and CAREER and SEASON is CAREER.S
    return dict(S=SEASON, L=LEAGUE, C=(CAREER if gm else None), GAMES=GAMES, adv=adv_cache, live_sid=live_sid, name=('GM Lab career' if gm else 'GM Lab league'))


WALLETS = {}
def _pplayers(av, own):
    c = {}
    for x in av:
        if x['k'] == 'play' and x['id'] not in own: c.setdefault(x['pid'], [x['pid'], x['n'], 0])[2] += 1
    return sorted(c.values(), key=lambda v: -v[2])[:80]
def vault_api(path, q, body, mode):
    """Vault (collectible play cards). Runs inside mode_ctx, so SEASON is the league season or the GM career's season."""
    if not SEASON: return dict(error='Start a season first.'), 400
    gm = mode == 'gm' and CAREER and SEASON is CAREER.S
    if mode == 'gm' and not gm: return dict(error='Start or load a GM career first.'), 400
    grp = 'gm%s' % CAREER.seed if gm else 'league'; label = GMX.label(CAREER.idx) if gm else '2026-27'
    W = WALLETS.get(grp) or WALLETS.setdefault(grp, CARDS.Wallet(grp)); S = SEASON
    if not hasattr(S, 'vault') or S.vault is None: S.vault = CARDS.new_pool()
    CARDS.collect(S, W)
    sub = path.split('/api/vault/')[1]
    def tm(a): return LEAGUE['teams'][a]['color'] if a in LEAGUE['teams'] else '#6b5cff'
    def deco(c, owned=None):
        c = dict(c); pl = LEAGUE['players'].get(c['pid'], {}); c['num'] = pl.get('num', ''); c['pos'] = pl.get('pos', '')
        c['color'] = tm(c['t']); c['rar'] = CARDS.RAR[c['ra']]; c['date'] = date_of(c['d']) if not c['po'] else 'Playoffs'
        c['catl'] = CARDS.CAT_LABEL.get(c['cat'], 'Performance')
        if owned is not None: c['owned'] = c['id'] in owned
        return c
    env = dict(L=LEAGUE, date_of=date_of)
    if sub == 'home':
        env['cur'] = (int(q['po']), int(q['day'])) if q.get('day') not in (None, '') else None
        r = CARDS.home(S, W, env); r['karma'] = W.karma; return r, 200
    if sub == 'game':
        r = CARDS.game_view(S, W, env, q.get('gid', ''))
        if W.dirty: W.save(); W.dirty = False
        return (r, 200) if r else (dict(error='Game not found.'), 404)
    if sub == 'polls':
        sl = [o for o in CARDS.slate(S) if o['state'] == 'pre']
        past = [dict(gid=k, **v) for k, v in W.polls.items() if v.get('res')][-12:][::-1]
        return dict(slate=[CARDS.poll_pack(S, W, env, o) for o in sl], past=past, karma=W.karma, klog=W.klog[-10:][::-1], next=1000 - W.karma % 1000), 200
    if sub == 'poll':
        gid = body.get('gid'); kind = body.get('kind'); o = next((x for x in CARDS.slate(S) if CARDS.gid_of(x['po'], x['day'], x['h'], x['a']) == gid), None)
        if o is None or o['state'] != 'pre' or gid in S.vault.get('games', {}): return dict(error='That game has already started.'), 400
        pc = CARDS.poll_card(S, LEAGUE, o['h'], o['a']); pl = W.polls.setdefault(gid, {})
        if pl.get('res'): return dict(error='Already settled.'), 400
        if kind == 'spread':
            pl['spread'] = dict(pick=body.get('pick'), wager=max(10, min(100, int(body.get('wager') or 10))), fav=pc['fav'], line=pc['line'])
        elif kind == 'top':
            t = next((x for x in pc['top'] if x['pid'] == body.get('pick')), None)
            if not t: return dict(error='Pick one of the listed players.'), 400
            pl['top'] = dict(pid=t['pid'], n=t['n'], pay=t['pay'])
        elif kind in ('h2', 'q4'): pl[kind] = dict(pick=body.get('pick'))
        else: return dict(error='Unknown poll.'), 400
        W.save(); return dict(mine=pl), 200
    if sub == 'react':
        i = body.get('id'); em = body.get('emoji')
        if not i: return dict(error='No play.'), 400
        if W.rx.get(i) == em: W.rx.pop(i, None)
        else:
            W.rx[i] = em
            if W.kday['rx'] != S.day: W.kday['rx'] = S.day; W.earn_karma(10, 'Reacted to a play', S.day)
        W.save(); return dict(my=W.rx.get(i), karma=W.karma), 200
    if sub == 'comment':
        i = body.get('id'); tx = (body.get('text') or '').strip()[:280]
        if not i or not tx: return dict(error='Write something first.'), 400
        W.cm.setdefault(i, []).append(dict(t=tx, d=S.day))
        if W.kday['cm'] != S.day: W.kday['cm'] = S.day; W.earn_karma(10, 'Commented', S.day)
        W.save(); return dict(comments=W.cm[i], karma=W.karma), 200
    if sub == 'rankings': return dict(rows=CARDS.rankings(S, int(q.get('win', 7)), q.get('kind', 'players'))), 200
    if sub == 'pcard':
        r = CARDS.edit_pcard(W, str(body.get('season')), body.get('pid'), body)
        return r, (400 if 'error' in r else 200)
    if sub == 'standings': return dict(st=CARDS.standings(S, LEAGUE)), 200
    if sub == 'state':
        collect_av = CARDS.available(S, S.vault); own = W.owned()
        games = {}
        for x in collect_av:
            if x['k'] == 'play' and x['id'] not in own: games.setdefault(x['g'], x['d'])
        last = max(games.values()) if games else None
        gl = [dict(g=k, d=v) for k, v in games.items() if v == last][:24] if last is not None else []
        for r in gl: _, ab, bb = r['g'].split('|'); r['label'] = '%s @ %s' % (bb, ab); r['h'] = ab; r['a'] = bb
        W.bind(S, label); W.save()
        return dict(chips=W.chips, label=label, day=S.day, date=date_of(S.day), mode='gm' if gm else 'league', in_circ=len([x for x in collect_av if x['id'] not in own]),
                    owned=len(own), packs={k: dict(label=v[0], price=v[1], plays=v[2], perfs=v[3], blurb=v[4]) for k, v in CARDS.PACKS.items()},
                    tiers=[dict(name=t[0], at=t[1], mult=t[2]) for t in CARDS.TIERS], games=gl, teams=sorted(LEAGUE['teams']), my=S.my,
                    traits=[dict(name=k, tier=v[0], src=v[1]) for k, v in CARDS.TRAITS.items()], prestige=CARDS.combinable(W), untouch=W.untouch,
                    ledger=W.ledger[-8:], karma=W.karma, next_k=1000 - W.karma % 1000, pplayers=_pplayers(collect_av, own)), 200
    if sub == 'feed':
        V = S.vault; days = sorted({(x['po'], x['d']) for x in V['pool']}, reverse=True)
        if not days: return dict(days=[], plays=[]), 200
        po, d = (int(q['po']), int(q['day'])) if 'day' in q else days[0]
        own = W.owned(); pl = [deco(x, own) for x in V['pool'] if x['d'] == d and x['po'] == po and x['k'] == 'play']
        pl.sort(key=lambda x: (x['g'], int(x['id'].split('#')[1])))
        return dict(days=[dict(po=a, d=b, date=date_of(b) if not a else 'Playoffs G%d' % (b + 1)) for a, b in days[:60]], cur=dict(po=po, d=d), plays=pl, circ=(d < S.day if not po else d < S.po_day)), 200
    if sub == 'collection':
        return dict(cards=[deco(c, set()) | dict(untouch=c['id'] in W.untouch) for c in W.cards][::-1], players=[dict(x, color=tm(x['t'])) for x in CARDS.players_view(W)], ach=CARDS.achievements(W, sorted(LEAGUE['teams'])), cats=CARDS.CATS, prestige=CARDS.combinable(W)), 200
    if sub == 'open':
        r = CARDS.open_pack(S, W, body.get('kind'), body, label)
        if 'cards' in r: r['cards'] = [deco(c) for c in r['cards']]
        return r, (400 if 'error' in r else 200)
    if sub == 'prestige':
        r = CARDS.prestige(W, body.get('ids') or [])
        if 'card' in r: r['card'] = deco(r['card'])
        return r, (400 if 'error' in r else 200)
    if sub == 'untouch':
        i = body.get('id')
        if i in W.untouch: W.untouch.remove(i)
        elif i in W.owned() and len(W.untouch) < 3: W.untouch.append(i)
        else: return dict(error='Up to 3 untouchable cards.'), 400
        W.save(); return dict(untouch=W.untouch), 200
    return dict(error='Unknown Vault route.'), 404

def reg_night(S):
    for o in (S.night or {}).get('games', []): GAMES[o['sid']] = o['g']

def tick():
    """True Time: bring every running game night to the wall clock (games finish and are recorded on time even if nobody is looking)."""
    for S in {id(x): x for x in (SEASON, CAREER.S if CAREER else None) if x}.values():
        if S.night: S.night_sync(); reg_night(S)

def _ticker():
    while True:
        time.sleep(1.0)
        try:
            with LOCK: tick()
        except Exception: traceback.print_exc()

def date_of(day): return (datetime.date(2026, 10, 20) + datetime.timedelta(days=COM.shift(day))).strftime('%a %b %d, %Y')

DD = DailyDraft(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'dailydraft.json'))
DD_MAIN = DD
DD_GM = DailyDraft(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'dailydraft_gm.json'))

def new_season(body):
    global SEASON
    SEASON = Season(LEAGUE, int(body.get('seed') or random.randrange(1, 10**6)), int(body.get('games', 82)), body.get('my', 'ATL'), SEASON_PATH, asb=True); SEASON.save(); DD.reset('%s-%s' % (SEASON.seed, SEASON.games)); DD.save()

def season_state():
    S = SEASON
    if not S: return dict(active=False)
    nxt = S.next_my_game(); r = S.rec[S.my]
    from sim import recap as _RC
    return dict(active=True, asb=S.asb, asg_ready=bool(S.asg), weeks_done=_RC.weeks_done(S), weeks_total=_RC.week_total(S), po_rounds=(_RC.rounds_status(S) if S.phase != 'regular' else []), day=S.day, total_days=len(S.sched), date=date_of(S.day), complete=S.complete(), my=S.my, my_rec='%d-%d' % (r['w'], r['l']), seed=S.seed,
                next=(dict(day=nxt[0], date=(date_of(nxt[0]) if S.phase == 'regular' else ('Play-in' if S.phase == 'playin' else 'Playoffs')), home=nxt[1], away=nxt[2]) if nxt else None), live=bool(S.live), tt=S.tt, night=bool(S.night), slate=(S.slate() if not S.live else dict(day=None, games=[])), standings=S.standings(), phase=S.phase, my_status=S.my_status(), playin=S.playin, series=S.series, champion=S.champion, finals_mvp=S.finals_mvp, po_games=S.po_games, final_seeds=getattr(S, 'final_seeds', {}),
                games_played=sum(r['w'] + r['l'] for r in S.rec.values()) // 2, injured=[dict(pid=p, name=LEAGUE['players'][p]['name'], team=LEAGUE['players'][p]['team'], games=g) for p, g in sorted(S.out.items(), key=lambda x: -x[1]) if LEAGUE['players'][p]['team'] == S.my])

_ADV = {}
def adv_cache():
    k = (id(SEASON), SEASON.gid)
    if _ADV.get('k') != k:
        tr, lg = ADV.team_table(SEASON); _ADV.update(k=k, teams=tr, lg=lg, players=ADV.player_table(SEASON, 1))
    return _ADV

def profile(pid):
    if pid not in LEAGUE['players'] and CAREER:
        p = CAREER._find(pid)
        if p.get('stats_src') == 'prospect' and CAREER.draft is not None or p.get('stats_src') == 'prospect': p = dict(p, **{k: v for k, v in FO.fogged(p).items() if k in ('ovr', 'pot')}); p['ratings'] = {}
        return dict(id=pid, name=p['name'], num=p.get('num'), pos=p['pos'], ht=p['ht'], wt=p['wt'], age=p.get('age'), team=None, team_name='Retired' if p.get('retired') else 'Free agent' if not p.get('stats_src') == 'prospect' else 'Draft prospect', color='#5b6b86', role=p.get('role'),
                    ovr=p['ovr'], pot=p.get('pot'), origin=p.get('origin'), bio=p.get('bio'), flags=[], stats_src=p.get('stats_src'), baseline=None, ratings=p['ratings'], tend=p['tend'], starter=False, teammates=[], live=None, coach='', team_record='',
                    season=None, adv=None, phase=None, career=p.get('hist', []), honors=p.get('honors', []), rookie=p.get('rookie'))
    p = LEAGUE['players'][pid]; t = LEAGUE['teams'][p['team']]
    live = None
    for gid, g in GAMES.items():
        if g.over: continue
        for tm in g.sides.values():
            if pid in tm.players:
                pl = tm.players[pid]; live = dict(game=gid, on=pl.on, energy=round(pl.energy), st=g.pstat(pl), out=pl.out, dq=pl.dq)
    d = dict(id=pid, name=p['name'], num=p['num'], pos=p['pos'], ht=p['ht'], wt=p['wt'], age=p.get('age'), team=p['team'], team_name=t['name'], color=t['color'], role=p.get('role'), status=p.get('status'),
             tw=p.get('tw'), rookie=p.get('rookie'), tmin=p.get('tmin'), ovr=p['ovr'], bio=p.get('bio'), flags=p.get('flags', []), stats_src=p.get('stats_src'), baseline=(dict(g=p.get('g'), mpg=p.get('mpg'), **(p.get('line') or {})) if p.get('g') else None),
             ratings=p['ratings'], tend=p['tend'], starter=pid in t['starters'], teammates=[dict(id=i, name=LEAGUE['players'][i]['name']) for i in t['players'] if i != pid][:14], live=live,
             coach=t['coach'], team_record=t['record'])
    d['season'] = SEASON.player_card(pid) if SEASON else None
    d['adv'] = next((x for x in adv_cache()['players'] if x['pid'] == pid), None) if SEASON and SEASON.gid else None
    d['phase'] = SEASON.phase if SEASON else None
    if LEAGUE.get('gm'): d['career'] = p.get('hist', []); d['honors'] = p.get('honors', []); d['pot'] = p.get('pot'); d['origin'] = p.get('origin')
    from sim import allstar as _AS
    d['country'] = _AS.country_of(p); d['country_name'] = _AS.NAMES.get(d['country'], d['country'])
    return d

def team_view(ab):
    t = LEAGUE['teams'][ab]
    ps = []
    for pid in t['players']:
        p = LEAGUE['players'][pid]
        ps.append(dict(id=pid, name=p['name'], num=p['num'], pos=p['pos'], ht=p['ht'], age=p.get('age'), ovr=p['ovr'], mpg=p.get('mpg'), g=p.get('g'), status=p.get('status'),
                       role=p.get('role'), tmin=p.get('tmin', 0), tw=p.get('tw'), ratings=p['ratings'], tend=p['tend'], stats_src=p.get('stats_src'), injury=p.get('injury'),
                       starter=pid in t['starters']))
    return dict(abbr=ab, name=t['name'], color=t['color'], coach=t['coach'], record=t['record'], identity=t['identity'], notes=t.get('notes', []),
                starters=t['starters'], rotation=t['rotation'], players=ps, conf=t['conf'])

def new_game(body):
    home, away = body['home'], body['away']
    seed = body.get('seed'); seed = int(seed) if seed not in (None, '') else random.randrange(1 << 30)
    lu = body.get('lineups') or {}
    g = Game(LEAGUE, home, away, seed=seed, opts=body.get('opts'), lineups=lu)
    gid = '%d-%s-%s' % (int(time.time() * 1000) % 10**9, home, away)
    GAMES[gid] = g; BETS[gid] = []
    return gid, g

def ev_slice(g, since): return g.events[since:]

def game_payload(gid, since=0):
    g = GAMES[gid]
    return dict(id=gid, snap=g.snapshot(), events=ev_slice(g, since), next=len(g.events), over=g.over, bank=BANK['bankroll'])

def box(g):
    out = {}
    for s, tm in g.sides.items():
        rows = []
        for p in tm.roster:
            st = g.pstat(p)
            if p.sec == 0 and not p.out and not p.dq and p.st['pf'] == 0: st['dnp'] = True
            rows.append(dict(id=p.id, name=p.name, pos=p.pos, num=p.num, starter=p in tm.starters, on=p.on, out=p.out, dq=p.dq, energy=round(p.energy), **st))
        out[s] = dict(abbr=tm.abbr, name=tm.name, players=rows)
    return dict(box=out, totals=g.team_totals(), qscores=g.q_scores, validate=g.validate() if g.over else [], lead_changes=g.lead_changes, ties=g.ties,
                shots=g.shots[-400:] if False else g.shots)

def settle(gid):
    g = GAMES[gid]; res = []
    for b in BETS[gid]:
        if b['status'] != 'open': continue
        p = next((tm.players[b['pid']] for tm in g.sides.values() if b['pid'] in tm.players), None)
        st = g.pstat(p)
        from sim.props import val
        if b['stat'] in ('dd', 'td'):
            n = sum(1 for k in ('pts', 'reb', 'ast', 'stl', 'blk') if val(st, k) >= 10); final = 1 if n >= (2 if b['stat'] == 'dd' else 3) else 0
        else: final = val(st, b['stat'])
        r = grade(b['side'], b['line'], final, b['stat'])
        b['final'] = final; b['status'] = r
        if r == 'win': b['pnl'] = round(payout(b['stake'], b['odds']), 2); BANK['bankroll'] += b['stake'] + b['pnl']
        elif r == 'push': b['pnl'] = 0.0; BANK['bankroll'] += b['stake']
        else: b['pnl'] = -b['stake']
        res.append(b)
    return res

def get_book(gid, n=160):
    g = GAMES[gid]
    if gid not in BOOKS:
        h, a = g.sides['H'].abbr, g.sides['A'].abbr
        lu = {tm.abbr: dict(starters=[p.id for p in tm.starters]) for tm in g.sides.values()}
        BOOKS[gid] = PropBook(LEAGUE, h, a, n=n, seed=g.seed % 9973 + 1, lineups=lu)
    return BOOKS[gid]

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, obj, code=200):
        try:
            REQLOG.append(dict(t=time.strftime('%H:%M:%S'), m=self.command, path=self.path[:120], code=code, err=(str(obj.get('error'))[:200] if isinstance(obj, dict) and obj.get('error') else None)))
        except Exception: pass
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.send_header('Cache-Control', 'no-store'); self.send_header('Access-Control-Allow-Origin', '*'); self.end_headers(); self.wfile.write(b)
    def do_OPTIONS(self):
        self.send_response(204); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Mode'); self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS'); self.end_headers()
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; mode = self.headers.get('X-Mode') or q.get('mode')
        try:
            if u.path.startswith('/api/gm/'):
                with LOCK: return self.gm_get(u.path, q)
            with mode_ctx(mode):
                if u.path == '/api/hw/savefile':
                    tick(); ctx = hw_ctx(mode); lv = q.get('level') or 'full'
                    b = HW.snapshot(ctx, lv).encode('utf-8'); day = ctx['S'].day if ctx.get('S') else 0
                    fn = 'GM-Lab-league-%s-day%d.md' % (lv, day); self.send_response(200)
                    self.send_header('Content-Type', 'text/markdown; charset=utf-8'); self.send_header('Content-Length', str(len(b))); self.send_header('Content-Disposition', 'attachment; filename="%s"' % fn)
                    self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(b); return
                if u.path.startswith('/api/hw/'):
                    tick(); return self.send(HW.handle(u.path, q, hw_ctx(mode)))
                tick()
                if u.path == '/api/teams':
                    return self.send([dict(abbr=a, name=t['name'], color=t['color'], conf=t['conf'], coach=t['coach'], record=t['record'],
                                           top=[LEAGUE['players'][i]['name'] for i in t['rotation'][:3]], top_ids=t['rotation'][:3]) for a, t in LEAGUE['teams'].items()])
                if u.path.startswith('/api/team/'): return self.send(team_view(u.path.split('/')[-1]))
                if u.path == '/api/state': return self.send(game_payload(q['id'], int(q.get('since', 0))))
                if u.path == '/api/box': return self.send(box(GAMES[q['id']]))
                if u.path == '/api/props/pregame':
                    pb = get_book(q['id']); return self.send(dict(rows=pb.pregame(), n=pb.n, bank=BANK['bankroll']))
                if u.path == '/api/props/live':
                    g = GAMES[q['id']]; pb = get_book(q['id'])
                    pids = q['pids'].split(',') if q.get('pids') else None
                    return self.send(dict(rows=pb.live_board(g, pids), bank=BANK['bankroll']))
                if u.path == '/api/bets': return self.send(dict(bets=BETS.get(q['id'], []), bank=BANK['bankroll']))
                if u.path == '/api/player': return self.send(profile(q['id']))
                if u.path == '/api/season/state': return self.send(season_state())
                if u.path == '/api/season/awards': return self.send(SEASON.awards() if SEASON else dict(note='no season'))
                if u.path == '/api/season/adv_teams':
                    if not SEASON or not SEASON.gid: return self.send(dict(rows=[], league=None))
                    c = adv_cache(); return self.send(dict(rows=list(c['teams'].values()), league=c['lg']))
                if u.path == '/api/season/adv_players':
                    if not SEASON or not SEASON.gid: return self.send(dict(rows=[]))
                    mg = int(q.get('min_gp', 1)); tm = q.get('team') or None
                    return self.send(dict(rows=[x for x in adv_cache()['players'] if x['gp'] >= mg and (not tm or x['team'] == tm)]))
                if u.path == '/api/dd/props':
                    if not SEASON: return self.send(dict(error='Start a season first.'))
                    return self.send(DD.props_state(SEASON))
                if u.path == '/api/season/box':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    try: return self.send(SEASON.box(int(q['day']), q['home'], q['away'], q.get('po') == '1'))
                    except ValueError as e: return self.send(dict(error=str(e)), 400)
                if u.path == '/api/season/allstar':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    if SEASON.asb is None: return self.send(dict(ready=False, none=True, error='This season has no All-Star break (it was started before the break was added).'))
                    if not SEASON.asg: return self.send(dict(ready=False, day=SEASON.asb, date=date_of(SEASON.asb), days_left=SEASON.asb - SEASON.day, error='The All-Star break starts on %s.' % date_of(SEASON.asb)))
                    A = dict(SEASON.asg); A['ready'] = True; A['dates'] = [date_of(SEASON.asb + i) for i in range(5)]; A['my'] = SEASON.my
                    A['tmeta'] = {t: dict(name=v['name'], color=v['color']) for t, v in LEAGUE['teams'].items()}
                    return self.send(A)
                if u.path == '/api/season/recap':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    from sim import recap as RC
                    done = RC.weeks_done(SEASON)
                    if not done: return self.send(dict(weeks_done=0, weeks_total=RC.week_total(SEASON), error='The first week has not finished yet.'))
                    wk = int(q['week']) if q.get('week') not in (None, '') else done
                    tr = [t for t in (CAREER.trades + CAREER.cpu_trades) if t.get('idx') == CAREER.idx] if (CAREER and self.headers.get('X-Mode') == 'gm') else []
                    return self.send(RC.build(SEASON, wk, tr, date_of, SEASON.my))
                if u.path == '/api/season/rrecap':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    from sim import recap as RC
                    if SEASON.phase == 'regular': return self.send(dict(error='The postseason has not started yet.', rounds=[]))
                    rd = int(q['round']) if q.get('round') not in (None, '') else -1
                    return self.send(RC.build_round(SEASON, rd, date_of, SEASON.my, len(SEASON.sched) + 3))
                if u.path == '/api/season/postdays':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    r = SEASON.post_days(); base = len(SEASON.sched) + 3
                    for dd in r['days']: dd['date'] = date_of(base + dd['day'])
                    r['next_date'] = date_of(base + r['next_day']); return self.send(r)
                if u.path == '/api/season/scores':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    po = q.get('po') == '1'; d = int(q['day']) if q.get('day') not in (None, '') else max(0, (SEASON.po_day if po else SEASON.day) - 1)
                    from sim import recap as RC
                    recs = {} if po else {t: '%d-%d' % tuple(v) for t, v in RC._records(SEASON, d + 1).items()}
                    return self.send(dict(day=d, date=date_of(d), games=SEASON.scoreboard(d, po), last=(SEASON.day if not po else SEASON.po_day) - 1, recs=recs))
                if u.path == '/api/season/scoredays':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    cnt = {}; mine = set()
                    for d, h, a, hs, as_, ot in SEASON.log:
                        cnt[d] = cnt.get(d, 0) + 1
                        if SEASON.my in (h, a): mine.add(d)
                    asb = list(range(SEASON.asb, SEASON.asb + 5)) if SEASON.asb is not None else []
                    return self.send(dict(days=[dict(day=d, date=date_of(d), n=cnt.get(d, 0), my=d in mine, asb=d in asb) for d in range(SEASON.day)], asb=asb, my=SEASON.my, phase=SEASON.phase))
                if u.path.startswith('/api/vault/'):
                    r, code = vault_api(u.path, q, {}, mode); return self.send(r, code)
                if u.path == '/api/dd/state':
                    if not SEASON: return self.send(dict(error='Start a season first.'))
                    return self.send(DD.state(SEASON))
                if u.path == '/api/season/leaders': return self.send(SEASON.leaders(q.get('stat', 'pts'), 15))
                if u.path == '/api/season/team': return self.send(SEASON.team_players(q.get('abbr', SEASON.my)))
                if u.path == '/api/season/schedule':
                    ab = q.get('abbr', SEASON.my); res = [dict(day=d, date=date_of(d), home=h, away=a, hs=hs, as_=as_, ot=ot) for d, h, a, hs, as_, ot in SEASON.log if ab in (h, a)]
                    up = [dict(day=d, date=date_of(d), home=h, away=a) for d in range(SEASON.day, len(SEASON.sched)) for h, a in SEASON.sched[d] if ab in (h, a)][:10]
                    return self.send(dict(results=res[-25:], upcoming=up))
                if u.path == '/api/games': return self.send([dict(id=k, home=g.sides['H'].abbr, away=g.sides['A'].abbr, score=g.score, q=g.q, over=g.over) for k, g in GAMES.items()])
                return self.static(u.path)
        except KeyError as e: return self.send(dict(error='not found: %s' % e), 404)
        except Exception as e: ERRLOG.append(dict(t=time.strftime('%H:%M:%S'), path=self.path[:120], tb=traceback.format_exc()[-2500:])); traceback.print_exc(); return self.send(dict(error=str(e)), 500)
    def do_POST(self):
        u = urlparse(self.path); n = int(self.headers.get('Content-Length', 0) or 0)
        body = json.loads(self.rfile.read(n) or b'{}'); mode = self.headers.get('X-Mode') or parse_qs(urlparse(self.path).query).get('mode', [None])[0] or body.get('mode')
        try:
            if u.path == '/api/bugreport':
                with LOCK: return self.bugreport(body)
            if u.path.startswith('/api/gm/'):
                with LOCK: return self.gm_post(u.path, body)
            with mode_ctx(mode):
                tick()
                if self.headers.get('X-Mode') == 'gm' and u.path == '/api/season/new': return self.send(dict(error='Not available in GM mode.'), 400)
                if u.path == '/api/new':
                    gid, g = new_game(body); return self.send(game_payload(gid))
                if u.path == '/api/step':
                    g = GAMES[body['id']]; since = len(g.events); mode = body.get('mode', 'possession'); k = int(body.get('n', 1))
                    if mode == 'possession':
                        for _ in range(k):
                            if g.over: break
                            g.step()
                    elif mode == 'game':
                        g.sim_all()
                    else: g.run_until(mode)
                    out = game_payload(body['id'], since); lv = bool(SEASON and SEASON.live and SEASON.live['g'] is g)
                    if lv:
                        if g.over: SEASON.finish_others()
                        else: SEASON.tick_others(SEASON.elapsed(g))
                        out['others'] = SEASON.others_update()
                    if g.over and lv: SEASON.finish_live(); SEASON.save()
                    if g.over: out['settled'] = settle(body['id']); out['bank'] = BANK['bankroll']
                    return self.send(out)
                if u.path == '/api/sub':
                    g = GAMES[body['id']]; tm = g.sides[body['side']]
                    po = tm.players[body['out']]; pi = tm.players[body['in']]
                    if not po.on or pi.on or pi.dq or pi.out: return self.send(dict(error='invalid substitution'), 400)
                    g.swap(tm, po, pi, 'user'); return self.send(game_payload(body['id'], len(g.events) - 1))
                if u.path == '/api/assign':   # defender id -> offensive player id (user matchup override)
                    g = GAMES[body['id']]; tm = g.sides[body['side']]
                    if body.get('clear'): tm.assign = {}
                    else: tm.assign[body['defender']] = body['target']
                    g._mu_key = None; return self.send(dict(ok=True, assign=tm.assign))
                if u.path == '/api/timeout':
                    g = GAMES[body['id']]; tm = g.sides[body['side']]
                    if tm.timeouts > 0 and not g.over: g.call_timeout(tm)
                    return self.send(game_payload(body['id'], len(g.events) - 1))
                if u.path == '/api/bet':
                    g = GAMES[body['id']]
                    if g.over: return self.send(dict(error='game is over'), 400)
                    pb = get_book(body['id']); pid, stat, side = body['pid'], body['stat'], body['side']
                    quote = pb.live(g, pid, stat, body.get('line'))
                    if quote is None: return self.send(dict(error='no market'), 400)
                    stake = float(body.get('stake', 10))
                    if stake <= 0 or stake > BANK['bankroll']: return self.send(dict(error='insufficient bankroll'), 400)
                    # price is re-quoted server side at the current state; the client's displayed price is only a hint
                    odds = quote['over'] if side == 'over' else quote['under']
                    tm = next(t for t in g.sides.values() if pid in t.players)
                    bet = dict(n=len(BETS[body['id']]) + 1, pid=pid, name=tm.players[pid].name, stat=stat, label=LABEL[stat], side=side, line=quote['line'], odds=odds,
                               stake=stake, status='open', q=g.q, clock=g.snapshot()['clock'], cur=quote.get('cur'))
                    BANK['bankroll'] -= stake; BETS[body['id']].append(bet)
                    return self.send(dict(bet=bet, bank=BANK['bankroll']))
                if u.path.startswith('/api/vault/'):
                    r, code = vault_api(u.path, {}, body, mode); return self.send(r, code)
                if u.path == '/api/dd/slip':
                    if not SEASON: return self.send(dict(error='Start a season first.'))
                    r = DD.place_slip(SEASON, body.get('legs'), body.get('stake')); return self.send(r, 400 if 'error' in r else 200)
                if u.path == '/api/dd/enter':
                    if not SEASON: return self.send(dict(error='Start a season first.'))
                    r = DD.enter(SEASON, body.get('picks')); return self.send(r, 400 if 'error' in r else 200)
                if u.path == '/api/dd/play':
                    if not SEASON: return self.send(dict(error='Start a season first.'))
                    r = DD.play(SEASON); return self.send(r, 400 if 'error' in r else 200)
                if u.path == '/api/season/new':
                    new_season(body); return self.send(season_state())
                if self.headers.get('X-Mode') == 'gm' and CAREER and SEASON is CAREER.S and COM.locked(CAREER) and u.path in ('/api/season/advance', '/api/season/post', '/api/season/live', '/api/season/night/start', '/api/season/truetime'):
                    return self.send(dict(error='The league is locked out. Open Tools > Commissioner to end the lockout.'), 400)
                if u.path == '/api/season/advance':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    gm_ = self.headers.get('X-Mode') == 'gm' and CAREER and SEASON is CAREER.S
                    if gm_:          # in GM Mode the AI front offices trade with each other as the weeks pass
                        left = (10**6 if body.get('days') == 'end' else int(body.get('days', 1)))
                        while left > 0 and SEASON.day < len(SEASON.sched):
                            step = min(left, 7 - SEASON.day % 7); dl_ = int(len(SEASON.sched) * .65) - 4
                            if SEASON.phase == 'regular' and SEASON.day < dl_ < SEASON.day + step: step = dl_ - SEASON.day          # stop just before the deadline so the AI deadline rush happens in time
                            SEASON.advance(step); left -= step; CAREER.week_tick()
                        if body.get('days') == 'end' and SEASON.phase == 'regular' and SEASON.day >= len(SEASON.sched): SEASON.advance(0)
                    elif body.get('days') == 'end': SEASON.advance_to_end()
                    else: SEASON.advance(int(body.get('days', 1)))
                    return self.send(season_state())
                if u.path == '/api/season/post':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    if SEASON.phase == 'regular' and SEASON.day < len(SEASON.sched): return self.send(dict(error='regular season is not finished'), 400)
                    SEASON.po_step(body.get('mode', 'day')); SEASON.save(); return self.send(season_state())
                if u.path == '/api/season/truetime':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    on = bool(body.get('on'))
                    if not on and SEASON.night: SEASON.finish_night()
                    SEASON.tt = on; SEASON.save(); return self.send(season_state())
                if u.path == '/api/season/night/start':
                    if not SEASON or SEASON.complete(): return self.send(dict(error='no games left'), 400)
                    if not SEASON.tt: return self.send(dict(error='Turn True Time on first.'), 400)
                    if SEASON.live: SEASON.finish_live()
                    if not SEASON.night and not SEASON.start_night(): return self.send(dict(error='No games to play right now.'), 400)
                    reg_night(SEASON); SEASON.save(); return self.send(season_state())
                if u.path == '/api/season/night/skip':
                    if not SEASON: return self.send(dict(error='no season'), 400)
                    SEASON.finish_night(); SEASON.save(); return self.send(season_state())
                if u.path == '/api/season/live':
                    if not SEASON or SEASON.complete(): return self.send(dict(error='no games left'), 400)
                    if SEASON.tt: return self.send(dict(error='True Time is on: games play in real time, so you can watch them live. Turn True Time off in the Season panel to take control of a game.'), 400)
                    pick = (body.get('home'), body.get('away')) if body.get('home') and body.get('away') else None
                    g = SEASON.start_live(pick)
                    if not g: return self.send(dict(error='that game is not on today\'s slate' if pick else 'no games left for your team'), 400)
                    gid = 'S%d-%s-%s' % (SEASON.gid, g.sides['H'].abbr, g.sides['A'].abbr); GAMES[gid] = g; BETS[gid] = []; SEASON.save()
                    for o in SEASON.live['others']: GAMES[o['sid']] = o['g']
                    p = game_payload(gid); p['others'] = SEASON.others_update(True); p['mine'] = SEASON.my in (g.sides['H'].abbr, g.sides['A'].abbr)
                    return self.send(p)
                if u.path == '/api/bank/reset': BANK['bankroll'] = 1000.0; return self.send(dict(bank=1000.0))
            return self.send(dict(error='unknown endpoint'), 404)
        except KeyError as e: return self.send(dict(error='missing/unknown: %s' % e), 400)
        except Exception as e: ERRLOG.append(dict(t=time.strftime('%H:%M:%S'), path=self.path[:120], tb=traceback.format_exc()[-2500:])); traceback.print_exc(); return self.send(dict(error=str(e)), 500)

    def bugreport(self, b):
        """bundle: what you were doing, the last requests, server errors, browser errors and (GM) your save, so a problem can be reproduced"""
        import platform
        info = dict(game='GM Lab', version=b.get('version'), when=time.strftime('%Y-%m-%d %H:%M:%S'), python=platform.python_version(), os=platform.platform(), description=(b.get('desc') or '')[:4000],
                    screen=b.get('screen'), mode=b.get('mode'), browser=(b.get('ua') or '')[:200], client_errors=(b.get('errors') or [])[-30:], recent_requests=list(REQLOG), server_errors=list(ERRLOG))
        if CAREER:
            S = CAREER.S; info['career'] = dict(slot=CAREER.slot, team=CAREER.my, season=CAREER.label(), phase=CAREER.phase, day=(S.day if S else None), season_phase=(S.phase if S else None), seed=CAREER.seed, commissioner=getattr(CAREER, 'comm', None) and dict(lock=CAREER.comm.get('lock'), spectate=CAREER.comm.get('spectate')), log=CAREER.log[-15:])
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('report.json', json.dumps(info, indent=1))
            z.writestr('README.txt', 'GM Lab bug report. Send this zip to whoever maintains the game. report.json has the description, recent requests and errors. The gm_slot files are your save: put them in data/saves/ and load that slot to reproduce.\n')
            if CAREER and b.get('include_save', True):
                try: CAREER.save()
                except Exception: pass
                for fp in (CAREER.path(), CAREER.spath()):
                    if os.path.exists(fp): z.write(fp, 'saves/' + os.path.basename(fp))
        d = bio.getvalue(); self.send_response(200); self.send_header('Content-Type', 'application/zip'); self.send_header('Content-Length', str(len(d)))
        self.send_header('Content-Disposition', 'attachment; filename="gmlab-bugreport-%s.zip"' % time.strftime('%Y%m%d-%H%M%S')); self.end_headers(); self.wfile.write(d)

    def download(self, obj, filename):
        b = json.dumps(obj, indent=1).encode(); self.send_response(200)
        self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.send_header('Content-Disposition', 'attachment; filename="%s"' % filename); self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(b)

    def gm_get(self, path, q):
        C = CAREER; p = path[len('/api/gm/'):]
        if p == 'saves':
            teams = []
            for ab, t in JSON_LEAGUE['teams'].items():
                ov = sorted((JSON_LEAGUE['players'][i]['ovr'] for i in t['players']), reverse=True)
                teams.append(dict(abbr=ab, name=t['name'], city=t['city'], nick=t['nick'], color=t['color'], conf=t['conf'], top=ov[0], avg8=round(sum(ov[:8]) / min(8, len(ov)), 1), stars=[JSON_LEAGUE['players'][i]['name'] for i in t['rotation'][:3]]))
            return self.send(dict(saves=GMX.Career.summaries(), active=C.slot if C else None, teams=teams, max_seasons=GMX.MAX_SEASONS))
        if not C: return self.send(dict(error='No GM career is loaded.'), 400)
        L = C.L
        if p == 'state': return self.send(C.state())
        if p == 'roster': return self.send(C.roster_view(q.get('abbr') or C.my))
        if p == 'strategy': return self.send(C.strategy())
        if p == 'teams': return self.send([dict(abbr=a, name=t['name'], color=t['color'], conf=t['conf'], div=next(d for d, ts in L['divs'].items() if a in ts), mine=a == C.my) for a, t in L['teams'].items()])
        if p == 'history': return self.send(C.history())
        if p == 'owner': return self.send(FO.owner_view(C))
        if p == 'ext':
            try: return self.send(FO.ext_info(C, q.get('pid')))
            except ValueError as ex: return self.send(dict(error=str(ex)), 400)
        if p == 'options': return self.send(dict(options=FO.pending_options(C)))
        if p == 'wrap': return self.send(C.wrap(int(q.get('idx', 0))))
        if p == 'reloc': return self.send(C.reloc_options())
        if p == 'prospects': return self.send(dict(prospects=L['prospects'], phase=C.phase, editable=True, label=C.label()))
        if p == 'fa': return self.send(dict(fa=C.fa_list(), roster=len(L['teams'][C.my]['players']), max=GMX.ROSTER_MAX, min=GMX.ROSTER_MIN, phase=C.phase, week=C.fa_week, mle_used=C.mle_used, fin=GMX.cap.status(L, C.my, C.cidx()), mine=C.roster_view(C.my)['players']))
        if p == 'payrolls':
            ix = C.cidx(); ln = GMX.cap.lines(L, ix)
            rows = [dict(abbr=a, name=t['name'], color=t['color'], mine=a == C.my, n=len(t['players']), **GMX.cap.status(L, a, ix)) for a, t in L['teams'].items()]
            rows.sort(key=lambda r: -r['payroll']); return self.send(dict(lines=ln, teams=rows))
        if p == 'trade/assets': return self.send(C.trade_assets(q.get('abbr') or C.my))
        if p == 'trade/log': return self.send(dict(trades=list(reversed(C.trades))[:60]))
        if p == 'draft':
            d = C.draft
            if not d: return self.send(dict(active=False, prospects=L['prospects'], label=C.label()))
            ps = sorted((FO.fogged(x) for x in L['prospects']), key=lambda x: -(x['ovr'] * .55 + x['pot'] * .45))
            return self.send(dict(active=True, scout_pts=C.scout_pts, done=d['done'], pos=d['pos'], clock=C.on_clock(), order=d['order'], picks=d['picks'], lottery=d['lottery'], prospects=ps, my=C.my, names={a: t['name'] for a, t in L['teams'].items()}, label=C.label()))
        if p == 'export/roster': return self.download(C.export_roster(q.get('abbr') or C.my), 'gmlab-roster-%s.json' % (q.get('abbr') or C.my))
        if p == 'export/prospects': return self.download(C.export_prospects(), 'gmlab-prospects-%s.json' % C.label())
        if p == 'export/league': return self.download(C.export_league(), 'gmlab-league-%s.json' % C.label())
        return self.send(dict(error='unknown GM endpoint'), 404)

    def gm_post(self, path, b):
        global CAREER
        p = path[len('/api/gm/'):]
        try:
            if CAREER and CAREER.owner and CAREER.owner.get('fired') and p in ('next', 'draft/pick', 'draft/sim', 'fa/advance', 'sign', 'trade/do', 'offseason'):
                return self.send(dict(error='You were fired. Accept a new job first.'), 400)
            if p == 'new':
                slot = int(b['slot'])
                if slot not in GMX.SLOTS: return self.send(dict(error='Pick save slot 1-3.'), 400)
                base = GMX.validate_league(b['league']) if b.get('league') else JSON_LEAGUE
                if b['team'] not in base['teams']: return self.send(dict(error='That team is not in the league.'), 400)
                CAREER = GMX.Career.create(slot, base, b['team'], int(b.get('seasons', 10)), int(b['seed']) if b.get('seed') else None); return self.send(CAREER.state())
            if p == 'load':
                slot = int(b['slot'])
                if not GMX.Career.exists(slot): return self.send(dict(error='That slot is empty.'), 400)
                CAREER = GMX.Career.load(slot); return self.send(CAREER.state())
            if p == 'delete':
                slot = int(b['slot']); c = CAREER if (CAREER and CAREER.slot == slot) else (GMX.Career.load(slot) if GMX.Career.exists(slot) else None)
                if c: c.delete()
                if CAREER and CAREER.slot == slot: CAREER = None
                return self.send(dict(ok=True))
            if p == 'quit':
                if CAREER: CAREER.save()
                CAREER = None; return self.send(dict(ok=True))
            C = CAREER
            if not C: return self.send(dict(error='No GM career is loaded.'), 400)
            if p == 'offseason': r = C.begin_offseason(); return self.send(dict(ok=True, **{k: v for k, v in r.items()}, state=C.state()))
            if p == 'draft/pick':
                if C.on_clock() != C.my: return self.send(dict(error='You are not on the clock.'), 400)
                r = C.make_pick(b['pid']); C.save(); return self.send(dict(ok=True, pick=r, state=C.state()))
            if p == 'draft/sim': r = C.sim_draft(b.get('to', 'mine')); C.save(); return self.send(dict(ok=True, made=len(r), state=C.state()))
            if p == 'next': return self.send(C.start_next_season())
            if p == '_test' and os.environ.get('GMLAB_TEST'):          # test-only hook (needs GMLAB_TEST=1): set moods / owner state
                for pid, m in (b.get('mood') or {}).items(): C.L['players'][pid]['mood'] = m
                if b.get('owner'): C.owner.update(b['owner']); C.owner['goals'].update(b.get('goals') or {})
                if b.get('tick'): C.week_tick()
                C.save(); return self.send(C.state())
            if p == 'owner/newjob': r = FO.take_job(C, b['team']); C.save(); return self.send(r)
            if p == 'block/set': r = FO.block_set(C, b['pid'], bool(b.get('on'))); C.save(); return self.send(dict(ok=True, block=bool(r.get('block')), state=C.state()))
            if p == 'ext/do': r = FO.ext_do(C, b['pid'], b['sal'], b.get('yrs', 3), b.get('opt', 'none')); C.save(); return self.send(dict(r, state=C.state()))
            if p == 'option/decide': r = FO.option_decide(C, b['pid'], bool(b.get('keep'))); C.save(); return self.send(dict(r, ok=True, state=C.state()))
            if p == 'scout': r = FO.scout_do(C, b['pid']); C.save(); return self.send(dict(ok=True, prospect=r, scout_pts=C.scout_pts))
            if p.startswith('comm/'):
                c = p[5:]; COM.ensure(C)
                if c == 'state': return self.send(COM.public(C))
                if c == 'team': return self.send(COM.team_view(C, b['abbr'])) if b.get('abbr') in C.L['teams'] else self.send(dict(error='Unknown team.'), 400)
                if c == 'lock/start': COM.lock_start(C, (b.get('reason') or '')[:120] or 'Owners and players have failed to agree on a new CBA.')
                elif c == 'lock/advance': COM.lock_advance(C, b.get('days', 7))
                elif c == 'lock/end': msg = COM.lock_end(C, b.get('mode'))
                elif c == 'suspend': COM.suspend(C, b['pid'], b.get('games', 1), (b.get('why') or 'Conduct detrimental to the league')[:60])
                elif c == 'unsuspend': COM.unsuspend(C, b['pid'])
                elif c == 'block': COM.team_block(C, b['pid'], bool(b.get('on')))
                elif c == 'team/set':
                    if b.get('abbr') not in C.L['teams']: return self.send(dict(error='Unknown team.'), 400)
                    COM.team_set(C, b['abbr'], b)
                elif c == 'injure': COM.injure(C, b['pid'], b.get('games', 0), b.get('injury'), b.get('severity'))
                elif c == 'toggle': COM.toggle(C, b['key'], b.get('on'))
                elif c == 'trade':
                    ab1, ab2 = b.get('a'), b.get('b'); give, get = list(b.get('give') or []), list(b.get('get') or [])
                    r = COM.force_trade(C, ab1, ab2, give, get)
                elif c == 'announce': COM.note(C, str(b.get('text') or '')[:140]); C.save()
                else: return self.send(dict(error='unknown commissioner endpoint'), 404)
                return self.send(dict(COM.public(C), ok=True, state=C.state()))
            if COM.locked(C) and p in ('next', 'sign', 'waive', 'trade/do', 'offseason', 'block/set', 'ext/do'):
                return self.send(dict(error='The league is locked out. Open Tools > Commissioner to end the lockout first.'), 400)
            if p in ('sign', 'waive', 'trade/do'): C.roster_move_ok()
            if p == 'fa/advance': r = C.advance_fa(); C.save(); return self.send(dict(ok=True, result=r, state=C.state()))
            if p.startswith('trade/'):
                ab = b.get('abbr'); give = list(b.get('give') or []); get = list(b.get('get') or [])
                if p != 'trade/offers' and ab not in C.L['teams']: return self.send(dict(error='Pick a trade partner.'), 400)
                if ab == C.my: return self.send(dict(error='You cannot trade with yourself.'), 400)
                if p == 'trade/eval': return self.send(C.trade_eval(ab, give, get))
                if p == 'trade/balance': return self.send(C.trade_balance(ab, give, get))
                if p == 'trade/offers': return self.send(dict(offers=C.trade_offers(give)))
                if p == 'trade/do': r = C.trade_do(ab, give, get); C.save(); return self.send(dict(ok=True, trade=r, state=C.state()))
            if p == 'waive' and b.get('pid') not in C.L['teams'][C.my]['players']: return self.send(dict(error='That player is not on your roster.'), 400)
            if p == 'sign': r = C.sign(b['pid'], C.my, b.get('yrs')); C.save(); return self.send(dict(ok=True, name=r['name']))
            if p == 'waive': r = C.cut(b['pid']); C.save(); return self.send(dict(ok=True, name=r['name']))
            if p == 'player/edit': r = C.edit_player(b['id'], b); C.save(); return self.send(dict(ok=True, player=dict(id=r['id'], name=r['name'], ovr=r['ovr'], pot=r.get('pot'))))
            if p == 'team/edit': C.edit_team(b['abbr'], b); C.save(); return self.send(dict(ok=True, state=C.state()))
            if p == 'usage': C.set_usage(b.get('mode'), b.get('opts')); C.save(); return self.send(dict(ok=True, strategy=C.strategy()))
            if p == 'timeline': C.set_timeline(b.get('on'), b.get('grid'), bool(b.get('regenerate'))); C.save(); return self.send(dict(ok=True, strategy=C.strategy()))
            if p == 'lineup': C.set_lineup(b.get('starters'), b.get('tmin'), b.get('auto')); C.save(); return self.send(dict(ok=True))
            if p == 'prospect/add': r = C.add_prospect(); C.save(); return self.send(dict(ok=True, id=r['id']))
            if p == 'prospect/delete': C.delete_prospect(b['id']); C.save(); return self.send(dict(ok=True))
            if p == 'prospect/regen': C.regen_class(); C.save(); return self.send(dict(ok=True))
            if p == 'import/roster': n = C.import_roster(b['abbr'], b['data'], b.get('mode', 'replace')); C.save(); return self.send(dict(ok=True, count=n))
            if p == 'import/prospects': n = C.import_prospects(b['data']); C.save(); return self.send(dict(ok=True, count=n))
            if p == 'relocate':
                r = C.relocate(b.get('city'), b.get('nick'), b.get('abbr'), b.get('color'), b.get('division'), b.get('lat'), b.get('lon')); C.save(); return self.send(dict(ok=True, **r, state=C.state()))
            return self.send(dict(error='unknown GM endpoint'), 404)
        except ValueError as e: return self.send(dict(error=str(e)), 400)
    def static(self, path):
        if path in ('', '/'): path = '/index.html'
        if path in ('/hw', '/hw/', '/ref', '/ref/'): path = '/hw.html'
        fp = os.path.normpath(os.path.join(STATIC, path.lstrip('/')))
        if not fp.startswith(STATIC) or not os.path.isfile(fp): return self.send(dict(error='not found'), 404)
        b = open(fp, 'rb').read(); ct = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css'}.get(os.path.splitext(fp)[1], 'application/octet-stream')
        self.send_response(200); self.send_header('Content-Type', ct + '; charset=utf-8'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    threading.Thread(target=_ticker, daemon=True).start()
    print('GM Lab (Public Beta) running on http://localhost:%d  -  open that address in your browser' % port); ThreadingHTTPServer(('0.0.0.0', port), H).serve_forever()
