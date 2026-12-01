const puppeteer = require('puppeteer-core'); const fs = require('fs');
const B = 'http://127.0.0.1:8070';
const pw0 = fs.readFileSync('' + (process.env.COVEN_ROOT || '/tmp/p4/croot') + '/secrets/test_nextadm-initial.txt', 'utf8').split('\n').find((l) => l.startsWith('password: ')).slice(10);
const pw1 = 'Next-test-' + require('crypto').randomBytes(8).toString('hex');
let pass = 0, fail = 0;
const check = (l, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); ok ? pass++ : fail++; console.log((ok ? 'PASS ' : 'FAIL ') + l + ': ' + JSON.stringify(g) + (ok ? '' : ' want ' + JSON.stringify(w))); };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const br = await puppeteer.launch({ executablePath: '/opt/ungoogled-chromium/chrome', headless: true, args: ['--no-sandbox'] });
  const pg = await br.newPage();
  const csp = []; pg.on('console', (m) => { if (/Content Security Policy|Refused/i.test(m.text())) csp.push(m.text()); });
  await pg.goto(B + '/coven/?next=%2Fportfolios.html', { waitUntil: 'networkidle0' });
  check('login hint shows return target', await pg.$eval('#login-next', (e) => !e.hidden && e.textContent), 'After signing in you go back to /portfolios.html');
  await pg.type('#f-login input[name=username]', 'test_nextadm'); await pg.type('#f-login input[name=password]', pw0);
  await pg.click('#f-login button[type=submit]'); await wait(800);
  check('first sign-in goes to change password (no redirect yet)', [new URL(pg.url()).pathname, await pg.$eval('#v-change', (e) => !e.hidden)], ['/coven/', true]);
  await pg.type('#f-change input[name=current]', pw0); await pg.type('#f-change input[name=new]', pw1); await pg.type('#f-change input[name=new2]', pw1);
  await pg.click('#f-change button[type=submit]'); await wait(1000);
  if (await pg.$eval('#v-totp', (e) => !e.hidden)) { await pg.click('#totp-later'); }
  await pg.waitForFunction(() => location.pathname !== '/coven/', { timeout: 8000 }).catch(() => {});
  check('after full sign-in: returned to /portfolios.html', new URL(pg.url()).pathname + new URL(pg.url()).search, '/portfolios.html');
  const cookies = await pg.cookies(B);
  check('site cookie present at redirect', cookies.some((c) => c.name === '__Host-coven_sso'), true);
  // already signed in: immediate return
  await pg.goto(B + '/coven/?next=%2Frecipes%2Fnew%2F%3Fid%3D3', { waitUntil: 'networkidle0' }); await wait(500);
  check('already signed in: straight back', new URL(pg.url()).pathname + new URL(pg.url()).search, '/recipes/new/?id=3');
  for (const bad of ['https://evil.example/', '//evil.example/', '/\\evil.example', '/coven/#members', 'javascript:alert(1)', '/recipes/../coven/']) {
    await pg.goto(B + '/coven/?next=' + encodeURIComponent(bad), { waitUntil: 'networkidle0' }); await wait(700);
    check('unsafe next ignored: ' + bad, [new URL(pg.url()).host, new URL(pg.url()).pathname], ['127.0.0.1:8070', '/coven/']);
  }
  check('no CSP violations', csp, []);
  await br.close(); console.log(pass + '/' + (pass + fail) + ' passed'); process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
