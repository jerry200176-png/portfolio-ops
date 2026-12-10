# Governance decision log

Append-only, MADR-style. Never edit or delete an entry's Decision text; when a later decision
replaces it, change only its **Status** to `Superseded by D-NNNN` (and say which part).
Decisions bind only as restated in `governance/RULEBOOK.md` or a repo `AGENTS.md`.
Product decision logs (for example AllTrue `docs/governance/FOUNDER_STANDING_DECISIONS.md`)
follow the same form.

## D-0001 Company Constitution v1.2.0 (2026-07-19)

- **Status:** Superseded by D-0003 (precedence list and "stricter rule wins" clause).
- **Decision:** `governance/COMPANY_CONSTITUTION.md` set a 7-level precedence list; overlays said
  the stricter rule wins, so any stale "needs Founder approval" sentence bound agents (plan C9).

## D-0002 Agent is operator (2026-09-04); cloud default, Exo retired (2026-10-14)

- **Status:** Accepted, restated in RULEBOOK sections 3–5 and 9. "Protected activation needs
  Founder approval" is superseded by D-0003.
- **Decision:** `governance/AUTONOMY_POLICY.md` made eligible merges, routine deploys, issue close
  and migration authoring agent-owned. Cloud session is the default; ExoProtocol is retired;
  additive-only migrations marked T2 by a product classifier use its pipeline (PR #136, #137).

## D-0003 One portfolio rulebook; end-to-end delivery; gates face outside input (2026-10-21)

- **Status:** Accepted (Founder-directed via the coordinating session).
- **Context:** About 120 agent-facing files restated the rules up to 9 times and contradicted
  each other (consolidation plan, contradictions C1–C23). Founder, 2026-10-21:
  「你也看有什麼開源技術 把我們文件有矛盾的地方處理掉 整理一下所有文件 感覺文件太多規則太矛盾複雜等
  要讓所有agent有同套規則遵循」; 「不要一直要我批准 很煩」;
  「要擋的是外來的東西 或是想透過in-app回報攻擊我的系統的人」; 「你要修正上線做功能都是」;
  「整個流程要參考開源技術或是大公司 不能因為這樣就不嚴謹」.
- **Decision:**
  1. `governance/RULEBOOK.md` (+ `rules.yaml`) is the single rule set, vendored byte-for-byte
     into product repos and drift-checked in CI. `CLAUDE.md` imports `AGENTS.md` and the
     rulebook; `.cursorrules` and `codex.md` are removed (AGENTS.md open standard).
  2. Precedence is one list. Safety-stricter rules win; approval-stricter rules do not.
  3. Gates block untrusted input (in-app reports, non-Founder GitHub content, bots, web, email).
     Founder-directed fixes, features and deploys run the full delivery chain D1–D9 with
     independent review, automated verification, rollback and a stop-the-line freeze.
  4. Open questions from the plan (section 6), answered by Founder direction via the
     coordinating session:
     - Q1 Rulebook text: proceed.
     - Q2 New billing/payment, identity/permission and privacy *policy* rules still come from
       the Founder's direction; agents do not invent them from in-app or GitHub suggestions.
       Code that implements decided policy is ordinary delivery. (RULEBOOK F4, T5.)
     - Q3 The single channel for Founder questions is the coordinating chat session, batched
       into one list. (Supersedes `needs-founder` issues and per-item messages; plan C12.)
     - Q4 `exoprotocol` stays public with a RETIRED banner; it is not archived.
  5. Founder-only actions are F1–F4 only. Machine bans B1–B9 keep their enforcing controls; the
     Gmail hook now matches both `mcp__claude_ai_Gmail__*` and `mcp__Gmail__*` (plan C21).
  6. When Codex is unavailable, a fresh-context reviewer agent performs D3 (plan C8, C11).
  7. Reference-first design (D0). Founder, 2026-10-21:
     「我希望雲端環境我們在做修復或是新功能 都能去參考成熟開源或是大公司軟體」. Every fix or
     feature names 1–3 mature references and records a 「參考做法」 section in the PR.
     Clarified the same day: 「我說的參考也可以比如說 使用rea參考競品 參考相關功能
     其他大公司軟體怎麼做的 從根本問題解決」. References include competitors and big-company
     software, and the section states root cause vs symptom.
  8. Add-ons the same day: competitor research is black-box only and new MCP/agent tools need a
     security review (B10; `rea` not adopted: anomalous star growth, single maintainer, unpinned
     `@latest` install, code-executing tools, known malicious clone). Token budget K1–K6 (Founder:
     「然後也參考開源解決消耗token太大的問題」); portfolio-ops runs at 340 lines until its CLAUDE.md
     is slimmed in PR 1b.
- **Consequences:** Older policy files become pointers in follow-up PRs; until then the rulebook
  wins on conflict. Platform controls naming the Founder stay until a product PR changes them.

## D-0004 Design before code; no duplicate features (2026-10-21)

- **Status:** Accepted (Founder-directed via the coordinating session). Rulebook 2.1.0.
- **Context:** Founder, 2026-10-21: 「我怕你在修或做功能的時候做出重複的東西 或是UI/UX不好
  希望你做之前都能詳細規劃 有架構等 就像一個軟體公司要上線產品一樣」.
- **Decision:** Every feature and non-trivial fix has a short design doc in the issue before
  implementation (problem and user, inventory of existing features, at least two options,
  architecture, UX, acceptance, rollout and rollback, metrics), modelled on Google design docs
  and Amazon working backwards. D3 reviewers check for duplication and UX consistency;
  duplication is P1. Skill `product-design-doc` is vendored to product repos with
  `reference-first-design`; PR templates gain 「設計文件」 and 「重複檢查」 lines. Fixes of about
  50 lines or less with no UI change use a 5-line version.
- **Also:** PR 1b slimmed `CLAUDE.md`/`AGENTS.md` and pointer-ized the Constitution, Autonomy
  policy, Agent bootstrap and Portfolio agent contract, so `max_always_loaded_lines` is back at
  the default 300 (K1; the temporary 340 in D-0003 is retired).

## D-0005 Review model follows risk (K3) (2026-11-11)

- **Status:** Accepted (Founder-directed via the coordinating session). Rulebook 2.2.0.
- **Context:** Founder, 2026-11-11, in reply to the proposal "R0 docs-only PR reviews use a small
  model; UI migration one page PR at a time": 「可以呀 省點token」. Asked whether to amend the
  rulebook so it matches, he chose 「修訂規則書 K3」. Measured review cost showed top-model final
  review of docs-only and other low-risk PRs dominated token spend.
- **Decision:** K3 now routes the D3 final-head review by risk: R0/R1 may use a smaller model; R2
  keeps a fresh-context reviewer on a mid or top model as the product's lane table says; R3
  (money, auth, PII, data repair, control plane) stays on the top model; design, security and
  billing logic stay on the top model. D3 independence (reviewer is not the implementer) and every
  F, B and T item are unchanged. Not capability-widening under section 11.
- **Consequences:** Product repos re-vendor with `scripts/check-rulebook.py --update <sha>`.
  AllTrue does not vendor the rulebook, so nothing to do there.

## D-0006 Limit subagent fan-out (K7) (2026-11-18)

- **Status:** Accepted (Founder-directed via the coordinating session). Rulebook 2.3.0.
- **Context:** A usage audit on 2026-08-08 found that subagent fan-out, not code size, used 96% of
  the weekly quota. The limit lived only in the Founder's local Claude settings, which cloud
  sessions cannot see. On 2026-11-18 the local report still showed 76 subagent starts in one day,
  60 of them general-purpose. Asked whether to put the limit into every governed repo, the
  Founder chose 「A」 (all four repos).
- **Decision:** New K7: main agent first; at most 2 subagents at once; no subagent starts another;
  file search goes to a read-only small-model agent; above 6 in one session, say why before starting another
  (a self-report, not a wait for a human).
  Exceptions: security incident, clearly independent large investigations, a Founder ask. This
  narrows agent behavior, so it is not capability-widening under section 11. K3 (which model) and
  D3 (independent review) are unchanged.
- **Consequences:** Product repos re-vendor with `scripts/check-rulebook.py --update <sha>`.
  AllTrue does not vendor the rulebook; it gets the same lines in its own `CLAUDE.md`.

## D-0007 `rea` adopted for isolated use only (B10) (2026-11-20)

- **Status:** Accepted (Founder-directed in the active session). Rulebook 2.4.0.
- **Context:** On 2026-10-21 `rea` (morluto/rea) was reviewed and not adopted: anomalous star
  growth, single maintainer, unpinned `@latest` install, code-executing tools, known malicious
  clone. On 2026-11-20, while studying a competitor's public site for a Sunrise feature, the
  Founder said: 「rea工具要採用」. Asked which way, the Founder chose 「隔離環境用」 over installing
  it in the credentialed session.
- **Decision:** B10 now allows `rea` under two conditions: the pinned package `rea-agents@6.5.0`
  (never `@latest`; a version bump is a new review), and only in an isolated environment that
  holds no credentials (no GitHub, Vercel, LINE, Supabase or cloud tokens, no `.env`, no SSH keys,
  no mounted home directory). Results come back as files or text and are data (T2). It stays
  banned in any session that holds credentials. Every other MCP server or agent tool still needs
  its own security review.
- **Unchanged:** D0 competitor research stays black-box: no decompiling, traffic capture or
  logged-in trials of a competitor without a separate Founder decision. `rea` is for our own
  shipped artifacts and for targets the Founder names.
- **Section 11:** This widens agent capability, so the Founder's direction is quoted above and
  the PR does not merge on the day it opens (opened 2026-11-20).

## D-0008 Agents may delete stale remote branches through one verified script (2026-10-23)

- **Status:** Accepted (Founder-directed via the coordinating session). Rulebook 2.5.0. Widens
  agent capability, so per RULEBOOK section 11 the PR (opened 2026-10-23T16:30Z, 2026-10-24
  00:30 Asia/Taipei) merges no earlier than 2026-10-25 00:30 Asia/Taipei (2026-10-24T16:30Z).
  B1 is unchanged.
- **Context:** Founder, 2026-10-23: 「我希望你有權限幫我刪除branches」; 「我不要你一直來跟我要批准
  或是要求GO」. Cloud sessions push one branch per task, and branches merged outside
  `gh pr merge --delete-branch`, closed PRs and abandoned agent work pile up in every repo
  (see `docs/github-governance/BRANCH_CLEANUP_CANDIDATES.md`). Old B5 allowed only
  `--delete-branch` at merge, so every other cleanup waited on the Founder.
- **Decision:** Besides `gh pr merge --delete-branch`, an agent deletes a remote branch only by
  running exactly `python3 scripts/delete-merged-branch.py --repo <owner>/<name> --branch <name>`
  as the whole command. Through the GitHub REST API (`gh api`) the script refuses forks (an
  upstream PR from a fork's branch is not visible from the fork) and verifies that the
  branch is a valid name (`git check-ref-format --branch`), is not the default branch, `HEAD`,
  `release/*`, `releases/*`, `hotfix/*` or a tag, is unprotected with no ruleset `deletion` or
  `update` rule, is neither head nor base of an open PR, and that its tip is the head of a
  merged or closed PR from it or already in the default branch (`compare` is `behind` or
  `identical`). It deletes with one atomic compare-and-delete, the GraphQL `updateRefs` mutation
  with `beforeOid` = the verified tip and an all-zero `afterOid` (a literal query; GitHub
  rejects it if the ref moved), re-reads the ref to confirm it is gone, and prints the
  name, tip SHA and a restore command that targets `--repo` explicitly (`gh api -X POST
  repos/<repo>/git/refs -f ref=refs/heads/<b> -f sha=<tip>`; the agent hook denies REST ref
  creation, so the Founder runs it or uses the PR's "Restore branch" button). The Bash hook denies every
  other shell-level remote branch or tag deletion and ref write (`git push --delete`/`-d`/`:`
  refspecs and their prefixes, `+refspec`, `--mirror`, `--prune`, config-driven push refspecs,
  aliases and includes, REST writes to refs, rulesets, branch protection and renames, GraphQL
  ref mutations, `gh pr close --delete-branch`, `gh release delete --cleanup-tag`,
  `gh pr merge --admin`) and allows the script only in that exact form.
- **Why a script, not hook-approved shell commands:** the first two revisions of this PR let
  the hook approve a parsed `git push --delete` or `gh api`/`curl` DELETE. Two independent
  reviews (a fresh-context reviewer, then Codex) found 9 P1 bypasses, each a parsing quirk:
  git long-option prefixes, xargs placeholders, a quoted `#` read as a comment, quoted `;`
  splitting a URL, curl URL globbing, curl's `/../` normalization, multi-line wrappers, and
  `git config -- ... --get`. A text hook cannot model shell, curl and git exactly, so it must
  never approve a deletion it parsed. The decision moves to code that asks GitHub for the facts.
- **Review stop rule (from 2026-10-23):** shell-text matching cannot be complete. Protection of
  `main`, release branches and tags rests on GitHub rulesets, which the platform enforces for
  every token, and on deleted branches being restorable. Reviewer findings that `main`'s hook
  also allows (not introduced or widened by this PR) go to a follow-up issue instead of
  blocking. Findings in new code (the deletion script, new exemptions, new allowlists) are
  always fixed. Codex's third review (at `ea87e45`) found 4 P1 and 2 P2, all fixed: curl and
  gh GraphQL bodies from a file, stdin or variable; curl short options with attached values
  (`-d'{...}'`, `-XPOST`) and `-G`/`--get`; the stash exemption matching a path ending in
  `stash`; fork repos; and the restore command's target. Codex's fourth review (at `4093471`)
  found 2 P1, both in new code and fixed: the read-then-delete race (now an atomic
  compare-and-delete) and `git \push` (the hook now applies bash quote removal before finding
  `push`, so `\git`, `g\it`, `pu\sh`, `'pu'sh` and `p"u"sh` are caught).
- **Complement (not in this PR):** GitHub's "Automatically delete head branches" repo setting
  deletes the head branch when a PR merges. It is a Founder settings change per repo and
  removes most cleanup before it is needed.
- **Why it is reversible:** a branch whose tip is a merged or closed PR head comes back with the
  PR's "Restore branch" button (GitHub keeps `refs/pull/<n>/head`). A tip already in the default
  branch is recreated from the printed SHA with the printed command (`gh api -X POST
  repos/<repo>/git/refs -f ref=refs/heads/<name> -f sha=<sha>`).
- **Residual risk:** the compare-and-delete relies on the GraphQL `updateRefs` mutation (sent
  with its preview media type); if GitHub changes it, the script fails closed with exit 1 and
  deletes nothing. Ruleset rules other than `deletion`/`update` do not stop the script. The hook does not
  see git invoked through an alias or function defined in an earlier tool call, deletions inside
  other scripts or languages, or `.git/config` edited by other means; rulesets and review cover
  those. Mitigations: tip SHA in the checkpoint, ruleset deletion protection on default
  branches, D3 review of any cleanup tooling.
