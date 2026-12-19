"""Context strategies for a multi-turn agent task.

The expensive thing in an agent run is not the answer. It is the transcript
that is re-sent with every turn. Turn t sends the system prompt, the tool
schemas, and every tool result and assistant message before it, so the same
characters are paid for once per remaining turn. This module builds those
prompts three ways so the difference can be counted instead of argued about.

* ``naive``    - one conversation, every tool result kept in full forever.
* ``elided``   - one conversation, each tool result replaced by a one-line
                 digest once its verdict exists.
* ``isolated`` - each item is triaged in a fresh context (what a subagent
                 does); only the verdict line returns to the parent.

Every strategy builds real prompt strings and every count is measured on
those strings. The verdicts are identical by construction, and the harness
asserts it, so the comparison is about cost and not about quality.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Sequence

from .tokens import Tokenizer

SYSTEM = (
    "You are a triage agent for a public issue tracker. For each issue you read, "
    "answer with one line: #<number>: plan=<pro|max|team|other|unstated> "
    "limit=<five_hour|weekly|both|unstated>. Do not guess; if the issue does not "
    "state it, answer unstated."
)
TOOLS = "read_issue(number) -> the full issue text, as posted"
STRATEGIES = ("naive", "elided", "isolated")


def render(messages: Sequence[tuple[str, str]]) -> str:
    return "\n\n".join(f"[{role}]\n{content}" for role, content in messages)


def verdict_line(number: int, output: Dict) -> str:
    return f"#{number}: plan={output['plan']} limit={output['limit']}"


def digest(body: str, limit: int = 90) -> str:
    first = " ".join(body.split())
    return f"[read: {len(body)} chars; digest: {first[:limit]}...]"


@dataclass
class Turn:
    turn: int
    item: str
    prompt_tokens: int
    output_tokens: int
    prompt_chars: int


@dataclass
class RunResult:
    strategy: str
    turns: List[Turn] = field(default_factory=list)
    verdicts: Dict[str, str] = field(default_factory=dict)
    evidence_retained: bool = True

    @property
    def total_input(self) -> int:
        return sum(t.prompt_tokens for t in self.turns)

    @property
    def total_output(self) -> int:
        return sum(t.output_tokens for t in self.turns)

    @property
    def peak_prompt(self) -> int:
        return max((t.prompt_tokens for t in self.turns), default=0)

    @property
    def calls(self) -> int:
        return len(self.turns)


def run(
    items: Sequence[dict],
    strategy: str,
    producer: Callable[[str], Dict],
    tokenizer: Tokenizer,
) -> RunResult:
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown strategy {strategy!r}")
    result = RunResult(strategy=strategy)

    if strategy == "isolated":
        parent: List[tuple[str, str]] = []
        for i, item in enumerate(items):
            sub = [
                ("system", SYSTEM),
                ("tools", TOOLS),
                ("user", f"Triage issue #{item['number']}."),
                ("tool", item["body"]),
            ]
            prompt = render(sub)
            if item["body"] not in prompt:
                result.evidence_retained = False
            output = producer(item["body"])
            line = verdict_line(item["number"], output)
            result.verdicts[str(item["number"])] = line
            result.turns.append(
                Turn(i + 1, str(item["number"]), tokenizer.count(prompt), tokenizer.count(line), len(prompt))
            )
            parent.append(("assistant", line))
        closing = parent + [("user", "Write the triage table, one line per issue.")]
        prompt = render([("system", SYSTEM), ("tools", TOOLS)] + closing)
        table = "\n".join(result.verdicts.values())
        result.turns.append(
            Turn(len(items) + 1, "summary", tokenizer.count(prompt), tokenizer.count(table), len(prompt))
        )
        return result

    messages: List[tuple[str, str]] = [("system", SYSTEM), ("tools", TOOLS)]
    for i, item in enumerate(items):
        messages.append(("user", f"Triage issue #{item['number']}."))
        messages.append(("tool", item["body"]))
        prompt = render(messages)
        if item["body"] not in prompt:
            result.evidence_retained = False
        output = producer(item["body"])
        line = verdict_line(item["number"], output)
        result.verdicts[str(item["number"])] = line
        result.turns.append(
            Turn(i + 1, str(item["number"]), tokenizer.count(prompt), tokenizer.count(line), len(prompt))
        )
        messages.append(("assistant", line))
        if strategy == "elided":
            messages[-2] = ("tool", digest(item["body"]))
    return result
