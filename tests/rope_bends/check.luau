-- Rope bend check: runs the game's RopeShape on every scenario from gen.py and
-- counts the ropes with a bend sharper than LIMIT degrees anywhere. With the
-- player in front (straight or the 50 degree tug turn) every rope must pass.
-- With the animal facing away the rope wraps over its shoulder, which is a real
-- corner, so those only fail past WRAP_LIMIT (a rope folding back on itself).
--   lune run tests/rope_bends/check.luau <scenarios.json> [old]
-- "old" shapes the rope the way it was before RopeShape (for comparison).
local fs = require("@lune/fs")
local serde = require("@lune/serde")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame

local LIMIT = 35
local WRAP_LIMIT = 95
local N = 20 -- Lasso TUNING.ROPE_POINTS
local TIGHT_SAG = 0.012
local BODY_CLEAR, BODY_FREE, BODY_FADE, ROPE_SMOOTH = 0.6, 2, 8, 12 -- Lasso TUNING

local RopeShape = luau.load(fs.readFile("src/client/Chase/RopeShape.luau"), {
	environment = { Vector3 = Vector3, CFrame = CFrame, math = math },
	injectGlobals = true,
})()

local scenarios = serde.decode("json", fs.readFile(process.args[1]))
local old = process.args[2] == "old"
local function v(t)
	return Vector3.new(t[1], t[2], t[3])
end

local fails, total, wraps = 0, 0, 0
local byAnimal = {}
local worstOf = {}
for _, s in scenarios do
	total += 1
	local c, ax = v(s.centre), v(s.axis).Unit
	local hand = v(s.hand)
	-- the noose's point towards the hand (RopeMesh ringPath)
	local fwd = hand - c
	fwd -= ax * fwd:Dot(ax)
	fwd = if fwd.Magnitude > 1e-4 then fwd.Unit else Vector3.new(0, -1, 0)
	local up = Vector3.new(0, 1, 0) - ax * ax.Y
	up = if up.Magnitude > 1e-4 then up.Unit else Vector3.new(0, 0, -1)
	if s.across then
		up = ax:Cross(up).Unit
	end
	local lat = ax:Cross(up)
	local r, minor = s.noose, s.noose * s.wide
	local th = math.atan2(fwd:Dot(lat) / minor, fwd:Dot(up) / r)
	local tip = c + up * (math.cos(th) * r) + lat * (math.sin(th) * minor)
	local dist = (tip - hand).Magnitude
	local sag = dist * TIGHT_SAG
	local pts = {}
	for i = 1, N do
		local u = (i - 1) / (N - 1)
		pts[i] = hand:Lerp(tip, u) - Vector3.new(0, sag * 4 * u * (1 - u), 0)
	end
	local thick = math.clamp(0.06 + s.noose * 0.1, 0.08, 1.0)
	local body = CFrame.new(v(s.body))
	local opts = {
		body = body,
		radii = v(s.radii),
		clear = thick * BODY_CLEAR,
		free = if old then 2 else BODY_FREE,
		fade = if old then 1 else BODY_FADE,
		front = if old then nil else body:PointToObjectSpace(c).Z,
		head = if s.head and not old then v(s.head) else nil,
		headR = s.headR + thick,
		smooth = if old then 0 else ROPE_SMOOTH,
	}
	RopeShape.constrain(pts, opts)
	local worst = RopeShape.sharpest(pts)
	local key = s.animal
	byAnimal[key] = byAnimal[key] or 0
	if s.side == "behind" and worst > LIMIT and worst <= WRAP_LIMIT then
		wraps += 1
	elseif worst > LIMIT then
		fails += 1
		byAnimal[key] += 1
		if not worstOf[key] or worst > worstOf[key].w then
			worstOf[key] = { w = worst, s = s }
		end
	end
end
local names = {}
for k in byAnimal do
	table.insert(names, k)
end
table.sort(names)
for _, k in names do
	if byAnimal[k] > 0 then
		local w = worstOf[k]
		print(string.format("%-14s %3d bent  worst %5.1f deg (%s size %.2f, %d studs, %s %d)", k, byAnimal[k], w.w, w.s.pose, w.s.size, w.s.dist, w.s.side, w.s.angle))
	end
end
print(string.format("%d of %d ropes bend more than %d degrees somewhere", fails, total, LIMIT))
print(string.format("(%d more wrap over the shoulder of an animal facing away, under %d degrees)", wraps, WRAP_LIMIT))
process.exit(if fails > 0 then 1 else 0)
