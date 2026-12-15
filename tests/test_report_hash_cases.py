"""Parametrized case tables for the hashing tool (75 tests).

Each table row becomes its own named test, so a failure points at the
exact input. Groups: canonical rendering (20), known SHA-256 vectors
(6), single-field mutation sensitivity (14), risk-flag pairs and
triples (20), malformed flag values (8), CLI paths (7).
"""
import contextlib
import copy
import io
import itertools
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import report_hash  # noqa: E402

FIXTURE = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "sample-report.json"
WEIGHTS = {"thin_liquidity": 30, "holder_concentration": 25,
           "small_holder_base": 15, "mint_authority_active": 15,
           "freeze_authority_active": 15}


def _add(cls, name, fn):
    fn.__name__ = name
    setattr(cls, name, fn)


class CanonicalRenderingCases(unittest.TestCase):
    pass


_CANONICAL = [
    ("zero", {"v": 0}, b'{"v":0}'),
    ("negative_int", {"v": -7}, b'{"v":-7}'),
    ("float", {"v": 1.5}, b'{"v":1.5}'),
    ("integral_float_keeps_point_zero", {"v": 2.0}, b'{"v":2.0}'),
    ("large_int_no_separators", {"v": 1000000}, b'{"v":1000000}'),
    ("true", {"v": True}, b'{"v":true}'),
    ("false", {"v": False}, b'{"v":false}'),
    ("null", {"v": None}, b'{"v":null}'),
    ("empty_string", {"v": ""}, b'{"v":""}'),
    ("quote_escaped", {"v": 'say "hi"'}, b'{"v":"say \\"hi\\""}'),
    ("newline_escaped", {"v": "a\nb"}, b'{"v":"a\\nb"}'),
    ("tab_escaped", {"v": "a\tb"}, b'{"v":"a\\tb"}'),
    ("backslash_escaped", {"v": "a\\b"}, b'{"v":"a\\\\b"}'),
    ("unicode_symbol_utf8", {"v": "✓"}, '{"v":"✓"}'.encode("utf-8")),
    ("empty_list", {"v": []}, b'{"v":[]}'),
    ("empty_nested_object", {"v": {}}, b'{"v":{}}'),
    ("mixed_list", {"v": [1, "a", None, True]}, b'{"v":[1,"a",null,true]}'),
    ("case_sensitive_key_sort", {"b": 1, "A": 2, "a": 3},
     b'{"A":2,"a":3,"b":1}'),
    ("numeric_keys_sort_lexicographically", {"10": "x", "2": "y"},
     b'{"10":"x","2":"y"}'),
    ("deeply_nested_sort", {"z": {"y": {"b": 1, "a": 2}}},
     b'{"z":{"y":{"a":2,"b":1}}}'),
]
assert len(_CANONICAL) == 20
for _name, _report, _expected in _CANONICAL:
    def _case(self, report=_report, expected=_expected):
        self.assertEqual(report_hash.canonical_bytes(report), expected)
    _add(CanonicalRenderingCases, f"test_canonical_{_name}", _case)


class KnownVectorCases(unittest.TestCase):
    pass


# Digests computed independently of this tool (sha256sum of the
# canonical bytes); they pin the exact byte format anchors rely on.
_VECTORS = [
    ("empty_object", {},
     "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"),
    ("single_int", {"a": 1},
     "015abd7f5cc57a2dd94b7590f04ad8084273905ee33ec5cebeae62276a97f862"),
    ("single_string", {"a": "x"},
     "bac82bcae3ff0e486fd02d6dce53dc6444bcbd21f6ab5dea0a69e86e8b723b7f"),
    ("risk_zero", {"risk": 0},
     "3153b2eeb127371914bf2fa38ef163d6f096edb938cee18aad4f049e23918a76"),
    ("title_subject", {"title": "T", "subject": "S"},
     "e465e40f85c34262f066422fca00c992980393e5132ce84f7d1f356c0aa763ad"),
    ("nested_figures", {"figures": {"holders": 318}},
     "1c67adcd2e3606e31f0405290dd9b539de6061a4b2ae054bb5d53e66bdb03a28"),
]
assert len(_VECTORS) == 6
for _name, _report, _digest in _VECTORS:
    def _case(self, report=_report, digest=_digest):
        self.assertEqual(report_hash.report_hash(report), digest)
    _add(KnownVectorCases, f"test_known_vector_{_name}", _case)


class MutationSensitivityCases(unittest.TestCase):
    pass


def _mutate(path, value):
    def apply(report):
        node = report
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    return apply


