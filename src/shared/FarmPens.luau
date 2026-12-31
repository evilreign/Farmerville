--!strict
-- FarmPens: every pen on a farm, with the barn as one of them.
--
-- Fences may end at the barn: its walls close a pen just like a fence does. A pen that
-- covers one of the barn's doorways is joined to the barn: that gate stands open, animals
-- walk between the two, and they are one home with the space of both together.
--
-- A pen has SPACE_MULTIPLIER times the ground in it as space, the same as each floor of
-- the barn (BarnPen.SPACE_MULTIPLIER).
--
-- Pure logic on plot-local XZ, no instances. The server (PlotService) and the client
-- (AnimalPlacer) both use it.
--
--   FarmPens.build(segments, barn?, tier?) -> Farm   segments: the fences { id, a, b }
--   FarmPens.at(farm, x, z, up?)   -> the pen a point is in (up: on the barn's loft), or nil:
--       { key, area, inside, yard }  area: square studs of space for animals; key: BarnPen.KEY in the barn and in every pen joined to it;
--                                    inside: in the barn itself; yard: the space of
--                                    the pens joined to it (0: none, or another pen)
--   FarmPens.ofFence(farm, id)     -> { enclosed, key, area, boundaryIds, yard, strength? }
--   FarmPens.strengthAt(farm, x, z) -> the highest tier of animal that can't get out of there
--   FarmPens.waysOut(farm, x, z, tier) -> the fences that one of a higher tier can get out through
--   FarmPens.regionAt(farm, x, z)  -> which part of the farm it is: a face, "barn" or 0
--   FarmPens.joined(segments, id) -> { [id] = true }, { id }   that fence and all that hang together
--                                    with it, closed or not. Two that only meet at the barn don't.
--                                    The list starts at that fence and goes outwards
--   FarmPens.storable(farm, id, residents) -> { id }, { Resident }   which of those can go without
--                                    letting anyone out, that fence first. The others hold somebody.
--                                    When that fence itself can't go: none, and who would get out
--   FarmPens.snap(barn, tier, p, reach, from?) -> the point on the barn's wall to end a fence
--                                    at, or nil when that is further away

local BarnPen = require(script.Parent.BarnPen)
local FenceGraph = require(script.Parent.FenceGraph)
local Progression = require(script.Parent.Config.Progression)

local FarmPens = {}

FarmPens.SPACE_MULTIPLIER = 2 -- a pen holds twice its area (owner's request)
FarmPens.LINK = 1.25 -- a loose fence end this close to the barn counts as touching it
FarmPens.MIN_YARD = 40 -- square studs of ground; anything smaller is a gap between a fence and the barn
FarmPens.WALL = "barn:wall" -- id of the barn's walls in the graph
local DOOR = "barn:door:"
local TOUCH = 0.1
local DOOR_CLEAR = 0.6 -- a fence ends this far beside a doorway

type Barn = { x: number, z: number, yaw: number }
-- tier: how strong a fence is (Catalog, stats.tier). Without one it holds everything.
type Segment = { id: any, a: Vector2, b: Vector2, tier: number? }
export type OpenDoor = BarnPen.Door & { region: number }
export type Farm = {
	segments: { Segment }, -- the fences as they were given
	graph: any, -- FenceGraph of the fences outside the barn, and the barn's walls
	fences: { Segment }, -- the fences outside the barn, up to its walls
	inside: { Segment }, -- what stands in the barn: it closes nothing off there
	barn: Barn?,
	tier: Progression.BarnTier?,
	barnFace: number?,
	fixed: { [any]: boolean }, -- ids in the graph that aren't fences
	doors: { OpenDoor }, -- the barn's doorways that a pen covers, and which one
	open: { [string]: boolean }, -- the same by name
	joined: { [number]: boolean }, -- those pens
	yard: number, -- their space, in square studs
	strength: { [number]: number }, -- by pen: the tier of animal it still holds (0: open ground)
}

local function closestOn(p: Vector2, a: Vector2, b: Vector2): Vector2
	local ab = b - a
	local len2 = ab:Dot(ab)
	return if len2 < 1e-9 then a else a + ab * math.clamp((p - a):Dot(ab) / len2, 0, 1)
end

-- Cuts a fence where it runs through the barn's walls.
local function cut(s: Segment, walls: { { a: Vector2, b: Vector2 } }): { Segment }
	local dir = s.b - s.a
	local at = { 0, 1 }
	for _, w in walls do
		local side = w.b - w.a
		local denom = dir.X * side.Y - dir.Y * side.X
		if math.abs(denom) > 1e-9 then
			local q = w.a - s.a
			local t = (q.X * side.Y - q.Y * side.X) / denom
			local u = (q.X * dir.Y - q.Y * dir.X) / denom
			if t > 0 and t < 1 and u >= -1e-6 and u <= 1 + 1e-6 then
				table.insert(at, t)
			end
		end
	end
	table.sort(at)
	local out: { Segment } = {}
	for i = 1, #at - 1 do
		if (at[i + 1] - at[i]) * dir.Magnitude > 0.02 then
			table.insert(out, { id = s.id, a = s.a + dir * at[i], b = s.a + dir * at[i + 1], tier = s.tier })
		end
	end
	return out
end

-- What an animal has to be stronger than to get across an edge of the graph: the best
-- fence that stands there. Nothing gets through the barn's walls. `gone`: fences to leave out.
local function toughness(farm: Farm, tiers: { [any]: number }, e: number, gone: { [any]: boolean }?): number
	local most = 0
	for _, id in farm.graph.edgeIds[e] do
		if not (gone and gone[id]) then
			most = math.max(most, if farm.fixed[id] then math.huge else tiers[id] or math.huge)
		end
	end
	return most
end

local function tiersOf(farm: Farm): { [any]: number }
	local tiers: { [any]: number } = {}
	for _, s in farm.fences do
		tiers[s.id] = s.tier or math.huge
	end
	return tiers
end

-- A pen is as strong as the weakest way out of it, through other pens too. An animal of
-- a higher tier than that can get out.
local function addStrengths(farm: Farm)
	local graph = farm.graph
	local tiers = tiersOf(farm)
	local strength: { [number]: number } = { [0] = 0 }
	local changed = true
	while changed do
		changed = false
		for e = 1, graph.edgeCount do
			local r, s = FenceGraph.regionOf(graph, 2 * e - 1), FenceGraph.regionOf(graph, 2 * e)
			if r ~= s then
				local tough = toughness(farm, tiers, e)
				for _, pair in { { r, s }, { s, r } } do
					local through = math.max(strength[pair[1]] or math.huge, tough)
					if through < (strength[pair[2]] or math.huge) then
						strength[pair[2]] = through
						changed = true
					end
				end
			end
		end
	end
	farm.strength = strength
end

function FarmPens.build(segments: { Segment }, barn: Barn?, tier: Progression.BarnTier?): Farm
	local farm: Farm = {
		segments = segments,
		graph = nil,
		fences = segments,
		inside = {},
		barn = barn,
		tier = tier,
		barnFace = nil,
		fixed = {},
		doors = {},
		open = {},
		joined = {},
		yard = 0,
		strength = {},
	}
	if not barn or not tier then
		farm.graph = FenceGraph.build(segments)
		addStrengths(farm)
		return farm
	end

	local walls: { any } = BarnPen.outline(barn, tier)
	farm.fences = {}
	for _, s in segments do
		for _, piece in cut(s, walls) do
			local mid = (piece.a + piece.b) / 2
			-- One that runs along the wall is outside.
			local within = BarnPen.covers(barn, tier, mid.X, mid.Y) and (BarnPen.nearest(barn, tier, mid) - mid).Magnitude > 0.05
			table.insert(if within then farm.inside else farm.fences, piece)
		end
	end
	-- Ends that stop just short of the wall reach it.
	for i = 1, #farm.fences do
		local s = farm.fences[i]
		for _, p in { s.a, s.b } do
			local wall = BarnPen.nearest(barn, tier, p)
			local gap = (wall - p).Magnitude
			if gap > 0.01 and gap <= FarmPens.LINK then
				local loose = true
				for j = 1, #segments do
					local other = segments[j]
					if other.id ~= s.id and (closestOn(p, other.a, other.b) - p).Magnitude <= TOUCH then
						loose = false
						break
					end
				end
				if loose then
					table.insert(farm.fences, { id = FarmPens.WALL, a = p, b = wall })
				end
			end
		end
	end

	local all = table.clone(farm.fences)
	farm.fixed[FarmPens.WALL] = true
	for _, w in walls do
		local id = if w.door then DOOR .. w.door else FarmPens.WALL
		farm.fixed[id] = true
		table.insert(all, { id = id, a = w.a, b = w.b })
	end
	local graph: any = FenceGraph.build(all)
	farm.graph = graph
	local centre = BarnPen.centre(barn, tier)
	farm.barnFace = FenceGraph.faceAt(graph, centre.X, centre.Y)

	-- A doorway belongs to a pen when that pen has all of it.
	for _, door in BarnPen.doors(barn, tier) do
		local region: number? = nil
		local whole = true
		for _, e in graph.segEdges[DOOR .. door.name] or {} do
			for _, half in { 2 * e - 1, 2 * e } do
				local r = FenceGraph.regionOf(graph, half)
				if r ~= farm.barnFace then
					whole = whole and (region == nil or region == r)
					region = r
				end
			end
		end
		if region and region ~= 0 and whole and FenceGraph.areaOf(graph, region) >= FarmPens.MIN_YARD then
			local open = table.clone(door) :: any
			open.region = region
			table.insert(farm.doors, open)
			farm.open[door.name] = true
			if not farm.joined[region] then
				farm.joined[region] = true
				farm.yard += FenceGraph.areaOf(graph, region) * FarmPens.SPACE_MULTIPLIER
			end
		end
	end
	addStrengths(farm)
	return farm
end

function FarmPens.at(farm: Farm, x: number, z: number, up: boolean?): any
	local barn, tier = farm.barn, farm.tier
	local inside = barn ~= nil and tier ~= nil and BarnPen.covers(barn, tier, x, z, up)
	if barn and tier and (inside or farm.yard > 0) then
		local f = if inside then nil else FenceGraph.faceAt(farm.graph, x, z)
		if inside or (f and farm.joined[f]) then
			return { key = BarnPen.KEY, area = BarnPen.area(tier) + farm.yard, inside = inside, yard = farm.yard, boundaryIds = {}, loops = {} }
		end
	end
	local pen: any = FenceGraph.enclosureAt(farm.graph, x, z)
	if pen then
		pen.area *= FarmPens.SPACE_MULTIPLIER
		pen.inside, pen.yard = false, 0
	end
	return pen
end

function FarmPens.regionAt(farm: Farm, x: number, z: number): number | "barn"
	if farm.barn and farm.tier and BarnPen.covers(farm.barn, farm.tier, x, z) then
		return "barn"
	end
	return FenceGraph.faceAt(farm.graph, x, z) or 0
end

-- Studs of ground in one part of the farm: a closed pen, or the barn's ground floor.
function FarmPens.areaOf(farm: Farm, region: number | "barn"): number
	if region == "barn" then
		return if farm.tier then farm.tier.width * farm.tier.depth else 0
	end
	return if region == 0 then 0 else FenceGraph.areaOf(farm.graph, region :: number)
end

-- The tier of animal that the fences around a point still hold: 0 outside any pen, and
-- any tier in the barn itself.
function FarmPens.strengthAt(farm: Farm, x: number, z: number): number
	local region = FarmPens.regionAt(farm, x, z)
	return if region == "barn" then math.huge else farm.strength[region :: number] or math.huge
end

-- The fences that an animal of this tier can leave a pen through, on its way out of all
-- of them: `out` points away from the pen.
export type Way = { a: Vector2, b: Vector2, out: Vector2 }
function FarmPens.waysOut(farm: Farm, x: number, z: number, tier: number): { Way }
	local graph, region = farm.graph, FarmPens.regionAt(farm, x, z)
	local ways: { Way } = {}
	if region == "barn" or region == 0 then
		return ways
	end
	local tiers = tiersOf(farm)
	-- How many fences each pen is from open ground, for this tier.
	local steps: { [number]: number } = { [0] = 0 }
	local changed = true
	while changed do
		changed = false
		for e = 1, graph.edgeCount do
			local r, s = FenceGraph.regionOf(graph, 2 * e - 1), FenceGraph.regionOf(graph, 2 * e)
			if r ~= s and toughness(farm, tiers, e) < tier then
				for _, pair in { { r, s }, { s, r } } do
					local more = (steps[pair[1]] or math.huge) + 1
					if more < (steps[pair[2]] or math.huge) then
						steps[pair[2]] = more
						changed = true
					end
				end
			end
		end
	end
	local here = steps[region :: number] or math.huge
	for e = 1, graph.edgeCount do
		local r, s = FenceGraph.regionOf(graph, 2 * e - 1), FenceGraph.regionOf(graph, 2 * e)
		local beyond = if r == region then s elseif s == region then r else region
		if beyond ~= region and toughness(farm, tiers, e) < tier and (steps[beyond] or math.huge) < here then
			local i, j = graph.edgeA[e], graph.edgeB[e]
			local a, b = Vector2.new(graph.xs[i], graph.ys[i]), Vector2.new(graph.xs[j], graph.ys[j])
			local along = (b - a).Unit
			local out = Vector2.new(-along.Y, along.X)
			local mid = (a + b) / 2 + out * 0.05
			if FarmPens.regionAt(farm, mid.X, mid.Y) == region then
				out = -out
			end
			table.insert(ways, { a = a, b = b, out = out })
		end
	end
	return ways
end

function FarmPens.ofFence(farm: Farm, id: any): any
	local result: any, face = FenceGraph.findEnclosureInGraph(farm.graph, id, farm.barnFace)
	if not result.enclosed and #farm.inside > 0 then
		result, face = FenceGraph.findEnclosureInGraph(FenceGraph.build(farm.inside), id), nil
	end
	local ids = {}
	for _, one in result.boundaryIds do
		if not farm.fixed[one] then
			table.insert(ids, one)
		end
	end
	result.boundaryIds = ids
	result.strength = if face then farm.strength[face] else nil
	result.area *= FarmPens.SPACE_MULTIPLIER
	result.yard = 0
	if face and farm.joined[face] and farm.tier then
		result.key = BarnPen.KEY
		result.area = BarnPen.area(farm.tier) + farm.yard
		result.yard = farm.yard
	end
	return result
end

function FarmPens.joined(segments: { Segment }, id: any): ({ [any]: boolean }, { any })
	local graph: any = FenceGraph.build(segments)
	local at: { [number]: { number } } = {} -- the edges at every corner
	for e = 1, graph.edgeCount do
		for _, v in { graph.edgeA[e], graph.edgeB[e] } do
			at[v] = at[v] or {}
			table.insert(at[v], e)
		end
	end
	local out: { [any]: boolean }, order: { any } = { [id] = true }, { id }
	local seen: { [number]: boolean } = {}
	local todo = table.clone(graph.segEdges[id] or {})
	local index = 0
	while index < #todo do
		index += 1
		local e = todo[index]
		if seen[e] then
			continue
		end
		seen[e] = true
		for _, one in graph.edgeIds[e] do
			if not out[one] then
				out[one] = true
				table.insert(order, one)
			end
		end
		for _, v in { graph.edgeA[e], graph.edgeB[e] } do
			for _, other in at[v] do
				if not seen[other] then
					table.insert(todo, other)
				end
			end
		end
	end
	return out, order
end

-- Pens that an animal can walk between, as a tree: every pen points to another one it is open to.
type Open = { [number]: number }
local function rootOf(open: Open, region: number): number
	while open[region] do
		region = open[region]
	end
	return region
end

-- Opens the pens on both sides of an edge to each other, if an animal of this tier gets across it.
local function openAcross(farm: Farm, tiers: { [any]: number }, open: Open, e: number, tier: number, gone: { [any]: boolean })
	local r, s = FenceGraph.regionOf(farm.graph, 2 * e - 1), FenceGraph.regionOf(farm.graph, 2 * e)
	if r ~= s and toughness(farm, tiers, e, gone) < tier then
		r, s = rootOf(open, r), rootOf(open, s)
		if r ~= s then
			open[r] = s
		end
	end
end

-- Residents that can get out already, or live in the barn itself, keep nothing in place.
export type Resident = { x: number, z: number, tier: number, rec: any? }
function FarmPens.storable(farm: Farm, id: any, residents: { Resident }): ({ any }, { Resident })
	local tiers = tiersOf(farm)
	local gone: { [any]: boolean } = {}
	local kinds: { [number]: { open: Open, homes: { [Resident]: number } } } = {} -- by tier
	for _, one in residents do
		local region = FarmPens.regionAt(farm, one.x, one.z)
		if region == "barn" or FarmPens.strengthAt(farm, one.x, one.z) < one.tier then
			continue
		end
		if not kinds[one.tier] then
			local open: Open = {}
			for e = 1, farm.graph.edgeCount do
				openAcross(farm, tiers, open, e, one.tier, gone)
			end
			kinds[one.tier] = { open = open, homes = {} }
		end
		kinds[one.tier].homes[one] = region :: number
	end

	local _, order = FarmPens.joined(farm.segments, id)
	local out: { any } = {}
	for _, fence in order do
		gone[fence] = true
		local opened: { [number]: Open }, free: { Resident } = {}, {}
		for tier, kind in kinds do
			local open = table.clone(kind.open)
			for _, e in farm.graph.segEdges[fence] or {} do
				openAcross(farm, tiers, open, e, tier, gone)
			end
			local outside = rootOf(open, 0)
			for one, region in kind.homes do
				if rootOf(open, region) == outside then
					table.insert(free, one)
				end
			end
			opened[tier] = open
		end
		if #free == 0 then
			table.insert(out, fence)
			for tier, open in opened do
				kinds[tier].open = open
			end
		elseif fence == id then
			return {}, free
		else
			gone[fence] = nil
		end
	end
	return out, {}
end

-- With `from`, the other end of the fence, the fence keeps its direction where it can.
-- Never in a doorway: beside it.
function FarmPens.snap(barn: Barn, tier: Progression.BarnTier, p: Vector2, reach: number, from: Vector2?): Vector2?
	local q = BarnPen.nearest(barn, tier, p)
	if (q - p).Magnitude > reach then
		return nil
	end
	if from and (p - from).Magnitude > 0.5 then
		local dir = (p - from).Unit
		local least = math.huge
		for _, w in BarnPen.outline(barn, tier) do
			local side = w.b - w.a
			local denom = dir.X * side.Y - dir.Y * side.X
			if math.abs(denom) > 1e-6 then
				local rel = w.a - from
				local t = (rel.X * side.Y - rel.Y * side.X) / denom
				local u = (rel.X * dir.Y - rel.Y * dir.X) / denom
				if t > 0.5 and t < least and u >= 0 and u <= 1 then
					least = t
				end
			end
		end
		local hit = from + dir * math.min(least, 1e4)
		if (hit - p).Magnitude <= reach * 1.5 then
			q = hit
		end
	end
	for _, door in BarnPen.doors(barn, tier) do
		local rel = q - door.centre
		local along = rel:Dot(door.along)
		if math.abs(rel:Dot(door.out)) < 0.05 and math.abs(along) < door.half + DOOR_CLEAR then
			q = door.centre + door.along * (door.half + DOOR_CLEAR) * (if along < 0 then -1 else 1)
		end
	end
	return q
end

return FarmPens
