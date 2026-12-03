const puppeteer = require('puppeteer-core');
const B = 'http://127.0.0.1:8899';
let pass = 0, fail = 0;
const check = (l, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); ok ? pass++ : fail++; console.log((ok ? 'PASS ' : 'FAIL ') + l + ': ' + JSON.stringify(g) + (ok ? '' : ' want ' + JSON.stringify(w))); };
const mode = (m) => fetch(B + '/__mode?m=' + m, { method: 'POST' });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const br = await puppeteer.launch({ executablePath: '/opt/ungoogled-chromium/chrome', headless: true, args: ['--no-sandbox'] });
  const pg = await br.newPage(); await pg.setViewport({ width: 1400, height: 900 });
  const tiles = () => pg.evaluate(() => [...document.querySelectorAll('.home-tiles a.card')].map((a) => ({ title: (a.querySelector('.nm') || {}).textContent, href: a.getAttribute('href'), admin: a.classList.contains('admin'), status: (a.querySelector('.st') || {}).textContent || '' })));
  const navOn = () => pg.evaluate(() => [...document.querySelectorAll('#coven-chrome .cc-nav a.on')].map((a) => a.textContent.trim()));

  await mode('member');
  await pg.goto(B + '/trading/', { waitUntil: 'networkidle0' }); await wait(600);
  check('member: Trading is current', await navOn(), ['Trading']);
  const t = await tiles();
  check('member: no admin tiles', t.filter((x) => x.admin).length, 0);
  check('member: core hrefs present', ['/portfolios.html','/portfolios.html#strategy-panel','/portfolios.html#leaderboard','/index.html','/live.html','/health.html','/analytics.html','/research.html','/about.html','/coven/#paper'].every((u) => t.some((x) => x.href === u)), true);
  check('member: no backtests tile', t.some((x) => x.href === '/coven/#backtest'), false);
  check('member: paper balance on Portfolios', (t.find((x) => x.title === 'Portfolios') || {}).status, 'Paper account · $123.45');
  await pg.screenshot({ path: '/workspace/coven/shots/33-trading-member.png' });

  await mode('admin');
  await pg.goto(B + '/trading/', { waitUntil: 'networkidle0' }); await wait(600);
  const t2 = await tiles();
  check('admin: backtests tile', (t2.find((x) => x.title === 'Backtests') || {}).href, '/coven/#backtest');
  await pg.screenshot({ path: '/workspace/coven/shots/34-trading-admin.png' });

  await br.close();
  console.log(pass + '/' + (pass + fail) + ' passed'); process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
