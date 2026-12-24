# AI output discipline (不製造 AI 垃圾)

How agents in this portfolio decide **whether to spend tokens at all** and **how much to
produce**. `governance/RULEBOOK.md` section 10 (K1–K7) limits what goes *into* context; this
file is the matching guide for what comes *out*. It is rationale and how-to, not a rule: it
adds no approval step and no ban.

Source: an essay the Founder shared on 2026-12-24 (a practitioner's review of several years of
heavy AI use; not reproduced here). Its conclusion: understanding is the scarce resource, so
output nobody will read or understand is waste, however cheap it was to generate.

## The test before starting

Ask these in order. Stop at the first "no".

1. **Will a named person or process act on the result?** If nobody will open it, do not
   produce it. "It might be useful later" is not a reader.
2. **Does it need judgement?** Repeatable, structured work (renames, format conversion,
   counting, checks across many repos, report tables) is a script, a CI check or a query.
   Write the program once; do not re-do it with tokens every run.
3. **Can the reader absorb it in one sitting?** The Founder reads on a phone between other
   work. A result longer than that is not finished: cut it until it is.

## What this means in practice

| Situation | Do | Do not |
|---|---|---|
| Recurring check or report | Script or workflow; the agent reads only its failures | A scheduled agent that re-reads everything each time |
| Audit across repos | Sample or search for the specific risk; report findings with evidence | Full write-up of every repo, including ones nobody will reopen |
| Old or archived projects (tier 3) | Leave alone until there is a concrete question | Generate documentation, CI or refactors "for completeness" |
| Research for a decision | 1–3 references, the choice, why (D0) | A survey of everything found |
| Status to the Founder | Lead with the decision needed or the result; one screen | Narrate the process; attach raw logs |
| New documentation | Only what a later reader needs to act; extend an existing file first | A new file per task; restating what code, git history or another doc already says |
| Large data (mail, chat logs, history) | Start from the question; pull only what answers it | Summarise everything and look for insight afterwards |

## Why summaries are not understanding

A summary feels like knowing the material, but the insight comes from working through it. So:

- Give the Founder the **decision and the evidence**, not a compressed version of everything.
- When a topic needs real understanding (a design, an incident, a money rule), say so and
  point at the two or three primary things to read, instead of replacing them with a digest.
- An agent's own summary of something is not evidence that it is true (see
  `docs/evidence-policy.md`); re-derive from the primary source before acting on it.

## Signs of waste (stop and re-scope)

- The output is larger than the input the reader gave.
- The task was chosen because capacity was free, not because someone asked.
- The same agent run produces the same kind of file every week and nobody has opened one.
- The reader would need another AI to digest the result.

Unused quota is not a problem to solve. High token use is a prompt to check K6 for a loop
that should have been a program.
