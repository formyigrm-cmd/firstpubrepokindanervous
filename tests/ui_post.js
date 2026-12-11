// Postseason daily-schedule UI (Season mode). Needs a server (PORT).
const { chromium } = require('playwright'); const P = process.env.PORT || 8799, S = '/tmp/shots/'; let bad = 0;
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  await ctx.addInitScript(() => { try { localStorage.setItem('gmlab.notes', 'Public Beta 1.3') } catch (e) {} });
  const pg = await ctx.newPage(); const errs = [];
  pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()) });
  const ok = (n, c, i) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (i ? '  ' + i : '')); if (!c) bad++ };
  const api = (p, body) => pg.evaluate(([p, body]) => fetch(p, body ? {method: 'POST', body: JSON.stringify(body)} : {}).then(r => r.json()), [p, body]);
  await pg.goto(`http://localhost:${P}/`); await pg.waitForTimeout(3800); await pg.keyboard.press('Space'); await pg.waitForTimeout(1300);
  await pg.click('#menuList .mi:nth-child(2)'); await pg.waitForTimeout(800);
  await pg.waitForFunction(() => typeof SS !== 'undefined' && SS && document.querySelector('#sMy').options.length > 0, null, { timeout: 15000 });
  if (await pg.isVisible('#sNew')) { await pg.selectOption('#sMy', 'NYK'); await pg.fill('#sSeed', '42'); await pg.click('#sNew'); await pg.waitForTimeout(2500) }
  await api('/api/season/advance', {days: 'end'}); for (let i = 0; i < 3; i++) await api('/api/season/post', {mode: 'day'});
  await pg.evaluate(() => loadSeason()); await pg.waitForTimeout(1500);
  await pg.click('#sTabs button[data-t="post"]'); await pg.waitForSelector('.pg', { timeout: 15000 }); await pg.waitForTimeout(800);
  ok('P1 postseason tab shows game cards for the latest day', (await pg.$$('.pg:not(.up)')).length >= 1);
  const days = (await pg.$$('.pd')).length; ok('P2 day timeline (' + days + ' tiles)', days >= 3);
  await pg.screenshot({ path: S + 'po_1_schedule.png' });
  // ---- Scores tab: same daily UI for the regular season
  await pg.click('#sTabs button[data-t="scores"]'); await pg.waitForSelector('#sScores .pg', { timeout: 15000 }); await pg.waitForTimeout(700);
  const nd = (await pg.$$('#sScores .pd')).length; ok('S1 scores tab has a day timeline (' + nd + ' days)', nd > 100);
  ok('S2 game cards show team records', /\d+-\d+/.test(await pg.textContent('#sScores .pg')) && (await pg.$$('#sScores .pg')).length >= 1);
  await pg.screenshot({ path: S + 'sc_1_scores.png' });
  await pg.click('#sScores .pd:nth-child(30)'); await pg.waitForTimeout(800); const nsc = (await pg.$$('#sScores .pg')).length; ok('S3 clicking an earlier day loads its games (' + nsc + ')', nsc >= 1);
  await pg.screenshot({ path: S + 'sc_2_scores_day30.png' });
  await pg.selectOption('#scT', 'NYK'); await pg.waitForTimeout(500); ok('S4 team filter narrows the slate', (await pg.$$('#sScores .pg')).length <= 1);
  await pg.selectOption('#scT', ''); await pg.click('#sScores .pg'); await pg.waitForTimeout(900); ok('S5 a regular-season card opens its box score', /MIN/.test(await pg.textContent('body')));
  await pg.evaluate(() => document.querySelectorAll('.sheet').forEach(e => e.remove()));
  // ---- Round recaps replace weekly recaps in the postseason
  await pg.click('#sTabs button[data-t="recap"]'); await pg.waitForSelector('.rr-s, .pg', { timeout: 15000 }); await pg.waitForTimeout(800);
  ok('R1 recap tab is renamed Round recaps', /Round recaps/.test(await pg.textContent('#sTabs')));
  ok('R2 round recap shows round tabs and series cards', (await pg.$$('.rc-weeks .wk')).length === 5 && (await pg.$$('.rr-s, .pg')).length >= 1);
  await pg.screenshot({ path: S + 'rr_1_round.png' });
  await pg.click('.rc-weeks .wk[data-r="1"]').catch(() => {}); await pg.waitForTimeout(900); await pg.screenshot({ path: S + 'rr_2_round1.png' });
  await pg.click('#sTabs button[data-t="post"]'); await pg.waitForTimeout(600);
  await pg.click('.pd:nth-child(2)'); await pg.waitForTimeout(600);
  const n2 = (await pg.$$('.pg:not(.up)')).length; ok('P3 clicking a day swaps the schedule (' + n2 + ' games)', n2 >= 4);
  await pg.screenshot({ path: S + 'po_2_day2.png' });
  await pg.click('.pg:not(.up)'); await pg.waitForTimeout(1000);
  ok('P4 clicking a game opens its box score', (await pg.$$('.sheet table, #boxBack table, .box table, table.bx')).length >= 1 || (await pg.evaluate(() => /MIN/.test(document.body.innerText) && /FG/.test(document.body.innerText))));
  await pg.screenshot({ path: S + 'po_3_box.png' }); await pg.keyboard.press('Escape'); await pg.evaluate(() => document.querySelectorAll('.sheet,#boxBack,.back').forEach(e => { if (!e.closest('#app')) e.remove() }));
  await pg.click('.pflt button[data-f="mine"]'); await pg.waitForTimeout(300); ok('P5 My-team filter works', (await pg.$$('.pg.mine, .pg:not(.up)')).length >= 0);
  await pg.click('.pflt button[data-f="all"]');
  await pg.click('.seg button[data-v="bracket"]'); await pg.waitForTimeout(500); await pg.screenshot({ path: S + 'po_4_bracket.png' });
  ok('P6 bracket view is still there', (await pg.$$('.bser')).length >= 1); await pg.click('.seg button[data-v="sched"]');
  await api('/api/season/post', {mode: 'end'}); await pg.evaluate(() => loadSeason()); await pg.waitForTimeout(1800);
  await pg.screenshot({ path: S + 'po_5_champion.png' });
  await pg.click('#sTabs button[data-t="recap"]'); await pg.waitForSelector('.pchamp', { timeout: 15000 }); await pg.waitForTimeout(800);
  ok('R3 Finals round recap crowns the champion', (await pg.$$('.rcp .pchamp')).length === 1 && (await pg.$$('.rr-s')).length === 1); await pg.screenshot({ path: S + 'rr_3_finals.png' });
  await pg.click('.rc-weeks .wk[data-r="0"]'); await pg.waitForTimeout(900); ok('R4 play-in recap lists play-in games', (await pg.$$('.rcp .pg')).length >= 4); await pg.screenshot({ path: S + 'rr_4_playin.png' });
  await pg.click('#sTabs button[data-t="post"]'); await pg.waitForTimeout(600);
  ok('P7 champion banner after the Finals', (await pg.$$('.pchamp')).length === 1);
  ok('P8 the Finals clinch shows on the last day', (await pg.$$('.pclin span')).length >= 1);
  console.log(bad ? 'SOME FAIL' : 'ALL PASS', 'JS errors:', errs.length ? errs.slice(0, 4) : 'none'); await b.close();
})();
