# Technical notes

Why the quota goes, how the meter sees it, and what the gate can and cannot check.

## 1. A taxonomy of quota consumption

Six mechanisms account for most of a vanished window. Each has a distinct signature in the ledger and a different fix. Naming them separately matters because they are routinely confused: a user who watches a limit disappear at 14:41 has no way to know whether the cause is replay, fan-out, a cache miss or an accounting error.

| # | Mechanism | Ledger signature | Fix | Measured here |
| --- | --- | --- | --- | --- |
| 1 | **Replay.** Turn *t* re-sends the system prompt, the tool schemas and every tool result and assistant message before it. | One task, many turns, prompt tokens rising with turn index. | Elide tool results once used, or isolate each item in its own context. | Yes, E1: 80,073 to 17,472 (elided) to 10,414 (isolated). |
| 2 | **Fan-out.** Parallel subagents each carry their own copy of the same context. | Several task ids starting within seconds, same model, similar prefixes. | Give subagents a narrow context and return only the verdict line. | Partly: the isolated strategy *is* the narrow-context case; the fan-out multiplier itself is not measured. |
| 3 | **Elision failure.** A large tool result (a full file, a log, an issue body) stays in context for the rest of the run. | Peak prompt much larger than the last turn's new input. | Replace it with a digest after the turn that needed it. | Yes: peak prompt 9,011 to 1,794. |
| 4 | **Escalation churn.** A run fails verification, retries at the top tier, fails again. | Repeated attempts on one task id, tier increasing, gate = `refused`. | Stop at the first refusal; a refused run is cheaper than three. | Yes, by construction: E2 counts escalations and refusals. |
| 5 | **Cache loss.** A pause at or past the cache lifetime turns the next turn's cheap cache read into a full cache write. | Cache-write tokens large and repeated for an unchanged prefix. | Keep the stable prefix stable, and do not idle inside a run. | No. The weight model prices cache reads and writes, but the harness does not simulate time gaps. |
| 6 | **Accounting blindness.** No attribution, so nothing above can be seen or acted on. | No ledger at all. | This repository. | Yes: that is what `report` and `windows` are for. |

Mechanism 5 is the one this repository talks about least and the one most likely to explain a report like "the limit went while I was asleep". It is not measured here, and saying so is more useful than a number that would have been invented.

## 2. Window arithmetic

A subscription window is not a calendar day, and the difference is the most common source of "my quota vanished".

**Rolling (five-hour).** A window opens at the first call after the previous window closed and closes five hours later. Idle time inside a window does not pause it. Someone who works 14:20 to 14:41 and again at 19:30 has used two windows, not one.

**Anchored (weekly).** The window starts on a schedule, so its boundaries are predictable from a single anchor instant. A weekly counter that fails to reset at its own boundary is a provider-side bug, and it looks identical to a client-side miscount unless the user knows the anchor.

`quotagate/windows.py` implements both as pure functions over a list of timestamps, which is what makes them testable without a provider: the tests cover the open-at-first-call rule, the idle-time rule, unsorted input and the anchored boundary.

## 3. Quota weights

A limit is not a token count. The four token classes cost different amounts, and the ratios come from the published list prices:

```
quota units = input x 1.0 + cache_write x 1.25 + cache_read x 0.05 + output x 5.0
```

These are price ratios, not a model of how a subscription scores a window. The code says so at the definition, and every report that prints them prints the source line under the table. If a provider publishes its own weighting, replace the four numbers in `quotagate/weights.py` and nothing else changes.

## 4. The gate

### Why a gate and not a router

Routing on price alone is a guess about quality. The guess is usually right, and when it is wrong nobody finds out, because the thing that would have caught it was the expensive model that was removed. A gate replaces the guess with a check:

```
cheap tier -> verifier -> pass: accept
                       -> fail: next tier -> verifier -> pass: accept, recorded as escalated
                                                     -> fail: refuse, named reason
```

### The verifiers

All deterministic, all model-free, all cheap enough to run on every call.

| Verifier | Refuses when |
| --- | --- |
| `shape` | a field is missing, a value is outside its allowed set, or the evidence block is missing |
| `quote_exists` | an attached quote does not appear verbatim in the source (whitespace normalised) |
| `quote_supports` | the value's own quote does not contain the value's token |
| `no_placeholder` | the quote is a placeholder (`[paste the output of ...]`, `<...>`, `TODO`) or a bare fence |
| `unstated_is_true` | the answer is "unstated" while a line carrying a cue word also carries a value token |
| `coverage` | the source raises a limit (a percentage near the cap, or a word like hit/exhausted/consumed) that the answer does not name |

Word boundaries matter in `unstated_is_true`: a substring match on `pro` fires on `prompt`, which produced a false refusal during development. The regression test is `test_word_boundary_pro_is_not_inside_prompt`.

### What the gate cannot do

Three blind spots, in order of how much they matter.

1. **A wrong value with a real quote passes.** If the reporter writes "I'm on the Max plan" and the answer says `max` when the reporter is actually on Pro, no verifier here can tell. Verifiers check the relationship between the answer and the text; they cannot check the text against the world.
2. **Salience is not decidable.** The coverage check cannot tell a complaint from a mention. A limit the reporter brings up only as context at 19% is invisible to it; a limit at 96% is treated as a complaint. That is why the `limit` labels in the corpus are a judgement and are published with their quotes.
3. **The refusal is only as good as the second tier.** If the cheap tier and the careful tier are wrong in the same way, the gate refuses (good) or accepts the second tier's error (bad), depending on whether the error is one the verifiers can express.

None of this makes the gate useless. It bounds the damage: on the corpus, 6 wrong cheap answers became 0 wrong answers returned, at the cost of 5 escalations and 1 refusal. It does not make the damage zero, and a README that claimed otherwise would be selling the same false confidence as the percentage bar.

## 5. The ledger

```sql
calls(id, ts, task_id, turn, phase, model, tier,
      input_tokens, cache_write, cache_read, output_tokens,
      verifier, gate, note)
```

One table, one row per call, SQLite, no server. Every number in every report is a `SUM` over this table or a `COUNT` of it, so a disputed figure has exactly one place to look.

`gate` is one of `accepted`, `escalated`, `refused`, or empty for calls that did not go through the gate. `verifier` names the check that produced the decision, so an escalation can be traced to the code that caused it.

## 6. Ingesting real usage (not built)

The ledger is provider-neutral: it takes four integers and a model name. What is not written is the adapter that turns a real session log into those rows. Two shapes would cover most of it:

- **API responses.** A `usage` object with `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`. Map straight onto `Call`.
- **Agent session logs.** JSONL transcripts in which each assistant message carries a usage block and a session id. Map session id to `task_id` and message index to `turn`.

Both are described rather than implemented, because an adapter written without a live account to test against would look finished and would never have seen a real file. `bench/` calls the ledger directly instead, and every results file says the numbers came from prompt strings, not from a provider.

## 7. Reproducing a number

Each results file records the tokenizer name, the generation timestamp, the corpus path and the issue count. The benchmark is deterministic given the corpus and the tokenizer, so two runs on the same machine produce identical counts. A run with `tiktoken` and a run without produce different counts, and the `tokenizer` field is what tells them apart. That field exists because the alternative, a number with no provenance, is the thing this repository was built to argue against.
