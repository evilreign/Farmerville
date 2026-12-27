-- How overlapping paths are layered (src/shared/PathLayers.luau).
--   lune run tests/paths/check.luau
-- 1. Paths of one kind on the 4-stud grid stay level, whatever quarter turn they have.
-- 2. Nothing flickers: any other two that overlap never have surfaces in the same place.
-- 3. The newest lies on top, except that the dragon's moving scales are always on top.
-- 4. Old farms with thick, piled up tiles come down to the ground (more in old_saves.luau).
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
local under = P.lifts({ at("path_dragon", 0, 0), at("path_brick", 4, 0) })
check("the dragon stays on top", under[2] == 0 and under[1] > 0)
local fish = P.lifts({ at("path_brook", 0, 0), at("path_brick", 4, 0) })
check("a path covers the brook's stones", fish[2] + P.LOOKS.path_brick.low > P.LOOKS.path_brook.top)

-- Random heaps: how many overlapping pairs share a surface, and how high it gets.
local seed = 7
local function random(n: number): number
	seed = (seed * 48271) % 2147483647
	return seed % n
end
local pairsSeen, clashes, highest = 0, 0, 0
for farm = 1, 60 do
	local paths = {}
	local free = farm % 2 == 0
	for _ = 1, 24 do
		local id = ids[random(#ids) + 1]
		table.insert(paths, if free then at(id, random(6400) / 100, random(6400) / 100, random(360)) else at(id, random(17) * 4, random(17) * 4, random(4) * 90))
	end
	local lifts = P.lifts(paths)
	for i, a in paths do
		highest = math.max(highest, lifts[i])
		for j = 1, i - 1 do
			local b = paths[j]
			if P.overlaps(a, b) then
				pairsSeen += 1
				local la, lb = P.LOOKS[a.id], P.LOOKS[b.id]
				local apart = lifts[i] + la.low > lifts[j] + lb.top or lifts[j] + lb.low > lifts[i] + la.top
				if not apart and not (P.matches(a, b) and math.abs(lifts[i] - lifts[j]) < 1e-6) then
					clashes += 1
				end
			end
		end
	end
end
check("never higher than the models reach down", highest <= P.MAX_LIFT + 1e-9, string.format("%.3f", highest))
check("random farms rarely share a surface", clashes / pairsSeen < 0.05, string.format("%d of %d overlaps", clashes, pairsSeen))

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
