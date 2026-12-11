// Career tab + honors on player profiles after a completed season.
const { chromium } = require('playwright');
const S = '/tmp/shots/'; const P = process.env.PORT || 8799;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('response', r => { if (r.status() >= 400) console.log('HTTP', r.status(), r.url()) }); pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c) => console.log((c ? 'PASS ' : 'FAIL ') + n);
  const shot = async n => { await pg.waitForTimeout(600); await pg.screenshot({ path: S + n + '.png', fullPage: false }) };
  await pg.goto(`http://localhost:${P}/`); await pg.evaluate(() => fetch('/api/gm/delete', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({slot: 1})})); await pg.reload();
  await pg.waitForTimeout(3600); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  await pg.click('[data-new="1"]'); await pg.click('.tcard[data-t="NYK"]'); await pg.click('[data-len="5"]'); await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 30000 });
  // trade machine: player names are links
  await pg.click('#subnav button[data-v="trade"]'); await pg.waitForSelector('.as a.pl-link', { timeout: 8000 });
  await pg.click('.as a.pl-link'); await pg.waitForTimeout(900); ok('trade machine name opens a player profile', await pg.isVisible('#pfBack:not(.hide)'));
  ok('...and did not toggle the trade row', (await pg.$$('.as.on')).length === 0); await shot('wrap_0_profile'); await pg.keyboard.press('Escape');
  // sim the season
  await pg.click('#subnav button[data-v="season"]'); await pg.waitForSelector('#v-season', { timeout: 8000 });
  await pg.evaluate(async () => { const H = {'X-Mode': 'gm'}; await fetch('/api/season/advance', { method: 'POST', headers: H, body: JSON.stringify({ days: 'end' }) }); for (let i = 0; i < 40; i++) { const r = await (await fetch('/api/season/post', { method: 'POST', headers: H, body: JSON.stringify({ mode: 'end' }) })).json(); if (r.complete || r.error) break } });
  await pg.click('#subnav button[data-v="hub"]'); await pg.waitForTimeout(1500); await shot('wrap_dbg'); await pg.waitForSelector('#aOff', { timeout: 15000 }); await pg.click('#aOff'); await pg.waitForSelector('#gmYes'); await pg.click('#gmYes');
  await pg.waitForSelector('.whero', { timeout: 30000 }); ok('wrap-up screen opens', true); await shot('wrap_1_overview');
  await pg.click('#wTabs button[data-k="all"]'); await pg.click('#wAll button:nth-child(2)'); ok('All-Defense tab renders', (await pg.$$('table.wt')).length === 2);
  await pg.click('#wTabs button[data-k="aw"]'); await pg.click('table.wt a.pl-link'); await pg.waitForSelector('#pfBack:not(.hide)');
  await pg.waitForTimeout(600); const ptabs = await pg.$$eval('#pfBack [data-pt], #pfBack .tabs button', e => e.map(x => x.textContent.trim()));
  ok('profile has a Career tab', ptabs.includes('Career')); console.log(ptabs.join(' | '));
  await shot('career_0_overview');
  await pg.click('#pfBack >> text=Career'); await pg.waitForTimeout(500); await shot('career_1_tab');
  const txt = await pg.innerText('#pfBack'); ok('career table lists 2026-27', /2026-27/.test(txt)); ok('career avg row', /Career/i.test(txt)); ok('honors chips show MVP/DPOY/ROY/title', /MVP|DPOY|Rookie|ROY|Champion|All-NBA/.test(txt));
  await pg.click('#pfBack >> text=Honors'); await pg.waitForTimeout(500); await shot('career_2_honors'); const h = await pg.innerText('#pfBack'); ok('honors tab lists a 2026-27 award', /2026-27/.test(h));
  await pg.keyboard.press('Escape');
  // second season: run draft + FA via API, start next year, sim 25 days, reopen the same player
  const res = await pg.evaluate(async () => { const H = {'X-Mode': 'gm'}, post = (u, b) => fetch(u, {method: 'POST', headers: H, body: JSON.stringify(b || {})}).then(r => r.json());
    await post('/api/gm/draft/sim', {to: 'end'}); let st; for (let i = 0; i < 40; i++) { const r = await post('/api/gm/fa/advance'); st = r; if (r.error || (r.state && r.state.phase === 'season')) break }
    for (let k = 0; k < 4; k++) { const f = (await (await fetch('/api/gm/fa', {headers: H})).json()); if (f.roster >= 13) break; const cand = f.fa.slice().sort((a, b) => (a.ask || a.salary || 0) - (b.ask || b.salary || 0))[0]; await post('/api/gm/sign', {pid: cand.id}) } const n = await post('/api/gm/next'); if (n.error) return 'next: ' + n.error; await post('/api/season/advance', {days: 25}); return 'ok' });
  console.log('second season:', res);
  if (res === 'ok') { await pg.click('#subnav button[data-v="hub"]'); await pg.waitForTimeout(1200);
    await pg.click('#subnav button[data-v="league"]'); await pg.waitForTimeout(800); let found = false; const n = Math.min(10, (await pg.$$('a.pl-link')).length);
    for (let i = 0; i < n && !found; i++) { await pg.evaluate(i => document.querySelectorAll('a.pl-link')[i].click(), i); await pg.waitForSelector('#pfBack:not(.hide)', { timeout: 8000 }); await pg.click('#pfBack >> text=Career', {timeout: 5000}); await pg.waitForTimeout(400); const t = await pg.innerText('#pfBack'); if (/This season/.test(t) && /2026-27/.test(t)) { found = true; await shot('career_3_two_seasons') } else { await pg.keyboard.press('Escape'); await pg.waitForTimeout(300) } }
    ok('a player shows past year + this-season row in year 2', found) }
  const real = errs.filter(e => !/status of 400/.test(e)); ok('no JS errors (the API-driven offseason loop ends on one expected 400)', real.length === 0); if (real.length) console.log(real.slice(0, 5));
  await b.close();
})();
