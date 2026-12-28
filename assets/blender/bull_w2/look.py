"""Quick pictures and checks of one World 2 bull, straight from its Python, without baking (about half a minute).

    python assets/blender/bull_w2/look.py Drill /tmp/drill.png [--views front,side,game,head,back,top] [--fine] [--size 640x500] [--only-check]

game is the ride camera with a stand-in rider. --fine adds the shading that the finished texture has. The checks are what the
game needs (docs/TRAINING.md): triangles, room for the rider, room on the mat, and a rider that the camera can see.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
import bull_w2 as W2  # noqa: E402

BL = W2.BL
VIEWS = {"front": ((-10.5, -15.5, 9.4), (0, -0.2, 3.5), 36), "side": ((-19, -1, 6.5), (0, -0.2, 4), 38), "back": ((-11, 15, 10), (0, 0, 3.8), 36),
         "game": ((-6.0, -13.5, 7.4), (0, -0.3, 4.7), 27), "head": ((-4.2, -10.8, 5.9), (0, -3.4, 4.6), 44), "top": ((0, -7, 24), (0, 0, 0), 36),
         "face": ((0, -13, 5.4), (0, -3, 4.6), 44)}
# x, y, z ranges the rider and the arm with the hat move in, seated; and the points of the rider that the camera should see.
RIDER = [((-0.95, 0.95), (-0.25, 0.95), (4.9, 7.0)), ((-0.7, 0.7), (-0.35, 1.0), (7.0, 8.9)), ((-2.3, -0.95), (-0.9, 0.9), (6.0, 9.0))]
SEEN = [(0, 0.0, 8.0), (0, -0.05, 6.8), (0.55, 0, 6.8), (-0.55, 0, 6.8), (0, 0, 5.9)]
MOST = {"all": 27000, "part": 12000}


def lit(m):
    """A paint is made to be baked, so it only shines. Give it back its light and shadow."""
    nt = m.node_tree
    for e in [n for n in nt.nodes if n.type == "EMISSION"]:
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        b.inputs["Roughness"].default_value = 0.85
        if e.inputs["Color"].links:
            nt.links.new(e.inputs["Color"].links[0].from_socket, b.inputs["Base Color"])
        for link in list(e.outputs[0].links):
            nt.links.new(b.outputs[0], link.to_socket)


def glowing(name):
    return name.startswith(("Glow", "Eye"))


def neon(o, colour):
    m = bpy.data.materials.new("neon_" + o.name)
    b = m.node_tree.nodes["Principled BSDF"]
    c = tuple((v / 255) ** 2.2 for v in colour) + (1,)
    b.inputs["Base Color"].default_value = c
    b.inputs["Emission Color"].default_value = c
    b.inputs["Emission Strength"].default_value = 1.5
    o.data.materials.clear()
    o.data.materials.append(m)


def check(look, parts):
    bad = []
    tris = {p: sum(len(f.vertices) - 2 for f in o.data.polygons) for p, o in parts.items()}
    print("%s: %d triangles  %s" % (look, sum(tris.values()), tris))
    if sum(tris.values()) > MOST["all"] or max(tris.values()) > MOST["part"]:
        bad.append("too many triangles (most: %s)" % MOST)
    for p, o in parts.items():
        vs = [v.co for v in o.data.vertices]
        reach, top = max(math.hypot(v.x, v.y) for v in vs), max(v.z for v in vs)
        fixed = p in ("Pad", "GlowPad", "Glow2Pad", "Ring")
        if reach > (8.05 if fixed else 6.4):
            bad.append("%s reaches %.2f from the middle (most: %s)" % (p, reach, 8.05 if fixed else 6.4))
        if top > (6.2 if fixed else 11):
            bad.append("%s is %.2f high (most: %s)" % (p, top, 6.2 if fixed else 11))
        if fixed:                                                     # nothing in front of the camera, and a way on
            for v in vs:
                a = abs(math.degrees(math.atan2(v.x, -v.y)))
                if a < 50 and v.z > 1.4:
                    bad.append("%s stands %.1f high in front of the camera, at %s" % (p, v.z, tuple(round(c, 1) for c in v)))
                    break
                if 4.4 < v.x < 5.8 and -7.9 < v.y < -5.6 and v.z > 0.9:
                    bad.append("%s is in the way of the control box, at %s" % (p, tuple(round(c, 1) for c in v)))
                    break
                if math.hypot(v.x + 4.1, v.y + 1.2) < 1.5 and v.z > 1:
                    bad.append("%s is where a thrown rider lands" % p)
                    break
    base = {}                                                         # what the plain bull has at the rider's seat is fine
    for p, o in parts.items():
        n = sum(1 for v in o.data.vertices for (x0, x1), (y0, y1), (z0, z1) in RIDER if x0 < v.co.x < x1 and y0 < v.co.y < y1 and z0 < v.co.z < z1)
        if n > {"Body": 40}.get(p, 0) and p not in ("Orbit", "GlowOrbit", "Glow2Orbit"):
            bad.append("%s is inside the rider (%d points)" % (p, n))
    trees = [(p, BVHTree.FromPolygons([v.co for v in o.data.vertices], [f.vertices for f in o.data.polygons])) for p, o in parts.items()]
    hidden, by = 0, {}
    for yaw in (-19, -10, 0, 10, 19):
        cam = Matrix.Rotation(math.radians(yaw), 4, "Z") @ Vector((-6.0, -13.5, 7.4))
        for at in SEEN:
            d = Vector(at) - cam
            hit = [p for p, t in trees if t.ray_cast(cam, d.normalized(), d.length - 0.35)[0]]
            hidden += bool(hit)
            for p in hit:
                by[p] = by.get(p, 0) + 1
    print("  the ride camera can't see %d of 25 points on the rider %s" % (hidden, by or ""))
    if hidden > 5:
        bad.append("hides the rider from the ride camera (%d of 25 points, by %s)" % (hidden, by))
    for b in bad:
        print("  PROBLEM: " + b)
    return bad


def rider():
    out = []
    boxes = [((0, 0.35, 5.9), (1.5, 0.85, 1.7), (0.16, 0.38, 0.62)), ((0, 0.3, 7.9), (1.1, 1.05, 1.1), (0.86, 0.6, 0.42)), ((-1.35, 0.1, 7.3), (0.55, 0.6, 1.9), (0.16, 0.38, 0.62)),
             ((0.75, -0.35, 5.7), (0.5, 0.6, 1.5), (0.16, 0.38, 0.62)), ((1.15, -0.1, 4.2), (0.55, 0.8, 1.9), (0.12, 0.17, 0.3)), ((-1.15, -0.1, 4.2), (0.55, 0.8, 1.9), (0.12, 0.17, 0.3)),
             ((0, 0.3, 8.6), (1.9, 1.9, 0.12), (0.5, 0.3, 0.15)), ((0, 0.3, 8.9), (1.0, 1.0, 0.6), (0.5, 0.3, 0.15))]
    for at, size, c in boxes:
        bpy.ops.mesh.primitive_cube_add(size=1, location=at)
        o = bpy.context.object
        o.scale = size
        m = bpy.data.materials.new("rider")
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
        o.data.materials.append(m)
        out.append(o)
    return out


def arg(flag, default):
    return sys.argv[sys.argv.index(flag) + 1] if flag in sys.argv else default


def main():
    look, out = sys.argv[1], sys.argv[2]
    BL.B.FAST = "--fine" not in sys.argv
    looks = W2.load(look)
    mod = sys.modules["bull_w2." + W2.FILES[W2.ORDER.index(look) // 3]]
    BL.T.clear_scene()
    parts, _ = BL.build_model(None, "W1_Bull_" + look)
    bad = check(look, parts)
    if "--only-check" in sys.argv:
        sys.exit(1 if bad else 0)
    w, h = map(int, arg("--size", "640x500").split("x"))
    BL.SA.setup_preview_scene((w, h), 6)
    cy = bpy.context.scene.cycles
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.caustics_reflective, cy.caustics_refractive = 2, 1, 1, False, False
    bpy.context.scene.render.use_persistent_data = True
    glow, glow2 = getattr(mod, "SHINE", {}).get(look, ((255, 200, 90), (255, 90, 200)))
    done = set()
    for p, o in parts.items():
        if glowing(p):
            neon(o, (255, 34, 24) if p.startswith("Eye") else glow2 if p.startswith("Glow2") else glow)
        for m in o.data.materials:
            if m.name.startswith("paint_") and m.name not in done:
                done.add(m.name)
                lit(m)
    people = rider()
    from PIL import Image
    shots = arg("--views", "front,game,side,head").split(",")
    cols = 2 if len(shots) > 1 else 1
    sheet = Image.new("RGB", (w * cols, h * -(-len(shots) // cols)))
    for i, v in enumerate(shots):
        for o in people:
            o.hide_render = v != "game"
        f = "/tmp/look_%d.png" % os.getpid()
        BL.SA.render(f, *VIEWS[v])
        sheet.paste(Image.open(f).convert("RGB"), ((i % cols) * w, (i // cols) * h))
        os.remove(f)
    sheet.save(out)
    print("wrote " + out)


if __name__ == "__main__":
    main()
