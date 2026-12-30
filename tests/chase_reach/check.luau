-- How close to a wild animal a chase starts, at every size.
--   lune run tests/chase_reach/check.luau
-- The zone must follow the body, never be larger than the old circle, and leave enough
-- room for the player to walk off to the staredown without the animal's head reaching them.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Vector2 = roblox.Vector2

local PADDING = 0.7
local function run(path: string, requires)
	return luau.load(fs.readFile(path), {
		debugName = path,
		environment = {
			script = { Parent = { Config = "Config", Parent = { AnimalNav = "AnimalNav" } } },
			require = function(name)
				return requires[name]
			end,
			Enum = roblox.Enum,
			Vector2 = Vector2,
			Vector3 = roblox.Vector3,
			Color3 = roblox.Color3,
			CFrame = roblox.CFrame,
			NumberRange = roblox.NumberRange,
		},
	})()
end
local Config = run("src/shared/Chase/Config.luau", {})
local Reach = run("src/shared/Chase/ChaseReach.luau", { Config = Config, AnimalNav = { PADDING = PADDING } })

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Width and length at size 1, from assets/Animals/*.glb.
local ANIMALS = { Anaconda = { 1.9, 16.2 }, KingCobra = { 2.1, 7.2 }, Long = { 2.6, 7.5 }, Round = { 1.6, 2 }, Winged = { 6, 3 } }
for name, dims in ANIMALS do
	for _, size in { 1, 1.75, 3.5, 5.5, 12 } do
		local half = dims[1] * size / 2
		local long = math.max(half, dims[2] * size / 2) -- as AnimalNav.body has it
		local body = { side = half + PADDING, spine = long - half }
		for _, trigger in { Config.TRIGGER_DISTANCE, Config.TRIGGER_DISTANCE_MIN } do
			local look = Vector2.new(0.6, 0.8)
			local farthest = {}
			local inside, larger, gap = 0, false, math.huge
			for degrees = 0, 359 do
				local a = math.rad(degrees)
				local dir = Vector2.new(look.X * math.cos(a) - look.Y * math.sin(a), look.X * math.sin(a) + look.Y * math.cos(a))
				local last = 0
				for step = 0, (long + 8) * 10 do
					if Reach.inside(dir * (step / 10), look, body, trigger) then
						last = step / 10
					end
				end
				farthest[degrees] = last
				larger = larger or last > long + trigger + 1e-6
				inside += last * last / 360
				-- From there, how far from its nose the walk-off ends.
				gap = math.min(gap, last + Config.STANDOFF_WALK_SPEED * Config.STANDOFF_WALK_MAX - long)
			end
			local title = string.format("%s %gx, %g studs: ", name, size, trigger)
			check(title .. "never larger than a circle", not larger)
			check(title .. "never through its flank", farthest[90] >= half + math.min(trigger, 1) - 0.11, farthest[90])
			check(title .. "the staredown keeps its distance", gap >= Config.STANDOFF_GAP - 0.11, string.format("%.1f", gap))
			if dims[2] < dims[1] * 2.5 then
				continue -- as good as round
			end
			check(title .. "smaller", inside < 0.75 * (long + trigger) ^ 2, string.format("%.0f%% of a circle's area, %.1f to the side instead of %.1f", 100 * inside / (long + trigger) ^ 2, farthest[90], long + trigger))
		end
	end
end
print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
