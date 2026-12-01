'use strict';
/* Site sign-in chrome + shared nav (coven SSO). Portfolios, recipes, Melos, house pages,
   the member home and the coven console load this file.
   Extends the phase-4 sign-in bar: shared links to every member section, plus
   "Signed in as <name>" + Account + Sign out, or "Sign in" which returns to this page
   after the coven login (/coven/?next=<same-origin path>). DOM via textContent only; CSP script-src 'self'. */
(function () {
  if (window.covenChrome) return;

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

  const isPortfolios = location.pathname === '/portfolios.html';
  const onCoven = location.pathname === '/coven' || location.pathname === '/coven/' || location.pathname === '/coven/index.html';
  const onMelos = location.pathname === '/melos' || location.pathname === '/melos/' || location.pathname.startsWith('/melos/');
  let state = null;
  let host = null;

  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
  function here() { return safeNext(location.pathname + location.search) || safeNext(location.pathname) || '/home/'; }
  function loginHref() { return '/coven/?next=' + encodeURIComponent(here()); }

  function pathOn(p) { return location.pathname === p; }
  function navSpec() {
    const p = location.pathname;
    const hash = location.hash || '';
    const covenHash = onCoven ? hash : '';
    const home = p === '/home' || p === '/home/' || p.startsWith('/home/');
    const recipes = p === '/recipes' || p === '/recipes/' || p.startsWith('/recipes/');
    const chatOn = onCoven && (covenHash === '' || covenHash === '#' || covenHash === '#bot');
    const trading = p === '/trading' || p === '/trading/' || p.startsWith('/trading/')
      || isPortfolios
      || p === '/' || p === '/index.html'
      || pathOn('/live.html') || pathOn('/health.html') || pathOn('/analytics.html')
      || pathOn('/research.html') || pathOn('/about.html')
      || p.startsWith('/run/') || p.startsWith('/data/')
      || p === '/arcis' || p.startsWith('/arcis/')
      || (onCoven && (covenHash === '#paper' || covenHash === '#backtest'));
    return [
      ['/home/', 'Home', home],
      ['/coven/#bot', 'Chat', chatOn],
      ['/trading/', 'Trading', trading],
      ['/recipes/', 'Recipes', recipes],
      ['/melos/', 'Melos', onMelos],
    ];
  }

  async function getJSON(path) {
    const r = await fetch(path, { credentials: 'same-origin', cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }
  async function postJSON(path, headers) {
    return fetch(path, { method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: Object.assign({ 'Content-Type': 'application/json' }, headers), body: '{}' });
  }

  // Sign out of the site: ends the coven site login (all devices, plus the console session if this browser has one),
  // then the Discord session on the community app, if any. Never throws.
  async function signOut() {
    let st = null;
    try { st = await getJSON('/api/coven/status'); } catch (e) { st = null; }
    let ccsrf = '';
    try { const m = await fetch('/coven/api/me', { credentials: 'same-origin', cache: 'no-store' }); if (m.ok) ccsrf = (await m.json()).csrf || ''; } catch (e) { ccsrf = ''; }
    try { await postJSON('/coven/api/logout', ccsrf ? { 'X-Coven-CSRF': ccsrf } : {}); } catch (e) { /* offline */ }
    if (st && st.csrf) { try { await postJSON('/api/logout', { 'X-CSRF-Token': st.csrf }); } catch (e) { /* no Discord session */ } }
    state = null;
  }

  function mount() {
    if (host && host.isConnected) return host;
    host = document.getElementById('coven-chrome');
    if (!host) {
      host = el('div', 'coven-chrome');
      host.id = 'coven-chrome';
      if (onCoven) {
        host.classList.add('cc-covenbar');
        const banner = document.getElementById('banner');
        const header = document.querySelector('body > header, header');
        if (banner && banner.parentNode) banner.insertAdjacentElement('afterend', host);
        else if (header && header.parentNode) header.insertAdjacentElement('beforebegin', host);
        else document.body.insertBefore(host, document.body.firstChild);
      } else {
        const header = document.querySelector('body > header, header');
        if (header && !onMelos) header.appendChild(host);
        else { host.classList.add('cc-float'); document.body.appendChild(host); }
        if (!onMelos) document.body.classList.add('cc-unified');
      }
    }
    host.setAttribute('role', 'navigation');
    host.setAttribute('aria-label', 'Site');
    return host;
  }

  function renderNav(nav) {
    nav.replaceChildren();
    for (const [href, label, on] of navSpec()) {
      const a = el('a', on ? 'on' : '', label);
      a.href = href;
      if (on) a.setAttribute('aria-current', 'page');
      nav.append(a);
    }
  }

  function renderSession(box) {
    box.replaceChildren();
    if (onCoven) { box.hidden = true; return; }
    box.hidden = false;
    if (!state) return;
    if (state.signed_in) {
      const who = el('span', 'cc-who');
      who.append('Signed in as ', el('strong', '', state.display || state.user));
      box.append(who);
      if (!state.paper_account && !isPortfolios) {
        const a = el('a', 'cc-link', 'Create my paper account'); a.href = '/portfolios.html'; box.append(' ', a);
      }
      const acct = el('a', 'cc-link', 'Account'); acct.href = '/coven/#account'; box.append(' ', acct);
      const b = el('button', 'cc-btn', 'Sign out'); b.type = 'button';
      b.addEventListener('click', async () => {
        b.disabled = true; b.textContent = 'Signing out\u2026';
        await signOut();
        location.reload();
      });
      box.append(' ', b);
    } else {
      const a = el('a', 'cc-btn cc-signin', 'Sign in'); a.href = loginHref();
      a.title = 'Coven member sign-in; you come back to this page afterwards';
      box.append(a);
    }
  }

  function render() {
    const h = mount();
    let nav = h.querySelector('nav.cc-nav');
    let sess = h.querySelector('.cc-session');
    if (!nav) {
      h.replaceChildren();
      nav = el('nav', 'cc-nav');
      nav.setAttribute('aria-label', 'Site sections');
      sess = el('div', 'cc-session');
      h.append(nav, sess);
    }
    renderNav(nav);
    renderSession(sess);
  }

  async function refresh() {
    try { state = await getJSON('/api/coven/status'); } catch (e) { state = null; }
    render();
    return state;
  }

  function start() {
    refresh();
    window.addEventListener('hashchange', () => { if (host && host.isConnected) render(); });
    // Melos re-renders its document on hydration; put the chrome back if it gets removed.
    if (onMelos) {
      new MutationObserver(() => { if (host && !host.isConnected) render(); }).observe(document.body, { childList: true });
    }
  }

  window.covenChrome = { refresh, signOut, loginHref, safeNext };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
