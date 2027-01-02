--!strict
-- A closed pen as one thing to move ("Move all" in build mode): its fences and gates and all
-- that stands inside. Pure logic on plot-local records { uid, id, x, y, z, yaw, len? }, used by
-- the server (PlotService, MovePen) and by the preview (client Build/PenMove).
--
--   PenGroup.of(farm, uid) -> Group?, why?   the pen a fence belongs to. farm: FarmPens.build with
--       the records' uids as ids. why: "open", or "barn" for a pen that can't go (it is only
--       closed because the barn is one of its walls)
--   PenGroup.holds(group, x, z) -> is that point in the pen?
--   PenGroup.members(group, records) -> { [uid] = record }   what goes along
--   PenGroup.motion(from, to) -> Motion      from where one thing stands to where it will
--   PenGroup.moved(motion, x, z) -> x, z
--   PenGroup.onLand(rec, half) -> boolean   is all of it on the land?
--   PenGroup.problem(group, records, members, motion, barn, tier, half) -> string?
--       why it can't stand there (half: half the size of the land)
--   PenGroup.heights(members, laid, motion, barn, tier) -> { [uid] = y }
--
-- Pens that share a fence go together, or the one that stays would be open. So does a pen that
-- stands in another one, but not the big one with the small. A path goes along when all of it
-- is in the pen; one that only leads into it stays.
--
-- A barn that grew may stand in a pen, or over one of its fences. When the fences close the pen
-- without the barn, it can still go, and what is in the barn stays there.

local BarnPen = require(script.Parent.BarnPen)
local BarnWalls = require(script.Parent.BarnWalls)
local FarmPens = require(script.Parent.FarmPens)
local FenceGraph = require(script.Parent.FenceGraph)
local PathLayers = require(script.Parent.PathLayers)
local TroughSpace = require(script.Parent.TroughSpace)
local Catalog = require(script.Parent.Config.Catalog)
local Progression = require(script.Parent.Config.Progression)

local PenGroup = {}

PenGroup.WHY = {
	barn = "The barn is one side of this pen, so it can't move all at once. Move or store its fences one by one.",
	open = "Only a closed pen can be moved all at once.",
}

PenGroup.OUTSIDE = "All of it has to be on your land."

local TOLERANCE = 0.05 -- over the edge of the land, as in PlotService
local TOUCH = 0.5 -- studs: something this close to a fence of the pen stands beside it
local FLAT = 0.8 -- lower things are never in the way
local STEP = 0.04 -- higher than this over another thing, it stands on that

type Barn = { x: number, z: number, yaw: number }
type Side = { a: Vector2, b: Vector2 }
export type Record = { uid: string, id: string, x: number, y: number, z: number, yaw: number, len: number? }
export type Group = { farm: FarmPens.Farm, faces: { [number]: boolean }, fences: { [any]: boolean }, sides: { Side }, centre: Vector2, radius: number, keeps: { barn: Barn, tier: Progression.BarnTier, around: boolean }?, below: number? }
-- keeps: the barn that stands in the pen or over its fences. around: all of it is in the pen.
-- below: for a pen in the barn, the height of the loft over it.
export type Motion = { from: Vector2, to: Vector2, turn: number }

local function groupIn(farm: FarmPens.Farm, uid: any): (Group?, string?)
	local graph = farm.graph
	local _, start = FenceGraph.findEnclosureInGraph(graph, uid, farm.barnFace)
	if not start then
		return nil, if FarmPens.ofFence(farm, uid).enclosed then "barn" else "open"
	end
	local group: Group = { farm = farm, faces = { [start] = true }, fences = {}, sides = {}, centre = Vector2.zero, radius = 0 }
	local todo = { start }
	while #todo > 0 do
		local face = table.remove(todo) :: number
		for e = 1, graph.edgeCount do
			local r, s = FenceGraph.regionOf(graph, 2 * e - 1), FenceGraph.regionOf(graph, 2 * e)
			if r == s or (r ~= face and s ~= face) then
				continue
			end
			for _, id in graph.edgeIds[e] do
				if farm.fixed[id] then
					return nil, "barn"
				end
				if group.fences[id] then
					continue
				end
				group.fences[id] = true
				-- The pens that this fence closes too. Not the one that it only stands in.
				for _, own in graph.segEdges[id] do
					for _, half in { 2 * own - 1, 2 * own } do
						local f = graph.heFace[half]
						if graph.faces[f].bounded and not group.faces[f] then
							group.faces[f] = true
							table.insert(todo, f)
						end
					end
				end
			end
		end
	end
	for e = 1, graph.edgeCount do
		local r, s = FenceGraph.regionOf(graph, 2 * e - 1), FenceGraph.regionOf(graph, 2 * e)
		if r ~= s and (group.faces[r] or group.faces[s]) then
			local i, j = graph.edgeA[e], graph.edgeB[e]
			table.insert(group.sides, { a = Vector2.new(graph.xs[i], graph.ys[i]), b = Vector2.new(graph.xs[j], graph.ys[j]) })
		end
	end
	-- A circle round it, to pass over quickly what is far away.
	local low, high = group.sides[1].a, group.sides[1].a
	for _, side in group.sides do
		for _, p in { side.a, side.b } do
			low = Vector2.new(math.min(low.X, p.X), math.min(low.Y, p.Y))
			high = Vector2.new(math.max(high.X, p.X), math.max(high.Y, p.Y))
		end
	end
	group.centre, group.radius = (low + high) / 2, (high - low).Magnitude / 2
	return group, nil
