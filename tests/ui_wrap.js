// GM season wrap-up screen + clickable players in the trade machine.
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
  const tabs = [['aw', 'wrap_2_awards'], ['all', 'wrap_3_allnba'], ['ld', 'wrap_4_leaders'], ['po', 'wrap_5_playoffs'], ['my', 'wrap_6_yourteam'], ['pr', 'wrap_7_progress']];
  for (const [k, n] of tabs) { await pg.click(`#wTabs button[data-k="${k}"]`); await shot(n) }
  await pg.click('#wTabs button[data-k="all"]'); await pg.click('#wAll button:nth-child(2)'); ok('All-Defense tab renders', (await pg.$$('table.wt')).length === 2);
  await pg.click('#wTabs button[data-k="aw"]'); ok('awards tables render for 4 awards', (await pg.$$('table.wt')).length === 4);
  await pg.click('table.wt a.pl-link'); await pg.waitForTimeout(800); ok('award winner opens a profile', await pg.isVisible('#pfBack:not(.hide)')); await pg.keyboard.press('Escape');
  await pg.click('#wGo'); await pg.waitForTimeout(1200); ok('continue goes to the draft', await pg.isVisible('.draft-top'));
  await pg.click('#subnav button[data-v="league"]'); await pg.waitForSelector('[data-wrap]'); await pg.click('[data-wrap]'); await pg.waitForSelector('.whero'); ok('wrap-up reopens from history', true);
  ok('no JS errors', errs.length === 0); if (errs.length) console.log(errs.slice(0, 5));
  await b.close();
})();
