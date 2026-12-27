-- How overlapping paths are layered (src/shared/PathLayers.luau).
--   lune run tests/paths/check.luau
-- 1. Paths of one kind that touch are level, at any angle.
-- 2. Nothing flickers: paths of two kinds that overlap never have surfaces in the same place, unless
--    so many lie over each other that they have to move closer.
-- 3. Paths are given from the lowest to the highest, and always lie in that order. A new one
--    goes over the others, and however many follow, nothing rises over the limit.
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
local function kind(id)
	return P.LOOKS[id].like or id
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
check("one kind at any angle stays level", P.lifts({ at("path_brick", 0, 0), at("path_brick", 4.3, 0, 37) })[2] == 0)
local layers = { at("path_dirt", 0, 0), at("path_brick", 4, 0), at("path_mosaic", 8, 0), at("land_path_cobble", 4, 4) }
local now = P.lifts(layers)
check("all paths lie at one height", now[1] == 0 and now[2] == 0 and now[3] == 0 and now[4] == 0)
local pile = {}
for i = 1, 40 do
	local id = ids[i % #ids + 1]
	table.insert(pile, at(if id == "land_gravel_yard" then "path_brick" else id, 0, 0, i * 90)) -- the yard is wider
end
now = P.lifts(pile)
check("in a pile on one spot only the last shows", now[40] == 0 and now[39] == P.HIDDEN and now[1] == P.HIDDEN)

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
table.insert(items, named(at("path_mosaic", 0, 4)))
P.settle(items, before)
local up = top(items, "u2")
check("a thing stays where it is with a path more", math.abs(bench.y - up) < 1e-9 and math.abs(onBench.y - up - 3) < 1e-9, string.format("%.3f", bench.y))
check("what stands on the grass stays", grass.y == 0)
before = P.lay(items)
table.remove(items)
P.settle(items, before)
check("and with it gone again", math.abs(bench.y - top(items, "u2")) < 1e-9 and math.abs(onBench.y - bench.y - 3) < 1e-9)
before = P.lay(items)
table.remove(items, table.find(items, dirt))
P.settle(items, before)
check("with its path gone it stands on the one below", math.abs(bench.y - top(items, "u1")) < 1e-9)
before = P.lay(items)
table.remove(items, table.find(items, brick))
P.settle(items, before)
check("and then on the ground", bench.y == 0 and math.abs(onBench.y - 3) < 1e-9)

-- The preview lies where the tile will: over the others.
local seed = 7
local function random(n: number): number
	seed = (seed * 48271) % 2147483647
	return seed % n
end
local shown = true
for i = 1, 200 do
	local a, b = at(ids[random(#ids) + 1], 0, 0), at(ids[random(#ids) + 1], 4, 0, random(4) * 90)
	b.lift = random(40) / 100
	shown = shown and P.over(a, { b }) > b.lift
end
check("the preview shows over the others", shown)
check("and on the ground where there are none", P.over(at("path_brick", 0, 0), {}) == 0)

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
