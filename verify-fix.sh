#!/bin/bash
# Verifies a fix for https://github.com/tailwindlabs/tailwindcss-intellisense/issues/1636
# against this fixture, using an unpatched npm server as the baseline.
#
# Usage: ./verify-fix.sh <path-to-tailwindcss-intellisense-checkout>
#
# Expected output with a correct fix:
#   scenario B: biggen=0, deep=0     (the fix excludes them)
#   scenario A: biggen/deep read     (no over-exclusion with default settings)
set -e
CHECKOUT="$(cd "$1" && pwd)"
[ -d "$CHECKOUT/packages/tailwindcss-language-server" ] || {
  echo "not a tailwindcss-intellisense checkout: $CHECKOUT" >&2
  exit 1
}
DIR="$(cd "$(dirname "$0")" && pwd)"

echo "== building language server from $CHECKOUT"
(cd "$CHECKOUT/packages/tailwindcss-language-server" && pnpm install --frozen-lockfile >/dev/null && pnpm run build >/dev/null)

echo "== preparing isolated fixture copy (outside the repo, so repo-level"
echo "== .gitignore files cannot poison the measurement)"
node "$DIR/generate-fixture.js" single >/dev/null
FIXTURE="$(mktemp -d)"
cleanup() { rm -rf "$FIXTURE"; }
trap cleanup EXIT
cp -r "$DIR/fixture/." "$FIXTURE/"
(cd "$FIXTURE" && npm i --no-audit --no-fund tailwindcss@4 @tailwindcss/oxide @tailwindcss/language-server >/dev/null 2>&1)
cp "$CHECKOUT/packages/tailwindcss-language-server/bin/tailwindcss-language-server" \
   "$CHECKOUT/packages/tailwindcss-language-server/bin/oxide-helper.js" \
   "$FIXTURE/node_modules/@tailwindcss/language-server/bin/"

echo
echo "== scenario B (excludes delivered via workspace/configuration)"
echo "== a correct fix reads biggen=0 deep=0 here:"
"$DIR/run.sh" "$FIXTURE" B 20 | tail -5

echo
echo "== scenario A (default settings)"
echo "== biggen/deep must still be read here (no over-exclusion):"
"$DIR/run.sh" "$FIXTURE" A 20 | tail -5
