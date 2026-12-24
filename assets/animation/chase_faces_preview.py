import sys, math, re, numpy as np
sys.path.insert(0, '/home/user/Farmerville/assets/animation')
import chase_faces as CF
import bpy
from mathutils import Vector
import os
W, H = [int(x) for x in os.environ.get('RES','640x360').split('x')]
ASPECT = W / H
CLEAR = 4.5
src = open('/tmp/Animals83.luau').read()
def eyes_of(sp):
    m = re.search(r'\n\t' + sp + r' = \{.*?eyes = \{ left = Vector3.new\(([^)]*)\), right = Vector3.new\(([^)]*)\)', src, re.S)
    v = lambda s: np.array([float(x) for x in s.split(',')])
    return v(m.group(1)), v(m.group(2))
def bl(p):  # glTF -> Blender
    return Vector((p[0], -p[2], p[1]))
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'; sc.cycles.samples = 12; sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 2
    sc.render.resolution_x, sc.render.resolution_y = W, H
    w = bpy.data.worlds.new('w'); w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.9, 0.75, 0.55, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 1.6
    sc.world = w
    return sc
def camera(sc, pos, look, fov):
    cam = bpy.data.cameras.new('c'); cam.sensor_fit = 'VERTICAL'; cam.angle_y = math.radians(fov); cam.clip_start = 0.05
    o = bpy.data.objects.new('c', cam); sc.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (look - pos).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o
def render(sc, path):
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
def rot_y(v, ang):  # rotate glTF vector about up (y)
    c, s = math.cos(ang), math.sin(ang)
    return np.array([v[0]*c + v[2]*s, v[1], -v[0]*s + v[2]*c])
def face_dist(size, ang, fov=40, strip=0.55, margin=1.05):
    t = math.tan(math.radians(fov)/2)
    across = size[0]*math.cos(ang) + size[2]*math.sin(ang)
    depth = size[2]*math.cos(ang) + size[0]*math.sin(ang)
    return max(1.0, max(size[1]*margin/(strip*2*t), across*margin/(2*t*ASPECT)) + depth*0.25)
def eye_dist(gap):
    return max(1.2, gap / (0.34*2*math.tan(math.radians(11))*ASPECT))
def lift_old(pos):  # what resolveCollision did: raise, no re-aim
    p = pos.copy(); p[1] = max(p[1], CLEAR); return p
def lift_new(pos, centre, d, dirv):
    if pos[1] >= CLEAR + 0.1: return pos
    up = CLEAR + 0.1 - centre[1]; dist = max(d, up*1.05); ac = math.sqrt(max(dist*dist - up*up, 0))
    fl = np.array([dirv[0], 0, dirv[2]]); fl /= np.linalg.norm(fl)
    return np.array([centre[0], CLEAR + 0.1, centre[2]]) + fl*ac
FWD = np.array([0, 0, -1.0])
import io, os
from PIL import Image as PImage
def build(path, scale):
    g = CF.GLB(path)
    mi = [i for i, nd in enumerate(g.j['nodes']) if 'mesh' in nd][0]
    pr = g.j['meshes'][g.j['nodes'][mi]['mesh']]['primitives'][0]
    at = pr['attributes']; w = g.world[mi]
    P = g.acc(at['POSITION']).astype(float) @ w[:3, :3].T + w[:3, 3]
    P = P * scale
    UV = g.acc(at['TEXCOORD_0']).astype(float)
    I = g.acc(pr['indices']).reshape(-1, 3).astype(int)
    me = bpy.data.meshes.new('m')
    me.from_pydata([tuple(bl(p)) for p in P], [], [tuple(t) for t in I])
    uvl = me.uv_layers.new()
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index; uvl.data[li].uv = (UV[vi][0], 1 - UV[vi][1])
    o = bpy.data.objects.new('a', me); bpy.context.scene.collection.objects.link(o)
    im = g.j['images'][0]; bv = g.j['bufferViews'][im['bufferView']]; off = bv.get('byteOffset', 0)
    tmp = '/tmp/faceshots/tex.png'; open(tmp, 'wb').write(g.bin[off:off + bv['byteLength']])
    m = bpy.data.materials.new('t'); m.use_nodes = True
    tex = m.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(tmp)
    m.node_tree.links.new(tex.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs[0])
    me.materials.append(m)
def animal(variant, scale, tag):
    sp = variant.split('_')[0]
    path = f'/home/user/Farmerville/assets/Animals/{variant}.glb'
    g = CF.GLB(path); Hm = g.world[g.node('Head')]
    l, r = eyes_of(sp)
    eye = (Hm @ np.append((l + r)/2, 1))[:3] * scale
    gap = np.linalg.norm(r - l) * scale
    local, size, centre = CF.measure(path)
    centre = (Hm @ np.append(local, 1))[:3] * scale; size = size * scale
    for mode in ('old', 'new'):
        sc = reset()
        build(path, scale)
        if mode == 'old':
            d = eye_dist(gap) * 0.9; pos = eye + FWD*d; p2 = lift_old(pos); camera(sc, bl(p2), bl(eye + (p2 - pos)), 22)
        else:
            dv = rot_y(FWD, math.radians(35)); d = face_dist(size, math.radians(35)) * 0.92; pos = lift_new(centre + dv*d, centre, d, dv)
            far = np.linalg.norm(pos - centre); fov = 40
            if far > d*1.05: fov = min(40, max(10, math.degrees(2*math.atan(max(size)*1.05*1.15/(2*0.55*far)))))
            camera(sc, bl(pos), bl(centre), fov)
        render(sc, f'/tmp/faceshots/{tag}_{mode}_{W}.png')
def player():
    # Stand-in R15 character: 1.2-stud head on a torso, classic face.
    for mode in ('old', 'new'):
        sc = reset()
        def box(name, loc, dims, col):
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.scale = dims
            m = bpy.data.materials.new(name); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs[0].default_value = col; o.data.materials.append(m)
        hc = Vector((0, 0, 4.6))
        box('head', hc, (1.2, 1.2, 1.2), (0.96, 0.8, 0.45, 1))
        box('torso', (0, 0, 3.0), (2, 1, 1.9), (0.2, 0.35, 0.7, 1))
        for x in (-0.2, 0.2):
            box('eye', (x, -0.605, 4.72), (0.12, 0.02, 0.22), (0.05, 0.05, 0.05, 1))
        box('mouth', (0, -0.605, 4.32), (0.4, 0.02, 0.06), (0.05, 0.05, 0.05, 1))
        box('hat', (0, 0, 5.35), (1.5, 1.5, 0.3), (0.35, 0.2, 0.1, 1))
        fwd = Vector((0, -1, 0))
        if mode == 'old':
            at = hc + Vector((0, 0, 0.12)) + fwd * 0.54; d = eye_dist(0.36) * 0.9
            camera(sc, at + fwd * d, at, 22)
        else:
            ang = math.radians(18); d = face_dist(np.array([1.2, 1.2, 1.2]), ang) * 0.92
            dirv = Vector((math.sin(ang), -math.cos(ang), 0))
            camera(sc, hc + dirv * d, hc, 40)
        render(sc, f'/tmp/faceshots/player_{mode}_{W}.png')
player()
for v, s, tag in [('Horse_Bay', 1, 'horse'), ('Cow_Holstein', 1, 'cow'), ('Chicken_White', 1, 'chicken'), ('Frog_Green', 1, 'frog'), ('Buffalo_Brown', 1, 'buffalo'), ('Horse_Bay', 8, 'horse_giant8x')]:
    animal(v, s, tag)
