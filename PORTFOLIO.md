# Portfolio narrative

Structured, machine-maintained data lives in `portfolio.yaml` (schema:
`schemas/portfolio.schema.yaml`). This file is the human-readable narrative
companion — what each product *is* and why it matters — kept short and
updated only when that story actually changes, not every triage run.

## AllTrue System — Tier 0

School course-operations platform: attendance, billing, scheduling, for
school staff, instructors, and parents/guardians of enrolled students. Self-
hosted on a Raspberry Pi at `daan.lifenet.com.tw`. Handles minors' PII and
billing data — the highest data-sensitivity product in the portfolio (**L4**).

**Canonical agent write path:** plain `git worktree` under
`/home/jerry/workspace/tasks/alltrue/<task-id>/` cut from bare
`/home/jerry/workspace/repos/AllTrue_System.git`. Legacy checkouts
(`/home/jerry/alltrue`, `workspace/AllTrue_System`,
`workspace/AllTrue_System-clean`) are forbidden for agent edits.

## Sunrise Cafe — Tier 0

Public-facing cafe booking/ordering platform for customers and cafe staff.
Deployed on Vercel with a Supabase backend (**L3**). No stored card data.
Agent writes use a plain `git worktree` under
`/home/jerry/workspace/tasks/sunrise/<task-id>/` cut from bare
`/home/jerry/workspace/repos/sunrise-cafe.git`.

## 帳本 Bookkeeping — Tier 2 (incubating / staged)

Company books for the cafe stores and school branches, one Firefly III tag per
tax ID (統編), backed by SQLite in rootless Docker on the Daan server
(`https://ledger.lifenet.com.tw`, **L3**), reached through a Cloudflare tunnel.
Real financial data never enters git; legacy Excel goes through one parser per
format with total self-checks and an issue list for the owner. Daily
age-encrypted GDrive backup, monthly restore drill and a daily GitHub monitor
(`ops-alert` issue). Charter and security docs: `jerry200176-png/bookkeeping`
(`docs/CHARTER.md`, `docs/SECURITY.md`).

## 數學網站 Mathmap — Tier 2 (cataloged)

Math learning web app with strict public/private repo separation (**L2/L1**):
private authoring lives on `jerry200176-png/mathmap-alltrue-private` (`backup`),
while the sanitized public site mirrors to `origin`. Zero student PII collected;
privacy boundaries enforced by CI privacy tests (`README.md`, `DEPLOYMENT.md`).

## Non-product infrastructure

- `portfolio-ops/` (this repo) — the control plane itself, including
  cross-project data governance (`docs/DATA_GOVERNANCE.md` + `catalog/*.yaml`).
- `agent-control/` — retired local gateway (kept for history; do not require).
- ExoProtocol — retired experiment (do not use).
- `engineering-intelligence/` — read-only research pipeline relative to products.
- `income-statement-app` (+ releases) — separate desktop product.

## Change log

- 2026-11-29: updated `PORTFOLIO.md` narrative write-path guidance away from
  retired `agent-start` (leaving `portfolio.yaml` live-inventory timestamps for
  the next scheduled refresh), cataloged Mathmap, and added Deloitte/DAMA SMB
  data governance (`docs/DATA_GOVERNANCE.md`, `catalog/*.yaml` `dataGovernance`,
  automated 90-day review check in `scripts/portfolio-freshness.py`).

- 2026-09-04: converged AllTrue/Sunrise path model to bare+tasks, refreshed
  inventory against live production identity, enforced Sunrise required
  checks, demoted Exo to experiment, and reset autonomy to risk-based
  Agent operator (Founder only for irreversible/high-blast risk).

- 2026-08-27: rebaselined the portfolio around the AllTrue director workflow
  incident. Recorded the production SHA/health evidence and PR #2086.

- 2026-07-25: restructured from `company-os` into `portfolio-ops`.
