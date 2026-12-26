# Measuring eyes and necks

Plain Python + numpy + PIL scripts that read the exported `assets/Animals/*.glb`
and print the data for `Animals.SPECIES.<S>.eyes` and `.neck`.

    cd assets/blender/measure
    python3 final.py   # necks -> /tmp/neck.json (per-species cut window in WIN)
    python3 eyes.py    # eyes  -> /tmp/eyes.json (per-species seeds in measure.py)

Neck: a plane perpendicular to the last Neck -> Head joint axis, slid from the
Head joint back along the neck (`t` = fraction of that bone) within the
species' window in `final.py`'s WIN; the slimmest stable section wins. The
centre is the cross-section loop's centroid; radius encloses the loop (+3%,
narrow fins such as manes filtered out). Add a new species to WIN (and to SP
in side.py, the variant to read) before running.
Eyes: texture-based; the dark eye patch is found on Head-weighted triangles.
Add a seed for a new species in measure.py.

These were written as one-off tools; expect to adjust windows and seeds for
new body shapes and check the printed sanity numbers.

Base of the neck (where the lasso rests): `python3 base.py`, see its docstring.
