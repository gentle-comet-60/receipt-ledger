#!/bin/sh
# Deploy Receipt Ledger to the Gno.land Onyx testnet and anchor the
# sample report. Prerequisite: the deploy key below is funded from
# https://faucet.gno.land (hCaptcha, done in a browser) and exists in
# the local gnokey keybase under the name "receiptledger".
set -eu

KEY=receiptledger
ADDR=g1djaqulu5dhwhwqkfn40dnjhsus6mqslw0sngzr
PKG="gno.land/r/$ADDR/receiptledger"
CHAIN=onyx-1
REMOTE=https://rpc.onyx.testnets.gno.land:443
cd "$(dirname "$0")"

echo "Balance of $ADDR:"
gnokey query -remote "$REMOTE" "bank/balances/$ADDR" || true

echo "Simulating deploy to measure gas..."
gnokey maketx addpkg \
  -pkgpath "$PKG" \
  -pkgdir ./realm \
  -gas-fee 1000000ugnot -gas-wanted 20000000 \
  -chainid "$CHAIN" -remote "$REMOTE" -simulate only \
  "$KEY"

echo "Deploying $PKG ..."
gnokey maketx addpkg \
  -pkgpath "$PKG" \
  -pkgdir ./realm \
  -gas-fee 1000000ugnot -gas-wanted 20000000 \
  -chainid "$CHAIN" -remote "$REMOTE" -broadcast \
  "$KEY"

HASH=$(python3 tools/report_hash.py fixtures/sample-report.json | awk '/^sha256:/{print $2}')
echo "Anchoring sample report $HASH ..."
gnokey maketx call \
  -pkgpath "$PKG" -func Anchor \
  -args "$HASH" \
  -args "Sample token due-diligence report" \
  -args "SAMPLE" \
  -args "85" \
  -args "" \
  -gas-fee 1000000ugnot -gas-wanted 5000000 \
  -chainid "$CHAIN" -remote "$REMOTE" -broadcast \
  "$KEY"

echo "Verify($HASH) should return true:"
gnokey query -remote "$REMOTE" \
  "vm/qeval" -data "$PKG.Verify(\"$HASH\")" || true

echo "Realm page: https://onyx.testnets.gno.land/r/$ADDR/receiptledger"
