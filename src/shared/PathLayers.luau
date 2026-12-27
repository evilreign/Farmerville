--!strict
-- How paths lie on each other. Pure logic on saved records { id, x, y, z, yaw }, no instances.
--
-- Every path is drawn with a pattern that repeats every 4 studs, the grid of build mode. So two
-- paths of one kind that overlap on the grid show the same picture in the same place, and stay
-- level. Any others would flicker where they meet: those get thin layers, the newest on top.
--
--   PathLayers.isPath(id)
--   PathLayers.lifts(paths)        studs to raise each one, given from the oldest to the newest.
--                                What carries on one pattern is one path, as new as its last tile
--   PathLayers.ground(rec, items, barn, tier)  what a path stands on, not counting other paths
--   PathLayers.fromOldTiles(items, barn, tier) lowers a farm laid with the thick tiles from before
--
-- `barn` and `tier` are the farm's barn (see BarnPen). Its floor is higher than the grass, so a
-- tile in the barn is never brought level with one outside.

local BarnPen = require(script.Parent.BarnPen)
local Catalog = require(script.Parent.Config.Catalog)

local PathLayers = {}

export type Record = { id: string, x: number, y: number, z: number, yaw: number }

-- The models reach 0.55 studs into the ground (DEPTH in assets/animation/decor_paths.py), so
-- raised by less than that they still show no gap underneath.
PathLayers.MAX_LIFT = 0.47

local CELL = 4 -- studs after which a pattern repeats
local GAP = 0.008 -- studs between the highest point of one layer and the lowest of the next
local TOUCH = 0.05 -- edges closer than this lie side by side
local FAR = 23 -- studs between the middles of two paths that can't touch
local SAME_FLOOR = 1 -- studs of height within which two paths are on the same floor
local QUARTER, HALF = math.pi / 2, math.pi

-- The lowest and highest surface of each path (assets/blender/paths.py), and the turn after
-- which its pattern is the same again; without one it never matches another tile, because it
-- moves. `over`: its scales rise, so it lies on top of whatever else is there.
type Look = { low: number, top: number, turn: number?, like: string?, over: boolean? }
local LOOKS: { [string]: Look } = {
	path_dirt = { low = 0.12, top = 0.15, turn = QUARTER },
	land_path_gravel = { low = 0.13, top = 0.16, turn = QUARTER },
	land_gravel_yard = { low = 0.13, top = 0.16, turn = QUARTER, like = "land_path_gravel" },
	land_path_cobble = { low = 0.1, top = 0.18, turn = QUARTER },
	land_path_flagstone = { low = 0.1, top = 0.18, turn = QUARTER },
	land_path_boardwalk = { low = 0.12, top = 0.185, turn = HALF },
	path_brick = { low = 0.12, top = 0.18, turn = HALF },
	path_log = { low = 0.1, top = 0.185, turn = QUARTER },
	path_mosaic = { low = 0.12, top = 0.18, turn = QUARTER },
	path_brook = { low = 0.1, top = 0.3, turn = QUARTER },
	path_cogs = { low = 0.1, top = 0.2 },
	path_dragon = { low = 0.105, top = 0.27, over = true },
}
PathLayers.LOOKS = LOOKS

function PathLayers.isPath(id: string): boolean
	return LOOKS[id] ~= nil
end

local function kind(id: string): string
	return LOOKS[id].like or id
end

-- `b` seen from the middle of `a`, in a's own directions.
local function offset(a: Record, b: Record): (number, number)
	local dx, dz = b.x - a.x, b.z - a.z
	local c, s = math.cos(a.yaw), math.sin(a.yaw)
	return dx * c - dz * s, dx * s + dz * c
end

local function overlaps(a: Record, b: Record): boolean
	local sa, sb = (Catalog.get(a.id) :: any).size, (Catalog.get(b.id) :: any).size
	local c, s = math.abs(math.cos(a.yaw - b.yaw)), math.abs(math.sin(a.yaw - b.yaw))
	-- Is there a line between them along a side of `a`, or of `b`?
	local x, z = offset(a, b)
	if math.abs(x) > (sa.X + c * sb.X + s * sb.Z) / 2 - TOUCH or math.abs(z) > (sa.Z + s * sb.X + c * sb.Z) / 2 - TOUCH then
		return false
	end
	x, z = offset(b, a)
	return math.abs(x) <= (sb.X + c * sa.X + s * sa.Z) / 2 - TOUCH and math.abs(z) <= (sb.Z + s * sa.X + c * sa.Z) / 2 - TOUCH
end

local function near(value: number, step: number, slack: number): boolean
	return math.abs(value - math.round(value / step) * step) < slack
end

