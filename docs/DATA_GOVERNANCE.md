# Cross-Project Data Governance (Deloitte / DAMA-DMBOK SMB Edition)

> Single source of truth for data classification, ownership, lineage, quality rules, and automated quarterly review across `jerry200176-png`'s active systems. Designed for a lean founder-led team with AI agents: **Clear Rules -> Concise Context -> Automated Checks -> Weekly Loop** (zero manual spreadsheet theater).

## 1. Data Classification (L1–L4)

| Level | Label | Examples in Portfolio | Storage & Access Baseline | Public Repo / Git Rule |
|---|---|---|---|---|
| **L1** | Public | Static marketing copy, public menu, sanitized math learning site (`jerry200176-png/-mathmap-alltrue-`) | Public web / CDN | Allowed |
| **L2** | Internal | Governance rules, runbooks, architecture docs, non-PII aggregate counts | Authenticated staff or repo | Allowed (no real names/IDs/IPs) |
| **L3** | Confidential / Financial | Reservations, waitlist contacts (`sunrise-cafe`), company books (`bookkeeping`), invoices & payment reports | Role-scoped DB / RLS / Cloudflare Access + encrypted off-site backup | **Never** commit real records; schema & synthetic fixtures only |
| **L4** | Restricted / Minors' PII & Secrets | Students/parents identity, phone, LINE IDs, attendance, bug/chat attachments (`AllTrue_System`), auth keys & `.env*` | Campus/role isolation, private disk + short-lived signed URLs, secrets never in git | **Strictly forbidden** (enforced by `gitleaks`, pre-push guards, secret scan) |

---

## 2. Lightweight Stewardship & RACI

| Governance Activity | Founder (Data Owner) | AI Coding / Ops Agents | Automated CI & Weekly Loop |
|---|---|---|---|
| Data classification, retention policy & privacy decisions (F4) | **A / R** | **C** (draft options & evidence) | — |
| Schema migrations (additive vs non-additive F1) | **A** (executes F1) | **R** (additive PRs & F1 packages) | **I** (`additive-sql`, CI tests) |
| Private storage, signed URLs, RLS, orphan PII purge | **A** (R3/production activation) | **R** (implement & verify tests) | **R** (`review-gate`, `land-queue`, `secret-scan`) |
| Quarterly IAM & PII inventory refresh (`<= 90 days`) | **A** (approves removals/consoles) | **R** (live read-only audit & doc sync) | **R** (`portfolio-freshness.py` / Monday report) |
| Backup verification & periodic restore drills | **A** | **C** (verify automated drill evidence) | **R** (daily backup sync + health checks) |

*(A = Accountable, R = Responsible, C = Consulted, I = Informed)*

---

## 3. Cross-Project Data Catalog & Lineage

Machine-readable metadata lives in `catalog/*.yaml` (`spec.dataGovernance`) and is audited every Monday by `scripts/portfolio-freshness.py` via `.github/workflows/weekly-governance-report.yml`.

| System | Repo Visibility | Max Level | Core Data Domains | Primary Store | Off-Site Backup & Drill | Retention & Disposal | Canonical Inventory / Policy |
|---|---|---|---|---|---|---|---|
| **AllTrue System** | PUBLIC | **L4** | Minors/parents PII, attendance, billing, chat & bug attachments | Self-hosted MySQL + private `local` disk on Daan Pi | Daily DB + `uploads/` + `private-uploads/{bug-reports,chat-attachments}` sync to GDrive (`gdrive-backup-sync.sh`, excludes host-local `storage/app/private`); deploy backup verify | Founder Option A (2026-11-17): daily `privacy:prune-logs` (login 1y, reset 30d, binding 90d, deleted chat 30d dual-disk); student purge cleans 7 orphan PII tables (`#5736`) | `AllTrue_System`: `docs/REF_PRIVACY_DATA_INVENTORY.md`, `docs/security/IAM_ACCESS_REVIEW.md` |
| **Sunrise Cafe** | PUBLIC | **L3** | Reservations, waitlist contacts, orders, LINE deposit proofs | Supabase PostgreSQL (RLS + `service_role` server routes) + Vercel | Free-path `npm run db:backup` / `db:restore-drill` baseline (`docs/ops/BACKUP_RESTORE_DRILL.md`; Supabase Pro/PITR optional); code-only release manifest verified vs `/api/version` | Operational retention; RLS enforced on core tables + merged F1 execution package `migration-rls-waitlist-and-ops.sql` (`#619`, pending Founder DB apply) | `sunrise-cafe`: `SECURITY.md`, `docs/PAYMENT_STATE_MODEL.md` |
| **Bookkeeping** | PRIVATE | **L3** | Multi-entity ledger (Firefly III, 1 tag per tax ID), legacy Excel imports | Rootless Docker Firefly III + SQLite on Daan host (`ledger.lifenet.com.tw`) | Daily age-encrypted backup to GDrive; monthly restore drill (`docs/RUNBOOK.md`) | Statutory accounting retention; real financial files stay out of git | `bookkeeping`: `docs/CHARTER.md`, `docs/SECURITY.md`, `docs/RUNBOOK.md` |
| **Mathmap** | PRIVATE (`backup`) / PUBLIC (`origin`) | **L2** | Sanitized math learning exercises, offline content | Static site (`backup` private authoring -> `origin` public mirror) | Git remote redundancy (`backup` + `origin`) | Zero user/student PII collected; privacy test enforces public mirror hygiene (`#11`) | `mathmap-alltrue-private`: `README.md`, `DEPLOYMENT.md` |

### System Data Flow & Trust Boundaries

