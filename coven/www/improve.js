// Coven Self-improvement UI (admin Improve panel + member Submit an idea / shipped notice).
// CSP-clean: no inline scripts/styles; DOM built with textContent only.
'use strict';
(function () {
  const $ = (s) => document.querySelector(s);

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'on') for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
      else if (k === 'class') el.setAttribute('class', v);
      else el.setAttribute(k, v === true ? '' : String(v));
    }
    for (const kid of kids.flat()) {
      if (kid !== null && kid !== undefined && kid !== false) {
        el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
      }
    }
    return el;
  }

  const badge = (txt, cls) => h('span', { class: 'badge ' + (cls || '') }, txt);
  const fmtEt = (sec) => {
    if (!sec) return '—';
    try {
      return new Date(sec * 1000).toLocaleString('en-US', {
        timeZone: 'America/New_York', dateStyle: 'short', timeStyle: 'short',
      }) + ' ET';
    } catch (e) { return String(sec); }
  };

  let adminTab = 'proposals';
  let draftPrompt = { prompt: '', target: 'www', idea_id: '', roadmap_id: '', label: '' };

  async function renderAdmin(p, ctx) {
    const { api, act, status, refreshBtn } = ctx;
    const j = await api('bot/admin/improve');

    const tabs = [
      ['proposals', 'Proposals (' + (j.proposals || []).length + ')'],
      ['ask', 'Ask & Roadmap'],
      ['ideas', 'Member Ideas (' + (j.ideas || []).length + ')'],
      ['changelog', 'Changelog & Apply/Rollback'],
      ['health', 'Health & Worker'],
    ];
    const bar = h('div', { class: 'imp-tabs' }, tabs.map(([id, label]) =>
      h('button', {
        class: 'small ghost' + (adminTab === id ? ' on' : ''),
        on: { click: () => { adminTab = id; renderAdmin(p, ctx); } },
      }, label)
    ));
    const body = h('div', {});

    if (adminTab === 'proposals') {
      const props = j.proposals || [];
      if (!props.length) {
        body.append(h('p', { class: 'mu' }, 'No proposals yet. Nightly analysis runs at 03:30 ET, or queue a prompt in Ask & Roadmap.'));
      } else {
        const list = h('div', { class: 'imp-list' });
        for (const prop of props) {
          const stCls = prop.admin_state === 'applied' ? 'pos' : (prop.admin_state === 'dismissed' ? 'mu' : 'warn');
          const tCls = prop.tests_passed === true ? 'pos' : (prop.tests_passed === false ? 'neg' : 'mu');
          const tTxt = prop.tests_passed === true ? 'tests passed' : (prop.tests_passed === false ? 'tests failed' : 'analysis');
          const btns = h('div', { class: 'row' });
          if (prop.kind === 'coder' && prop.tests_passed === true && prop.commit_sha && prop.admin_state !== 'applied') {
            btns.append(h('button', {
              on: {
                click: async () => {
                  const r = await act('bot/admin/improve/apply', {
                    target: prop.target || 'www',
                    commit: prop.commit_sha,
                    proposal_id: prop.id,
                    idea_id: prop.idea_id || undefined,
                    title: prop.title,
                    summary: prop.summary,
                  }, `Approve and apply ${prop.target} at ${prop.commit_sha.slice(0, 12)}? Sandbox :8170 tests run again before install. coven-bin restarts coven (signs everyone out).`);
                  if (r) {
                    status(r.status === 'ok' ? 'applied ' + prop.target : ('apply failed: ' + (r.error || r.status)), r.status === 'ok');
                    renderAdmin(p, ctx);
                  }
                },
              },
            }, 'Approve & apply'));
          }
          if (prop.admin_state === 'pending') {
            btns.append(h('button', {
              class: 'ghost small',
              on: {
                click: () => {
                  const rec = (prop.recommendations || []).join('; ');
                  draftPrompt = {
                    prompt: (prop.title || '') + '\n\n' + (rec || prop.summary || ''),
                    target: prop.target || 'www',
                    idea_id: prop.idea_id || '',
                    roadmap_id: prop.roadmap_id || '',
                    label: prop.credit_display ? ('Credit: ' + prop.credit_display) : '',
                  };
                  adminTab = 'ask';
                  renderAdmin(p, ctx);
                },
              },
            }, 'Queue coder build'));
            btns.append(h('button', {
              class: 'ghost small',
              on: {
                click: async () => {
                  const reason = window.prompt('Optional reason for dismissing proposal ' + prop.id + ':', ''); if (reason === null) return;
                  try {
                    await api('bot/admin/improve/dismiss', { id: prop.id, reason });
                    status('dismissed ' + prop.id, true);
                    renderAdmin(p, ctx);
                  } catch (e) { status(e.message); }
                },
              },
            }, 'Dismiss'));
          }
          const card = h('div', { class: 'imp-card' },
            h('div', { class: 'imp-head' },
              h('strong', {}, prop.title || prop.id),
              h('div', { class: 'imp-meta' },
                badge(prop.kind || 'proposal', 'mu'),
                badge(prop.target || 'www', 'mu'),
                badge(tTxt, tCls),
                badge(prop.admin_state || 'pending', stCls),
                h('span', { class: 'mu' }, fmtEt(prop.created))
              )
            ),
            prop.credit_display ? h('div', { class: 'imp-credit' }, 'Suggested by ', h('strong', {}, prop.credit_display), ' (member:', prop.credit_user || '', ')') : false,
            prop.commit_sha ? h('p', { class: 'mu' }, 'Branch: ', h('code', {}, prop.branch || ''), ' · Commit: ', h('code', {}, prop.commit_sha)) : false,
            prop.summary ? h('p', {}, prop.summary) : false,
            (prop.recommendations && prop.recommendations.length) ? h('ul', {}, prop.recommendations.map((x) => h('li', {}, String(x)))) : false,
            (prop.files && prop.files.length) ? h('p', { class: 'mu' }, 'Files: ', prop.files.join(', ')) : false,
            prop.error ? h('p', { class: 'neg' }, 'Error: ', prop.error) : false,
            prop.diff_preview ? h('details', {}, h('summary', {}, 'Unified diff'), h('pre', { class: 'imp-pre' }, prop.diff_preview)) : false,
            prop.test_log ? h('details', {}, h('summary', {}, 'Sandbox test log'), h('pre', { class: 'imp-pre' }, prop.test_log)) : false,
            btns
          );
          list.append(card);
        }
        body.append(list);
      }
    } else if (adminTab === 'ask') {
      const ta = h('textarea', { placeholder: 'Describe an improvement for Arcis to draft and test in the sandbox...' }, draftPrompt.prompt || '');
      const tgt = h('select', {}, ['www', 'coven-bin', 'engine'].map((t) => {
        const o = h('option', { value: t }, t);
        if (draftPrompt.target === t) o.selected = true;
        return o;
      }));
      const note = h('span', { class: 'mu' }, draftPrompt.label || '');
      const form = h('div', { class: 'imp-form card' },
        h('h2', {}, 'Custom improvement prompt'),
        h('p', { class: 'sub' }, 'Confirming queues a coder job. The worker temporarily swaps to qwen3-coder-30b-a3b (yields if member chat is active), writes a branch + sandbox tests, and files a proposal for your approval. Never auto-deploys.'),
        ta,
        h('div', { class: 'row' },
          h('label', {}, 'Target ', tgt),
          note,
          h('button', {
            on: {
              click: async () => {
                const prompt = ta.value.trim();
                if (prompt.length < 6) { status('Enter at least 6 characters'); return; }
                const r = await act('bot/admin/improve/prompt', {
                  prompt,
                  target: tgt.value,
                  idea_id: draftPrompt.idea_id || undefined,
                  roadmap_id: draftPrompt.roadmap_id || undefined,
                  confirm: true,
                }, `Queue coder job for target "${tgt.value}"? This authorizes loading qwen3-coder-30b-a3b (focus mode) when chat is idle and never promotes without your second approval.`);
                if (r) {
                  draftPrompt = { prompt: '', target: 'www', idea_id: '', roadmap_id: '', label: '' };
                  status('queued job ' + r.id, true);
                  renderAdmin(p, ctx);
                }
              },
            },
          }, 'Queue coder job')
        )
      );
      body.append(form);

      body.append(h('h2', {}, 'ROADMAP build queue'));
      const rm = j.roadmap || [];
      if (!rm.length) body.append(h('p', { class: 'mu' }, 'ROADMAP.md not found.'));
      else {
        const rlist = h('div', { class: 'imp-list' });
        for (const it of rm) {
          rlist.append(h('div', { class: 'imp-card' },
            h('div', { class: 'imp-head' },
              h('strong', {}, it.id + ': ' + it.title),
              h('div', { class: 'imp-meta' }, badge(it.target, 'mu'), badge(it.status, it.status === 'done' ? 'pos' : 'warn'))
            ),
            it.status !== 'done' ? h('button', {
              class: 'small',
              on: {
                click: async () => {
                  const r = await act('bot/admin/improve/prompt', {
                    prompt: `Implement ${it.id}: ${it.title}. Follow ROADMAP.md acceptance tests strictly.`,
                    target: it.target === 'engine' || it.target === 'coven-bin' ? it.target : 'www',
                    roadmap_id: it.id,
                    confirm: true,
                  }, `Confirm coder job for ${it.id} (${it.target})?`);
                  if (r) { status('queued ' + r.id, true); renderAdmin(p, ctx); }
                },
              },
            }, 'Build this item') : false
          ));
        }
        body.append(rlist);
      }

      const jobs = j.jobs || [];
      body.append(h('h2', {}, 'Recent coder jobs'));
      if (!jobs.length) body.append(h('p', { class: 'mu' }, 'No queued or finished coder jobs yet.'));
      else {
        body.append(h('table', {},
          h('thead', {}, h('tr', {}, h('th', {}, 'Job'), h('th', {}, 'Target'), h('th', {}, 'Status'), h('th', {}, 'Credit'), h('th', {}, 'Updated'))),
          h('tbody', {}, jobs.map((jb) => h('tr', {},
            h('td', {}, h('code', {}, jb.id), jb.roadmap_id ? ' (' + jb.roadmap_id + ')' : ''),
            h('td', {}, jb.target),
            h('td', {}, badge(jb.status, jb.status === 'ready' ? 'pos' : (jb.status === 'error' ? 'neg' : 'warn'))),
            h('td', {}, jb.credit_display || '—'),
            h('td', {}, fmtEt(jb.updated))
          )))
        ));
      }
    } else if (adminTab === 'ideas') {
      const ideas = j.ideas || [];
      if (!ideas.length) body.append(h('p', { class: 'mu' }, 'No member ideas submitted yet.'));
      else {
        const list = h('div', { class: 'imp-list' });
        for (const id of ideas) {
          const btns = h('div', { class: 'row' });
          if (id.status !== 'shipped') {
            btns.append(h('button', {
              class: 'small',
              on: {
                click: () => {
                  draftPrompt = {
                    prompt: `Member idea (${id.area}): ${id.title}\n\n${id.body}`,
                    target: id.area === 'models' || id.area === 'bot' ? 'www' : 'www',
                    idea_id: id.id,
                    roadmap_id: '',
                    label: 'Credit: ' + id.display + ' (' + id.user + ')',
                  };
                  adminTab = 'ask';
                  renderAdmin(p, ctx);
                },
              },
            }, 'Build with credit'));
            btns.append(h('button', {
              class: 'ghost small',
              on: {
                click: async () => {
                  try {
                    await api('bot/admin/improve/idea', { id: id.id, action: 'approve', note: 'Approved for roadmap' });
                    status('approved ' + id.id, true);
                    renderAdmin(p, ctx);
                  } catch (e) { status(e.message); }
                },
              },
            }, 'Approve'));
            btns.append(h('button', {
              class: 'ghost small',
              on: {
                click: async () => {
                  const note = window.prompt('Optional note to submitter:', ''); if (note === null) return;
                  try {
                    await api('bot/admin/improve/idea', { id: id.id, action: 'dismiss', note });
                    status('dismissed ' + id.id, true);
                    renderAdmin(p, ctx);
                  } catch (e) { status(e.message); }
                },
              },
            }, 'Dismiss'));
          }
          list.append(h('div', { class: 'imp-card' },
            h('div', { class: 'imp-head' },
              h('strong', {}, id.title),
              h('div', { class: 'imp-meta' },
                badge(id.area, 'mu'),
                badge(id.status, id.status === 'shipped' ? 'pos' : (id.status === 'dismissed' ? 'mu' : 'warn')),
                h('span', { class: 'mu' }, id.display + ' (' + id.user + ') · ' + fmtEt(id.created))
              )
            ),
            h('p', {}, id.body),
            id.admin_note ? h('p', { class: 'mu' }, 'Admin note: ', id.admin_note) : false,
            btns
          ));
        }
        body.append(list);
      }
    } else if (adminTab === 'changelog') {
      const cl = j.changelog || [];
      body.append(h('h2', {}, 'Changelog & member credit'));
      if (!cl.length) body.append(h('p', { class: 'mu' }, 'No promoted changes recorded yet.'));
      else {
        body.append(h('div', { class: 'imp-list' }, cl.map((c) => h('div', { class: 'imp-card' },
          h('div', { class: 'imp-head' },
            h('strong', {}, c.title),
            h('div', { class: 'imp-meta' },
              badge(c.target, 'mu'),
              c.rolled_back ? badge('rolled back', 'neg') : badge('shipped', 'pos'),
              h('span', { class: 'mu' }, fmtEt(c.created))
            )
          ),
          c.credit_display ? h('div', { class: 'imp-credit' }, 'Credited: ', h('strong', {}, c.credit_display), ' (member:', c.credit_user || '', ')') : false,
          h('p', {}, c.summary),
          h('p', { class: 'mu' }, 'Commit: ', h('code', {}, c.commit_sha))
        ))));
      }

      const commit = h('input', { type: 'text', value: 'HEAD', placeholder: 'commit sha or HEAD', class: 'imp-input-wide' });
      const target = h('select', {}, ['www', 'coven-bin', 'engine'].map((t) => h('option', { value: t }, t)));
      const log = h('pre', {}, j.caddy_commands || '');
      const backups = Object.keys(j.backups || {}).length
        ? h('ul', {}, Object.entries(j.backups).map(([k, v]) => h('li', {}, k, ': ', String(v))))
        : h('p', { class: 'mu' }, 'No promote backups yet.');
      const apply = async () => {
        const tgt = target.value, sha = commit.value.trim() || 'HEAD';
        const r = await act('bot/admin/improve/apply', { target: tgt, commit: sha },
          'Approve and apply ' + tgt + ' at ' + sha + '? This builds (ReleaseSafe, x86_64_v3) if binary, runs sandbox :8170 tests, installs, health-checks, and auto-rolls back on failure.');
        if (r) { log.textContent = (r.log || '') + (r.caddy_commands ? '\n\n--- old-VPS Caddy (not applied) ---\n' + r.caddy_commands : ''); status(r.status === 'ok' ? 'applied ' + tgt : ('apply failed: ' + (r.error || r.status)), r.status === 'ok'); }
      };
      const rollback = async () => {
        const tgt = target.value;
        const r = await act('bot/admin/improve/rollback', { target: tgt },
          'Roll back the last promote of ' + tgt + '? This restores the backup and may restart coven or the engine.');
        if (r) { log.textContent = r.log || ''; status(r.status === 'ok' ? 'rolled back ' + tgt : ('rollback failed: ' + (r.error || r.status)), r.status === 'ok'); }
      };
      body.append(
        h('h2', {}, 'Manual Apply / Rollback & Backups'),
        backups,
        h('div', { class: 'row' }, h('label', {}, 'Target ', target), h('label', {}, 'Commit ', commit)),
        h('div', { class: 'row' },
          h('button', { on: { click: apply } }, 'Approve & apply'),
          h('button', { class: 'danger', on: { click: rollback } }, 'Roll back')),
        h('h2', {}, 'Log / old-VPS commands'), log
      );
    } else if (adminTab === 'health') {
      const w = j.worker || {};
      const rows = Object.values(w);
      body.append(
        h('p', {}, 'Worktree HEAD: ', h('code', {}, j.head || j.head_error || '(unavailable)'), j.promote ? '' : h('span', { class: 'neg' }, ' — promote script missing')),
        h('p', { class: 'mu' }, j.engine_repo ? 'Engine local repo: present (/var/lib/coven-improve/engine).' : 'Engine local repo: not seeded yet.'),
        h('h2', {}, 'Improve systemd units'),
        rows.length ? h('table', {},
          h('thead', {}, h('tr', {}, h('th', {}, 'Unit'), h('th', {}, 'Active'), h('th', {}, 'Enabled'), h('th', {}, 'Next run'))),
          h('tbody', {}, rows.map((u) => h('tr', {},
            h('td', {}, u.Id),
            h('td', {}, (u.ActiveState || '?') + ' (' + (u.SubState || '?') + ')'),
            h('td', {}, u.UnitFileState || '?'),
            h('td', {}, u.NextElapseUSecRealtime || '—')
          )))
        ) : h('p', { class: 'mu' }, 'Worker unit info unavailable.')
      );
      try {
        const [memR, loadR] = await Promise.all([
          api('metrics?q=' + encodeURIComponent('node_memory_MemAvailable_bytes')),
          api('metrics?q=' + encodeURIComponent('node_load1')),
        ]);
        const mv = memR.data && memR.data.result && memR.data.result[0] && parseFloat(memR.data.result[0].value[1]);
        const lv = loadR.data && loadR.data.result && loadR.data.result[0] && parseFloat(loadR.data.result[0].value[1]);
        body.append(h('div', { class: 'tiles' },
          h('div', { class: 'tile' }, h('div', { class: 'k' }, 'MemAvailable'), h('div', { class: 'v' }, mv ? (mv / 1e9).toFixed(1) + ' GB' : '—')),
          h('div', { class: 'tile' }, h('div', { class: 'k' }, 'Load (1m)'), h('div', { class: 'v' }, lv !== undefined && !isNaN(lv) ? lv.toFixed(2) : '—'))
        ));
      } catch (e) { /* optional */ }
    }

    p.replaceChildren(
      h('div', { class: 'row' }, h('h1', {}, 'Self-improvement (admin only)'), refreshBtn()),
      h('p', { class: 'sub' }, 'Sandboxed local improvement loop (coven-improve). Proposals are tested on 127.0.0.1:8170 and never auto-deployed or pushed to GitHub.'),
      bar,
      body
    );
  }

  // ------------------------------------------------------------------ member ideas UI (no edits to app.js home/nav)
  let memberMe = null;
  async function apiMember(path, body) {
    if (!memberMe) {
      const mr = await fetch('/coven/api/me', { credentials: 'same-origin' });
      if (mr.ok) memberMe = await mr.json();
    }
    const opt = { method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin', headers: {} };
    if (body !== undefined) {
      opt.headers['Content-Type'] = 'application/json';
      opt.headers['X-Coven-CSRF'] = (memberMe && memberMe.csrf) || '';
      opt.body = JSON.stringify(body);
    }
    const r = await fetch('/coven/api/' + path, opt);
    let j = null; try { j = await r.json(); } catch (e) { j = { error: 'bad response' }; }
    if (!r.ok) throw new Error((j && j.error) || ('HTTP ' + r.status));
    return j;
  }

  async function renderMemberIdeas() {
    const p = $('#panel');
    if (!p) return;
    const box = h('div', {});
    p.replaceChildren(box);
    box.append(h('p', { class: 'mu' }, 'loading ideas…'));
    try {
      const j = await apiMember('bot/ideas');
      const title = h('input', { type: 'text', maxlength: 120, required: true, placeholder: 'Short title (e.g. Dark chart toggle)' });
      const area = h('select', {}, ['general', 'bot', 'trading', 'recipes', 'melos', 'models', 'docs', 'other'].map((a) => h('option', { value: a }, a)));
      const desc = h('textarea', { maxlength: 2000, required: true, placeholder: 'Describe your idea (10-2000 characters). Never paste passwords, tokens, or keys.' });
      const msg = h('p', { class: 'mu' }, '');
      const notices = (j.ideas || []).filter((x) => x.status === 'shipped' && !x.shipped_notice_read);

      const form = h('form', {
        class: 'imp-form card',
        on: {
          submit: async (ev) => {
            ev.preventDefault();
            try {
              await apiMember('bot/ideas/new', {
                title: title.value.trim(),
                area: area.value,
                body: desc.value.trim(),
                display: (memberMe && memberMe.display) || undefined,
              });
              title.value = ''; desc.value = '';
              msg.textContent = 'Idea submitted to the admin inbox.';
              msg.className = 'pos';
              renderMemberIdeas();
              refreshMemberNavBadge();
            } catch (e) {
              msg.textContent = e.message;
              msg.className = 'neg';
            }
          },
        },
      },
      h('h2', {}, 'Submit an idea'),
      h('p', { class: 'sub' }, 'Suggest improvements for Arcis or the site. If your idea ships, your display name is credited in the changelog and you receive a notice here.'),
      h('label', {}, 'Title ', title),
      h('label', {}, 'Area ', area),
      h('label', {}, 'Description ', desc),
      h('div', { class: 'row' }, h('button', { type: 'submit' }, 'Submit idea'), msg));

      const rows = (j.ideas || []).map((x) => h('div', { class: 'imp-card' },
        h('div', { class: 'imp-head' },
          h('strong', {}, x.title),
          h('div', { class: 'imp-meta' },
            badge(x.area, 'mu'),
            badge(x.status, x.status === 'shipped' ? 'pos' : (x.status === 'dismissed' ? 'mu' : 'warn')),
            h('span', { class: 'mu' }, fmtEt(x.created))
          )
        ),
        h('p', {}, x.body),
        x.admin_note ? h('p', { class: 'mu' }, 'Note: ', x.admin_note) : false,
        x.commit_sha ? h('p', { class: 'pos' }, 'Shipped in ', h('code', {}, x.commit_sha.slice(0, 12))) : false
      ));

      box.replaceChildren(
        h('h1', {}, 'Ideas & feedback'),
        notices.map((n) => h('div', { class: 'imp-notice' },
          h('div', {}, h('strong', {}, 'Your idea shipped! '), n.title, n.commit_sha ? ' (' + n.commit_sha.slice(0, 12) + ')' : ''),
          h('button', {
            class: 'small',
            on: {
              click: async () => {
                await apiMember('bot/ideas/read', { id: n.id });
                renderMemberIdeas();
                refreshMemberNavBadge();
              },
            },
          }, 'Mark read')
        )),
        form,
        h('h2', {}, 'Your submitted ideas'),
        rows.length ? h('div', { class: 'imp-list' }, rows) : h('p', { class: 'mu' }, 'You have not submitted any ideas yet.')
      );
    } catch (e) {
      box.replaceChildren(h('p', { class: 'neg' }, e.message));
    }
  }

  async function refreshMemberNavBadge() {
    const nav = $('#nav');
    const ban = $('#banner');
    if (!nav || nav.hidden || !ban || !ban.classList.contains('members')) return;
    let link = nav.querySelector('a[data-imp-ideas="1"]');
    if (!link) {
      link = h('a', {
        href: '#ideas',
        'data-imp-ideas': '1',
        on: {
          click: (e) => {
            e.preventDefault();
            e.stopPropagation();
            nav.querySelectorAll('a').forEach((a) => a.classList.remove('on'));
            link.classList.add('on');
            history.replaceState(null, '', '#ideas');
            renderMemberIdeas();
          },
        },
      }, 'Ideas');
      nav.append(link);
    }
    try {
      const j = await apiMember('bot/ideas');
      const old = link.querySelector('.badge');
      if (old) old.remove();
      if (j.unread_shipped > 0) link.append(' ', badge(j.unread_shipped + ' shipped', 'pos'));
    } catch (e) { /* ignore before full login */ }
  }

  const navEl = $('#nav');
  if (navEl) {
    new MutationObserver(() => { refreshMemberNavBadge(); }).observe(navEl, { childList: true, attributes: true, attributeFilter: ['hidden'] });
  }
  window.addEventListener('hashchange', () => {
    const ban = $('#banner');
    if (location.hash === '#ideas' && ban && ban.classList.contains('members')) {
      setTimeout(renderMemberIdeas, 30);
    }
  });
  if (location.hash === '#ideas') {
    setTimeout(() => {
      const ban = $('#banner');
      if (ban && ban.classList.contains('members')) renderMemberIdeas();
    }, 150);
  }

  window.covenImprove = { renderAdmin };
})();
