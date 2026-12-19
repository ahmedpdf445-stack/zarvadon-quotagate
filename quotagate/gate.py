"""The gate: run cheap, check, escalate, and name the reason.

The gate never returns an unchecked answer quietly. A run ends one of three
ways and every ending is recorded:

* ``accepted`` - the cheapest allowed tier produced output that a verifier passed;
* ``escalated`` - it did not, so the next tier was tried and passed;
* ``refused`` - no tier produced output a verifier would accept, so the run
  stops with the last reason instead of returning the least bad guess.

The refusal is the product. A gate that always finds a way to answer is not a
gate.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from .verifiers import Verdict, Verifier

Producer = Callable[[str], Dict]


@dataclass
class Attempt:
    tier: str
    output: Dict
    verdict: Verdict


@dataclass
class GateResult:
    status: str
    output: Optional[Dict]
    tier: str
    reason: str
    attempts: List[Attempt] = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return self.status == "accepted"


class Gate:
    def __init__(
        self,
        producers: Dict[str, Producer],
        verifier: Verifier,
        order: Optional[List[str]] = None,
    ) -> None:
        self.producers = producers
        self.verifier = verifier
        self.order = order or list(producers)

    def run(self, source: str) -> GateResult:
        attempts: List[Attempt] = []
        for tier in self.order:
            output = self.producers[tier](source)
            verdict = self.verifier.check(output, source)
            attempts.append(Attempt(tier, output, verdict))
            if verdict.ok:
                status = "accepted" if len(attempts) == 1 else "escalated"
                return GateResult(status, output, tier, verdict.code, attempts)
        last = attempts[-1].verdict
        return GateResult("refused", None, attempts[-1].tier, f"{last.code}: {last.detail}", attempts)