```mermaid
flowchart LR
  subgraph Users["External Inputs"]
    U1["Parents / Staff / Students"]
    U2["Cafe Guests / Staff"]
    U3["Founder / Accountant"]
  end

  subgraph Prod["Production Systems (Trust Boundaries)"]
    AT["AllTrue System (L4)\nDaan Pi: MySQL + Private Local Disk\n30m Relative Signed URLs"]
    SC["Sunrise Cafe (L3)\nVercel API + Supabase Postgres\nService Role + RLS"]
    BK["Bookkeeping (L3)\nDaan Rootless Docker\nFirefly III + SQLite"]
    MM["Mathmap (L2/L1)\nPrivate Repo -> Sanitized Public Site"]
  end

  subgraph Controls["Backup, Disposal & Governance Loop"]
    GD["Off-Site Backups\nGDrive (AllTrue DB+Private Attachments,\nBookkeeping age-encrypted) / Sunrise db:backup"]
    PRUNE["Automated Disposal\nAllTrue daily privacy:prune-logs\n+ 7-table orphan PII purge"]
    GOV["portfolio-ops Control Plane\ncatalog/*.yaml -> portfolio-freshness.py\nMonday 90-day Governance Check"]
  end

  U1 -->|"HTTPS + Campus/Role Auth"| AT
  U2 -->|"HTTPS + LINE / Admin Auth"| SC
  U3 -->|"Cloudflare Tunnel"| BK
  U3 -->|"Sanitized Publish"| MM

  AT -->|"Daily rclone (no host secrets)"| GD
  SC -->|"Free-path Backup & Drill"| GD
  BK -->|"Daily age-encrypted"| GD
  AT -->|"Scheduled Retention"| PRUNE
  AT -.->|"Metadata & Audit Dates"| GOV
  SC -.->|"Metadata & Audit Dates"| GOV
  BK -.->|"Metadata & Audit Dates"| GOV
  MM -.->|"Metadata & Audit Dates"| GOV
```

---

## 4. Cross-Project Data Quality (DQ) Register

All DQ checks must remain **read-only and aggregate-only** (zero PII in dashboards or public logs).

| DQ ID | System | Dimension | Rule Definition | Threshold (Green / Warn) | Enforcement / Check Mechanism |
|---|---|---|---|---|---|
| **DQ-AT-01..06** | AllTrue | Accuracy & Integrity | 6 Billing Scoreboard invariants: 0-dollar marked paid, >60d unpaid invoice, ended contract with open balance, contract paid flag vs invoice mismatch, monthly invoice missing period, premature monthly invoice | `0` ideal / trend strictly downward | Live super_admin read-only scoreboard (`docs/changes/2026-11-17-billing-data-quality-scoreboard.md`) |
| **DQ-AT-07** | AllTrue | Completeness / Privacy | Zero orphan PII rows across 7 satellite tables after student purge (`student_line_bindings`, feedback & comment tables) | `0` regressions | Automated CI test (`StudentPurgeOrphanPiiTest`) + transaction lock order |
| **DQ-AT-08** | AllTrue | Timeliness / Retention | System logs & soft-deleted chat attachments past retention window scrubbed on both `local` and `public` disks | `chat_files_not_deleted == 0` | Daily `php artisan privacy:prune-logs` (non-zero exit alerts scheduler if stuck) |
| **DQ-AT-09** | AllTrue | Consistency | Cross-campus schedule / attendance slot conflicts & cross-contract overlap | `0` new conflicts | `ScheduleGuardService` invariants + PHPUnit guardrails |
| **DQ-SC-01** | Sunrise Cafe | Security / Isolation | Every public schema table in Supabase has RLS enabled (zero accidental `anon` table read) | `100%` tables RLS-enabled | `additive-sql` pre-push guard + F1 SQL verification query (`relrowsecurity = true`) |
| **DQ-SC-02** | Sunrise Cafe | Integrity | Deposit `payment_events` remain `pending_review` until admin verification; zero auto-cancel on deposit expiry | `0` unauthorized auto-transitions | Automated `npm test` + `PAYMENT_STATE_MODEL.md` contract |
| **DQ-BK-01** | Bookkeeping | Accuracy | Legacy Excel parser self-check: imported debit/credit totals reconcile cleanly with explicit issue list before posting | `0` silent drops | Parser unit tests (`docs/MONTHLY_CLOSE_SOP.md`) |
| **DQ-MM-01** | Mathmap | Privacy Hygiene | Public mirror contains zero private authoring drafts or personal data | `0` leaks | Privacy test suite in `mathmap-alltrue-private` CI |

---

## 5. Quarterly Governance & Restore Drill Cadence

Tracked automatically via `catalog/*.yaml` (`spec.dataGovernance`) and reported weekly by `python scripts/portfolio-freshness.py`:

- **Quarterly (`<= 90 days`)**: IAM Access Review (collaborators, repo/environment secret hygiene, third-party console list) & PII Inventory review (`lastAccessReviewAt`, `lastPiiReviewAt`).
- **Backup & Restore Drills**:
  - **AllTrue**: Automated deploy backup verification + daily GDrive backup sync check.
  - **Bookkeeping**: Monthly restore drill (`restoreDrillCycleDays: 30`) recorded in `bookkeeping/docs/RUNBOOK.md`.
  - **Sunrise Cafe**: Quarterly RLS & Supabase backup posture verification (`restoreDrillCycleDays: 90`).
- **Escalation**: When `portfolio-freshness.py` flags any `dataGovernance` date as overdue in Monday's `weekly-governance-report.yml`, open a single low-risk refresh PR rather than letting docs silently drift.
