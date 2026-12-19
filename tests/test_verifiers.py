import unittest

from quotagate.extract import FIVE, WEEKLY
from quotagate.verifiers import (
    CoverageVerifier,
    PlaceholderVerifier,
    QuoteExistsVerifier,
    QuoteSupportsVerifier,
    UnstatedVerifier,
)

SOURCE = """Environment
- Plan: Pro (usage credits off)
- Version: 2.1.346
My 5-hour limit hit 100% while I was asleep.
"""


class QuoteTests(unittest.TestCase):
    def test_quote_found(self):
        v = QuoteExistsVerifier()
        out = {"plan": "pro", "evidence": {"plan": "- Plan: Pro (usage credits off)"}}
        self.assertTrue(v.check(out, SOURCE).ok)

    def test_quote_not_in_source(self):
        v = QuoteExistsVerifier()
        out = {"plan": "pro", "evidence": {"plan": "- Plan: Max 20x"}}
        self.assertEqual(v.check(out, SOURCE).code, "quote.not_in_source")

    def test_missing_quote_for_an_asserted_value(self):
        v = QuoteExistsVerifier()
        out = {"plan": "pro", "evidence": {"plan": ""}}
        self.assertEqual(v.check(out, SOURCE).code, "quote.missing")

    def test_missing_quote_is_fine_for_unstated(self):
        v = QuoteExistsVerifier(absent={"unstated"})
        out = {"plan": "unstated", "evidence": {"plan": ""}}
        self.assertTrue(v.check(out, SOURCE).ok)


class PlaceholderTests(unittest.TestCase):
    def test_placeholder_refused(self):
        v = PlaceholderVerifier()
        out = {"plan": "max", "evidence": {"plan": "- Claude Code version: [paste the output of claude --version]"}}
        self.assertEqual(v.check(out, SOURCE).code, "quote.placeholder")

    def test_plain_quote_passes(self):
        v = PlaceholderVerifier()
        out = {"plan": "pro", "evidence": {"plan": "- Plan: Pro (usage credits off)"}}
        self.assertTrue(v.check(out, SOURCE).ok)


class SupportTests(unittest.TestCase):
    def test_value_must_appear_in_its_quote(self):
        v = QuoteSupportsVerifier({"plan": {"pro": ["pro"], "max": ["max"]}})
        out = {"plan": "max", "evidence": {"plan": "- Plan: Pro (usage credits off)"}}
        self.assertEqual(v.check(out, SOURCE).code, "support.value_not_in_quote")

    def test_supported_value_passes(self):
        v = QuoteSupportsVerifier({"plan": {"pro": ["pro"]}})
        out = {"plan": "pro", "evidence": {"plan": "- Plan: Pro (usage credits off)"}}
        self.assertTrue(v.check(out, SOURCE).ok)


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.v = CoverageVerifier("limit", {"five_hour": FIVE, "weekly": WEEKLY}, "both")

    def test_one_limit_raised(self):
        self.assertTrue(self.v.check({"limit": "five_hour"}, SOURCE).ok)

    def test_wrong_limit(self):
        self.assertEqual(self.v.check({"limit": "weekly"}, SOURCE).code, "coverage.wrong_limit")

    def test_both_raised_but_only_one_answered(self):
        source = SOURCE + "Weekly limit went from 91% to 100%.\n"
        self.assertEqual(self.v.check({"limit": "five_hour"}, source).code, "coverage.missing_limit")
        self.assertTrue(self.v.check({"limit": "both"}, source).ok)

    def test_a_mention_without_a_problem_signal_is_not_raised(self):
        source = "My 5-hour limit hit 100%.\nFor context, weekly usage showed 19% used.\n"
        self.assertTrue(self.v.check({"limit": "five_hour"}, source).ok)


class UnstatedTests(unittest.TestCase):
    def test_word_boundary_pro_is_not_inside_prompt(self):
        v = UnstatedVerifier("plan", ["plan"], ["pro", "max", "team"])
        source = "Please prompt the user when the subscription usage is exhausted."
        self.assertTrue(v.check({"plan": "unstated"}, source).ok)

    def test_unstated_but_the_source_says_it(self):
        v = UnstatedVerifier("plan", ["plan"], ["pro", "max", "team"])
        source = "Environment: Claude Code desktop app, Team plan, Opus 5.5"
        self.assertEqual(v.check({"plan": "unstated"}, source).code, "unstated.but_source_states_it")

    def test_stated_answer_skips_the_check(self):
        v = UnstatedVerifier("plan", ["plan"], ["pro"])
        self.assertTrue(v.check({"plan": "pro"}, "nothing here").ok)


if __name__ == "__main__":
    unittest.main()
