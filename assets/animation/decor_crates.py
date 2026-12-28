"""Joints of the crates that have a pack of their own (assets/blender/crates.py). Run decor_rig.py, not this file."""
from decor_rig import CRATE

RIGS = {n: CRATE for n in ("crate_rustic", "crate_leisure", "crate_whimsy", "crate_grand")}


def clips():
    """Every crate plays the same ones: crate_clips in decor_rig.py."""
