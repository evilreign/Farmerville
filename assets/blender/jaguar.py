"""Farmerville jaguar generator (Blender 5.x, run as a Python module). The model is in jungle_cats.py.

    /tmp/bvenv/bin/python assets/blender/jaguar.py --preview     # options in zone6_common.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jungle_cats import Jaguar  # noqa: E402
from zone6_common import main  # noqa: E402

if __name__ == "__main__":
	main(Jaguar)
