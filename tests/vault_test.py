import json, os, sys, subprocess, time, urllib.request, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = 8793
env = dict(os.environ, GMLAB_TEST='1')
P = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
time.sleep(2); ok = fail = 0
def req(p, b=None, gm=False):
    h = {'X-Mode': 'gm' if gm else 'season'}
    r = urllib.request.Request('http://localhost:%d%s' % (PORT, p), data=(json.dumps(b).encode() if b is not None else None), headers=h)
    try: return json.loads(urllib.request.urlopen(r).read())
    except urllib.error.HTTPError as e: return json.loads(e.read())
def chk(n, c, extra=''):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print('FAIL', n, extra)
try:
    r = req('/api/season/new', dict(seed=11, games=82)); 
    s = req('/api/vault/state'); chk('state', 'chips' in s, s)
    r = req('/api/vault/open', dict(kind='starter')); chk('no plays yet', 'error' in r, r)
    req('/api/season/advance', dict(days=25))
    f = req('/api/vault/feed'); chk('feed', len(f['plays']) > 0, str(f)[:200])
    allp = []
    for d in f['days'][:25]:
        allp += req('/api/vault/feed?day=%d&po=%d' % (d['d'], d['po']))['plays']
    print('plays in pool sample', len(allp))
    ws = [p['w'] for p in allp]
    import re
    chk('wording', all(re.match(r"^(\d+' )?[A-Z0-9][\w\-/ ]*$", w) for w in ws), [w for w in ws if not re.match(r"^(\d+' )?[A-Z0-9][\w\-/ ]*$", w)][:3])
    chk('no three-pointer text', not any('three-pointer' in w for w in ws))
    th = [p for p in allp if p['cat'] == 'three']; over = [p for p in th if p['dist'] > 30]
    print('threes', len(th), '>30:', len(over)); chk('rare >30', len(over) <= max(2, .06 * len(th)))
    from collections import Counter
    print(Counter(t for p in allp for t in p['tr'])); print(Counter(p['rar'] for p in allp)); print(Counter(p['cat'] for p in allp))
    print([ (p['n'], p['w'], p['rt'], p['rar']) for p in allp if p['tr']][:8])
    for k in ('starter', 'general', 'yesterday'):
        r = req('/api/vault/open', dict(kind=k)); chk('open ' + k, 'cards' in r and len(r['cards']) > 0, r)
    c0 = req('/api/vault/collection'); chk('coll', len(c0['cards']) >= 3 + 6 + 5, len(c0['cards']))
    pid = c0['cards'][0]['pid']; r = req('/api/vault/open', dict(kind='player', pid=pid)); print('player pack', r.get('error') or len(r['cards']))
    r = req('/api/vault/open', dict(kind='team', team=c0['cards'][0]['t'])); print('team pack', r.get('error') or len(r['cards']))
    st = req('/api/vault/state'); 
    if st['games']: r = req('/api/vault/open', dict(kind='game', game=st['games'][0]['g'])); print('game pack', r.get('error') or len(r['cards']))
    r = req('/api/vault/untouch', dict(id=c0['cards'][0]['id'])); chk('untouch', 'untouch' in r, r)
    r = req('/api/vault/prestige', dict(ids=['a', 'b', 'c'])); chk('prestige err', 'error' in r)
    # persistence: advance and check earnings collect
    ch = req('/api/vault/state')['chips']; req('/api/season/advance', dict(days=10)); ch2 = req('/api/vault/state')['chips']; print('chips', ch, '->', ch2)
    chk('earnings', ch2 > ch, (ch, ch2))
    # ---- game center
    h0 = req('/api/vault/home'); pastd = [d for d in h0['days'] if not d.get('today')][0]; h = req('/api/vault/home?day=%d&po=%d' % (pastd['d'], pastd['po'])); chk('home', h['games'] and h['cur'], str(h)[:200]); print('today:', h0['cur'], h0['games'][0]['state'])
    gid = h['games'][0]['gid']; G = req('/api/vault/game?gid=' + gid.replace('|', '%7C').replace('#', '%23')); chk('game', G.get('box') and G['qs'], str(G)[:200])
    chk('pbp rows', len(G['pbp']) > 100, len(G.get('pbp', [])))
    import collections; print(collections.Counter(r['k'] for r in G['pbp'])); print([r['x'] for r in G['pbp'][:14]])
    chk('mom', len(G['mom']) > 20); chk('box rating', all(len(r) == 20 for r in G['box']['H']))
    mk = [r for r in G['pbp'] if r['k'] == 'make']; print([r['x'] + ' ' + str(r['rt']) for r in mk[:6]])
    chk('no three-pointer', not any('three-pointer' in r['x'] for r in G['pbp']))
    rr = req('/api/vault/react', dict(id=mk[0]['id'], emoji='fire')); chk('react', rr.get('my') == 'fire', rr)
    cc = req('/api/vault/comment', dict(id=mk[0]['id'], text='nice')); chk('comment', len(cc.get('comments', [])) == 1, cc)
    chk('karma', cc['karma'] >= 20, cc)
    PL = req('/api/vault/polls'); chk('polls slate', len(PL['slate']) > 0, str(PL)[:200])
    pk = PL['slate'][0]; g0 = pk['gid']
    r1 = req('/api/vault/poll', dict(gid=g0, kind='spread', pick='H', wager=30)); chk('poll spread', 'mine' in r1, r1)
    r2 = req('/api/vault/poll', dict(gid=g0, kind='top', pick=pk['card']['top'][0]['pid'])); chk('poll top', 'mine' in r2, r2)
    req('/api/vault/poll', dict(gid=g0, kind='q4', pick='A')); req('/api/vault/poll', dict(gid=g0, kind='h2', pick='H'))
    req('/api/season/advance', dict(days=1)); P2 = req('/api/vault/polls')
    chk('poll resolved', any(x['gid'] == g0 and x.get('res') for x in P2['past']), P2['past'][:1])
    R = req('/api/vault/rankings?win=7&kind=players'); chk('rankings', len(R['rows']) > 5); chk('team rank', len(req('/api/vault/rankings?win=30&kind=teams')['rows']) == 30)
    chk('standings', len(req('/api/vault/standings')['st']) == 2)
    chk('state pplayers', len(req('/api/vault/state').get('pplayers', [])) > 0)
    c1 = req('/api/vault/collection'); pv = c1['players'][0]
    r = req('/api/vault/pcard', dict(season=pv['season'], pid=pv['pid'], name='Test Name', nick='The Test', num='7', pos='PG', color='#ff0000', note='hi', img='data:image/jpeg;base64,AAAA')); chk('pcard edit', r.get('edit', {}).get('name') == 'Test Name', r)
    chk('pcard persisted', req('/api/vault/collection')['players'][0]['edit'].get('nick') == 'The Test')
    chk('pcard bad img', 'error' in req('/api/vault/pcard', dict(season=pv['season'], pid=pv['pid'], img='http://x/y.png')))
    chk('pcard not owned', 'error' in req('/api/vault/pcard', dict(season=pv['season'], pid='NOPE', name='x')))
    chk('pcard reset', req('/api/vault/pcard', dict(season=pv['season'], pid=pv['pid'], reset=1)).get('edit') == {})
    ft = [r for r in G['pbp'] if r['k'] == 'ft']; chk('ft rows single', all(__import__('re').match(r"^.+ \d/\d free throws$|^.+ .*\d/\d free throws$", r['x']) for r in ft), [r['x'] for r in ft][:4])
    chk('feed kinds only', {r['k'] for r in G['pbp']} <= {'make', 'miss', 'block', 'steal', 'turnover', 'foul', 'ft'}, {r['k'] for r in G['pbp']})
    print([r['x'] for r in G['pbp'] if r['k'] in ('steal', 'turnover', 'foul', 'block', 'ft')][:8])
    # sanity: sim results unchanged by vault? check bad pools
    chk('players view', len(req('/api/vault/collection')['players']) > 0)
    gmr = req('/api/gm/new', dict(slot=3, team='ATL', seasons=2, seed=7), True); req('/api/season/advance', dict(days=12), True)
    s = req('/api/vault/state', None, True); chk('gm state', s.get('mode') == 'gm', s); f = req('/api/vault/feed', None, True); chk('gm feed', len(f['plays']) > 0)
finally:
    P.terminate(); err = P.stderr.read().decode()[-1500:]
    if 'Traceback' in err: print(err); fail += 1
    for f in glob.glob(os.path.join(ROOT, 'data/saves/vault_*.json')): os.remove(f)
print('ok', ok, 'fail', fail)