-- Do the patterns of two overlapping paths fall on each other?
local function matches(a: Record, b: Record): boolean
	local turn = LOOKS[a.id].turn
	if not turn or kind(a.id) ~= kind(b.id) or not near(a.yaw - b.yaw, turn, 0.002) then
		return false
	end
	local x, z = offset(a, b)
	return near(x, CELL, 0.01) and near(z, CELL, 0.01)
end
PathLayers.overlaps, PathLayers.matches = overlaps, matches

type Under = { low: number, top: number }

-- The lowest place from `lift` up that is clear of everything in `under`.
local function clear(look: Look, lift: number, under: { Under }): number
	local moved = true
	while moved do
		moved = false
		for _, u in under do
			if lift + look.low < u.top + GAP - 1e-6 and lift + look.top > u.low - GAP + 1e-6 then
				lift = u.top + GAP - look.low
				moved = true
			end
		end
	end
	return lift
end

-- Is a's pattern carried on by `b`, overlapping it or side by side?
local function continues(a: Record, b: Record): boolean
	if a.y ~= b.y or not matches(a, b) then
		return false
	end
	local x, z = offset(a, b)
	local reach = ((Catalog.get(a.id) :: any).size.X + (Catalog.get(b.id) :: any).size.X) / 2 + TOUCH
	x, z = math.abs(x), math.abs(z)
	return x < reach and z < reach and not (x > reach - 2 * TOUCH and z > reach - 2 * TOUCH)
end

