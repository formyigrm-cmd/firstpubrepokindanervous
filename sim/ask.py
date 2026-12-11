"""Ask: plain-English stat questions about the running league ("who leads the league in assists", "Jaden Powell 30 point games",
"Knicks vs Lakers", "most points in a game", "Powell vs Parker"). A small rule-based parser over the per-game logs; no outside data.
answer(ctx, q) -> dict(kind, headline, sub, cols, rows, chips). A table cell is a string or [text, '#player-<id>' / '#team-<id>']."""
import re, unicodedata
from . import hw as HW

STATS = [  # (key, label, short, words)
    ('pts', 'points', 'PTS', r'points?|pts|scor(?:ing|ers?|e[ds]?)|buckets'),
    ('reb', 'rebounds', 'REB', r'rebounds?|rebs?|boards?|rebounders?|rebounding'),
    ('ast', 'assists', 'AST', r'assists?|asts?|dimes?|playmak\w+|passers?'),
    ('stl', 'steals', 'STL', r'steals?|stls?|thieves'),
    ('blk', 'blocks', 'BLK', r'blocks?|blks?|rejections?|swats?'),
    ('tov', 'turnovers', 'TOV', r'turnovers?|tovs?|giveaways?'),
    ('tpm', 'three-pointers made', '3PM', r'three-?pointers?|3-?pointers?|3s|threes|3pm|3-?pt\s*made|triples'),
    ('fgm', 'field goals made', 'FGM', r'field goals? made|fgm|made field goals?'),
    ('ftm', 'free throws made', 'FTM', r'free throws? made|ftm'),
    ('min', 'minutes', 'MIN', r'minutes|mins?|mpg'),
    ('pm', 'plus-minus', '+/-', r'plus.?minus|\+/-'),
]
PCT = [('fg%', 'field goal percentage', 'FG%', r'fg%|field goal (?:percentage|pct|%)|shooting percentage|fg pct'),
       ('3p%', 'three-point percentage', '3P%', r'3p%|3pt%|three(?:-?point)? (?:percentage|pct|%)|3-?point (?:percentage|pct|%)|3 point (?:percentage|pct)'),
       ('ft%', 'free throw percentage', 'FT%', r'ft%|free throw (?:percentage|pct|%)'),
       ('ts%', 'true shooting percentage', 'TS%', r'ts%|true shooting'),
       ('efg%', 'effective field goal percentage', 'eFG%', r'efg%|effective field goal')]
SPECIAL = [('dd', 'double-doubles', r'double.?doubles?'), ('td', 'triple-doubles', r'triple.?doubles?')]
IDX = dict(day=0, opp=1, home=2, won=3, min=4, pts=5, reb=6, ast=7, stl=8, blk=9, tov=10, pf=11, fgm=12, fga=13, tpm=14, tpa=15, ftm=16, fta=17, pm=18, po=19, tm=20, orb=21, gs=22)
SUFFIX = {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}
SUGGEST = ['Who leads the league in points per game?', 'Most assists in a game', 'Who has the most 30 point games?', 'Best 3-point percentage',
           'Which team has the best record?', 'Best defense in the league', 'Last 5 games for the top scorer', 'Most triple-doubles']


def norm(s): return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9%+/ -]', ' ', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())).strip()


def f1(x, n=1): return ('%.' + str(n) + 'f') % x


class Ctx:
    def __init__(s, ctx):
        s.S, s.L = ctx['S'], ctx['L']; s.P, s.T = HW.ids(s.L); s.pl = s.L['players']; s.tm = s.L['teams']
        s.rows = []                                   # (pid, row)
        for pid, rs in s.S.glog.items():
            if pid not in s.pl: continue
            for r in rs:
                if r[4] > 0: s.rows.append((pid, r))
        gp = [s.S.rec[a]['w'] + s.S.rec[a]['l'] for a in s.tm]; s.tg = max(gp) if gp else 0

    def pname(s, pid): return s.pl[pid]['name']
    def plink(s, pid): return [s.pl[pid]['name'], '#player-%d' % s.P[pid]]
    def tlink(s, ab): return [s.tm[ab]['name'], '#team-%d' % s.T[ab]]


