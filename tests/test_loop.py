import json
import unittest
from pathlib import Path

from quotagate.extract import cheap
from quotagate.loop import STRATEGIES, run
from quotagate.tokens import get_tokenizer

CORPUS = Path(__file__).resolve().parent.parent / "bench" / "corpus" / "issues.json"


class LoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.issues = json.loads(CORPUS.read_text(encoding="utf-8"))[:5]
        cls.tokenizer = get_tokenizer()
        cls.runs = {s: run(cls.issues, s, cheap, cls.tokenizer) for s in STRATEGIES}

    def test_verdicts_are_identical_across_strategies(self):
        verdicts = [tuple(sorted(r.verdicts.items())) for r in self.runs.values()]
        self.assertEqual(len(set(verdicts)), 1)

    def test_evidence_is_retained_in_every_prompt(self):
        for result in self.runs.values():
            self.assertTrue(result.evidence_retained, result.strategy)

    def test_elision_and_isolation_both_cost_less_than_naive(self):
        naive = self.runs["naive"].total_input
        self.assertLess(self.runs["elided"].total_input, naive)
        self.assertLess(self.runs["isolated"].total_input, naive)

    def test_isolation_is_cheapest(self):
        self.assertLess(self.runs["isolated"].total_input, self.runs["elided"].total_input)

    def test_peak_context_shrinks(self):
        self.assertLess(self.runs["isolated"].peak_prompt, self.runs["naive"].peak_prompt)

    def test_unknown_strategy_rejected(self):
        with self.assertRaises(ValueError):
            run(self.issues, "telepathy", cheap, self.tokenizer)


if __name__ == "__main__":
    unittest.main()
