# Receipt Ledger

Receipt Ledger anchors hashes of off-chain due-diligence reports in a
Gno.land realm, so anyone can later verify that a shared report is
byte-for-byte the one that was anchored.

The report itself stays off-chain. Its canonical JSON is hashed with
SHA-256, and only the digest, a title, the subject, a 0-100 risk
score and an optional link are stored on-chain. Changing any figure
in the report changes the hash and fails verification.

## How it works

1. Write the report off-chain. Every figure comes from a supplied
   payload; absent fields stay `null`, never estimated.
2. Hash it: `python3 tools/report_hash.py fixtures/sample-report.json`
   prints the SHA-256, the risk score and the `Anchor` arguments.
3. Anchor it on-chain with `Anchor(hash, title, subject, risk, uri)`.
   The first anchor wins; a hash can never be re-anchored or
   overwritten, by anyone.
4. A reader recomputes the hash and calls `Verify(hash)`. A match
   proves the report is unchanged since the recorded block height.
5. Other readers can `Endorse(hash)` once each. The registrant cannot
   endorse their own receipt. Only the registrant can
   `Revoke(hash, reason)`, and the revoked record stays visible as a
   tombstone instead of disappearing.

The realm holds no coins, accepts no payments and makes no external
calls. User-supplied text is escaped before it is rendered.

## Realm

`realm/receiptledger.gno`, package path
`gno.land/r/g1djaqulu5dhwhwqkfn40dnjhsus6mqslw0sngzr/receiptledger`.

| Function | What it does |
|---|---|
| `Anchor(hash, title, subject, risk, uri)` | Anchor a 64-hex SHA-256 digest. Panics on invalid input or a duplicate hash. |
| `Verify(hash)` | True when the hash is anchored and not revoked. |
| `Exists(hash)` / `Count()` / `HashAt(i)` | Registry lookups and enumeration. |
| `Get(hash)` | Stored title, subject, URI, risk, registrant, height, status, endorsements. |
| `Endorse(hash)` | One endorsement per address, never the registrant. Returns the new count. |
| `Revoke(hash, reason)` | Registrant-only, once, with a reason. The record remains. |
| `RiskBand(risk)` | `low` / `moderate` / `elevated` / `high` label for a score. |
| `Render(path)` | gnoweb pages: `""` lists recent receipts, `receipt/<hash>` shows one, `how` explains the flow. |

Events `Anchored`, `Endorsed` and `Revoked` are emitted for indexers.

## Run the tests

100 tests in total: 9 Gno realm tests and 91 Python tests for the
hashing tool. Requires the Gno toolchain v1.8.1 (`gno`, `gnokey`)
and Python 3.10+.
The prebuilt `gno` binary needs the Gno source tree for its standard
library; point `GNOROOT` at a checkout of `gnolang/gno` at `v1.8.1`.

```sh
cd realm
gno fmt -w *.gno
gno lint ./...
gno test -v .          # 9 tests

cd ..
python3 -m unittest discover -s tests -v   # 91 tests
python3 tools/report_hash.py fixtures/sample-report.json
python3 tools/report_hash.py fixtures/sample-report.json \
  --check f26ba69bfeb9423310e33070740a8a9e6acdf9849c8ec5f95e0929ef5ece672a
```

The Gno tests cover anchoring and verification, uppercase-hash
normalisation, duplicate-anchor rejection, input validation (hash
shape, title/subject length, risk range, URI scheme), endorsement
rules, revocation rules, risk bands, and `Render` output including
markdown escaping of user text. The Python tests cover the canonical
form (sorted compact JSON, nested key order, Unicode kept as UTF-8,
null versus missing fields, boolean versus integer, list order),
each risk-flag weight on its own, non-boolean and malformed flag
values scoring zero, and the CLI `--check` match/mismatch exit codes,
defaults, and rejection of a non-object report. A parametrized case
table (`tests/test_report_hash_cases.py`, 75 tests) adds canonical
rendering of every JSON scalar and escaping rule, six independently
computed SHA-256 vectors that pin the anchored byte format, fourteen
single-field mutations of the sample report that must each change the
hash, every pair and triple of risk flags scored against its weights,
malformed flag values, and CLI check/anchor-argument cases.

## Deploy to testnet

Target: Gno.land testnet Onyx, chain `onyx-1`, RPC
`https://rpc.onyx.testnets.gno.land:443`, faucet
https://faucet.gno.land.

Status: live on Onyx. Deployed 12 Dec 2026, deploy transaction
`GSBzqZgDraeyjkTl5aZv86Ao1I2cdPjxMHgIl+rnln0=` at height 1806804
(gas used 23,779,082). The package approver enabled the realm, and
on 14 Dec 2026 the sample report (hash
`f26ba69bfeb9423310e33070740a8a9e6acdf9849c8ec5f95e0929ef5ece672a`)
was anchored with the `Anchor` call in `deploy.sh`: transaction
`2O31/EZkBsEgMpi3uabyAFf+T8cO2pEWoLIhQIJabNY=` at height 1839596,
and `Verify` for that hash reads back `true` with `Count()` = 1.
`deploy.sh` runs the full sequence: it simulates first to measure
gas, deploys the realm, anchors the sample report, and reads
`Verify` back.

```sh
# 1. Fund g1djaqulu5dhwhwqkfn40dnjhsus6mqslw0sngzr at https://faucet.gno.land
# 2. Then:
./deploy.sh
```

After deployment the realm is readable at
`https://onyx.testnets.gno.land/r/g1djaqulu5dhwhwqkfn40dnjhsus6mqslw0sngzr/receiptledger`.

## Layout

- `realm/` — the Gno realm, its tests and `gnomod.toml`
- `tools/report_hash.py` — canonical JSON hashing, risk scoring, and
  the `Anchor` argument payload. It never signs or sends anything.
- `fixtures/sample-report.json` — synthetic example report
- `tests/` — Python tests for the hashing tool
- `deploy.sh` — testnet deploy and sample-anchor script

## Disclosure

The grounded-report concept (figures copied from a supplied payload,
missing fields never estimated, hash anchored on-chain) is adapted
from the author's earlier December 2026 due-diligence prototypes on
other chains. The Gno realm, its endorsement and revocation rules,
the `Render` pages and all tests here are new.

This is a research and provenance tool, not financial advice.
Testnet only; no real funds.

## License

MIT. See `LICENSE`.
