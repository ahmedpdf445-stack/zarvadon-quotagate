# Evidence

Every claim in the README that is about the world, with the source and the date it was checked. Checked 19 December 2026.

## The problem

| Source | What it establishes | Checked |
| --- | --- | --- |
| [anthropics/claude-code #116550](https://github.com/anthropics/claude-code/issues/116550) | Open, created 2026-12-12, 27 comments, updated 2026-12-17. "Abnormally Fast Usage Limit Consumption on $200 Claude Subscriptions". Asks for an audit of cached tokens, background tasks, failed requests and subagent calls. | GitHub API, 2026-12-19 |
| GitHub search `repo:anthropics/claude-code usage limit in:title created:2026-12-12..2026-12-19` | 16 issues. | GitHub search API, 2026-12-19 |
| GitHub search, same query with `created:>2026-12-01` | 42 issues. | GitHub search API, 2026-12-19 |
| [#116946](https://github.com/anthropics/claude-code/issues/116946) | Five-hour limit hit six minutes after a reset, with 8.6M cache-write tokens in those six minutes. | 2026-12-19 |
| [#117010](https://github.com/anthropics/claude-code/issues/117010) | About 3x faster consumption since 2.1.346; seven subagents stopped 23 minutes after a reset. | 2026-12-19 |
| [#118044](https://github.com/anthropics/claude-code/issues/118044) | Five-hour limit consumed while the machine was idle, including after moving to a new account. | 2026-12-19 |
| [#118503](https://github.com/anthropics/claude-code/issues/118503) | Weekly all-models limit did not reset at its scheduled time. | 2026-12-19 |
| [r/ChatGPTPro, 2026-12-16](https://www.reddit.com/r/ChatGPTPro/comments/1ymgjgf/it_is_evident_the_new_update_is_meant_to_weed_the/) | "They're evidently weeding out heavy Plus users." Published 2026-12-16. | 2026-12-19 |

## Prices and weights

| Source | What it establishes | Checked |
| --- | --- | --- |
| [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing) | List prices per million tokens for the 5.5 family: Haiku $0.10 in / $0.50 out, Sonnet $2 / $10, Opus $4 / $20, Fable $8 / $40. Cache write 1.25x input, cache read 0.05x input. | 2026-12-19 |
| Same page | "Claude 4.7 and later models and Claude Mythos Preview use a newer tokenizer... This tokenizer produces approximately 30% more tokens for the same text." | 2026-12-19 |

The four quota weights in `quotagate/weights.py` are the ratios between those list prices, not a claim about how any provider scores a subscription window. The code says so where the weights are defined.

## The corpus

`bench/corpus/issues.json` holds the 16 issue bodies used by E1 and E2, fetched from the public GitHub API on 2026-12-19. Each entry keeps its number, title, creation date, labels, author and comment count. `bench/corpus/SOURCES.md` lists the URLs.

The bodies are public GitHub content, reproduced verbatim so the measurements can be re-run and the labels can be checked against the text. Nothing in them was edited.

## What is not sourced here

- The claim that the same pattern appears on other platforms this week is in the digest that preceded this repository, not here. This README cites only what was fetched directly.
- The statement that a task "could have run on a cheaper model" is a routing decision made under a verifier, not a measured quality comparison. E2 measures the gate against a hand-labelled set, not a model against a benchmark.
