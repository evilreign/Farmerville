-- How overlapping paths are layered (src/shared/PathLayers.luau).
--   lune run tests/paths/check.luau
-- 1. Paths of one kind on the 4-stud grid stay level, whatever quarter turn they have.
-- 2. Nothing flickers: any other two that overlap never have surfaces in the same place, unless
--    so many lie over each other that they have to move closer.
-- 3. Paths are given from the lowest to the highest, and always lie in that order. A new one
--    goes under the others, and however many follow, nothing rises over the limit.
-- 4. Things on paths go up and down with them.
-- 5. Old farms with thick, piled up tiles come down to the ground (more in old_saves.luau).
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local SIZES = { land_gravel_yard = { X = 16, Y = 0.3, Z = 16 }, land_path_gravel = { X = 8, Y = 0.3, Z = 8 }, land_path_boardwalk = { X = 8, Y = 0.8, Z = 8 }, bench = { X = 4, Y = 3, Z = 2 } }
local Catalog = {
	get = function(id)
		return { id = id, category = "Decoration", size = SIZES[id] or { X = 8, Y = 0.4, Z = 8 } }
	end,
}
local catalog = fs.readFile("src/shared/Config/Catalog.luau")
local P = luau.load(fs.readFile("src/shared/PathLayers.luau"), {
	environment = {
		script = { Parent = { BarnPen = "BarnPen", Config = { Catalog = "Catalog" } } },
		require = function(module)
			return if module == "Catalog" then Catalog else { contains = function(barn, _, x)
				return x > barn.x
			end }
		end,
		math = math,
		table = table,
		ipairs = ipairs,
	},
})()

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function at(id, x, z, turn, y)
	return { id = id, x = x, y = y or 0, z = z, yaw = math.rad(turn or 0) }
end
local ids = {}
for id in P.LOOKS do
	table.insert(ids, id)
end
table.sort(ids)

local inCatalog = 0
for id in string.gmatch(catalog, '{ "([%w_]+)", "[^"]+", "Paths"') do
	inCatalog += 1
	check("known path " .. id, P.isPath(id))
