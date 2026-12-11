// Hardwood Wire against a running server (PORT). Creates a Season, turns on True Time, starts a game night.
const { chromium } = require('playwright'); const P = process.env.PORT || 8799, S = process.env.SHOTS || '/tmp/shotshw/'; let bad = 0;
(async () => {
  require('fs').mkdirSync(S, { recursive: true });
  const base = `http://localhost:${P}`; const post = async (p, b) => (await fetch(base + p, { method: 'POST', headers: { 'X-Mode': 'season', 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) })).json();
  await post('/api/season/new', { seed: 11, my: 'ATL' }); await post('/api/season/advance', { days: 25 }); await post('/api/season/truetime', { on: true }); await post('/api/season/night/start');
  const b = await chromium.launch(); const pg = await b.newPage({ viewport: { width: 1360, height: 900 } }); const errs = [];
  pg.on('pageerror', e => errs.push(e.message)); pg.on('console', m => { if (m.type() === 'error' && !/ERR_TUNNEL|fonts|status of 4/.test(m.text())) errs.push(m.text()) });
  const ok = (n, c, i) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (i ? '  ' + i : '')); if (!c) bad++ };
  const go = async h => { await pg.evaluate(h => location.hash = h, h); await pg.waitForTimeout(1600) }; const shot = n => pg.screenshot({ path: S + n + '.png' });
  await pg.goto(base + '/hw'); await pg.waitForTimeout(2500);
  ok('H1 no import button', (await pg.$$('#importBtn, #file')).length === 0);
  ok('H2 league loaded from the game', (await pg.$$eval('#nav a', e => e.length)) >= 10);
  ok('H3 ticker shows live games', (await pg.$$eval('#ticker .tk.lv', e => e.length)) > 0);
  await go('live'); ok('H4 live page lists games', (await pg.$$eval('.lc', e => e.length)) > 4); await shot('h_live');
  const sid = await pg.evaluate(async () => (await (await fetch('/api/hw/board')).json()).games.find(g => g.state === 'live').sid);
  await go('live-' + sid); await pg.waitForTimeout(3000); const n1 = await pg.$$eval('.pbp .pl', e => e.length); await pg.waitForTimeout(9000); const n2 = await pg.$$eval('.pbp .pl', e => e.length);
  ok('H5 play-by-play grows in real time', n2 > n1, n1 + '->' + n2); await shot('h_game');
  for (const t of ['box', 'team', 'adv', 'flow']) { await pg.click(`#lgTabs [data-t=${t}]`); await pg.waitForTimeout(500); ok('H6 tab ' + t, (await pg.$eval('#lgBody', e => e.textContent.length)) > 40); await shot('h_game_' + t) }
  await go('odds'); ok('H7 odds rows', (await pg.$$eval('table.odds tbody tr', e => e.length)) > 4); await shot('h_odds');
  await go('props'); const pk = await pg.$$eval('.pc2', e => e.length); ok('H8 best props', pk >= 8, pk); const sides = await pg.$$eval('.pc2', e => new Set(e.map(x => x.className)).size); ok('H8b mix of overs and unders', sides === 2); await shot('h_props');
  await go('adv'); ok('H9 team advanced table', (await pg.$$eval('table.adv tbody tr', e => e.length)) === 30); await go('adv-players'); ok('H9b player advanced table', (await pg.$$eval('table.adv tbody tr', e => e.length)) > 20); await shot('h_adv');
  await go('player-216'); await pg.waitForTimeout(800); ok('H10 player page has advanced panel', (await pg.$$eval('.tiles', e => e.length)) >= 1);
  await go('dd'); await pg.waitForTimeout(800); const live = await pg.$$eval('.lvtag', e => e.length); ok('H11 DailyDraft shows live props', live > 0, live);
  const pre = await pg.$('.pc2 .pbtn button:not([disabled])'); await pg.click('[data-dsub="win"]'); await pg.waitForTimeout(400);
  ok('H12 locked games cannot be picked', (await pg.$$eval('.fgr button:disabled', e => e.length)) >= 2); await pg.click('[data-dsub="player"]'); await pg.waitForTimeout(400);
  await pg.click('.pbtn button >> nth=1'); await pg.waitForTimeout(300); const placed = await pg.$eval('[data-dd="slip"]', e => !e.disabled); ok('H13 slip builds', placed);
  if (placed) { await pg.click('[data-dd="slip"]'); await pg.waitForTimeout(1200); ok('H14 slip placed', /Open/.test(await pg.$eval('.ddside', e => e.textContent))) }
  await shot('h_dd'); await pg.click('[data-dt="lineups"]'); await pg.waitForTimeout(500); ok('H15 lineup players lock once tipped', (await pg.$$eval('tr.lockd button:disabled', e => e.length)) > 0); await shot('h_dd_lineups');
  await pg.goto(base + '/hw?mode=gm'); await pg.waitForTimeout(1500); ok('H16 DailyDraft available on the site in GM mode', (await pg.$$eval('#nav a', e => e.some(x => x.textContent.startsWith('DailyDraft')))) === true);
  await post('/api/season/night/skip'); ok('H17 no JS errors', errs.length === 0, errs.slice(0, 3).join(' | '));
  await b.close(); console.log(bad ? 'SOME FAIL' : 'ALL PASS');
})();