# ------------------------------------------------------------------------------------------------ entity matching
def players_in(C, q):
    """players named in q (full name, else a unique last name; ambiguous last names take the man with the most minutes). -> [(pos, pid, note)]"""
    found = []; spans = []; nq = ' ' + q + ' '
    full = {}; last = {}
    for pid, p in C.pl.items():
        n = norm(p['name']); toks = [t for t in n.split() if t not in SUFFIX]
        full[n] = pid
        if len(toks) >= 2: full[' '.join(toks)] = pid
        last.setdefault(toks[-1], []).append(pid)
        if len(toks[-1]) >= 3 and len(toks) >= 2: pass
    for n in sorted(full, key=len, reverse=True):
        i = nq.find(' ' + n + ' ')
        if i >= 0 and not any(a <= i < b for a, b in spans):
            found.append((i, full[n], '')); spans.append((i, i + len(n) + 2))
    for ln, pids in last.items():
        if len(ln) < 3: continue
        for m in re.finditer(r'(?<=\s)' + re.escape(ln) + r'(?=\s)', nq):
            i = m.start()
            if any(a <= i < b for a, b in spans): continue
            mins = lambda pid: sum(r[4] for _, r in C.rows if _ == pid) if len(pids) > 1 else 0
            pid = max(pids, key=mins); note = '' if len(pids) == 1 else ' (assuming %s)' % C.pname(pid)
            found.append((i, pid, note)); spans.append((i, i + len(ln) + 2))
    return sorted(found), spans


def teams_in(C, q, spans):
    found = []; nq = ' ' + q + ' '
    for ab, t in C.tm.items():
        keys = {norm(t.get('nick') or ''), norm(t.get('name') or '')}
        if len(norm(t.get('city') or '')) > 3 and norm(t.get('city') or '') not in ('los angeles', 'new york', 'golden state', 'new orleans', 'san antonio'): keys.add(norm(t['city']))
        keys.add(ab.lower())
        for k in keys:
            if len(k) < 3: continue
            for m in re.finditer(r'(?<=\s)' + re.escape(k) + r'(?=\s)', nq):
                if not any(a <= m.start() < b for a, b in spans): found.append((m.start(), ab))
    seen = set(); out = []
    for i, ab in sorted(found):
        if ab not in seen: seen.add(ab); out.append((i, ab))
    return out


