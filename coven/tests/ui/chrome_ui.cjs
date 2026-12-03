const puppeteer = require('puppeteer-core');
const B = 'http://127.0.0.1:8899';
let pass = 0, fail = 0;
const check = (l, g, w) => { const ok = JSON.stringify(g) === JSON.stringify(w); ok ? pass++ : fail++; console.log((ok ? 'PASS ' : 'FAIL ') + l + ': ' + JSON.stringify(g) + (ok ? '' : ' want ' + JSON.stringify(w))); };
const mode = (m) => fetch(B + '/__mode?m=' + m, { method: 'POST' });
const NAV = ['Home', 'Chat', 'Trading', 'Recipes', 'Melos'];
(async () => {
  const br = await puppeteer.launch({ executablePath: '/opt/ungoogled-chromium/chrome', headless: true, args: ['--no-sandbox'] });
  const pg = await br.newPage(); await pg.setViewport({ width: 1400, height: 900 });
  const csp = []; const errs = [];
  pg.on('console', (m) => { const t = m.text(); if (/Content Security Policy|Refused/i.test(t) && !/frame-ancestors.*ignored when delivered via a <meta>/.test(t)) csp.push(t); if (m.type() === 'error' && /hydrat|Minified React/i.test(t)) errs.push(t); });
  pg.on('pageerror', (e) => errs.push(String(e)));
  const chrome = () => pg.evaluate(() => {
    const h = document.getElementById('coven-chrome');
    if (!h) return null;
    const sess = h.querySelector('.cc-session');
    const nav = h.querySelector('nav.cc-nav');
    return {
      text: h.textContent.replace(/\s+/g, ' ').trim(),
      sessionText: sess ? sess.textContent.replace(/\s+/g, ' ').trim() : '',
      float: h.classList.contains('cc-float'),
      covenbar: h.classList.contains('cc-covenbar'),
      inHeader: !!h.closest('header'),
      links: [...(sess ? sess.querySelectorAll('a') : [])].map((a) => a.getAttribute('href')),
      nav: nav ? [...nav.querySelectorAll('a')].map((a) => a.textContent.trim()) : [],
      navOn: nav ? [...nav.querySelectorAll('a.on')].map((a) => a.textContent.trim()) : [],
      html: /<b>/.test(h.innerHTML),
      oldNavHidden: getComputedStyle(document.querySelector('header > nav:not(.cc-nav)') || document.createElement('nav')).display === 'none',
    };
  });
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  await mode('member');
  await pg.goto(B + '/portfolios.html', { waitUntil: 'networkidle0' }); await wait(500);
  let c = await chrome();
  check('portfolios: chrome in header', c && c.inHeader, true);
  check('portfolios: signed-in name, escaped', c && c.sessionText.startsWith('Signed in as Test <b>Member</b>'), true);
  check('portfolios: no markup injected', c && c.html, false);
  check('portfolios: sign out + account, no create link (portfolios has its own button)', c && c.links, ['/coven/#account']);
  check('portfolios: shared nav labels', c && c.nav, NAV);
  check('portfolios: Trading is current', c && c.navOn, ['Trading']);
  check('portfolios: old header nav hidden', c && c.oldNavHidden, true);
  await pg.screenshot({ path: '/workspace/coven/shots/30-nav-portfolios.png' });
  await pg.click('#coven-chrome .cc-session button'); await wait(1200);
  const log = await (await fetch(B + '/__log')).json();
  check('sign out: coven logout with console csrf then community logout', log.slice(-2), [['POST', '/coven/api/logout', 'CSRFV'], ['POST', '/api/logout', 'CSRFC']]);
  c = await chrome();
  check('after sign out: Sign in link back to portfolios', c && c.links, ['/coven/?next=%2Fportfolios.html']);
  check('after sign out: nav still present', c && c.nav, NAV);
  await pg.screenshot({ path: 'shot-portfolios-anon.png' });

  await mode('nopaper');
  await pg.goto(B + '/recipes/', { waitUntil: 'networkidle0' }); await wait(500);
  c = await chrome();
  check('recipes index: chrome loaded via recipes-app.js', c && c.inHeader, true);
  check('recipes: create-paper-account link when no paper account', c && c.links, ['/portfolios.html', '/coven/#account']);
  check('recipes: Recipes is current', c && c.navOn, ['Recipes']);
  await pg.screenshot({ path: '/workspace/coven/shots/31-nav-recipes.png' });
  await pg.goto(B + '/recipes/new/?id=12', { waitUntil: 'networkidle0' }); await wait(500);
  const t = await pg.evaluate(() => (document.getElementById('coven-login-btn') || {}).textContent || '');
  check('recipes/new: coven member without paper account pointed at Portfolios', /Create your paper account on Portfolios/.test(t), true);
  await mode('anon');
  await pg.goto(B + '/recipes/new/?id=12', { waitUntil: 'networkidle0' }); await wait(500);
  const href = await pg.evaluate(() => { const a = document.getElementById('coven-login-btn'); return a && a.getAttribute('href'); });
  check('recipes/new: Sign in with coven returns to the same form', href, '/coven/?next=%2Frecipes%2Fnew%2F%3Fid%3D12');
  c = await chrome(); check('recipes/new anon chrome sign-in link', c && c.links, ['/coven/?next=%2Frecipes%2Fnew%2F%3Fid%3D12']);
  await pg.screenshot({ path: 'shot-recipes-new-anon.png' });
  const sub = '/recipes/sunflower-cocoa-butter-shortbread/';
  if (sub) { await mode('member'); await pg.goto(B + sub, { waitUntil: 'networkidle0' }); await wait(500); c = await chrome(); check('recipe page: chrome present', c && c.sessionText.startsWith('Signed in as'), true); }

  await mode('member');
  errs.length = 0;
  await pg.goto(B + '/melos/', { waitUntil: 'networkidle0' }); await wait(2500);
  c = await chrome();
  check('melos: floating chrome', c && c.float, true);
  check('melos: signed-in name', c && c.sessionText.startsWith('Signed in as'), true);
  check('melos: Melos is current', c && c.navOn, ['Melos']);
  const gen = await pg.evaluate(() => { const b = [...document.querySelectorAll('button')].find((x) => /Generate from engine/.test(x.textContent)); return b ? !b.disabled : null; });
  check('melos: app still hydrated (Generate button state from SPA)', gen !== null, true);
  check('melos: no hydration errors', errs, []);
  await pg.screenshot({ path: '/workspace/coven/shots/32-nav-melos.png' });

  await mode('member');
  await pg.goto(B + '/live.html', { waitUntil: 'networkidle0' }); await wait(500);
  c = await chrome();
  check('live: shared nav present, Trading current, old nav hidden', !!(c && c.inHeader && c.navOn[0] === 'Trading' && c.oldNavHidden), true);

  await mode('admin');
  await pg.goto(B + '/coven/', { waitUntil: 'networkidle0' }); await wait(500);
  c = await chrome();
  check('coven: nav bar is a covenbar, not in the header', !!(c && c.covenbar && !c.inHeader), true);
  check('coven: session cluster omitted (console has its own)', c && c.links, []);
  check('coven: shared nav labels', c && c.nav, NAV);

  check('no CSP violations', csp, []);
  await br.close();
  console.log(pass + '/' + (pass + fail) + ' passed'); process.exit(fail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