_MUTATIONS = [
    ("title_one_char", _mutate(("title",), "Sample token due-diligence reporu")),
    ("subject_case", _mutate(("subject",), "sample")),
    ("holders_plus_one", _mutate(("figures", "holders"), 319)),
    ("holders_minus_one", _mutate(("figures", "holders"), 317)),
    ("liquidity_plus_one", _mutate(("figures", "liquidity_usd"), 42001)),
    ("top10_share_tenth", _mutate(("figures", "top10_holder_share_pct"), 61.6)),
    ("mint_authority_flip", _mutate(("figures", "mint_authority_active"), False)),
    ("freeze_authority_flip", _mutate(("figures", "freeze_authority_active"), True)),
    ("null_becomes_true", _mutate(("figures", "contract_verified"), True)),
    ("notes_word", _mutate(("notes",), "Every figure is copied.")),
    ("generated_for", _mutate(("generated_for",), "another example")),
    ("risk_flag_flip", _mutate(("risk_flags", "thin_liquidity"), False)),
    ("field_removed", lambda r: r.pop("notes")),
    ("field_added", _mutate(("extra",), 1)),
]
assert len(_MUTATIONS) == 14
for _name, _apply in _MUTATIONS:
    def _case(self, apply=_apply):
        base = json.loads(FIXTURE.read_text(encoding="utf-8"))
        changed = copy.deepcopy(base)
        apply(changed)
        self.assertNotEqual(report_hash.report_hash(base),
                            report_hash.report_hash(changed))
    _add(MutationSensitivityCases, f"test_mutation_{_name}_changes_hash", _case)


class RiskCombinationCases(unittest.TestCase):
    pass


_COMBOS = (list(itertools.combinations(WEIGHTS, 2))
           + list(itertools.combinations(WEIGHTS, 3)))
assert len(_COMBOS) == 20
for _combo in _COMBOS:
    def _case(self, combo=_combo):
        report = {"risk_flags": {flag: True for flag in combo}}
        expected = min(100, sum(WEIGHTS[flag] for flag in combo))
        self.assertEqual(report_hash.risk_score(report), expected)
    _label = "_".join(flag.split("_")[0] for flag in _combo)
    _add(RiskCombinationCases, f"test_risk_combo_{_label}", _case)


class MalformedFlagCases(unittest.TestCase):
    pass


_MALFORMED = [
    ("false", {"thin_liquidity": False}, 0),
    ("zero", {"thin_liquidity": 0}, 0),
    ("one", {"thin_liquidity": 1}, 0),
    ("string_true", {"thin_liquidity": "true"}, 0),
    ("null", {"thin_liquidity": None}, 0),
    ("list", {"thin_liquidity": [True]}, 0),
    ("unknown_flag_only", {"brand_new_flag": True}, 0),
    ("unknown_flag_ignored_beside_known",
     {"brand_new_flag": True, "thin_liquidity": True}, 30),
]
assert len(_MALFORMED) == 8
for _name, _flags, _expected in _MALFORMED:
    def _case(self, flags=_flags, expected=_expected):
        self.assertEqual(
            report_hash.risk_score({"risk_flags": flags}), expected)
    _add(MalformedFlagCases, f"test_malformed_flag_{_name}", _case)


class CliCases(unittest.TestCase):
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


_CLI_REPORT = {"title": "Quarterly review", "subject": "TOKEN",
               "risk_flags": {"thin_liquidity": True}}
_CLI_DIGEST = report_hash.report_hash(_CLI_REPORT)
_CLI = [
    ("check_exact_match", json.dumps(_CLI_REPORT),
     ["--check", _CLI_DIGEST], 0, "MATCH"),
    ("check_whitespace_padded_digest", json.dumps(_CLI_REPORT),
     ["--check", f"  {_CLI_DIGEST}  "], 0, "MATCH"),
    ("check_truncated_digest_mismatch", json.dumps(_CLI_REPORT),
     ["--check", _CLI_DIGEST[:63]], 1, "MISMATCH"),
    ("rejects_json_string", '"just a string"', [], 2, None),
    ("rejects_json_number", "42", [], 2, None),
    ("rejects_json_null", "null", [], 2, None),
    ("anchor_args_carry_title_subject_risk", json.dumps(_CLI_REPORT),
     [], 0, f'-args "{_CLI_DIGEST}" -args "Quarterly review" '
            f'-args "TOKEN" -args "30" -args ""'),
]
assert len(_CLI) == 7
for _name, _payload, _args, _code, _needle in _CLI:
    def _case(self, payload=_payload, args=_args, code=_code,
              needle=_needle):
        got, out, err = self._run_cli(payload, args)
        self.assertEqual(got, code)
        if needle is None:
            self.assertIn("must be a JSON object", err)
        else:
            self.assertIn(needle, out)
    _add(CliCases, f"test_cli_{_name}", _case)


if __name__ == "__main__":
    unittest.main()
