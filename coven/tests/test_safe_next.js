// node tests/test_safe_next.js — checks the return-to allowlist in www/app.js and oldvps/site/coven-chrome.js are
// identical and reject open-redirect shapes.
'use strict';
const fs = require('fs'), path = require('path');
const grab = (f) => { const s = fs.readFileSync(path.join(__dirname, '..', f), 'utf8'); const a = s.indexOf('// safeNext:begin'), b = s.indexOf('// safeNext:end'); if (a < 0 || b < 0) throw new Error('markers missing in ' + f); return s.slice(a, b); };
const A = grab('www/app.js'), B = grab('oldvps/site/coven-chrome.js');
let pass = 0, fail = 0;
const check = (label, got, want) => { const ok = got === want; ok ? pass++ : fail++; console.log((ok ? 'PASS ' : 'FAIL ') + label + ': ' + JSON.stringify(got) + (ok ? '' : ' (want ' + JSON.stringify(want) + ')')); };
check('both copies identical', A === B, true);
const safeNext = new Function(A + '; return safeNext;')();
const ok = ['/', '/index.html', '/portfolios.html', '/recipes/', '/recipes/new/', '/recipes/new/?id=12', '/recipes/sunflower-cocoa-butter-shortbread/',
  '/melos/', '/melos', '/live.html', '/run/abc/report.html', '/data/x.json', '/arcis/', '/about.html', '/portfolios.html?ui=v3',
  '/home', '/home/', '/home/index.html', '/trading', '/trading/', '/trading/index.html'];
for (const u of ok) check('allow ' + u, safeNext(u), u);
const bad = ['', 'https://evil.example/', '//evil.example/', '/\\evil.example', '\\\\evil.example', '/%2F%2Fevil.example', 'javascript:alert(1)',
  ' /portfolios.html', '/portfolios.html ', '/recipes/../coven/', '/recipes/./x', '/coven/', '/coven/#members', '/api/logout', '/auth/discord?next=/x',
  '/recipes//evil.example', '/recipes/\nx', '/recipes/\tx', '/recipes/<x>', '/recipes/"x', "/recipes/'x", '/recipes/x#y', '/recipes/x?a=1#y',
  'portfolios.html', '/portfolios.htm', '/index.html.evil', '/recipes/x?next=https://e', '/' + 'a'.repeat(600), null, undefined, 42, '/melos/\u2028', '/recipes/%0d%0aSet-Cookie:x'];
for (const u of bad) check('reject ' + JSON.stringify(u), safeNext(u), null);
console.log(pass + '/' + (pass + fail) + ' passed'); process.exit(fail ? 1 : 0);
