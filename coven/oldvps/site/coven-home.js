'use strict';
/* Member home tiles. Fills light status from existing same-origin APIs (no new server routes).
   textContent only; CSP script-src 'self'. */
(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  async function getJSON(path) {
    const r = await fetch(path, { credentials: 'same-origin', cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }
  function usd(v) {
    const n = Number(v);
    if (!Number.isFinite(n)) return null;
    return '$' + n.toFixed(2);
  }
  function tile(href, title, blurb, status, statusCls, extraCls) {
    const a = el('a', 'card' + (extraCls ? ' ' + extraCls : ''));
    a.href = href;
    a.append(el('div', 'nm', title), el('p', 'sub', blurb));
    if (status) {
      const s = el('div', 'st' + (statusCls ? ' ' + statusCls : ''), status);
      a.append(s);
    }
    return a;
  }
  function mountTiles(status, paper, recipe) {
    const box = document.getElementById('home-tiles');
    if (!box) return;
    const name = (status && (status.display || status.user)) || '';
    const who = document.getElementById('home-who');
    if (who) who.textContent = name ? ', ' + name : '';
    const paperOk = !!(status && status.paper_account);
    let paperStatus = 'No paper account yet — create one from Trading or Account.';
    let paperCls = '';
    if (paperOk) {
      const value = paper && paper.totals && paper.totals.value;
      const pretty = usd(value);
      paperStatus = pretty ? 'Paper account · ' + pretty : 'Paper account ready.';
      paperCls = 'on';
    }
    let recipeStatus = 'Browse the book.';
    let recipeHref = '/recipes/';
    if (recipe && recipe.title) {
      recipeStatus = 'Latest: ' + recipe.title;
      if (recipe.url && recipe.url.charAt(0) === '/' && recipe.url.indexOf('//') < 0) recipeHref = recipe.url;
    }
    const kids = [
      tile('/coven/#bot', 'Arcis bot', 'Chat with Arcis on our own open models. Memory and routines stay on your account.', 'Open chat'),
      tile('/trading/', 'Trading', 'Portfolios, stratpicker, house paper desks, live, research and the coven snapshots — all in one place. Paper only.', paperStatus, paperCls),
      tile(recipeHref, 'Recipes', 'The shared recipe book. Sign-in lets you add and rate.', recipeStatus),
      tile('/melos/', 'Melos', 'Listen, watch the live room, generate and analyze. Pedal credits use your coven name.', 'Open Melos'),
      tile('/coven/#account', 'Account', 'Password, authenticator, paper account and Discord linking.', 'Open account'),
    ];
    if (status && status.role === 'admin') {
      kids.push(
        tile('/coven/', 'Admin console', 'System, models, members, workbenches and the rest of the coven admin panel.', 'Open admin console', '', 'admin'),
        tile('/coven/#members', 'Members', 'Add and manage coven members.', 'Open member center', '', 'admin'),
        tile('/coven/#models', 'Models', 'What is loaded, focus mode and the RAM budget.', 'Open models', '', 'admin')
      );
    }
    box.replaceChildren(...kids);
  }

  async function start() {
    let status = null, paper = null, recipe = null;
    try { status = await getJSON('/api/coven/status'); } catch (e) { status = null; }
    if (status && status.paper_account) {
      try { paper = await getJSON('/api/overview'); } catch (e) { paper = null; }
    }
    try {
      const list = await getJSON('/api/recipes');
      const rows = (list && list.recipes) || [];
      recipe = rows[0] || null;
    } catch (e) { recipe = null; }
    mountTiles(status, paper, recipe);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
