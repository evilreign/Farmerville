--!strict
-- AnimalNav: what the world looks like to a walking animal, wild, loose, on a
-- farm or in a chase. It answers two questions:
--
--   * How high is the ground here? The terrain or a barn's floor, plus flat
--     things lying on it (paths, paving). Never the top of a tree, rock, trough or roof.
--   * What is in the way? Everything solid, and bushes (other animals: AnimalHerd). Animals walk through
--     flowers and grass, and nothing else.
--
--   AnimalNav.ground(x, z, fallback)           -> Y to stand on
--   AnimalNav.body(model)                      -> { side, spine, height }
--   AnimalNav.around(x, z, radius, height, ignore?, baseY?) -> outlines of what is in the way
--                                              (baseY: the floor it stands on, for a loft)
--   AnimalNav.walls(outlines, p)               -> the same as walls for PenWalk
--   AnimalNav.footing(from, dir, want)         -> how far before water or a cliff
--   AnimalNav.freeSpot(centre, radius, body, rng, taken?) -> a point with room for its body
--                                              (AnimalHerd.freeSpot: and no animal on it)
--
-- Nothing here runs per frame except ground().

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local PenWalk = require(script.Parent.PenWalk)
local Ground = require(script.Parent.Util.Ground)

local AnimalNav = {}

AnimalNav.PADDING = 0.7 -- studs kept between an animal's body and anything else
AnimalNav.STEP_UP = 0.85 -- flat things up to this high are walked over (paths, paving)
local ASSET_STEP = 0.25 -- a rock or a prop is only ignored when it barely shows
local LOW = 3 -- small animals don't slip under rails and benches lower than this
local SKIRT = 1.5 -- a tree's leaves are in the way where they hang lower than this
local MAX_SLOPE = 0.55 -- rise per stud an animal will walk
local PASSABLE = { Flowers = true, Grass = true }

export type Outline = { x: number, z: number, yaw: number, sx: number, sz: number, sides: { PenWalk.Wall }? }
export type Body = {
	side: number, -- half its width, plus padding
	spine: number, -- how much further its nose and tail reach
	height: number,
}

-- The imported asset a part belongs to, if any ("Trees", "Rocks", ...).
local function categoryOf(part: Instance): string?
	local at: Instance? = part
	while at and at ~= workspace do
		local category = at:GetAttribute("AssetCategory")
		if type(category) == "string" then
			return category
		end
		at = at.Parent
	end
	return nil
end

-------------------------------------------------------------------------------
-- The ground
-------------------------------------------------------------------------------
local solidOnly = RaycastParams.new()
solidOnly.FilterType = Enum.RaycastFilterType.Exclude
solidOnly.RespectCanCollide = true
solidOnly.IgnoreWater = true

-- Barn floors lie up to a few studs above the terrain (PlotService raises the
-- barn and gives its ground floor this tag).
AnimalNav.FLOOR_TAG = "FV_BarnFloor"
local FLOOR_REACH = 6
local floorOnly = RaycastParams.new()
floorOnly.FilterType = Enum.RaycastFilterType.Include
local function refreshFloors()
	floorOnly.FilterDescendantsInstances = CollectionService:GetTagged(AnimalNav.FLOOR_TAG)
end
refreshFloors()
CollectionService:GetInstanceAddedSignal(AnimalNav.FLOOR_TAG):Connect(refreshFloors)
CollectionService:GetInstanceRemovedSignal(AnimalNav.FLOOR_TAG):Connect(refreshFloors)

-- A barn's loft floor (PlotService gives its upper Floor parts this tag).
-- Animals placed up there stay up there.
AnimalNav.UPPER_TAG = "FV_BarnUpper"
local upperOnly = RaycastParams.new()
upperOnly.FilterType = Enum.RaycastFilterType.Include
local function refreshUpper()
	upperOnly.FilterDescendantsInstances = CollectionService:GetTagged(AnimalNav.UPPER_TAG)
end
refreshUpper()
CollectionService:GetInstanceAddedSignal(AnimalNav.UPPER_TAG):Connect(refreshUpper)
CollectionService:GetInstanceRemovedSignal(AnimalNav.UPPER_TAG):Connect(refreshUpper)

-- The loft floor under a point at height `near` (within a couple of studs).
function AnimalNav.upperFloor(x: number, z: number, near: number): number?
	local hit = workspace:Raycast(Vector3.new(x, near + 3, z), Vector3.new(0, -6, 0), upperOnly)
	return if hit and hit.Normal.Y > 0.5 then hit.Position.Y else nil
end

