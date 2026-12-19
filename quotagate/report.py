"""Rendering: where the quota went, and what the gate did with it."""
from __future__ import annotations

from datetime import datetime
from typing import Dict, Iterable, List, Sequence

from .ledger import Ledger
from .weights import QUOTA_WEIGHTS, WEIGHT_SOURCE, Usage
from .windows import FIVE_HOURS, ONE_WEEK, rolling_windows


def table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    rows = [[str(c) for c in row] for row in rows]
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    rule = "  ".join("-" * widths[i] for i in range(len(headers)))
    body = "\n".join("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)) for row in rows)
    return "\n".join([line, rule, body]) if body else "\n".join([line, rule])


def window_report(ledger: Ledger, length=FIVE_HOURS) -> str:
    stamps = ledger.timestamps()
    if not stamps:
        return "no calls recorded"
    windows = rolling_windows(stamps, length)
    out: List[str] = []
    out.append(f"{len(windows)} window(s) of {length}")
    for window in windows:
        usage = ledger.usage_between(window.start, window.end)
        out.append("")
        out.append(f"window {window.label()}  ({usage.total_tokens():,} tokens, {usage.quota_units():,.0f} quota units)")
    totals = ledger.totals_by_task()
    grand = sum(t.usage.quota_units() for t in totals) or 1.0
    rows = []
    for t in totals:
        rows.append(
            [
                t.task_id,
                f"{t.calls}",
                f"{t.usage.input:,}",
                f"{t.usage.cache_read:,}",
                f"{t.usage.output:,}",
                f"{t.usage.quota_units():,.0f}",
                f"{100 * t.usage.quota_units() / grand:5.1f}%",
            ]
        )
    out.append("")
    out.append(table(["task", "calls", "input", "cache_read", "output", "quota_units", "share"], rows))
    out.append("")
    out.append(f"weights: input {QUOTA_WEIGHTS['input']}, cache_write {QUOTA_WEIGHTS['cache_write']}, "
               f"cache_read {QUOTA_WEIGHTS['cache_read']}, output {QUOTA_WEIGHTS['output']}")
    out.append(f"source: {WEIGHT_SOURCE}")
    return "\n".join(out)


def e1_table(e1: Dict) -> str:
    rows = []
    for r in e1["rows"]:
        rows.append(
            [
                r["strategy"],
                r["calls"],
                f"{r['input_tokens']:,}",
                f"{r['output_tokens']:,}",
                f"{r['peak_prompt_tokens']:,}",
                f"{r['quota_units']:,.0f}",
                f"{100 * r['input_vs_naive']:.1f}%",
            ]
        )
    head = table(["strategy", "calls", "input_tokens", "output_tokens", "peak_prompt", "quota_units", "vs naive"], rows)
    meta = (
        f"tokenizer {e1['tokenizer']}; {e1['corpus_issues']} issues; "
        f"{e1['source_text_tokens']:,} tokens of source text; "
        f"replay multiplier {e1['replay_multiplier_naive']}x; "
        f"verdicts identical across strategies: {e1['verdicts_identical_across_strategies']}; "
        f"evidence retained in every prompt: {e1['evidence_retained_in_every_prompt']}"
    )
    return head + "\n\n" + meta


def e2_table(e2: Dict) -> str:
    s = e2["summary"]
    rows = [
        ["items / fields", f"{s['items']} / {s['fields']}"],
        ["cheap tier, field accuracy", f"{100 * s['cheap_item_accuracy']:.1f}%"],
        ["after the gate, field accuracy", f"{100 * s['gate_item_accuracy']:.1f}%"],
        ["items the cheap tier got wrong", s["cheap_wrong_items"]],
        ["of those, caught by a verifier", s["cheap_wrong_caught_by_verifier"]],
        ["false alarms on correct items", s["false_alarms_on_correct_items"]],
        ["escalated to the next tier", s["escalated"]],
        ["refused (no tier passed)", s["refused"]],
        ["wrong answers returned", s["accepted_wrong"]],
    ]
    return table(["measure", "value"], rows)


def e3_table(e3: Dict) -> str:
    rows = [[r["strategy"], r["model"], f"{r['input_tokens']:,}", f"${r['usd']:.5f}"] for r in e3["rows"]]
    head = table(["strategy", "priced at", "input_tokens", "list cost"], rows)
    return head + "\n\n" + e3["assumption"]


def headline(e1: Dict, e2: Dict, e3: Dict) -> str:
    naive = next(r for r in e1["rows"] if r["strategy"] == "naive")
    isolated = next(r for r in e1["rows"] if r["strategy"] == "isolated")
    s = e2["summary"]
    return "\n".join(
        [
            f"input tokens, naive loop:      {naive['input_tokens']:,}",
            f"input tokens, isolated loop:   {isolated['input_tokens']:,}  "
            f"({100 * isolated['input_tokens'] / naive['input_tokens']:.0f}% of naive)",
            f"wrong answers before the gate: {s['cheap_wrong_items']} of {s['items']}",
            f"wrong answers after the gate:  {s['accepted_wrong']} of {s['items']} "
            f"({s['escalated']} escalated, {s['refused']} refused)",
            f"list cost, naive vs routed:    ${e3['naive_usd']:.5f} vs ${e3['tiered_usd']:.5f}",
        ]
    )
