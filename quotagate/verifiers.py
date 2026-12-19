"""Verifiers: the part that makes a downgrade safe.

A verifier sees three things and nothing else: the structured output, the
source text it was derived from, and the evidence the producer attached to
each field. It answers pass or fail with a named reason. It never calls a
model, so it costs nothing to run and it cannot be talked into a pass.

What a verifier can and cannot do is worth stating plainly, because the
benchmark in this repo measures exactly that boundary:

* It can check that a quoted line exists in the source, character for
  character after whitespace normalisation.
* It can check that the value is supported by its own quote.
* It can refuse a quote that is a placeholder or a fenced code block.
* It can refuse an "unstated" answer when the source plainly states the thing.
* It cannot know that a human's own sentence is wrong, or that a quote is
  real but about a different subject. Those are the failures that get through.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence

PLACEHOLDER_PATTERNS = [
    re.compile(r"\[paste[^\]]*\]", re.I),
    re.compile(r"\[[^\]]*version[^\]]*\]", re.I),
    re.compile(r"<[^>]{0,40}>"),
    re.compile(r"\bTODO\b"),
    re.compile(r"xxx+", re.I),
]


@dataclass(frozen=True)
class Verdict:
    ok: bool
    code: str
    detail: str = ""


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


class Verifier:
    name = "abstract"

    def check(self, output: Dict, source: str) -> Verdict:  # pragma: no cover
        raise NotImplementedError


class AllOf(Verifier):
    def __init__(self, *parts: Verifier) -> None:
        self.parts: List[Verifier] = list(parts)
        self.name = "all_of(" + ",".join(p.name for p in self.parts) + ")"

    def check(self, output: Dict, source: str) -> Verdict:
        for part in self.parts:
            verdict = part.check(output, source)
            if not verdict.ok:
                return verdict
        return Verdict(True, "ok", self.name)


class ShapeVerifier(Verifier):
    """Every field present, every value inside its allowed set."""

    name = "shape"

    def __init__(self, allowed: Dict[str, Sequence[str]], absent: Iterable[str] = ()) -> None:
        self.allowed = {k: set(v) for k, v in allowed.items()}
        self.absent = set(absent)

    def check(self, output: Dict, source: str) -> Verdict:
        for field_name, values in self.allowed.items():
            if field_name not in output:
                return Verdict(False, "shape.missing_field", field_name)
            if output[field_name] not in values:
                return Verdict(False, "shape.bad_value", f"{field_name}={output[field_name]!r}")
        evidence = output.get("evidence")
        if not isinstance(evidence, dict):
            return Verdict(False, "shape.no_evidence", "evidence block missing")
        for field_name in self.allowed:
            if field_name not in evidence:
                return Verdict(False, "shape.no_evidence", field_name)
        return Verdict(True, "ok")


class QuoteExistsVerifier(Verifier):
    """Every attached quote must appear verbatim in the source."""

    name = "quote_exists"

    def __init__(self, absent: Iterable[str] = ()) -> None:
        self.absent = set(absent)

    def check(self, output: Dict, source: str) -> Verdict:
        haystack = _norm(source)
        for field_name, quote in output.get("evidence", {}).items():
            if not quote:
                if output.get(field_name) in self.absent:
                    continue
                return Verdict(False, "quote.missing", field_name)
            if _norm(quote) not in haystack:
                return Verdict(False, "quote.not_in_source", field_name)
        return Verdict(True, "ok")


class QuoteSupportsVerifier(Verifier):
    """The value has to be supported by the quote attached to it."""

    name = "quote_supports"

    def __init__(self, tokens: Dict[str, Dict[str, Sequence[str]]], absent: Iterable[str] = ()) -> None:
        self.tokens = {k: {v: list(ts) for v, ts in m.items()} for k, m in tokens.items()}
        self.absent = set(absent)

    def check(self, output: Dict, source: str) -> Verdict:
        evidence = output.get("evidence", {})
        for field_name, value in output.items():
            if field_name == "evidence" or field_name not in self.tokens:
                continue
            if value in self.absent:
                continue
            quote = _norm(evidence.get(field_name, ""))
            wanted = self.tokens[field_name].get(value, [])
            if not wanted:
                return Verdict(False, "support.unknown_value", f"{field_name}={value!r}")
            if not any(_norm(t) in quote for t in wanted):
                return Verdict(False, "support.value_not_in_quote", f"{field_name}={value!r}")
        return Verdict(True, "ok")


class PlaceholderVerifier(Verifier):
    """A quote may not be a placeholder or come from a code fence."""

    name = "no_placeholder"

    def check(self, output: Dict, source: str) -> Verdict:
        for field_name, quote in output.get("evidence", {}).items():
            if not quote:
                continue
            for pattern in PLACEHOLDER_PATTERNS:
                if pattern.search(quote):
                    return Verdict(False, "quote.placeholder", field_name)
        return Verdict(True, "ok")


class UnstatedVerifier(Verifier):
    """An "unstated" answer is only right when the source really is silent.

    ``cue_tokens`` are the words that would have to appear in the source for
    the answer to be stated. If any line carrying one of those words also
    carries a value token, then "unstated" is wrong.
    """

    name = "unstated_is_true"

    def __init__(self, field_name: str, cue_tokens: Sequence[str], value_tokens: Sequence[str]) -> None:
        self.field_name = field_name
        # Word boundaries matter: "pro" is inside "prompt", and a substring
        # match there produces a false alarm that looks like a real catch.
        self.cue_tokens = [re.compile(rf"(?<![a-z0-9]){re.escape(t.lower())}(?![a-z0-9])") for t in cue_tokens]
        self.value_tokens = [re.compile(rf"(?<![a-z0-9]){re.escape(t.lower())}(?![a-z0-9])") for t in value_tokens]

    def check(self, output: Dict, source: str) -> Verdict:
        if output.get(self.field_name) != "unstated":
            return Verdict(True, "ok")
        for line in source.splitlines():
            low = line.lower()
            if any(c.search(low) for c in self.cue_tokens) and any(v.search(low) for v in self.value_tokens):
                return Verdict(False, "unstated.but_source_states_it", line.strip()[:120])
        return Verdict(True, "ok")


SALIENCE = re.compile(
    r"\b(100|9[0-9])\s?%|\bhit\b|\breached\b|\bexhaust\w*\b|\bdid not reset\b|"
    r"\bconsumed\b|\bused up\b|\brising\b|\bwent from\b|\bstops? being used\b",
    re.I,
)


class CoverageVerifier(Verifier):
    """Did the answer name every limit the report actually raises?

    The rule: a limit counts as raised when a line names it *and* carries a
    sign that it is a problem (a percentage at or near the cap, or a word like
    hit, exhausted, consumed, did not reset). A line that names both limits
    counts for both.

    This is a heuristic, and the benchmark reports what it misses. It cannot
    tell a complaint from a mention, so a limit the reporter brings up only as
    context at a low percentage is invisible to it.
    """

    name = "coverage"

    def __init__(self, field_name: str, groups: Dict[str, re.Pattern], combined: str) -> None:
        self.field_name = field_name
        self.groups = groups
        self.combined = combined

    def _present(self, source: str) -> set:
        present: set = set()
        for line in source.splitlines():
            matched = {name for name, pat in self.groups.items() if pat.search(line)}
            if len(matched) > 1:
                present |= matched
            elif matched and SALIENCE.search(line):
                present |= matched
        return present

    def check(self, output: Dict, source: str) -> Verdict:
        present = self._present(source)
        answer = output.get(self.field_name)
        if len(present) > 1 and answer != self.combined:
            return Verdict(False, "coverage.missing_limit", f"source raises {sorted(present)}; answer={answer!r}")
        if len(present) == 1:
            only = next(iter(present))
            if answer not in (only, self.combined):
                return Verdict(False, "coverage.wrong_limit", f"source raises {only}; answer={answer!r}")
        return Verdict(True, "ok")
