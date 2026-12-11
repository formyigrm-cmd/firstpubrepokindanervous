// Live games + True Time, in the game UI. Needs a server (PORT). Uses a GM career (also checks DailyDraft is gone from GM).
const { chromium } = require('playwright'); const P = process.env.PORT || 8799, S = process.env.SHOTS || '/tmp/shotslive/'; let bad = 0;
(async () => {
  require('fs').mkdirSync(S, { recursive: true });
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1480, height: 1000 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.4') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('response', r => { if (r.status() >= 400 && !/api\/dd\/state/.test(r.url())) errs.push('HTTP ' + r.status() + ' ' + r.url()) }); pg.on('console', m => { if (m.type() === 'error' && !/ERR_TUNNEL|fonts|status of 4/.test(m.text())) errs.push('console ' + m.text()) });
  const ok = (n, c, i) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (i ? '  ' + i : '')); if (!c) bad++ };
  const shot = async n => { await pg.waitForTimeout(700); await pg.screenshot({ path: S + n + '.png' }) };
  const G = (p, body) => pg.evaluate(([p, body]) => fetch(p, Object.assign({headers: {'X-Mode': 'gm'}}, body ? {method: 'POST', body: JSON.stringify(body)} : {})).then(r => r.json()), [p, body]);
  await pg.goto(`http://localhost:${P}/`); await pg.evaluate(() => fetch('/api/gm/delete', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({slot: 1})}));
  await pg.reload(); await pg.waitForTimeout(3800); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  await pg.click('[data-new="1"]'); await pg.waitForTimeout(600);
  await pg.click('.tcard[data-t="LAL"]'); await pg.click('[data-len="5"]'); await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 40000 });
  await G('/api/season/advance', {days: 40});
  ok('G1 DailyDraft tab is gone from GM mode', (await pg.$$('#subnav button[data-v="dd"]')).length === 0);
  const dd = await G('/api/dd/state'); ok('G2 DailyDraft API works for the site in GM mode', !dd.error && dd.wallet != null);
  await pg.click('#subnav button[data-v="season"]'); await pg.waitForTimeout(900);
  ok('G3 no #sLive in season controls', (await pg.$$('#sLive')).length === 0);
  await pg.click('#sTabs button[data-t="scores"]'); await pg.waitForTimeout(900);
  const n = await pg.$$eval('#lvSlate .lvc', e => e.length), btns = await pg.$$eval('#lvSlate .lvc button', e => e.length);
  ok('G4 slate in Scores, Play live on every game', n > 0 && n === btns, n); await shot('u_1_slate');
  // play a game that is not mine, live, with the others running
  const idx = await pg.$$eval('#lvSlate .lvc', e => e.findIndex(x => !x.classList.contains('mine'))); ok('G5 a non-mine game exists', idx >= 0);
  await pg.click(`#lvSlate .lvc:nth-child(${idx + 1}) button`); await pg.waitForSelector('#lvStrip .lvt', { timeout: 8000 });
  ok('G6 other games run in the live strip', (await pg.$$eval('#lvStrip .lvt', e => e.length)) === n - 1); await shot('u_2_play');
  await pg.evaluate(() => step('game')); await pg.waitForTimeout(2200);
  ok('G7 final pop-ups appear', (await pg.$$eval('.lvp', e => e.length)) > 0); await shot('u_3_final');
  // True Time
  await pg.click('#subnav button[data-v="season"]'); await pg.waitForTimeout(900); await pg.click('#sTabs button[data-t="scores"]'); await pg.waitForTimeout(600);
  await pg.click('#lvTT'); await pg.waitForTimeout(1200); ok('G8 True Time on', (await G('/api/season/state')).tt === true);
  ok('G9 no Play-live buttons while True Time is on', (await pg.$$eval('#lvSlate .lvc button', e => e.length)) === 0); await shot('u_4_tt');
  await pg.click('#lvNight'); await pg.waitForSelector('#lvSlate .lvc.islive', { timeout: 10000 }); await pg.waitForTimeout(1500);
  ok('G10 night started with live games', (await pg.$$eval('#lvSlate .lvc.islive', e => e.length)) > 0); await shot('u_5_night');
  await pg.click('#lvSlate .lvc.islive button'); await pg.waitForSelector('.lvw, #lvWatch, .lvv', { timeout: 6000 }).catch(() => {}); await pg.waitForTimeout(3500); await shot('u_6_watch');
  const sid = await pg.evaluate(async () => (await (await fetch('/api/hw/board?mode=gm')).json()).games.find(g => g.state === 'live').sid);
  const g1 = await G('/api/hw/game?id=' + sid), s1 = g1.score.H + g1.score.A; await pg.waitForTimeout(8000); const g2 = await G('/api/hw/game?id=' + sid);
  const c1 = g1.q * 1000 - g1.clock, c2 = g2.q * 1000 - g2.clock; ok('G11 clock ticks in real seconds (8s wall = 6-11s game)', c2 - c1 >= 6 && c2 - c1 <= 11 && g2.next >= g1.next, (c2 - c1).toFixed(1) + 's, plays ' + g1.next + '->' + g2.next);
  await pg.keyboard.press('Escape'); await pg.waitForTimeout(500);
  const sk = await pg.$('#lvSkip'); if (sk) { await sk.click(); await pg.waitForTimeout(2500) } ok('G12 skip night finishes', !(await G('/api/season/state')).night);
  ok('G13 no JS errors', errs.length === 0, errs.slice(0, 3).join(' | '));
  await b.close(); console.log(bad ? 'SOME FAIL' : 'ALL PASS');
})();
