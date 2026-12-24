"""Farmerville gazelle generator (Blender 5.x, run as a Python module). The model is in savannah_hoofed.py.

    /tmp/bvenv/bin/python assets/blender/gazelle.py --preview     # options in zone8_common.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from savannah_hoofed import Gazelle  # noqa: E402
from zone8_common import main  # noqa: E402

if __name__ == "__main__":
	main(Gazelle)
