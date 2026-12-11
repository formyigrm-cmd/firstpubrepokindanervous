import json, os, sys, subprocess, time, urllib.request, tempfile, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = 8791
env = dict(os.environ, GMLAB_TEST='1')
P = subprocess.Popen([sys.executable, 'server.py', str(PORT)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
time.sleep(2); ok = fail = 0
def req(p, b=None, gm=True):
    r = urllib.request.Request('http://localhost:%d%s' % (PORT, p), data=(json.dumps(b).encode() if b is not None else None), headers={'X-Mode': 'gm'} if gm else {})
    try: return json.loads(urllib.request.urlopen(r).read())
    except urllib.error.HTTPError as e: return json.loads(e.read())
def chk(n, c, extra=''):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print('FAIL', n, extra)
try:
    st = req('/api/gm/new', dict(slot=3, team='ATL', seasons=3, seed=7)); chk('new', st.get('my') == 'ATL', st)
    req('/api/season/advance', dict(days=30), True)
    s0 = req('/api/gm/comm/state', {}); chk('state', s0['can_lock'], s0)
    r = req('/api/gm/comm/lock/start', {}); chk('lock', r.get('lock'), r)
    r = req('/api/season/advance', dict(days=3)); chk('advance blocked', 'locked out' in str(r.get('error')), r)
    r = req('/api/gm/trade/do', dict(abbr='BOS', give=[], get=[])); chk('trade blocked', 'locked out' in str(r.get('error')), r)
    r = req('/api/gm/comm/lock/advance', dict(days=60)); chk('lock adv', r['lock']['elapsed'] == 60, r)
    r = req('/api/gm/comm/lock/advance', dict(days=60)); chk('lock adv2', r['lock']['elapsed'] == 120, r)
    day0 = r['lock']['day']
    r = req('/api/gm/comm/lock/end', dict(mode='continue')); chk('end', r['lock'] is None and r['state']['day'] == day0, r.get('error'))
    d1 = req('/api/hw/schedule?day=%d' % day0, None) if False else None
    # suspension
    st = req('/api/gm/state'); L = None
    ros = req('/api/gm/roster'); pid = (ros['players'] if 'players' in ros else ros['roster'])[0]['id']
    r = req('/api/gm/comm/suspend', dict(pid=pid, games=2, why='test')); chk('susp', any(x['id'] == pid for x in r['suspensions']), r)
    req('/api/season/advance', dict(days=10))
    r = req('/api/gm/comm/state', {}); chk('susp served', not any(x['id'] == pid for x in r['suspensions']), r['suspensions'])
    r = req('/api/gm/comm/injure', dict(pid=pid, games=12, injury='torn meniscus', severity='serious')); chk('injure', any(x['id'] == pid and x['n'] == 12 for x in r['hurt']) and 'meniscus' in str(r['log'][0]), r.get('error'))
    chk('catalog', 'minor' in r['injuries'] and r['injuries']['presets'], r['injuries'].keys())
    r = req('/api/gm/comm/injure', dict(pid=pid, games=0)); chk('heal', not any(x['id'] == pid for x in r['hurt']), r['hurt'])
    # block any team
    other = req('/api/gm/team?abbr=BOS') if False else None
    t = req('/api/gm/comm/team', dict(abbr='BOS')); bp = t['players'][0]['id']
    r = req('/api/gm/comm/block', dict(pid=bp, on=True)); chk('block', any(x['id'] == bp for x in r['blocks']), r)
    r = req('/api/gm/comm/team/set', dict(abbr='BOS', identity=dict(pace=104, three=.5, scheme='switch'), coach_cfg=dict(depth=10))); t = req('/api/gm/comm/team', dict(abbr='BOS'))
    chk('strat', t['identity']['pace'] == 104 and t['identity']['scheme'] == 'switch' and t['coach_cfg']['depth'] == 10, t['identity'])
    r = req('/api/gm/comm/toggle', dict(key='spectate', on=True)); chk('spectate', r['spectate'], r)
    r = req('/api/gm/comm/trade', dict(a='BOS', b='LAL', give=[bp], get=[req('/api/gm/comm/team', dict(abbr='LAL'))['players'][5]['id']])); chk('force trade', not r.get('error'), r)
    req('/api/season/advance', dict(days=14))
    # lockout -> playoffs
    r = req('/api/gm/comm/lock/start', {}); chk('lock2', r.get('lock'), r)
    r = req('/api/gm/comm/lock/advance', dict(days=90)); r = req('/api/gm/comm/lock/end', dict(mode='playoffs'))
    chk('to playoffs', r['state']['season_phase'] in ('playin', 'playoffs'), r.get('error') or r['state'].get('season_phase'))
    r = req('/api/season/post', dict(mode='day')); chk('post works', not r.get('error'), r)
    b = urllib.request.Request('http://localhost:%d/api/bugreport' % PORT, data=json.dumps(dict(desc='x', errors=[{'m': 'boom'}])).encode(), headers={'X-Mode': 'gm'})
    z = urllib.request.urlopen(b).read(); chk('bugzip', z[:2] == b'PK' and len(z) > 5000, len(z))
    print('commissioner test: %d ok, %d fail' % (ok, fail))
finally:
    P.terminate(); err = P.stderr.read().decode()
    if 'Traceback' in err: print(err[-1500:])
