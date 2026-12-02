#!/bin/sh
# Run every unit's fast test suite (each folder next to PlantSimCore/) against this working copy of plantsim (installed editable in each
# unit's .venv). Run before any core commit. Usage: scripts/test_units.sh [extra pytest args, e.g. -m slow]
set -e
here=$(cd "$(dirname "$0")/.." && pwd)
status=0
for unit in "$here"/../*/; do
    unit=$(cd "$unit" && pwd)
    [ "$unit" = "$here" ] && continue
    grep -qs '"plantsim' "$unit/pyproject.toml" || continue
    echo "== $(basename "$unit")"
    if [ ! -x "$unit/.venv/bin/pytest" ]; then echo "   no .venv/bin/pytest, skipped"; status=1; continue; fi
    out=$(cd "$unit" && .venv/bin/pytest -q "$@" 2>&1) && rc=0 || rc=$?
    if [ $rc = 0 ] || [ $rc = 5 ]; then echo "   $(echo "$out" | tail -1)"   # 5: no tests selected (e.g. no slow tests yet)
    else echo "$out" | tail -20; status=1; fi
done
exit $status
