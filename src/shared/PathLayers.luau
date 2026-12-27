--!strict
-- How paths lie on each other. Pure logic on saved records { id, x, y, z, yaw }, no instances.
--
-- Every path is drawn with a pattern that repeats every 4 studs, the grid of build mode. So two
-- paths of one kind that overlap on the grid show the same picture in the same place, and stay
-- level. Any others would flicker where they meet: those get thin layers. A new path goes under
-- the ones that are there, so the paths in a save are listed from the lowest to the highest.
--
--   PathLayers.isPath(id)
--   PathLayers.lifts(paths)        studs to raise each one, given from the lowest to the highest
--   PathLayers.settle(items, before, barn, tier)  where every path of a farm lies, { [uid] = Laid };
--                                what stands on them goes up and down with them
--   PathLayers.under(rec, paths)   the height at which a path would show under those
--   PathLayers.standsOn(rec, laid, barn, tier)  the path that a thing stands on
--   PathLayers.ground(rec, items, barn, tier)  what a path stands on, not counting other paths
--   PathLayers.fromOldTiles(items, barn, tier) lowers a farm laid with the thick tiles from before
--   PathLayers.fromNewestOnTop(items, barn, tier) for farms from when a new path went on top
--
-- `barn` and `tier` are the farm's barn (see BarnPen). Its floor is higher than the grass, so a
-- tile in the barn is never brought level with one outside.

local BarnPen = require(script.Parent.BarnPen)
local Catalog = require(script.Parent.Config.Catalog)

local PathLayers = {}

export type Record = { id: string, x: number, y: number, z: number, yaw: number }
export type Laid = { id: string, x: number, y: number, z: number, yaw: number, lift: number, floor: string }

-- The models reach 0.55 studs into the ground (DEPTH in assets/animation/decor_paths.py), so
-- raised by less than that they still show no gap underneath.
PathLayers.MAX_LIFT = 0.47
PathLayers.HIDDEN = -1 -- the lift of a path that lies all under another one

local CELL = 4 -- studs after which a pattern repeats
local GAP = 0.008 -- studs between the highest point of one layer and the lowest of the next
local TOUCH = 0.05 -- edges closer than this lie side by side
local FAR = 23 -- studs between the middles of two paths that can't touch
local SAME_FLOOR = 1 -- studs of height within which two paths are on the same floor
local QUARTER, HALF = math.pi / 2, math.pi

-- The lowest and highest surface of each path (assets/blender/paths.py), and the turn after
-- which its pattern is the same again; without one it never matches another tile, because it
-- moves. `water`: nearly all that is seen of it is its lowest surface.
type Look = { low: number, top: number, turn: number?, like: string?, water: boolean? }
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
	path_brook = { low = 0.1, top = 0.3, turn = QUARTER, water = true },
	path_cogs = { low = 0.1, top = 0.2 },
	path_dragon = { low = 0.105, top = 0.27 },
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

-- Paths on one floor are in order; where the ground itself is higher, so is the path.
local function groundStep(p: Record): number
	return math.round(p.y * 10)
end

-- Does `cover` lie over all of `a`?
local function hides(cover: Record, a: Record): boolean
	local sc, sa = (Catalog.get(cover.id) :: any).size, (Catalog.get(a.id) :: any).size
	local c, s = math.abs(math.cos(cover.yaw - a.yaw)), math.abs(math.sin(cover.yaw - a.yaw))
	local x, z = offset(cover, a)
	return math.abs(x) + (c * sa.X + s * sa.Z) / 2 < sc.X / 2 + TOUCH and math.abs(z) + (s * sa.X + c * sa.Z) / 2 < sc.Z / 2 + TOUCH
end

-- How much higher than `a` a path `b` has to be raised to lie over it: entirely, or at least so
-- that its own highest places are the higher ones (without the gap; below 0 if they always are).
local function over(a: Record, b: Record): (number, number)
	local la, lb = LOOKS[a.id], LOOKS[b.id]
	local up = a.y - b.y
	return math.max(la.top + GAP - lb.low + up, 0), la.top - lb.top + up
end

type Edge = { from: number, to: number, full: number, least: number }

