"""Stand-in extractors.

The benchmark needs two producers of the same structured answer so that a
cheap one and a careful one can be compared on identical inputs. These are
deterministic stand-ins, not models: no API key, no network, no cost, and the
same answer every run. They exist so that the *gate* can be measured. They
are not a claim about how any real model performs, and every results file says
so.

Both return the same shape:

    {"plan": ..., "limit": ..., "evidence": {"plan": "<source line>", "limit": "<source line>"}}

The evidence is what the verifier checks. A producer that cannot show its
work is treated as wrong even when its value happens to be right, which is the
point: a claim with no quote cannot be audited.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

PLAN_VALUES = ["pro", "max", "team", "other", "unstated"]
LIMIT_VALUES = ["five_hour", "weekly", "both", "unstated"]
ABSENT = "unstated"

PLAN_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("max", re.compile(r"\$\s?200|\bmax\b", re.I)),
    ("pro", re.compile(r"\bpro\b", re.I)),
    ("team", re.compile(r"\bteam\b", re.I)),
    ("other", re.compile(r"\b(ultra|enterprise|business|plus)\b", re.I)),
]
FIVE = re.compile(r"5[\s-]?hour|five[\s-]?hour", re.I)
WEEKLY = re.compile(r"weekly", re.I)
CUE = re.compile(r"^\s*(?:[-*]\s*)?(plan|subscription|product|tier|account)\s*[:：]", re.I)
INLINE_PLAN = re.compile(r"(?:on|paying for)\s+(?:the\s+)?\**([A-Za-z$0-9 ]{2,20}?)\**\s+plan", re.I)


def _line_with(source: str, match: re.Match) -> str:
    start = source.rfind("\n", 0, match.start()) + 1
    end = source.find("\n", match.end())
    end = len(source) if end == -1 else end
    return source[start:end].strip()


def cheap(source: str) -> Dict:
    """First mention wins. No structure, no cues, no cross-check."""
    best: Tuple[int, str, str] = (10**9, "unstated", "")
    for value, pattern in PLAN_PATTERNS:
        m = pattern.search(source)
        if m and m.start() < best[0]:
            best = (m.start(), value, _line_with(source, m))
    plan, plan_line = best[1], best[2]

    five = FIVE.search(source)
    week = WEEKLY.search(source)
    if five and (not week or five.start() < week.start()):
        limit, limit_line = "five_hour", _line_with(source, five)
    elif week:
        limit, limit_line = "weekly", _line_with(source, week)
    else:
        limit, limit_line = "unstated", ""

    return {"plan": plan, "limit": limit, "evidence": {"plan": plan_line, "limit": limit_line}}


def careful(source: str) -> Dict:
    """Reads the structure: labelled fields first, then explicit sentences."""
    lines = source.splitlines()

    plan, plan_line = "unstated", ""
    for line in lines:
        if CUE.match(line):
            low = line.lower()
            if re.search(r"\$200|\bmax\b", low):
                plan, plan_line = "max", line.strip()
                break
            if re.search(r"\bpro\b", low):
                plan, plan_line = "pro", line.strip()
                break
            if re.search(r"\bteam\b", low):
                plan, plan_line = "team", line.strip()
                break
            if re.search(r"\b(ultra|enterprise|business|plus)\b", low):
                plan, plan_line = "other", line.strip()
                break

    if plan == "unstated":
        for line in lines:
            m = INLINE_PLAN.search(line)
            if m:
                low = m.group(0).lower()
                if "$200" in low or "max" in low:
                    plan, plan_line = "max", line.strip()
                elif "pro" in low:
                    plan, plan_line = "pro", line.strip()
                elif "team" in low:
                    plan, plan_line = "team", line.strip()
                elif re.search(r"ultra|enterprise|business|plus", low):
                    plan, plan_line = "other", line.strip()
                if plan != "unstated":
                    break

    if plan == "unstated":
        for line in lines:
            low = line.lower()
            if re.search(r"\$\s?200", low) and "subscri" in low:
                plan, plan_line = "max", line.strip()
                break
            if "claude max" in low:
                plan, plan_line = "max", line.strip()
                break
            if "claude pro" in low:
                plan, plan_line = "pro", line.strip()
                break
            if "claude team" in low:
                plan, plan_line = "team", line.strip()
                break

    five = [ln for ln in lines if FIVE.search(ln)]
    week = [ln for ln in lines if WEEKLY.search(ln)]
    if five and week:
        limit = "both"
        limit_line = (five[0] if len(five[0]) >= len(week[0]) else week[0]).strip()
    elif five:
        limit, limit_line = "five_hour", five[0].strip()
    elif week:
        limit, limit_line = "weekly", week[0].strip()
    else:
        limit, limit_line = "unstated", ""

    return {"plan": plan, "limit": limit, "evidence": {"plan": plan_line, "limit": limit_line}}


PRODUCERS = {"cheap": cheap, "careful": careful}
