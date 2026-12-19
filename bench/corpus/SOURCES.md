# Corpus

16 public issues from `anthropics/claude-code`, all about usage-limit consumption, fetched with the GitHub REST API on 2026-12-19 and stored verbatim in `issues.json`.

They are kept because they are the real input to a real triage task, and a benchmark over invented text would measure nothing. No body was edited; `labels.json` is the only added material.

| # | Title | Created | Comments |
| --- | --- | --- | --- |
| [116550](https://github.com/anthropics/claude-code/issues/116550) | Abnormally Fast Usage Limit Consumption on $200 Claude Subscriptions | 2026-12-12 | 27 |
| [116200](https://github.com/anthropics/claude-code/issues/116200) | Usage limits reached much faster since Dec 10, 2026 with parallel agents and subagents | 2026-12-10 | 18 |
| [116946](https://github.com/anthropics/claude-code/issues/116946) | 5-Hour Limit Hit Immediately After Reset With Low Usage | 2026-12-14 | 7 |
| [118503](https://github.com/anthropics/claude-code/issues/118503) | Weekly all-models usage limit not reset after 12/17 reset time | 2026-12-18 | 5 |
| [117010](https://github.com/anthropics/claude-code/issues/117010) | Usage limits reached about 3x faster since 2.1.346 | 2026-12-14 | 4 |
| [116377](https://github.com/anthropics/claude-code/issues/116377) | Unexplained 100% five-hour usage limit despite zero recorded local token consumption | 2026-12-11 | 3 |
| [118044](https://github.com/anthropics/claude-code/issues/118044) | 5 hour usage limit consumed while the machine is idle (overnight) | 2026-12-17 | 1 |
| [117838](https://github.com/anthropics/claude-code/issues/117838) | What exactly is wrong with the usage bars | 2026-12-16 | 0 |
| [116930](https://github.com/anthropics/claude-code/issues/116930) | Unapproved multi-agent workflow + auto-continue after usage limit | 2026-12-13 | 0 |
| [118501](https://github.com/anthropics/claude-code/issues/118501) | Weekly usage limit suddenly showing as 100% used | 2026-12-18 | 3 |
| [118259](https://github.com/anthropics/claude-code/issues/118259) | Pro plan: 5-hour limit hit in 13 minutes with ~12% worth of usage | 2026-12-17 | 0 |
| [114796](https://github.com/anthropics/claude-code/issues/114796) | Fable 5.2 exhausts Max 5-hour limit in 17 minutes with 11 failed subagents | 2026-12-07 | 5 |
| [116963](https://github.com/anthropics/claude-code/issues/116963) | Weekly limit rising during Duet-only use | 2026-12-14 | 2 |
| [118495](https://github.com/anthropics/claude-code/issues/118495) | Auto-fallback to fallbackModel when per-model usage limit is reached | 2026-12-18 | 1 |
| [118405](https://github.com/anthropics/claude-code/issues/118405) | Allow paid resets for 5-hour/weekly usage limits instead of hard block | 2026-12-18 | 1 |
| [117174](https://github.com/anthropics/claude-code/issues/117174) | One-time credit from a weekly limit reset stops being used | 2026-12-14 | 0 |

One of these (114796, 2026-12-07) predates the seven-day window the digest covered. It is included because it reports the same failure and is useful contrast for the labels.

Reproduce the fetch:

```bash
python3 bench/fetch_corpus.py
```

The script needs network access and an unauthenticated GitHub API budget; it is not required to run the benchmark, which reads the committed JSON.
