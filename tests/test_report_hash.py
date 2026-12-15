import contextlib
import copy
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import report_hash  # noqa: E402

FIXTURE = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "sample-report.json"


class ReportHashTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_hash_is_64_hex(self):
        digest = report_hash.report_hash(self.report)
        self.assertEqual(len(digest), 64)
        int(digest, 16)

    def test_key_order_does_not_change_hash(self):
        reordered = dict(reversed(list(self.report.items())))
        self.assertEqual(report_hash.report_hash(self.report),
                         report_hash.report_hash(reordered))

    def test_changing_a_figure_changes_hash(self):
        changed = copy.deepcopy(self.report)
        changed["figures"]["liquidity_usd"] += 1
        self.assertNotEqual(report_hash.report_hash(self.report),
                            report_hash.report_hash(changed))

    def test_risk_score_weights(self):
        # thin 30 + concentration 25 + small base 15 + mint 15 = 85
        self.assertEqual(report_hash.risk_score(self.report), 85)

    def test_missing_flags_score_zero(self):
        self.assertEqual(report_hash.risk_score({}), 0)
        self.assertEqual(report_hash.risk_score({"risk_flags": None}), 0)

    def test_risk_capped_at_100(self):
        report = {"risk_flags": {k: True for k in (
            "thin_liquidity", "holder_concentration", "small_holder_base",
            "mint_authority_active", "freeze_authority_active")}}
        self.assertEqual(report_hash.risk_score(report), 100)


class CanonicalFormTests(unittest.TestCase):
    def test_canonical_bytes_sorted_and_compact(self):
        self.assertEqual(
            report_hash.canonical_bytes({"b": 1, "a": {"d": 2, "c": 3}}),
            b'{"a":{"c":3,"d":2},"b":1}')

    def test_nested_key_order_does_not_change_hash(self):
        left = {"figures": {"liquidity_usd": 10, "holders": 5}, "title": "T"}
        right = {"title": "T", "figures": {"holders": 5, "liquidity_usd": 10}}
        self.assertEqual(report_hash.report_hash(left),
                         report_hash.report_hash(right))

    def test_unicode_kept_as_utf8_not_escaped(self):
        raw = report_hash.canonical_bytes({"subject": "caf\u00e9"})
        self.assertIn("caf\u00e9".encode("utf-8"), raw)
        self.assertNotIn(b"\\u00e9", raw)

    def test_null_field_differs_from_missing_field(self):
        # An absent figure recorded as null is a different report from
        # one that omits the field, so the hashes must not collide.
        self.assertNotEqual(report_hash.report_hash({"holders": None}),
                            report_hash.report_hash({}))

    def test_boolean_differs_from_integer_one(self):
        self.assertNotEqual(
            report_hash.report_hash({"mint_authority_active": True}),
            report_hash.report_hash({"mint_authority_active": 1}))

    def test_list_order_changes_hash(self):
        self.assertNotEqual(report_hash.report_hash({"flags": ["a", "b"]}),
                            report_hash.report_hash({"flags": ["b", "a"]}))


class RiskScoreDetailTests(unittest.TestCase):
    def test_each_flag_weight_individually(self):
        weights = {"thin_liquidity": 30, "holder_concentration": 25,
                   "small_holder_base": 15, "mint_authority_active": 15,
                   "freeze_authority_active": 15}
        for flag, weight in weights.items():
            with self.subTest(flag=flag):
                self.assertEqual(
                    report_hash.risk_score({"risk_flags": {flag: True}}),
                    weight)

    def test_only_literal_true_flags_score(self):
        for value in (False, 1, "yes", None):
            with self.subTest(value=value):
                self.assertEqual(report_hash.risk_score(
                    {"risk_flags": {"thin_liquidity": value}}), 0)
        # Malformed flag containers score zero instead of crashing.
        self.assertEqual(report_hash.risk_score({"risk_flags": ["x"]}), 0)
        self.assertEqual(report_hash.risk_score({"risk_flags": "x"}), 0)
        self.assertEqual(report_hash.risk_score(None), 0)


class CliTests(unittest.TestCase):
    def _run_cli(self, payload_text, extra_args=()):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", encoding="utf-8") as fh:
            fh.write(payload_text)
            fh.flush()
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(
                    sys, "argv", ["report_hash.py", fh.name, *extra_args]):
                with contextlib.redirect_stdout(out), \
                        contextlib.redirect_stderr(err):
                    code = report_hash.main()
        return code, out.getvalue(), err.getvalue()

    def test_cli_check_match_uppercase_and_mismatch_codes(self):
        report = {"title": "T", "subject": "S", "risk_flags": {}}
        digest = report_hash.report_hash(report)
        code, out, _ = self._run_cli(json.dumps(report),
                                     ["--check", digest.upper()])
        self.assertEqual(code, 0)
        self.assertIn("MATCH", out)
        code, out, _ = self._run_cli(json.dumps(report),
                                     ["--check", "0" * 64])
        self.assertEqual(code, 1)
        self.assertIn("MISMATCH", out)

    def test_cli_defaults_and_rejects_non_object(self):
        code, out, _ = self._run_cli("{}")
        self.assertEqual(code, 0)
        self.assertIn("title:   Due-diligence report", out)
        self.assertIn("subject: unknown", out)
        self.assertIn("risk:    0", out)
        code, _, err = self._run_cli("[1, 2, 3]")
        self.assertEqual(code, 2)
        self.assertIn("must be a JSON object", err)


if __name__ == "__main__":
    unittest.main()
