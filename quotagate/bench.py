"""The three experiments this repository reports.

E1  loop cost      - the same triage task run three ways, token counts measured
                     on the real prompt strings that each strategy builds.
E2  gate quality   - two stand-in producers, one verifier set, hand-labelled
                     ground truth, and the full confusion matrix.
E3  projection     - what the measured token counts would cost at list prices.

Nothing here calls a model. Every number is produced by code in this package
on inputs committed in ``bench/corpus``. Each results file records the
tokenizer, the date and the exact corpus so a reader can re-run it.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from .extract import FIVE, PLAN_VALUES, PRODUCERS, WEEKLY, LIMIT_VALUES
from .gate import Gate
from .loop import STRATEGIES, run as run_loop
from .tokens import get_tokenizer
from .verifiers import (
    AllOf,
    CoverageVerifier,
    PlaceholderVerifier,
    QuoteExistsVerifier,
    QuoteSupportsVerifier,
    ShapeVerifier,
    UnstatedVerifier,
)
from .weights import Usage, load_prices, price_of, usd

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "bench" / "corpus" / "issues.json"
LABELS = ROOT / "bench" / "corpus" / "labels.json"
RESULTS = ROOT / "bench" / "results"


def _load():
    issues = json.loads(CORPUS.read_text(encoding="utf-8"))
    labels = json.loads(LABELS.read_text(encoding="utf-8"))["labels"]
    return issues, labels


def _meta(tokenizer_name: str, extra: Dict | None = None) -> Dict:
    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tokenizer": tokenizer_name,
        "corpus": "bench/corpus/issues.json",
        "corpus_issues": 16,
        "note": "No model was called. Counts are measured on prompt strings built by quotagate/loop.py.",
    }
    if extra:
        meta.update(extra)
    return meta


# -- E1 -----------------------------------------------------------------
def e1_loop_cost() -> Dict:
    issues, _ = _load()
    tokenizer = get_tokenizer()
    source_tokens = sum(tokenizer.count(i["body"]) for i in issues)

    rows = []
    verdicts_by_strategy = {}
    for strategy in STRATEGIES:
        result = run_loop(issues, strategy, PRODUCERS["cheap"], tokenizer)
        verdicts_by_strategy[strategy] = result.verdicts
        rows.append(
            {
                "strategy": strategy,
                "calls": result.calls,
                "input_tokens": result.total_input,
                "output_tokens": result.total_output,
                "peak_prompt_tokens": result.peak_prompt,
                "quota_units": Usage(input=result.total_input, output=result.total_output).quota_units(),
                "evidence_retained": result.evidence_retained,
                "turns": [
                    {"item": t.item, "input": t.prompt_tokens, "output": t.output_tokens}
                    for t in result.turns
                ],
            }
        )

    identical = len({tuple(sorted(v.items())) for v in verdicts_by_strategy.values()}) == 1
    baseline = rows[0]["input_tokens"]
    for row in rows:
        row["input_vs_naive"] = round(row["input_tokens"] / baseline, 3)

    data = {
        "experiment": "E1 loop cost",
        **_meta(
            tokenizer.name,
            {
                "source_text_tokens": source_tokens,
                "replay_multiplier_naive": round(baseline / source_tokens, 2),
                "verdicts_identical_across_strategies": identical,
                "evidence_retained_in_every_prompt": all(r["evidence_retained"] for r in rows),
            },
        ),
        "rows": rows,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "e1_loop_cost.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


# -- E2 -----------------------------------------------------------------
def build_verifier() -> AllOf:
    return AllOf(
        ShapeVerifier({"plan": PLAN_VALUES, "limit": LIMIT_VALUES}, absent={"unstated"}),
        QuoteExistsVerifier(absent={"unstated"}),
        QuoteSupportsVerifier(
            {
                "plan": {
                    "pro": ["pro"],
                    "max": ["max", "$200"],
                    "team": ["team"],
                    "other": ["ultra", "enterprise", "business", "plus"],
                },
                "limit": {
                    "five_hour": ["5-hour", "5 hour", "5hour", "five-hour"],
                    "weekly": ["weekly"],
                    "both": ["5-hour", "5 hour", "five-hour", "weekly"],
                },
            },
            absent={"unstated"},
        ),
        PlaceholderVerifier(),
        UnstatedVerifier(
            "plan",
            cue_tokens=["plan", "subscription", "product", "tier", "paying for", "i'm on"],
            value_tokens=["pro", "max", "$200", "team", "ultra"],
        ),
        CoverageVerifier("limit", {"five_hour": FIVE, "weekly": WEEKLY}, "both"),
    )


def e2_gate_quality() -> Dict:
    issues, labels = _load()
    verifier = build_verifier()
    gate = Gate(PRODUCERS, verifier, order=["cheap", "careful"])

    per_item: List[Dict] = []
    for issue in issues:
        key = str(issue["number"])
        label = labels[key]
        source = issue["body"]

        cheap_out = PRODUCERS["cheap"](source)
        cheap_verdict = verifier.check(cheap_out, source)
        result = gate.run(source)

        def field_hits(out: Dict | None) -> int:
            if out is None:
                return 0
            return int(out["plan"] == label["plan"]) + int(out["limit"] == label["limit"])

        per_item.append(
            {
                "issue": issue["number"],
                "label": {"plan": label["plan"], "limit": label["limit"]},
                "cheap": {"plan": cheap_out["plan"], "limit": cheap_out["limit"]},
                "cheap_fields_correct": field_hits(cheap_out),
                "cheap_verdict": cheap_verdict.code,
                "gate_status": result.status,
                "gate_tier": result.tier,
                "gate_reason": result.reason,
                "gate_output": None if result.output is None else {
                    "plan": result.output["plan"], "limit": result.output["limit"]
                },
                "gate_fields_correct": field_hits(result.output),
            }
        )

    n = len(per_item)
    cheap_wrong = [r for r in per_item if r["cheap_fields_correct"] < 2]
    cheap_right = [r for r in per_item if r["cheap_fields_correct"] == 2]
    caught = [r for r in cheap_wrong if r["cheap_verdict"] != "ok"]
    false_alarms = [r for r in cheap_right if r["cheap_verdict"] != "ok"]
    gate_wrong = [r for r in per_item if r["gate_fields_correct"] < 2]

    data = {
        "experiment": "E2 gate quality",
        **_meta(
            get_tokenizer().name,
            {
                "labelled_by": "author, reading each issue body; every label carries a verbatim quote in bench/corpus/labels.json",
                "producers": "deterministic stand-ins (quotagate/extract.py), not models",
                "verifier": verifier.name,
                "gate_order": ["cheap", "careful"],
            },
        ),
        "summary": {
            "items": n,
            "fields": n * 2,
            "cheap_item_accuracy": round(sum(r["cheap_fields_correct"] for r in per_item) / (n * 2), 3),
            "gate_item_accuracy": round(sum(r["gate_fields_correct"] for r in per_item) / (n * 2), 3),
            "cheap_wrong_items": len(cheap_wrong),
            "gate_wrong_items": len(gate_wrong),
            "cheap_wrong_caught_by_verifier": len(caught),
            "false_alarms_on_correct_items": len(false_alarms),
            "escalated": sum(1 for r in per_item if r["gate_status"] == "escalated"),
            "refused": sum(1 for r in per_item if r["gate_status"] == "refused"),
            "accepted_wrong": sum(1 for r in per_item if r["gate_status"] != "refused" and r["gate_fields_correct"] < 2),
        },
        "per_item": per_item,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "e2_gate_quality.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


# -- E3 -----------------------------------------------------------------
def e3_projection(e1: Dict | None = None) -> Dict:
    e1 = e1 or e1_loop_cost()
    prices = load_prices()
    sonnet = price_of(prices, "claude-sonnet-5.5")
    haiku = price_of(prices, "claude-haiku-5.5")

    rows = []
    for row in e1["rows"]:
        usage = Usage(input=row["input_tokens"], output=row["output_tokens"])
        rows.append(
            {
                "strategy": row["strategy"],
                "model": "claude-sonnet-5.5",
                "input_tokens": usage.input,
                "output_tokens": usage.output,
                "usd": round(usd(usage, sonnet), 6),
            }
        )

    isolated = next(r for r in e1["rows"] if r["strategy"] == "isolated")
    naive = next(r for r in e1["rows"] if r["strategy"] == "naive")
    # Tiered: every per-item extraction turn on Haiku, the closing summary on Sonnet.
    extraction = [t for t in isolated["turns"] if t["item"] != "summary"]
    summary = [t for t in isolated["turns"] if t["item"] == "summary"]
    haiku_usd = usd(
        Usage(
            input=sum(t["input"] for t in extraction),
            output=sum(t["output"] for t in extraction),
        ),
        haiku,
    )
    summary_usd = usd(
        Usage(
            input=sum(t["input"] for t in summary),
            output=sum(t["output"] for t in summary),
        ),
        sonnet,
    )
    tiered_usd = round(haiku_usd + summary_usd, 6)
    rows.append(
        {
            "strategy": "isolated, haiku for extraction + sonnet for the summary",
            "model": "claude-haiku-5.5 + claude-sonnet-5.5",
            "input_tokens": sum(t["input"] for t in extraction) + sum(t["input"] for t in summary),
            "output_tokens": sum(t["output"] for t in extraction) + sum(t["output"] for t in summary),
            "usd": tiered_usd,
        }
    )

    data = {
        "experiment": "E3 projection",
        **_meta(
            get_tokenizer().name,
            {
                "prices": {"source": prices["source"], "checked": prices["checked"]},
                "assumption": (
                    "The same measured token counts priced at list rates. This is a projection, not an "
                    "invoice: a subscription does not bill per token, and Claude token counts run higher "
                    "than o200k counts. The ratio between strategies is the robust figure; the dollars are not."
                ),
            },
        ),
        "rows": rows,
        "naive_usd": round(usd(Usage(input=naive["input_tokens"], output=naive["output_tokens"]), sonnet), 6),
        "isolated_usd": round(usd(Usage(input=isolated["input_tokens"], output=isolated["output_tokens"]), sonnet), 6),
        "tiered_usd": tiered_usd,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "e3_projection.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def run_all() -> Dict:
    e1 = e1_loop_cost()
    e2 = e2_gate_quality()
    e3 = e3_projection(e1)
    return {"e1": e1, "e2": e2, "e3": e3}