end
check("every path is listed", inCatalog == #ids, inCatalog)

local row = {}
for i = 0, 20 do
	table.insert(row, at("path_dirt", i * 4, (i % 3) * 4, i * 90))
end
local flat = true
for _, lift in P.lifts(row) do
	flat = flat and lift == 0
end
check("a long path on the grid stays level", flat)
check("gravel tile and yard are level", P.lifts({ at("land_gravel_yard", 0, 0), at("land_path_gravel", 8, 4) })[2] == 0)
check("side by side stays level", P.lifts({ at("path_brick", 0, 0), at("path_cogs", 8, 0) })[2] == 0)
check("bricks turned a quarter get a layer", P.lifts({ at("path_brick", 0, 0), at("path_brick", 4, 0, 90) })[2] > 0)
check("another kind goes on top", P.lifts({ at("path_brick", 0, 0), at("path_dirt", 4, 0) })[2] > 0)
local cross = { at("path_dirt", 0, 0), at("path_dirt", 4, 0), at("path_dirt", 8, 0) }
for i = -3, 3 do
	table.insert(cross, at("path_brick", 4, i * 4))
end
local over = P.lifts(cross)
local even = over[4] > 0
for i = 5, 10 do
	even = even and over[i] == over[4]
end
check("a path across another is one level from end to end", even)
local fish = P.lifts({ at("path_brook", 0, 0), at("path_brick", 4, 0) })
check("a path covers the brook's stones", fish[2] + P.LOOKS.path_brick.low > P.LOOKS.path_brook.top)

-- Is every path over the ones listed before it that it overlaps?
local function inOrder(paths, lifts): (number, number, number)
	local seen, wrong, clashes = 0, 0, 0
	for i, a in paths do
		for j = 1, i - 1 do
			local b = paths[j]
			if P.overlaps(a, b) and not P.matches(a, b) and lifts[i] >= 0 and lifts[j] >= 0 then
				seen += 1
				local la, lb = P.LOOKS[a.id], P.LOOKS[b.id]
				if lifts[i] + la.top <= lifts[j] + lb.top then
					wrong += 1
				end
				if lifts[i] + la.low <= lifts[j] + lb.top then
					clashes += 1
				end
			end
		end
	end
	return seen, wrong, clashes
end

-- A new tile that overlaps several, on different layers.
local layers = { at("path_dirt", 0, 0), at("path_brick", 4, 0), at("path_mosaic", 8, 0) }
local was = P.lifts(layers)
table.insert(layers, 1, at("land_path_cobble", 4, 4))
local now = P.lifts(layers)
check("a new path goes under all it overlaps", now[1] == 0 and select(2, inOrder(layers, now)) == 0 and select(3, inOrder(layers, now)) == 0)
check("the others keep their order", was[1] < was[2] and was[2] < was[3] and now[2] < now[3] and now[3] < now[4])
local strip = { at("path_brick", 4, 0), at("path_dirt", 0, 0) }
table.insert(strip, 1, at("path_dirt", 4, 0))
now = P.lifts(strip)
check("also where it carries on a path that lies on top", now[1] < now[2] and now[2] < now[3])

local pile = {}
for i = 1, 40 do
	local id = ids[i % #ids + 1]
	table.insert(pile, 1, at(if id == "land_gravel_yard" then "path_brick" else id, 0, 0, i * 90)) -- the yard is wider
end
now = P.lifts(pile)
check("a pile on one spot stays on the ground", now[40] == 0 and now[39] == P.HIDDEN and now[1] == P.HIDDEN)
for _, step in { 4, 3 } do
	local long = {}
	local most, ordered = 0, true
	for i = 1, 60 do
		table.insert(long, 1, at(if step == 4 then ids[i % #ids + 1] else "land_path_boardwalk", i * step, 0, i * 7))
		local lifts = P.lifts(long)
		most = math.max(most, table.unpack(lifts))
		ordered = ordered and select(2, inOrder(long, lifts)) == 0
	end
	check(if step == 4 then "a long row, each tile under the last, stays low" else "and one of boards that bend", most <= P.MAX_LIFT + 1e-9, string.format("%.3f", most))
	check("in its order", ordered)
end

-- Random heaps: is everything in order, how many overlaps share a surface, how high it gets.
local seed = 7
local function random(n: number): number
	seed = (seed * 48271) % 2147483647
	return seed % n
end
local pairsSeen, wrong, clashes, highest = 0, 0, 0, 0
for farm = 1, 60 do
	local paths = {}
	local free = farm % 2 == 0
	for _ = 1, 24 do
		local id = ids[random(#ids) + 1]
		table.insert(paths, if free then at(id, random(6400) / 100, random(6400) / 100, random(360)) else at(id, random(17) * 4, random(17) * 4, random(4) * 90))
	end
	local lifts = P.lifts(paths)
	highest = math.max(highest, table.unpack(lifts))
	local a, b, c = inOrder(paths, lifts)
	pairsSeen, wrong, clashes = pairsSeen + a, wrong + b, clashes + c
end
check("never higher than the models reach down", highest <= P.MAX_LIFT + 1e-9, string.format("%.3f", highest))
check("random farms are in order", wrong == 0, wrong .. " of " .. pairsSeen .. " overlaps")
check("and rarely have to move closer", clashes / pairsSeen < 0.5, string.format("%d of %d overlaps", clashes, pairsSeen))

-- Things on paths.
local n = 0
local function named(rec)
	n += 1
	rec.uid = "u" .. n
	return rec
end
local function top(items, uid)
	local p = P.lay(items)[uid]
	return p.y + p.lift + P.LOOKS[p.id].top
end
local brick, dirt = named(at("path_brick", 0, 0)), named(at("path_dirt", 4, 0))
local items = { brick, dirt }
local bench, onBench, grass = named(at("bench", 4, 0, 0, top(items, "u2"))), named(at("bench", 4, 0, 0, top(items, "u2") + 3)), named(at("bench", 40, 0))
table.insert(items, bench)
table.insert(items, onBench)
table.insert(items, grass)
local before = P.lay(items)
table.insert(items, 1, named(at("path_mosaic", 0, 4)))
P.settle(items, before)
local up = top(items, "u2")
check("a thing goes up with its path", up > 0.2 and math.abs(bench.y - up) < 1e-9, string.format("%.3f", bench.y))
check("and what stands on it too", math.abs(onBench.y - up - 3) < 1e-9)
check("what stands on the grass stays", grass.y == 0)
before = P.lay(items)
table.remove(items, 1)
P.settle(items, before)
check("and down again", math.abs(bench.y - top(items, "u2")) < 1e-9 and math.abs(onBench.y - bench.y - 3) < 1e-9)
before = P.lay(items)
table.remove(items, table.find(items, dirt))
P.settle(items, before)
check("with its path gone it stands on the one below", math.abs(bench.y - top(items, "u1")) < 1e-9)
before = P.lay(items)
table.remove(items, table.find(items, brick))
P.settle(items, before)
check("and then on the ground", bench.y == 0 and math.abs(onBench.y - 3) < 1e-9)

-- The preview lies where the tile will: under the others, over the ground.
local shown = true
for i = 1, 200 do
	local a, b = at(ids[random(#ids) + 1], 0, 0), at(ids[random(#ids) + 1], 4, 0, random(4) * 90)
	b.lift = random(40) / 100
	local y = P.under(a, { b })
	local la, lb = P.LOOKS[a.id], P.LOOKS[b.id]
	shown = shown and y + la.top > 0.05 and (P.matches(a, b) and y == b.lift or y + la.top < b.lift + lb.low or a.id == "path_brook" and y + la.low > 0.029)
end
check("the preview shows under the others", shown)
check("and on the ground where there are none", P.under(at("path_brick", 0, 0), {}) == 0)

local farm = { at("path_brick", 0, 0), at("path_dirt", 2, 0, 0, 0.36), at("land_path_boardwalk", 40, 0), at("bench", 0, 0, 0, 0.4), at("bench", 40, 0, 0, 0.8), at("bench", 80, 0, 0, 0.4) }
P.fromOldTiles(farm)
check("a piled up tile comes down", farm[2].y == 0)
check("what stood on a tile comes down with it", farm[4].y < 0.2 and farm[5].y < 0.2 and farm[4].y > 0.1)
check("what stood elsewhere stays", farm[6].y == 0.4)
check("a new path goes to the ground of the others", P.ground(at("path_dirt", 1, 1, 0, 0.2), farm) == 0)
local inside = at("path_brick", 23, 0, 0, 0.4)
local outside = { at("path_brick", 17, 0) }
check("a path in the barn stays on its floor beside one outside", P.ground(inside, outside, { x = 20 }, { groundHeight = 12 }) == 0.4)
check("without the barn's wall between them it goes down", P.ground(inside, outside, { x = 40 }, { groundHeight = 12 }) == 0)

local big = {}
for i = 0, 399 do
	table.insert(big, at(ids[i % #ids + 1], (i % 20) * 5, (i // 20) * 5, i * 7))
end
local t = os.clock()
P.lifts(big)
print(string.format("400 paths: %.1f ms", (os.clock() - t) * 1000))

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
