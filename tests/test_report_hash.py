import copy
import json
import pathlib
import sys
import unittest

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


if __name__ == "__main__":
    unittest.main()
