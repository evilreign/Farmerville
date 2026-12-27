#!/bin/sh
# Rope bend check: every animal, sizes 1 and 2.65, the player 6 and 12 studs
# away, straight and the 50 degree tug turn, rest / Exhausted / Struggle head
# poses, and a frame-to-frame jump check. Needs python3 with numpy and lune. Exits 1 if any rope kinks.
#   tests/rope_bends/run.sh          the rope as the game shapes it now
#   tests/rope_bends/run.sh old      the rope as it was before RopeShape
set -e
cd "$(dirname "$0")/../.."
# A missing tool is not a rope that kinks: say so and exit 2, not 1.
LUNE=$(command -v lune || true)
[ -z "$LUNE" ] && [ -x /tmp/lunebin/lune ] && LUNE=/tmp/lunebin/lune
if [ -z "$LUNE" ]; then
	echo "rope_bends: lune is not installed (https://github.com/lune-org/lune/releases); the check did not run" >&2
	exit 2
fi
if ! python3 -c "import numpy" 2>/dev/null; then
	echo "rope_bends: python3 needs numpy (pip install numpy); the check did not run" >&2
	exit 2
fi
python3 tests/rope_bends/gen.py /tmp/rope_scenarios.json
"$LUNE" run tests/rope_bends/check.luau /tmp/rope_scenarios.json "$@"
