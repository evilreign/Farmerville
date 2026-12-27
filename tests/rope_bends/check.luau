-- Rope bend check: runs the game's RopeShape on every scenario from gen.py and
-- counts the ropes with a bend sharper than LIMIT degrees anywhere. With the
-- player in front (straight or the 50 degree tug turn) every rope must pass.
-- With the animal facing away the rope wraps over its shoulder, which is a real
-- corner, so those only fail past WRAP_LIMIT (a rope folding back on itself).
--   lune run tests/rope_bends/check.luau <scenarios.json> [old]
-- "old" shapes the rope the way it was before RopeShape (for comparison).
-- A third argument loads RopeShape from another file (an older copy).
--
-- Then the jump check: with the player in front, the hand sweeps 3 studs
-- across and 1.5 up through the head's line over a second (60 frames) while
-- the head nods, and no rope point may move more than JUMP_LIMIT studs in a
-- frame beyond what the hand did (the rope used to flip sides of the head).
-- Before this fix the jump check failed on the donkey (4.75 studs in a frame).
local fs = require("@lune/fs")
local serde = require("@lune/serde")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame

local LIMIT = 35
local WRAP_LIMIT = 95
local JUMP_LIMIT = 0.5
local FRAMES = 60
local N = 20 -- Lasso TUNING.ROPE_POINTS
local TIGHT_SAG = 0.012
local BODY_CLEAR, BODY_FREE, BODY_FADE, ROPE_SMOOTH = 0.6, 2, 8, 12 -- Lasso TUNING

local RopeShape = luau.load(fs.readFile(process.args[3] or "src/client/Chase/RopeShape.luau"), {
	environment = { Vector3 = Vector3, CFrame = CFrame, math = math },
	injectGlobals = true,
})()

local scenarios = serde.decode("json", fs.readFile(process.args[1]))

-- The rope's thickness, as Lasso.luau sets it: it stops at MAX_THICK however
-- big the animal (a huge hippo's rope was up to 1 stud thick, 27 Dec).
local lassoSource = fs.readFile("src/client/Chase/Lasso.luau")
local MAX_THICK = tonumber(string.match(lassoSource, "MAX_THICK = ([%d%.]+)")) :: number
assert(MAX_THICK and string.find(lassoSource, "0.06 + neckRadius * 0.1, 0.08, TUNING.MAX_THICK", 1, true), "Lasso.luau's rope thickness changed: update this check")
local function thickOf(noose: number): number
	return math.clamp(0.06 + noose * 0.1, 0.08, MAX_THICK)
end
do
	local worst = 0
	for _, s in scenarios do
		-- every animal's noose at Gigantic's top size too (about 7x)
		worst = math.max(worst, thickOf(s.noose), thickOf(s.noose / (s.size or 1) * 7))
	end
	print(string.format("thickest rope: %.2f studs (limit %.2f)", worst, MAX_THICK))
	if worst > 0.2 + 1e-6 then
		print("FAIL: the rope gets thicker than 0.2 studs on big animals")
		process.exit(1)
	end
end
local old = process.args[2] == "old"
local function v(t)
	return Vector3.new(t[1], t[2], t[3])
end

local fails, total, wraps = 0, 0, 0
local byAnimal = {}
local worstOf = {}
local function shapeRope(s, hand: Vector3, nod: number, side)
	local c, ax = v(s.centre), v(s.axis).Unit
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
	local thick = thickOf(s.noose)
	local body = CFrame.new(v(s.body))
	local head = if s.head and not old then v(s.head) + Vector3.new(0, nod, 0) else nil
	local opts = {
		body = body,
		radii = v(s.radii),
		clear = thick * BODY_CLEAR,
		free = if old then 2 else BODY_FREE,
		fade = if old then 1 else BODY_FADE,
		front = if old then nil else body:PointToObjectSpace(c).Z,
		head = head,
		headR = s.headR + thick,
		smooth = if old then 0 else ROPE_SMOOTH,
		side = side,
	}
	RopeShape.constrain(pts, opts)
	return pts, opts.side
end

for _, s in scenarios do
	total += 1
	local pts = shapeRope(s, v(s.hand), 0, nil)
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
-- Frame to frame.
local jumps, swept, jumpWorst = 0, 0, {}
for _, s in scenarios do
	if s.side == "front" and s.head then
		swept += 1
		local base = v(s.hand)
		local d = (v(s.centre) - base)
		d = Vector3.new(d.X, 0, d.Z).Unit
		local across = Vector3.new(0, 1, 0):Cross(d)
		local prev, side, prevHand = nil, nil, nil
		local worst = 0
		for f = 0, FRAMES do
			local u = f / FRAMES
			local hand = base + across * (3 * u - 1.5) + Vector3.new(0, 1.5 * u - 0.75, 0)
			local nod = 0.3 * s.headR * math.sin(u * math.pi * 2)
			local pts
			pts, side = shapeRope(s, hand, nod, side)
			if prev then
				local handMove = (hand - prevHand).Magnitude
				for i = 2, N - 1 do
					worst = math.max(worst, (pts[i] - prev[i]).Magnitude - handMove)
				end
			end
			prev, prevHand = pts, hand
		end
		if worst > JUMP_LIMIT then
			jumps += 1
			if not jumpWorst[s.animal] or worst > jumpWorst[s.animal].w then
				jumpWorst[s.animal] = { w = worst, s = s }
			end
		end
	end
end
for k, w in jumpWorst do
	print(string.format("%-14s jumps %.2f studs in a frame (%s size %.2f, %d studs, front %d)", k, w.w, w.s.pose, w.s.size, w.s.dist, w.s.angle))
end
print(string.format("%d of %d swept ropes jump more than %.1f studs in a frame", jumps, swept, JUMP_LIMIT))
fails += jumps
print(string.format("(%d more wrap over the shoulder of an animal facing away, under %d degrees)", wraps, WRAP_LIMIT))
process.exit(if fails > 0 then 1 else 0)