function PathLayers.lifts(paths: { Record }): { number }
	-- Who touches whom, and which ones carry on each other's pattern: those lie level, as one path.
	local group: { number } = {}
	for i in paths do
		group[i] = i
	end
	local function first(i: number): number
		while group[i] ~= i do
			group[i] = group[group[i]]
			i = group[i]
		end
		return i
	end
	local meets: { { number } } = {}
	for i, p in paths do
		meets[i] = {}
		for j = 1, i - 1 do
			local q = paths[j]
			if math.abs(q.x - p.x) < FAR and math.abs(q.z - p.z) < FAR and math.abs(q.y - p.y) < SAME_FLOOR then
				if continues(p, q) then
					group[first(i)] = first(j)
				elseif overlaps(p, q) then
					table.insert(meets[i], j)
					table.insert(meets[j], i)
				end
			end
		end
	end

	-- A path is as new as its last tile.
	local members: { [number]: { number } } = {}
	local order = {}
	for i = #paths, 1, -1 do
		local g = first(i)
		if not members[g] then
			members[g] = {}
			table.insert(order, 1, g)
		end
		table.insert(members[g], i)
	end
	local sorted = {}
	for _, over in { false, true } do
		for _, g in order do
			if (LOOKS[paths[g].id].over == true) == over then
				table.insert(sorted, g)
			end
		end
	end

	local lifts: { number } = table.create(#paths, 0)
	local done: { [number]: boolean } = {}
	for n, g in sorted do
		local look = LOOKS[paths[g].id]
		local under: { Under } = {}
		local above = 0
		for _, i in members[g] do
			for _, j in meets[i] do
				if done[j] then
					local other = LOOKS[paths[j].id]
					local lift = lifts[j] + paths[j].y - paths[i].y
					local top = lift + other.top
					table.insert(under, { low = lift + other.low, top = top })
					if kind(paths[j].id) ~= kind(paths[i].id) then
						above = math.max(above, top + GAP - look.low)
					end
				end
			end
		end
		-- On top of every other kind; next to its own kind just out of the way.
		local lift = clear(look, above, under)
		if lift > PathLayers.MAX_LIFT then
			-- A tall heap: slip into the lowest gap instead, or stay just under the limit.
			lift = clear(look, 0, under)
			if lift > PathLayers.MAX_LIFT then
				lift = PathLayers.MAX_LIFT - (n % 8) * GAP
			end
		end
		for _, i in members[g] do
			lifts[i] = lift
			done[i] = true
		end
	end
	return lifts
end

-- Which floor something stands on.
local function floorOf(x: number, y: number, z: number, barn: any, tier: any): string
	if barn and tier then
		if y >= tier.groundHeight - 1 then
			return "loft"
		elseif BarnPen.contains(barn, tier, x, z) then
			return "barn"
		end
	end
	return "grass"
end

function PathLayers.ground(rec: Record, items: { any }, barn: any, tier: any): number
	local y = rec.y
	if PathLayers.isPath(rec.id) then
		local floor = floorOf(rec.x, rec.y, rec.z, barn, tier)
		for _, other in items do
			if
				other ~= rec
				and PathLayers.isPath(other.id)
				and other.y < y
				and rec.y - other.y < SAME_FLOOR
				and floorOf(other.x, other.y, other.z, barn, tier) == floor
				and overlaps(rec, other)
			then
				y = other.y
			end
		end
	end
	return y
end

-- The lowest and highest surface of the tiles from before.
local OLD_TOPS: { [string]: { number } } = {
	path_dirt = { 0.136, 0.377 },
	land_path_gravel = { 0.222, 0.3 },
	land_gravel_yard = { 0.222, 0.3 },
	land_path_cobble = { 0.2, 0.38 },
	land_path_flagstone = { 0.22, 0.36 },
	land_path_boardwalk = { 0.774, 0.785 },
	path_brick = { 0.24, 0.36 },
	path_log = { 0.2, 0.399 },
	path_mosaic = { 0.27, 0.36 },
	path_brook = { 0.08, 0.4 },
	path_cogs = { 0.07, 0.4 },
	path_dragon = { 0.06, 0.395 },
}
local STEP = 0.04 -- something this much higher than another may stand on it
local TILE_SLACK = 0.1 -- how far the top of an old tile may be above its size in the catalog
local ITEM_SLACK = 0.6 -- the same for other items

type Old = {
	rec: any,
	was: number,
	order: number,
	size: Vector3,
	path: boolean,
	floor: string,
	up: boolean?, -- on something that isn't a path, itself or by the tiles under it
}

-- How well `other` explains the height of `old`, the more the better, or nil if it can't be what
-- `old` stands on. Counts in this order: it is under its middle and not just its edge, its top
-- is there, it is the highest, its top is the nearest.
local function support(old: Old, other: Old): { number }?
	local up = old.was - other.was
	if up <= STEP or up > other.size.Y + (if other.path then TILE_SLACK else ITEM_SLACK) then
		return nil
	end
	local x, z = offset(other.rec, old.rec)
	local inside = math.min(other.size.X / 2 - math.abs(x), other.size.Z / 2 - math.abs(z))
	if inside < -0.01 then
		return nil
	end
	local far = math.abs(up - other.size.Y)
	local tops = OLD_TOPS[other.rec.id]
	local there = 1 -- it may have a lower place to stand on
	if tops then
		there = if up > tops[1] - 0.01 and up < tops[2] + 0.01 then 1 else 0
	elseif far < 0.02 then
		there = 2
	end
	return { if inside > 0.01 then 1 else 0, there, math.round(other.was * 50), -far }
end

local function better(a: { number }, b: { number }): boolean
	for i, value in a do
		if value ~= b[i] then
			return value > b[i]
		end
	end
	return false
end

-- The tiles used to be 0.3 to 0.8 studs thick and were piled up on each other. Paths go back to
-- the ground, and what stood on one comes down to where its surface is now, with all that stands
-- on that. Goes from the lowest to the highest, so whatever carries something is done first.
-- Only heights change. Fences always stood on the ground.
function PathLayers.fromOldTiles(items: { any }, barn: any, tier: any)
	local olds: { Old } = {}
	local tallest = 0
	-- Nothing in the barn is brought lower than the lowest thing in there: its floor may be
	-- raised, where the ground is.
	local barnFloor = math.huge
	for i, rec in items do
		local item: any = Catalog.get(rec.id)
		if item and item.category ~= "Fence" then
			local floor = floorOf(rec.x, rec.y, rec.z, barn, tier)
			table.insert(olds, { rec = rec, was = rec.y, order = i, size = item.size, path = PathLayers.isPath(rec.id), floor = floor })
			tallest = math.max(tallest, item.size.Y)
			if floor == "barn" then
				barnFloor = math.min(barnFloor, rec.y)
			end
		end
	end
	table.sort(olds, function(a, b)
		if a.was ~= b.was then
			return a.was < b.was
		end
		return a.order < b.order
	end)
	for i, old in olds do
		local rec = old.rec
		local under: Old? = nil
		local best: { number }? = nil
		local beside: number? = nil -- the ground of the tiles a tile overlaps
		for j = i - 1, 1, -1 do
			local other = olds[j]
			local up = old.was - other.was
			if up > tallest + ITEM_SLACK then
				break
			end
			if math.abs(other.rec.x - rec.x) > FAR or math.abs(other.rec.z - rec.z) > FAR then
				continue
			end
			if (other.floor == "loft") == (old.floor == "loft") then
				local how = support(old, other)
				if how and (not best or better(how, best)) then
					under, best = other, how
				end
			end
			if old.path and other.path and up > STEP and up < SAME_FLOOR and other.floor == old.floor and overlaps(rec, other.rec) then
				beside = math.min(beside or math.huge, other.rec.y)
			end
		end
		if under and not under.path then
			old.up = true
			rec.y = old.was + under.rec.y - under.was
		elseif under then
			old.up = under.up
			if not old.path then
				rec.y = under.rec.y + LOOKS[under.rec.id].top
			elseif under.up or under.floor == old.floor then
				rec.y = under.rec.y
			else
				rec.y = 0 -- on a tile that reaches through the barn's wall: down to its own floor
			end
		elseif beside then
			rec.y = beside
		end
		if old.floor == "barn" then
			rec.y = math.max(rec.y, barnFloor)
		end
	end
end

return PathLayers