end

local function inFaces(group: Group, x: number, z: number): boolean
	local face = FenceGraph.faceAt(group.farm.graph, x, z)
	return face ~= nil and group.faces[face] == true
end

function PenGroup.holds(group: Group, x: number, z: number): boolean
	local keeps = group.keeps
	return inFaces(group, x, z) and not (keeps and BarnPen.covers(keeps.barn, keeps.tier, x, z))
end

function PenGroup.of(farm: FarmPens.Farm, uid: any): (Group?, string?)
	local group, why = groupIn(farm, uid)
	local barn, tier = farm.barn, farm.tier
	if group or not barn or not tier then
		return group, why
	end
	-- Is it closed without the barn?
	local alone = groupIn(FarmPens.build(farm.segments), uid)
	if not alone then
		return nil, why
	end
	local around = true
	for _, corner in BarnPen.outline(barn, tier) do
		around = around and inFaces(alone, corner.a.X, corner.a.Y)
	end
	-- One that is all in the barn takes along what is in it.
	local within = true
	for _, side in alone.sides do
		within = within and BarnPen.covers(barn, tier, side.a.X, side.a.Y) and BarnPen.covers(barn, tier, side.b.X, side.b.Y)
	end
	if within then
		alone.below = tier.groundHeight - 1
	else
		alone.keeps = { barn = barn, tier = tier, around = around }
	end
	return alone, nil
end

local function gapTo(side: Side, p: Vector2): number
	local ab = side.b - side.a
	return (side.a + ab * math.clamp((p - side.a):Dot(ab) / math.max(ab:Dot(ab), 1e-9), 0, 1) - p).Magnitude
end

-- In the pen, and not just at its fence.
local function deepIn(group: Group, p: Vector2): boolean
	if not inFaces(group, p.X, p.Y) then
		return false
	end
	for _, side in group.sides do
		if gapTo(side, p) < TOUCH then
			return false
		end
	end
	return true
end

local function sizeOf(rec: Record): Vector3
	return (Catalog.get(rec.id) :: any).size
end

-- A point of a thing: `along` and `across` in studs from its middle.
local function spotOn(rec: Record, along: number, across: number): Vector2
	local c, s = math.cos(rec.yaw), math.sin(rec.yaw)
	return Vector2.new(rec.x + along * c + across * s, rec.z - along * s + across * c)
end

-- Is (x, z) on that thing, `shrink` studs in from its edge?
local function isOn(rec: Record, x: number, z: number, shrink: number): boolean
	local size = sizeOf(rec)
	local c, s = math.cos(rec.yaw), math.sin(rec.yaw)
	local dx, dz = x - rec.x, z - rec.z
	return math.abs(dx * c - dz * s) <= size.X / 2 - shrink and math.abs(dx * s + dz * c) <= size.Z / 2 - shrink
end

function PenGroup.members(group: Group, records: { [any]: Record }): { [string]: Record }
	local members: { [string]: Record } = {}
	for _, rec in records do
		local goes
		if group.fences[rec.uid] then
			goes = true
		elseif PathLayers.isPath(rec.id) then
			goes = PenGroup.holds(group, rec.x, rec.z)
			local size = sizeOf(rec)
			for _, corner in { { -1, -1 }, { -1, 1 }, { 1, -1 }, { 1, 1 } } do
				local p = spotOn(rec, corner[1] * (size.X / 2 - TOUCH), corner[2] * (size.Z / 2 - TOUCH))
				goes = goes and PenGroup.holds(group, p.X, p.Y)
			end
		else
			goes = PenGroup.holds(group, rec.x, rec.z)
		end
		if goes and rec.y < (group.below or math.huge) then
			members[rec.uid] = rec
		end
	end
	return members
end

function PenGroup.motion(from: { x: number, z: number, yaw: number }, to: { x: number, z: number, yaw: number }): Motion
	local turn = to.yaw - from.yaw
	-- Whole degrees stay whole, however often it is turned.
	local degrees = math.round(math.deg(turn))
	if math.abs(math.deg(turn) - degrees) < 0.01 then
		turn = math.rad(degrees)
	end
	return { from = Vector2.new(from.x, from.z), to = Vector2.new(to.x, to.z), turn = turn }
end

function PenGroup.moved(motion: Motion, x: number, z: number): (number, number)
	local c, s = math.cos(motion.turn), math.sin(motion.turn)
	local dx, dz = x - motion.from.X, z - motion.from.Y
	return motion.to.X + dx * c + dz * s, motion.to.Y - dx * s + dz * c
end

