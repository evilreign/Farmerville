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
--   PathLayers.ground(rec, items)  what a path stands on, not counting other paths
--   PathLayers.fromOldTiles(items) lowers a farm laid with the thick tiles from before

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

function PathLayers.ground(rec: Record, items: { any }): number
	local y = rec.y
	if PathLayers.isPath(rec.id) then
		for _, other in items do
			if other ~= rec and PathLayers.isPath(other.id) and other.y < y and rec.y - other.y < SAME_FLOOR and overlaps(rec, other) then
				y = other.y
			end
		end
	end
	return y
end

-- The tiles used to be 0.3 to 0.8 studs thick and were piled up on each other. Paths go back to
-- the ground, and what stood on one comes down to where its surface is now.
function PathLayers.fromOldTiles(items: { any })
	local paths = {}
	for _, rec in items do
		if PathLayers.isPath(rec.id) then
			table.insert(paths, { rec = rec, was = rec.y })
			rec.y = PathLayers.ground(rec, items)
		end
	end
	for _, rec in items do
		local item = Catalog.get(rec.id)
		if PathLayers.isPath(rec.id) or not item or item.category == "Fence" then
			continue
		end
		local y: number? = nil
		for _, path in paths do
			local p = path.rec
			local size = (Catalog.get(p.id) :: any).size
			local x, z = offset(p, rec)
			if math.abs(x) <= size.X / 2 and math.abs(z) <= size.Z / 2 and math.abs(rec.y - path.was - size.Y) < 0.06 then
				y = p.y + LOOKS[p.id].top
			end
		end
		rec.y = y or rec.y
	end
end

return PathLayers