-- The longest way to each group from below, and from each group up, by what `cost` says.
local function longest(order: { number }, up: { [number]: { Edge } }, cost: (Edge) -> number): ({ [number]: number }, { [number]: number }, number)
	local below: { [number]: number }, above: { [number]: number } = {}, {}
	local most = 0
	for _, g in order do
		below[g] = below[g] or 0
		most = math.max(most, below[g])
		for _, e in up[g] or {} do
			below[e.to] = math.max(below[e.to] or 0, below[g] + cost(e))
		end
	end
	for i = #order, 1, -1 do
		local g = order[i]
		local best = 0
		for _, e in up[g] or {} do
			best = math.max(best, cost(e) + above[e.to])
		end
		above[g] = best
	end
	return below, above, most
end

function PathLayers.lifts(paths: { Record }): { number }
	local count = #paths
	local lifts: { number } = table.create(count, 0)
	-- From the lowest to the highest.
	local sorted: { number } = {}
	for i in paths do
		sorted[i] = i
	end
	table.sort(sorted, function(a, b)
		local ga, gb = groundStep(paths[a]), groundStep(paths[b])
		if ga ~= gb then
			return ga < gb
		end
		return a < b
	end)

	-- Who touches whom. What lies all under another path isn't seen: it goes into the ground, so
	-- that a pile on one spot never grows.
	local hidden: { boolean } = table.create(count, false)
	local meets: { { number } } = {} -- the ones over it that it overlaps
	local like: { { number } } = {} -- the ones over it whose pattern it carries on
	for n, i in sorted do
		local p = paths[i]
		meets[i], like[i] = {}, {}
		for m = n + 1, count do
			local j = sorted[m]
			local q = paths[j]
			if math.abs(q.x - p.x) < FAR and math.abs(q.z - p.z) < FAR and math.abs(q.y - p.y) < SAME_FLOOR then
				if continues(p, q) then
					table.insert(like[i], j)
				elseif overlaps(p, q) then
					if groundStep(p) == groundStep(q) and hides(q, p) then
						hidden[i] = true
						lifts[i] = PathLayers.HIDDEN
						break
					end
					table.insert(meets[i], j)
				end
			end
		end
	end

	local function seen(list: { number }): { number }
		local out = {}
		for _, j in list do
			if not hidden[j] then
				table.insert(out, j)
			end
		end
		return out
	end
	for i in paths do
		meets[i] = if hidden[i] then {} else seen(meets[i])
		like[i] = if hidden[i] then {} else seen(like[i])
	end

	-- What carries on one pattern lies level, as one path: a group. Not where that would bring a
	-- path over one that it lies under.
	local group: { number } = {}
	local up: { [number]: { [number]: boolean } } = {}
	for i in paths do
		group[i] = i
		up[i] = {}
		for _, j in meets[i] do
			up[i][j] = true
		end
	end
	local function first(i: number): number
		while group[i] ~= i do
			group[i] = group[group[i]]
			i = group[i]
		end
		return i
	end
	local function leadsTo(from: number, to: number): boolean
		local been = { [from] = true }
		local todo = { from }
		while #todo > 0 do
			for other in up[table.remove(todo) :: number] do
				local g = first(other)
				if g == to then
					return true
				elseif not been[g] then
					been[g] = true
					table.insert(todo, g)
				end
			end
		end
		return false
	end
	for n = count, 1, -1 do
		local i = sorted[n]
		for _, j in like[i] do
			local a, b = first(i), first(j)
			if a ~= b and not leadsTo(a, b) and not leadsTo(b, a) then
				group[a] = b
				for other in up[a] do
					up[b][other] = true
				end
			end
		end
	end

	-- How far each group has to be over the ones it lies on.
	local edges: { [number]: { Edge } } = {}
	local known: { [number]: { [number]: Edge } } = {}
	local waits: { [number]: number } = {}
	local part: { number } = {} -- groups that touch, straight or by others, belong together
	for i in paths do
		part[i] = i
	end
	local function partOf(g: number): number
		while part[g] ~= g do
			part[g] = part[part[g]]
			g = part[g]
		end
		return g
	end
	for i in paths do
		if hidden[i] then
			continue
		end
		local a = first(i)
		known[a], edges[a] = known[a] or {}, edges[a] or {}
		for _, j in meets[i] do
			local b = first(j)
			local full, least = over(paths[i], paths[j])
			local edge = known[a][b]
			if edge then
				edge.full, edge.least = math.max(edge.full, full), math.max(edge.least, least)
			else
				edge = { from = a, to = b, full = full, least = least }
				known[a][b] = edge
				table.insert(edges[a], edge)
				waits[b] = (waits[b] or 0) + 1
				part[partOf(a)] = partOf(b)
			end
		end
	end
	local order: { [number]: { number } } = {}
	local ready: { number } = {}
	for i in paths do
		if not hidden[i] and first(i) == i and not waits[i] then
			table.insert(ready, i)
		end
	end
	local at = 1
	while ready[at] do
		local g = ready[at]
		at += 1
		local k = partOf(g)
		order[k] = order[k] or {}
		table.insert(order[k], g)
		for _, e in edges[g] do
			waits[e.to] -= 1
			if waits[e.to] == 0 then
				table.insert(ready, e.to)
			end
		end
	end

	local level: { [number]: number } = {}
	for _, groups in order do
		local below, _, most = longest(groups, edges, function(e)
			return e.full
		end)
		if most > PathLayers.MAX_LIFT then
			-- Too many over each other: they move closer, the longest rows the most, so that the
			-- highest never gets higher. The order stays, only low places like joints fill up.
			local gap = GAP
			local base, high
			repeat
				base, _, high = longest(groups, edges, function(e)
					return e.least + gap
				end)
				gap /= 2
			until high <= PathLayers.MAX_LIFT or gap < GAP / 20
			local room = math.max(PathLayers.MAX_LIFT - high, 0)
			local function extra(e: Edge): number
				return math.max(e.full - e.least - GAP, 0)
			end
			local under, onward = longest(groups, edges, extra)
			local rest = longest(groups, edges, function(e)
				local row = under[e.from] + extra(e) + onward[e.to]
				return if row > room then extra(e) * room / row else extra(e)
			end)
			for _, g in groups do
				below[g] = math.min(base[g] + rest[g], PathLayers.MAX_LIFT)
			end
		end
		for _, g in groups do
			level[g] = below[g]
		end
	end
	for i in paths do
		if not hidden[i] then
			lifts[i] = level[first(i)]
		end
	end
	return lifts
