// DailyDraft Props + season Scores/Box score, in the browser. Needs a server (PORT, default 8799) with a clean data dir.
const { chromium } = require('playwright');
const S = '/tmp/shots/'; const P = process.env.PORT || 8799;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c) => console.log((c ? 'PASS ' : 'FAIL ') + n);
  const shot = async n => { await pg.waitForTimeout(500); await pg.screenshot({ path: S + n + '.png' }) };
  await pg.goto(`http://localhost:${P}/`); await pg.waitForTimeout(3600); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(2)'); await pg.waitForTimeout(800);
  await pg.waitForFunction(() => typeof SS !== 'undefined' && SS && document.querySelector('#sMy').options.length > 0, null, { timeout: 15000 });
  if (await pg.isVisible('#sNew')) { await pg.selectOption('#sMy', 'ATL'); await pg.fill('#sSeed', '42'); await pg.click('#sNew'); await pg.waitForSelector('#sCtl:not(.hide)', { timeout: 20000 }) }
  await pg.click('#sCtl button[data-d="7"]'); await pg.waitForTimeout(7000);
  // --- scores + box
  await pg.click('#sTabs button[data-t="scores"]'); await pg.waitForSelector('.scd', { timeout: 10000 }); ok('scoreboard lists games', (await pg.$$('.scd')).length >= 4); await shot('props_1_scores');
  await pg.click('.scd'); await pg.waitForSelector('.sheet.bx table', { timeout: 8000 }); ok('box score opens', await pg.isVisible('.sheet.bx'));
  const pts = await pg.$$eval('.sheet.bx h3 .muted', e => e.map(x => +x.textContent)); const tot = await pg.$$eval('.sheet.bx table tr:last-child td:nth-child(3)', e => e.map(x => +x.textContent));
  ok('box team points equal the final score', pts.length === 2 && pts[0] === tot[0] && pts[1] === tot[1]); await shot('props_2_box');
  await pg.keyboard.press('Escape');
  await pg.click('#sTabs button[data-t="sched"]'); await pg.waitForSelector('[data-box]'); ok('schedule results have Box score buttons', (await pg.$$('#sSched [data-box]')).length > 0);
  // --- props
  await pg.click('#sDD'); await pg.waitForSelector('#dd .dd-logo'); await pg.click('#dd .dd-ri[data-t="props"]'); await pg.waitForSelector('.dd-pc', { timeout: 10000 }); ok('player lines render', (await pg.$$('.dd-pc')).length > 20); await shot('props_3_player');
  for (const i of [1, 11, 20]) await pg.locator('.dd-pbtn button').nth(i).click(); ok('three picks on slip', (await pg.$$('.dd-sl')).length === 3);
  await pg.click('#prTabs button[data-s="first"]'); await pg.waitForSelector('.dd-fb'); await shot('props_4_first'); await pg.locator(".dd-fb").first().click();
  await pg.click('#prTabs button[data-s="win"]'); await pg.waitForSelector('.dd-win'); await pg.locator(".dd-win").first().click(); await shot('props_5_win');
  ok('five picks, multiplier shown', (await pg.$$('.dd-sl')).length === 5 && /x/.test(await pg.textContent('.dd-pay')));
  const w0 = await pg.evaluate(() => fetch('/api/dd/props').then(r => r.json()).then(j => j.wallet)); await pg.click('#prPlace'); await pg.waitForTimeout(1200);
  const w1 = await pg.evaluate(() => fetch('/api/dd/props').then(r => r.json()).then(j => j.wallet)); ok('slip placed and stake deducted (' + w0 + ' -> ' + w1 + ')', w1 === w0 - 500); await shot('props_6_placed');
  // play the day -> settle
  await pg.click('#dd .dd-ri[data-t="draft"]'); await pg.waitForTimeout(600); await pg.evaluate(() => fetch('/api/season/advance', { method: 'POST', body: JSON.stringify({ days: 1 }) }));
  await pg.click('#dd .dd-ri[data-t="props"]'); await pg.waitForSelector('.dd-sh'); await pg.waitForTimeout(600);
  ok('slip settled with results', /WON|Lost|Void/i.test(await pg.textContent('.dd-sh'))); await shot('props_7_settled');
  ok('no JS errors', errs.length === 0); if (errs.length) console.log(errs.slice(0, 5));
  await b.close();
})();
