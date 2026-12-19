"""A local ledger of model calls.

One row per call. The row records what the provider charged the window, which
task it belonged to, which model ran it and what the gate decided. Everything
else in this package reads from here, so there is exactly one place where a
number can come from.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .weights import Usage

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT    NOT NULL,
    task_id      TEXT    NOT NULL,
    turn         INTEGER NOT NULL DEFAULT 0,
    phase        TEXT    NOT NULL DEFAULT '',
    model        TEXT    NOT NULL,
    tier         TEXT    NOT NULL DEFAULT '',
    input_tokens INTEGER NOT NULL DEFAULT 0,
    cache_write  INTEGER NOT NULL DEFAULT 0,
    cache_read   INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    verifier     TEXT    NOT NULL DEFAULT '',
    gate         TEXT    NOT NULL DEFAULT '',
    note         TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS calls_ts ON calls (ts);
CREATE INDEX IF NOT EXISTS calls_task ON calls (task_id);
"""


@dataclass
class Call:
    ts: datetime
    task_id: str
    model: str
    usage: Usage
    turn: int = 0
    phase: str = ""
    tier: str = ""
    verifier: str = ""
    gate: str = ""
    note: str = ""


@dataclass
class TaskTotal:
    task_id: str
    calls: int = 0
    usage: Usage = field(default_factory=Usage)
    models: Dict[str, int] = field(default_factory=dict)

    def add(self, model: str, usage: Usage) -> None:
        self.calls += 1
        self.usage = Usage(
            input=self.usage.input + usage.input,
            cache_write=self.usage.cache_write + usage.cache_write,
            cache_read=self.usage.cache_read + usage.cache_read,
            output=self.usage.output + usage.output,
        )
        self.models[model] = self.models.get(model, 0) + 1


class Ledger:
    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self._db = sqlite3.connect(self.path)
        self._db.executescript(SCHEMA)
        self._db.commit()

    # -- writes ---------------------------------------------------------
    def record(self, call: Call) -> int:
        ts = call.ts.astimezone(timezone.utc).isoformat()
        cur = self._db.execute(
            "INSERT INTO calls (ts, task_id, turn, phase, model, tier,"
            " input_tokens, cache_write, cache_read, output_tokens,"
            " verifier, gate, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                ts,
                call.task_id,
                call.turn,
                call.phase,
                call.model,
                call.tier,
                call.usage.input,
                call.usage.cache_write,
                call.usage.cache_read,
                call.usage.output,
                call.verifier,
                call.gate,
                call.note,
            ),
        )
        self._db.commit()
        return int(cur.lastrowid)

    # -- reads ----------------------------------------------------------
    def calls(self) -> List[dict]:
        rows = self._db.execute(
            "SELECT ts, task_id, turn, phase, model, tier, input_tokens,"
            " cache_write, cache_read, output_tokens, verifier, gate, note"
            " FROM calls ORDER BY ts, id"
        ).fetchall()
        keys = [
            "ts", "task_id", "turn", "phase", "model", "tier", "input_tokens",
            "cache_write", "cache_read", "output_tokens", "verifier", "gate", "note",
        ]
        return [dict(zip(keys, row)) for row in rows]

    def timestamps(self) -> List[datetime]:
        return [datetime.fromisoformat(row["ts"]) for row in self.calls()]

    def usage_between(self, start: datetime, end: datetime) -> Usage:
        rows = self._db.execute(
            "SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(cache_write),0),"
            " COALESCE(SUM(cache_read),0), COALESCE(SUM(output_tokens),0)"
            " FROM calls WHERE ts >= ? AND ts < ?",
            (start.astimezone(timezone.utc).isoformat(), end.astimezone(timezone.utc).isoformat()),
        ).fetchone()
        return Usage(*[int(x) for x in rows])

    def totals_by_task(self) -> List[TaskTotal]:
        totals: Dict[str, TaskTotal] = {}
        for row in self.calls():
            t = totals.setdefault(row["task_id"], TaskTotal(row["task_id"]))
            t.add(
                row["model"],
                Usage(
                    input=row["input_tokens"],
                    cache_write=row["cache_write"],
                    cache_read=row["cache_read"],
                    output=row["output_tokens"],
                ),
            )
        return sorted(totals.values(), key=lambda t: t.usage.quota_units(), reverse=True)

    def escalations(self) -> int:
        return int(
            self._db.execute("SELECT COUNT(*) FROM calls WHERE gate = 'escalated'").fetchone()[0]
        )

    def close(self) -> None:
        self._db.close()


def demo_ledger(path: Optional[str] = None) -> Ledger:
    """A small synthetic ledger used by the CLI demo and by tests.

    It is marked as synthetic everywhere it surfaces; nothing here is a
    measurement of a real account.
    """
    from datetime import timedelta

    ledger = Ledger(path or ":memory:")
    base = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
    plan = [
        ("triage-usage-reports", "claude-sonnet-5.5", Usage(41200, 38000, 120000, 2400)),
        ("triage-usage-reports", "claude-sonnet-5.5", Usage(52000, 30000, 190000, 3100)),
        ("repo-wide-refactor", "claude-opus-5.5", Usage(88000, 61000, 420000, 9500)),
        ("repo-wide-refactor", "claude-opus-5.5", Usage(96000, 55000, 510000, 11200)),
        ("readme-rewrite", "claude-haiku-5.5", Usage(9000, 0, 12000, 1800)),
        ("flaky-test-hunt", "claude-sonnet-5.5", Usage(33000, 21000, 88000, 4200)),
    ]
    for i, (task, model, usage) in enumerate(plan):
        ledger.record(
            Call(
                ts=base + timedelta(minutes=17 * i),
                task_id=task,
                model=model,
                usage=usage,
                turn=i + 1,
                phase="run",
            )
        )
    return ledger
