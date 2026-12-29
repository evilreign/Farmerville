--!strict
-- Which fences really cover something the chase camera is showing (Cinematic). A fence is a row of long,
-- thin panels, so its true box is tested: one beside or behind the player, or seen over from above, stays.

local InTheWay = {}

local PAD = 0.6 -- studs round a sight line: about half a body's width
local SHORT = 0.8 -- a sight line stops this far before its target
local LENS = 3 -- studs: anything this close in front of the camera fills the picture

-- The part of a line (from `near` to `far` along it, 0 to 1) that is between two sides of a box.
local function between(at: number, way: number, half: number, near: number, far: number): (number, number)
	if math.abs(way) < 1e-6 then
		return near, if math.abs(at) > half then -1 else far
	end
	local a, b = (-half - at) / way, (half - at) / way
	return math.max(near, math.min(a, b)), math.min(far, math.max(a, b))
end

-- Does the line from `from` to `to` pass within `pad` of the box?
function InTheWay.crosses(box: CFrame, size: Vector3, from: Vector3, to: Vector3, pad: number): boolean
	local o = box:PointToObjectSpace(from)
	local d = box:PointToObjectSpace(to) - o
	local near, far = between(o.X, d.X, size.X / 2 + pad, 0, 1)
	if near <= far then
		near, far = between(o.Z, d.Z, size.Z / 2 + pad, near, far)
	end
	if near <= far then
		near, far = between(o.Y, d.Y, size.Y / 2 + pad, near, far)
	end
	return near <= far
end

-- Is the box right in front of the lens, or between the camera (looking along `look`) and one of `targets`?
function InTheWay.covers(box: CFrame, size: Vector3, camera: Vector3, look: Vector3, targets: { Vector3 }): boolean
	local l = box:PointToObjectSpace(camera)
	local half = size / 2
	local nearest = box:PointToWorldSpace(
		Vector3.new(math.clamp(l.X, -half.X, half.X), math.clamp(l.Y, -half.Y, half.Y), math.clamp(l.Z, -half.Z, half.Z))
	)
	local off = nearest - camera
	if off.Magnitude < LENS and off:Dot(look) >= 0 then
		return true
	end
	local middle, reach = box.Position - camera, half.Magnitude + PAD * 2
	for _, target in targets do
		local d = target - camera
		-- A target behind the camera (the animal, in the player's close-up) isn't in the picture.
		-- (`apart`: how far the line passes from the box's middle; most fences are nowhere near it.)
		local apart = (middle - d * math.clamp(middle:Dot(d) / math.max(d:Dot(d), 1e-6), 0, 1)).Magnitude
		if apart < reach and d.Magnitude > SHORT and d:Dot(look) > 0 and InTheWay.crosses(box, size, camera, target - d.Unit * SHORT, PAD) then
			return true
		end
	end
	return false
end

return InTheWay
