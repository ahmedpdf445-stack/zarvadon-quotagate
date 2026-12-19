"""Token counting with an explicit, recorded tokenizer.

Every number this package prints comes from a Tokenizer object, and the
object's ``name`` travels with the number. There is no silent fallback that
looks exact: if the real tokenizer is missing, the approximation says so in
its own name and in every results file it produces.
"""
from __future__ import annotations


class Tokenizer:
    """A token counter. Subclasses must set ``name``."""

    name = "abstract"

    def count(self, text: str) -> int:  # pragma: no cover - interface
        raise NotImplementedError

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"<Tokenizer {self.name}>"


class TiktokenTokenizer(Tokenizer):
    """A real BPE tokenizer from the ``tiktoken`` package."""

    def __init__(self, encoding: str = "o200k_base") -> None:
        import tiktoken  # imported lazily so the package works without it

        self._enc = tiktoken.get_encoding(encoding)
        self.name = f"tiktoken:{encoding}"

    def count(self, text: str) -> int:
        if not text:
            return 0
        return len(self._enc.encode(text, disallowed_special=()))


class ApproxTokenizer(Tokenizer):
    """Fallback: four characters per token.

    Kept only so the harness runs with no dependencies. It is off by a wide
    margin on code and JSON, which is why its name is never hidden.
    """

    name = "approx:chars/4"

    def count(self, text: str) -> int:
        if not text:
            return 0
        return max(1, (len(text) + 3) // 4)


def get_tokenizer(encoding: str = "o200k_base") -> Tokenizer:
    """Return the best available tokenizer, with its name attached."""
    try:
        return TiktokenTokenizer(encoding)
    except Exception:
        return ApproxTokenizer()
