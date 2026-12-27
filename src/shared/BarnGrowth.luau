--!strict
-- A barn that gets bigger, and all that stands in it and around it. Pure logic on plot-local
-- records { uid, id, x, y, z, yaw, len? }, no instances. Used by PlotService when a barn grows.
--
--   BarnGrowth.plan(items, old, oldTier, new, newTier, half) -> Plan
--       old and new: the saved barn { x, z, yaw } before and after. half: half the size of the
--       land after. Changes nothing.
--   BarnGrowth.repair(items, barn, tier, half) -> Plan?
--       For a farm whose barn grew before things went along: takes out what the barn grew into.
--       Nil when there is nothing. What the barn didn't grow into, and isn't in the way of that,
--       stays where it is.
--   BarnGrowth.sunken(items, barn, tier) -> { [record] = studs }
--       What was left at the height of a smaller barn's loft, and how far up it has to go.
--   Plan.spots  { [uid] = { x, y, z, yaw, len? } } for every thing that stays on the farm
--   Plan.more   { { after: uid, id, x, y, z, yaw, len? } } sections and path tiles that fill up
--               what had to become longer
--   Plan.lost   { uid } what there is no room for
--   Plan.carry(x, z, up) -> x, z   where an animal that lived there lives now
--
-- Every wall takes along what stands on its side: in the barn that keeps its distance to the
-- wall it is nearest to, outside it moves out with the wall. What belongs together moves as one:
-- a pen with all that is in it, things that touch, things on each other, a path. Those are the
-- groups here. A pen at a doorway goes with that doorway.
--
-- A group that can't move as one is taken apart (`loosen`), the biggest pen in it first: the
-- fences of a pen all round the barn are stretched, so that it stays closed. Taking apart never
-- pushes things together, because everything only moves away from the middle of the barn. What
-- still has no place then goes to the nearest free one, or is lost.

local BarnPen = require(script.Parent.BarnPen)
local BarnWalls = require(script.Parent.BarnWalls)
local FarmPens = require(script.Parent.FarmPens)
local FenceGraph = require(script.Parent.FenceGraph)
local PathLayers = require(script.Parent.PathLayers)
local Catalog = require(script.Parent.Config.Catalog)
local Progression = require(script.Parent.Config.Progression)
local Water = require(script.Parent.Config.Water)

local BarnGrowth = {}

local V2 = Vector2.new
local EDGE = 0.25 -- over the edge of the land, as in PlotService
local FENCE = 1.2 -- PlotService.FENCE_DEPTH
local JOIN = 0.15 -- fence ends this close are one corner
local BESIDE = 0.3 -- things this close stand together
local STEP = 0.04 -- higher than this over another thing, it stands on that
local ON = 0.6 -- how far the place to stand on may be above a thing's size
local FLAT = 0.8 -- lower things are never in the way
local MORE = 0.15 -- studs that two things may run into each other more than before
local REACH = 7 -- how far a fence may be made longer to get to its wall again
local LONGEST = Catalog.FENCE_SECTION_LENGTH * 1.2 -- a longer section becomes two
local PATIENCE = 12 -- rounds in which the pens of a group are taken apart one by one
local IN_GRASS = 0.3 -- things lower than this stand on the ground outside; the barn's floor is higher
local SEARCH = 24 -- how far to look for a free place

type Barn = { x: number, z: number, yaw: number }
type Tier = Progression.BarnTier
type Record = { uid: string, id: string, x: number, y: number, z: number, yaw: number, len: number? }
type Spot = { x: number, y: number, z: number, yaw: number, len: number? }
export type Plan = {
	spots: { [string]: Spot },
	more: { { after: string, id: string, x: number, y: number, z: number, yaw: number, len: number? } },
	lost: { string },
	carry: (x: number, z: number, up: boolean?) -> (number, number),
}

-- A rectangle on the ground, and how high the thing on it reaches.
type Box = { p: Vector2, yaw: number, hx: number, hz: number, low: number, high: number }
type End = { p: Vector2, wall: number?, on: Part?, share: number }
type Part = {
	rec: Record,
	box: Box, -- before
	now: Box, -- after
	floor: string, -- "grass", "barn" or "loft"
	path: boolean,
	fence: boolean,
	ends: { End }, -- of a fence
	to: { Vector2 }, -- where those go
	net: number?, -- the fences it is connected with
	home: number?, -- the net round the pen it is in
	still: boolean, -- only when repairing: it stays where it is, whatever happens
	swept: boolean, -- it goes with the walls; when repairing only what the barn grew into does
	stuck: boolean, -- it was in a wall already
	loose: boolean, -- no longer kept with what it touches
	alone: boolean, -- it can't be taken apart further
	group: Group?,
}
-- stretched: the fences of a pen that was taken apart. loose: other things that were.
type Group = { parts: { Part }, stretched: boolean, loose: boolean, alone: boolean, swept: boolean, pin: Vector2?, by: Vector2 }

local function axes(yaw: number): (Vector2, Vector2)
	local c, s = math.cos(yaw), math.sin(yaw)
	return V2(c, -s), V2(s, c)
end

-- How deep two boxes are in each other; negative when they are apart.
local function depth(a: Box, b: Box): number
	local d = b.p - a.p
	local reach = a.hx + a.hz + b.hx + b.hz
	if math.abs(d.X) > reach or math.abs(d.Y) > reach then
		return -1
	end
	local ax, az = axes(a.yaw)
	local bx, bz = axes(b.yaw)
	local least = math.huge
	for _, n in { ax, az, bx, bz } do
		local span = a.hx * math.abs(ax:Dot(n)) + a.hz * math.abs(az:Dot(n)) + b.hx * math.abs(bx:Dot(n)) + b.hz * math.abs(bz:Dot(n))
		least = math.min(least, span - math.abs(d:Dot(n)))
		if least < -1 then
			return least
		end
	end
	return least
end

