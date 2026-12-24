import json, numpy as np
import measure as M
M.PARAMS.update({"Buffalo": (0.5, 1.3), "Llama": (0.5, 1.3), "Turkey": (0.5, 1.9), "Ostrich": (0.5, 2.0), "Emu": (0.5, 2.3)})
FROG_R = 0.112 * 1.06  # dome sphere radius from frog.py (Part "eye" sd_sphere 0.112, SCALE 1.06)
out = {}; rows = []
for sp in M.SEEDS:
    g, m, img, P, pix, res = M.measure(sp, verbose=False)
    hips = g.world[g.node("Hips")][:3, 3]; head = g.world[g.node("Head")]
    f = head[:3, 3] - hips; f[1] = 0; f /= np.linalg.norm(f)
    right = np.cross(f, [0, 1, 0])
    cp, cn = res["pos"]["ctr"], res["neg"]["ctr"]
    sym = np.array([(abs(cp[0]) + abs(cn[0])) / 2, (cp[1] + cn[1]) / 2, (cp[2] + cn[2]) / 2])
    R = np.array([sym, sym * [-1, 1, 1]])
    # which is the animal's left: the one on the -right side
    left = R[np.argmin(R @ right)]; rightp = R[np.argmax(R @ right)]
    rad = FROG_R if sp == "Frog" else (res["pos"]["semi"][0] + res["neg"]["semi"][0]) / 2
    inv = np.linalg.inv(head)
    loc = lambda p: (inv @ np.append(p, 1))[:3]
    L, Rr = loc(left), loc(rightp)
    out[sp] = {"left": [round(float(v), 3) for v in L], "right": [round(float(v), 3) for v in Rr], "radius": round(float(rad), 3)}
    dv = min(np.linalg.norm(m["P"] - left, axis=1).min(), np.linalg.norm(m["P"] - rightp, axis=1).min())
    dt = np.linalg.norm(P - left, axis=1).min()
    # signed: inside if (p - nearest vertex) . normal < 0
    k = np.argmin(np.linalg.norm(m["P"] - left, axis=1)); sgn = np.dot(left - m["P"][k], m["N"][k])
    jaw = g.world[g.node("Jaw")][:3, 3][1] if "Jaw" in g.names else None
    asym = np.abs(np.abs(cp) - np.abs(cn)).max()
    hw_ok = True
    rows.append((sp, M.SEEDS[sp][0], L, Rr, rad, dv, dt, sgn, left[1], jaw, asym, f, right, left))
json.dump(out, open("/tmp/eyes.json", "w"), indent=1)
print(f"{'Species':8s} {'var':8s} {'left (Head local)':>26s} {'right (Head local)':>26s}  rad  | nearVtx nearTex  n.dot  eyeY  jawY  L/R-asym  forward  leftWorld")
for sp, var, L, Rr, rad, dv, dt, sgn, ey, jy, asym, f, right, lw in rows:
    print(f"{sp:8s} {var:8s} {str(np.round(L,3)):>26s} {str(np.round(Rr,3)):>26s} {rad:.3f} | {dv:.3f}  {dt:.4f} {sgn:+.3f} {ey:.3f} {jy if jy is None else round(jy,3)} {asym:.4f} {np.round(f,2)} {np.round(lw,3)}")