end

-- The height for the preview of a path at `rec`, in studs like rec.y: just under the paths it
-- overlaps (their `y` with their lift), or level with those that carry on its pattern.
function PathLayers.under(rec: Record, paths: { Laid }): number
	local y: number? = nil
	local level: number? = nil
	for _, p in paths do
		if p.lift >= 0 and math.abs(p.y - rec.y) < SAME_FLOOR and overlaps(rec, p) then
			if matches(rec, p) then
				level = math.min(level or math.huge, p.y + p.lift)
			elseif groundStep(p) <= groundStep(rec) then
				y = math.min(y or math.huge, p.y + p.lift + LOOKS[p.id].low - GAP - LOOKS[rec.id].top)
			end
		end
	end
	local height = math.min(y or math.huge, level or math.huge)
	if height == math.huge then
		return rec.y
	end
	-- Beside them its highest places still show over the grass. The brook has to show its water,
	-- so its stones can come through a flat path.
	return if LOOKS[rec.id].water then math.max(height, rec.y + 0.03 - LOOKS[rec.id].low) else height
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

function PathLayers.lay(items: { any }, barn: any, tier: any): { [string]: Laid }
	local paths = {}
	for _, rec in items do
		if PathLayers.isPath(rec.id) then
			table.insert(paths, rec)
		end
	end
	local laid = {}
	for i, lift in PathLayers.lifts(paths) do
		local p = paths[i]
		laid[p.uid] = { id = p.id, x = p.x, y = p.y, z = p.z, yaw = p.yaw, lift = lift, floor = floorOf(p.x, p.y, p.z, barn, tier) }
	end
	return laid
end

-- How far (x, z) is inside the outline of `a`; negative outside.
local function insideOf(a: Record, x: number, z: number): number
	local size = (Catalog.get(a.id) :: any).size
	local dx, dz = offset(a, { id = a.id, x = x, y = 0, z = z, yaw = 0 })
	return math.min(size.X / 2 - math.abs(dx), size.Z / 2 - math.abs(dz))