local function sameHeight(a: Box, b: Box, slack: number): boolean
	return math.min(a.high, b.high) - math.max(a.low, b.low) > slack
end

local function closest(p: Vector2, a: Vector2, b: Vector2): (Vector2, number)
	local ab = b - a
	local share = math.clamp((p - a):Dot(ab) / math.max(ab:Dot(ab), 1e-9), 0, 1)
	return a + ab * share, share
end

local function crosses(a: Vector2, b: Vector2, c: Vector2, d: Vector2): boolean
	local function side(p: Vector2, q: Vector2, r: Vector2): number
		return (q - p):Cross(r - p)
	end
	return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0
end

-- How far something from `low` to `high` goes when a wall at `half` on both sides moves out by
-- `grow`: all the way at the wall or behind it, and less the nearer it is to the middle.
local function slide(low: number, high: number, half: number, grow: number): number
	local left, right = math.max(low + half, 0), math.max(half - high, 0)
	return if left + right < 1e-6 then 0 else grow * (left - right) / (left + right)
end

-- The stairs and the well, measured from the middle of the building (Models/Barn.luau).
type Fixture = { floor: string, box: Box }
local function fixtures(tier: Tier): { Fixture }
	local W, D, G = tier.width, tier.depth, tier.groundHeight
	local wide = if tier.tier <= 5 then 4.6 else 5.6
	local top = D / 2 - 5
	local bottom = top - (G - 0.4) * 1.4
	local x = -W / 2 + 1 + wide / 2
	local function flight(floor: string, from: number, low: number, high: number): Fixture
		return { floor = floor, box = { p = V2(x, (from + top) / 2), yaw = 0, hx = wide / 2, hz = (top - from) / 2, low = low, high = high } }
	end
	local side: BarnPen.Door = BarnPen.doors({ x = 0, z = 0, yaw = 0 }, tier)[3]
	local at = Water.wellPosition(W / 2, side.centre.Y, side.half * 2)
	return {
		flight("barn", bottom, 0, G - 1),
		flight("loft", bottom + (top - bottom) * 0.3, -math.huge, math.huge),
		{ floor = "grass", box = { p = V2(at.X, at.Z), yaw = 0, hx = Water.WELL_SIZE.X / 2, hz = Water.WELL_SIZE.Z / 2, low = 0, high = Water.WELL_SIZE.Y } },
	}
end

-- Did the barn grow over this? What players put in the barn stands on its floor.
local function overgrown(barn: Barn, tier: Tier, rec: Record): boolean
	if rec.y >= IN_GRASS or PathLayers.isPath(rec.id) then
		return false
	elseif BarnWalls.blocks(barn, tier, rec) then
		return true
	end
	local p = V2(rec.x, rec.z)
	return BarnPen.covers(barn, tier, p.X, p.Y) and (BarnPen.nearest(barn, tier, p) - p).Magnitude > 0.05
end

function BarnGrowth.repair(items: { Record }, barn: Barn, tier: Tier, half: number): Plan?
	local found: { Record } = {}
	for _, rec in items do
		if overgrown(barn, tier, rec) then
			table.insert(found, rec)
		end
	end
	if #found == 0 then
		return nil
	end
	-- As if it grew now, from the biggest barn that all of them were outside of. It grew from
	-- its middle.
	local from, least = tier, math.huge
	for t = tier.tier - 1, 1, -1 do
		local count = 0
		for _, rec in found do
			count += if overgrown(barn, Progression.BARN_TIERS[t], rec) then 1 else 0
		end
		if count < least then
			from, least = Progression.BARN_TIERS[t], count
		end
	end
	return BarnGrowth.plan(items, barn, from, barn, tier, half, true)
end

function BarnGrowth.sunken(items: { Record }, barn: Barn, tier: Tier): { [Record]: number }
	local PATH = 0.16 -- PathLayers: the surface of a path
	local G = tier.groundHeight
	local function on(y: number, height: number): boolean
		return math.abs(y - height) < 0.02 or math.abs(y - height - PATH) < 0.02
	end
	local list: { Record } = {}
	for _, rec in items do
		local at = BarnPen.toBuilding(barn, tier, rec.x, rec.z)
		if not rec.len and rec.y > Progression.BARN_TIERS[1].groundHeight - 0.02 and math.abs(at.X) < tier.width / 2 and math.abs(at.Y) < tier.depth / 2 then
			table.insert(list, rec)
		end
	end
	table.sort(list, function(a, b)
		return a.y < b.y
	end)
	local up: { [Record]: number } = {}
	for i, rec in list do
		local fine = on(rec.y, G)
		-- It may stand on something that has to go up.
		for j = i - 1, 1, -1 do
			local under = list[j]
			local size = (Catalog.get(under.id) :: any).size
			local over = rec.y - under.y
			if not up[rec] and up[under] and (if fine then on(over, size.Y) else over > STEP and over < size.Y + ON) then
				local ax, az = axes(under.yaw)
				local d = V2(rec.x - under.x, rec.z - under.z)
				if math.abs(d:Dot(ax)) <= size.X / 2 and math.abs(d:Dot(az)) <= size.Z / 2 then
					up[rec] = up[under]
				end
			end
		end
		for t = 1, tier.tier - 1 do
			local height = Progression.BARN_TIERS[t].groundHeight
			if not up[rec] and not fine and height < G and on(rec.y, height) then
				up[rec] = G - height
			end
		end
	end
	return up
end

