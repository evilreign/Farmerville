-- Ground: finds the REAL terrain surface with raycasts and puts things on it.
--
-- Why this exists: every builder places objects on the analytic height field
-- (Terrain.groundHeightAt), and teleports used a fixed "3 studs above Y = 0".
-- Smooth terrain does not render exactly on that height field: the mesher
-- (dual contouring / surface nets over 4-stud voxels) interpolates the surface
-- between voxel centres and each material adds its own small deformation, a
-- FillBall mound or FillBlock on a rotated CFrame is voxelised differently
-- from the analytic shape, and grass blades cover the bottom of anything that
-- stands on the Grass material. The result was objects and players sunk into
-- the visible ground. A downward raycast against Terrain hits the surface the
-- engine actually built, so everything placed with this module sits on it.
--
--   Ground.terrainY(x, z)                 -> Y of the terrain surface, or nil.
--                                            In World 2, a cave, that is its floor
--   Ground.roofY(x, z)                    -> Y of the rock overhead in World 2, or nil
--   Ground.castTop(x, z)                  -> how high a ray down to the ground may start
--   Ground.footprintY(cf, size, radius?)  -> lowest surface under a footprint
--   Ground.snap(obj, opts)                -> moves a Model/BasePart so its
--                                            bounding-box bottom sits on the
--                                            surface (+ offset); returns delta
--   Ground.characterCFrame(character, position, look?) -> pivot CFrame that puts
--                                            the character's feet on the ground
--
-- In the offline test harness Raycast always misses: every function then
-- degrades to "no change" (or the given fallback height). Tests can set
-- Ground.override = function(x, z) return y end to fake a terrain surface.

local Cave = require(script.Parent.Parent.Config.World2Layout)

local Ground = {}

-- Tests: function(x: number, z: number): number? replacing the raycast.
Ground.override = nil :: ((number, number) -> number?)?

Ground.CAST_TOP = 500 -- rays start this high (above every hill crest)
Ground.CAST_DEPTH = 700 -- and travel this far down

local params: RaycastParams? = nil
local paramsTerrain: Instance? = nil

local function terrainParams(): RaycastParams?
	local terrain = workspace:FindFirstChildOfClass("Terrain")
	if not terrain then
		return nil
	end
	if params and paramsTerrain == terrain then
		return params
	end
	local ok, p = pcall(function()
		local rp = RaycastParams.new()
		rp.FilterType = Enum.RaycastFilterType.Include
		rp.FilterDescendantsInstances = { terrain }
		rp.IgnoreWater = true
		return rp
	end)
	if not ok then
		return nil
	end
	params = p
	paramsTerrain = terrain
	return p
end

-- True if terrain raycasts can run here (false in the offline harness).
function Ground.available(): boolean
	return Ground.override ~= nil or terrainParams() ~= nil
end

-- Down from CAST_TOP a ray would stop on top of the cave's roof, so in there it starts
-- halfway between the floor and the roof.
local function middleOfCave(x: number, z: number): number?
	local at = Vector3.new(x, 0, z)
	if not Cave.contains(at) then
		return nil
	end
	local p = Cave.toLocal(at)
	return Cave.toWorld(0, (Cave.groundHeight(p.X, p.Z) + Cave.ceilingHeight(p.X, p.Z)) / 2, 0).Y
end

function Ground.castTop(x: number, z: number): number
	return middleOfCave(x, z) or Ground.CAST_TOP
end

-- Y of the visible terrain surface at (x, z) (terrain water is ignored), or
-- nil if nothing was hit (no terrain there, or no physics).
function Ground.terrainY(x: number, z: number): number?
	local override = Ground.override
	if override then
		return override(x, z)
	end
	local rp = terrainParams()
	if not rp then
		return nil
	end
	local ok, result = pcall(function()
		return workspace:Raycast(Vector3.new(x, Ground.castTop(x, z), z), Vector3.new(0, -Ground.CAST_DEPTH, 0), rp)
	end)
	if ok and result then
		return (result :: RaycastResult).Position.Y
	end
	return nil
end

function Ground.roofY(x: number, z: number): number?
	local from = middleOfCave(x, z)
	local rp = terrainParams()
	if not (from and rp) then
		return nil
	end
	local ok, result = pcall(function()
		return workspace:Raycast(Vector3.new(x, from, z), Vector3.new(0, Ground.CAST_DEPTH, 0), rp)
	end)
	if ok and result then
		return (result :: RaycastResult).Position.Y
	end
	return nil
end

