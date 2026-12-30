--!strict
-- What happened on a farm while its owner was out of the game: items kept growing, and
-- animals got hungry and thirsty and used up what was in their troughs. The speeds are
-- AnimalInfo.OFFLINE_GROWTH and OFFLINE_APPETITE. Only numbers, no Roblox services.
--
--   OfflineFarm.run(animals, seconds, playing?)   changes the animals' records, and calls `take` on
--                                       their troughs for all they ate and drank. playing: the
--                                       owner was in another world, so everything goes at full speed
--   OfflineFarm.report(animals)         what to tell the owner about how many are hungry or
--                                       thirsty, or nil when none are

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local AnimalInfo = require(ReplicatedStorage.Shared.AnimalInfo)

local OfflineFarm = {}

-- Takes up to `amount` out of a trough, and returns what there was.
export type Take = (amount: number) -> number
export type Resident = {
	rec: any, -- its AnimalRecord
	info: AnimalInfo.Needs,
	appetite: number, -- 1, or less with a better pasture
	water: { Take }, -- the troughs it can use, the nearest first
	food: { Take },
}

-- The time is gone through in steps, so that animals share a trough that runs out. Short
-- ones first, while items still grow. After that a few long ones do, however long it was.
local SHORT_STEP = 60
local SHORT_STEPS = 120
local LONG_STEPS = 100

-- What is left in it after using `used`. Like in the game, it goes to a trough once it is
-- needy, and fills up. In a long step that can be several times over.
local function after(level: number, max: number, used: number, troughs: { Take }): number
	level -= used
	if AnimalInfo.isNeedy(level, max) then
		for _, take in troughs do
			level += take(max - level)
			if level >= max - 1e-6 then
				break
			end
		end
	end
	return math.clamp(level, 0, max)
end

function OfflineFarm.run(animals: { Resident }, seconds: number, playing: boolean?)
	local appetite = if playing then 1 else AnimalInfo.OFFLINE_APPETITE
	local speed = if playing then 1 else AnimalInfo.OFFLINE_GROWTH
	local left = seconds
	local steps = 0
	local long = math.max(SHORT_STEP, (seconds - SHORT_STEP * SHORT_STEPS) / LONG_STEPS)
	while left > 0 do
		local dt = math.min(left, if steps < SHORT_STEPS then SHORT_STEP else long)
		steps += 1
		left -= dt
		for _, a in animals do
			local rec, info = a.rec, a.info
			local perHour = appetite * a.appetite / 3600
			local growth = speed * AnimalInfo.growthPace(rec.water, rec.food)
			local eating = AnimalInfo.eatingSeconds(info, rec.grow, growth, dt)
			rec.water = after(rec.water, info.maxWater, info.waterPerHour * dt * perHour, a.water)
			rec.food = after(rec.food, info.maxFood, info.foodPerHour * eating * perHour, a.food)
			rec.grow = math.min(info.growSeconds, rec.grow + dt * speed * AnimalInfo.growthPace(rec.water, rec.food))
		end
	end
end

-- `near`, by "food" and "water": it can get to some, so its owner needn't do anything.
function OfflineFarm.report(animals: { { rec: any, info: AnimalInfo.Needs, near: { [string]: boolean } } }): string?
	local hungry, thirsty = 0, 0
	for _, a in animals do
		hungry += if AnimalInfo.isLow(a.rec.food, a.info.maxFood) and not a.near.food then 1 else 0
		thirsty += if AnimalInfo.isLow(a.rec.water, a.info.maxWater) and not a.near.water then 1 else 0
	end
	if hungry == 0 and thirsty == 0 then
		return nil
	end
	local function are(count: number): string
		return if count == 1 then "is" else "are"
	end
	local first = if hungry > 0 then hungry else thirsty
	local text = first .. (if first == 1 then " animal " else " animals ") .. are(first) .. (if hungry > 0 then " hungry" else " thirsty")
	if hungry > 0 and thirsty > 0 then
		text ..= " and " .. thirsty .. " " .. are(thirsty) .. " thirsty"
	end
	local troughs = if thirsty == 0 then "food troughs" elseif hungry == 0 then "water troughs" else "food and water troughs"
	return text .. "! Fill the " .. troughs .. " on your farm."
end

return OfflineFarm