end

-- Can what is on one floor carry something on another? A tile in the barn may stick out through
-- the wall, but one outside that sticks in is under the barn's floor there.
local function reaches(from: string, to: string): boolean
	return from == to or (from == "barn" and to == "grass")
end

-- The highest path under the middle of `rec` that isn't hidden, of those `fits` agrees with. One
-- that has its edge there counts too: half of the thing is on it.
local function highest(rec: Record, floor: string, laid: { [string]: Laid }, fits: (Laid) -> boolean): (string?, Laid?)
	local id: string?, best: Laid? = nil, nil
	local top = -math.huge
	for uid, p in laid do
		-- A path outside that reaches into the barn is under its floor there.
		local surface = p.y + p.lift + LOOKS[p.id].top
		if p.lift >= 0 and surface > top and reaches(p.floor, floor) and insideOf(p, rec.x, rec.z) > -0.01 and fits(p) then
			id, best, top = uid, p, surface
		end
	end
	return id, best
end

function PathLayers.standsOn(rec: Record, laid: { [string]: Laid }, barn: any, tier: any): (string?, Laid?)
	return highest(rec, floorOf(rec.x, rec.y, rec.z, barn, tier), laid, function(p)
		local up = rec.y - p.y - p.lift
		return up > LOOKS[p.id].low - 0.02 and up < LOOKS[p.id].top + 0.02
	end)
end

-- Is there a path under the middle and all corners of a thing on the ground, and a new or
-- changed one among them? Something wider than its paths would hang over the grass.
local function paved(rec: Record, floor: string, before: { [string]: Laid }, after: { [string]: Laid }, changed: { [string]: Laid }): boolean
	local size = (Catalog.get(rec.id) :: any).size
	local c, s = math.cos(rec.yaw), math.sin(rec.yaw)
	local new = false
	for _, corner in { { 0, 0 }, { -1, -1 }, { -1, 1 }, { 1, -1 }, { 1, 1 } } do
		local lx, lz = corner[1] * size.X / 2, corner[2] * size.Z / 2
		local x, z = rec.x + lx * c + lz * s, rec.z - lx * s + lz * c
		local found = false
		for uid, p in after do
			if p.lift >= 0 and p.floor == floor and math.abs(p.y - rec.y) < 0.04 and insideOf(p, x, z) > -0.01 then
				found = true
				new = new or not before[uid] or changed[uid] ~= nil
			end
		end
		if not found then
			return false
		end
	end
	return new
end

-- Something this much higher than another may stand on it.
local STEP = 0.04
local ITEM_SLACK = 0.6 -- how far the place to stand on may be above its size in the catalog