function BarnGrowth.plan(items: { Record }, old: Barn, oldTier: Tier, new: Barn, newTier: Tier, half: number, repair: boolean?): Plan
	local growX, growZ = (newTier.width - oldTier.width) / 2, (newTier.depth - oldTier.depth) / 2
	local growY = newTier.groundHeight - oldTier.groundHeight
	local middle = BarnPen.centre(old, oldTier)

	-- From studs along the building's sides, measured from its middle, to studs on the plot.
	local function shift(d: Vector2): Vector2
		return BarnPen.fromBuilding(new, newTier, d) - middle
	end

	-- Too far from the building to have anything to do with its walls. Most things are.
	local function far(barn: Barn, tier: Tier, box: Box): boolean
		local at = BarnPen.toBuilding(barn, tier, box.p.X, box.p.Y)
		local reach = box.hx + box.hz + FarmPens.LINK
		return math.abs(at.X) > tier.width / 2 + reach or math.abs(at.Y) > tier.depth / 2 + reach
	end

	local function floorAt(barn: Barn, tier: Tier, p: Vector2, y: number): string
		local at = BarnPen.toBuilding(barn, tier, p.X, p.Y)
		if y >= tier.groundHeight - 1 then
			return if math.abs(at.X) <= tier.width / 2 and math.abs(at.Y) <= tier.depth / 2 then "loft" else "grass"
		end
		return if BarnPen.within(tier, at, 0) then "barn" else "grass"
	end

	-- How far something goes that takes up this much room, if nothing holds it.
	local function away(low: Vector2, high: Vector2, inside: boolean): Vector2
		local wall = if inside then BarnPen.WALL else 0
		return V2(slide(low.X, high.X, oldTier.width / 2 - wall, growX), slide(low.Y, high.Y, oldTier.depth / 2 - wall, growZ))
	end

	-- The room a box takes up, along the sides of the building.
	local function extent(box: Box): (Vector2, Vector2)
		local p = BarnPen.toBuilding(old, oldTier, box.p.X, box.p.Y)
		local ax, az = axes(box.yaw - old.yaw)
		local r = V2(box.hx * math.abs(ax.X) + box.hz * math.abs(az.X), box.hx * math.abs(ax.Y) + box.hz * math.abs(az.Y))
		return p - r, p + r
	end

	-- How far the box sticks out over the edge of the land.
	local function over(box: Box): number
		local ax, az = axes(box.yaw)
		return math.max(
			math.abs(box.p.X) + box.hx * math.abs(ax.X) + box.hz * math.abs(az.X),
			math.abs(box.p.Y) + box.hx * math.abs(ax.Y) + box.hz * math.abs(az.Y)
		) - half - EDGE
	end

	---------------------------------------------------------------------------
	-- What there is
	---------------------------------------------------------------------------
	local parts: { Part } = {}
	local fences: { Part } = {}
	local byUid: { [string]: Part } = {}
	for _, rec in items do
		local item: any = Catalog.get(rec.id)
		local fence = item.category == "Fence"
		local length = rec.len or item.size.X
		local box: Box = {
			p = V2(rec.x, rec.z),
			yaw = rec.yaw,
			hx = (if fence then length else item.size.X) / 2,
			hz = (if fence then FENCE else item.size.Z) / 2,
			low = rec.y,
			high = rec.y + item.size.Y,
		}
		local distant = far(old, oldTier, box)
		local floor = if distant then "grass" else floorAt(old, oldTier, box.p, rec.y)
		local swept = not repair or overgrown(new, newTier, rec)
		local still = not swept and (PathLayers.isPath(rec.id) or floorAt(new, newTier, box.p, rec.y) ~= "grass")
		local part: Part = {
			rec = rec,
			box = box,
			now = table.clone(box),
			floor = floor,
			path = PathLayers.isPath(rec.id),
			fence = fence,
			ends = {},
			to = {},
			net = nil,
			home = nil,
			still = still,
			swept = swept,
			stuck = not repair and not distant and BarnWalls.blocks(old, oldTier, rec),
			loose = false,
			alone = false,
			group = nil,
		}
		if fence then
			if floor ~= "grass" and (BarnPen.nearest(old, oldTier, box.p) - box.p).Magnitude <= 0.05 then
				part.floor = "grass" -- along the wall
			end
			local along = axes(rec.yaw) * (length / 2)
			for _, p in { box.p - along, box.p + along } do
				local wall: number? = nil
				if not distant then
					local q = if part.floor == "grass" then BarnPen.nearest(old, oldTier, p) else BarnWalls.nearestInside(old, oldTier, p)
					local gap = (q - p).Magnitude
					wall = if gap <= FarmPens.LINK then gap else nil
				end
				table.insert(part.ends, { p = p, wall = wall, on = nil, share = 0 })
				table.insert(part.to, p)
			end
			if part.ends[1].wall and part.ends[2].wall then
				part.ends[1].wall, part.ends[2].wall = nil, nil -- it runs along the wall, it doesn't end there
			end
			if not still then
				table.insert(fences, part)
			end
		end
		byUid[rec.uid] = part
		table.insert(parts, part)
	end

	-- Which cells of a grid a box is in, so that only things near each other are compared.
	local CELL = 16
	local function pairsNear(list: { Part }, now: boolean, pad: number, visit: (Part, Part) -> ())
		local cells: { [number]: { number } } = {}
		local seen: { [number]: boolean } = {}
		for i, part in list do
			local box = if now then part.now else part.box
			local ax, az = axes(box.yaw)
			local rx = box.hx * math.abs(ax.X) + box.hz * math.abs(az.X) + pad
			local rz = box.hx * math.abs(ax.Y) + box.hz * math.abs(az.Y) + pad
			for cx = math.floor((box.p.X - rx) / CELL), math.floor((box.p.X + rx) / CELL) do
				for cz = math.floor((box.p.Y - rz) / CELL), math.floor((box.p.Y + rz) / CELL) do
					local key = cx * 4096 + cz
					local cell = cells[key]
					if not cell then
						cell = {}
						cells[key] = cell
					end
					for _, j in cell do
						local pair = j * 65536 + i
						if not seen[pair] then
							seen[pair] = true
							visit(list[j], part)
						end
					end
					table.insert(cell, i)
				end
			end
		end
	end

	-- What belongs together, whatever else is taken apart: touching (things side by side, and
	-- tiles of a path) and stacks (one on the other).
	local touching: { { Part } } = {}
	local stacks: { { Part } } = {}
	local fenceLinks: { { Part } } = {}
	pairsNear(parts, false, BESIDE, function(a, b)
		if a.still or b.still then
			return
		elseif a.floor ~= b.floor and not (a.path and b.path) then
			return
		elseif a.fence and b.fence then
			local linked = crosses(a.ends[1].p, a.ends[2].p, b.ends[1].p, b.ends[2].p)
			for _, pair in { { a, b }, { b, a } } do
				for _, e in pair[1].ends do
					local q, share = closest(e.p, pair[2].ends[1].p, pair[2].ends[2].p)
					if (q - e.p).Magnitude <= JOIN then
						linked = true
						local length = pair[2].box.hx * 2
						if share * length > JOIN and (1 - share) * length > JOIN then
							e.on, e.share = pair[2], share
						end
					end
				end
			end
			if linked then
				table.insert(fenceLinks, { a, b })
			end
		elseif a.path or b.path then
			if a.path and b.path and a.floor == b.floor and PathLayers.touches(a.rec, b.rec) then
				table.insert(touching, { a, b })
			end
		else
			local top, under = a, b
			if top.box.low < under.box.low then
				top, under = b, a
			end
			local up = top.box.low - under.box.low
			local spot: Box = { p = top.box.p, yaw = under.box.yaw, hx = 0, hz = 0, low = 0, high = 0 }
			if not a.fence and not b.fence and up > STEP and up < under.box.high - under.box.low + ON and depth(under.box, spot) > -0.01 then
				table.insert(stacks, { a, b })
			elseif depth(a.box, b.box) > -BESIDE and sameHeight(a.box, b.box, -ON) then
				table.insert(touching, { a, b })
			end
		end
	end)

	local leader: { [Part]: Part } = {}
	local function find(part: Part): Part
		while leader[part] do
			part = leader[part]
		end
		return part
	end
	local function join(a: Part, b: Part)
		local x, y = find(a), find(b)
		if x ~= y then
			leader[x] = y
		end
	end

	type Net = { parts: { Part }, size: number, loose: boolean, pin: Vector2? }
	local nets: { Net } = {}
	for _, link in fenceLinks do
		join(link[1], link[2])
	end
	do
		local known: { [Part]: number } = {}
		for _, part in fences do
			local first = find(part)
			local net = known[first]
			if not net then
				table.insert(nets, { parts = {}, size = 0, loose = false, pin = nil })
				net = #nets
				known[first] = net
			end
			part.net = net
			table.insert(nets[net :: number].parts, part)
		end
	end
	for _, net in nets do
		local low, high = V2(math.huge, math.huge), V2(-math.huge, -math.huge)
		for _, part in net.parts do
			for _, e in part.ends do
				low, high = low:Min(e.p), high:Max(e.p)
			end
		end
		net.size = (high - low).Magnitude
	end

	-- Which net goes round the pen at a point: the biggest one that closes it.
	local function segmentsOf(where: (Part) -> (Vector2, Vector2)): { any }
		local out = {}
		for _, part in fences do
			local a, b = where(part)
			table.insert(out, { id = part.rec.uid, a = a, b = b })
		end
		return out
	end
	local farm = FarmPens.build(segmentsOf(function(part)
		return part.ends[1].p, part.ends[2].p
	end), old, oldTier)
	local stalls: any = if #farm.inside > 0 then FenceGraph.build(farm.inside) else nil
	local function netsOf(graph: any): { [number]: number }
		local found: { [number]: number } = {}
		for e = 1, graph.edgeCount do
			local r, s = FenceGraph.regionOf(graph, 2 * e - 1), FenceGraph.regionOf(graph, 2 * e)
			if r ~= s then
				for _, id in graph.edgeIds[e] do
					local part = byUid[id]
					local net = if part then part.net else nil
					for _, face in { r, s } do
						if net and face ~= 0 and face ~= farm.barnFace and (not found[face] or nets[net].size > nets[found[face]].size) then
							found[face] = net
						end
					end
				end
			end
		end
		return found
	end
	local yards = netsOf(farm.graph)
	local rooms = if stalls then netsOf(stalls) else {}
	local function netAt(floor: string, p: Vector2): number?
		if floor == "grass" then
			local face = FenceGraph.faceAt(farm.graph, p.X, p.Y)
			return if face then yards[face] else nil
		elseif floor == "barn" and stalls then
			local face = FenceGraph.faceAt(stalls, p.X, p.Y)
			return if face then rooms[face] else nil
		end
		return nil
	end
	for _, part in parts do
		if not part.fence and not part.still then
			part.home = netAt(part.floor, part.box.p)
		end
	end

	-- A path is in a pen only with all its tiles.
	leader = {}
	for _, link in touching do
		if link[1].path then
			join(link[1], link[2])
		end
	end
	local paved: { [Part]: number } = {} -- 0: not in one pen
	for _, part in parts do
		if part.path then
			local first = find(part)
			local home = part.home or 0
			paved[first] = if paved[first] == nil or paved[first] == home then home else 0
		end
	end
	for _, part in parts do
		if part.path then
			local home = paved[find(part)]
			part.home = if home ~= 0 then home else nil
		end
	end

	-- How far each doorway goes, and the pens and paths that go with it.
	local doorPins: { { part: Part, by: Vector2 } } = {}
	local goes: { [string]: Vector2 } = {}
	do
		local after: { [string]: Vector2 } = {}
		for _, door in BarnPen.doors(new, newTier) do
			after[door.name] = BarnPen.toBuilding(new, newTier, door.centre.X, door.centre.Y)
		end
		for _, door in BarnPen.doors(old, oldTier) do
			local by = after[door.name] - BarnPen.toBuilding(old, oldTier, door.centre.X, door.centre.Y)
			-- With the front wall, not with the back of the porch.
			goes[door.name] = if door.name == "Front" then V2(0, -growZ) else by
			local step: Box = { p = door.centre + door.out * 1.5, yaw = old.yaw, hx = 0.5, hz = 0.5, low = 0, high = 1 }
			for _, part in parts do
				if part.path and part.floor == "grass" and depth(part.box, step) > 0 then
					table.insert(doorPins, { part = part, by = goes[door.name] })
				end
			end
		end
	end
	for _, door in farm.doors do
		local net = nets[yards[door.region] or 0]
		if net then
			if net.pin and (net.pin - goes[door.name]).Magnitude > 0.2 then
				net.loose = true
			end
			net.pin = goes[door.name]
		end
	end

	---------------------------------------------------------------------------
	-- Where a group goes
	---------------------------------------------------------------------------
	-- A fence that ended at the wall ends there again.
	local function backToWall(part: Part, i: number, p: Vector2, other: Vector2): Vector2?
		local e = part.ends[i]
		if not e.wall then
			return p
		end
		if part.floor ~= "grass" then
			local q = BarnWalls.nearestInside(new, newTier, p)
			local gap = (q - p).Magnitude
			return if gap <= e.wall + BESIDE then p elseif gap <= REACH and not BarnWalls.inside(new, newTier, p) then q else nil
		end
		local gap = (BarnPen.nearest(new, newTier, p) - p).Magnitude
		local inDoor = false
		for _, door in BarnPen.doors(new, newTier) do
			local rel = p - door.centre
			inDoor = inDoor or (math.abs(rel:Dot(door.out)) < FarmPens.LINK and math.abs(rel:Dot(door.along)) < door.half)
		end
		if gap <= e.wall + BESIDE and not inDoor then
			return p
		end
		return FarmPens.snap(new, newTier, p, REACH, other)
	end

	local function setFence(part: Part, a: Vector2, b: Vector2)
		part.to = { a, b }
		local way = b - a
		local was = part.ends[2].p - part.ends[1].p
		part.now.p = (a + b) / 2
		part.now.hx = way.Magnitude / 2
		-- Exactly as it was unless it is turned.
		local turned = math.abs(was.Unit:Cross(way.Unit)) > 1e-6 or was:Dot(way) < 0
		part.now.yaw = if turned then math.atan2(-way.Y, way.X) else part.rec.yaw
	end

	-- Puts the fences at `to` of their ends; false if one that ended at the wall can't do that
	-- now, or would be no more than a stump.
	local function setFences(list: { Part }, to: (Part, Vector2) -> Vector2): boolean
		local fine = true
		local corners: { { was: Vector2, to: Vector2 } } = {}
		for _, part in list do
			local a, b = to(part, part.ends[1].p), to(part, part.ends[2].p)
			for i, p in { a, b } do
				local q = backToWall(part, i, p, if i == 1 then b else a)
				if not q then
					fine = false
				elseif (q - p).Magnitude > 0.01 then
					table.insert(corners, { was = part.ends[i].p, to = q })
				end
			end
			part.to = { a, b }
		end
		-- The other fences at that corner come along.
		for _, corner in corners do
			for _, part in list do
				for i, e in part.ends do
					if (e.p - corner.was).Magnitude <= JOIN then
						part.to[i] = corner.to
					end
				end
			end
		end
		for _ = 1, 2 do
			for _, part in list do
				for i, e in part.ends do
					if e.on and not e.wall then
						part.to[i] = e.on.to[1]:Lerp(e.on.to[2], e.share)
					end
				end
			end
		end
		for _, part in list do
			setFence(part, part.to[1], part.to[2])
			fine = fine and part.now.hx > part.box.hx * 0.6
		end
		return fine
	end

	local inner = half - FENCE / 2
	local function onLand(p: Vector2, was: Vector2): Vector2
		local x, z = math.max(inner, math.abs(was.X)), math.max(inner, math.abs(was.Y))
		return V2(math.clamp(p.X, -x, x), math.clamp(p.Y, -z, z))
	end

	local function pointGoes(p: Vector2, inside: boolean): Vector2
		local at = BarnPen.toBuilding(old, oldTier, p.X, p.Y)
		return p + shift(away(at, at, inside))
	end

	local function place(group: Group): boolean
		local first = group.parts[1]
		if not group.swept then
			for _, part in group.parts do
				part.now.p, part.now.hx, part.now.yaw = part.box.p, part.box.hx, part.box.yaw
				if part.fence then
					part.to = { part.ends[1].p, part.ends[2].p }
				end
			end
			return true
		end
		if group.stretched then
			setFences(group.parts, function(part, p)
				return onLand(pointGoes(p, part.floor ~= "grass"), p)
			end)
			return true
		end
		local low, high = V2(math.huge, math.huge), V2(-math.huge, -math.huge)
		for _, part in group.parts do
			local a, b = extent(part.box)
			low, high = low:Min(a), high:Max(b)
		end
		local d = group.pin
		if not d then
			d = away(low, high, first.floor ~= "grass")
			if group.loose and first.path then
				-- Whole steps, so that the path has its gaps in one place on each side.
				local function whole(value: number, grow: number): number
					return if math.abs(value) <= grow / 2 then 0 else math.sign(value) * grow
				end
				d = V2(whole(d.X, growX), whole(d.Y, growZ))
			elseif not group.loose then
				d = V2(math.round(d.X), math.round(d.Y)) -- things stay on the grid they were placed on
			end
		end
		local by = shift(d :: Vector2)
		-- Not over the edge of the land.
		local least, most = V2(-math.huge, -math.huge), V2(math.huge, math.huge)
		for _, part in group.parts do
			local ax, az = axes(part.box.yaw)
			local r = V2(part.box.hx * math.abs(ax.X) + part.box.hz * math.abs(az.X), part.box.hx * math.abs(ax.Y) + part.box.hz * math.abs(az.Y))
			local lim = V2(math.max(half, math.abs(part.box.p.X) + r.X), math.max(half, math.abs(part.box.p.Y) + r.Y))
			least, most = least:Max(r - lim - part.box.p), most:Min(lim - r - part.box.p)
		end
		by = V2(math.clamp(by.X, math.min(least.X, 0), math.max(most.X, 0)), math.clamp(by.Y, math.min(least.Y, 0), math.max(most.Y, 0)))
		group.by = by
		local ringed: { Part } = {}
		for _, part in group.parts do
			if part.fence then
				table.insert(ringed, part)
			else
				part.now.p = part.box.p + by
			end
		end
		return setFences(ringed, function(_, p)
			return p + by
		end)
	end

	for _, part in parts do
		if part.floor == "loft" and not part.still then
			part.now.low += growY
			part.now.high += growY
		end
	end

	---------------------------------------------------------------------------
	-- What is wrong with a place
	---------------------------------------------------------------------------
	local house = BarnPen.building(new, newTier)
	local houseBox: Box = { p = V2(house.x, house.z), yaw = house.yaw, hx = house.sx / 2, hz = house.sz / 2, low = 0, high = 0 }
	local houseWas = BarnPen.building(old, oldTier)
	local houseWasBox: Box = { p = V2(houseWas.x, houseWas.z), yaw = houseWas.yaw, hx = houseWas.sx / 2, hz = houseWas.sz / 2, low = 0, high = 0 }

	local function misplaced(part: Part): boolean
		if part.still or not (part.group :: Group).swept then
			return false
		end
		local now = part.now
		if over(now) > 0 and over(now) > over(part.box) + 0.01 then
			return true
		end
		if far(new, newTier, now) then
			return part.floor ~= "grass"
		end
		local floor = floorAt(new, newTier, now.p, now.low)
		if part.path then
			return floor ~= part.floor or (floor == "grass" and depth(now, houseBox) > math.max(depth(part.box, houseWasBox), 0) + BESIDE)
		end
		if part.stuck then
			return false
		end
		if part.fence and floor ~= part.floor and (BarnPen.nearest(new, newTier, now.p) - now.p).Magnitude <= 0.05 then
			floor = "grass"
		end
		return floor ~= part.floor
			or BarnWalls.blocks(new, newTier, { id = part.rec.id, x = now.p.X, y = now.low, z = now.p.Y, yaw = now.yaw, len = if part.fence then now.hx * 2 else nil })
	end

	local wells: { { floor: string, was: Box, now: Box, by: Vector2 } } = {}
	do
		local before, after = fixtures(oldTier), fixtures(newTier)
		local function onPlot(barn: Barn, tier: Tier, box: Box): Box
			local out = table.clone(box)
			out.p, out.yaw = BarnPen.fromBuilding(barn, tier, box.p), barn.yaw
			return out
		end
		for i, fixture in before do
			table.insert(wells, {
				floor = fixture.floor,
				was = onPlot(old, oldTier, fixture.box),
				now = onPlot(new, newTier, after[i].box),
				by = if fixture.floor == "grass" then after[i].box.p - fixture.box.p else V2(-growX, growZ),
			})
		end
	end

	local function runsInto(a: Box, b: Box, wasA: Box, wasB: Box): boolean
		if not sameHeight(a, b, 0.2) then
			return false
		end
		local deep = depth(a, b)
		return deep > MORE and deep > (if sameHeight(wasA, wasB, 0.2) then math.max(depth(wasA, wasB), 0) else 0) + MORE
	end

	local function fixtureHit(part: Part): Vector2?
		if part.path or part.box.high - part.box.low <= FLAT then
			return nil
		end
		for _, it in wells do
			if it.floor == part.floor and runsInto(part.now, it.now, part.box, it.was) then
				return it.by
			end
		end
		return nil
	end

	local function clash(a: Part, b: Part): boolean
		if a.path or b.path or a.still or b.still or a.floor ~= b.floor or (a.fence and b.fence and a.net == b.net) then
			return false
		end
		if a.box.high - a.box.low <= FLAT or b.box.high - b.box.low <= FLAT then
			return false
		end
		return runsInto(a.now, b.now, a.box, b.box)
	end

	---------------------------------------------------------------------------
	-- Groups move, and those that can't are put together or taken apart
	---------------------------------------------------------------------------
	local merged: { { Part } } = {}
	local pinned: { [Part]: Vector2 } = {}

	local function group(): { Group }
		leader = {}
		for _, net in nets do
			if not net.loose then
				for i = 2, #net.parts do
					join(net.parts[1], net.parts[i])
				end
			end
		end
		for _, part in parts do
			local home = if part.home then nets[part.home] else nil
			if home and not home.loose and not part.alone then
				join(part, home.parts[1])
			end
		end
		for _, link in stacks do
			join(link[1], link[2])
		end
		for _, list in { touching, merged } do
			for _, link in list do
				local a, b = link[1], link[2]
				local free = a.loose or b.loose or (a.net and nets[a.net].loose) or (b.net and nets[b.net].loose)
				if not free or (list == merged and not a.alone and not b.alone) then
					join(a, b)
				end
			end
		end
		local found: { [any]: Group } = {}
		local groups: { Group } = {}
		for _, part in parts do
			local net = if part.net then nets[part.net] else nil
			local key: any = if net and net.loose then net else find(part)
			local g = found[key]
			if not g then
				g = { parts = {}, stretched = net ~= nil and net.loose, loose = false, alone = false, swept = false, pin = nil, by = Vector2.zero }
				found[key] = g
				table.insert(groups, g)
			end
			table.insert(g.parts, part)
			part.group = g
			g.loose = g.loose or part.loose
			g.alone = g.alone or part.alone
			g.swept = g.swept or part.swept
			g.pin = g.pin or pinned[part] or (if net then net.pin else nil)
		end
		for _, pin in doorPins do
			local g = pin.part.group :: Group
			if not g.loose and not g.pin then
				g.pin = pin.by
			end
		end
		return groups
	end

	-- The biggest pen first. After a while (a farm that is full of pens in each other) all at once.
	local function loosen(g: Group, all: boolean?)
		local mine: { [Part]: boolean } = {}
		local biggest: Net? = nil
		local kept = false
		for _, part in g.parts do
			mine[part] = true
			part.swept = true
			pinned[part] = nil
			local net = if part.net then nets[part.net] else nil
			if net and not net.loose and (not biggest or net.size > biggest.size) then
				biggest = net
			end
			kept = kept or not part.loose
		end
		for i = #merged, 1, -1 do
			if mine[merged[i][1]] or mine[merged[i][2]] then
				table.remove(merged, i)
			end
		end
		if biggest then
			biggest.loose = true
			for _, part in if all then g.parts else {} do
				if part.net then
					nets[part.net].loose = true
				end
			end
			return
		end
		for _, part in g.parts do
			if not part.fence then
				if kept then
					part.loose = true
				else
					part.alone = true
				end
			end
		end
	end

	local function where(part: Part): (Vector2, Vector2)
		return part.to[1], part.to[2]
	end

	-- What was fine in the round before and hasn't changed isn't looked at again.
	type Known = { count: number, mix: number, g: Group }
	local known: { [Part]: Known } = {}
	local number: { [Part]: number } = {}
	for i, part in parts do
		number[part] = i
	end
	for round = 1, 400 do
		local all = round > PATIENCE
		local again = false
		local before = known
		known = {}
		for _, g in group() do
			local mix = 0
			for _, part in g.parts do
				mix += number[part] * number[part]
			end
			local first = g.parts[1]
			local last = before[first]
			local now: Known = { count = #g.parts, mix = mix, g = g }
			if last and last.count == now.count and last.mix == mix and last.g.pin == g.pin and last.g.loose == g.loose and last.g.alone == g.alone and last.g.swept == g.swept and last.g.stretched == g.stretched then
				g.by = last.g.by
				known[first] = now
				continue
			end
			local fine = place(g)
			if g.alone or g.stretched or not g.swept then
				known[first] = now
				continue
			end
			for _, part in g.parts do
				fine = fine and not misplaced(part)
			end
			local by: Vector2? = nil
			for _, part in g.parts do
				by = by or (if not part.fence or not g.pin then fixtureHit(part) else nil)
			end
			if by and fine and not g.pin and not g.loose and (shift(by) - g.by).Magnitude > 0.01 then
				pinned[g.parts[1]] = by
				again = true
			elseif by or not fine then
				loosen(g, all)
				again = true
			else
				known[first] = now
			end
		end
		if again then
			continue
		end
		local undone: { [Group]: boolean } = {}
		pairsNear(parts, true, 0, function(a, b)
			local g, h = a.group :: Group, b.group :: Group
			if g == h or g.alone or h.alone or (g.stretched and h.stretched) or undone[g] or undone[h] or not clash(a, b) then
				return
			end
			again = true
			if g.stretched or h.stretched or (g.pin and h.pin) then
				local free = if g.stretched then h elseif h.stretched or #g.parts < #h.parts then g else h
				undone[free] = true
				loosen(free, all)
			else
				table.insert(merged, { a, b })
			end
		end)
		if again then
			continue
		end
		-- A pen that was joined to the barn still is.
		local after = FarmPens.build(segmentsOf(where), new, newTier)
		for _, door in farm.doors do
			local net = nets[yards[door.region] or 0]
			if net and not net.loose and (net.parts[1].group :: Group).swept and not after.open[door.name] then
				loosen(net.parts[1].group :: Group)
				again = true
			end
		end
		if not again then
			break
		end
	end

	---------------------------------------------------------------------------
	-- What still has no place
	---------------------------------------------------------------------------
	local lost: { [Part]: boolean } = {}
	for _, part in fences do
		if part.now.hx < 0.5 or misplaced(part) then
			lost[part] = true
		end
	end
	leader = {}
	for _, link in stacks do
		join(link[1], link[2])
	end
	local piles: { [Part]: { Part } } = {}
	local order: { Part } = {}
	for _, part in parts do
		if not part.fence and not part.path then
			local first = find(part)
			if not piles[first] then
				piles[first] = {}
				table.insert(order, first)
			end
			table.insert(piles[first], part)
		end
	end
	local function fits(pile: { Part }, near: { Part }, anywhere: boolean): boolean
		for _, part in pile do
			for _, other in near do
				if (other.now.p - part.now.p).Magnitude > other.now.hx + other.now.hz + part.now.hx + part.now.hz or lost[other] then
					continue
				elseif anywhere and sameHeight(part.now, other.now, 0.2) and depth(part.now, other.now) > 0.05 or clash(part, other) then
					return false
				end
			end
		end
		for _, part in pile do
			if misplaced(part) or fixtureHit(part) then
				return false
			end
		end
		return true
	end
	for _, first in order do
		local pile = piles[first]
		local busy = false
		for _, part in pile do
			busy = busy or part.alone
		end
		if not busy then
			continue
		end
		local near: { Part } = {}
		for _, other in parts do
			local reach = SEARCH + 1 + other.now.hx + other.now.hz
			for _, part in pile do
				if other.floor == part.floor and not other.path and not table.find(pile, other) and (other.now.p - part.now.p).Magnitude < reach + part.now.hx + part.now.hz then
					table.insert(near, other)
					break
				end
			end
		end
		if fits(pile, near, false) then
			continue
		end
		local from: { Vector2 } = {}
		for i, part in pile do
			from[i] = part.now.p
			part.stuck = false
		end
		local function try(d: Vector2): boolean
			for i, part in pile do
				part.now.p = from[i] + d
			end
			if not fits(pile, near, true) then
				return false
			end
			for _, fence in near do
				if fence.fence and not lost[fence] and crosses(from[1], from[1] + d, fence.to[1], fence.to[2]) then
					return false
				end
			end
			return true
		end
		local found = false
		for r = 1, SEARCH do
			for k = 0, 15 do
				local angle = k * math.pi / 8
				if try(V2(math.round(math.cos(angle) * r), math.round(math.sin(angle) * r))) then
					found = true
					break
				end
			end
			if found then
				break
			end
		end
		if not found then
			for i, part in pile do
				part.now.p = from[i]
				lost[part] = true
			end
		end
	end

	---------------------------------------------------------------------------
	-- The answer
	---------------------------------------------------------------------------
	local plan: Plan = { spots = {}, more = {}, lost = {}, carry = nil :: any }
	for _, part in parts do
		local rec, now = part.rec, part.now
		if lost[part] then
			table.insert(plan.lost, rec.uid)
			continue
		end
		if not part.fence then
			plan.spots[rec.uid] = { x = now.p.X, y = now.low, z = now.p.Y, yaw = rec.yaw, len = rec.len }
			continue
		end
		-- A section that became too long is made of more of them.
		local length = now.hx * 2
		local count = if length > LONGEST and length > part.box.hx * 2 + 0.01 then math.ceil(length / Catalog.FENCE_SECTION_LENGTH - 1e-3) else 1
		local along = part.to[2] - part.to[1]
		for i = 1, count do
			local p = part.to[1] + along * ((i - 0.5) / count)
			-- One that only moved keeps its length to the last digit.
			local len = if count == 1 and math.abs(length - part.box.hx * 2) < 1e-6 then rec.len else length / count
			if i == 1 then
				plan.spots[rec.uid] = { x = p.X, y = rec.y, z = p.Y, yaw = now.yaw, len = len }
			else
				table.insert(plan.more, { after = rec.uid, id = rec.id, x = p.X, y = rec.y, z = p.Y, yaw = now.yaw, len = len })
			end
		end
	end

	-- The gaps in a path that was taken apart.
	for _, link in touching do
		local a, b = link[1], link[2]
		if not a.path or a.rec.id ~= b.rec.id or not (a.loose and b.loose) then
			continue
		end
		local apart = (b.now.p - b.box.p) - (a.now.p - a.box.p)
		local side = b.box.p - a.box.p
		if apart.Magnitude < 0.05 or math.min(math.abs(side.X), math.abs(side.Y)) > a.box.hx then
			continue
		end
		local count = math.ceil(apart.Magnitude / (math.min(a.box.hx, a.box.hz) * 2) - 1e-3)
		for i = 1, count do
			local p = a.now.p:Lerp(b.now.p, i / (count + 1))
			local tile = table.clone(a.now)
			tile.p = p
			local free = over(tile) <= 0 and (a.floor ~= "grass" or depth(tile, houseBox) <= BESIDE)
			for _, other in plan.more do
				free = free and not (other.id == a.rec.id and (V2(other.x, other.z) - p).Magnitude < 0.5)
			end
			if free then
				table.insert(plan.more, { after = a.rec.uid, id = a.rec.id, x = p.X, y = a.now.low, z = p.Y, yaw = a.rec.yaw })
			end
		end
	end

	-- What stood on a path comes off it when they went different ways, or goes on another one.
	local was = if repair then newTier else oldTier
	local laid = PathLayers.lay(items, old, was)
	local lies: { any } = {}
	for _, rec in items do
		local spot = plan.spots[rec.uid]
		if spot and PathLayers.isPath(rec.id) then
			table.insert(lies, { uid = rec.uid, id = rec.id, x = spot.x, y = spot.y, z = spot.z, yaw = spot.yaw })
			for i, extra in plan.more do
				if extra.after == rec.uid then
					table.insert(lies, { uid = "+" .. i, id = extra.id, x = extra.x, y = extra.y, z = extra.z, yaw = extra.yaw })
				end
			end
		end
	end
	local lain = PathLayers.lay(lies, new, newTier)
	for _, first in if next(laid) then order else {} do
		if not lost[first] then
			local lowest = first
			for _, part in piles[first] do
				if part.box.low < lowest.box.low then
					lowest = part
				end
			end
			local rec, spot = lowest.rec, plan.spots[lowest.rec.uid]
			local _, on = PathLayers.standsOn(rec, laid, old, was)
			local base = if on then spot.y - (rec.y - on.y) else spot.y
			local y = base
			for _, p in lain do
				local top = p.y + p.lift + PathLayers.LOOKS[p.id].top
				if p.lift >= 0 and math.abs(p.y - base) < STEP and top > y then
					if PathLayers.standsOn({ id = rec.id, x = spot.x, y = top, z = spot.z, yaw = spot.yaw }, { [p.id] = p }, new, newTier) then
						y = top
					end
				end
			end
			-- If it stood in the grass over a path before, it may do that now.
			if not on and y ~= base then
				local _, under = PathLayers.standsOn({ id = rec.id, x = rec.x, y = rec.y + (y - base), z = rec.z, yaw = rec.yaw }, laid, old, was)
				if under then
					y = base
				end
			end
			if math.abs(y - spot.y) > 1e-9 then
				local up = y - spot.y
				for _, part in piles[first] do
					plan.spots[part.rec.uid].y += up
				end
			end
		end
	end

	plan.carry = function(x: number, z: number, up: boolean?): (number, number)
		local p = V2(x, z)
		if repair then
			local net = if up or BarnPen.covers(new, newTier, x, z) then nil else netAt("grass", p)
			if not net or not (nets[net].parts[1].group :: Group).swept then
				return x, z
			end
		end
		local floor = if up then "loft" elseif BarnPen.covers(old, oldTier, x, z) then "barn" else "grass"
		local net = netAt(floor, p)
		local q = onLand(pointGoes(p, floor ~= "grass"), p)
		if net and not nets[net].loose then
			local r = p + (nets[net].parts[1].group :: Group).by
			if BarnPen.covers(new, newTier, r.X, r.Y) == (floor == "barn") then
				q = r
			end
		end
		if up and not BarnPen.upperContains(new, newTier, q.X, q.Y) then
			local r = BarnPen.upperRect(new, newTier)
			q = V2(r.x, r.z)
		end
		return q.X, q.Y
	end
	return plan
end

return BarnGrowth
