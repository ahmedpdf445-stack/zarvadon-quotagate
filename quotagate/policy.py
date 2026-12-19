"""Tier routing.

The router's job is not to pick the cheapest model. It is to pick the cheapest
model whose output can still be checked. A downgrade without a verifier is a
guess about quality, and a guess about quality on a task nobody checks is how
a cheap run turns into a wrong answer nobody notices.

So the rule is narrow on purpose:

* the tier must meet the task's capability floor (never downgrade past it);
* a downgrade below the task's default tier is allowed only when a verifier
  is attached to the task;
* with no verifier the router keeps the default tier and says why.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, List, Optional


@dataclass(frozen=True)
class Tier:
    name: str
    model: str
    rank: int
    capabilities: FrozenSet[str]


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    needs: FrozenSet[str]
    default_tier: str
    verifier: Optional[str] = None


@dataclass(frozen=True)
class Decision:
    task_id: str
    tier: str
    model: str
    downgraded: bool
    reason: str


DEFAULT_TIERS: Dict[str, Tier] = {
    "haiku": Tier("haiku", "claude-haiku-5.5", 0, frozenset({"extract", "classify", "short_context"})),
    "sonnet": Tier("sonnet", "claude-sonnet-5.5", 1, frozenset({"extract", "classify", "short_context", "tools", "code_edit"})),
    "opus": Tier("opus", "claude-opus-5.5", 2, frozenset({"extract", "classify", "short_context", "tools", "code_edit", "long_horizon", "judgement"})),
}


def route(spec: TaskSpec, tiers: Dict[str, Tier] | None = None) -> Decision:
    tiers = tiers or DEFAULT_TIERS
    if spec.default_tier not in tiers:
        raise KeyError(f"unknown default tier {spec.default_tier!r}")
    default = tiers[spec.default_tier]

    eligible: List[Tier] = [t for t in tiers.values() if spec.needs <= t.capabilities]
    if not eligible:
        raise ValueError(f"no tier meets the requirements of {spec.task_id!r}")

    cheapest = min(eligible, key=lambda t: t.rank)

    if cheapest.rank > default.rank:
        # The task needs something the default tier cannot do. Move up, never down.
        return Decision(spec.task_id, cheapest.name, cheapest.model, False, "capability_floor")
    if cheapest.rank == default.rank:
        return Decision(spec.task_id, default.name, default.model, False, "cheapest_tier_is_default")
    if spec.verifier:
        return Decision(
            spec.task_id, cheapest.name, cheapest.model, True, f"downgrade_with_verifier:{spec.verifier}"
        )
    return Decision(spec.task_id, default.name, default.model, False, "no_verifier")
