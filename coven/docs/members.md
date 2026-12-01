# Coven member center + members console

Members are coven accounts with `role=member`. They sign in at the same address (https://www.fizz.beer/coven/) and
get the **members console** instead of the admin console. There are no usage limits for now.

## What members get
| Service | Notes |
|---|---|
| Arcis bot chat | Full model picker (every catalog chat model). Memory, routines, background helpers, file uploads and voice input, all private to the member (scoped by user id in coven-bot). |
| Melos | Link to the Melos GUI at `/melos/` (opens in a new tab; the console CSP forbids frames). |
| Paper desks | Read-only view of the same snapshot the admin panel shows (`paper`, `paper/file`). No refresh, no actions. |
| Account | Change password, enroll / disable the authenticator (unless the admin made it required). |

Not for members: medical research mode, the PSC / Varicose-veins workbenches, research library/jobs, and every system
or infra panel (System, Monitoring/Grafana/Prometheus, Models admin, Engine + Melos admin, Tunnel, Whisper admin,
Logs, Audit, Backtests, Members).

## Enforcement (server side, deny by default)
- `users.db` lines gained `role|enabled|created|display`. Old 6-field lines (fivemil_) load as enabled admins and are
  written back byte-identical.
- The role is re-read from users.db on every request (`auth.session`), never cached in the session; disabling a
  member, requiring TOTP for an unenrolled member, resetting their password/TOTP or deleting them ends their sessions.
- `main.api`: after sign-in, a member may only reach `home`, `paper`, `paper/file` (GET) and `bot/*` (except
  `bot/admin/*`). Everything else, including unknown routes and the Grafana/Prometheus proxy, answers **403** and
  writes a `member.forbidden` audit line.
- coven forwards `X-Coven-Role` to coven-bot (with the shared forward token). coven-bot: no medical mode for members
  (`convs/new` / `send` with mode `med` -> 403), tool list and tool execution exclude `engine_status`,
  `melos_status`, `tunnel_status`, `recent_logs`, `research_library`, `research_start`, `research_status`
  (members keep `models_status`), and a member-specific system prompt. Background routines/helpers use the role last
  seen for that user (`user_roles` table; unknown -> member). Never for anyone: shell, wallets, signing, orders,
  exchange keys, live trading, genomics compute on the server.

## Models for members (decision, updated)
- Members choose any catalog chat model (all rules in `docs/models.md`). A running model is used as is; gpt-oss-20b
  wakes on demand.
- Picking a stopped model (after the confirm) may stop other **idle** on-demand models, least recently used first, to
  stay within the 20 GB budget and keep >= 3 GB RAM free; pinned models are never touched and nothing with a request
  in flight is stopped. If it still does not fit, the chat shows the refusal message.
- Members have no stop/pause/focus routes (admin-only `bot/admin/*`, 403). In focus mode they see a read-only note.

## Member center (admin panel "Members") and API
`GET members` (all accounts; admin accounts are listed but not manageable here) and POST `members/add`
`{user, display, require_totp}`, `members/update` `{user, display?, enabled?, require_totp?}`,
`members/reset-password` `{user, confirm}`, `members/reset-totp` `{user, confirm}`, `members/delete` `{user, confirm}`.
- add / reset-password return the generated 24-character password **once** in the response body (`no-store`); it is
  shown once in the admin's browser with Copy / "I've saved it", and never logged, audited or stored in plaintext.
  `must_change` is set, so the member picks their own password at first sign-in.
- delete also removes the member's Arcis bot data (conversations + messages, memory facts, routines, helpers,
  uploads + files, in-flight transfers) through coven-bot `admin/purge-user`; the counts go to the audit log.
- All actions are audited (`member.add|update|reset_password|reset_totp|delete`), and every admin account
  (fivemil_, admin test accounts) is refused with 403: those stay CLI-only.

## CLI parity (as goji on the new VPS)
    /opt/coven/coven-admin.sh member-add <user> ["Display name"] [--require-totp]   # prints the password once
    /opt/coven/coven-admin.sh member-edit <user> enable|disable|require-totp|optional-totp|display "<text>"
    /opt/coven/coven-admin.sh member-reset-password <user>                          # prints the password once
    /opt/coven/coven-admin.sh member-reset-totp <user>
    /opt/coven/coven-admin.sh member-delete <user>                                  # + bot data purge
    /opt/coven/coven-admin.sh list                                                  # now shows role / enabled
    /opt/coven/coven-admin.sh add-test test_xxx member                              # throwaway test member

## Tests
`tests/e2e_members.py [BASE] [--chat]` (on the VPS as goji): 403 on 40 admin routes for a member session, 3-way bot
data isolation (admin / member / member: 6 lists + 14 direct-id probes each), member center + CLI actions, purge on
delete, no generated password in audit.log / journals / users.db, cleanup to only fivemil_. Last run:
`tests/e2e_members.last.txt`. Screenshots: shots/24-member-center.png, 25-members-console.png, 26-member-bot.png
(`shotgen/shoot-members.mjs`).
