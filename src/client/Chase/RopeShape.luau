--!strict
-- Keeps the lasso's rope out of the animal: over its back rather than through
-- its body, round its head rather than through it, and without sharp corners
-- where it was pushed. Pure geometry, so tests/rope_bends runs it outside
-- Roblox.
--
--   RopeShape.constrain(points, opts)   points[1] is the fist, points[#points] the noose
--
-- The body is an ellipsoid (opts.body, opts.radii). A point inside it is lifted
-- onto its top, except
--   * the last opts.free points by the noose, and the next opts.fade points
--     only partly (the loop sits at the base of the neck, inside that shape:
--     lifting the rope right next to it bent it double, Studio thread 26 Dec);
--   * points ahead of opts.front, the loop's place along the body: nothing in
--     front of the shoulders is "the back".
-- The head is a ball the rope stays out of. After each push the rope is
-- smoothed, opts.smooth times, and pushed again.
local RopeShape = {}

export type Opts = {
	body: CFrame,
	radii: Vector3,
	clear: number, -- how far over the back the rope lies
	free: number,
	fade: number,
	front: number?, -- body-space Z of the loop (forward is -Z)
	head: Vector3?,
	headR: number,
	smooth: number,
}

local function clamp01(x: number): number
	return if x < 0 then 0 elseif x > 1 then 1 else x
end

local function overBody(x: Vector3, o: Opts, w: number): Vector3
	local l = o.body:PointToObjectSpace(x)
	local front = o.front
	if front and l.Z < front then
		return x
	end
	local r = o.radii
	local nx, nz = l.X / r.X, l.Z / r.Z
	local flat = nx * nx + nz * nz
	if flat >= 1 then
		return x
	end
	local top = r.Y * math.sqrt(1 - flat) + o.clear
	if l.Y >= top or l.Y < -r.Y then
		return x
	end
	local lifted: Vector3 = o.body * Vector3.new(l.X, l.Y + (top - l.Y) * w, l.Z)
	return lifted
end

local function offHead(x: Vector3, o: Opts): Vector3
	local hc = o.head
	if not hc then
		return x
	end
	local d = x - hc
	local m = d.Magnitude
	if m >= o.headR or m < 1e-4 then
		return x
	end
	return hc + d * (o.headR / m)
end

local function push(points: { Vector3 }, o: Opts)
	local n = #points
	for i = 2, n - 1 do
		local fromNoose = n - i
		local w = clamp01((fromNoose - o.free) / math.max(o.fade, 1))
		local x = points[i]
		if w > 0 then
			x = overBody(x, o, w)
		end
		points[i] = offHead(x, o)
	end
end

local scratch: { Vector3 } = {}

function RopeShape.constrain(points: { Vector3 }, o: Opts)
	local n = #points
	if n < 3 then
		return
	end
	push(points, o)
	for _ = 1, o.smooth do
		for i = 1, n do
			scratch[i] = points[i]
		end
		for i = 2, n - 1 do
			points[i] = scratch[i]:Lerp((scratch[i - 1] + scratch[i + 1]) * 0.5, 0.5)
		end
		push(points, o)
	end
end

-- The sharpest bend along the rope, in degrees (for tests).
function RopeShape.sharpest(points: { Vector3 }): number
	local worst = 0
	for i = 2, #points - 1 do
		local a = points[i] - points[i - 1]
		local b = points[i + 1] - points[i]
		if a.Magnitude > 1e-5 and b.Magnitude > 1e-5 then
			local c = math.clamp(a.Unit:Dot(b.Unit), -1, 1)
			worst = math.max(worst, math.deg(math.acos(c)))
		end
	end
	return worst
end

return RopeShape
