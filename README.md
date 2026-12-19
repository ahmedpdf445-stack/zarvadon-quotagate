# quotagate

A local meter, attribution ledger and downgrade gate for agent work that runs under a usage limit.

It answers three questions a percentage bar cannot: which task spent the window, how much of that spend was the same text sent again and again, and which tasks could safely run on a cheaper model. When it cannot check a cheap answer, it says so and refuses instead of guessing.

No API key. No network. Python 3.10, standard library only (the real tokenizer is optional).

## The problem

People on paid plans are losing the thing they paid for to a counter they cannot see into. In `anthropics/claude-code`, 16 issues with "usage limit" in the title were opened between 12 and 19 December 2026, and 42 since 1 December. The largest, [#116550](https://github.com/anthropics/claude-code/issues/116550), is open with 27 comments and asks for an audit of exactly this: cached tokens, background tasks, failed requests and subagent calls.

The reports are specific, and they have the same shape:

- [#116946](https://github.com/anthropics/claude-code/issues/116946): "My 5-hour limit reset at 3:50 PM PST... At 3:56 PM, three open Claude Code sessions all said 'You've hit your 5-hour limit'". Six minutes, and 8.6M cache-write tokens inside them.
- [#117010](https://github.com/anthropics/claude-code/issues/117010): "the 5-hour limit was hit three times and then the weekly limit... which stopped seven running subagents 23 minutes after a 5-hour limit had lifted."
- [#118044](https://github.com/anthropics/claude-code/issues/118044): "My 5 hour usage limit is being consumed while I am not using Claude at all."

Two of those three are about the same mechanical fact: an agent loop re-sends its whole transcript every turn, and parallel subagents each carry a copy. Nobody can see that from outside, so the only available explanation is "the limit is broken".

Sources with dates: [docs/EVIDENCE.md](docs/EVIDENCE.md).

## What it does

1. **Meter.** One row per call: task, turn, model, input, cache-write, cache-read, output tokens. `quotagate/ledger.py`.
2. **Attribute.** Spend rolls up per task, and the window arithmetic follows the real shapes: rolling five-hour windows that open at the first call after the last one closed, and anchored weekly windows. `quotagate/windows.py`.
3. **Gate.** A cheap producer's answer is checked by verifiers that never call a model: the quote must exist in the source, the value must be supported by its own quote, a placeholder is refused, "unstated" is refused when the source plainly states it, and every limit the report raises must be named. Failing that, escalate one tier. If no tier passes, refuse with the reason. `quotagate/gate.py`, `quotagate/verifiers.py`.
4. **Route.** A task is downgraded only when a verifier is attached. With no way to check the output, the router keeps the default tier and says `no_verifier`. `quotagate/policy.py`.

## The measurements

Three experiments, all reproducible offline. No model is called anywhere.

### E1 - the same task, three context strategies

A 16-issue triage task over the committed corpus (36k characters of real issue text). Every strategy produces identical verdicts, and every prompt keeps each issue's full text at the moment it is triaged; only the cost differs.

| strategy | calls | input tokens | peak prompt | vs naive |
| --- | --- | --- | --- | --- |
| naive (one conversation, full history) | 16 | 80,073 | 9,011 | 100% |
| elided (tool results replaced by a digest after use) | 16 | 17,472 | 1,794 | 21.8% |
| isolated (one fresh context per issue) | 17 | 10,414 | 1,315 | 13.0% |

**8,507 tokens of source text cost 80,073 input tokens to triage naively: 9.41x replay.** That multiplier, not the model, is what eats a window.

### E2 - the gate, on hand-labelled ground truth

16 real issues, 2 fields each (`plan`, `limit`), 32 answers. Producers are deterministic stand-ins, not models.

| measure | value |
| --- | --- |
| cheap tier, field accuracy | 78.1% |
| after the gate, field accuracy | 93.8% |
| items the cheap tier got wrong | 6 |
| of those, caught by a verifier | 6 |
| false alarms on correct items | 0 |
| escalated to the next tier | 5 |
| refused (no tier passed) | 1 |
| **wrong answers returned** | **0** |

The refusal is the interesting row. In [#116930](https://github.com/anthropics/claude-code/issues/116930) the careful tier answered `plan=unstated` while the issue opens "Environment: Claude Code desktop app (Code tab), Team plan". A verifier caught the contradiction and the gate refused the run instead of returning it. That is the whole design in one case: [docs/CASE-STUDY.md](docs/CASE-STUDY.md).

### E3 - the same tokens at list prices

Projection, not an invoice: same measured counts, Anthropic list prices checked 19 December 2026.

| strategy | priced at | list cost |
| --- | --- | --- |
| naive | Sonnet 5.5 | $0.16191 |
| isolated | Sonnet 5.5 | $0.02450 |
| isolated + Haiku for extraction, Sonnet for the summary | Haiku 5.5 + Sonnet 5.5 | $0.00368 |

## What this does not claim

- **No model was called.** The cheap and careful producers in `quotagate/extract.py` are deterministic stand-ins so the gate can be measured with no key and no spend. Nothing here is a benchmark of any model's accuracy.
- **The 6-of-6 catch is narrower than it looks.** The cheap tier's only error class on this corpus is a missing limit, which is exactly the class the coverage verifier expresses. A wrong value carrying a real quote passes every verifier here. That blind spot is a test (`tests/test_verifiers.py`), not a footnote.
- **n = 16, one labeller.** The `limit` field needs a judgement (which limit is the complaint, not which is mentioned); every label carries a verbatim quote in `bench/corpus/labels.json` so it can be argued with.
- **Token counts are o200k_base.** Anthropic documents that Claude 4.7 and later produce roughly 30% more tokens for the same text, and does not publish the exact tokenizer. Ratios between strategies are the robust figure; absolute counts and dollars are not.
- **A subscription does not bill per token.** E3 prices the same tokens at API rates because that is the only common unit. It is not what anyone's invoice says.
- **Not wired to a provider.** The ledger accepts usage records from any source; adapters for live session logs are described in `docs/TECHNICAL.md` and not built.

## Reproduce

```bash
git clone https://github.com/ahmedpdf445-stack/zarvadon-quotagate
cd zarvadon-quotagate
python3 -m unittest discover -s tests -v   # 46 tests
python3 -m quotagate bench                 # E1, E2, E3 and the headline
python3 -m quotagate demo                  # the walkthrough, including the refusal
```

`python3 -m quotagate bench` writes `bench/results/*.json` with the tokenizer name, the timestamp and the corpus recorded in every file, so a number can always be traced to the run that produced it.

Install `tiktoken` for real BPE counts; without it the harness falls back to a characters/4 estimate whose name says so in every result file.

## Watch it

`demo/quotagate-demo.mp4` - 21 seconds, the real stdout of `python3 -m quotagate demo`, including the refusal. Rendered from the captured output (`demo/demo_output.txt`) because the machine that built it has no display; nothing in it is edited.

## Layout

```
quotagate/     the library: ledger, windows, weights, policy, verifiers, gate, loop, bench, cli
bench/         corpus (16 real issues), labels, results
docs/          TECHNICAL.md, CASE-STUDY.md, EVIDENCE.md
demo/          the recorded walkthrough and the script that renders it
tests/         46 tests, standard library unittest
```

MIT licensed. ZARVADON.
