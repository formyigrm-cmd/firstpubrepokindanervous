// 2K League mod: screenshots of the new league in GM mode (team picker, hub, roster, season standings/leaders, strategy). Needs a server (PORT).
const { chromium } = require('playwright'); const P = process.env.PORT || 8799, S = process.env.SHOTS || '/tmp/shots2k/'; let bad = 0;
(async () => {
  require('fs').mkdirSync(S, { recursive: true });
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1480, height: 1000 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c, i) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (i ? '  ' + i : '')); if (!c) bad++ };
  const shot = async n => { await pg.waitForTimeout(700); await pg.screenshot({ path: S + n + '.png', fullPage: false }) };
  const G = (p, body) => pg.evaluate(([p, body]) => fetch(p, Object.assign({headers: {'X-Mode': 'gm'}}, body ? {method: 'POST', body: JSON.stringify(body)} : {})).then(r => r.json()), [p, body]);
  await pg.goto(`http://localhost:${P}/`); await pg.evaluate(() => fetch('/api/gm/delete', {method: 'POST', headers: {'X-Mode': 'gm'}, body: JSON.stringify({slot: 1})}));
  await pg.reload(); await pg.waitForTimeout(3800); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(3)'); await pg.waitForTimeout(900);
  await pg.click('[data-new="1"]'); await pg.waitForTimeout(600); await shot('k_1_team_picker');
  const cards = (await pg.$$('.tcard')).length; ok('K1 team picker lists all 30 teams', cards === 30, cards);
  await pg.click('.tcard[data-t="LAL"]'); await pg.click('[data-len="5"]'); await pg.click('#wzGo'); await pg.waitForSelector('.hub-hero', { timeout: 40000 });
  await shot('k_2_hub');
  await pg.click('#subnav button[data-v="roster"]'); await pg.waitForTimeout(1500); await shot('k_3_roster');
  const txt = await pg.textContent('body'); ok('K2 Lakers roster shows Jonah Porter', /Jonah Porter/.test(txt));
  await G('/api/season/advance', {days: 40});
  await pg.click('#subnav button[data-v="season"]'); await pg.waitForTimeout(2000); await shot('k_4_season');
  await pg.click('#subnav button[data-v="league"]'); await pg.waitForTimeout(2000); await shot('k_5_league');
  await pg.click('#subnav button[data-v="strategy"]'); await pg.waitForTimeout(2200); await shot('k_6_strategy');
  ok('K3 Strategy tab lists his Lakers with Porter as an option', /Jonah Porter/.test(await pg.textContent('table.rt')));
  const lead = await G('/api/season/leaders?stat=pts'); console.log('LEADERS', JSON.stringify(lead).slice(0, 400));
  ok('K4 no JS errors', errs.length === 0, errs.slice(0, 3).join(' | '));
  await b.close(); console.log(bad ? 'SOME FAIL' : 'ALL PASS');
})();
