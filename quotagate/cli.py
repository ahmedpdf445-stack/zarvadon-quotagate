"""Command line entry point: ``python3 -m quotagate``."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import bench, policy, report
from .extract import PRODUCERS
from .gate import Gate
from .ledger import Ledger, demo_ledger
from .loop import run as run_loop
from .tokens import get_tokenizer


def cmd_report(args: argparse.Namespace) -> int:
    if args.ledger:
        ledger = Ledger(args.ledger)
        print(f"ledger: {args.ledger}")
    else:
        ledger = demo_ledger()
        print("ledger: SYNTHETIC demo rows, not a measurement of any real account")
    print()
    print(report.window_report(ledger))
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    data = bench.run_all()
    print("E1  loop cost")
    print(report.e1_table(data["e1"]))
    print()
    print("E2  gate quality")
    print(report.e2_table(data["e2"]))
    print()
    print("E3  projection at list prices")
    print(report.e3_table(data["e3"]))
    print()
    print("headline")
    print(report.headline(data["e1"], data["e2"], data["e3"]))
    print()
    print(f"results written to {bench.RESULTS}")
    return 0


def cmd_route(args: argparse.Namespace) -> int:
    spec = policy.TaskSpec(
        task_id=args.task_id,
        needs=frozenset(args.needs.split(",")),
        default_tier=args.default,
        verifier=args.verifier,
    )
    decision = policy.route(spec)
    print(json.dumps(decision.__dict__, indent=2))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    source = Path(args.file).read_text(encoding="utf-8")
    gate = Gate(PRODUCERS, bench.build_verifier(), order=["cheap", "careful"])
    result = gate.run(source)
    print(json.dumps(
        {
            "status": result.status,
            "tier": result.tier,
            "reason": result.reason,
            "output": result.output,
            "attempts": [
                {"tier": a.tier, "verdict": a.verdict.code, "detail": a.verdict.detail}
                for a in result.attempts
            ],
        },
        indent=2,
    ))
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    print("=" * 68)
    print("1. where the quota went (synthetic ledger)")
    print("=" * 68)
    print(report.window_report(demo_ledger()))
    print()
    print("=" * 68)
    print("2. the same task, three context strategies")
    print("=" * 68)
    e1 = bench.e1_loop_cost()
    print(report.e1_table(e1))
    print()
    print("=" * 68)
    print("3. the gate: what it catches, what it refuses")
    print("=" * 68)
    e2 = bench.e2_gate_quality()
    print(report.e2_table(e2))
    for item in e2["per_item"]:
        if item["gate_status"] != "accepted":
            print()
            print(f"  issue #{item['issue']}: label {item['label']}")
            print(f"  cheap tier said {item['cheap']} -> {item['cheap_verdict']}")
            print(f"  gate: {item['gate_status']} at {item['gate_tier']} ({item['gate_reason'][:80]})")
            print(f"  returned: {item['gate_output']}")
    print()
    print("=" * 68)
    print("4. the router refuses to downgrade a task nobody can check")
    print("=" * 68)
    for verifier in ("coverage", None):
        spec = policy.TaskSpec("triage-usage-reports", frozenset({"extract"}), "sonnet", verifier)
        d = policy.route(spec)
        print(f"  verifier={verifier!r:12} -> {d.tier:7} {d.model:20} {d.reason}")
    print()
    print("=" * 68)
    print("5. what it would cost at list prices")
    print("=" * 68)
    print(report.e3_table(bench.e3_projection(e1)))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="quotagate", description="Meter, attribute and gate agent usage.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("report", help="show where a ledger's quota went")
    p.add_argument("--ledger", help="path to a SQLite ledger; omit for the synthetic demo")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("bench", help="run the three experiments and write bench/results")
    p.set_defaults(func=cmd_bench)

    p = sub.add_parser("demo", help="the full walkthrough")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("route", help="ask the router which tier a task should use")
    p.add_argument("--task-id", default="task")
    p.add_argument("--needs", default="extract")
    p.add_argument("--default", default="sonnet")
    p.add_argument("--verifier", default=None)
    p.set_defaults(func=cmd_route)

    p = sub.add_parser("check", help="run the gate over one issue body")
    p.add_argument("--file", required=True)
    p.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
