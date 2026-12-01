const puppeteer = require('puppeteer-core');
const B = 'http://127.0.0.1:8899';
let pass = 0, fail = 0;
const check = (l, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); ok ? pass++ : fail++; console.log((ok ? 'PASS ' : 'FAIL ') + l + ': ' + JSON.stringify(g) + (ok ? '' : ' want ' + JSON.stringify(w))); };
const mode = (m) => fetch(B + '/__mode?m=' + m, { method: 'POST' });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const br = await puppeteer.launch({ executablePath: '/opt/ungoogled-chromium/chrome', headless: true, args: ['--no-sandbox'] });
  const pg = await br.newPage(); await pg.setViewport({ width: 1400, height: 900 });
  const csp = [];
  pg.on('console', (m) => { if (/Content Security Policy|Refused/i.test(m.text()) && !/frame-ancestors.*ignored when delivered via a <meta>/.test(m.text())) csp.push(m.text()); });
  const tiles = () => pg.evaluate(() => [...document.querySelectorAll('#home-tiles a.card')].map((a) => ({
    title: (a.querySelector('.nm') || {}).textContent, href: a.getAttribute('href'),
    status: (a.querySelector('.st') || {}).textContent || '', admin: a.classList.contains('admin'),
  })));
  const who = () => pg.evaluate(() => ({
    title: document.querySelector('h1').textContent,
    html: /<b>/.test(document.getElementById('home-who').innerHTML + document.getElementById('home-tiles').innerHTML),
    navOn: [...document.querySelectorAll('#coven-chrome .cc-nav a.on')].map((a) => a.textContent.trim()),
  }));

  await mode('member');
  await pg.goto(B + '/home/', { waitUntil: 'networkidle0' }); await wait(600);
  const w = await who();
  check('member home: greeting uses display name, escaped', w.title, 'Welcome, Test <b>Member</b>');
  check('member home: no markup injected', w.html, false);
  check('member home: Home is current in the shared nav', w.navOn, ['Home']);
  const t = await tiles();
  check('member home: 5 member tiles, no admin tiles', [t.length, t.filter((x) => x.admin).length], [5, 0]);
  check('member home: tile targets', t.map((x) => x.href), [
    '/coven/#bot', '/trading/',
    '/recipes/sunflower-cocoa-butter-shortbread/', '/melos/', '/coven/#account',
  ]);
  check('member home: paper balance on Trading tile', t.find((x) => x.title === 'Trading').status, 'Paper account · $123.45');
  check('member home: latest recipe', t.find((x) => x.title === 'Recipes').status, 'Latest: Sunflower shortbread');
  await pg.screenshot({ path: '/workspace/coven/shots/28-home-member.png' });

  await mode('nopaper');
  await pg.goto(B + '/home/', { waitUntil: 'networkidle0' }); await wait(600);
  const t2 = await tiles();
  check('nopaper: Trading tile prompts to create an account', t2.find((x) => x.title === 'Trading').status.includes('No paper account'), true);
  check('nopaper: recipes still show latest public recipe', t2.find((x) => x.title === 'Recipes').status, 'Latest: Sunflower shortbread');

  await mode('admin');
  await pg.goto(B + '/home/', { waitUntil: 'networkidle0' }); await wait(600);
  const t3 = await tiles();
  const admin = t3.filter((x) => x.admin);
  check('admin home: extra admin tiles', admin.map((x) => [x.title, x.href]), [
    ['Admin console', '/coven/'], ['Members', '/coven/#members'], ['Models', '/coven/#models'],
  ]);
  check('admin home: member tiles still present', t3.length, 8);
  await pg.screenshot({ path: '/workspace/coven/shots/29-home-admin.png' });

  check('no CSP violations', csp, []);
  await br.close();
  console.log(pass + '/' + (pass + fail) + ' passed'); process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
