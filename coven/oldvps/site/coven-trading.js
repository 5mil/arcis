'use strict';
/* Trading hub tiles. Existing URLs only; textContent; CSP script-src 'self'. */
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
    if (status) a.append(el('div', 'st' + (statusCls ? ' ' + statusCls : ''), status));
    return a;
  }
  function fill(id, kids) {
    const box = document.getElementById(id);
    if (box) box.replaceChildren(...kids);
  }
  function markTab() {
    const hash = location.hash || '#you';
    document.querySelectorAll('.trade-tabs a').forEach((a) => {
      const on = a.getAttribute('href') === hash;
      a.classList.toggle('on', on);
      if (on) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current');
    });
  }
  function mount(status, paper) {
    const paperOk = !!(status && status.paper_account);
    let paperStatus = 'No paper account yet — create one here or from Account.';
    let paperCls = '';
    if (paperOk) {
      const pretty = usd(paper && paper.totals && paper.totals.value);
      paperStatus = pretty ? 'Paper account · ' + pretty : 'Paper account ready.';
      paperCls = 'on';
    }
    fill('tiles-you', [
      tile('/portfolios.html', 'Portfolios', 'Your paper scenarios, cash, holdings and manual paper trades. Paper only.', paperStatus, paperCls),
      tile('/portfolios.html#strategy-panel', 'Stratpicker', 'Pick a paper strategy and a level for a scenario, with per-scenario limits.', 'Open stratpicker'),
      tile('/portfolios.html#leaderboard', 'Leaderboard and competitions', 'Community rankings of paper scenarios, plus competition lanes.', 'Open leaderboard'),
    ]);
    fill('tiles-house', [
      tile('/index.html', 'Runs', 'House paper ledgers such as LCG, LCR, S1F and the VPS desks, plus earlier retained runs.', 'Open runs'),
      tile('/live.html', 'Live', 'The live view of the house paper desk. Not Melos live/step (that stays performer-only).', 'Open live'),
      tile('/health.html', 'Health', 'Freshness of every ledger and desk tick status.', 'Open health'),
      tile('/analytics.html', 'Analytics', 'Cross-run comparison of the house paper desks.', 'Open analytics'),
      tile('/research.html', 'Research', 'Paper-desk studies: SHA256d / DGB payout handling, grid work, and earlier notes. Not medical research.', 'Open research'),
      tile('/about.html', 'About the desk', 'What this paper-trading board is, and what it is not.', 'Open about'),
    ]);
    const coven = [
      tile('/coven/#paper', 'Paper desks snapshot', 'Read-only coven view of the house ledgers, pulled from the site on a timer. Members cannot refresh the snapshot.', 'Open snapshot'),
    ];
    if (status && status.role === 'admin') {
      coven.push(tile('/coven/#backtest', 'Backtests', 'Admin backtest / research queue in the coven console.', 'Open backtests', '', 'admin'));
    }
    fill('tiles-coven', coven);
    markTab();
  }
  async function start() {
    let status = null, paper = null;
    try { status = await getJSON('/api/coven/status'); } catch (e) { status = null; }
    if (status && status.paper_account) {
      try { paper = await getJSON('/api/overview'); } catch (e) { paper = null; }
    }
    mount(status, paper);
  }
  window.addEventListener('hashchange', markTab);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
