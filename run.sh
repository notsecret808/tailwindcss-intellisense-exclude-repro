#!/bin/bash
# Runs one scenario and prints measured results.
# Usage: ./run.sh <fixture-dir> <A|B> [seconds]
set -e
FIXTURE="$(cd "$1" && pwd)"
SCENARIO="${2:-A}"
SECONDS_="${3:-25}"
DIR="$(cd "$(dirname "$0")" && pwd)"

gcc -shared -fPIC -O2 -o "$DIR/openatspy.so" "$DIR/openatspy.c" -ldl
export OPENSPY_LOG="$FIXTURE/opens.log"
rm -f "$OPENSPY_LOG"

LD_PRELOAD="$DIR/openatspy.so" python3 "$DIR/lsp_driver.py" "$FIXTURE" "$SCENARIO" "$SECONDS_" 2>&1 | grep -v 'read_delta=    0.00'

echo "--- measured file opens ---"
printf 'total successful:  %s\n' "$(grep -c ' ok ' "$OPENSPY_LOG")"
printf 'EMFILE failures:   %s\n' "$(grep -c ' EMFILE ' "$OPENSPY_LOG" || true)"
printf 'biggen/ files:      %s\n' "$(grep ' ok ' "$OPENSPY_LOG" | grep -c '/biggen/ignored/' || true)"
printf 'deep/ files:        %s\n' "$(grep ' ok ' "$OPENSPY_LOG" | grep -c '/deep/' || true)"
