"""The 18 races of World 2 (tiers 19 to 36): one file for each in race_w2/, with its rooster, its course and what its
bridges look like. This builds them with the tools of World 1's races (race_chickens.py, race_courses.py,
race_bridges.py, race_bridge_looks.py), whose rules hold here too.

    python assets/blender/race_w2.py chicken Drill          # assets/Animals/RaceChicken_<Name>.glb and its picture
    python assets/blender/race_w2.py face Drill             # its face as the sign-up card frames it, to /tmp/racedraft
    python assets/blender/race_w2.py course RaceG           # a pack of three courses, W1Pack_RaceG.glb, and pictures
    python assets/blender/race_w2.py skin Drill             # the bridge's texture for that look: before its bridge pack
    python assets/blender/race_w2.py bridge RaceBridgeD     # a pack of six bridge looks, and pictures
    python assets/blender/race_w2.py luau                   # prints the rows for RaceThemes.luau and Faces.luau
With --draft all but luau make something quick in /tmp/w1draft or /tmp/racedraft, and course, skin and bridge take the
name of a look instead of a pack.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ORDER = ("Drill", "Bats", "Geode", "Magnet", "Dino", "Stoneage", "Moth", "Flytrap", "Chime", "Kraken", "Viking", "Aurora",
         "Bones", "Tomb", "Forge", "Phoenix", "Vimana", "Sun")
COURSES = {"Race" + letter: tuple(sorted(ORDER[i * 3:i * 3 + 3])) for i, letter in enumerate("GHIJKL")}
BRIDGES = {"RaceBridge" + letter: tuple(sorted(ORDER[i * 6:i * 6 + 6])) for i, letter in enumerate("DEF")}
DRAFT = "--draft" in sys.argv


def module(look):
    m = importlib.import_module("race_w2." + look.lower())
    m.Bird.SPLIT_UV = True                                  # no paint of one part on another (bird_common.split_overlaps)
    return m


def shared(looks):
    import race_courses2 as R2
    from race_courses import B, BRIGHT
    for look in looks:
        m = module(look)
        B.PAINTS.update(m.PAINTS)
        if getattr(m, "BRIGHT", False):
            BRIGHT.add(look)
    return R2.RC, R2.WP


def of(looks, name):
    return {look: getattr(module(look), name) for look in looks}


def course(name):
    packs = {"Solo" + name: (name,)} if DRAFT else {name: COURSES[name]}
    (pack, looks), = packs.items()
    RC, WP = shared(looks)
    RC.PACKS, RC.GLOW = packs, {look: t["glow"] for look, t in of(looks, "THEME").items()}
    RC.GROUND = {look: (t["track"][1][0], t["infield"][1]) for look, t in of(looks, "THEME").items()}
    WP.PROPS[pack] = {"Race_%s_%s" % (look, piece): getattr(module(look), piece.lower()) for look in looks for piece in RC.PIECES}
    os.makedirs(WP.OUT, exist_ok=True)
    if "--no-build" not in sys.argv:
        WP.build_pack(pack)
        WP.check(pack)
    if "--no-preview" not in sys.argv:
        for look in looks:
            RC.preview(look)


def bridge_looks(looks, packs):
    RC, WP = shared(looks)
    import race_bridge_looks as BL
    from race_courses import B
    for look in looks:
        m = module(look)
        for slot, paint in m.MATERIALS.items():
            kind, how = B.PAINTS["bl_%s_%s" % (look, slot)] = paint or B.PAINTS["mossrock"]
            B.PAINTS["bl_%s_%s_h" % (look, slot)] = (kind, dict(how, mode="h")) if kind == "planks" else (kind, how)
        BL.GLOW[look] = m.THEME["glow"]
        BL.ROPES[look] = m.LINE_ROPE
        (BL.CHAINS if m.SWING[0] == "chain" else BL.SWING_ROPES)[look] = m.SWING[1]
    BL.PACKS = packs
    BL.top = lambda s, look: module(look).top(s)
    BL.hanging = lambda s, look, x, z, i: module(look).hanging(s, x, z, i)
    BL.emblem = lambda s, look, M: module(look).emblem(s, M)
    BL.PIECES["BridgeTop"] = BL.top
    for pack, names in packs.items():
        WP.PROPS[pack] = {"Race_%s_%s" % (look, piece): (lambda s, f=f, look=look: f(s, look)) for look in names for piece, f in BL.PIECES.items()}
    os.makedirs(WP.OUT, exist_ok=True)
    return BL


def bridge(name):
    packs = {"SoloBridge" + name: (name,)} if DRAFT else {name: BRIDGES[name]}
    (pack, looks), = packs.items()
    BL = bridge_looks(looks, packs)
    if "--no-build" not in sys.argv:
        BL.build(pack)
    if "--no-preview" not in sys.argv:
        for look in looks:
            BL.preview(look)


def skin(names):
    BL = bridge_looks(names, {})
    BL.MATERIALS = of(names, "MATERIALS")
    import race_bridges as RB
    RB.T.clear_scene()
    own, _ = RB.master()
    RB.as_exported(own)
    RB.skins(own)


def chicken(names):
    import race_chickens as C
    C.CREATURES = {look: module(look).Bird for look in names}
    for look in names:                                      # its file is called after the bird, not the look
        C.CREATURES[module(look).THEME["chicken"]] = C.CREATURES.pop(look)
    sys.argv = [sys.argv[0]] + list(C.CREATURES) + (["--draft"] if DRAFT else [])
    C.main()


def face(look):
    import bpy
    import math
    import race_chickens as C
    from race_chickens import bc
    bird = module(look).Bird()
    bird.setup()
    _, ob, arm, _, anim, tex = bc.build_all(bird)
    height, up, side = module(look).FACE
    bc.setup_render((360, 360), 16)
    bc.hide_sources(ob, arm)
    a2, _ = bc.variant_copy(ob, arm, next(iter(tex.values())))
    bc.apply_basis(a2, anim.pose("Idle", 0))
    aim = (side, 0.45, 1.605 + up)
    yaw, pitch, far = math.radians(35), math.radians(6), 12.0
    bc.camera((aim[0] + far * math.sin(yaw) * math.cos(pitch), aim[1] + far * math.cos(yaw) * math.cos(pitch), aim[2] + far * math.sin(pitch)), aim, lens=36 * far / height)
    os.makedirs("/tmp/racedraft", exist_ok=True)
    bc.render("/tmp/racedraft/face_%s.png" % look.lower())


def luau():
    import bpy  # noqa: F401  (brings mathutils, which the looks need)
    rgb = lambda c: "rgb(%d, %d, %d)" % tuple(c)
    for look in ORDER:
        t = module(look).THEME
        print("\t{\n\t\tkey = \"%s\"," % look)
        print('\t\trooster = "%s",\n\t\tchicken = "RaceChicken_%s",\n\t\tsize = %g,\n\t\tboost = "%s",' % (t["rooster"], t["chicken"], t["size"], t["boost"]))
        print("\t\thits = { %s }," % ", ".join('%s = "%s"' % (k, t["hits"][k]) for k in ("bale", "hurdle", "mud", "roller")))
        print('\t\tsign = "%s",\n\t\tsignColor = %s,' % (t["sign"], rgb(t["signColor"])))
        print("\t\ttrack = { material = M.%s, colors = { %s } }," % (t["track"][0], ", ".join(map(rgb, t["track"][1]))))
        print("\t\tinfield = { material = M.%s, color = %s }," % (t["infield"][0], rgb(t["infield"][1])))
        print("\t\tglow = %s,\n\t\ttint = %s,\n\t}," % (rgb(t["glow"]), rgb(t["tint"])))
    for look in ORDER:
        print("\tRaceChicken_%s = shot(%g, %g, %g)," % (module(look).THEME["chicken"], *module(look).FACE))


if __name__ == "__main__":
    what, names = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith("--")]
    if what in ("skin", "chicken"):
        {"skin": skin, "chicken": chicken}[what](names or list(ORDER))
    elif what == "luau":
        luau()
    else:
        for name in names:
            {"course": course, "bridge": bridge, "face": face}[what](name)
