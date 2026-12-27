-- What a farm does while its owner is out of the game (src/server/Services/OfflineFarm.luau).
--   lune run tests/offline_farm/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")

-- Modules: a path stands for a ModuleScript, `require` runs the file.
local loaded = {}
local node
local function run(path: string)
	if loaded[path] == nil then
		local source = fs.readFile(path .. ".luau")
		loaded[path] = luau.load(source, {
			debugName = path,
			environment = {
				require = function(n)
					return run(n.path)
				end,
				script = node(path),
				game = {
					GetService = function()
						return { Shared = node("src/shared") }
					end,
				},
				Color3 = { fromRGB = function() end },
			},
		})()
	end
	return loaded[path]
end
function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			return node(if key == "Parent" then (string.match(path, "^(.*)/") :: string) else path .. "/" .. key)
		end,
	})
end

local AnimalInfo = run("src/shared/AnimalInfo")
local OfflineFarm = run("src/server/Services/OfflineFarm")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function near(a: number, b: number): boolean
	return math.abs(a - b) < 1e-3
end

local function trough(amount: number)
	local t = { left = amount }
	function t.take(n: number): number
		local got = math.min(n, t.left)
		t.left -= got
		return got
	end
	return t
end
local function animal(variant: string, water: { any }, food: { any }, appetite: number?)
	local info = AnimalInfo.derive(variant, 1)
	local function takes(list)
		local out = {}
		for _, t in list do
			table.insert(out, t.take)
		end
		return out
	end
	return { rec = { water = info.maxWater, food = info.maxFood, grow = 0 }, info = info, appetite = appetite or 1, water = takes(water), food = takes(food) }
end

local HOUR, DAY = 3600, 86400
check("everything runs at 25%", AnimalInfo.OFFLINE_GROWTH == 0.25 and AnimalInfo.OFFLINE_APPETITE == 0.25)

local cow = animal("Cow_Holstein", {}, {})
OfflineFarm.run({ cow }, 600)
check("twice the harvest time grows half the item", near(cow.rec.grow, 150), cow.rec.grow)
OfflineFarm.run({ cow }, 600)
check("four times the harvest time makes it ready", near(cow.rec.grow, 300), cow.rec.grow)

cow = animal("Cow_Holstein", {}, {})
OfflineFarm.run({ cow }, HOUR)
check("an hour takes a quarter of the usual, and half of that in food once the item is ready", near(cow.rec.water, 130) and near(cow.rec.food, 120 - 6.25 * (1200 + 2400 / 2) / 3600), cow.rec.water .. ", " .. cow.rec.food)

cow = animal("Cow_Holstein", {}, {}, 0.5)
OfflineFarm.run({ cow }, HOUR)
check("a better pasture counts too", near(cow.rec.water, 135), cow.rec.water)

cow = animal("Cow_Holstein", {}, {})
cow.rec.water, cow.rec.food = 0, 0
OfflineFarm.run({ cow }, 1200)
check("starved, it grows at half of that", near(cow.rec.grow, 150), cow.rec.grow)
OfflineFarm.run({ cow }, 365 * DAY)
check("a year without anything: empty, and one item", cow.rec.water == 0 and cow.rec.food == 0 and cow.rec.grow == 300)

for _, days in { 1 / 24, 1, 7, 365 } do
	local w, f = trough(1e7), trough(1e7)
	cow = animal("Cow_Holstein", { w }, { f })
	OfflineFarm.run({ cow }, days * DAY)
	local drunk = 1e7 - w.left + 140 - cow.rec.water
	local eaten = 1e7 - f.left + 120 - cow.rec.food
	check(string.format("%.2f days: uses exactly 25%%, and is fed", days), near(drunk, 10 * 24 * days) and near(eaten, 6.25 * (1200 + (days * DAY - 1200) / 2) / 3600) and cow.rec.water > 105 and cow.rec.food > 90, drunk .. ", " .. eaten)
end

local f = trough(1000)
local ready, growing = animal("Cow_Holstein", {}, { f }), animal("Cow_Holstein", {}, { f })
ready.rec.grow = 300
OfflineFarm.run({ ready, growing }, 600)
check("at one trough each eats at its own speed", near(120 - ready.rec.food, 6.25 / 12) and near(120 - growing.rec.food, 6.25 / 6), ready.rec.food .. ", " .. growing.rec.food)
ready.rec.grow = 0
local before = ready.rec.food
OfflineFarm.run({ ready }, 600)
check("harvested, it eats as usual again", near(before - ready.rec.food, 6.25 / 6))
local none = table.clone(growing.info)
none.product = nil
check("one that gives nothing never slows down", AnimalInfo.eatingSeconds(none, 300, 1, 60) == 60)

local w1, w2 = trough(50), trough(100)
local a, b = animal("Cow_Holstein", { w1, w2 }, {}), animal("Cow_Holstein", { w1, w2 }, {})
OfflineFarm.run({ a, b }, 18 * HOUR)
-- 360 needed, and there are 280 in them and 150 in the troughs.
check("two share the troughs until they are empty", near(w1.left + w2.left + a.rec.water + b.rec.water, 70), w1.left + w2.left + a.rec.water + b.rec.water)
OfflineFarm.run({ a, b }, 10 * DAY)
check("then they run dry", w1.left == 0 and w2.left == 0 and a.rec.water == 0 and b.rec.water == 0)

local farm = {}
local big = trough(1e6)
for i = 1, 300 do
	farm[i] = animal("Cow_Holstein", { big, big, big }, { big, big, big })
end
local t0 = os.clock()
OfflineFarm.run(farm, 30 * DAY)
check("300 animals for a month work out fast", os.clock() - t0 < 0.5, string.format("%.0f ms", (os.clock() - t0) * 1000))

local function herd(hungry: number, thirsty: number, fine: number): string?
	local list = {}
	local function add(count: number, food: number, water: number)
		for _ = 1, count do
			local one = animal("Cow_Holstein", {}, {})
			one.rec.food, one.rec.water = one.info.maxFood * food, one.info.maxWater * water
			one.near = { food = false, water = false }
			table.insert(list, one)
		end
	end
	-- Low on both, but with a full trough of each to walk to.
	add(2, 0, 0)
	for _, one in list do
		one.near = { food = true, water = true }
	end
	add(hungry, 0.2, 1)
	add(thirsty, 1, 0)
	add(fine, 0.21, 0.21)
	return OfflineFarm.report(list)
end
check("says nothing when none need anything", herd(0, 0, 3) == nil and herd(0, 0, 0) == nil)
for _, case in {
	{ 1, 0, "1 animal is hungry! Fill the food troughs on your farm." },
	{ 0, 4, "4 animals are thirsty! Fill the water troughs on your farm." },
	{ 3, 1, "3 animals are hungry and 1 is thirsty! Fill the food and water troughs on your farm." },
} :: { { any } } do
	local said = herd(case[1], case[2], 2)
	check("tells the owner on joining", said == case[3], said)
end

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
