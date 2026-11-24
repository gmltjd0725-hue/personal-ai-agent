
import unittest
from app.agent.natural_claim_guard import audit_natural_claims

SOURCE = {
    "example.py": (
        "def alpha(x):\n"
        "    return beta(x)\n"
        "def beta(x):\n"
        "    return x\n"
    )
}

def sentence(a, b):
    return a + "()\uAC00 " + b + "()\uB97C \uD638\uCD9C\uD569\uB2C8\uB2E4."

class NaturalGuardTests(unittest.TestCase):
    def test_correct_direction(self):
        result = audit_natural_claims(sentence("alpha", "beta"), SOURCE)
        self.assertEqual(result["supported_static"], 1)

    def test_reverse_direction(self):
        result = audit_natural_claims(sentence("beta", "alpha"), SOURCE)
        self.assertEqual(result["reverse_edge_review"], 1)

    def test_unknown_function(self):
        result = audit_natural_claims(sentence("unknown", "beta"), SOURCE)
        self.assertEqual(result["insufficient"], 1)

    def test_no_claim(self):
        result = audit_natural_claims("Some other explanation.", SOURCE)
        self.assertEqual(result["claims_checked"], 0)

    def test_other_function_names(self):
        sources = {
            "custom.py": (
                "def process(x):\n"
                "    return transform(x)\n"
                "def transform(x):\n"
                "    return x\n"
            )
        }
        result = audit_natural_claims(
            sentence("process", "transform"), sources
        )
        self.assertEqual(result["supported_static"], 1)

    def test_nested_call_not_assigned_to_outer(self):
        sources = {
            "nested.py": (
                "def outer():\n"
                "    def inner():\n"
                "        target()\n"
                "    return inner\n"
                "def target():\n"
                "    return None\n"
            )
        }
        result = audit_natural_claims(
            sentence("outer", "target"), sources
        )
        self.assertEqual(result["insufficient"], 1)
