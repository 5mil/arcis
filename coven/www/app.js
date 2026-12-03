// Coven console front end. CSP-clean: no inline scripts/styles, DOM built with textContent only.
'use strict';
(function () {
  const $ = (s) => document.querySelector(s);
  let csrf = '';
  let me = null;
  let current = location.hash.slice(1) || 'sys';
  let timer = null;
  let isMember = false;

  function h(tag, attrs, ...kids) {
    const ns = ['svg', 'polyline'].includes(tag) ? 'http://www.w3.org/2000/svg' : null;
    const el = ns ? document.createElementNS(ns, tag) : document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'on') for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
      else if (k === 'class') el.setAttribute('class', v);
      else el.setAttribute(k, v === true ? '' : String(v));
    }
    for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    return el;
  }
  const status = (msg, ok) => { const s = $('#status'); s.textContent = msg || ''; s.className = ok ? 'pos' : ''; };
  const gb = (b) => (b / 1e9).toFixed(1) + ' GB';
  const badge = (txt, cls) => h('span', { class: 'badge ' + cls }, txt);

  async function api(path, body) {
    const opt = { method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin', headers: {} };
    if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.headers['X-Coven-CSRF'] = csrf; opt.body = JSON.stringify(body); }
    const r = await fetch('/coven/api/' + path, opt);
    let j = null; try { j = await r.json(); } catch (e) { j = { error: 'bad response' }; }
    if (r.status === 401 && path !== 'login' && path !== 'me') { await boot(); throw new Error('signed out'); }
    if (!r.ok) { const e = new Error((j && j.error) || ('HTTP ' + r.status)); e.status = r.status; throw e; }
    return j;
  }
  function confirmBox(text) {
    return new Promise((res) => {
      const d = $('#confirm'); $('#confirm-text').textContent = text;
      d.returnValue = ''; d.showModal();
      d.addEventListener('close', () => res(d.returnValue === 'ok'), { once: true });
    });
  }
  // Run an action; risky ones ask first and send confirm:true.
  async function act(path, body, confirmText) {
    if (confirmText) { if (!(await confirmBox(confirmText))) return null; body = Object.assign({}, body, { confirm: true }); }
    status('working…');
    try { const j = await api(path, body); status('done: ' + path, true); return j; }
    catch (e) { status(path + ': ' + e.message); return null; }
  }

  // safeNext:begin (same function in coven www/app.js; keep both identical)
  // Only same-origin relative paths to known site sections: no scheme, host, '//' or '\', no dot segments,
  // plain characters only. Anything else returns null (the caller falls back to a fixed page).
  function safeNext(raw) {
    if (typeof raw !== 'string' || raw.length === 0 || raw.length > 512) return null;
    if (!/^\/[A-Za-z0-9._~\/-]*(\?[A-Za-z0-9._~=&%+-]*)?$/.test(raw)) return null;
    const q = raw.indexOf('?');
    const path = q < 0 ? raw : raw.slice(0, q);
    if (path.indexOf('//') >= 0) return null;
    if (path.split('/').some((s) => s === '.' || s === '..')) return null;
    const EXACT = ['/', '/index.html', '/portfolios.html', '/live.html', '/health.html', '/analytics.html',
      '/research.html', '/about.html', '/recipes', '/melos', '/arcis', '/home', '/home/', '/trading', '/trading/'];
    const PREFIX = ['/recipes/', '/melos/', '/arcis/', '/run/', '/data/', '/home/', '/trading/'];
    if (EXACT.indexOf(path) < 0 && !PREFIX.some((p) => path.startsWith(p))) return null;
    return raw;
  }
  // safeNext:end
  // Return-to after sign-in: /coven/?next=/portfolios.html (set by the members-only gate and the site chrome).
  // Read once at load; only safeNext() paths are ever followed, so there is no open redirect.
  const nextUrl = safeNext(new URLSearchParams(location.search).get('next') || '');
  async function goNext() {
    if (!nextUrl) return false;
    try { await api('sso/refresh', {}); } catch (e) { return false; }
    location.replace(nextUrl);
    return true;
  }

  function show(view) { for (const v of ['login', 'change', 'totp', 'app']) $('#v-' + v).hidden = v !== view; }

  async function boot() {
    try { me = await api('me'); } catch (e) { me = null; }
    $('#logout').hidden = !me; $('#nav').hidden = !(me && me.stage === 'full');
    $('#who').textContent = me ? me.user : '';
    if (!me) {
      updateModelBar(null);
      const wrap = $('#login-code-wrap');
      if (wrap) wrap.hidden = true;
      const code = document.querySelector('#f-login input[name="code"]');
      if (code) { code.required = false; code.value = ''; }
      const nh = $('#login-next');
      if (nh) { nh.hidden = !nextUrl; nh.textContent = nextUrl ? 'After signing in you go back to ' + nextUrl : ''; }
      return show('login');
    }
    csrf = me.csrf;
    isMember = me.role === 'member';
    const ban = $('#banner');
    if (ban) {
      ban.textContent = isMember ? 'COVEN · members console · Arcis bot, Melos and read-only paper desks · paper trading only, no wallets or live orders'
        : 'COVEN MODE · admin only · every action is audited · paper trading only, no wallets or live orders';
      ban.classList.toggle('members', isMember);
    }
    document.title = isMember ? 'Coven \u00b7 members' : 'Coven \u00b7 Arcis admin console';
    if (me.stage === 'full') startModelBar(); else updateModelBar(null);
    $('#who').textContent = (me.display ? me.display + ' (' + me.user + ')' : me.user) + (isMember ? ' \u00b7 member' : '');
    if (isMember && !MEMBER_PANELS.some(([id]) => id === current)) current = 'bot';
    if (me.stage === 'change_password') return show('change');
    if (me.stage === 'enroll_totp') return startTotp();
    if (await goNext()) return;
    // Members who open /coven/ with no ?next= and no hash land on the site home.
    // A hash (e.g. #bot, #account) keeps them in the members console. Admins stay here.
    if (isMember && me.stage === 'full' && !location.hash) {
      location.replace('/home/');
      return;
    }
    show('app'); buildNav(); render();
    ssoRefresh();
  }
  // Site-wide sign-in (__Host-coven_sso, 12 h): re-issued from a live full console session once per page load
  // and every 30 min while the console is open, so portfolios/recipes stay signed in alongside the console.
  let ssoTimer = null;
  function ssoRefresh() {
    api('sso/refresh', {}).catch(() => {});
    if (!ssoTimer) ssoTimer = setInterval(() => { if (me && me.stage === 'full') api('sso/refresh', {}).catch(() => {}); }, 30 * 60 * 1000);
  }
  // Community app (portfolios, stratpicker, recipes) on the same origin; it trusts the coven site cookie.
  async function community(path, body) {
    const opt = { method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin', cache: 'no-store', headers: {} };
    if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.headers['X-CSRF-Token'] = community.csrf || ''; opt.body = JSON.stringify(body); }
    const r = await fetch(path, opt);
    let j = null; try { j = await r.json(); } catch (e) { j = { error: 'community app unavailable' }; }
    if (!r.ok) throw new Error((j && j.error) || ('HTTP ' + r.status));
    return j;
  }
  async function siteLogins() {
    const box = h('div', { class: 'card' }, h('p', { class: 'sub' }, 'Checking site sign-in\u2026'));
    (async () => {
      let s;
      try { await api('sso/refresh', {}); s = await community('/api/coven/status'); }
      catch (e) { box.replaceChildren(h('p', { class: 'sub' }, 'Site sign-in status unavailable: ' + e.message)); return; }
      community.csrf = s.csrf || '';
      if (!s.signed_in) { box.replaceChildren(h('p', {}, 'Status: ', badge('not signed in to the site', 'b-off'), ' \u00b7 sign out and back in to the console to refresh it.')); return; }
      const kids = [h('p', {}, 'Your coven login also signs you in to ', h('a', { href: '/portfolios.html' }, 'Portfolios'), ' and ', h('a', { href: '/recipes/' }, 'Recipes'),
        ' on www.fizz.beer for 12 hours. Signing out here signs you out there too. Paper trading only.')];
      if (s.paper_account) {
        kids.push(h('p', {}, 'Paper account: ', badge(s.account_kind === 'linked' ? 'your Discord paper account' : 'coven paper account', 'b-on'), ' ', h('a', { href: '/portfolios.html' }, 'Open portfolios')));
      } else {
        const mk = h('button', {}, 'Create my paper account');
        mk.addEventListener('click', async () => {
          if (!(await confirmBox('Create a fresh paper account for ' + s.user + ' with $100 virtual USD? If you already trade on the site with Discord, connect Discord instead to keep that portfolio.'))) return;
          try { await community('/api/coven/account', {}); status('paper account created', true); render(); } catch (e) { status(e.message); }
        });
        kids.push(h('p', {}, 'Paper account: ', badge('none yet', 'b-off')), mk);
      }
      if (s.discord_linked) {
        const un = h('button', { class: 'danger' }, 'Disconnect Discord');
        un.addEventListener('click', async () => {
          if (!(await confirmBox('Disconnect Discord (' + (s.discord_username || '') + ')? Your coven login will stop using that paper account; nothing is deleted.'))) return;
          try { await community('/api/coven/unlink', {}); status('Discord disconnected', true); render(); } catch (e) { status(e.message); }
        });
        kids.push(h('p', {}, 'Discord: ', badge('connected', 'b-on'), ' ', s.discord_username || ''), un);
      } else {
        kids.push(h('p', {}, 'Discord: ', badge('not connected', 'b-off'), ' \u00b7 connect it to use the paper portfolio you already have from Discord sign-in.'),
          h('a', { class: 'btn', href: '/auth/discord/link?next=coven' }, 'Connect Discord'));
      }
      box.replaceChildren(...kids);
    })();
    return box;
  }

  $('#f-login').addEventListener('submit', async (ev) => {
    ev.preventDefault(); const f = ev.target;
    try {
      await api('login', { username: f.username.value.trim(), password: f.password.value, code: f.code.value.trim() });
      f.password.value = ''; f.code.value = ''; status(''); await boot();
    } catch (e) {
      if (e.message === 'authenticator code required') {
        $('#login-code-wrap').hidden = false;
        f.code.required = true;
        f.code.focus();
      }
      status(e.message);
    }
  });
  $('#f-change').addEventListener('submit', async (ev) => {
    ev.preventDefault(); const f = ev.target;
    if (f.new.value !== f.new2.value) return status('the two new passwords differ');
    try { await api('password', { current: f.current.value, new: f.new.value }); f.reset(); status('password changed', true); await boot(); }
    catch (e) { status(e.message); }
  });
  async function startTotp() {
    show('totp');
    const later = $('#totp-later');
    later.hidden = !(me && me.totp_optional);
    try {
      const j = await api('totp/setup');
      $('#totp-secret').textContent = j.secret.replace(/(.{4})/g, '$1 ').trim();
      if (window.qrcode) { const q = window.qrcode(0, 'M'); q.addData(j.uri); q.make(); $('#qr').src = q.createDataURL(6, 2); }
    } catch (e) { status(e.message); }
  }
  $('#f-totp').addEventListener('submit', async (ev) => {
    ev.preventDefault(); const f = ev.target;
    try { await api('totp/confirm', { code: f.code.value.trim() }); f.reset(); status('authenticator enrolled', true); await boot(); }
    catch (e) { status(e.message); }
  });
  $('#totp-later').addEventListener('click', async () => {
    try { await api('totp/skip', {}); status('authenticator skipped; you can enroll later in Account', true); await boot(); }
    catch (e) { status(e.message); }
  });
  $('#logout').addEventListener('click', async () => { try { await api('logout', {}); } catch (e) {} csrf = ''; status('signed out', true); boot(); });

  const PANELS = [
    ['sys', 'System'], ['monitoring', 'Monitoring'], ['models', 'Models'], ['engine', 'Engine + Melos'], ['tunnel', 'Tunnel'],
    ['paper', 'Paper desks'], ['backtest', 'Backtests'], ['whisper', 'Whisper'], ['logs', 'Logs'], ['audit', 'Audit'],
    ['improve', 'Improve'],
    ['#', 'Workbenches'], ['wb-psc', 'PSC'], ['wb-vv', 'Varicose veins'], ['bot', 'Arcis bot'], ['members', 'Members'], ['account', 'Account'],
  ];
  // Members console: only these (the server enforces the same allowlist and answers 403 elsewhere).
  const MEMBER_PANELS = [['home', 'Home'], ['bot', 'Arcis bot'], ['melos', 'Melos'], ['paper', 'Paper desks'], ['account', 'Account']];
  function buildNav() {
    const n = $('#nav'); n.replaceChildren();
    for (const [id, label] of (isMember ? MEMBER_PANELS : PANELS)) {
      if (id === '#') { n.append(h('span', { class: 'nav-group' }, label)); continue; }
      n.append(h('a', { class: id === current ? 'on' : '', href: '#' + id, on: { click: (e) => { e.preventDefault(); current = id; location.hash = id; buildNav(); render(); } } }, label));
    }
  }
  window.addEventListener('hashchange', () => { const id = location.hash.slice(1); if (id && id !== current) { current = (isMember && !MEMBER_PANELS.some(([k]) => k === id)) ? 'bot' : id; buildNav(); render(); } });

  async function render() {
    clearInterval(timer); timer = null;
    if (wbUnmount && !current.startsWith('wb-')) { try { wbUnmount(); } catch (e) {} wbUnmount = null; }
    if (researchPoll && !current.startsWith('wb-')) { clearInterval(researchPoll); researchPoll = null; }
    botTimers.forEach((t) => clearInterval(t)); botTimers.clear();
    // fresh container per render: a slower, superseded render writes into a detached node (no flicker/race)
    const p = h('div', {}); $('#panel').replaceChildren(p); p.replaceChildren(h('p', { class: 'mu' }, 'loading…'));
    const fn = isMember ? (MEMBER_PANELS.some(([k]) => k === current) ? RENDER[current] : RENDER.bot) : (RENDER[current] || RENDER.sys);
    try { await fn(p); }
    catch (e) { p.replaceChildren(h('p', { class: 'neg' }, e.message)); }
  }
  const refreshBtn = () => h('button', { class: 'ghost small', on: { click: render } }, 'Refresh');

  function spark(values) {
    const w = 300, hgt = 70; if (!values.length) return h('p', { class: 'mu' }, 'no data yet');
    const mx = Math.max(...values, 1e-9), mn = Math.min(...values, 0);
    const pts = values.map((v, i) => (i * w / Math.max(values.length - 1, 1)).toFixed(1) + ',' + (hgt - 4 - (v - mn) / (mx - mn || 1) * (hgt - 8)).toFixed(1)).join(' ');
    return h('svg', { class: 'spark', viewBox: `0 0 ${w} ${hgt}`, preserveAspectRatio: 'none' }, h('polyline', { points: pts }));
  }
  async function promRange(q, mins) {
    const j = await api('metrics/range?q=' + encodeURIComponent(q) + '&mins=' + mins);
    const r = j.data && j.data.result && j.data.result[0];
    return r ? r.values.map((v) => parseFloat(v[1])) : [];
  }

  const RENDER = {
    async home(p) {
      const j = await api('home');
      const svc = (id, title, text) => h('div', { class: 'card' }, h('h3', {}, title), h('p', { class: 'sub' }, text),
        h('a', { href: '#' + id, on: { click: (e) => { e.preventDefault(); current = id; location.hash = id; buildNav(); render(); } } }, 'Open ' + title + ' \u2192'));
      p.replaceChildren(h('h1', {}, 'Welcome to the Coven' + (me.display ? ', ' + me.display : '')),
        h('p', { class: 'sub' }, 'Your members console: the Arcis assistant on our own open models, Melos music and the paper trading desks (read only).'),
        h('p', {}, h('a', { class: 'btn', href: '/home/' }, 'Open the site home'), ' ', h('a', { class: 'btn', href: '/trading/' }, 'Open Trading')),
        h('div', { class: 'svc' },
          svc('bot', 'Arcis bot', 'Chat with any of our local models. Memory, routines, background helpers, file uploads and voice input are private to your account.'),
          svc('melos', 'Melos', 'The Melos music studio and live room.'),
          svc('paper', 'Paper desks', 'Strategy ledgers from the paper desks. Paper only: nothing here can trade.'),
          svc('account', 'Account', 'Change your password, turn the authenticator on or off.')),
        h('p', { class: 'mu wb-sm' }, 'Not included for members: ' + ((j && j.not_included) || []).join(', ') + '.'));
    },
    async melos(p) {
      p.replaceChildren(h('h1', {}, 'Melos'),
        h('p', { class: 'sub' }, 'Melos is the music module of the Arcis engine. It opens in its own tab (the console does not allow embedded frames).'),
        h('div', { class: 'svc' }, h('div', { class: 'card' }, h('h3', {}, 'Melos studio'), h('p', { class: 'sub' }, 'Listen, watch the live room and play with the performers.'),
          h('a', { href: '/melos/', target: '_blank', rel: 'noopener noreferrer' }, 'Open Melos \u2197'))));
    },
    async members(p) {
      const j = await api('members');
      const once = h('div', {});
      // One-time password: a modal <dialog> outside #panel, so re-renders of this view cannot wipe it.
      // It stays open until the admin clicks "I've saved it" (Escape is ignored).
      const showPw = (r, what) => {
        const d = $('#pwonce');
        if (!r || !r.initial_password) { status(what + ': the server did not return a password; use Reset password'); return; }
        $('#pwonce-title').textContent = what;
        $('#pwonce-who').textContent = 'Member: ' + r.user;
        const v = $('#pwonce-val'); v.value = r.initial_password; $('#pwonce-msg').textContent = '';
        $('#pwonce-copy').onclick = async () => { try { await navigator.clipboard.writeText(v.value); $('#pwonce-msg').textContent = 'copied'; } catch (e) { v.focus(); v.select(); $('#pwonce-msg').textContent = 'copy blocked by the browser: the text is selected, copy it manually'; } };
        $('#pwonce-done').onclick = () => { v.value = ''; d.close(); };
        d.oncancel = (ev) => ev.preventDefault();
        if (!d.open) d.showModal();
        v.focus(); v.select();
      };
      const add = h('form', { class: 'mem-add' });
      add.append(h('label', {}, 'Username', h('input', { name: 'user', required: true, maxlength: '31', pattern: '[A-Za-z0-9_][A-Za-z0-9_.\\-]{0,30}', autocomplete: 'off' })),
        h('label', {}, 'Display name', h('input', { name: 'display', maxlength: '48', autocomplete: 'off' })),
        h('label', { class: 'chk' }, h('input', { name: 'req', type: 'checkbox' }), 'Require authenticator'),
        h('button', { type: 'submit' }, 'Add member'));
      add.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const r = await act('members/add', { user: add.user.value.trim(), display: add.display.value.trim(), require_totp: add.req.checked });
        if (r) { add.reset(); showPw(r, 'Initial password'); RENDER.members(p); }
      });
      const upd = async (u, body) => { const r = await act('members/update', Object.assign({ user: u.user }, body)); if (r) RENDER.members(p); };
      const rows = j.accounts.map((u) => {
        const st = [u.enabled ? badge('enabled', 'b-on') : badge('disabled', 'b-off'), ' ', u.must_change ? badge('must change pw', 'b-warn') : ''];
        const totp = [badge(u.has_totp ? 'enrolled' : 'not enrolled', u.has_totp ? 'b-on' : 'b-off'), ' ', u.totp_required ? badge('required', 'b-warn') : h('span', { class: 'mu wb-sm' }, 'optional')];
        if (!u.manageable) return h('tr', {}, h('td', {}, u.user), h('td', {}, u.display || ''), h('td', {}, badge('admin', 'b-big')), h('td', {}, st), h('td', {}, totp), h('td', {}, String(u.sessions)),
          h('td', { class: 'mu wb-sm' }, 'admin accounts: coven-admin.sh on the server'));
        const disp = h('input', { class: 'mem-disp', value: u.display || '', maxlength: '48', 'aria-label': 'display name of ' + u.user });
        const acts = h('div', { class: 'row' },
          h('button', { class: 'small ghost', on: { click: () => upd(u, { display: disp.value.trim() }) } }, 'Save name'),
          h('button', { class: 'small', on: { click: () => upd(u, { enabled: !u.enabled }) } }, u.enabled ? 'Disable' : 'Enable'),
          h('button', { class: 'small', on: { click: () => upd(u, { require_totp: !u.totp_required }) } }, u.totp_required ? 'Make TOTP optional' : 'Require TOTP'),
          h('button', { class: 'small', on: { click: async () => { const r = await act('members/reset-password', { user: u.user }, `Reset ${u.user}'s password? Their sessions end and a new one-time password is shown here once.`); if (r) { showPw(r, 'New password'); RENDER.members(p); } } } }, 'Reset password'),
          h('button', { class: 'small', disabled: !u.has_totp, on: { click: async () => { if (await act('members/reset-totp', { user: u.user }, `Clear ${u.user}'s authenticator? Their sessions end.`)) RENDER.members(p); } } }, 'Reset TOTP'),
          h('button', { class: 'small danger', on: { click: async () => { const r = await act('members/delete', { user: u.user }, `Delete member ${u.user}? This removes the login and deletes their Arcis bot data (chats, memory, routines, helpers, uploads). It cannot be undone.`); if (r) { RENDER.members(p); status('deleted ' + u.user, true); } } } }, 'Delete'));
        return h('tr', {}, h('td', {}, u.user), h('td', {}, disp), h('td', {}, badge('member', 'b-on')), h('td', {}, st), h('td', {}, totp), h('td', {}, String(u.sessions)), h('td', {}, acts));
      });
      const nm = j.accounts.filter((u) => u.manageable).length;
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'Member center'), refreshBtn()),
        h('p', { class: 'sub' }, `Members sign in at this same address and get the members console: Arcis bot chat (all models, within the RAM budget), Melos and read-only paper desks. No medical research mode, workbenches or server panels; the server refuses those with 403. ${nm} member(s), ${j.accounts.length}/${j.max_accounts} accounts. Every change is audited.`),
        h('h2', {}, 'Add a member'), add, once,
        h('h2', {}, 'Accounts'),
        h('table', { class: 'mem-t' }, h('tr', {}, ['user', 'display name', 'role', 'status', 'authenticator', 'sessions', ''].map((t) => h('th', {}, t))), rows));
    },
    async account(p) {
      me = await api('me'); csrf = me.csrf;
      const kids = [
        h('div', { class: 'row' }, h('h1', {}, 'Account & security'), refreshBtn()),
        h('p', { class: 'sub' }, 'Signed in as ' + (me.user || '') + '. Forced password change still applies to new accounts.' + (me.totp_optional ? ' Authenticator setup is optional and can be turned on or off later.' : ' This account requires an authenticator.')),
        h('h2', {}, 'Authenticator'),
        h('p', {}, 'Status: ', badge(me.has_totp ? 'enrolled' : 'not enrolled', me.has_totp ? 'b-on' : 'b-off'),
          me.totp_optional ? ' · optional' : ' · required for this account'),
      ];
      if (me.has_totp) {
        const f = h('form', {});
        f.append(
          h('p', { class: 'sub' }, 'To turn the authenticator off, enter your password and the current 6-digit code.'),
          h('label', {}, 'Password ', h('input', { name: 'password', type: 'password', autocomplete: 'current-password', required: true })),
          h('label', {}, 'Authenticator code ', h('input', { name: 'code', inputmode: 'numeric', autocomplete: 'one-time-code', maxlength: '6', required: true })),
          h('button', { type: 'submit', class: 'danger' }, 'Disable authenticator')
        );
        f.addEventListener('submit', async (ev) => {
          ev.preventDefault();
          if (!(await confirmBox('Disable the authenticator? Sign-in will only need your password until you enroll again.'))) return;
          try {
            await api('totp/disable', { password: f.password.value, code: f.code.value.trim() });
            f.reset(); status('authenticator disabled', true); render();
          } catch (e) { status(e.message); }
        });
        kids.push(f);
      } else {
        const box = h('div', { class: 'card' });
        const start = h('button', {}, 'Set up authenticator');
        start.addEventListener('click', async () => {
          try {
            const j = await api('totp/setup');
            const img = h('img', { alt: 'authenticator QR code' });
            if (window.qrcode) { const q = window.qrcode(0, 'M'); q.addData(j.uri); q.make(); img.src = q.createDataURL(6, 2); }
            const form = h('form', {});
            const code = h('input', { name: 'code', inputmode: 'numeric', autocomplete: 'one-time-code', maxlength: '6', required: true });
            form.append(
              h('p', { class: 'sub' }, "Scan this, or enter the key manually (time-based, SHA1, 6 digits, 30 s). After this, every sign-in needs password + code."),
              h('div', { class: 'qrbox' }, img),
              h('p', {}, h('code', { class: 'secret' }, j.secret.replace(/(.{4})/g, '$1 ').trim())),
              h('label', {}, '6-digit code ', code),
              h('button', { type: 'submit' }, 'Confirm')
            );
            form.addEventListener('submit', async (ev) => {
              ev.preventDefault();
              try { await api('totp/confirm', { code: code.value.trim() }); status('authenticator enrolled', true); render(); }
              catch (e) { status(e.message); }
            });
            box.replaceChildren(form);
          } catch (e) { status(e.message); }
        });
        box.append(h('p', { class: 'sub' }, 'Not enrolled. Sign-in is password only until you set this up.'), start);
        kids.push(box);
      }
      const pf = h('form', { class: 'card' });
      pf.append(h('p', { class: 'sub' }, 'At least 12 characters. Other sessions of this account are signed out.'),
        h('label', {}, 'Current password ', h('input', { name: 'current', type: 'password', autocomplete: 'current-password', required: true })),
        h('label', {}, 'New password ', h('input', { name: 'new', type: 'password', autocomplete: 'new-password', required: true, minlength: '12', maxlength: '256' })),
        h('label', {}, 'New password again ', h('input', { name: 'new2', type: 'password', autocomplete: 'new-password', required: true, minlength: '12', maxlength: '256' })),
        h('button', { type: 'submit' }, 'Change password'));
      pf.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        if (pf.new.value !== pf.new2.value) return status('the two new passwords differ');
        try { await api('password', { current: pf.current.value, new: pf.new.value }); pf.reset(); status('password changed', true); }
        catch (e) { status(e.message); }
      });
      kids.push(h('h2', {}, 'Password'), pf);
      kids.push(h('h2', {}, 'Site sign-in & connected logins'), await siteLogins());
      p.replaceChildren(...kids);
    },
    async sys(p) {
      const j = await api('sys');
      const used = j.mem_total - j.mem_available;
      const tiles = h('div', { class: 'tiles' },
        tile('Load (1/5/15 min)', j.load.split(' ').slice(0, 3).join(' '), '8 threads'),
        tile('RAM used', gb(used), 'of ' + gb(j.mem_total) + ' · ' + gb(j.mem_available) + ' free'),
        tile('Swap used', gb(j.swap_total - j.swap_free), 'of ' + gb(j.swap_total)),
        tile('Disk free', gb(j.disk_free), 'of ' + gb(j.disk_total)),
        tile('Uptime', (j.uptime_s / 3600).toFixed(1) + ' h', ''));
      const rows = j.units.map((u) => h('tr', {}, h('td', {}, u.Id), h('td', {}, badge(u.ActiveState + '/' + u.SubState, u.ActiveState === 'active' ? 'b-on' : 'b-off')),
        h('td', { class: 'mono' }, u.MainPID || ''), h('td', {}, /^\d+$/.test(u.MemoryCurrent || '') ? gb(+u.MemoryCurrent) : '')));
      const svc = j.services.map((s) => h('tr', {}, h('td', {}, s.label), h('td', { class: 'mono' }, s.unit),
        h('td', {}, h('div', { class: 'row' }, s.verbs.map((v) => h('button', { class: 'small' + (v === 'start' && s.unit === 'coven-pull' ? '' : ' danger'), on: { click: async () => { await act('service', { unit: s.unit, verb: v }, s.unit === 'coven-pull' ? null : `${v} ${s.unit}?`); render(); } } }, v))))));
      const cpu = h('div', {}, h('p', { class: 'mu' }, 'loading charts…'));
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'System health'), refreshBtn()), tiles,
        h('h2', {}, 'Last hour (Prometheus)'), cpu,
        h('h2', {}, 'Services'), h('table', {}, h('tr', {}, h('th', {}, 'unit'), h('th', {}, 'state'), h('th', {}, 'pid'), h('th', {}, 'memory')), rows),
        h('h2', {}, 'Allowed service actions'), h('table', {}, svc),
        h('p', { class: 'sub' }, 'No root shell here by design. Use SSH as goji for anything else.'));
      try {
        const [c, m] = await Promise.all([
          promRange('1 - avg(rate(node_cpu_seconds_total{mode="idle"}[2m]))', 60),
          promRange('1 - node_memory_MemAvailable_bytes/node_memory_MemTotal_bytes', 60)]);
        cpu.replaceChildren(h('div', { class: 'cards' }, h('div', { class: 'card' }, h('h3', {}, 'CPU busy ' + pct(c)), spark(c)), h('div', { class: 'card' }, h('h3', {}, 'RAM used ' + pct(m)), spark(m))));
      } catch (e) { cpu.replaceChildren(h('p', { class: 'warn' }, 'Prometheus: ' + e.message)); }
      timer = setInterval(() => { if (current === 'sys' && !document.hidden) render(); }, 30000);
    },
    async monitoring(p) {
      p.replaceChildren(h('h1', {}, 'Monitoring'),
        h('p', { class: 'sub' }, 'Prometheus + Grafana run on 127.0.0.1 on the new VPS and are reached only through this console (your coven session is required; Grafana signs you in as your console user).'),
        h('div', { class: 'cards' },
          h('div', { class: 'card' }, h('h3', {}, 'Grafana'), h('p', { class: 'sub' }, 'Dashboards, Prometheus data source pre-configured. Opens in a new tab.'), h('a', { href: '/coven/grafana/', target: '_blank', rel: 'noopener' }, 'Open Grafana →')),
          h('div', { class: 'card' }, h('h3', {}, 'Prometheus'), h('p', { class: 'sub' }, 'Raw metrics, targets, PromQL. 30 days / 5 GB retention.'), h('a', { href: '/coven/prometheus/targets', target: '_blank', rel: 'noopener' }, 'Open Prometheus →'))),
        h('h2', {}, 'Quick PromQL'), queryBox());
    },
    async models(p) {
      const j = await api('bot/admin/models/state');
      updateModelBar(j);
      const ago = (t) => t ? Math.max(0, Math.round((Date.now() / 1000 - t) / 60)) + ' min ago' : '\u2014';
      const running = j.models.filter((m) => m.running);
      const pause = async (m) => {
        let r = await api('bot/admin/models/stop', { instance: m.instance }).catch((e) => e);
        if (r instanceof Error) {
          if (!/confirm/.test(r.message)) { status('pause ' + m.instance + ': ' + r.message); return render(); }
          if (!(await confirmBox(r.message + '\n\nStop ' + m.instance + ' anyway?'))) return;
          r = await act('bot/admin/models/stop', { instance: m.instance, confirm: true });
        } else status('paused ' + m.instance, true);
        render();
      };
      const start = async (m) => {
        if (m.wake_on_demand) status('waking ' + m.instance + '\u2026 (cold start, about a minute)');
        else status('swapping model\u2026 starting ' + m.instance);
        const r = await api('bot/admin/models/start', { instance: m.instance }).catch((e) => e);
        if (r instanceof Error) { status(r.message); await confirmBox('Could not start ' + m.instance + ':\n\n' + r.message).catch(() => {}); }
        else status(m.instance + ': ' + r.status + (r.stopped && r.stopped.length ? ' (stopped idle ' + r.stopped.join(', ') + ')' : '') + (r.cold_start_s ? ` in ${r.cold_start_s}s` : ''), true);
        render();
      };
      const runRows = running.map((m) => h('tr', {},
        h('td', {}, h('b', {}, m.instance), ' ', m.pinned ? badge(m.wake_on_demand ? 'wakes on demand' : 'pinned', 'b-big') : badge('on demand', 'b-warn')),
        h('td', {}, m.rss_gb != null ? m.rss_gb + ' GB' : '?'), h('td', {}, m.peak_rss_gb + ' GB'),
        h('td', { class: 'wb-sm' }, m.started_by + (m.started_why ? ' \u00b7 ' + m.started_why : '')),
        h('td', {}, ago(m.last_used)),
        h('td', {}, m.in_flight_unknown ? badge('busy/loading', 'b-warn') : (m.in_flight ? badge(m.in_flight + ' in flight', 'b-warn') : '0')),
        h('td', {}, h('button', { class: 'small danger', on: { click: () => pause(m) } }, 'pause'))));
      const catRows = j.models.map((m) => h('tr', {},
        h('td', {}, h('b', {}, m.instance), ' ', m.big ? badge('big', 'b-big') : '', h('div', { class: 'sub' }, m.role)),
        h('td', {}, m.kind), h('td', {}, m.peak_rss_gb + ' GB'), h('td', {}, m.gen_tps ? m.gen_tps.toFixed(1) : ''), h('td', { class: 'mono' }, m.port),
        h('td', {}, m.running ? badge(m.state, 'b-on') : (m.state_label ? badge(m.state_label, 'b-big') : badge(m.blocked ? 'blocked (focus)' : 'off', 'b-off'))),
        h('td', {}, m.running ? h('button', { class: 'small danger', on: { click: () => pause(m) } }, 'pause')
          : h('button', { class: 'small', disabled: m.blocked || !!j.swapping, title: m.fits_with_swap ? '' : 'over the budget even after swapping out idle on-demand models', on: { click: () => start(m) } }, m.wake_on_demand ? 'wake' : 'start'))));
      // focus mode
      const fsel = h('select', { 'aria-label': 'focus model' }, j.models.filter((m) => m.kind === 'llm').map((m) => h('option', { value: m.instance, selected: m.instance === ((j.focus && j.focus.model) || 'gpt-oss-20b') }, m.instance + ' (' + m.peak_rss_gb + ' GB)')));
      const focusBox = j.focus
        ? h('div', { class: 'mnote' }, h('b', {}, 'Focus mode is ON: '), `only ${j.focus.model} may run (set by ${j.focus.by}, ${ago(j.focus.at)}). Research, memory search (embeddings) and reranking are unavailable; other models refuse with "focus mode active". `,
            h('button', { class: 'small', on: { click: async () => { const r = await act('bot/admin/models/focus', { model: 'off' }); if (r) status('focus off; restored ' + (r.restored.join(', ') || 'nothing') + (r.skipped.length ? '; skipped ' + r.skipped.join('; ') : ''), true); render(); } } }, 'Turn focus mode off'))
        : h('div', { class: 'row' }, fsel, h('button', { class: 'small', on: { click: async () => {
            const r = await act('bot/admin/models/focus', { model: fsel.value }, `Focus mode on ${fsel.value}: every other model is stopped and blocked from starting, INCLUDING the pinned ones (gpt-oss-20b, qwen3-4b-instruct planner, embedding, reranker). Research jobs, bot memory search and reranking will be unavailable until you turn it off. Continue?`);
            if (r) status('focus on ' + r.model + '; stopped ' + (r.stopped.join(', ') || 'nothing'), true); render(); } } }, 'Turn focus mode on'));
      const idle = h('input', { type: 'number', min: 5, max: 1440, value: j.idle_reap_min, style: 'width:5rem', 'aria-label': 'idle minutes' });
      const wk = j.wake['gpt-oss-20b'] || {};
      const prompt = h('textarea', { maxlength: 4000 }, 'In one sentence, what is Arcis?');
      const csel = h('select', {}, j.models.filter((m) => m.kind === 'llm' && (m.running || m.wake_on_demand)).map((m) => h('option', { value: m.instance }, m.instance)));
      const out = h('pre', { hidden: true });
      const chat = h('details', { class: 'card' }, h('summary', {}, 'Chat test (running or wake-on-demand models)'), h('div', { class: 'row' }, csel), prompt,
        h('button', { on: { click: async () => { out.hidden = false; out.textContent = 'thinking\u2026 (a sleeping gpt-oss wakes first, ~1 min)'; const r = await act('models/chat', { instance: csel.value, prompt: prompt.value }); out.textContent = r ? (r.content || '(empty content)') + (r.reasoning ? '\n\n\u2014 reasoning \u2014\n' + r.reasoning : '') + `\n\n[${r.ms} ms, ${r.gen_tps} tok/s]` : 'failed (see status)'; } } }, 'Send'), out);
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'Models'), refreshBtn(), h('span', { class: 'mu wb-sm' }, 'auto-refreshes every 5 s')),
        h('div', { class: 'tiles' }, tile('Running (budget)', j.running_gb + ' / ' + j.budget_gb + ' GB', 'sum of catalog peak RSS'), tile('Measured RSS', j.rss_gb + ' GB', running.length + ' model(s)'),
          tile('RAM available', j.mem_available_gb + ' GB', 'keep \u2265 ' + j.headroom_gb + ' GB'), tile('gpt-oss wakes', String(wk.wakes || 0), wk.last_wake_s ? 'last cold start ' + wk.last_wake_s + ' s' : 'since coven-bot start')),
        j.swapping ? h('div', { class: 'mnote warn' }, 'swapping model\u2026 ' + (j.swapping.phase || '') + (j.swapping.target ? ' (' + j.swapping.target + ', by ' + j.swapping.by + ')' : '')) : '',
        h('p', { class: 'sub' }, `Rules: always-on = qwen3-4b-instruct (planner), embedding, reranker. gpt-oss-20b sleeps when idle and wakes on the first request to 127.0.0.1:8081 (rug desk, Melos bridge, research, bot). Picking another model swaps out idle on-demand models (least recently used first) and is refused if it would exceed ${j.budget_gb} GB or leave less than ${j.headroom_gb} GB RAM free. One start at a time. On-demand models idle for the set minutes are stopped; never while a research job runs.`),
        h('h2', {}, 'Running now'), running.length ? h('table', {}, h('tr', {}, ['model', 'RSS', 'peak', 'started by', 'last used', 'in flight', ''].map((t) => h('th', {}, t))), runRows) : h('p', { class: 'mu' }, 'No models running.'),
        h('div', { class: 'row' }, h('button', { class: 'small', on: { click: () => pauseScope('extra') } }, 'Pause extra models (keep pinned)'), h('button', { class: 'small danger', on: { click: () => pauseScope('all') } }, 'Pause all models'),
          h('button', { class: 'small ghost', on: { click: async () => { const r = await act('bot/admin/models/restore', {}); if (r) status('restored ' + (r.restored.join(', ') || 'nothing') + (r.skipped.length ? '; ' + r.skipped.join('; ') : ''), true); render(); } } }, 'Restore pinned')),
        h('h2', {}, 'Idle shutdown'), h('div', { class: 'row' }, h('span', {}, 'Stop on-demand models (incl. sleeping gpt-oss) after'), idle, h('span', {}, 'idle minutes'),
          h('button', { class: 'small', on: { click: async () => { const r = await act('bot/admin/models/settings', { idle_reap_min: +idle.value }); if (r) render(); } } }, 'Save')),
        h('h2', {}, 'Focus mode'), focusBox,
        chat, h('h2', {}, 'Catalog (' + j.models.length + ')'),
        h('table', {}, h('tr', {}, ['model', 'kind', 'peak RAM', 'tok/s', 'port', 'state', ''].map((t) => h('th', {}, t))), catRows));
      timer = setTimeout(() => { if (current === 'models' && !document.hidden && !document.querySelector('#v-app details[open] textarea:focus')) render(); }, 5000);
    },
    async engine(p) {
      const j = await api('engine');
      const perf = (j.performers_raw || '').split('\n').map((l) => l.trim()).filter((l) => l && !/^(name|user|#)/i.test(l));
      const names = perf.map((l) => l.split(/\s+/)[0]).filter((n) => /^[A-Za-z0-9_.-]{1,31}$/.test(n));
      const pedals = (j.pedals && j.pedals.pedals) || [];
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'Arcis engine + Melos'), refreshBtn(),
        h('button', { class: 'small danger', on: { click: async () => { await act('service', { unit: 'arcis-engine', verb: 'restart' }, 'Restart the Arcis engine? Performers are signed out and the live session resets.'); render(); } } }, 'restart engine')),
        h('div', { class: 'tiles' }, tile('Health', j.health ? 'HTTP ' + j.health.status : 'down', '127.0.0.1:8080'), tile('Performers', String(names.length), 'accounts'), tile('Pedals', String(pedals.length), j.token_configured ? 'moderation ready' : 'token missing')),
        h('h2', {}, 'Performers'),
        h('table', {}, h('tr', {}, h('th', {}, 'account'), h('th', {}, '')), names.map((n) => h('tr', {}, h('td', {}, n), h('td', {}, h('button', { class: 'small danger', on: { click: async () => { const r = await act('melos/reset', { name: n }, `Reset ${n}'s password? The new one goes to the mode-600 file on the server (not shown here); their sessions end.`); if (r) status(r.note, true); } } }, 'reset password'))))),
        h('h2', {}, 'Pedals (crowd submissions)'),
        pedals.length ? h('table', {}, h('tr', {}, ['id', 'name', 'author', 'target', 'state', ''].map((t) => h('th', {}, t))),
          pedals.map((pd) => h('tr', {}, h('td', {}, pd.id), h('td', {}, pd.name), h('td', {}, pd.author || ''), h('td', {}, pd.target_instrument || ''), h('td', {}, pd.state || pd.status || ''),
            h('td', {}, h('div', { class: 'row' }, ['approve', 'activate', 'deactivate', 'reject'].map((a) => h('button', { class: 'small' + (a === 'reject' ? ' danger' : ''), on: { click: async () => { await act('melos/pedal', { id: pd.id, action: a }, a === 'reject' ? `Reject pedal ${pd.id}?` : null); render(); } } }, a)))))))
          : h('p', { class: 'mu' }, 'No pedals submitted.'),
        h('h2', {}, 'Health payload'), h('pre', {}, j.health ? j.health.body : 'unreachable'),
        h('h2', {}, 'Engine log (last 150 lines, secrets redacted)'), h('pre', {}, j.log || '(empty)'));
    },
    async tunnel(p) {
      const j = await api('tunnel');
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'Tunnel'), refreshBtn()),
        h('div', { class: 'tiles' }, tile('SSH sessions from old VPS', String(j.ssh_sessions_from_old_vps), j.old_vps), tile('Engine (local)', j.engine_local_ok ? 'ok' : 'down', '127.0.0.1:8080'), tile('Console port', String(j.console_port), 'old VPS 127.0.0.1:18090')),
        h('p', { class: 'sub' }, 'arcistunnel may only open: ' + (j.permit_open || '?') + ' (no shell, no pty, ForceCommand /bin/false).'),
        h('h2', {}, 'Old VPS tunnel.log (from the last paper snapshot)'), h('pre', {}, j.old_vps_tunnel_log_tail || '(no snapshot yet)'));
    },
    async paper(p) {
      const j = await api('paper');
      const refresh = isMember ? refreshBtn() : h('button', { on: { click: async () => { await act('paper/refresh', {}); render(); } } }, 'Refresh snapshot');
      if (!j.snapshot) { p.replaceChildren(h('h1', {}, 'Paper desks'), h('p', { class: 'mu' }, j.note || 'no snapshot'), refresh); return; }
      const view = h('pre', { hidden: true });
      const cards = (j.strategies || []).map((s) => h('div', { class: 'card' }, h('h3', {}, s.name, ' ', badge('paper', 'b-warn')),
        h('table', {}, Object.entries(s.fields || {}).map(([k, v]) => h('tr', {}, h('td', { class: 'mu' }, k), h('td', {}, typeof v === 'object' ? JSON.stringify(v) : String(v))))),
        s.equity && s.equity.length ? spark(s.equity) : null));
      const files = (j.files || []).map((f) => h('a', { href: '#paper', on: { click: async (e) => { e.preventDefault(); const r = await api('paper/file?name=' + encodeURIComponent(f)); view.hidden = false; view.textContent = r.text; view.scrollIntoView(); } } }, f));
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'Paper desks (old VPS, read only)'), refresh),
        h('p', { class: 'sub' }, `Snapshot ${j.snapshot} (pulled through a forced-command, read-only key; every 15 min). Paper only: nothing here can trade.`),
        h('div', { class: 'cards' }, cards), h('h2', {}, 'Files'), h('div', { class: 'row' }, files.flatMap((a) => [a, ' '])), view);
    },
    async backtest(p) {
      const j = await api('backtest');
      p.replaceChildren(h('h1', {}, 'Backtest / research queue'), j.installed ? h('pre', {}, j.listing) : h('div', { class: 'reserved' }, j.note));
    },
    async improve(p) {
      if (isMember) { p.replaceChildren(h('p', { class: 'neg' }, 'admins only')); return; }
      if (window.covenImprove && window.covenImprove.renderAdmin) {
        return window.covenImprove.renderAdmin(p, { api, act, h, status, refreshBtn, confirmBox });
      }
      const j = await api('bot/admin/improve');
      const commit = h('input', { type: 'text', value: 'HEAD', placeholder: 'commit sha or HEAD', style: 'min-width:20em' });
      const target = h('select', {}, ['www', 'coven-bin', 'engine'].map((t) => h('option', { value: t }, t)));
      const log = h('pre', {}, j.caddy_commands || '');
      const backups = Object.keys(j.backups || {}).length
        ? h('ul', {}, Object.entries(j.backups).map(([k, v]) => h('li', {}, k, ': ', String(v))))
        : h('p', { class: 'mu' }, 'No promote backups yet.');
      const apply = async () => {
        const tgt = target.value, sha = commit.value.trim() || 'HEAD';
        const r = await act('bot/admin/improve/apply', { target: tgt, commit: sha },
          'Approve and apply ' + tgt + ' at ' + sha + '? This builds (ReleaseSafe, x86_64_v3) if it is a binary, runs tests in the 8170 sandbox, installs, health-checks, and auto-rolls back on a failed healthz. coven-bin restarts coven (signs everyone out). Old-VPS Caddy is never auto-applied.');
        if (r) { log.textContent = (r.log || '') + (r.caddy_commands ? '\n\n--- old-VPS Caddy (not applied) ---\n' + r.caddy_commands : ''); status(r.status === 'ok' ? 'applied ' + tgt : ('apply failed: ' + (r.error || r.status)), r.status === 'ok'); }
      };
      const rollback = async () => {
        const tgt = target.value;
        const r = await act('bot/admin/improve/rollback', { target: tgt },
          'Roll back the last promote of ' + tgt + '? This restores the backup and may restart coven or the engine.');
        if (r) { log.textContent = r.log || ''; status(r.status === 'ok' ? 'rolled back ' + tgt : ('rollback failed: ' + (r.error || r.status)), r.status === 'ok'); }
      };
      p.replaceChildren(
        h('div', { class: 'row' }, h('h1', {}, 'Improve (approve and apply)'), refreshBtn()),
        h('p', { class: 'sub' }, 'Admin only. Applies a commit from the local coven-improve repo. Tests must pass on 127.0.0.1:8170 first. Members never see this panel. Old-VPS Caddy changes are printed as exact commands and are not applied automatically.'),
        h('p', {}, 'Worktree HEAD: ', h('code', {}, j.head || j.head_error || '(unavailable)'), j.promote ? '' : h('span', { class: 'neg' }, ' — promote script missing')),
        j.engine_repo ? h('p', { class: 'mu' }, 'Engine repo is present.') : h('p', { class: 'mu' }, 'No engine git repo yet; the engine target will refuse until an admin adds one.'),
        h('h2', {}, 'Last backups'), backups,
        h('div', { class: 'row' }, h('label', {}, 'Target ', target), h('label', {}, 'Commit ', commit)),
        h('div', { class: 'row' },
          h('button', { on: { click: apply } }, 'Approve & apply'),
          h('button', { class: 'danger', on: { click: rollback } }, 'Roll back')),
        h('h2', {}, 'Log / old-VPS commands'), log);
    },
    async whisper(p) {
      const j = await api('whisper');
      const u = (j.unit && j.unit[0]) || {};
      const sel = h('select', {}, j.models.map((m) => h('option', { value: m }, m)));
      const out = h('pre', { hidden: true });
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'Whisper (speech to text)'), refreshBtn()),
        h('div', { class: 'tiles' }, tile('Server', j.server_up ? 'up' : 'off', '127.0.0.1:' + j.port), tile('Unit', (u.ActiveState || '?'), 'whisper-server')),
        h('div', { class: 'row' },
          h('button', { class: 'small', on: { click: async () => { await act('service', { unit: 'whisper-server', verb: 'start' }, 'Start the Whisper server (~0.3 GB RAM)?'); render(); } } }, 'start server'),
          h('button', { class: 'small danger', on: { click: async () => { await act('service', { unit: 'whisper-server', verb: 'stop' }, 'Stop the Whisper server?'); render(); } } }, 'stop server')),
        h('h2', {}, 'Transcribe the sample (' + j.sample + ')'),
        h('div', { class: 'row' }, sel, h('button', { on: { click: async () => { out.hidden = false; out.textContent = 'transcribing…'; const r = await act('whisper/test', { model: sel.value }); out.textContent = r ? `${r.text}\n\n[via ${r.via}, ${r.ms} ms]` : 'failed'; } } }, 'Transcribe')),
        h('p', { class: 'sub' }, 'Without the server running, the CLI runs once at nice 15 (base.en ≈ 3 s).'), out);
    },
    async logs(p) {
      const m = await api('models');
      const srcs = ['coven', 'coven-pull', 'arcis-engine', 'arcis-engine-journal', 'prometheus', 'prometheus-node-exporter', 'grafana', 'whisper-server', 'ssh', 'old-vps-tunnel'].concat(m.models.map((x) => 'llama@' + x.instance));
      const sel = h('select', {}, srcs.map((s) => h('option', { value: s }, s)));
      const out = h('pre', {}, '');
      const load = async () => { out.textContent = 'loading…'; try { const r = await api('logs?src=' + encodeURIComponent(sel.value)); out.textContent = r.text || '(empty)'; } catch (e) { out.textContent = e.message; } };
      sel.addEventListener('change', load);
      p.replaceChildren(h('h1', {}, 'Logs'), h('p', { class: 'sub' }, 'Last 200 lines; tokens, keys and passwords are redacted.'), h('div', { class: 'row' }, sel, h('button', { class: 'ghost small', on: { click: load } }, 'Reload')), out);
      load();
    },
    async audit(p) {
      const j = await api('audit');
      const rows = j.lines.slice().reverse().slice(0, 300).map((l) => h('tr', {}, h('td', { class: 'mono' }, l.ts), h('td', {}, l.user), h('td', { class: 'mono' }, l.ip), h('td', {}, l.action), h('td', { class: 'mono' }, l.detail), h('td', {}, l.result)));
      p.replaceChildren(h('div', { class: 'row' }, h('h1', {}, 'Audit log'), refreshBtn()), h('p', { class: 'sub' }, 'Append-only file on the server (chattr +a). Newest first, times in UTC.'),
        h('table', {}, h('tr', {}, ['time (UTC)', 'user', 'ip', 'action', 'detail', 'result'].map((t) => h('th', {}, t))), rows));
    },
    'wb-psc'(p) { return workbench(p, 'psc', 'PSC genome-engineering workbench'); },
    'wb-vv'(p) { return workbench(p, 'vv', 'Varicose veins research workbench'); },
    bot(p) { return botPanel(p); },
  };
  let wbUnmount = null;
  async function workbench(p, wb, title) {
    if (wbUnmount) { try { wbUnmount(); } catch (e) {} wbUnmount = null; }
    const mode = h('div', { class: 'row wb-mb' });
    const host = h('div', {});
    const seg = h('div', { class: 'wb-seg', role: 'tablist' });
    const bStatic = h('button', { type: 'button', class: 'wb-seg-b on', role: 'tab' }, 'Workbench');
    const bResearch = h('button', { type: 'button', class: 'wb-seg-b', role: 'tab' }, 'Arcis research');
    seg.append(bStatic, bResearch);
    mode.append(seg, h('span', { class: 'mu wb-sm' }, 'All sequence tools run in your browser. Research mode uses our own models.'));
    p.replaceChildren(mode, host);
    const showStatic = () => {
      bStatic.classList.add('on'); bResearch.classList.remove('on');
      host.replaceChildren();
      const mount = h('div', {});
      host.append(mount);
      if (window.CovenWB) { try { wbUnmount = window.CovenWB.mount(mount, wb); } catch (e) { host.replaceChildren(h('p', { class: 'neg' }, 'workbench failed to load: ' + e.message)); } }
      else host.replaceChildren(h('p', { class: 'neg' }, 'workbenches.js not loaded'));
    };
    const showResearch = () => { bResearch.classList.add('on'); bStatic.classList.remove('on'); if (wbUnmount) { try { wbUnmount(); } catch (e) {} wbUnmount = null; } research(host, wb, title); };
    bStatic.addEventListener('click', showStatic);
    bResearch.addEventListener('click', showResearch);
    showStatic();
  }

  let researchPoll = null;
  let modelCatalog = null;
  async function loadModels() {
    if (modelCatalog) return modelCatalog;
    try { const j = await api('models'); modelCatalog = j.models || []; } catch (e) { modelCatalog = []; }
    return modelCatalog;
  }
  const ROLE_DEFAULTS = { planner: 'qwen3-4b-instruct', screener: 'qwen3-4b-instruct', synthesizer: 'gpt-oss-20b', verifier: 'qwen3-30b-a3b-instruct', embed: 'qwen3-embedding-0.6b', rerank: 'qwen3-reranker-0.6b' };
  const ROLE_KIND = { planner: 'llm', screener: 'llm', synthesizer: 'llm', verifier: 'llm', embed: 'embed', rerank: 'rerank' };
  const ROLE_LABEL = { planner: 'Planner / query-expander', screener: 'Screener', synthesizer: 'Synthesizer (deep reader)', verifier: 'Verifier / critic (other family)', embed: 'Embeddings', rerank: 'Reranker' };

  async function research(host, wb, title) {
    clearInterval(researchPoll); researchPoll = null;
    const sub = h('div', { class: 'wb-seg', role: 'tablist' });
    const views = { qa: () => qaView(body, wb, title), methods: () => methodsTrack(body, wb), library: () => libraryView(body, wb) };
    const tabs = [['qa', 'Literature Q&A'], ['methods', 'New methods'], ['library', 'Library']];
    const btns = {};
    const body = h('div', {});
    tabs.forEach(([k, lbl]) => { const b = h('button', { type: 'button', class: 'wb-seg-b', role: 'tab', on: { click: () => pick(k) } }, lbl); btns[k] = b; sub.append(b); });
    function pick(k) { Object.entries(btns).forEach(([kk, b]) => b.classList.toggle('on', kk === k)); clearInterval(researchPoll); researchPoll = null; views[k](); }
    host.replaceChildren(
      h('h2', {}, 'Arcis research'),
      h('p', { class: 'wb-disclaimer' }, 'Research triage of published literature (PubMed, Europe PMC + preprints, OpenAlex, Crossref, Semantic Scholar, ClinicalTrials.gov; UniProt / NCBI Gene for entities), synthesized and independently verified by our own local models. Research only \u2014 not medical advice. No genomics/sequence computation runs on any server; that stays in your browser.'),
      sub, body);
    pick('qa');
  }

  function modelPicker(role, catalog) {
    const sel = h('select', { 'data-role': role });
    const kind = ROLE_KIND[role];
    const opts = catalog.filter((m) => m.kind === kind);
    (opts.length ? opts : [{ instance: ROLE_DEFAULTS[role] }]).forEach((m) => {
      const big = m.big ? ' \u2605' : '';
      const o = h('option', { value: m.instance }, m.instance + big + (m.size_gb ? ` (${m.size_gb} GB)` : ''));
      if (m.instance === ROLE_DEFAULTS[role]) o.selected = true;
      sel.append(o);
    });
    return h('label', { class: 'wb-field wb-mp' }, h('span', { class: 'wb-flabel' }, ROLE_LABEL[role]), sel);
  }

  async function qaView(host, wb, title) {
    const catalog = await loadModels();
    const q = h('textarea', { placeholder: 'Ask a literature question, e.g. "What is the evidence that PIEZO1 variants affect varicose vein risk?"', maxlength: 500 });
    const deep = h('input', { type: 'checkbox' });
    const pickers = h('div', { class: 'wb-grid wb-cols-3 wb-pickers', hidden: true });
    ['planner', 'synthesizer', 'verifier', 'screener', 'embed', 'rerank'].forEach((r) => pickers.append(modelPicker(r, catalog)));
    deep.addEventListener('change', () => { pickers.hidden = !deep.checked; });
    const go = h('button', {}, 'Research with Arcis');
    const jobBox = h('div', {});
    const listBox = h('div', {});
    host.replaceChildren(
      h('div', { class: 'wb-rq' }, h('label', { class: 'wb-field' }, h('span', { class: 'wb-flabel' }, 'Question or topic'), q), go),
      h('label', { class: 'wb-toggle' }, deep, h('span', {}, 'Deep mode (multi-source + citation graph + independent verifier; slower, multi-model)')),
      h('details', { class: 'wb-mpd' }, h('summary', {}, 'Models per role (deep mode)'), pickers),
      jobBox, h('h3', {}, 'Saved research for this workbench'), listBox);
    go.addEventListener('click', async () => {
      const question = q.value.trim();
      if (question.length < 4) { status('type a longer question'); return; }
      go.disabled = true;
      let r;
      if (deep.checked) {
        const models = {};
        pickers.querySelectorAll('select').forEach((s) => { models[s.getAttribute('data-role')] = s.value; });
        r = await act('research/deep', { workbench: wb, question, models });
      } else {
        r = await act('research/start', { workbench: wb, question });
      }
      go.disabled = false;
      if (!r) return;
      if (!r.worker_running) status('note: research worker is not running; job is queued', false);
      track(jobBox, wb, r.id); loadList();
    });
    const loadList = async () => {
      try {
        const j = await api('research/list?workbench=' + wb);
        const jobs = (j.jobs || []).sort((a, b) => (b.created || '').localeCompare(a.created || ''));
        listBox.replaceChildren(jobs.length ? h('table', {}, h('tr', {}, ['when (UTC)', 'question', 'status', ''].map((t) => h('th', {}, t))),
          jobs.map((job) => h('tr', {},
            h('td', { class: 'mono' }, (job.created || '').replace('T', ' ').replace('Z', '')),
            h('td', {}, job.question),
            h('td', {}, badge(job.status + (job.status === 'running' ? ' ' + job.progress + '%' : ''), job.status === 'done' ? 'b-on' : job.status === 'error' ? 'b-warn' : 'b-off')),
            h('td', {}, h('button', { class: 'small ghost', on: { click: () => track(jobBox, wb, job.id) } }, 'open'))))) : h('p', { class: 'mu' }, 'No saved research yet.'));
      } catch (e) { listBox.replaceChildren(h('p', { class: 'neg' }, e.message)); }
    };
    const track = (box, wb2, id) => {
      clearInterval(researchPoll);
      const poll = async () => {
        try {
          const j = await api('research/status?workbench=' + wb2 + '&id=' + id);
          renderResult(box, j, wb2, id);
          if (j.status === 'done' || j.status === 'error') { clearInterval(researchPoll); researchPoll = null; loadList(); }
        } catch (e) { clearInterval(researchPoll); box.replaceChildren(h('p', { class: 'neg' }, e.message)); }
      };
      poll(); researchPoll = setInterval(poll, 3000);
    };
    loadList();
  }

  function renderResult(box, j, wb, id) {
    const el = h('div', { class: 'wb-job' });
    if (j.status === 'done') {
      const meta = [];
      meta.push(`${j.papers_found || j.pmids_found || 0} papers`);
      if (j.chunks) meta.push(`${j.chunks} chunks`);
      if (j.new_since_last !== undefined) meta.push(`${j.new_since_last} new since last run`);
      if (j.elapsed_s) meta.push(`${j.elapsed_s}s`);
      if (j.ram_peak_gb) meta.push(`RAM peak ${j.ram_peak_gb} GB`);
      el.append(h('div', { class: 'row' }, h('h3', { class: 'wb-m0' }, 'Answer'), badge(j.kind === 'deep' ? 'deep' : 'done', 'b-on'),
        h('span', { class: 'mu wb-sm' }, meta.join(' \u00b7 ')),
        h('button', { class: 'small ghost', on: { click: () => downloadReport(wb, id) } }, 'Export report')));
      el.append(renderAnswer(j.answer || '', j.sources || []));
      if (j.unknown_citations && j.unknown_citations.length) {
        el.append(h('p', { class: 'neg wb-sm' }, 'Citation guard: PMID ' + j.unknown_citations.join(', ') + ' cited but not among the retrieved sources — treat as unverified.'));
      }
      if (j.verification) {
        const vmodel = (j.models_used && j.models_used.verifier && j.models_used.verifier.instance) || '';
        el.append(h('h3', {}, 'Independent verification'), h('p', { class: 'mu wb-sm' }, vmodel ? 'Verifier: ' + vmodel + ' (separate model family)' : ''),
          (() => { const v = renderAnswer(j.verification, j.sources || []); v.classList.add('wb-verify'); return v; })());
      }
      if (j.models_used) el.append(renderModelsUsed(j.models_used, j.stage_times));
      if (j.entity_cards && j.entity_cards.length) {
        el.append(h('h3', {}, 'Entities'));
        el.append(h('ul', { class: 'wb-srcs' }, j.entity_cards.map((e) => h('li', {},
          h('b', {}, e.query), ' \u2014 ', (e.gene && e.gene.description) || (e.uniprot && e.uniprot.protein) || '',
          e.gene ? h('a', { href: e.gene.url, target: '_blank', rel: 'noopener noreferrer' }, ' NCBI Gene') : '',
          e.uniprot ? h('a', { href: e.uniprot.url, target: '_blank', rel: 'noopener noreferrer' }, ' UniProt') : ''))));
      }
      if (j.clinical && j.clinical.filter((t) => t.nct).length) {
        el.append(h('h3', {}, 'Relevant clinical trials'));
        el.append(h('ul', { class: 'wb-srcs' }, j.clinical.filter((t) => t.nct).map((t) => h('li', {},
          h('a', { href: t.url, target: '_blank', rel: 'noopener noreferrer' }, t.nct), ' \u2014 ' + (t.title || '') + ' (' + (t.status || '') + ')'))));
      }
      el.append(h('h3', {}, 'Sources'));
      el.append(h('ol', { class: 'wb-srcs' }, (j.sources || []).map((sc) => h('li', {},
        sc.url ? h('a', { href: sc.url, target: '_blank', rel: 'noopener noreferrer' }, sc.title || ('PMID ' + sc.pmid)) : (sc.title || sc.pmid),
        h('span', { class: 'mu' }, ` \u2014 ${[sc.journal, sc.year].filter(Boolean).join(' ')}`
          + `${sc.source ? ' \u00b7 ' + sc.source : ''}${sc.isOA ? ' \u00b7 OA' : ''}${sc.is_preprint ? ' \u00b7 preprint' : ''}`
          + `${sc.is_new ? ' \u00b7 NEW' : ''}${sc.cited_in_answer ? ' \u00b7 cited' : ''} \u00b7 ${sc.pmid || sc.doi || ''}`)))));
      el.append(h('p', { class: 'wb-disclaimer' }, 'Generated and verified by local models from the sources above; verify against the originals. Research only, not medical advice.'));
    } else if (j.status === 'error') {
      el.append(h('p', { class: 'neg' }, 'Research failed: ' + (j.error || 'unknown')));
    } else {
      el.append(h('div', { class: 'row' }, h('h3', { class: 'wb-m0' }, 'Working\u2026'), h('span', { class: 'mu' }, j.stage || j.status),
        j.ram_peak_gb ? h('span', { class: 'mu wb-sm' }, 'RAM peak ' + j.ram_peak_gb + ' GB') : ''));
      const barFill = h('span', {}); barFill.style.width = (j.progress || 0) + '%'; el.append(h('div', { class: 'wb-prog' }, barFill));
      if (j.log && j.log.length) el.append(h('pre', { class: 'wb-log' }, j.log.join('\n')));
      el.append(h('p', { class: 'mu wb-sm' }, (j.kind === 'deep' ? 'Deep mode runs several models (planner, synthesis, verifier swap) on CPU and can take 10\u201325 min. ' : 'The synthesis step reads a long prompt on CPU and is slow (often 1\u20133 min). ') + 'You can leave this panel; the job keeps running and is saved.'));
    }
    box.replaceChildren(el); el.scrollIntoView({ block: 'nearest' });
  }

  function renderModelsUsed(mu, stages) {
    const rows = Object.entries(mu).map(([role, m]) => h('tr', {},
      h('td', {}, role), h('td', { class: 'mono' }, (m && m.instance) || ''),
      h('td', { class: 'al-end mono' }, m && m.seconds !== undefined ? m.seconds + 's' : (m && m.chunks ? m.chunks + ' chunks' : (m && m.candidates ? m.candidates + ' cand.' : ''))),
      h('td', { class: 'al-end mono' }, m && m.gen_tps ? m.gen_tps.toFixed(1) + ' tok/s' : (m && m.error ? 'error' : ''))));
    const out = [h('h3', {}, 'Which models did what'), h('table', { class: 'wb-table' }, h('tr', {}, ['role', 'model', 'work', 'rate'].map((t) => h('th', {}, t))), rows)];
    if (stages) out.push(h('p', { class: 'mu wb-sm' }, 'Stage latency: ' + Object.entries(stages).map(([k, v]) => `${k} ${v}s`).join(' \u00b7 ')));
    return h('div', {}, out);
  }

  async function downloadReport(wb, id) {
    try {
      const r = await fetch('/coven/api/research/export?workbench=' + wb + '&id=' + id, { credentials: 'same-origin' });
      if (!r.ok) { status('export failed: HTTP ' + r.status); return; }
      const blob = await r.blob();
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob);
      a.download = 'arcis-research-' + wb + '-' + id + '.md'; document.body.append(a); a.click(); a.remove();
      status('report downloaded', true);
    } catch (e) { status('export failed: ' + e.message); }
  }

  async function methodsTrack(host, wb) {
    const refreshBtn2 = h('button', {}, 'Refresh catalog');
    const jobBox = h('div', {});
    const info = h('span', { class: 'mu wb-sm' }, '');
    const filterType = h('select', {}, h('option', { value: '' }, 'all types'));
    const filterText = h('input', { type: 'text', placeholder: 'filter by name/mechanism' });
    const sortSel = h('select', {}, [['type', 'type'], ['method', 'name'], ['first_seen', 'first seen'], ['maturity', 'maturity']].map(([v, l]) => h('option', { value: v }, 'sort: ' + l)));
    const tableBox = h('div', {});
    const compareBox = h('div', {});
    const selected = new Set();
    let methods = [];
    host.replaceChildren(
      h('p', { class: 'wb-disclaimer' }, 'A living catalog of new DNA/RNA methods (CRISPR nucleases, base/prime/epigenome editing, RNA editing, delivery, off-target prediction, sequencing/assays) built from PubMed, Europe PMC and preprints. Research only.'),
      h('div', { class: 'wb-rq' }, refreshBtn2, info),
      jobBox,
      h('div', { class: 'row wb-mb' }, filterType, filterText, sortSel),
      tableBox, compareBox);
    const draw = () => {
      const ft = filterType.value, fx = filterText.value.toLowerCase(), so = sortSel.value;
      let rows = methods.filter((m) => (!ft || m.type === ft) && (!fx || (m.method + ' ' + (m.mechanism || '')).toLowerCase().includes(fx)));
      rows.sort((a, b) => so === 'method' ? a.method.localeCompare(b.method) : so === 'first_seen' ? (b.first_seen || '').localeCompare(a.first_seen || '') : (a[so] || '').localeCompare(b[so] || '') || a.method.localeCompare(b.method));
      tableBox.replaceChildren(rows.length ? h('div', { class: 'wb-table-wrap' }, h('table', { class: 'wb-table' },
        h('tr', {}, ['', 'method', 'type', 'mechanism', 'targeting', 'maturity', 'first seen', 'key refs', ''].map((t) => h('th', {}, t))),
        rows.map((m) => {
          const cb = h('input', { type: 'checkbox' }); cb.checked = selected.has(m.method);
          cb.addEventListener('change', () => { cb.checked ? selected.add(m.method) : selected.delete(m.method); drawCompare(); });
          return h('tr', {},
            h('td', {}, cb), h('td', {}, h('b', {}, m.method)), h('td', {}, m.type),
            h('td', {}, m.mechanism || ''), h('td', { class: 'mono' }, m.targeting || ''),
            h('td', {}, badge(m.maturity || 'unknown', m.maturity === 'clinical' ? 'b-on' : m.maturity === 'in vivo' ? 'b-warn' : 'b-off')),
            h('td', { class: 'mono' }, m.first_seen || ''),
            h('td', {}, (m.key_pmids || []).slice(0, 3).map((p, i) => h('span', {}, i ? ', ' : '', h('a', { href: 'https://pubmed.ncbi.nlm.nih.gov/' + p + '/', target: '_blank', rel: 'noopener noreferrer' }, p)))),
            h('td', {}, h('button', { class: 'small ghost', on: { click: () => deepdive(m.method) } }, 'deep dive')));
        }))) : h('p', { class: 'mu' }, 'Catalog is empty. Click \u201cRefresh catalog\u201d to scan recent literature (several minutes).'));
    };
    const drawCompare = () => {
      if (selected.size < 2) { compareBox.replaceChildren(); return; }
      const cols = methods.filter((m) => selected.has(m.method));
      const field = (lbl, key) => h('tr', {}, h('th', {}, lbl), cols.map((m) => h('td', {}, Array.isArray(m[key]) ? (m[key] || []).join(', ') : (m[key] || ''))));
      compareBox.replaceChildren(h('h3', {}, 'Compare'), h('div', { class: 'wb-table-wrap' }, h('table', { class: 'wb-table' },
        h('tr', {}, h('th', {}, ''), cols.map((m) => h('th', {}, m.method))),
        field('Type', 'type'), field('Mechanism', 'mechanism'), field('Targeting', 'targeting'),
        field('Efficiency/specificity', 'efficiency_specificity'), field('Maturity', 'maturity'),
        field('First seen', 'first_seen'), field('Key PMIDs', 'key_pmids'))));
    };
    const load = async () => {
      try {
        const j = await api('methods/list'); methods = j.methods || [];
        info.textContent = methods.length + ' methods' + (j.last_refresh ? ' \u00b7 last refresh ' + j.last_refresh.replace('T', ' ').replace('Z', '') : '');
        const types = [...new Set(methods.map((m) => m.type))].sort();
        filterType.replaceChildren(h('option', { value: '' }, 'all types'), ...types.map((t) => h('option', { value: t }, t)));
        draw();
      } catch (e) { tableBox.replaceChildren(h('p', { class: 'neg' }, e.message)); }
    };
    const deepdive = async (method) => {
      const r = await act('methods/deepdive', { method });
      if (!r) return;
      trackMethods(jobBox, r.id);
    };
    const trackMethods = (box, id) => {
      clearInterval(researchPoll);
      const poll = async () => {
        try { const j = await api('research/status?workbench=methods&id=' + id); renderResult(box, j, 'methods', id);
          if (j.status === 'done' || j.status === 'error') { clearInterval(researchPoll); researchPoll = null; load(); } }
        catch (e) { clearInterval(researchPoll); box.replaceChildren(h('p', { class: 'neg' }, e.message)); }
      };
      poll(); researchPoll = setInterval(poll, 3000);
    };
    refreshBtn2.addEventListener('click', async () => {
      const r = await act('methods/refresh', {});
      if (!r) return;
      trackMethods(jobBox, r.id);
    });
    [filterType, filterText, sortSel].forEach((el) => el.addEventListener('input', draw));
    load();
  }

  async function libraryView(host, wb) {
    const q = h('input', { type: 'text', placeholder: 'Search this workbench\u2019s saved papers and passages' });
    const go = h('button', {}, 'Search library');
    const out = h('div', {});
    host.replaceChildren(
      h('p', { class: 'mu' }, 'The per-workbench vector library stores papers and embedded passages from past research runs (deduplicated), so later searches are fast and the \u201cnew since last run\u201d view works.'),
      h('div', { class: 'wb-rq' }, h('label', { class: 'wb-field' }, h('span', { class: 'wb-flabel' }, 'Library search'), q), go), out);
    const run2 = async () => {
      out.replaceChildren(h('p', { class: 'mu' }, 'searching\u2026'));
      try {
        const j = await api('research/library?workbench=' + wb + '&q=' + encodeURIComponent(q.value.trim()));
        const papers = j.papers || [], chunks = j.chunks || [];
        out.replaceChildren(
          h('h3', {}, `Papers (${papers.length})`),
          papers.length ? h('ol', { class: 'wb-srcs' }, papers.map((p) => h('li', {},
            p.url ? h('a', { href: p.url, target: '_blank', rel: 'noopener noreferrer' }, p.title || p.pmid || p.doi) : (p.title || p.pmid || p.doi),
            h('span', { class: 'mu' }, ` \u2014 ${[p.journal, p.year].filter(Boolean).join(' ')}${p.source ? ' \u00b7 ' + p.source : ''}${p.is_preprint ? ' \u00b7 preprint' : ''}`)))) : h('p', { class: 'mu' }, 'none'),
          h('h3', {}, `Matching passages (${chunks.length})`),
          h('div', {}, chunks.map((c) => h('div', { class: 'wb-chunk' }, h('span', { class: 'mu wb-sm' }, (c.pmid || '') + (c.score ? ' \u00b7 ' + c.score : '') + ' '), c.text))));
      } catch (e) { out.replaceChildren(h('p', { class: 'neg' }, e.message)); }
    };
    go.addEventListener('click', run2);
    q.addEventListener('keydown', (e) => { if (e.key === 'Enter') run2(); });
  }

  // Minimal, DOM-only (no innerHTML) markdown for model answers: headings, bullets, numbered items,
  // pipe tables and **bold**, with PMID citations linkified inside every text run.
  function renderAnswer(text, sources) {
    const out = h('div', { class: 'wb-answer wb-md' });
    const inline = (el, t) => {
      t.split(/(\*\*[^*]+\*\*)/).forEach((part) => {
        if (/^\*\*[^*]+\*\*$/.test(part)) { const b = h('b', {}); b.append(...linkify(part.slice(2, -2), sources).childNodes); el.append(b); }
        else if (part) el.append(...linkify(part, sources).childNodes);
      });
      return el;
    };
    const lines = String(text || '').split('\n'); let i = 0; let list = null;
    while (i < lines.length) {
      const ln = lines[i];
      if (/^\s*\|.*\|\s*$/.test(ln)) {
        const rows = []; while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) { rows.push(lines[i]); i++; }
        const tbl = h('table', { class: 'wb-mdt' });
        rows.filter((r) => !/^\s*\|[\s:|-]+\|\s*$/.test(r)).forEach((r, ri) => {
          const tr = h('tr', {}); r.trim().slice(1, -1).split('|').forEach((c) => tr.append(inline(h(ri === 0 ? 'th' : 'td', {}), c.trim()))); tbl.append(tr);
        });
        out.append(tbl); list = null; continue;
      }
      let m;
      if ((m = /^\s*#{1,6}\s+(.*)$/.exec(ln))) { out.append(inline(h('h4', {}), m[1])); list = null; }
      else if ((m = /^\s*(?:[-*\u2022]|\d+[.)])\s+(.*)$/.exec(ln))) {
        if (!list) { list = h('ul', {}); out.append(list); }
        list.append(inline(h('li', {}), m[1]));
      } else if (!ln.trim()) { list = null; }
      else { out.append(inline(h('p', {}), ln)); list = null; }
      i++;
    }
    return out;
  }
  function linkify(text, sources) {
    const byPmid = {}; (sources || []).forEach((s) => { byPmid[s.pmid] = s.url; });
    const div = h('div', { class: 'wb-answer' });
    const urlFor = (pid) => byPmid[pid] || ('https://pubmed.ncbi.nlm.nih.gov/' + pid + '/');
    // Match a PMID citation chunk, bracketed ([PMID 1, 2]) or bare (PMID 12345), and linkify each number.
    const re = /\[?\bPMID\b[:\s]*[0-9][0-9,\s]*/gi; let last = 0; let m;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) div.append(document.createTextNode(text.slice(last, m.index)));
      const seg = m[0]; const numRe = /[0-9]{4,9}/g; let il = 0; let nm;
      while ((nm = numRe.exec(seg)) !== null) {
        if (nm.index > il) div.append(document.createTextNode(seg.slice(il, nm.index)));
        div.append(h('a', { class: 'wb-cite', href: urlFor(nm[0]), target: '_blank', rel: 'noopener noreferrer' }, nm[0]));
        il = nm.index + nm[0].length;
      }
      if (il < seg.length) div.append(document.createTextNode(seg.slice(il)));
      last = m.index + m[0].length;
    }
    if (last < text.length) div.append(document.createTextNode(text.slice(last)));
    return div;
  }

  function tile(l, v, s) { return h('div', { class: 'tile' }, h('div', { class: 'l' }, l), h('div', { class: 'v' }, v), h('div', { class: 's' }, s)); }
  function pct(a) { return a.length ? (a[a.length - 1] * 100).toFixed(0) + '%' : ''; }
  function queryBox() {
    const inp = h('input', { value: 'node_load1' }); const out = h('pre', {}, '');
    const go = async () => { try { const j = await api('metrics?q=' + encodeURIComponent(inp.value)); out.textContent = JSON.stringify(j.data, null, 1); } catch (e) { out.textContent = e.message; } };
    return h('div', {}, h('div', { class: 'row' }, inp, h('button', { on: { click: go } }, 'Run')), out);
  }
  async function pauseScope(scope) {
    const txt = scope === 'all' ? 'Pause ALL models, including gpt-oss-20b (it wakes again on the next request), the planner, embedding and reranker?' : 'Pause every on-demand model and keep the pinned ones?';
    if (!(await confirmBox(txt))) return;
    let r = await api('bot/admin/models/pause', { scope }).catch((e) => e);
    if (!(r instanceof Error) && r.skipped.length && await confirmBox('Some models are busy:\n' + r.skipped.join('\n') + '\n\nStop them anyway?')) r = await api('bot/admin/models/pause', { scope, confirm: true }).catch((e) => e);
    status(r instanceof Error ? r.message : 'paused ' + (r.stopped.join(', ') || 'nothing'), !(r instanceof Error));
    if (current === 'models') render(); else pollModelBar();
  }
  // Compact model/RAM indicator in the header + warning banner (admin pages only), refreshed every 15 s.
  function updateModelBar(j) {
    const b = $('#mstat'); const w = $('#mwarn');
    if (!b || !w) return;
    if (!j || isMember) { b.hidden = true; w.hidden = true; return; }
    const over = j.running_gb > j.budget_gb; const low = j.mem_available_gb < j.headroom_gb;
    b.hidden = false;
    b.textContent = `models ${j.running_gb}/${j.budget_gb} GB \u00b7 ${j.mem_available_gb} GB free` + (j.focus ? ' \u00b7 focus' : '') + (j.swapping ? ' \u00b7 swapping\u2026' : '');
    b.className = 'mstat ghost small' + (over || low ? ' bad' : (j.focus || j.swapping ? ' warn' : ''));
    b.onclick = () => { location.hash = 'models'; };
    const kids = [];
    if (over || low) {
      const running = j.models.filter((m) => m.running);
      kids.push(h('b', {}, '\u26a0 ' + (j.warnings || []).join('; ')),
        h('div', { class: 'row' }, h('button', { class: 'small', on: { click: () => pauseScope('extra') } }, 'Pause extra models (keep pinned)'),
          h('button', { class: 'small danger', on: { click: () => pauseScope('all') } }, 'Pause all models'),
          running.map((m) => h('button', { class: 'small ghost', on: { click: async () => { const r = await act('bot/admin/models/stop', { instance: m.instance }, `Pause ${m.instance}${m.in_flight ? ' (it is busy right now)' : ''}?`); if (r) pollModelBar(); } } }, 'pause ' + m.instance))));
    }
    if (j.focus) kids.push(h('span', {}, '\u25ce Focus mode: only ', h('b', {}, j.focus.model), ' may run.'), h('button', { class: 'small', on: { click: async () => { const r = await act('bot/admin/models/focus', { model: 'off' }); if (r) { status('focus off', true); pollModelBar(); if (current === 'models') render(); } } } }, 'Turn off'));
    w.replaceChildren(...kids); w.hidden = !kids.length; w.classList.toggle('focus', !!j.focus && !(over || low));
  }
  let modelBarTimer = null;
  async function pollModelBar() {
    if (isMember || !me || me.stage !== 'full') return updateModelBar(null);
    try { updateModelBar(await api('bot/models')); } catch (e) { /* bot backend down: leave as is */ }
  }
  function startModelBar() { if (modelBarTimer) clearInterval(modelBarTimer); pollModelBar(); modelBarTimer = setInterval(() => { if (!document.hidden) pollModelBar(); }, 15000); }
  async function startModel(m, running) {
    const bigOn = running.find((r) => r.big);
    if (m.big && bigOn) {
      const r = await act('models/start', { instance: m.instance, swap: true }, `${bigOn.instance} is running. Stop it and start ${m.instance}? (one big model at a time)`);
      if (r) status(`swapped: stopped ${r.stopped.join(', ')}; ${m.instance} is loading`, true);
    } else {
      const r = await act('models/start', { instance: m.instance });
      if (r) status(`${m.instance}: ${r.status}`, true);
    }
    render();
  }

  // ------------------------------------------------------------------ Arcis bot (chat + medical research mode)
  // Backend: coven-bot (127.0.0.1:8072) behind /coven/api/bot/* (session + CSRF enforced by coven).
  const botTimers = new Set();
  const MED_ROLES = ['planner', 'synthesizer', 'verifier', 'embed', 'rerank'];
  const MED_NOTE = 'Research only \u2014 not medical advice. Literature triage by local models with PMID citations; verify against the originals and ask a clinician for medical decisions.';
  let botState = { conv: null, convs: [], models: null };

  async function botPanel(p) {
    const list = h('div', { class: 'bot-list' });
    const main = h('div', { class: 'bot-main' });
    const newChat = h('button', { class: 'small', on: { click: () => botNew('chat') } }, '+ New chat');
    const newMed = h('button', { class: 'small bot-medb', on: { click: () => botNew('med') } }, '+ Medical research');
    const chatView = h('div', { class: 'bot-wrap' }, h('aside', { class: 'bot-side' }, h('div', { class: 'row' }, newChat, isMember ? null : newMed), list), main);
    const otherView = h('div', { class: 'bot-view', hidden: true });
    const tabs = h('div', { class: 'bot-tabs', role: 'tablist' });
    const tab = (id, label) => h('button', { class: 'small bot-tab' + ((botState.view || 'chat') === id ? ' on' : ''), 'data-v': id, role: 'tab', on: { click: () => botView(id) } }, label);
    tabs.append(tab('chat', 'Chat'), tab('memory', 'Memory'), tab('routines', 'Routines'), tab('helpers', 'Helpers'));
    p.replaceChildren(
      h('div', { class: 'row' }, h('h1', {}, 'Arcis bot'), tabs, h('span', { class: 'mu wb-sm' }, isMember ? 'Our own open models on this server \u00b7 your chats, memory, routines, helpers and files are private to you' : 'Our own open models on this server \u00b7 read-only tools \u00b7 every message is audited')),
      chatView, otherView);
    botState.listEl = list; botState.mainEl = main; botState.chatView = chatView; botState.otherView = otherView; botState.tabs = tabs;
    if (botState.view && botState.view !== 'chat') { botState.models = await api('bot/models').catch(() => null); return botView(botState.view); }
    try { botState.models = await api('bot/models'); } catch (e) { main.replaceChildren(h('p', { class: 'neg' }, 'Arcis bot backend: ' + e.message)); return; }
    await botLoadList();
    const first = botState.conv && botState.convs.find((c) => c.id === botState.conv) ? botState.conv : (botState.convs[0] && botState.convs[0].id);
    if (first) botOpen(first); else botNew('chat');
  }

  async function botLoadList() {
    const j = await api('bot/convs'); botState.convs = j.convs || [];
    const el = botState.listEl; el.replaceChildren();
    if (!botState.convs.length) el.append(h('p', { class: 'mu wb-sm' }, 'No conversations yet.'));
    botState.convs.forEach((c) => {
      const del = h('button', { class: 'small ghost bot-x', title: 'Delete conversation', on: { click: async (e) => {
        e.stopPropagation();
        if (!(await confirmBox('Delete the conversation "' + c.title + '"? This cannot be undone.'))) return;
        try { await api('bot/conv/delete', { id: c.id }); if (botState.conv === c.id) botState.conv = null; await botLoadList(); if (!botState.conv) { const n = botState.convs[0]; if (n) botOpen(n.id); else botNew('chat'); } } catch (er) { status(er.message); }
      } } }, '\u00d7');
      el.append(h('div', { class: 'bot-ci' + (c.id === botState.conv ? ' on' : ''), on: { click: () => botOpen(c.id) } },
        h('div', { class: 'bot-ct' }, c.mode === 'med' ? badge('med', 'b-warn') : '', c.tag === 'ROUTINE' ? badge('routine', 'b-big') : '', ' ', c.title), del,
        h('div', { class: 'mu bot-cm' }, new Date(c.updated * 1000).toLocaleString())));
    });
  }

  async function botNew(mode) {
    try { const j = await api('bot/convs/new', { mode }); botState.conv = j.id; await botLoadList(); botOpen(j.id); } catch (e) { status(e.message); }
  }

  function botModelSelect(selected) {
    const mv = botState.models || { models: [] };
    const sel = h('select', { class: 'bot-msel', 'aria-label': 'chat model' });
    mv.models.filter((m) => m.kind === 'llm').forEach((m) => {
      const tag = m.blocked ? 'unavailable: focus mode' : m.running ? '\u25cf running' : (m.wake_on_demand ? 'wakes on demand' : (m.fits_with_swap ? 'starts on pick' : 'too big for the budget'));
      const o = h('option', { value: m.instance, disabled: m.blocked || (!m.running && !m.fits_with_swap) }, `${m.instance} (${m.peak_rss_gb} GB, ${tag})`);
      if (m.instance === selected) o.selected = true;
      sel.append(o);
    });
    return sel;
  }
  // Read-only model availability note (members and admin) above the chat.
  function modelNote(mv) {
    if (!mv) return null;
    if (mv.focus) return h('div', { class: 'mnote', role: 'note' }, `Focus mode is active: only ${mv.focus.model} is available right now. Other models are paused by the admin.`);
    if (mv.swapping) return h('div', { class: 'mnote warn', role: 'note' }, 'swapping model\u2026 ' + (mv.swapping.target ? 'starting ' + mv.swapping.target : '') + ' \u2014 replies start when it is loaded.');
    if ((mv.warnings || []).length) return h('div', { class: 'mnote warn', role: 'note' }, 'Models are busy and the server is short on memory; replies may be slow, and starting another model may be refused.');
    return null;
  }
  function botRolePickers(cat) {
    const box = h('div', { class: 'wb-grid wb-cols-3 wb-pickers bot-roles' });
    MED_ROLES.forEach((r) => box.append(modelPicker(r, cat)));
    return box;
  }

  async function botOpen(id) {
    botTimers.forEach((t) => clearInterval(t)); botTimers.clear();
    botState.conv = id;
    botState.listEl.querySelectorAll('.bot-ci').forEach((el, i) => el.classList.toggle('on', botState.convs[i] && botState.convs[i].id === id));
    let j; try { j = await api('bot/conv?id=' + id); } catch (e) { botState.mainEl.replaceChildren(h('p', { class: 'neg' }, e.message)); return; }
    const conv = j.conv; const med = conv.mode === 'med';
    const mv = botState.models;
    const msgs = h('div', { class: 'bot-msgs' });
    const ta = h('textarea', { class: 'bot-in', maxlength: med ? 500 : 8000, placeholder: med ? 'Medical research question (4\u2013500 chars), e.g. "What is known about HLA-DRB1 variants and PSC risk?"' : 'Message Arcis\u2026 (Enter to send, Shift+Enter for a new line)' });
    const send = h('button', {}, med ? 'Research' : 'Send');
    const stop = h('button', { class: 'ghost', hidden: true }, 'Stop');
    const hbar = h('div', { class: 'bot-hbar' });
    const abar = h('div', { class: 'bot-abar' });
    const finput = h('input', { type: 'file', hidden: true, multiple: true, accept: '.txt,.md,.markdown,.csv,.tsv,.json,.pdf' });
    const attach = h('button', { class: 'ghost small bot-attach', title: 'Attach text / Markdown / CSV / JSON / PDF (max 10 MB). Sequence files stay in the browser workbenches.', on: { click: () => finput.click() } }, '\ud83d\udcce Attach');
    const mic = h('button', { class: 'ghost small bot-mic', title: 'Record a voice message (transcribed by local whisper)' }, '\ud83c\udfa4 Voice');
    let head;
    let modelSel = null; let rolePickers = null; let toolsCb = null;
    if (med) {
      const cat = await loadModels();
      rolePickers = botRolePickers(cat);
      head = h('div', {},
        h('div', { class: 'bot-medlabel', role: 'note' }, '\u26a0 ', h('b', {}, 'Medical research mode'), ' \u2014 ' + MED_NOTE),
        h('details', { class: 'wb-mpd', open: true }, h('summary', {}, 'Models per role (planner, synthesizer, verifier, embeddings, reranker)'), rolePickers),
        h('p', { class: 'mu wb-sm' }, 'Each question runs the deep research engine (workbench med): PubMed, Europe PMC, OpenAlex, Semantic Scholar, Crossref, ClinicalTrials.gov, NCBI Gene, UniProt \u2192 embed + rerank \u2192 synthesis \u2192 independent verifier. Takes ~10\u201325 min on CPU; you can leave and come back.'));
    } else {
      modelSel = botModelSelect(conv.model || mv.default);
      toolsCb = h('input', { type: 'checkbox', checked: true });
      head = h('div', { class: 'row bot-head' }, h('span', { class: 'mu' }, 'Model'), modelSel,
        h('label', { class: 'wb-toggle bot-tools' }, toolsCb, h('span', {}, isMember ? 'tools (paper portfolios, recipes, Melos)' : 'tools (status, research, site)')),
        h('span', { class: 'mu wb-sm' }, `running ${mv.running_gb} / ${mv.budget_gb} GB budget \u00b7 ${mv.mem_available_gb} GB free`));
      const note = modelNote(mv);
      if (note) head = h('div', {}, head, note);
    }
    botState.mainEl.replaceChildren(h('div', { class: 'row' }, h('h2', { class: 'bot-title' }, conv.title), med ? badge('research only', 'b-warn') : badge('chat', 'b-on')),
      head, msgs, hbar, abar, h('div', { class: 'bot-compose' }, ta, h('div', { class: 'bot-cbtn' }, send, stop, ...(med ? [] : [attach, mic, finput]))));
    j.msgs.forEach((m) => msgs.append(botMsg(m, med)));
    msgs.scrollTop = msgs.scrollHeight;
    const running = j.msgs.find((m) => m.role === 'assistant' && (m.status === 'streaming' || m.status === 'running'));
    if (running) botFollow(running.id, msgs.lastChild, med, send, stop);
    const doSend = async (startModel) => {
      const text = ta.value.trim(); if (!text) return;
      if (med && text.length < 4) { status('type a longer question'); return; }
      const body = { conv: id, text, mode: med ? 'med' : 'chat' };
      if (med) { body.models = {}; rolePickers.querySelectorAll('select').forEach((s) => { body.models[s.getAttribute('data-role')] = s.value; }); }
      else { body.model = modelSel.value; body.tools = toolsCb.checked; if (startModel) body.start_model = true; }
      send.disabled = true;
      let r; try { r = await api('bot/send', body); } catch (e) { status(e.message); send.disabled = false; return; }
      ta.value = '';
      msgs.append(botMsg({ role: 'user', content: text, meta: {} }, med));
      const el = botMsg({ id: r.msg, role: 'assistant', content: '', status: med ? 'running' : 'streaming', model: r.model, meta: { mode: body.mode } }, med);
      msgs.append(el); msgs.scrollTop = msgs.scrollHeight;
      botFollow(r.msg, el, med, send, stop, () => doSend(true));
      botLoadList();
    };
    if (!med) {   // background helpers: re-open the chat when one of this conversation's helpers posts its result
      let known = null;
      const hp = async () => {
        if (botState.conv !== id || !send.isConnected) { clearInterval(ht); botTimers.delete(ht); return; }
        let r; try { r = await api('bot/helpers?conv=' + id); } catch (e) { return; }
        const fin = r.helpers.filter((x) => x.result_msg).length; const act = r.helpers.filter((x) => x.status === 'queued' || x.status === 'running');
        hbar.replaceChildren(...act.map((x) => h('span', { class: 'mu wb-sm bot-hrun' }, badge('helper', 'b-big'), ' ' + x.status + (x.step ? ' step ' + x.step + '/' + r.max_steps : '') + (x.note ? ' (' + x.note + ')' : '') + ': ' + x.task.slice(0, 80))));
        if (known !== null && fin > known && !send.disabled) { clearInterval(ht); botTimers.delete(ht); botOpen(id); return; }
        known = fin;
      };
      const ht = setInterval(hp, 8000); botTimers.add(ht); hp();
    }
    if (!med) botWireFiles(id, abar, finput, ta, mic);
    send.addEventListener('click', () => doSend(false));
    ta.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !med) { e.preventDefault(); doSend(false); } });
    stop.addEventListener('click', async () => { if (stop.dataset.msg) { try { await api('bot/stop', { msg: stop.dataset.msg }); } catch (e) { status(e.message); } } });
  }

  // ---- sub-views: Memory + Routines (GOJ-7 step 2a)
  function botView(id) {
    botTimers.forEach((t) => clearInterval(t)); botTimers.clear();
    botState.view = id;
    botState.tabs.querySelectorAll('.bot-tab').forEach((b) => b.classList.toggle('on', b.getAttribute('data-v') === id));
    botState.chatView.hidden = id !== 'chat'; botState.otherView.hidden = id === 'chat';
    if (id === 'chat') { botLoadList().then(() => { const c = botState.conv || (botState.convs[0] && botState.convs[0].id); if (c) botOpen(c); else botNew('chat'); }); return; }
    if (id === 'memory') return botMemory(botState.otherView);
    if (id === 'routines') return botRoutines(botState.otherView);
    if (id === 'helpers') return botHelpers(botState.otherView);
  }
  const FACT_TYPES = ['profile', 'behavior', 'project', 'world'];
  const typeSel = (v) => { const s = h('select', { class: 'bot-tsel' }); FACT_TYPES.forEach((t) => { const o = h('option', { value: t }, t); if (t === v) o.selected = true; s.append(o); }); return s; };
  async function botMemory(el) {
    const q = h('input', { type: 'search', placeholder: 'Search memory (semantic, local qwen3-embedding)\u2026', class: 'bot-msearch' });
    const tf = h('select', { class: 'bot-tsel' }, h('option', { value: '' }, 'all types'), ...FACT_TYPES.map((t) => h('option', { value: t }, t)));
    const list = h('div', {}); const info = h('span', { class: 'mu wb-sm' });
    const nf = h('input', { type: 'text', maxlength: 600, placeholder: 'Add a fact, e.g. "Prefers answers in bullet points"' }); const nt = typeSel('profile');
    const add = h('button', { class: 'small' }, 'Add fact');
    const load = async () => {
      let j; try { j = await api('bot/memory?q=' + encodeURIComponent(q.value.trim()) + '&type=' + tf.value); } catch (e) { list.replaceChildren(h('p', { class: 'neg' }, e.message)); return; }
      info.textContent = `${j.facts.length} shown \u00b7 ${j.total} stored \u00b7 ${j.method === 'all' ? 'newest first' : 'ranked by ' + j.method}`;
      if (!j.facts.length) { list.replaceChildren(h('p', { class: 'mu' }, j.total ? 'No matching facts.' : 'No facts yet. Tell Arcis something to remember in a chat, or add one here.')); return; }
      const rows = j.facts.map((f) => {
        const txt = h('td', { class: 'bot-ftxt' }, f.fact);
        const edit = h('button', { class: 'small ghost' }, 'Edit');
        const del = h('button', { class: 'small danger' }, 'Delete');
        const tr = h('tr', {}, h('td', { class: 'mu' }, '#' + f.id), h('td', {}, badge(f.type, f.type === 'behavior' ? 'b-warn' : f.type === 'project' ? 'b-big' : 'b-on')), txt,
          h('td', { class: 'mu wb-sm' }, (f.via === 'tool' ? 'by Arcis' : 'by you') + (f.source_conv ? ' \u00b7 chat ' + f.source_conv.slice(0, 6) : '') + (f.score !== undefined ? ' \u00b7 score ' + f.score : '')),
          h('td', { class: 'mu wb-sm' }, new Date(f.updated * 1000).toLocaleString()), h('td', { class: 'bot-fact-act' }, edit, ' ', del));
        edit.addEventListener('click', () => {
          const ti = h('textarea', { maxlength: 600 }, f.fact); const ts = typeSel(f.type);
          const save = h('button', { class: 'small' }, 'Save'); const cancel = h('button', { class: 'small ghost' }, 'Cancel');
          txt.replaceChildren(ti, h('div', { class: 'row' }, ts, save, cancel));
          cancel.addEventListener('click', load);
          save.addEventListener('click', async () => { try { await api('bot/memory/update', { id: f.id, fact: ti.value, type: ts.value }); status('fact updated', true); load(); } catch (e) { status(e.message); } });
        });
        del.addEventListener('click', async () => { if (!(await confirmBox('Delete fact #' + f.id + '?\n\n' + f.fact))) return; try { await api('bot/memory/delete', { id: f.id }); status('fact deleted', true); load(); } catch (e) { status(e.message); } });
        return tr;
      });
      list.replaceChildren(h('table', { class: 'bot-ftab' }, h('tr', {}, ['id', 'type', 'fact', 'source', 'updated', ''].map((t) => h('th', {}, t))), rows));
    };
    add.addEventListener('click', async () => { if (!nf.value.trim()) return; try { await api('bot/memory/add', { fact: nf.value, type: nt.value }); nf.value = ''; status('fact saved', true); load(); } catch (e) { status(e.message); } });
    let deb = null; q.addEventListener('input', () => { clearTimeout(deb); deb = setTimeout(load, 350); }); tf.addEventListener('change', load);
    el.replaceChildren(h('div', { class: 'bot-main' },
      h('div', { class: 'row' }, h('h2', { class: 'bot-title' }, 'Long-term memory'), info),
      h('p', { class: 'mu wb-sm' }, 'Facts Arcis keeps across conversations. Before each reply the most relevant ones (embedding similarity) are added to its instructions. Arcis can remember, recall and forget with tools; every change is audited. Secrets are refused.'),
      h('div', { class: 'row bot-mrow' }, q, tf), h('div', { class: 'row bot-mrow' }, nf, nt, add), list));
    load();
  }
  async function botRoutines(el) {
    const list = h('div', {}); const sched = h('div', { class: 'mu wb-sm' });
    const form = h('div', { class: 'bot-rform' });
    const load = async () => {
      let j; try { j = await api('bot/routines'); } catch (e) { list.replaceChildren(h('p', { class: 'neg' }, e.message)); return; }
      const sc = j.scheduler || {};
      sched.textContent = `Scheduler: ${sc.running ? 'running a routine now' : 'idle'} \u00b7 last check ${sc.last_tick_et || '\u2013'} \u00b7 ${sc.busy ? 'would skip now: ' + sc.busy : 'ready'} \u00b7 times are ${j.timezone}`;
      if (!j.routines.length) { list.replaceChildren(h('p', { class: 'mu' }, 'No routines yet.')); return; }
      list.replaceChildren(h('table', { class: 'bot-rtab' }, h('tr', {}, ['routine', 'schedule', 'state', 'model', 'last run', ''].map((t) => h('th', {}, t))),
        j.routines.map((r) => {
          const tog = h('button', { class: 'small' + (r.enabled ? ' ghost' : '') }, r.enabled ? 'Pause' : 'Enable');
          const run = h('button', { class: 'small' }, 'Run now'); const ed = h('button', { class: 'small ghost' }, 'Edit'); const del = h('button', { class: 'small danger' }, 'Delete');
          tog.addEventListener('click', async () => {
            if (!r.enabled && !(await confirmBox(`Enable "${r.name}"?\nIt will run "${r.cron}" (America/New_York) on ${r.model}. Runs are skipped while research jobs run or RAM is tight.`))) return;
            try { await api('bot/routines/toggle', { id: r.id, enabled: !r.enabled }); load(); } catch (e) { status(e.message); } });
          run.addEventListener('click', async () => { try { const x = await api('bot/routines/run', { id: r.id }); status('queued' + (x.note ? ' \u2014 ' + x.note : ''), true); setTimeout(load, 1500); } catch (e) { status(e.message); } });
          ed.addEventListener('click', () => fillForm(r));
          del.addEventListener('click', async () => { if (!(await confirmBox('Delete routine "' + r.name + '"? Its past conversations are kept.'))) return; try { await api('bot/routines/delete', { id: r.id }); load(); } catch (e) { status(e.message); } });
          const last = r.last_run_et ? h('div', {}, badge(r.last_status || '?', r.last_status === 'done' ? 'b-on' : r.last_status === 'running' ? 'b-big' : 'b-warn'), ' ', h('span', { class: 'mu wb-sm' }, r.last_run_et + (r.last_seconds ? ' \u00b7 ' + r.last_seconds + 's' : '')),
            r.last_conv ? h('div', {}, h('a', { href: '#bot', class: 'wb-sm', on: { click: (e) => { e.preventDefault(); botState.conv = r.last_conv; botView('chat'); } } }, 'open conversation')) : '',
            r.last_result ? h('div', { class: 'mu wb-sm bot-rres' }, r.last_result.slice(0, 220)) : '') : h('span', { class: 'mu' }, 'never');
          return h('tr', {}, h('td', {}, h('b', {}, r.name), r.created_via === 'tool' ? ' ' : '', r.created_via === 'tool' ? badge('proposed by Arcis', 'b-big') : '', h('div', { class: 'mu wb-sm bot-rres' }, r.prompt.slice(0, 160))),
            h('td', {}, h('code', {}, r.cron), h('div', { class: 'mu wb-sm' }, r.enabled ? 'next: ' + (r.next_run_et || '\u2013') : '')),
            h('td', {}, badge(r.enabled ? 'enabled' : 'paused', r.enabled ? 'b-on' : 'b-off')), h('td', { class: 'wb-sm' }, r.model + (r.tools ? '' : ' (no tools)')),
            h('td', {}, last), h('td', { class: 'bot-fact-act' }, tog, ' ', run, ' ', ed, ' ', del));
        })));
    };
    const fillForm = (r) => {
      r = r || {};
      const name = h('input', { type: 'text', maxlength: 80, value: r.name || '', placeholder: 'Morning status' });
      const prompt = h('textarea', { maxlength: 4000, placeholder: 'What Arcis should do each run, e.g. "Check the engine, models and tunnel and summarize anything unhealthy in 3 bullets."' }, r.prompt || '');
      const cron = h('input', { type: 'text', value: r.cron || '0 8 * * 1-5', class: 'bot-cron' });
      const prev = h('span', { class: 'mu wb-sm' });
      const msel = botModelSelect(r.model || (botState.models && botState.models.default) || 'gpt-oss-20b');
      const tools = h('input', { type: 'checkbox', checked: r.tools !== false });
      const save = h('button', {}, r.id ? 'Save changes' : 'Create (paused)'); const cancel = h('button', { class: 'ghost' }, 'Cancel');
      const pv = async () => { try { const j = await api('bot/routines/preview?cron=' + encodeURIComponent(cron.value)); prev.textContent = 'next: ' + j.next.join(' \u00b7 '); prev.className = 'mu wb-sm'; } catch (e) { prev.textContent = e.message; prev.className = 'neg wb-sm'; } };
      cron.addEventListener('input', pv); pv();
      cancel.addEventListener('click', () => form.replaceChildren(newBtn));
      save.addEventListener('click', async () => {
        const body = { name: name.value, prompt: prompt.value, cron: cron.value, model: msel.value, tools: tools.checked };
        try { if (r.id) await api('bot/routines/update', Object.assign({ id: r.id }, body)); else await api('bot/routines/new', body); status(r.id ? 'routine saved' : 'routine created (paused)', true); form.replaceChildren(newBtn); load(); } catch (e) { status(e.message); }
      });
      form.replaceChildren(h('div', { class: 'card' }, h('h3', { class: 'wb-m0' }, r.id ? 'Edit routine' : 'New routine'),
        h('label', {}, 'Name', name), h('label', {}, 'Prompt', prompt),
        h('div', { class: 'row' }, h('label', {}, 'Schedule (cron: min hour day month weekday, America/New_York)', cron), prev),
        h('div', { class: 'row' }, h('span', { class: 'mu' }, 'Model'), msel, h('label', { class: 'wb-toggle bot-tools' }, tools, h('span', {}, isMember ? 'tools (paper portfolios, recipes, Melos)' : 'tools (status, research, site)'))),
        h('p', { class: 'mu wb-sm' }, 'New routines start paused. Routines never start or swap models: pick one that is running. One routine at a time; a run is skipped while a research job runs or RAM is tight.'),
        h('div', { class: 'row' }, save, cancel)));
    };
    const newBtn = h('button', { class: 'small', on: { click: () => fillForm(null) } }, '+ New routine');
    form.replaceChildren(newBtn);
    el.replaceChildren(h('div', { class: 'bot-main' }, h('div', { class: 'row' }, h('h2', { class: 'bot-title' }, 'Routines')), sched,
      h('p', { class: 'mu wb-sm' }, 'Saved prompts Arcis runs on a schedule. Each run becomes a conversation tagged ROUTINE. Arcis can propose routines with a tool; they are always created paused.'),
      form, list));
    load();
    const t = setInterval(load, 10000); botTimers.add(t);
  }

  // ---- uploads + voice (GOJ-7 step 2b): files go up in base64 parts of <= 512 KiB (Caddy/coven limit requests to 1 MB)
  const hexOf = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
  function b64(u8) { let s = ''; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); }
  async function botSendBlob(kind, buf, begin, onProg) {
    const sha = hexOf(await crypto.subtle.digest('SHA-256', buf));
    const b = await api('bot/' + kind + '/begin', Object.assign({ size: buf.byteLength, sha256: sha }, begin));
    const pb = b.part_bytes; const u8 = new Uint8Array(buf);
    for (let i = 0; i < b.parts; i++) { await api('bot/' + kind + '/part', { id: b.id, idx: i, data: b64(u8.subarray(i * pb, (i + 1) * pb)) }); if (onProg) onProg(Math.min(buf.byteLength, (i + 1) * pb), buf.byteLength); }
    return api('bot/' + kind + '/finish', { id: b.id });
  }
  function botWireFiles(conv, abar, finput, ta, mic) {
    const kb = (n) => n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
    let ut = null;
    const load = async () => {
      if (!abar.isConnected) { if (ut) { clearInterval(ut); botTimers.delete(ut); } return; }
      let j; try { j = await api('bot/uploads?conv=' + conv); } catch (e) { return; }
      abar.replaceChildren(...j.uploads.filter((u) => u.status !== 'deleted').map((u) => {
        const x = h('button', { class: 'small ghost bot-x', title: 'Remove file', on: { click: async () => { if (!(await confirmBox('Remove "' + u.name + '" from this chat? The stored copy is deleted.'))) return; try { await api('bot/uploads/delete', { id: u.id }); load(); } catch (e) { status(e.message); } } } }, '\u00d7');
        const cls = { ready: 'b-on', processing: 'b-big', error: 'b-warn', rejected: 'b-warn' }[u.status] || 'b-off';
        return h('span', { class: 'bot-file', title: u.note || '' }, '\ud83d\udcc4 ', u.name, ' ', h('span', { class: 'mu wb-sm' }, kb(u.size) + (u.chars ? ' \u00b7 ' + u.chars.toLocaleString() + ' chars' : '') + (u.chunks ? ' \u00b7 ' + u.chunks + ' chunks' : '')), ' ', badge(u.status, cls), u.note ? h('span', { class: 'mu wb-sm' }, ' ' + u.note.slice(0, 120)) : '', x);
      }));
      const busy = j.uploads.some((u) => u.status === 'processing');
      if (busy && !ut) { ut = setInterval(load, 3000); botTimers.add(ut); } else if (!busy && ut) { clearInterval(ut); botTimers.delete(ut); ut = null; }
    };
    load();
    finput.addEventListener('change', async () => {
      for (const f of [...finput.files]) {
        if (f.size > 10 * 1048576) { status(f.name + ': larger than 10 MB'); continue; }
        const prog = h('span', { class: 'bot-file mu' }, '\u2191 ' + f.name + ' 0%'); abar.append(prog);
        try { await botSendBlob('uploads', await f.arrayBuffer(), { conv, name: f.name }, (a, b) => { prog.textContent = '\u2191 ' + f.name + ' ' + Math.round(100 * a / b) + '%'; }); status(f.name + ' uploaded; indexing\u2026', true); }
        catch (e) { status(f.name + ': ' + e.message); }
        prog.remove(); load();
      }
      finput.value = '';
    });
    // voice: record 16 kHz mono WAV in the browser (max 120 s), send it to the local whisper, put the text in the input box
    let rec = null;
    api('bot/voice').then((v) => { if (!v.available) { mic.disabled = true; mic.title = 'Voice is off (whisper-server not running)'; } }).catch(() => {});
    const stopRec = async () => {
      const r = rec; rec = null; clearTimeout(r.timer); r.proc.disconnect(); r.src.disconnect(); r.stream.getTracks().forEach((t) => t.stop());
      const rate = r.ctx.sampleRate; await r.ctx.close();
      const n = r.chunks.reduce((a, c) => a + c.length, 0); const all = new Float32Array(n); let o = 0; r.chunks.forEach((c) => { all.set(c, o); o += c.length; });
      const ratio = rate / 16000; const m = Math.floor(n / ratio); const pcm = new Int16Array(m);
      for (let i = 0; i < m; i++) { const a = Math.floor(i * ratio), b = Math.min(n, Math.floor((i + 1) * ratio)); let sum = 0; for (let k = a; k < b; k++) sum += all[k]; const v = Math.max(-1, Math.min(1, sum / Math.max(1, b - a))); pcm[i] = v < 0 ? v * 0x8000 : v * 0x7fff; }
      const wav = new ArrayBuffer(44 + pcm.length * 2); const dv = new DataView(wav);
      const ws = (off, str) => { for (let i = 0; i < str.length; i++) dv.setUint8(off + i, str.charCodeAt(i)); };
      ws(0, 'RIFF'); dv.setUint32(4, 36 + pcm.length * 2, true); ws(8, 'WAVE'); ws(12, 'fmt '); dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
      dv.setUint32(24, 16000, true); dv.setUint32(28, 32000, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true); ws(36, 'data'); dv.setUint32(40, pcm.length * 2, true);
      new Int16Array(wav, 44).set(pcm);
      mic.textContent = '\u2026 transcribing'; mic.disabled = true; const t0 = Date.now();
      try {
        const f = await botSendBlob('voice', wav, {});
        let res = { status: 'transcribing' };
        while (res.status === 'transcribing' && Date.now() - t0 < 240000) { await new Promise((ok) => setTimeout(ok, 1000)); res = await api('bot/voice/result?id=' + f.id); }
        if (res.status === 'done') { ta.value = (ta.value ? ta.value.trimEnd() + ' ' : '') + res.text; ta.focus(); status(res.text ? `transcribed ${res.audio_seconds}s of audio in ${res.seconds}s (local whisper)` : 'no speech recognized', true); }
        else status(res.error || 'transcription timed out');
      } catch (e) { status('voice: ' + e.message); }
      mic.textContent = '\ud83c\udfa4 Voice'; mic.disabled = false; mic.classList.remove('rec');
    };
    mic.addEventListener('click', async () => {
      if (rec) return stopRec();
      let stream; try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } }); } catch (e) { status('microphone: ' + e.message); return; }
      const ctx = new AudioContext(); const src = ctx.createMediaStreamSource(stream); const proc = ctx.createScriptProcessor(4096, 1, 1);
      const chunks = []; proc.onaudioprocess = (ev) => chunks.push(new Float32Array(ev.inputBuffer.getChannelData(0)));
      src.connect(proc); proc.connect(ctx.destination);
      rec = { ctx, src, proc, stream, chunks, timer: setTimeout(() => { if (rec) stopRec(); }, 120000) };
      mic.textContent = '\u25a0 Stop (max 2 min)'; mic.classList.add('rec');
    });
  }

  async function botHelpers(el) {
    const list = h('div', {}); const st = h('p', { class: 'mu wb-sm' });
    const load = async () => {
      let j; try { j = await api('bot/helpers'); } catch (e) { list.replaceChildren(h('p', { class: 'neg' }, e.message)); return; }
      st.textContent = (j.state.running ? 'running: helper ' + j.state.running : 'idle') + (j.state.waiting ? ' \u00b7 waiting: ' + j.state.waiting : '') + ' \u00b7 max ' + j.max_steps + ' model steps per helper \u00b7 one at a time (shared with routines)';
      if (!j.helpers.length) { list.replaceChildren(h('p', { class: 'mu' }, 'No helpers yet. In a chat, ask Arcis to "delegate" a slow task (e.g. "have a helper check the research logs and summarize errors").')); return; }
      const cls = { done: 'b-on', running: 'b-big', queued: 'b-off', error: 'b-warn', cancelled: 'b-off' };
      list.replaceChildren(h('table', { class: 'bot-rtab bot-htab' }, h('tr', {}, ['task', 'model', 'status', 'steps', 'result', ''].map((t) => h('th', {}, t))),
        ...j.helpers.map((x) => {
          const cancel = (x.status === 'queued' || x.status === 'running') ? h('button', { class: 'small ghost', on: { click: async () => { if (!(await confirmBox('Cancel this helper?\n\n' + x.task.slice(0, 300)))) return; try { await api('bot/helpers/cancel', { id: x.id }); status('helper cancelled', true); load(); } catch (e) { status(e.message); } } } }, 'Cancel') : '';
          const open = h('a', { href: '#bot', class: 'wb-sm', on: { click: (e) => { e.preventDefault(); botState.conv = x.conv; botView('chat'); } } }, 'open chat');
          return h('tr', {}, h('td', {}, h('div', {}, x.task.slice(0, 220)), h('div', { class: 'mu wb-sm' }, new Date(x.created * 1000).toLocaleString() + ' \u00b7 ' + x.id)),
            h('td', { class: 'mono wb-sm' }, x.model),
            h('td', {}, badge(x.status, cls[x.status] || 'b-off'), x.phase ? h('div', { class: 'mu wb-sm' }, x.phase) : '', x.note ? h('div', { class: 'mu wb-sm' }, x.note) : '', x.seconds ? h('div', { class: 'mu wb-sm' }, x.seconds + 's') : ''),
            h('td', { class: 'wb-sm' }, x.steps.map((s) => h('div', { class: 'mono' }, s.step + ': ' + s.name))),
            h('td', { class: 'wb-sm bot-rres' }, x.error ? h('span', { class: 'neg' }, x.error) : (x.result || '').slice(0, 260)),
            h('td', { class: 'bot-fact-act' }, cancel, ' ', open));
        })));
    };
    el.replaceChildren(h('div', { class: 'bot-main' }, h('div', { class: 'row' }, h('h2', { class: 'bot-title' }, 'Background helpers')), st,
      h('p', { class: 'mu wb-sm' }, 'Arcis can hand slow tasks to a helper with the delegate tool. A helper uses the read-only tools, memory recall, research start/status and upload search, cannot create routines or delegate further, never starts models, and posts its report into the conversation it came from. Helpers wait while a research job runs, a routine runs, or RAM is under 3 GB.'),
      list));
    load();
    const t = setInterval(load, 5000); botTimers.add(t);
  }

  function botMsg(m, med) {
    const who = m.role === 'user' ? 'You' : ('Arcis' + (m.model ? ' \u00b7 ' + m.model : ''));
    const el = h('div', { class: 'bot-m bot-' + m.role, 'data-id': m.id || '' });
    el.append(h('div', { class: 'bot-who mu' }, who));
    const body = h('div', { class: 'bot-body' });
    el.append(body);
    botFill(el, m, med);
    return el;
  }
  function botFill(el, m, med) {
    const body = el.querySelector('.bot-body'); const meta = m.meta || {};
    body.replaceChildren();
    if (m.role === 'user') { body.append(h('div', { class: 'bot-txt' }, m.content)); return; }
    if (meta.helper) body.append(h('div', { class: 'wb-sm bot-helperchip' }, badge('helper', 'b-big'), ' background helper ' + meta.helper + (meta.seconds ? ' \u00b7 ' + meta.seconds + 's' : '')));
    if (meta.memory && meta.memory.length) body.append(h('div', { class: 'mu wb-sm bot-memchip' }, 'memory: ' + meta.memory.length + ' fact(s) loaded (#' + meta.memory.join(', #') + ')'));
    (meta.tools || []).forEach((t) => body.append(botToolChip(t)));
    if (meta.mode === 'med' && meta.job && m.status === 'done') {
      const box = h('div', {}, h('p', { class: 'mu' }, 'loading research result\u2026'));
      body.append(box);
      api('research/status?workbench=med&id=' + meta.job).then((j) => { renderResult(box, j, 'med', meta.job); box.prepend(h('div', { class: 'bot-medlabel' }, '\u26a0 ' + MED_NOTE)); }).catch((e) => box.replaceChildren(h('p', { class: 'neg' }, e.message)));
      return;
    }
    if (m.content) body.append(renderAnswer(m.content, []));
    if (m.status === 'error') body.append(h('p', { class: 'neg' }, 'Error: ' + (meta.error || 'unknown')));
    if (m.status === 'stopped') body.append(h('p', { class: 'mu wb-sm' }, '(stopped)'));
    if (m.status === 'needs_confirm') body.append(h('p', { class: 'warn' }, meta.confirm || 'model needs to be started'));
    if (m.status === 'done' && meta.seconds) body.append(h('div', { class: 'mu bot-stat' }, `${meta.seconds}s${meta.gen_tps ? ' \u00b7 ' + meta.gen_tps.toFixed(1) + ' tok/s' : ''}`));
  }
  function botToolChip(t) {
    return h('details', { class: 'bot-tool' }, h('summary', {}, '\u2699 ' + t.name + (t.args && Object.keys(t.args).length ? ' ' + JSON.stringify(t.args) : '')),
      h('pre', { class: 'bot-tres' }, t.result || ''));
  }

  function botFollow(mid, el, med, send, stop, retryStart) {
    const body = el.querySelector('.bot-body');
    const live = h('div', { class: 'bot-txt' }); const phase = h('div', { class: 'mu bot-phase' }, med ? 'queued' : 'starting\u2026');
    const tools = h('div', {}); const prog = h('div', { class: 'wb-prog' }, h('span', {}));
    body.replaceChildren(tools, live, phase);
    if (med) { body.prepend(h('div', { class: 'bot-medlabel' }, '\u26a0 ' + MED_NOTE)); body.append(prog); }
    send.disabled = true; stop.hidden = false; stop.dataset.msg = mid;
    let text = ''; let seen = 0;
    const msgs = el.parentElement;
    const tick = async () => {
      let r; try { r = await api('bot/poll?msg=' + mid + '&since=' + text.length); } catch (e) { clearInterval(t); botTimers.delete(t); phase.textContent = e.message; send.disabled = false; stop.hidden = true; return; }
      (r.events || []).slice(seen).forEach((ev) => { if (ev.t === 'tool') tools.append(botToolChip(ev)); else tools.append(h('div', { class: 'mu wb-sm' }, ev.text || '')); });
      seen = Math.max(seen, (r.events || []).length);
      if (!med && r.delta) { text += r.delta; live.replaceChildren(renderAnswer(text, [])); if (msgs) msgs.scrollTop = msgs.scrollHeight; }
      if (med) {
        phase.textContent = `stage: ${r.phase || r.status} \u00b7 ${r.progress || 0}%${r.job ? ' \u00b7 job ' + r.job : ''}${r.elapsed ? ' \u00b7 ' + Math.round(r.elapsed) + 's' : ''}`;
        prog.firstChild.style.width = (r.progress || 0) + '%';
      } else phase.textContent = r.phase ? r.phase + (r.elapsed ? ` \u00b7 ${Math.round(r.elapsed)}s` : '') + (r.research_busy ? ' \u00b7 a research job is using the CPU, replies are slower' : '') : '';
      if (r.done) {
        clearInterval(t); botTimers.delete(t); send.disabled = false; stop.hidden = true;
        try {
          const j = await api('bot/conv?id=' + botState.conv);
          const m = j.msgs.find((x) => x.id === mid);
          if (m) {
            botFill(el, m, med);
            if (m.status === 'needs_confirm' && retryStart) {
              const b = h('button', { class: 'small', on: { click: async () => { if (await confirmBox((m.meta && m.meta.confirm) + '\n\nStart it now (counts against the 20 GB budget)?')) retryStart(); } } }, 'Start model and resend');
              el.querySelector('.bot-body').append(b);
            }
          }
        } catch (e) { phase.textContent = e.message; }
      }
    };
    const t = setInterval(tick, med ? 3000 : 500); botTimers.add(t); tick();
  }
  boot();
})();
