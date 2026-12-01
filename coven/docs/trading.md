# Trading surfaces on fizz.beer and coven (inventory, 2026-11-19)

Paper only on every path below: no wallets, keys, or live orders. Members never get
house-desk tick/retune controls, Melos live/step, or the admin backtest queue.

## Community paper trading (old VPS community app)
| Surface | URL | Who |
| --- | --- | --- |
| Portfolios (scenarios, cash, holdings, manual paper trades, history) | `/portfolios.html` | signed-in members with a paper account; page itself stays public |
| Stratpicker (strategy + level + limits for a scenario) | `/portfolios.html#strategy-panel` | same |
| New scenario / starting-balance tiers | `/portfolios.html` (New scenario) | same |
| Leaderboard and competitions | `/portfolios.html#leaderboard` | view public; create competition is admin-only on that page |
| Strategy library | `/portfolios.html` (Strategy library section) | public copy on the portfolios page |
| Create my paper account | Portfolios button, or coven Account | members; no auto-create |

## House paper desks (static site, already members-only under proposed11+)
| Surface | URL | Notes |
| --- | --- | --- |
| Runs (paper ledgers) | `/`, `/index.html`, `/run/box-*.html`, `/run/vps-*.html`, `/data/*.json` | Ledgers such as LCG, LCR, S1F (box) and S1, S5 (VPS desk). Other retained runs (S1X, S1XG, S1S, …) live under `/run/`. |
| Live | `/live.html` | Live view of the paper desk. Not Melos live/step (performer-only). |
| Health | `/health.html` | Ledger freshness and desk tick status. |
| Analytics | `/analytics.html` | Cross-run comparison. |
| Research | `/research.html` | Paper-desk studies: SHA256d / DGB payout handling, grid + autoswap design, earlier XMR/DGB grid work. Not the coven medical workbenches. |
| About the desk | `/about.html` | What the paper board is and is not. |

House paper *systems* that are not their own member-facing tab (they show up on Runs / Live / Research or in the coven snapshot when published): SOLF, the rug desk (Solana memecoin paper filter; paused as of the last handoff), GRIDC, the DGB desk. Members have no start/stop/tick controls for these.

## Coven console
| Surface | URL | Who |
| --- | --- | --- |
| Paper desks (read-only snapshot of the old-VPS house ledgers, 15 min pull) | `/coven/#paper` | members (refresh of the snapshot is admin-only) |
| Backtest / research queue | `/coven/#backtest` | admin only (403 for members) |

The medical workbenches (PSC, varicose veins) and Melos are not trading surfaces and stay outside this tab.

## Unified tab (this change)
One **Trading** item in the shared nav, plus a hub at `/trading/` that groups the rows above as tiles. Existing URLs still serve; nothing is removed. `/trading/` is members-only (Caddyfile.proposed13).
