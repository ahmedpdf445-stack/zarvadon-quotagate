import unittest

from quotagate.gate import Gate
from quotagate.policy import TaskSpec, route
from quotagate.verifiers import Verdict, Verifier


class PolicyTests(unittest.TestCase):
    def test_cheapest_tier_used_when_it_is_the_default(self):
        d = route(TaskSpec("t", frozenset({"extract"}), "haiku"))
        self.assertEqual(d.tier, "haiku")
        self.assertFalse(d.downgraded)
        self.assertEqual(d.reason, "cheapest_tier_is_default")

    def test_downgrade_allowed_only_with_a_verifier(self):
        with_verifier = route(TaskSpec("t", frozenset({"extract"}), "sonnet", "coverage"))
        self.assertTrue(with_verifier.downgraded)
        self.assertEqual(with_verifier.tier, "haiku")
        self.assertIn("downgrade_with_verifier", with_verifier.reason)

        without = route(TaskSpec("t", frozenset({"extract"}), "sonnet", None))
        self.assertFalse(without.downgraded)
        self.assertEqual(without.tier, "sonnet")
        self.assertEqual(without.reason, "no_verifier")

    def test_capability_floor_is_never_crossed(self):
        d = route(TaskSpec("t", frozenset({"judgement"}), "sonnet", "coverage"))
        self.assertEqual(d.tier, "opus")
        self.assertEqual(d.reason, "capability_floor")

    def test_no_tier_meets_requirements(self):
        with self.assertRaises(ValueError):
            route(TaskSpec("t", frozenset({"telepathy"}), "sonnet"))


class AlwaysFails(Verifier):
    name = "always_fails"

    def check(self, output, source):
        return Verdict(False, "nope", "")


class PlanIsMax(Verifier):
    name = "plan_is_max"

    def check(self, output, source):
        if output.get("plan") == "max":
            return Verdict(True, "ok")
        return Verdict(False, "plan.not_max", repr(output.get("plan")))


class AlwaysPasses(Verifier):
    name = "always_passes"

    def check(self, output, source):
        return Verdict(True, "ok")


def producer(value):
    return lambda source: {"plan": value}


class GateTests(unittest.TestCase):
    def test_accepted_at_first_tier(self):
        gate = Gate({"cheap": producer("pro"), "careful": producer("max")}, AlwaysPasses())
        result = gate.run("source")
        self.assertEqual(result.status, "accepted")
        self.assertEqual(result.tier, "cheap")
        self.assertEqual(len(result.attempts), 1)

    def test_escalates_when_the_first_tier_fails(self):
        gate = Gate(
            {"cheap": producer("pro"), "careful": producer("max")},
            PlanIsMax(),
        )
        result = gate.run("source")
        self.assertEqual(result.status, "escalated")
        self.assertEqual(result.tier, "careful")
        self.assertEqual(result.output, {"plan": "max"})
        self.assertEqual(result.attempts[0].verdict.code, "plan.not_max")

    def test_refuses_rather_than_returning_a_bad_answer(self):
        gate = Gate({"cheap": producer("pro"), "careful": producer("pro")}, AlwaysFails())
        result = gate.run("source")
        self.assertEqual(result.status, "refused")
        self.assertIsNone(result.output)


if __name__ == "__main__":
    unittest.main()
