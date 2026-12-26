#!/bin/sh
# Rope bend check: every animal, sizes 1 and 2.65, the player 6 and 12 studs
# away, straight and the 50 degree tug turn, rest / Exhausted / Struggle head
# poses, and a frame-to-frame jump check. Needs python3 with numpy and lune. Exits 1 if any rope kinks.
#   tests/rope_bends/run.sh          the rope as the game shapes it now
#   tests/rope_bends/run.sh old      the rope as it was before RopeShape
set -e
cd "$(dirname "$0")/../.."
python3 tests/rope_bends/gen.py /tmp/rope_scenarios.json
lune run tests/rope_bends/check.luau /tmp/rope_scenarios.json "$@"