-- The ground floor or terrain under (x, z), plus anything flat on it. Never a
-- loft floor.
local function groundBelow(x: number, z: number, fallback: number): number
	local y = Ground.terrainY(x, z)
	if not y then
		return fallback
	end
	local floor = workspace:Raycast(Vector3.new(x, y + FLOOR_REACH, z), Vector3.new(0, -FLOOR_REACH, 0), floorOnly)
	if floor then
		y = floor.Position.Y
	end
	-- Something flat on top of it?
	local hit = workspace:Raycast(Vector3.new(x, y + AnimalNav.STEP_UP, z), Vector3.new(0, -AnimalNav.STEP_UP, 0), solidOnly)
	if hit and hit.Position.Y > y and not categoryOf(hit.Instance) then
		local model = hit.Instance:FindFirstAncestorOfClass("Model")
		if not (model and model:FindFirstChildOfClass("Humanoid")) then
			return hit.Position.Y
		end
	end
	return y
end

-- `fallback` is also the height the animal is at now: one well above the
-- ground floor (on a barn's loft) stays on the loft floor under it.
function AnimalNav.ground(x: number, z: number, fallback: number): number
	local y = Ground.terrainY(x, z)
	if y and fallback > y + FLOOR_REACH then
		local loft = AnimalNav.upperFloor(x, z, fallback)
		if loft then
			return loft
		end
	end
	return groundBelow(x, z, fallback)
end

local waterParams: RaycastParams? = nil
local function isWater(x: number, z: number): boolean
	local params = waterParams
	if not params then
		local terrain = workspace:FindFirstChildOfClass("Terrain")
		if not terrain then
			return false
		end
		params = RaycastParams.new()
		params.FilterType = Enum.RaycastFilterType.Include
		params.FilterDescendantsInstances = { terrain }
		params.IgnoreWater = false
		waterParams = params
	end
	local hit = workspace:Raycast(Vector3.new(x, Ground.castTop(x, z), z), Vector3.new(0, -Ground.CAST_DEPTH, 0), params)
	return hit ~= nil and hit.Material == Enum.Material.Water
end
AnimalNav.isWater = isWater

-- How far an animal can go along `dir` before water or ground that is too steep.
function AnimalNav.footing(from: Vector2, dir: Vector2, want: number): number
	local last = Ground.terrainY(from.X, from.Y)
	local travelled = 0
	while travelled < want do
		local nextT = math.min(want, travelled + 4)
		local p = from + dir * nextT
		local y = Ground.terrainY(p.X, p.Y)
		if last and (not y or math.abs(y - last) > math.max(0.5, (nextT - travelled) * MAX_SLOPE) or isWater(p.X, p.Y)) then
			return travelled
		end
		last = y
		travelled = nextT
	end
	return want
end

-------------------------------------------------------------------------------
-- An animal's body
-------------------------------------------------------------------------------
-- Measured from the model at its real size, so any species works.
function AnimalNav.body(model: Model): Body
	local pivot = model:GetPivot()
	local halfWidth, halfLength, height = 0.3, 0.3, 0.5
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			local rel = pivot:ToObjectSpace(d.CFrame)
			local r, u, l, half = rel.RightVector, rel.UpVector, rel.LookVector, d.Size / 2
			halfWidth = math.max(halfWidth, math.abs(rel.X) + math.abs(r.X) * half.X + math.abs(u.X) * half.Y + math.abs(l.X) * half.Z)
			halfLength = math.max(halfLength, math.abs(rel.Z) + math.abs(r.Z) * half.X + math.abs(u.Z) * half.Y + math.abs(l.Z) * half.Z)
			height = math.max(height, rel.Y + math.abs(r.Y) * half.X + math.abs(u.Y) * half.Y + math.abs(l.Y) * half.Z)
		end
	end
	return { side = halfWidth + AnimalNav.PADDING, spine = math.max(halfLength - halfWidth, 0), height = height }
end

-------------------------------------------------------------------------------
-- What is in the way
-------------------------------------------------------------------------------
-- A part's outline on the ground, between the heights `low` and `high`: the
-- box around it, and for a mesh (a trunk with branches, a well) the box
-- around what is really there at that height.
local function outlineOf(part: BasePart, low: number, high: number): Outline?
	local cf, size = part.CFrame, part.Size
	-- Turn the box with whichever of the part's axes lies flattest.
	local axis = cf.RightVector
	for _, v in { cf.UpVector, cf.LookVector } do
		if math.abs(v.Y) < math.abs(axis.Y) - 1e-3 then
			axis = v
		end
	end
	local yaw = math.atan2(-axis.Z, axis.X)
	local frame = CFrame.new(cf.Position) * CFrame.Angles(0, yaw, 0)
	local rel = frame:ToObjectSpace(cf)
	local r, u, l = rel.RightVector, rel.UpVector, rel.LookVector
	local hx = (math.abs(r.X) * size.X + math.abs(u.X) * size.Y + math.abs(l.X) * size.Z) / 2
	local hy = (math.abs(r.Y) * size.X + math.abs(u.Y) * size.Y + math.abs(l.Y) * size.Z) / 2
	local hz = (math.abs(r.Z) * size.X + math.abs(u.Z) * size.Y + math.abs(l.Z) * size.Z) / 2
	local bottom, top = math.max(low, cf.Position.Y - hy), math.min(high, cf.Position.Y + hy)
	if bottom >= top then
		return nil
	end
	local x0, x1, z0, z1 = -hx, hx, -hz, hz
	if part:IsA("MeshPart") and math.max(hx, hz) < 200 then
		-- Push a flat plate at it from all four sides.
		local params = RaycastParams.new()
		params.FilterType = Enum.RaycastFilterType.Include
		params.FilterDescendantsInstances = { part }
		local tall = math.max(top - bottom, 0.1)
		local middle = (bottom + top) / 2 - cf.Position.Y
		local function reach(from: Vector3, plate: Vector3, along: Vector3): number?
			local hit = workspace:Blockcast(frame * CFrame.new(from), plate, frame:VectorToWorldSpace(along), params)
			return if hit then hit.Distance else nil
		end
		local wide, deep = 2 * hx + 2, 2 * hz + 2
		local a = reach(Vector3.new(-hx - 1, middle, 0), Vector3.new(0.1, tall, deep), Vector3.new(wide, 0, 0))
		local b = reach(Vector3.new(hx + 1, middle, 0), Vector3.new(0.1, tall, deep), Vector3.new(-wide, 0, 0))
		local c = reach(Vector3.new(0, middle, -hz - 1), Vector3.new(wide, tall, 0.1), Vector3.new(0, 0, deep))
		local d = reach(Vector3.new(0, middle, hz + 1), Vector3.new(wide, tall, 0.1), Vector3.new(0, 0, -deep))
		if not (a or b or c or d) then
			return nil -- nothing of it at this height
		end
		if a and b and c and d then
			x0, x1 = a - hx - 0.95, hx + 0.95 - b
			z0, z1 = c - hz - 0.95, hz + 0.95 - d
		end
	end
	local centre = frame * Vector3.new((x0 + x1) / 2, 0, (z0 + z1) / 2)
	return { x = centre.X, z = centre.Z, yaw = yaw, sx = math.max(x1 - x0, 0.1), sz = math.max(z1 - z0, 0.1) }
end

-- Outlines are kept for a while: nearly everything in the world stands still.
-- By height and then by part, so a giant and the small ones round it don't
-- make each other measure everything again. Each is measured again after a while of its own,
-- not all of them at the same moment. What nobody asked for since the last sweep is let go.
type Seen = { cf: CFrame, size: Vector3, outline: Outline | false, till: number }
type Measured = { [number]: { [BasePart]: Seen } }
local seen: Measured, before: Measured = {}, {}
local seenSince = 0
local KEEP_SECONDS = 180

-- Heights in a few steps, so that animals of about the same size share.
local function stepOf(height: number): number
	local tall = LOW
	while tall < height do
		tall *= 1.5
	end
	return tall
end

local function obstacle(part: BasePart, height: number, baseY: number?): Outline?
	-- Finer steps on a loft, where the roof is close: a horse just fits.
	local tall = if baseY then math.max(LOW, math.ceil(height * 2) / 2) else stepOf(height)
	-- On a loft the floor height is given, and outlines are kept per floor.
	local key = if baseY then tall + 1000 * math.floor(baseY + 0.5) else tall
	local measured = seen[key]
	if not measured then
		measured = {}
		seen[key] = measured
	end
	local known = measured[part]
	if not known then
		local old = before[key]
		known = old and old[part]
		if known then
			measured[part] = known
		end
	end
	local now = os.clock()
	if known and now < known.till and known.cf == part.CFrame and known.size == part.Size then
		return if known.outline then known.outline else nil
	end
	local outline: Outline? = nil
	local category = categoryOf(part)
	local solid = part.CanCollide
	if not (category and PASSABLE[category]) and (solid or category == "Bushes" or category == "Trees") then
		local at = part.Position
		local y = baseY or groundBelow(at.X, at.Z, at.Y - Ground.boxHeight(part.CFrame, part.Size) / 2)
		local top = at.Y + Ground.boxHeight(part.CFrame, part.Size) / 2
		local step = if category then ASSET_STEP else AnimalNav.STEP_UP
		if top > y + step then
			outline = outlineOf(part, y + 0.2, y + (if solid or category == "Bushes" then tall else SKIRT))
		end
	end
	measured[part] = { cf = part.CFrame, size = part.Size, outline = outline or false, till = now + KEEP_SECONDS * (1 + math.random()) }
	return outline
end

-- Asking Roblox what stands somewhere is slow, and a herd asks about the same land all the
-- time. So the world is kept in squares, for a few seconds: only then a new fence, say, is noticed.
type Square = { till: number, outlines: { Outline } }
local SQUARE = 32 -- studs
local SQUARE_SECONDS = 3
local squares: { [number]: { [number]: Square } } = {} -- by height, then by place

local function sweep()
	if os.clock() - seenSince > KEEP_SECONDS then
		seenSince = os.clock()
		before, seen = seen, {}
		table.clear(squares)
	end
end

-- The outlines of all that is in a box on the ground, animals and players left out.
local function lookIn(x: number, z: number, half: number, height: number, ignore: { Instance }?, baseY: number?): { Outline }
	local skip: { Instance } = if ignore then table.clone(ignore) else {}
	for _, m in CollectionService:GetTagged("FV_Animal") do
		table.insert(skip, m)
	end
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(skip, p.Character)
		end
	end
	local params = OverlapParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = skip
	local y = Ground.terrainY(x, z) or 0
	local box = Vector3.new(half * 2, 80 + height * 2, half * 2)
	local out: { Outline } = {}
	for _, part in workspace:GetPartBoundsInBox(CFrame.new(x, y, z), box, params) do
		if not part:IsA("Terrain") then
			local outline = obstacle(part, height, baseY)
			if outline then
				table.insert(out, outline)
			end
		end
	end
	return out
end

local function squareAt(i: number, j: number, tall: number): Square
	local byPlace = squares[tall]
	if not byPlace then
		byPlace = {}
		squares[tall] = byPlace
	end
	local key = i * 65536 + j
	local square = byPlace[key]
	local now = os.clock()
	if not square or now >= square.till then
		square = {
			till = now + SQUARE_SECONDS * (1 + math.random() / 2), -- not all of them at once
			outlines = lookIn((i + 0.5) * SQUARE, (j + 0.5) * SQUARE, SQUARE / 2, tall),
		}
		byPlace[key] = square
	end
	return square
end

-- Everything in the way of an animal `height` studs tall, within `radius`
-- studs of (x, z). `ignore` leaves out what the caller knows better itself.
function AnimalNav.around(x: number, z: number, radius: number, height: number, ignore: { Instance }?, baseY: number?): { Outline }
	sweep()
	if ignore or baseY then
		return lookIn(x, z, radius, height, ignore, baseY)
	end
	local tall = stepOf(height)
	local out: { Outline } = {}
	local had: { [Outline]: boolean } = {} -- a long one is in several squares
	for i = math.floor((x - radius) / SQUARE), math.floor((x + radius) / SQUARE) do
		for j = math.floor((z - radius) / SQUARE), math.floor((z + radius) / SQUARE) do
			for _, o in squareAt(i, j, tall).outlines do
				local half = (o.sx + o.sz) / 2
				if not had[o] and math.abs(o.x - x) < radius + half and math.abs(o.z - z) < radius + half then
					had[o] = true
					table.insert(out, o)
				end
			end
		end
	end
	return out
end

-- Something that ended up on top of the animal doesn't trap it.
function AnimalNav.walls(outlines: { Outline }, p: Vector2): { PenWalk.Wall }
	local walls: { PenWalk.Wall } = {}
	for _, o in outlines do
		if not PenWalk.inRectangle(p, o.x, o.z, o.yaw, o.sx, o.sz) then
			local sides = o.sides
			if not sides then
				sides = PenWalk.rectangle(o.x, o.z, o.yaw, o.sx, o.sz)
				o.sides = sides
			end
			table.move(sides :: { PenWalk.Wall }, 1, 4, #walls + 1, walls)
		end
	end
	return walls
end

-- A point within `radius` of `centre` where the whole animal fits whichever
-- way it faces; the centre itself if that is free. Nil if there is none.
-- `taken(p)` rules out more points.
function AnimalNav.freeSpot(centre: Vector2, radius: number, body: Body, rng: Random, taken: ((Vector2) -> boolean)?): Vector2?
	local reach = body.side + body.spine
	local outlines = AnimalNav.around(centre.X, centre.Y, radius + reach, body.height)
	for try = 0, 30 do
		local a = rng:NextNumber(0, math.pi * 2)
		local r = if try == 0 then 0 else radius * math.sqrt(rng:NextNumber())
		local p = centre + Vector2.new(math.cos(a), math.sin(a)) * r
		local inside = taken ~= nil and taken(p)
		for _, o in outlines do
			inside = inside or PenWalk.inRectangle(p, o.x, o.z, o.yaw, o.sx, o.sz)
		end
		if not inside and PenWalk.wallDistance(AnimalNav.walls(outlines, p), p) >= reach and not isWater(p.X, p.Y) then
			return p
		end
	end
	return nil
end

return AnimalNav