local function turned(motion: Motion, rec: Record): Record
	local x, z = PenGroup.moved(motion, rec.x, rec.z)
	return { uid = rec.uid, id = rec.id, x = x, y = rec.y, z = z, yaw = rec.yaw + motion.turn, len = rec.len }
end

function PenGroup.onLand(rec: Record, half: number): boolean
	local size, limit = sizeOf(rec), half + TOLERANCE
	local c, s = math.abs(math.cos(rec.yaw)), math.abs(math.sin(rec.yaw))
	local sx, sz = rec.len or size.X, size.Z
	return math.abs(rec.x) + (c * sx + s * sz) / 2 <= limit and math.abs(rec.z) + (s * sx + c * sz) / 2 <= limit
end

function PenGroup.problem(group: Group, records: { [any]: Record }, members: { [string]: Record }, motion: Motion, barn: Barn?, tier: Progression.BarnTier, half: number): string?
	for _, rec in members do
		local to = turned(motion, rec)
		if not PenGroup.onLand(to, half) then
			return PenGroup.OUTSIDE
		end
		if BarnWalls.blocks(barn, tier, to) or (barn and rec.len and BarnPen.covers(barn, tier, to.x, to.z)) then
			return BarnWalls.MESSAGE
		end
		-- A trough at a fence of the pen may stick out of it.
		if TroughSpace.blocks(to, records, members) then
			return TroughSpace.MESSAGE
		end
	end

	-- What stays is looked at from the pen: moved back by as much.
	local back: Motion = { from = motion.to, to = motion.from, turn = -motion.turn }
	if barn then
		local centre = BarnPen.centre(barn, tier)
		local around = group.keeps ~= nil and group.keeps.around
		if not around and inFaces(group, PenGroup.moved(back, centre.X, centre.Y)) then
			return BarnWalls.MESSAGE
		end
	end
	for _, other in records do
		if members[other.uid] or PathLayers.isPath(other.id) then
			continue
		end
		if group.keeps and BarnPen.covers(group.keeps.barn, group.keeps.tier, other.x, other.z) then
			continue -- in the barn, where the fences can't go
		end
		local rec, size = turned(back, other), sizeOf(other)
		local reach = group.radius + (if rec.len then rec.len else math.sqrt(size.X ^ 2 + size.Z ^ 2)) / 2
		if (Vector2.new(rec.x, rec.z) - group.centre).Magnitude > reach then
			continue
		end
		if rec.len then
			local count = math.max(math.ceil(rec.len), 1)
			for i = 0, count do
				if deepIn(group, spotOn(rec, (i / count - 0.5) * rec.len, 0)) then
					return "Another fence is in the way."
				end
			end
		elseif size.Y > FLAT then
			local hit = false
			for along = -1, 1 do
				for across = -1, 1 do
					hit = hit or deepIn(group, spotOn(rec, along * size.X / 2, across * size.Z / 2))
				end
			end
			for _, side in if hit then {} else group.sides do
				local ab = side.b - side.a
				local count = math.max(math.ceil(ab.Magnitude), 1)
				for i = 0, count do
					local p = side.a + ab * (i / count)
					hit = hit or isOn(rec, p.X, p.Y, TOUCH)
				end
			end
			if hit then
				return string.format("%s is in the way.", (Catalog.get(other.id) :: any).name)
			end
		end
	end
	return nil
end

-- Things that stood on a path which stays come down to the ground, and those that come to
-- stand on a path that is there already go up on it, each with what stands on it. What stands
-- on a path of the pen is not looked at. laid: PathLayers' answer from before the move.
function PenGroup.heights(members: { [string]: Record }, laid: { [string]: PathLayers.Laid }, motion: Motion, barn: Barn?, tier: Progression.BarnTier): { [string]: number }
	local order: { Record } = {}
	for _, rec in members do
		if not rec.len and not PathLayers.isPath(rec.id) then
			table.insert(order, rec)
		end
	end
	table.sort(order, function(a, b)
		return if a.y ~= b.y then a.y < b.y else a.uid < b.uid
	end)
	local heights: { [string]: number } = {}
	for i, rec in order do
		heights[rec.uid] = rec.y
		local on, path = PathLayers.standsOn(rec, laid, barn, tier)
		if on and members[on] then
			continue
		end
		local carrier: Record? = nil
		for j = i - 1, 1, -1 do
			local other = order[j]
			local up = rec.y - other.y
			if not on and up > STEP and up < sizeOf(other).Y + 0.6 and isOn(other, rec.x, rec.z, 0) then
				carrier = other
				break
			end
		end
		if carrier then
			heights[rec.uid] = rec.y + heights[carrier.uid] - carrier.y
			continue
		end
		local ground = if path then path.y else rec.y
		local best = ground
		if math.abs(ground) < STEP then
			local to = turned(motion, rec)
			for uid, p in laid do
				if not members[uid] then
					to.y = p.y + p.lift + PathLayers.LOOKS[p.id].top
					if to.y > best and PathLayers.standsOn(to, { [uid] = p }, barn, tier) then
						best = to.y
					end
				end
			end
		end
		heights[rec.uid] = best
	end
	return heights
end

return PenGroup
