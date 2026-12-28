"""What the Gem Tunnels animals of World 2 (procoptodon, irish_elk, megatherium, andrewsarchus) add to zone8_common.py.

Only a better quick look: --draft writes /tmp/z6/<Species>/ and takes, besides the options in zone6_common.py,

    --views side,q,front,back,top     the views of the whole animal ("" for none)
    --head 0                          without the close-ups of the head
    --face 0                          without the sheet of the mouth and the eyes
    --fine                            the final mesh instead of the coarse one

face_<Variant>.png: at rest, the jaw as far open as any clip takes it (3 views), Squint held, the eyes shut.
"""

from __future__ import annotations

import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
	sys.path.insert(0, HERE)
import zone6_common as Z  # noqa: E402
from zone8_common import SIDES, TAU, Zone8Animal  # noqa: E402


class GemAnimal(Zone8Animal):
	def widest(self):
		"""(degrees, clip, frame) of the widest open jaw in any clip."""
		best = (0.0, "Idle", 0)
		for clip in self.CLIPS:
			if clip != "Squint" and "Jaw" in self.B:
				for f in range(self.CLIPS[clip] + 1):
					M = self.pose(clip, f).get("Jaw")
					if M is not None:
						best = max(best, (M.to_quaternion().angle * 57.2958, clip, f))
		return best

	def draft(self, args):
		opt = lambda k, d: args[args.index(k) + 1] if k in args else d
		pick = lambda k, d: [v for v in opt(k, d).split(",") if v]
		out = f"/tmp/z6/{self.SPECIES}"
		os.makedirs(out, exist_ok=True)
		variants = pick("--variant", self.VARIANTS[0])
		self.build(variants, out)
		print("\n".join(self.luau()))
		Z.setup_render((420, 315), 8)

		def poser(clip, f):
			if clip == "Shut":
				b, L = {}, self.LID
				k = (L["open"] - L["low"]) / (L["close"] + L["low_close"])
				self.lid_basis(b, k, k)
			else:
				b = self.pose(clip, f)
			if clip == "Wide":
				b = self.pose(*wide[1:])
			for pb in self.arm.pose.bones:
				pb.matrix_basis = b.get(pb.name, Matrix.Identity(4))
		wide = self.widest()
		print(f"widest jaw: {wide[0]:.0f} degrees in {wide[1]}, frame {wide[2]}")
		jaw = self.pose(*wide[1:]).get("Jaw", Matrix.Identity(4))

		def mouth(clip, f):
			poser("Idle", 0)
			if clip == "Jaw":
				self.arm.pose.bones["Jaw"].matrix_basis = jaw
			else:
				poser(clip, f)
		for v in variants:
			self.mat.node_tree.nodes["Tex"].image = bpy.data.images.load(self.tex[v], check_existing=True)
			views = pick("--views", "side,q,front,back")
			if views:
				self.sheet([(w, "Idle", 0) for w in views], 560, 420, 2 if len(views) > 1 else 1, f"{out}/turn_{v}.png", poser)
			if opt("--head", "1") != "0":
				self.sheet([(w, "Idle", 0) for w in ("head_side", "head_q", "head_front")], 560, 500, 3, f"{out}/head_{v}.png", poser)
			if opt("--face", "1") != "0":
				self.sheet([("head_side", "Jaw", 0), ("head_q", "Jaw", 0), ("head_front", "Jaw", 0), (None, "Idle", 0), (None, "Squint", 48), (None, "Shut", 0)],
					480, 400, 3, f"{out}/face_{v}.png", mouth)
		n = int(opt("--frames", "8"))
		for c in pick("--clips", ""):
			lows = []
			for f in range(self.CLIPS[c] + 1):
				poser(c, f)
				bpy.context.view_layer.update()
				lows.append(Z.eval_verts(self.ob)[:, 2].min())
			print(f"{c}: lowest point {min(lows):+.2f} to {max(lows):+.2f}")
			self.sheet([(opt("--from", "side"), c, round(self.CLIPS[c] * k / n)) for k in range(n)], 400, 300, 4, f"{out}/clip_{c}.png", poser)
		print("drafts in", out)


def main(cls):
	args = sys.argv[1:]
	if "--draft" in args:
		cls(1.0 if "--fine" in args else 1.5).draft(args)
		return
	Z.main(cls)


__all__ = ["SIDES", "TAU", "GemAnimal", "main"]
