#!/usr/bin/env python3
"""Canonicalise a due-diligence report and hash it for Receipt Ledger.

The report is JSON. Canonical form: keys sorted, no insignificant
whitespace, UTF-8, non-ASCII kept as-is. The SHA-256 of those bytes
is the value anchored on-chain with Anchor(...). Anyone holding the
report can recompute the hash and call Verify(hash) on the realm.

This tool never signs or sends a transaction. It prints the hash and
the exact gnokey arguments for the Anchor call.

Usage:
    python3 tools/report_hash.py fixtures/sample-report.json
    python3 tools/report_hash.py fixtures/sample-report.json --check <sha256hex>
"""

import argparse
import hashlib
import json
import sys


def canonical_bytes(report: dict) -> bytes:
    return json.dumps(
        report, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def report_hash(report: dict) -> str:
    return hashlib.sha256(canonical_bytes(report)).hexdigest()


def risk_score(report: dict) -> int:
    """Explainable risk flags, 0-100. Missing fields score nothing and
    are never estimated; they are listed so a reader can see the gaps."""
    flags = report.get("risk_flags") if isinstance(report, dict) else None
    if not isinstance(flags, dict):
        flags = {}
    weights = {
        "thin_liquidity": 30,
        "holder_concentration": 25,
        "small_holder_base": 15,
        "mint_authority_active": 15,
        "freeze_authority_active": 15,
    }
    return min(100, sum(w for k, w in weights.items() if flags.get(k) is True))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="path to the report JSON file")
    parser.add_argument("--check", metavar="SHA256",
                        help="verify the report hashes to this value")
    args = parser.parse_args()

    with open(args.report, encoding="utf-8") as fh:
        report = json.load(fh)
    if not isinstance(report, dict):
        print("report must be a JSON object", file=sys.stderr)
        return 2

    digest = report_hash(report)
    if args.check:
        ok = digest == args.check.strip().lower()
        print(f"{'MATCH' if ok else 'MISMATCH'}: computed {digest}")
        return 0 if ok else 1

    title = str(report.get("title") or "Due-diligence report")
    subject = str(report.get("subject") or "unknown")
    print(f"sha256:  {digest}")
    print(f"title:   {title}")
    print(f"subject: {subject}")
    print(f"risk:    {risk_score(report)}")
    print()
    print("Anchor arguments (hash, title, subject, risk, uri):")
    print(f'  -args "{digest}" -args "{title}" -args "{subject}" '
          f'-args "{risk_score(report)}" -args ""')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
