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
-- The head is a ball the rope stays out of, always round the same side of it:
-- opts.side, kept from frame to frame by the caller. Pushing each point
-- straight out from the centre flipped the rope from one side to the other
-- when it ran through the middle (a 3.9 stud jump in one frame, Studio thread
-- 26 Dec). The side follows the rope only while the rope's line is clear of
-- the head, where changing it moves nothing; otherwise the rope wraps round.
-- After each push the rope is smoothed, opts.smooth times, and pushed again.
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
	side: Vector3?, -- in: last frame's side of the head; out: this frame's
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

local function offHead(x: Vector3, o: Opts, t: Vector3): Vector3
	local hc, side = o.head, o.side
	if not hc or not side then
		return x
	end
	local r = o.headR
	local d = x - hc
	if d.Magnitude >= r then
		return x
	end
	-- Out across the rope's line, leaning to its side (never through the
	-- middle), only as far as the edge: a point just inside barely moves.
	local across = d - t * d:Dot(t)
	local dir = across + side * (2 * r)
	dir = if dir.Magnitude > 1e-5 then dir.Unit else side
	local k = d:Dot(dir)
	local s = -k + math.sqrt(math.max(k * k - (d:Dot(d) - r * r), 0))
	return x + dir * s
end

-- Which side of the head the rope goes round this frame.
local function pickSide(points: { Vector3 }, o: Opts, t: Vector3)
	local hc = o.head
	if not hc then
		o.side = nil
		return
	end
	local a, b = points[1], points[#points]
	local ab = b - a
	local u = math.clamp((hc - a):Dot(ab) / math.max(ab:Dot(ab), 1e-6), 0, 1)
	local off = a + ab * u - hc -- from the head to the rope's line
	off -= t * off:Dot(t)
	local side = o.side
	if side then
		side -= t * side:Dot(t)
		if side.Magnitude < 1e-3 then
			side = nil
		end
	end
	if not side then
		-- First frame: the side the rope is already on, or under the chin.
		local down = Vector3.new(0, -1, 0)
		down -= t * down:Dot(t)
		side = if off.Magnitude > 1e-3 then off elseif down.Magnitude > 1e-3 then down else t:Cross(Vector3.new(1, 0, 0))
	elseif off.Magnitude > o.headR then
		side = off
	end
	o.side = (side :: Vector3).Unit
end

local function push(points: { Vector3 }, o: Opts, t: Vector3)
	local n = #points
	for i = 2, n - 1 do
		local fromNoose = n - i
		local w = clamp01((fromNoose - o.free) / math.max(o.fade, 1))
		local x = points[i]
		if w > 0 then
			x = overBody(x, o, w)
		end
		points[i] = offHead(x, o, t)
	end
end

local scratch: { Vector3 } = {}

function RopeShape.constrain(points: { Vector3 }, o: Opts)
	local n = #points
	if n < 3 then
		return
	end
	local ab = points[n] - points[1]
	local t = if ab.Magnitude > 1e-5 then ab.Unit else Vector3.new(0, 0, -1)
	pickSide(points, o, t)
	push(points, o, t)
	for _ = 1, o.smooth do
		for i = 1, n do
			scratch[i] = points[i]
		end
		for i = 2, n - 1 do
			points[i] = scratch[i]:Lerp((scratch[i - 1] + scratch[i + 1]) * 0.5, 0.5)
		end
		push(points, o, t)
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