-- Lowest surface under a footprint: the centre of `cf` plus four points
-- `radius` studs out along its horizontal axes (so nothing wide floats on a
-- slope). radius defaults to 35% of the smaller horizontal size, capped at 6
-- studs; footprints narrower than about 4 studs only sample the centre.
-- `heightAt` defaults to Ground.terrainY (the real surface); builders can pass
-- an analytic height function to compare against. Returns nil if the centre
-- sample misses.
function Ground.footprintY(cf: CFrame, size: Vector3, radius: number?, heightAt: ((number, number) -> number?)?): number?
	local sample = heightAt or Ground.terrainY
	local p = cf.Position
	local centre = sample(p.X, p.Z)
	if centre == nil then
		return nil
	end
	local r = radius or math.min(math.min(size.X, size.Z) * 0.35, 6)
	if r < 1.5 then
		return centre
	end
	local right = Vector3.new(cf.RightVector.X, 0, cf.RightVector.Z)
	local look = Vector3.new(cf.LookVector.X, 0, cf.LookVector.Z)
	right = if right.Magnitude > 1e-3 then right.Unit else Vector3.xAxis
	look = if look.Magnitude > 1e-3 then look.Unit else Vector3.zAxis
	local low = centre :: number
	for _, d in { right, -right, look, -look } do
		local q = p + d * r
		local y = sample(q.X, q.Z)
		if y and y < low then
			low = y
		end
	end
	return low
end

-- Bounding box of a Model or BasePart.
function Ground.bounds(obj: Instance): (CFrame?, Vector3?)
	if obj:IsA("Model") then
		local ok, cf, size = pcall(function()
			return (obj :: Model):GetBoundingBox()
		end)
		if ok then
			return cf, size
		end
		return nil, nil
	elseif obj:IsA("BasePart") then
		return obj.CFrame, obj.Size
	end
	return nil, nil
end

-- World-space height of an oriented box (rotation aware).
local function boxHeight(cf: CFrame, size: Vector3): number
	local r, u, l = cf.RightVector, cf.UpVector, cf.LookVector
	return math.abs(r.Y) * size.X + math.abs(u.Y) * size.Y + math.abs(l.Y) * size.Z
end
Ground.boxHeight = boxHeight

function Ground.bottomOf(obj: Instance): number?
	local cf, size = Ground.bounds(obj)
	if not (cf and size) then
		return nil
	end
	return cf.Position.Y - boxHeight(cf, size) / 2
end

export type SnapOptions = {
	offset: number?, -- bottom = surface + offset (negative = sunk); default 0
	radius: number?, -- footprint sample radius (see footprintY)
	maxMove: number?, -- refuse moves larger than this (default 10 studs)
	minMove: number?, -- ignore moves smaller than this (default 0.03)
}

-- Moves `obj` vertically so its bounding-box bottom sits on the terrain
-- surface plus opts.offset. Returns the vertical delta applied (0 if it was
-- already there), or nil if it could not be snapped (no hit, too far).
function Ground.snap(obj: Instance, opts: SnapOptions?): number?
	local o = opts or {}
	local cf, size = Ground.bounds(obj)
	if not (cf and size) then
		return nil
	end
	local surface = Ground.footprintY(cf, size, o.radius)
	if surface == nil then
		return nil
	end
	local bottom = cf.Position.Y - boxHeight(cf, size) / 2
	local delta = surface + (o.offset or 0) - bottom
	if math.abs(delta) < (o.minMove or 0.03) then
		return 0
	end
	if math.abs(delta) > (o.maxMove or 10) then
		return nil
	end
	local shift = Vector3.new(0, delta, 0)
	if obj:IsA("Model") then
		obj:PivotTo(obj:GetPivot() + shift)
	elseif obj:IsA("BasePart") then
		obj.CFrame += shift
	end
	return delta
end

-------------------------------------------------------------------------------
-- Characters
-------------------------------------------------------------------------------

-- Height of the character's pivot (HumanoidRootPart centre) above its feet.
function Ground.feetToPivot(character: Instance?): number
	if typeof(character) ~= "Instance" then
		return 3
	end
	local humanoid = (character :: Instance):FindFirstChildOfClass("Humanoid")
	local hrp = (character :: Instance):FindFirstChild("HumanoidRootPart")
	local half = if hrp and hrp:IsA("BasePart") then hrp.Size.Y / 2 else 1
	if not humanoid then
		return 3
	end
	if humanoid.RigType == Enum.HumanoidRigType.R15 and humanoid.HipHeight > 0.2 then
		-- R15 (and scaled / Rthro avatars): HipHeight is the gap between the
		-- bottom of the root part and the floor.
		return humanoid.HipHeight + half + 0.2
	end
	-- R6: 2-stud legs under the root part.
	return 2 + half + 0.2
end

-- Pivot CFrame that stands `character` on the real ground at `position`
-- (only X/Z are used; position.Y is the fallback ground height when no
-- terrain is hit), facing `look` (horizontal) if given.
function Ground.characterCFrame(character: Instance?, position: Vector3, look: Vector3?): CFrame
	local g = Ground.terrainY(position.X, position.Z)
	local groundY = position.Y
	if g ~= nil and g > groundY - 8 then
		-- Stand on whichever is higher: the terrain or the floor we were given
		-- (a deck or a stone pad flush with the ground).
		groundY = math.max(groundY, g)
	end
	local p = Vector3.new(position.X, groundY + Ground.feetToPivot(character), position.Z)
	local dir = if look then Vector3.new(look.X, 0, look.Z) else Vector3.zero
	if dir.Magnitude < 1e-3 then
		return CFrame.new(p)
	end
	return CFrame.lookAt(p, p + dir.Unit)
end

return Ground
