--!strict
-- How paths lie on each other. Pure logic on saved records { id, x, y, z, yaw }, no instances.
--
-- Paths of one kind that touch are one path. Different kinds that overlap are cut to fit each
-- other (PathShape), so all of them lie at one height. A new path goes over the ones that are
-- there: the paths in a save are listed from the lowest to the highest.
--
--   PathLayers.isPath(id)
--   PathLayers.lifts(paths)        0 for each one that shows, HIDDEN for one that lies all under another
--   PathLayers.settle(items, before, barn, tier)  where every path of a farm lies, { [uid] = Laid };
--                                what stands on them goes up and down with them
--   PathLayers.over(rec, paths)    the height at which a path would show over those
--   PathLayers.standsOn(rec, laid, barn, tier)  the path that a thing stands on
--   PathLayers.ground(rec, items, barn, tier)  what a path stands on, not counting other paths
--   PathLayers.fromOldTiles(items, barn, tier) lowers a farm laid with the thick tiles from before
--
-- `barn` and `tier` are the farm's barn (see BarnPen). Its floor is higher than the grass, so a
-- tile in the barn is never brought level with one outside.

local BarnPen = require(script.Parent.BarnPen)
local Catalog = require(script.Parent.Config.Catalog)

local PathLayers = {}

export type Record = { id: string, x: number, y: number, z: number, yaw: number }
export type Laid = { id: string, x: number, y: number, z: number, yaw: number, lift: number, floor: string }

PathLayers.HIDDEN = -1 -- the lift of a path that lies all under another one
PathLayers.GAP = 0.02 -- studs that a preview shows over the paths

local CELL = 4 -- studs after which a pattern repeats
local GAP = PathLayers.GAP
local TOUCH = 0.05 -- edges closer than this lie side by side
local FAR = 23 -- studs between the middles of two paths that can't touch
local SAME_FLOOR = 1 -- studs of height within which two paths are on the same floor
local QUARTER, HALF = math.pi / 2, math.pi

-- The surface of every path. Its picture repeats every `cell` studs and is the same again after
-- `turn`. `like`: it is one path with those.
local SURFACE = 0.16
local OLD_SURFACE = 0.79 -- the highest that a path's surface has been, in older saves
type Look = { top: number, turn: number, cell: number, like: string? }
local function flat(turn: number, cell: number, like: string?): Look
	return { top = SURFACE, turn = turn, cell = cell, like = like }
end
local LOOKS: { [string]: Look } = {
	path_dirt = flat(QUARTER, CELL),
	land_path_gravel = flat(QUARTER, CELL),
	land_gravel_yard = flat(QUARTER, CELL, "land_path_gravel"),
	land_path_cobble = flat(2 * math.pi, 2 * CELL),
	land_path_flagstone = flat(QUARTER, CELL),
	land_path_boardwalk = flat(HALF, CELL),
	path_brick = flat(HALF, CELL),
	path_log = flat(QUARTER, CELL),
	path_mosaic = flat(QUARTER, CELL),
	path_brook = flat(QUARTER, CELL),
	path_cogs = flat(2 * math.pi, 2 * CELL),
	path_dragon = flat(2 * math.pi, 2 * CELL),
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

local function overlaps(a: Record, b: Record, more: number?): boolean
	local slack = more or -TOUCH
	local sa, sb = (Catalog.get(a.id) :: any).size, (Catalog.get(b.id) :: any).size
	local c, s = math.abs(math.cos(a.yaw - b.yaw)), math.abs(math.sin(a.yaw - b.yaw))
	-- Is there a line between them along a side of `a`, or of `b`?
	local x, z = offset(a, b)
	if math.abs(x) > (sa.X + c * sb.X + s * sb.Z) / 2 + slack or math.abs(z) > (sa.Z + s * sb.X + c * sb.Z) / 2 + slack then
		return false
	end
	x, z = offset(b, a)
	return math.abs(x) <= (sb.X + c * sa.X + s * sa.Z) / 2 + slack and math.abs(z) <= (sb.Z + s * sa.X + c * sa.Z) / 2 + slack
end

-- Do they overlap or lie side by side?
function PathLayers.touches(a: Record, b: Record): boolean
	return overlaps(a, b, TOUCH)
end

PathLayers.overlaps = overlaps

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

function PathLayers.lifts(paths: { Record }): { number }
	local lifts: { number } = table.create(#paths, 0)
	for i, p in paths do
		for j = i + 1, #paths do
			local q = paths[j]
			if math.abs(q.x - p.x) < FAR and math.abs(q.z - p.z) < FAR and groundStep(p) == groundStep(q) and kind(p.id) ~= kind(q.id) and hides(q, p) then
				lifts[i] = PathLayers.HIDDEN
				break
			end
		end
	end
	return lifts
end

-- The height for the preview of a path at `rec`, in studs like rec.y: just over the paths it
-- overlaps (their `y` with their lift).
function PathLayers.over(rec: Record, paths: { Laid }): number
	local y = rec.y
	for _, p in paths do
		if p.lift >= 0 and math.abs(p.y - rec.y) < SAME_FLOOR and overlaps(rec, p) then
			y = math.max(y, p.y + p.lift + GAP)
		end
	end
	return y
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
		return up > LOOKS[p.id].top - 0.02 and up < LOOKS[p.id].top + 0.02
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
				return rec.y - p.y > STEP and rec.y - p.y < OLD_SURFACE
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
