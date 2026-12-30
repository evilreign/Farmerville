-- Changing lane in the chicken race, on the real RoosterRace.
--   lune run tests/lane_switch/check.luau
-- 1. One press eases out of the lane and into the next: no jerk, no overshoot, and over the line
--    between the two as soon as it ever was (it ran at 5.2 lanes a second before).
-- 2. However fast and in whatever order you press, also in a jump, you stay on the track, never
--    stop or turn at once, and end up in the lane you asked for.
-- 3. A jump changes nothing about it, and the next race on Auto goes on with it.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local roblox = require("@lune/roblox")
local Random = {
	new = function(seed: number)
		local x = seed % 2147483646 + 1
		local function n()
			x = x * 48271 % 2147483647
			return x / 2147483647
		end
		n()
		return {
			NextNumber = function(_, a: number?, b: number?)
				return (a or 0) + n() * ((b or 1) - (a or 0))
			end,
			NextInteger = function(_, a: number, b: number)
				return a + math.floor(n() * (b - a + 1))
			end,
		}
	end,
}
local cache: { [string]: any } = {}
local load
local function node(path: string): any
	return setmetatable({ path = path }, {
		__index = function(_, key)
			return if key == "Parent" then node((path:match("^(.*)/[^/]+$"))) else node(path .. "/" .. key)
		end,
	})
end
function load(path: string): any
	if cache[path] == nil then
		cache[path] = luau.load(luau.compile(fs.readFile(path .. ".luau")), {
			environment = {
				Random = Random, script = node(path), Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame,
				Color3 = roblox.Color3, Enum = roblox.Enum,
				require = function(n)
					return load(n.path)
				end,
			},
		})()
	end
	return cache[path]
end
local Race = load("src/shared/Training/RoosterRace")
local LEFT, RIGHT, JUMP = Race.LEFT, Race.RIGHT, Race.JUMP

local function across(presses: { [number]: number }, steps: number): ({ number }, any)
	local sim = Race.new(1, 1)
	local at = { [0] = sim.lanePos }
	for i = 1, steps do
		sim:step(presses[i])
		at[i] = sim.lanePos
	end
	return at, sim
end
-- The largest change of speed from one step to the next, in lanes a second.
local function jerk(at: { number }, steps: number): number
	local worst, before = 0, 0
	for i = 1, steps do
		local v = (at[i] - at[i - 1]) * 30
		worst = math.max(worst, math.abs(v - before))
		before = v
	end
	return worst
end

local one = across({ LEFT }, 30)
local half, there, most = 0, 0, 0
for i = 1, 30 do
	half = if half == 0 and one[i] > 2.5 then i else half
	there = if there == 0 and one[i] > 2.95 then i else there
	most = math.max(most, one[i])
end
check("one press: over the line in 3 steps, as before", half == 3, half)
check("one press: there in a third of a second", there > 0 and there <= 10, there)
check("one press: not past the lane", most <= 3 + 1e-9, most)
check("one press: gentler than the 5.2 it was", jerk(one, 30) < 5.2, jerk(one, 30))

local two = across({ RIGHT, [4] = LEFT, [7] = LEFT }, 40)
check("there and back and on: ends in the last lane", math.abs(two[40] - 3) < 0.01, two[40])
local quick = across({ LEFT, [4] = RIGHT }, 40)
check("back halfway: gentler than the 10.4 it was", jerk(quick, 40) < 10.4, jerk(quick, 40))
local jumped = across({ JUMP, LEFT }, 31)
local same = true
for i = 1, 30 do
	same = same and math.abs(jumped[i + 1] - one[i]) < 1e-9
end
check("the same in a jump", same)

local rng = Random.new(7)
local out, lost = 0, 0
for _ = 1, 3000 do
	local presses = {}
	for _ = 1, rng:NextInteger(1, 8) do
		presses[rng:NextInteger(1, 24)] = rng:NextInteger(1, 3)
	end
	local at, sim = across(presses, 45)
	for i = 1, 45 do
		out = math.max(out, 1 - at[i], at[i] - 3)
	end
	lost = math.max(lost, math.abs(at[45] - sim.lane))
end
check("any presses: never off the track", out < 0.02, out)
check("any presses: always where you asked", lost < 0.01, lost)

local _, sim = across({ LEFT }, 3)
local on = Race.carryOn(sim, 2, 1)
check("Auto goes on across the line", on.lanePos == sim.lanePos and on.laneV == sim.laneV and on.laneV > 0)

if failed > 0 then
	error(failed .. " failed")
end
print("All good")
