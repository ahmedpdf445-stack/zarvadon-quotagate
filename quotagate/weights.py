"""Quota weights and list prices.

Two different things live here and they are never mixed:

* ``QUOTA_WEIGHTS`` turns a usage record into *quota units*. A subscription
  limit is not a token count; it is a weighted count in which an output token
  costs several input tokens and a cache read costs a fraction of one. The
  multipliers are taken from published list prices, where the ratio between
  the four token classes is the same across the Claude 5.5 family:

      input 1.0, cache write 1.25, cache read 0.05, output 5.0

* ``load_prices`` reads USD-per-million-token list prices from
  ``prices.json``, which carries its source URL and the date it was checked.

Neither is a measurement. The measurement is the token count; these turn it
into a share of a limit and into money, and the assumptions are stated
wherever a figure produced from them is printed.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict

QUOTA_WEIGHTS = {
    "input": 1.0,
    "cache_write": 1.25,
    "cache_read": 0.05,
    "output": 5.0,
}

WEIGHT_SOURCE = (
    "Ratios from Anthropic list prices (Claude 5.5 family): cache write 1.25x "
    "input, cache read 0.05x input, output 5x input. "
    "https://platform.claude.com/docs/en/about-claude/pricing checked 2026-12-19."
)


@dataclass(frozen=True)
class Usage:
    input: int = 0
    cache_write: int = 0
    cache_read: int = 0
    output: int = 0

    def total_tokens(self) -> int:
        return self.input + self.cache_write + self.cache_read + self.output

    def quota_units(self) -> float:
        return (
            self.input * QUOTA_WEIGHTS["input"]
            + self.cache_write * QUOTA_WEIGHTS["cache_write"]
            + self.cache_read * QUOTA_WEIGHTS["cache_read"]
            + self.output * QUOTA_WEIGHTS["output"]
        )


@dataclass(frozen=True)
class Price:
    input: float
    output: float
    cache_write: float
    cache_read: float


def load_prices(path: Path | None = None) -> Dict[str, object]:
    path = path or Path(__file__).with_name("prices.json")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def price_of(prices: Dict[str, object], model: str) -> Price:
    models = prices["models"]  # type: ignore[index]
    if model not in models:
        raise KeyError(f"no list price recorded for {model!r}")
    row = models[model]
    return Price(
        input=float(row["input"]),
        output=float(row["output"]),
        cache_write=float(row["cache_write"]),
        cache_read=float(row["cache_read"]),
    )


def usd(usage: Usage, price: Price) -> float:
    """USD for one usage record at list price. Per-million-token rates."""
    return (
        usage.input * price.input
        + usage.output * price.output
        + usage.cache_write * price.cache_write
        + usage.cache_read * price.cache_read
    ) / 1_000_000
