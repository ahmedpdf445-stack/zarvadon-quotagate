# Case study: one issue, three answers, and a refusal

A single real issue from the corpus, walked end to end. Everything below is the actual output of `python3 -m quotagate demo`, not an illustration.

The issue is [#116930](https://github.com/anthropics/claude-code/issues/116930), "Unapproved multi-agent workflow + auto-continue after usage limit consumed", opened 13 December 2026.

## The task

Triage one issue report into two fields:

- `plan`: the subscription the reporter says they are on (`pro`, `max`, `team`, `other`, `unstated`)
- `limit`: the limit or limits they are complaining about (`five_hour`, `weekly`, `both`, `unstated`)

Every answer must carry the source line it came from. An answer with no quote is not an answer.

## The input

The issue opens with a single line that holds both facts:

```
Environment: Claude Code desktop app (Code tab), Team plan, Opus 5.5, 13 Dec 2026.
```

and later says the workflow "used up the 5-hour limit within minutes", and that "my weekly usage went from 3% to 49%".

Ground truth, from reading it: `plan=team`, `limit=both`. The label with its verbatim quotes is in `bench/corpus/labels.json`.

## Run 1: the cheap tier

The cheap producer takes the first plan token it finds and the first limit it finds. It answered:

```json
{"plan": "team", "limit": "five_hour"}
```

with the environment line as evidence for `plan`. The plan is right. The limit is half the story: the reporter's weekly usage moved 46 points in the same incident.

`coverage` refused it:

```
coverage.missing_limit: source raises ['five_hour', 'weekly']; answer='five_hour'
```

The check is not clever. It looks for lines that name a limit and carry a sign of trouble (a percentage near the cap, or a word like hit, exhausted, consumed, did not reset). Two limits qualified. The answer named one.

**Cost of this catch: one more call at the next tier.**

## Run 2: the careful tier

The careful producer prefers labelled fields (`Plan:`, `Subscription:`) and explicit sentences (`I'm on the ... plan`). This issue has neither. Its environment line is a comma-separated sentence that begins with the word "Environment".

It answered:

```json
{"plan": "unstated", "limit": "both"}
```

The limit is now right and the plan is now wrong: it dropped a fact that the cheap tier had correct.

`unstated_is_true` refused it:

```
unstated.but_source_states_it: Environment: Claude Code desktop app (Code tab), Team plan, Opus 5.5, 13 Dec 2026.
```

That verifier exists for exactly this failure: "I could not find it" and "it is not there" are different claims, and the second one is checkable. A line in the source carries both a cue word (`plan`) and a value token (`team`), so `unstated` is false.

## The refusal

No tier produced an answer the verifiers would accept, so the gate returned nothing:

```json
{
  "status": "refused",
  "tier": "careful",
  "reason": "unstated.but_source_states_it: Environment: Claude Code desktop app (Code tab), Team plan, Opus 5.5, 13 Dec 2026.",
  "output": null
}
```

That is the whole point of the design. The cheapest run had a correct field and a missing one; the next run fixed the missing one and broke the correct one; a system that always returns its last answer would have shipped `plan=unstated` on an issue whose first line says "Team plan". The gate returned a named reason instead, and the item goes to a human or to a stronger tier with the reason attached.

## The case where it recovers

[#116550](https://github.com/anthropics/claude-code/issues/116550) is the same failure without the refusal. The cheap tier answered `limit=weekly`; the issue asks about "five-hour and weekly usage limits". `coverage` refused it, the careful tier answered `both`, and the gate accepted it as `escalated`:

```json
{"issue": 116550, "cheap": {"plan": "max", "limit": "weekly"},
 "gate_status": "escalated", "gate_tier": "careful",
 "gate_output": {"plan": "max", "limit": "both"}}
```

Two calls instead of one, and a correct answer.

## What the case shows

1. **The gate's product is the refusal, not the accuracy number.** Six wrong cheap answers became zero wrong answers returned, but one of the sixteen items now needs a person. That is a better trade than a silent wrong answer, and a worse one than getting it right.
2. **A verifier can only express the error it was written for.** `coverage` catches a missing limit because "did you name everything the source raises" is a computable question. Nothing here catches a wrong value that has a real quote, which is why the router refuses to downgrade a task with no verifier at all.
3. **Two cheap heuristics failed in opposite directions on the same sentence.** The cheap tier read the environment line and got the plan; the careful tier's structure-first rule skipped it. Neither failure was visible without a check that compares the answer to the source.

The full per-item table for all 16 issues, including every verdict code, is in `bench/results/e2_gate_quality.json`.
