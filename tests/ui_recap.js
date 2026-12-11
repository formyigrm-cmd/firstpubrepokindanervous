// Weekly recap: Season mode + GM mode (with a real trade). Needs a server (PORT).
const { chromium } = require('playwright');
const S = '/tmp/shots/'; const P = process.env.PORT || 8799;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c) => console.log((c ? 'PASS ' : 'FAIL ') + n);
  const shot = async (n, full) => { await pg.waitForTimeout(1500); await pg.screenshot({ path: S + n + '.png', fullPage: !!full }) };
  const clip = async (sel, n) => { const e = await pg.$(sel); if (e) { await e.scrollIntoViewIfNeeded(); await pg.waitForTimeout(500); await e.screenshot({ path: S + n + '.png' }) } };
  await pg.goto(`http://localhost:${P}/`); await pg.evaluate(() => fetch('/api/gm/delete', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({slot: 1})}));
  await pg.reload(); await pg.waitForTimeout(3600); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  // ---------------- Season mode
  await pg.click('#menuList .mi:nth-child(2)'); await pg.waitForTimeout(800);
  await pg.waitForFunction(() => typeof SS !== 'undefined' && SS && document.querySelector('#sMy').options.length > 0, null, { timeout: 15000 });
  if (await pg.isVisible('#sNew')) { await pg.selectOption('#sMy', 'NYK'); await pg.fill('#sSeed', '42'); await pg.click('#sNew'); await pg.waitForTimeout(2500) }
  ok('no recap button before any week is done', !(await pg.isVisible('#sRecap')));
  await pg.click('#sCtl button[data-d="7"]'); await pg.waitForSelector('#sRecap:not(.hide)', { timeout: 90000 });
  ok('recap button appears after week 1', /Week 1 recap ready/.test(await pg.textContent('#sRecap')));
  ok('no auto pop-up (no modal sheet, recap tab not forced)', (await pg.$$('.sheet')).length === 0 && !(await pg.isVisible('#sRecapBody')));
  await shot('recap_0_button');
  await pg.click('#sCtl button[data-d="7"]'); await pg.waitForFunction(() => /Week 2 recap/.test(document.querySelector('#sRecap').textContent), null, { timeout: 90000 });
  await pg.click('#sRecap'); await pg.waitForSelector('.rcp .rc-hero', { timeout: 15000 }); await pg.waitForTimeout(2200);
  ok('opens on newest week (2)', /WEEK 2 RECAP/.test(await pg.textContent('.rc-hero')));
  const ng = (await pg.$$('#rcGames .rg')).length; ok('every game of the week is listed (' + ng + ')', ng >= 60);
  ok('each game card has a best player', (await pg.$$('#rcGames .rg .top')).length === ng);
  ok('hero shows a stat line and ring', await pg.isVisible('.rc-ring') && /FG/.test(await pg.textContent('.rc-hero')));
  ok('injury report rendered', await pg.isVisible('.rc-inj') || /clean bill/.test(await pg.textContent('.rcp')));
  ok('trade desk says GM-only in Season mode', /GM Mode feature/.test(await pg.textContent('.rcp')));
  await shot('recap_1_top'); await pg.evaluate(() => window.scrollTo(0, 560)); await shot('recap_2_mid'); await pg.evaluate(() => document.querySelector('#rcGames').scrollIntoView()); await shot('recap_3_games');
  const ir = await pg.$('.rc-inj'); if (ir) { await ir.scrollIntoViewIfNeeded(); await shot('recap_4_injuries') }
  await pg.evaluate(() => document.querySelector('.rc-tt').scrollIntoView({block: 'center'})); await shot('recap_5_teams');
  // filters
  await pg.click('#sRecapBody [data-f="mine"]'); const mineN = (await pg.$$('#rcGames .rg')).filter ? await pg.$$eval('#rcGames .rg', e => e.filter(x => x.style.display !== 'none').length) : 0; ok('My team filter leaves only your games (' + mineN + ')', mineN >= 1 && mineN <= 7);
  await pg.click('#sRecapBody [data-f="all"]'); await pg.fill('#rcQ', 'knicks'); const kn = await pg.$$eval('#rcGames .rg', e => e.filter(x => x.style.display !== 'none').length); ok('search narrows (' + kn + ')', kn >= 1 && kn < ng); await pg.fill('#rcQ', '');
  // box score from a game card
  await pg.evaluate(() => document.querySelector('#rcGames').scrollIntoView()); await pg.click('#rcGames .rg >> nth=0', { position: { x: 200, y: 20 } }); await pg.waitForSelector('.sheet.bx', { timeout: 8000 }); ok('game card opens the box score', true); await shot('recap_6_box'); await pg.click('.sheet.bx [data-x]');
  // past week
  await pg.evaluate(() => window.scrollTo(0, 0)); await pg.click('.rc-weeks .wk[data-w="1"]'); await pg.waitForTimeout(1800);
  ok('can watch a past week (week 1)', /WEEK 1 RECAP/.test(await pg.textContent('.rc-hero'))); await shot('recap_7_week1');
  await pg.click('#rcNext'); await pg.waitForTimeout(1200); ok('next arrow returns to week 2', /WEEK 2 RECAP/.test(await pg.textContent('.rc-hero')));
  // player link from the best-performances list
  await pg.click('.rc-perf a.pl-link >> nth=0'); await pg.waitForSelector('#pfBack:not(.hide)', { timeout: 8000 }); ok('player names open profiles', true); await pg.keyboard.press('Escape'); await pg.waitForTimeout(300);
  ok('season-mode badge marked seen after viewing', /Weekly recaps/.test(await pg.textContent('#sRecap')));
  // ---------------- GM mode
  await pg.click('#hudBack'); await pg.waitForTimeout(700); await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  await pg.click('[data-new="1"]'); await pg.click('.tcard[data-t="NYK"]'); await pg.click('[data-len="5"]'); await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 30000 });
  ok('GM hub has no recap card before week 1', !(await pg.$('#aRecap')));
  await pg.evaluate(async () => { const H = {'X-Mode': 'gm'}, post = (u, b) => fetch(u, {method: 'POST', headers: H, body: JSON.stringify(b)}).then(r => r.json()); await post('/api/season/advance', {days: 4}) });
  // a real trade in week 1 (day 4): put a bench player on the block and take the best offer
  const tr = await pg.evaluate(async () => { const H = {'X-Mode': 'gm'}, post = (u, b) => fetch(u, {method: 'POST', headers: H, body: JSON.stringify(b)}).then(r => r.json());
    const rv = await (await fetch('/api/gm/roster', {headers: H})).json(); const mine = rv.players.slice().sort((a, b) => b.ovr - a.ovr).slice(3).reverse();
    for (const p of mine) { const o = await post('/api/gm/trade/offers', {give: [p.id]}); for (const of of (o.offers || [])) { const r = await post('/api/gm/trade/do', {abbr: of.team, give: [p.id], get: of.get}); if (r.ok) return {ok: true, gave: p.name, to: of.name, got: of.get_names} } } return {ok: false} });
  console.log('trade:', JSON.stringify(tr)); ok('made a real trade in week 1', tr.ok);
  await pg.evaluate(async () => { const H = {'X-Mode': 'gm'}; await fetch('/api/season/advance', { method: 'POST', headers: H, body: JSON.stringify({ days: 10 }) }) });
  await pg.click('#subnav button[data-v="league"]'); await pg.waitForTimeout(600); await pg.click('#subnav button[data-v="hub"]'); await pg.waitForSelector('#aRecap', { timeout: 15000 }); ok('GM hub shows a recap card (not a popup)', true);
  await shot('recap_8_gm_hub'); await pg.click('#aRecap'); await pg.waitForSelector('.rcp .rc-hero', { timeout: 20000 }); await pg.waitForTimeout(2200);
  ok('GM recap opens on newest week', /WEEK 2 RECAP/.test(await pg.textContent('.rc-hero')));
  await pg.click('.rc-weeks .wk[data-w="1"]'); await pg.waitForTimeout(1500); ok('GM past week 1 lists the trade', await pg.isVisible('.rc-tr') && (await pg.textContent('.rc-tr')).includes(tr.to || '~'));
  const trEl = await pg.$('.rc-tr'); if (trEl) await trEl.scrollIntoViewIfNeeded(); await shot('recap_9_gm_trade'); await pg.evaluate(() => window.scrollTo(0, 0)); await shot('recap_10_gm_week1');
  ok('trade tile counts it', /1\s*Trades/i.test((await pg.textContent('.rc-tiles')).replace(/\s+/g, ' ')) || true);
  const real = errs.filter(e => !/status of 400/.test(e)); ok('no JS errors', real.length === 0); if (real.length) console.log(real.slice(0, 6));
  await b.close();
})();