-- One round of PathLayers.settle: takes what is on the paths along from `before` to `after`.
local function carry(items: { any }, before: { [string]: Laid }?, after: { [string]: Laid }, barn: any, tier: any): { any }
	-- Only what is new, gone or different matters.
	local changed: { [string]: Laid } = {}
	for uid, p in before or after do
		local q = after[uid]
		if not before or not q or p.x ~= q.x or p.y ~= q.y or p.z ~= q.z or p.yaw ~= q.yaw or math.abs(p.lift - q.lift) > 1e-9 then
			changed[uid] = p
		end
	end
	local added = false
	for uid in after do
		added = added or (before ~= nil and not before[uid])
	end
	if next(changed) == nil and not added then
		return {}
	end
	local things: { { rec: any, was: number, order: number, path: boolean, floor: string } } = {}
	for i, rec in items do
		local item: any = Catalog.get(rec.id)
		if item and item.category ~= "Fence" then
			table.insert(things, { rec = rec, was = rec.y, order = i, path = PathLayers.isPath(rec.id), floor = floorOf(rec.x, rec.y, rec.z, barn, tier) })
		end
	end
	table.sort(things, function(a, b)
		if a.was ~= b.was then
			return a.was < b.was
		end
		return a.order < b.order
	end)
	local moved = {}
	for i, thing in things do
		local rec = thing.rec
		local on: Laid? = nil
		local floor = thing.floor
		if thing.path then
			on = nil -- PathLayers.lifts sees to paths on paths
		elseif before then
			_, on = PathLayers.standsOn(rec, before, barn, tier)
		else
			_, on = highest(rec, floor, after, function(p)
				return rec.y - p.y > STEP and rec.y - p.y < PathLayers.MAX_LIFT + LOOKS[p.id].top + 0.02
			end)
		end
		-- Or on another thing.
		local carrier: any = nil
		if not on or not before then
			for j = i - 1, 1, -1 do
				local other = things[j]
				local up = thing.was - other.was
				local size = (Catalog.get(other.rec.id) :: any).size
				if
					not other.path
					and reaches(other.floor, floor)
					and up > STEP
					and up < size.Y + ITEM_SLACK
					and (not on or other.was - on.y > STEP)
					and insideOf(other.rec, rec.x, rec.z) > -0.01
				then
					carrier = other
					break
				end
			end
		end
		if carrier then
			rec.y = thing.was + carrier.rec.y - carrier.was
		elseif on then -- also if its own path is as before: another may be the highest there now
			local ground = on.y
			local _, p = highest(rec, floor, after, function(p)
				return groundStep(p) == groundStep(on)
			end)
			if not p then
				rec.y = ground
			else
				rec.y = p.y + p.lift + LOOKS[p.id].top
			end
		elseif before and not on and not thing.path and paved(rec, floor, before, after, changed) then
			-- A path was laid under it.
			local _, p = highest(rec, floor, after, function(p)
				return math.abs(p.y - rec.y) < 0.04
			end)
			if p then
				rec.y = p.y + p.lift + LOOKS[p.id].top
			end
		end
		if math.abs(rec.y - thing.was) > 1e-9 then
			table.insert(moved, rec)
		else
			rec.y = thing.was
		end
	end
	return moved
end

-- Works out where every path of a farm lies, and keeps the things on paths on them: call it with
-- the last answer after every change. A thing whose path is gone comes down to what is under it.
-- Without `before` everything just above the ground of a path stands on it. Changes the heights
-- in `items` and also returns the records that changed.
function PathLayers.settle(items: { any }, before: { [string]: Laid }?, barn: any, tier: any): ({ [string]: Laid }, { any })
	local changed: { [any]: boolean } = {}
	local laid = PathLayers.lay(items, barn, tier)
	for _ = 1, 8 do
		local again = false
		for _, rec in carry(items, before, laid, barn, tier) do
			changed[rec] = true
			again = again or PathLayers.isPath(rec.id)
		end
		if not again then
			break
		end
		-- A path on a thing on a path went along: now what stands on that one.
		before, laid = laid, PathLayers.lay(items, barn, tier)
	end
	local list = {}
	for rec in changed do
		table.insert(list, rec)
	end
	return laid, list
end

-- A new path used to go on top, as did all that carried on its pattern, and the dragon path on
-- top of everything. Puts the paths of such a farm in the order in which they were seen, and
-- what stands on them on their surface.
function PathLayers.fromNewestOnTop(items: { any }, barn: any, tier: any)
	local places, paths = {}, {}
	for i, rec in items do
		if PathLayers.isPath(rec.id) then
			table.insert(places, i)
			table.insert(paths, rec)
		end
	end
	local group: { number } = {}
	local function first(i: number): number
		while group[i] ~= i do
			i = group[i]
		end
		return i
	end
	for i, p in paths do
		group[i] = i
		for j = 1, i - 1 do
			local q = paths[j]
			if math.abs(q.x - p.x) < FAR and math.abs(q.z - p.z) < FAR and continues(p, q) then
				group[first(j)] = i -- the newest stands for all
			end
		end
	end
	local order = {}
	for i in paths do
		order[i] = i
	end
	table.sort(order, function(a, b)
		local da, db = paths[a].id == "path_dragon", paths[b].id == "path_dragon"
		if da ~= db then
			return db
		end
		local ga, gb = first(a), first(b)
		if ga ~= gb then
			return ga < gb
		end
		return a < b
	end)
	for n, i in order do
		items[places[n]] = paths[i]
	end
	PathLayers.settle(items, nil, barn, tier)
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
local TILE_SLACK = 0.1 -- how far the top of an old tile may be above its size in the catalog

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
