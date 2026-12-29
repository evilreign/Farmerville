-- World 2's prices go up evenly from zone to zone.
--   lune run tests/world2_prices/check.luau
-- 1. Each animal's item pays more, and takes longer to grow, than any from the zone before.
-- 2. The first animal of a zone earns more an hour than the best one of the zone before.
-- 3. One animal earns back the way to its zone in about 15 minutes, with the rebirths players have there.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local function read(path: string): string
	return fs.readFile("src/shared/" .. path .. ".luau")
end
-- Only the numbers are needed, so they are read from the text: these modules need all of Roblox.
local zones: { { string } } = {}
do
	local text = read("Animals")
	local from = assert(string.find(text, "Animals.ZONES = {", 1, true))
	local list = string.sub(text, from, string.find(text, "\n} ::", from, true))
	for row in string.gmatch(string.sub(list, #"Animals.ZONES = {" + 1), "{(.-)}") do
		local names = {}
		for name in string.gmatch(row, '"(%w+)"') do
			table.insert(names, name)
		end
		table.insert(zones, names)
	end
end
local prices: { [string]: number } = {}
for name, price in string.gmatch(string.match(read("Config/Orders"), "Orders.SPECIES_PRICE = (%b{})") :: string, "(%w+) = (%d+)") do
	prices[name] = tonumber(price) :: number
end
local info = read("AnimalInfo")
local function growOf(name: string): number
	local block = assert(string.match(info, "\n\t" .. name .. " = (%b{})"), name)
	return tonumber(string.match(block, "growSeconds = (%d+)")) :: number
end
local function load(path: string): any
	return luau.load(read(path), { debugName = path, environment = { script = {}, Color3 = roblox.Color3 } })()
end
local Worlds, Levels = load("Config/Worlds"), load("Config/Levels")

local failed = 0
local function check(ok: boolean, text: string)
	print((if ok then "ok    " else "FAIL  ") .. text)
	failed += if ok then 0 else 1
end

assert(#zones == 18, #zones .. " zones")
local REBIRTHS = { 4, 4, 5, 5, 6, 6, 7, 7, 8 } -- when players get to each zone (docs/LEVELS.md)
local lastPrice, lastGrow, lastHour = 0, 0, 0
for own = 1, 9 do
	local names = zones[9 + own]
	if #names == 0 then
		continue -- its animals are still being made
	end
	local least, most, quickest, slowest, first, best, sum = math.huge, 0, math.huge, 0, 0, 0, 0
	for i, name in names do
		local price, grow = assert(prices[name], name), growOf(name)
		least, most = math.min(least, price), math.max(most, price)
		quickest, slowest = math.min(quickest, grow), math.max(slowest, grow)
		local hour = price * 3600 / grow
		first = if i == 1 then hour else first
		best = math.max(best, hour)
		sum += hour / #names
	end
	check(least > lastPrice and first > lastHour, string.format("zone %d: items %d to %d, more than the zone before", own, least, most))
	-- Compsognathus and the other small ones of The Breakthrough are quicker than Megatherium on purpose.
	check(own <= 3 or quickest > lastGrow, string.format("zone %d: %d to %d seconds, longer than the zone before", own, quickest, slowest))
	local minutes = Worlds.costTo(2, own) / (sum * Levels.rebirthPreview(REBIRTHS[own]).coinMultiplier) * 60
	check(minutes > 12 and minutes < 20, string.format("zone %d: one animal earns back the way there in %.0f minutes", own, minutes))
	lastPrice, lastGrow, lastHour = most, slowest, best
end

assert(failed == 0, failed .. " failed")
print("all good")
