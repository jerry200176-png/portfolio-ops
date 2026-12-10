# Portfolio Ops

Portfolio Ops is the portfolio control plane: company-level governance,
evidence, approvals, and project health are coordinated here while product
source remains in its own canonical repository.

The workspace operating model is documented in
[`docs/workspace-operating-model.md`](docs/workspace-operating-model.md), and
the research benchmark is in
[`docs/research/2026-08-company-governance-benchmark.md`](docs/research/2026-08-company-governance-benchmark.md).
The current tool selection and closed-loop evidence are recorded in
[`reports/2026-08-27/toolchain-closure.md`](reports/2026-08-27/toolchain-closure.md).

Safe workspace scripts:

```bash
scripts/phase1-inventory-backup.sh <evidence-root> <repo>...
scripts/phase2-fetch-only.sh <evidence-root> <phase1-evidence> <repo>...
scripts/phase3-cleanup-proposal.sh <evidence-root> <repo>...
scripts/portfolio-governance-audit.sh <output.tsv> <repo>...
scripts/workspace-inventory.sh <output.tsv> <discovery-root>...
scripts/github-governance-audit.sh <output-dir> <owner/repo>...
python scripts/validate-governance-contract.py
python scripts/release-evidence.py \
  --version-url https://example.invalid/version.json \
  --health-url https://example.invalid/api/health \
  --expected-sha <deployed-commit-sha>
```

They are read-only or proposal-only. They do not reset, clean, merge, rebase,
prune, remove, move, delete, change GitHub rulesets, merge pull requests,
deploy, or mutate production data.

`release-evidence.py` is the read-only last-mile check: it writes an optional
JSON evidence file and exits non-zero when the health endpoint is unhealthy or
the serving version does not match the intended commit. Run it after a
controlled deployment; a green PR alone is not release evidence.

This directory is the portfolio control plane for jerry200176-png's product
portfolio:

- `jerry200176-png/AllTrue_System`
- `jerry200176-png/sunrise-cafe`

AI agents handle read, analysis, triage, and Draft-PR-stage implementation
work autonomously. Merging, deploying, production data mutation, Gmail
mutation, issue closure, credential rotation, and Git history rewrites all
require explicit Founder approval given in the session — see
`governance/AUTONOMY_POLICY.md` and `CLAUDE.md`. (Formerly `company-os`,
which granted broader autonomy; that grant was revoked 2026-07-25 — see
`PORTFOLIO.md`'s change log.)

## Canonical locations

Default workflow (Founder 2026-10-14): cloud sessions clone fresh from `origin/main` and never assume local paths exist. On the local workstation, create a plain `git worktree` under `~/workspace/tasks/<project>/<task>` cut from `~/workspace/repos/<repo>.git` and remove it after merge. `agent-start`, `portfolio-agent-start`, and Exo are retired.

| Purpose | Path |
|---|---|
| Portfolio control plane bare repo | `~/workspace/repos/portfolio-ops.git` (legacy local clone `~/workspace/portfolio-ops/`) |
| AllTrue bare repo | `~/workspace/repos/AllTrue_System.git` (`~/workspace/AllTrue_System`, `~/workspace/AllTrue_System-clean`, `/home/jerry/alltrue` — **forbidden**, never edit) |
| Sunrise bare repo | `~/workspace/repos/sunrise-cafe.git` (`~/workspace/sunrise-cafe/` — **forbidden**, never edit) |
| Bookkeeping bare repo | `~/workspace/repos/bookkeeping.git` |
| Retired local gateway (historical) | `~/workspace/agent-control/` (retired; do not use `agent-start` / `portfolio-agent-start`) |

## Start here

1. `CLAUDE.md` — safety boundaries, Git rules, Founder decision boundary.
2. `.claude/skills/portfolio-maintain/SKILL.md` — the operating procedure,
   invoked as `/portfolio-maintain <mode>`.
3. `portfolio.yaml` and `CEO_DASHBOARD.md` — current portfolio state.
4. `PORTFOLIO.md` — narrative overview and change log.
5. `governance/AUTONOMY_POLICY.md` and `governance/COMPANY_CONSTITUTION.md`
   — the full policy behind `CLAUDE.md`'s summary.
6. `governance/repository-governance.yaml` — fleet policy and required agent
   adapters/enforcement.
7. `state/work-queue.yaml` — live work items and evidence.

## Standard launch flow

```bash
cd ~/workspace/portfolio-ops
claude --add-dir ~/workspace
```

Then, inside the session:

```
/portfolio-maintain <mode>      # bootstrap | triage | execute | status | weekly-review
/goal <completion condition>    # optional: state what "done" means for this run
```

Start with `/portfolio-maintain status` (read-only, cheapest) if you just
want current state. Use `bootstrap` only for a first run or a full
re-baseline; use `triage` to refresh signals; use `execute` to do the
highest-ROI safe work as Draft PRs; use `weekly-review` for the wider
weekly sweep.

From Ubuntu, `governance-audit` audits GitHub enforcement without writing.
`governance-onboard owner/repo --dry-run` checks a new project read-only.
ExoProtocol is retired (Founder 2026-10-14), so `--apply` and `--enable-ci`
are refused; a new repository gets the committed
`governance/PORTFOLIO_AGENT_CONTRACT.md` overlay through a normal PR.

## Definition of done (this control plane's scope)

A portfolio-maintenance task is complete only when: the relevant finding or
change is recorded with evidence (not just claimed), any code change is on
its own branch with a Draft PR opened (never merged by an agent), tests/
lint/build were actually run in-session, `portfolio.yaml` and
`CEO_DASHBOARD.md` reflect the outcome, and anything requiring merge,
deploy, production data mutation, or another item on `CLAUDE.md`'s "never"
list is surfaced to the Founder as a Decision Required rather than done
silently.

## GitHub platform governance

Audit outputs: [`docs/github-governance/`](docs/github-governance/README.md) (2026-07 Operator audit).

`agent-control/` and `docs/workspace-entrypoints/` are kept for historical reference only; `agent-start` / `portfolio-agent-start` are retired (Founder 2026-10-14).

Company context and contract checks:

```bash
python scripts/validate-company-agent-contract.py
python scripts/company-context.py --check
```

For local workstation tasks, cut an isolated `git worktree` from `~/workspace/repos/portfolio-ops.git` under `~/workspace/tasks/portfolio-ops/<task-id>` and remove it after merge.
