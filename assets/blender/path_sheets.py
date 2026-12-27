"""The pictures of the paths, seen from straight above: every one repeats without a seam, so all paths of a kind show one picture
wherever they meet (src/shared/PathShape.luau).

    python assets/blender/path_sheets.py [id ...] [seam]

Writes assets/textures/Path_<id>.png, painted from the same models as paths.py. +x is right and +y (the back of a path) is up.
Path_seam.png is the soft strip of loose earth or sand over the line where two kinds meet: nearly white, the game gives it the
colour of the looser of the two. It repeats along x and fades out to both sides.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

import paths as P

D = P.D
P.OPEN = True
OUT = os.path.join(D.SA.ROOT, "textures")
PER_STUD = 128
CELLS = {n: 8.0 if n in ("path_cogs", "path_dragon") else P.CELL for n in P.SIZES if n not in ("crate_path", "land_gravel_yard")}
STILL = {"path_brook": ("Body",)}                                  # the koi and the lily pads aren't in the picture


def sheet(name):
    D.SA.clear_scene()
    parts = P.PACK.model(name)
    cell, half = CELLS[name], 4.0
    todo = [(o, [Matrix.Identity(4)]) for part, o in parts.items() if part in STILL.get(name, parts) and part != "WaterSkim"]
    gone = [o for o in parts.values() if o not in [t[0] for t in todo]]
    todo += [(o, copies) for part, o, copies in P.PACK.copied]
    for o, copies in todo:
        for M in copies:
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    c = o.copy()
                    c.matrix_world = Matrix.Translation((i * 2 * half, j * 2 * half, -1e-3 * (abs(i) + abs(j)))) @ M
                    bpy.context.scene.collection.objects.link(c)
        gone.append(o)
    for o in gone:
        o.hide_render = True
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 24, False
    sc.render.resolution_x = sc.render.resolution_y = round(cell * PER_STUD)
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform, sc.view_settings.look = "Standard", "None"
    sc.render.dither_intensity = 0
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", cell
    cam.location = (0, 0, 10)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.filepath = os.path.join(OUT, "Path_%s.png" % name)
    sc.render.image_settings.color_mode = "RGB"
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath)
    px = np.array(im.pixels[:], dtype=np.float32)
    if CELLS[name] == 8.0:  # upside down too: the game can't turn a picture (PathPictures.luau)
        turn = bpy.data.images.new("turned", *im.size, alpha=False)
        turn.pixels.foreach_set(px.reshape(-1, 4)[::-1].ravel())
        turn.filepath_raw, turn.file_format = os.path.join(OUT, "Path_%s_turned.png" % name), "PNG"
        turn.save()
    a = px.reshape(im.size[1], im.size[0], 4)[..., :3]
    print("%s seam %.4f, inside %.4f, mean %s" % (name, abs(a[0] - a[-1]).mean() + abs(a[:, 0] - a[:, -1]).mean(), abs(a[100] - a[101]).mean() + abs(a[:, 100] - a[:, 101]).mean(),
                                                  (a.mean((0, 1)) * 255).round()), flush=True)


def seam(w=512, h=256):
    rng = np.random.default_rng(4)
    fx, fy = np.fft.fftfreq(w)[None], np.fft.fftfreq(h)[:, None]
    def noise(size):
        a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((h, w))) * np.exp(-2 * (np.pi * size) ** 2 * (fx * fx + fy * fy))).real
        return (a - a.mean()) / a.std()
    v = np.abs(np.linspace(-1, 1, h))[:, None]                     # 0 on the seam, 1 at the sides of the strip
    ends = 0.52 + 0.09 * noise(30) + 0.035 * noise(10)
    a = np.clip((ends - v) / 0.75 + 0.5, 0, 1)
    a = a * a * (3 - 2 * a) * np.clip((1 - v) / 0.15, 0, 1)
    tone = np.clip(235 + 7 * noise(18) + 7 * noise(5) + 4 * noise(1.5), 0, 255) / 255
    im = bpy.data.images.new("Path_seam", w, h, alpha=True)
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(np.dstack([tone, tone, tone, a]).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(OUT, "Path_seam.png"), "PNG"
    im.save()


if __name__ == "__main__":
    want = sys.argv[1:] or [*CELLS, "seam"]
    for n in want:
        if n == "seam":
            seam()
        else:
            sheet(n)
