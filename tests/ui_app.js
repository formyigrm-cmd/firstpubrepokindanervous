// Play Now + Season + DailyDraft + profile, driven through the new menu. Needs a server (PORT, default 8799).
const { chromium } = require('playwright');
const S = '/tmp/shots/'; const P = process.env.PORT || 8799;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 860 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c) => console.log((c ? 'PASS ' : 'FAIL ') + n);
  const shot = async n => { await pg.waitForTimeout(400); await pg.screenshot({ path: S + n + '.png' }) };
  await pg.goto(`http://localhost:${P}/`); await pg.waitForTimeout(3600); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  // Play Now
  await pg.click('#menuList .mi:nth-child(1)'); await pg.waitForTimeout(700); await pg.selectOption('#selH', 'ATL'); await pg.selectOption('#selA', 'BOS'); await pg.fill('#seed', '7'); await pg.click('#btnNew'); await pg.waitForTimeout(800);
  await pg.click('#bQ'); await pg.waitForTimeout(1200); ok('game screen visible', await pg.isVisible('#v-game')); await shot('app_1_game');
  await pg.click('#bG'); await pg.waitForTimeout(2500); await pg.click('#subnav button[data-v=box]'); await pg.waitForTimeout(1200); ok('box score shows reconciliation', (await pg.textContent('#boxArea')).includes('reconciles')); await shot('app_2_box');
  await pg.click('#subnav button[data-v=props]'); await pg.waitForTimeout(1500); await shot('app_3_props');
  // Season
  await pg.click('#hudBack'); await pg.waitForTimeout(600); await pg.click('#menuList .mi:nth-child(2)'); await pg.waitForTimeout(800);
  await pg.waitForFunction(() => typeof SS !== 'undefined' && SS && document.querySelector('#sMy').options.length > 0, null, { timeout: 15000 }); if (await pg.isVisible('#sNew')) { await pg.selectOption('#sMy', 'ATL'); await pg.fill('#sSeed', '42'); await pg.click('#sNew'); await pg.waitForTimeout(900) }
  await pg.click('#sCtl button[data-d="7"]'); await pg.waitForTimeout(6000); await shot('app_4_season');
  // DailyDraft
  await pg.click('#sDD'); await pg.waitForTimeout(1500); ok('DailyDraft opens', await pg.isVisible('#dd .dd-logo')); await shot('app_5_dd_lobby');
  for (let i = 0; i < 5; i++) { const btns = await pg.$$('#dd .dd-add:not([disabled])'); if (!btns.length) break; await btns[btns.length - 1].click(); await pg.waitForTimeout(150) }
  if ((await pg.getAttribute('#ddLock', 'disabled')) !== null) {
    for (const s of ['PG', 'SG', 'SF', 'PF', 'C']) { await pg.click('.dd-posbar button[data-p=' + s + ']'); const rm = await pg.$('[data-r=' + s + ']'); if (rm) { await rm.click(); await pg.click('.dd-posbar button[data-p=' + s + ']') } await pg.click('.dd-tbl th[data-c=salary]'); const sorted = await pg.$$('#dd .dd-add:not([disabled])'); await sorted[0].click(); await pg.waitForTimeout(100) }
  }
  ok('five slots filled', (await pg.$$('#dd .dd-slot.filled')).length === 5);
  await shot('app_6_dd_lineup');
  await pg.click('#ddLock'); await pg.waitForTimeout(800); ok('lineup locked', (await pg.getAttribute('#ddPlay', 'disabled')) === null);
  await pg.click('#ddPlay'); await pg.waitForSelector('.dd-rank', { timeout: 40000 }); await pg.waitForTimeout(1600); ok('results leaderboard', (await pg.$$('#dd .dd-rank')).length >= 13); await shot('app_7_dd_results');
  await pg.click('#ddAgain'); await pg.waitForTimeout(1200); ok('next slate', await pg.isVisible('#dd .dd-posbar'));
  await pg.click('#dd .dd-ri[data-t=hist]'); await pg.waitForTimeout(500); ok('history lists contest', (await pg.$$('#dd .dd-tbl tr')).length >= 2); await shot('app_8_dd_history');
  await pg.click('#dd .dd-ri[data-t=rules]'); await pg.waitForTimeout(400); await shot('app_9_dd_rules');
  await pg.click('#ddX'); await pg.waitForTimeout(600); ok('exit returns to season', !(await pg.isVisible('#dd')));
  await pg.click('#sTabs button[data-t=mine]'); await pg.waitForTimeout(800); const pl = await pg.$('#sMineT [data-pid]'); if (pl) { await pl.click(); await pg.waitForTimeout(900); ok('profile popup', await pg.isVisible('#pfBody')); await shot('app_10_profile') } else console.log('SKIP profile link');
  ok('no AI credit strings', !/claude|anthropic/i.test(await pg.content()));
  console.log('JS errors:', errs.length ? errs : 'none'); await b.close();
})();