# ------------------------------------------------------------------------------------------------ aggregates
def agg(rows):
    t = dict(gp=0, min=0, pts=0, reb=0, ast=0, stl=0, blk=0, tov=0, pf=0, fgm=0, fga=0, tpm=0, tpa=0, ftm=0, fta=0, pm=0, dd=0, td=0, orb=0)
    for r in rows:
        t['gp'] += 1
        for k in ('min', 'pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'pf', 'fgm', 'fga', 'tpm', 'tpa', 'ftm', 'fta', 'pm', 'orb'): t[k] += r[IDX[k]]
        c = sum(1 for k in ('pts', 'reb', 'ast', 'stl', 'blk') if r[IDX[k]] >= 10); t['dd'] += c >= 2; t['td'] += c >= 3
    return t


def pct(t, key):
    if key == 'fg%': return 100.0 * t['fgm'] / t['fga'] if t['fga'] else None
    if key == '3p%': return 100.0 * t['tpm'] / t['tpa'] if t['tpa'] else None
    if key == 'ft%': return 100.0 * t['ftm'] / t['fta'] if t['fta'] else None
    if key == 'ts%': return 100.0 * t['pts'] / (2 * (t['fga'] + .44 * t['fta'])) if (t['fga'] + t['fta']) else None
    if key == 'efg%': return 100.0 * (t['fgm'] + .5 * t['tpm']) / t['fga'] if t['fga'] else None


def val(t, key, mode):
    """mode: 'avg' | 'tot'"""
    if key in ('fg%', '3p%', 'ft%', 'ts%', 'efg%'): return pct(t, key)
    if key in ('dd', 'td'): return t[key]
    if mode == 'tot': return t[key]
    return t[key] / t['gp'] if t['gp'] else None


def fmt(v, key, mode='avg'):
    if v is None: return '-'
    if key.endswith('%'): return f1(v, 1) + '%'
    if key in ('dd', 'td') or mode == 'tot': return str(int(round(v)))
    return f1(v, 1)


def ordinal(n): return '%d%s' % (n, 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th'))


# ------------------------------------------------------------------------------------------------ parsing
def find_stat(q):
    for key, label, short, rx in PCT:
        if re.search(r'(?<![a-z])(?:' + rx + r')', q): return key, label, short
    for key, label, rx in SPECIAL:
        if re.search(rx, q): return key, label, key.upper()
    best = None
    for key, label, short, rx in STATS:
        m = re.search(r'(?<![a-z0-9])(?:' + rx + r')(?![a-z])', q)
        if m and (best is None or m.start() < best[0]): best = (m.start(), key, label, short)
    return best[1:] if best else (None, None, None)


def thresholds(q):
    """'30+ points', '40 point games', 'at least 10 assists', 'over 25 points' -> [(key, n)]"""
    out = []
    for key, label, short, rx in STATS:
        for m in re.finditer(r'(?:at least |over |more than |\d+ or more )?(\d{1,3})\s*(?:\+|or more|plus)?\s*[- ]?(?:' + rx + r')(?![a-z])', q):
            n = int(m.group(1))
            if key == 'tpm' and n > 15: continue
            if re.search(r'last\s+$', q[:m.start()]) or re.search(r'^\s*games?', q[m.end():]) and key == 'pts' and False: continue
            out.append((key, n))
    return out


def run(C, q0):
    q = norm(q0)
    if not q: return dict(kind='empty', headline='Ask about your league', sub='Try one of these.', cols=[], rows=[], chips=SUGGEST)
    S = C.S; ntm = C.tg
    q = re.sub(r"\b(my team|our team|we|us)\b", lambda m: ' ' + norm(C.tm[S.my]['nick'] or S.my) + ' ', q)
    po = bool(re.search(r'playoff|postseason|finals', q)); home = 1 if re.search(r'\bat home\b|\bhome games?\b', q) else (0 if re.search(r'\bon the road\b|\baway games?\b|\bat road\b', q) else None)
    mlast = re.search(r'last (\d+)(?: games?)?', q); last_n = int(mlast.group(1)) if mlast else (5 if re.search(r'recent|last few|lately|past few', q) else None)
    pls, spans = players_in(C, q); tms = teams_in(C, q, spans)
    stat, label, short = find_stat(q)
    th = thresholds(q) if (pls or re.search(r'\bgames?\b|how many|most|who', q)) else []
    mode = 'tot' if re.search(r'\btotal\b|\bmost\b|how many|number of|combined', q) and not re.search(r'\baverag|per game|ppg|apg|rpg|\bavg\b', q) else 'avg'
    if re.search(r'\bleads?\b|\bleaders?\b|\bhighest average|\bbest average', q) and not re.search(r'\btotal\b', q): mode = 'avg' if not re.search(r'most|how many', q) else mode
    if th: mode = 'tot'
    note = ''.join(n for _, _, n in pls); C.note = note
    vs = None
    mv = re.search(r'\b(?:vs\.?|versus|against|v)\b\s*(?:the\s+)?', q)
    if tms and mv:
        for i, ab in tms:
            if i >= mv.start(): vs = ab; break
    team_sub = [ab for _, ab in tms if ab != vs]

    def base_rows(pid=None, team=None):
        out = []
        for p, r in C.rows:
            if bool(r[19]) != po: continue
            if pid and p != pid: continue
            if team and r[20] != team: continue
            if vs and r[1] != vs: continue
            if home is not None and r[2] != home: continue
            out.append((p, r))
        if last_n and pid:
            out = out[-last_n:]
        return out

    tag = ' in the playoffs' if po else ''
    tag += (' against the %s' % (C.tm[vs]['nick'] or vs)) if vs else ''
    tag += ' at home' if home == 1 else (' on the road' if home == 0 else '')
    tag += (' over the last %d games' % last_n) if last_n else ''
    tag_t = tag or (' this season' if not po else '')
    gl_cols = ['Date', 'Opp', 'Result', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', 'FG', '3P', 'FT']

    def gl_row(p, r, who=True):
        a = ('' if r[2] else '@') + r[1]; res = ('W' if r[3] else 'L')
        cells = [HW.date_of(r[0]), a, res, str(round(r[4])), str(r[5]), str(r[6]), str(r[7]), str(r[8]), str(r[9]), str(r[10]), '%d/%d' % (r[12], r[13]), '%d/%d' % (r[14], r[15]), '%d/%d' % (r[16], r[17])]
        return ([C.plink(p), r[20]] + cells) if who else cells

    # ---------------- two teams head to head
    if len(tms) >= 2 and not pls and re.search(r'\bvs\b|versus|against|head to head|\bv\b|\bor\b|compare', q):
        a, b = tms[0][1], tms[1][1]; lg = [g for g in (S.po_log if po else S.log) if {g[1], g[2]} == {a, b}]
        wa = sum(1 for d, h, aw, hs, as_, ot in lg if (hs > as_) == (h == a)); rows = []
        for d, h, aw, hs, as_, ot in lg: rows.append([HW.date_of(d), '%s %d, %s %d' % (aw, as_, h, hs) + (' (OT)' if ot else ''), (C.tm[h]['nick'] if hs > as_ else C.tm[aw]['nick']) + ' win'])
        hl = ('%s lead the season series %d-%d against the %s.' % (C.tm[a]['nick'], wa, len(lg) - wa, C.tm[b]['nick']) if wa > len(lg) - wa else
              ('%s lead the season series %d-%d against the %s.' % (C.tm[b]['nick'], len(lg) - wa, wa, C.tm[a]['nick']) if wa < len(lg) - wa else 'The %s and %s are %d-%d this season.' % (C.tm[a]['nick'], C.tm[b]['nick'], wa, wa))) if lg else 'The %s and %s have not played each other yet.' % (C.tm[a]['nick'], C.tm[b]['nick'])
        return dict(kind='h2h', headline=hl, sub='Head to head%s' % (', playoffs' if po else ''), cols=['Date', 'Score', 'Result'], rows=rows, chips=[])

    # ---------------- two players: compare
    if len(pls) >= 2 and re.search(r'\bvs\b|versus|compare|\bor\b|\bv\b|better|\band\b', q):
        a, b = pls[0][1], pls[1][1]; cats = [('pts', 'PTS'), ('reb', 'REB'), ('ast', 'AST'), ('stl', 'STL'), ('blk', 'BLK'), ('tov', 'TOV'), ('fg%', 'FG%'), ('3p%', '3P%'), ('ft%', 'FT%'), ('ts%', 'TS%')]
        ta, tb = agg([r for _, r in base_rows(a)]), agg([r for _, r in base_rows(b)])
        if not ta['gp'] or not tb['gp']: return dict(kind='none', headline='One of those players has no games yet.', sub='', cols=[], rows=[], chips=SUGGEST)
        rows = [['Games', str(ta['gp']), str(tb['gp'])], ['MIN', f1(ta['min'] / ta['gp']), f1(tb['min'] / tb['gp'])]]; wa = wb = 0
        for k, s in cats:
            va, vb = val(ta, k, 'avg'), val(tb, k, 'avg')
            rows.append([s, fmt(va, k), fmt(vb, k)])
            if va is not None and vb is not None and round(va, 1) != round(vb, 1):
                better = (va > vb) if k != 'tov' else (va < vb); wa += better; wb += not better
        na, nb = C.pname(a), C.pname(b)
        hl = '%s leads in %d of 10 categories, %s in %d.' % (na, wa, nb, wb) if wa > wb else ('%s leads in %d of 10 categories, %s in %d.' % (nb, wb, na, wa) if wb > wa else '%s and %s split the categories %d-%d.' % (na, nb, wa, wb))
        return dict(kind='compare', headline=hl, sub='Per game%s%s' % (tag_t, note), cols=['', [na, '#player-%d' % C.P[a]], [nb, '#player-%d' % C.P[b]]], rows=rows, chips=[])

    # ---------------- team stat questions
    team_words = re.search(r'\brecord\b|standings?|\bwins?\b|\bbest team|\bworst team|offense|defense|defence|scores? the most|points allowed|net rating|margin|which team|what team|\bteams\b|winning streak', q)
    if (team_words and not pls) and not (stat and re.search(r'who|player', q)):
        T = {}
        for d, h, a, hs, as_, ot in (S.po_log if po else S.log):
            for t, pf, pa, w in ((h, hs, as_, hs > as_), (a, as_, hs, as_ > hs)):
                e = T.setdefault(t, dict(g=0, w=0, pf=0, pa=0)); e['g'] += 1; e['w'] += w; e['pf'] += pf; e['pa'] += pa
        for t in C.tm: T.setdefault(t, dict(g=0, w=0, pf=0, pa=0))
        def row(t):
            e = T[t]; g = max(e['g'], 1); return [C.tlink(t), str(e['w']), str(e['g'] - e['w']), f1(e['w'] / g, 3) if e['g'] else '-', f1(e['pf'] / g), f1(e['pa'] / g), ('%+.1f' % ((e['pf'] - e['pa']) / g)) if e['g'] else '-']
        cols = ['Team', 'W', 'L', 'Pct', 'PPG', 'Opp PPG', 'MOV']
        if len(tms) == 1 and not re.search(r'\bbest\b|\bworst\b|which team|what team|\bteams\b|standings', q):
            t = tms[0][1]; e = T[t]; g = max(e['g'], 1)
            order = sorted([x for x in T if T[x]['g']], key=lambda x: (-T[x]['w'] / max(T[x]['g'], 1), -(T[x]['pf'] - T[x]['pa'])))
            rk = order.index(t) + 1 if t in order else None
            hl = 'The %s are %d-%d%s%s.' % (C.tm[t]['nick'], e['w'], e['g'] - e['w'], ('%s, ranked %s in the league' % ('', ordinal(rk))) if rk else '', ' in the playoffs' if po else '')
            hl += ' They score %s and allow %s per game.' % (f1(e['pf'] / g), f1(e['pa'] / g)) if e['g'] else ''
            return dict(kind='team', headline=hl, sub='Team record%s' % tag, cols=cols, rows=[row(t)], chips=['%s leaders in points' % C.tm[t]['nick'], '%s last 5 games' % C.tm[t]['nick']])
        key = 'w'; lab = 'best record'
        if re.search(r'offense|scores? the most|most points', q): key, lab = 'pf', 'best offense'
        elif re.search(r'defense|defence|points allowed|fewest', q): key, lab = 'pa', 'best defense'
        elif re.search(r'margin|net rating', q): key, lab = 'mov', 'best scoring margin'
        elif re.search(r'worst', q): key, lab = 'worst', 'worst record'
        def sk(x):
            e = T[x]; g = max(e['g'], 1)
            return {'w': (-e['w'] / g, -(e['pf'] - e['pa'])), 'pf': (-e['pf'] / g,), 'pa': (e['pa'] / g,), 'mov': (-(e['pf'] - e['pa']) / g,), 'worst': (e['w'] / g, e['pf'] - e['pa'])}[key]
        order = sorted([x for x in T if T[x]['g']], key=sk)
        conf = 'East' if re.search(r'\beast', q) else ('West' if re.search(r'\bwest', q) else None)
        if conf: order = [x for x in order if C.tm[x].get('conf') == conf]
        if not order: return dict(kind='none', headline='No games have been played yet.', sub='', cols=[], rows=[], chips=SUGGEST)
        t = order[0]; e = T[t]; g = max(e['g'], 1)
        hl = {'w': 'The %s have the %s%s: %d-%d.', 'worst': 'The %s have the %s%s: %d-%d.'}.get(key, 'The %s have the %s%s: %s.') % ((C.tm[t]['nick'], lab, ' in the ' + conf if conf else '', e['w'], e['g'] - e['w']) if key in ('w', 'worst') else (C.tm[t]['nick'], lab, ' in the ' + conf if conf else '', {'pf': '%s PPG' % f1(e['pf'] / g), 'pa': '%s PPG allowed' % f1(e['pa'] / g), 'mov': '%+.1f per game' % ((e['pf'] - e['pa']) / g)}[key]))
        return dict(kind='teams', headline=hl, sub='All teams, sorted by %s%s' % (lab, tag), cols=cols, rows=[row(x) for x in order[:30]], chips=[])

    # ---------------- single player
    if pls and not (len(pls) >= 2):
        pid = pls[0][1]; p = C.pl[pid]; rows = base_rows(pid); nm = p['name']; t = agg([r for _, r in rows])
        if not t['gp']: return dict(kind='none', headline='%s has no games%s yet.' % (nm, tag), sub='', cols=[], rows=[], chips=SUGGEST)
        want_best = re.search(r'best game|career high|season high|highest|most .* in a game|biggest game', q)
        if th and not want_best or (re.search(r'how many games', q) and th):
            hit = [(pp, r) for pp, r in rows if all(r[IDX[k]] >= n for k, n in th)]; desc = ' and '.join('%d+ %s' % (n, dict((k, l) for k, l, _, _ in STATS)[k]) for k, n in th)
            hl = '%s has %d game%s with %s%s.' % (nm, len(hit), '' if len(hit) == 1 else 's', desc, tag_t)
            return dict(kind='count', headline=hl, sub='Out of %d games played' % t['gp'], cols=gl_cols, rows=[gl_row(pp, r, False) for pp, r in hit[::-1]][:25], chips=['%s game log' % nm, '%s best game' % nm])
        if want_best:
            k = stat or (th[0][0] if th else 'pts'); top = sorted(rows, key=lambda x: -x[1][IDX[k]])[:10]
            if not top: return dict(kind='none', headline='No games found.', sub='', cols=[], rows=[], chips=SUGGEST)
            r = top[0][1]
            return dict(kind='best', headline='%s\'s most %s in a game%s: %d, %s %s.' % (nm, dict((a, b) for a, b, _, _ in STATS)[k], tag, r[IDX[k]], ('against' if r[2] else 'at'), r[1]), sub='Top games', cols=gl_cols, rows=[gl_row(pp, rr, False) for pp, rr in top], chips=[])
        if re.search(r'game log|last \d+|recent|lately|games\b', q) and not stat:
            ln = last_n or 10; sel = rows[-ln:][::-1]
            return dict(kind='log', headline='%s over his last %d game%s%s: %s pts, %s reb, %s ast.' % (nm, len(sel), '' if len(sel) == 1 else 's', tag.replace(' over the last %d games' % (last_n or 0), ''),
                        f1(sum(r[5] for _, r in sel) / len(sel)), f1(sum(r[6] for _, r in sel) / len(sel)), f1(sum(r[7] for _, r in sel) / len(sel))), sub='Game log%s' % tag, cols=gl_cols, rows=[gl_row(pp, r, False) for pp, r in sel], chips=[])
        # season line (with rank if a stat was asked)
        pg = lambda k: f1(t[k] / t['gp'])
        line = [str(t['gp']), pg('min'), pg('pts'), pg('reb'), pg('ast'), pg('stl'), pg('blk'), pg('tov'), fmt(pct(t, 'fg%'), 'fg%'), fmt(pct(t, '3p%'), '3p%'), fmt(pct(t, 'ft%'), 'ft%'), fmt(pct(t, 'ts%'), 'ts%')]
        cols = ['GP', 'MPG', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', 'FG%', '3P%', 'FT%', 'TS%']
        if stat:
            v = val(t, stat, mode); allv = {}
            if not tag and not last_n:
                grp = {}
                for pp, r in C.rows:
                    if bool(r[19]) == po: grp.setdefault(pp, []).append(r)
                for pp, rs in grp.items():
                    tt = agg(rs)
                    if tt['gp'] >= max(2, ntm * .4) or pp == pid: allv[pp] = val(tt, stat, mode)
                rk = sorted((x for x in allv if allv[x] is not None), key=lambda x: -allv[x]).index(pid) + 1 if allv.get(pid) is not None else None
            else: rk = None
            unit = {'avg': ' per game', 'tot': ' total'}[mode] if not stat.endswith('%') and stat not in ('dd', 'td') else ''
            if stat == 'min': unit = ' per game' if mode == 'avg' else ' total'
            verb = 'averages' if mode == 'avg' and unit and stat not in ('dd', 'td') else 'has'
            hl = '%s %s %s %s%s%s%s.' % (nm, verb, fmt(v, stat, mode), label, unit if verb == 'has' else ' per game', tag_t if tag_t else '', (' (%s in the league)' % ordinal(rk)) if rk else '')
            hl = hl.replace(' per game per game', ' per game')
            return dict(kind='player', headline=hl, sub=('%s · %s · %d games' % (C.tm[p['team']]['name'], p['pos'], t['gp'])), cols=cols, rows=[line], chips=['%s game log' % nm, '%s best game' % nm, '%s vs ...' % nm])
        hl = '%s averages %s points, %s rebounds and %s assists%s.' % (nm, pg('pts'), pg('reb'), pg('ast'), tag_t)
        return dict(kind='player', headline=hl, sub='%s · %s · %d games' % (C.tm[p['team']]['name'], p['pos'], t['gp']), cols=cols, rows=[line], chips=['%s game log' % nm, '%s best game' % nm, '%s 20+ point games' % nm])

    # ---------------- league / team leaderboards (players) and best single games
    team = team_sub[0] if team_sub else None
    single = re.search(r'in a (?:single )?game|single.game|best game|highest scoring game|game.high|biggest game|top games|best performance|best individual', q)
    if (stat or th) and (single or (th and not re.search(r'who|how many players|most', q))) and not re.search(r'\baverage|per game', q):
        k = stat or th[0][0]; rows = [(pp, r) for pp, r in base_rows(None, team)]
        if th: rows = [(pp, r) for pp, r in rows if all(r[IDX[kk]] >= n for kk, n in th)]
        top = sorted(rows, key=lambda x: (-x[1][IDX[k]], x[1][0]))[:10]
        if not top: return dict(kind='none', headline='No games match that.', sub='', cols=[], rows=[], chips=SUGGEST)
        pp, r = top[0]; labk = dict((a, b) for a, b, _, _ in STATS)[k]
        hl = '%s has the most %s in a game%s%s: %d, %s %s.' % (C.pname(pp), labk, (' for the ' + C.tm[team]['nick']) if team else '', tag, r[IDX[k]], 'vs' if r[2] else 'at', r[1])
        return dict(kind='games', headline=hl, sub='Top single games%s' % tag, cols=['Player', 'Team'] + gl_cols, rows=[gl_row(a, b) for a, b in top], chips=[])
    if stat or th:
        k = stat or th[0][0]; grp = {}
        for pp, r in base_rows(None, team):
            grp.setdefault(pp, []).append(r)
        if th: grp = {pp: [r for r in rs if all(r[IDX[kk]] >= n for kk, n in th)] for pp, rs in grp.items()}
        res = []; pctk = k.endswith('%')
        for pp, rs in grp.items():
            if not rs: continue
            t = agg(rs)
            if th: res.append((pp, t, float(t['gp']))); continue
            gp_all = len([1 for _, r2 in C.rows if _ == pp and bool(r2[19]) == po])
            if mode == 'avg' and not pctk and gp_all < max(2, ntm * (.4 if not po else .3)): continue
            if pctk:
                att = {'fg%': t['fga'] / max(ntm, 1) if not po else t['fga'] / 3., '3p%': t['tpa'] / max(ntm, 1), 'ft%': t['fta'] / max(ntm, 1), 'ts%': t['fga'] / max(ntm, 1), 'efg%': t['fga'] / max(ntm, 1)}[k]
                need = {'fg%': 4.0, '3p%': 1.5, 'ft%': 1.5, 'ts%': 4.0, 'efg%': 4.0}[k]
                if att < need * (.4 if po else 1): continue
            v = val(t, k, mode)
            if v is not None: res.append((pp, t, v))
        low = bool(re.search(r'\bfewest|\blowest|\bleast|\bworst', q)) and k != 'tov';
        if k == 'tov' and re.search(r'fewest|lowest|least|best', q): low = True
        res.sort(key=lambda x: x[2] if low else -x[2]); res = res[:10]
        if not res: return dict(kind='none', headline='Nobody matches that yet.', sub='', cols=[], rows=[], chips=SUGGEST)
        pp, t, v = res[0]
        if th:
            desc = ' and '.join('%d+ %s' % (n, dict((a, b) for a, b, _, _ in STATS)[kk]) for kk, n in th)
            hl = '%s has the most games with %s%s%s: %d.' % (C.pname(pp), desc, (' for the ' + C.tm[team]['nick']) if team else '', tag_t, v)
            return dict(kind='leaders', headline=hl, sub='Games meeting the mark', cols=['#', 'Player', 'Team', 'Games'], rows=[[str(i + 1), C.plink(a), C.pl[a]['team'], str(int(c))] for i, (a, tt, c) in enumerate(res)], chips=[])
        unit = '' if pctk or k in ('dd', 'td') else (' per game' if mode == 'avg' else '')
        verb = ('leads the league in' if not team else 'leads the %s in' % C.tm[team]['nick']) if not low else 'has the lowest'
        if mode == 'tot' or k in ('dd', 'td') or low: hl = '%s %s %s %s%s%s: %s.' % (C.pname(pp), 'has the most' if not low else 'has the fewest', label + (' per game' if mode == 'avg' and not pctk and k not in ('dd', 'td') else ''), '' if not team else 'for the %s' % C.tm[team]['nick'], tag_t, '', fmt(v, k, mode))
        else: hl = '%s %s %s%s%s%s with %s.' % (C.pname(pp), verb, label, unit if not pctk else '', (' %s' % tag_t) if tag_t else '', '', fmt(v, k, mode))
        hl = re.sub(r'\s+', ' ', hl).replace(' :', ':').replace(' .', '.')
        cols = ['#', 'Player', 'Team', 'GP', short + ('' if pctk or k in ('dd', 'td') else (' /G' if mode == 'avg' else ' tot'))]
        rws = [[str(i + 1), C.plink(a), C.pl[a]['team'], str(tt['gp']), fmt(vv, k, mode)] for i, (a, tt, vv) in enumerate(res)]
        return dict(kind='leaders', headline=hl, sub=('Minimum games and attempts apply to averages and percentages' if mode == 'avg' else 'Season totals') + tag, cols=cols, rows=rws, chips=['Most %s in a game' % label, '%s per game leaders' % label.title()])

    # ---------------- a lone team with nothing else: team card
    if tms:
        t = tms[0][1]; e = C.S.rec[t]; return dict(kind='team', headline='The %s are %d-%d.' % (C.tm[t]['nick'], e['w'], e['l']), sub='', cols=[], rows=[], chips=['%s leaders in points' % C.tm[t]['nick'], '%s last 5 games' % C.tm[t]['nick'], 'Who leads the %s in assists' % C.tm[t]['nick']])
    return dict(kind='none', headline='I could not read that one.', sub='Ask about a player, a team or a stat. For example:', cols=[], rows=[], chips=SUGGEST)


def answer(ctx, q):
    S = ctx.get('S')
    if not S or not S.gid: return dict(kind='none', headline='No games have been played yet.', sub='Play a few games, then ask away.', cols=[], rows=[], chips=[])
    try:
        C = Ctx(ctx); C.note = ''; r = run(C, (q or '')[:200])
        if C.note: r['sub'] = ((r.get('sub') or '') + ' ' + C.note.strip()).strip()
        return r
    except Exception as e:
        return dict(kind='none', headline='Something went wrong reading that question.', sub=str(e)[:120], cols=[], rows=[], chips=SUGGEST)
