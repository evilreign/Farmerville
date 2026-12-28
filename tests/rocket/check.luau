-- The launch of the rocket: that its clips keep the times the game goes by, that the rocket fits
-- through the roof while the doors hang open, and that the roof is open before it gets there.
--   lune run tests/rocket/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function run(path: string): any
	return luau.load(fs.readFile(path), { debugName = path, injectGlobals = true, environment = { Vector3 = roblox.Vector3 } })()
end
local Times = run("src/shared/RocketTimes.luau")
local file = run("src/shared/Clips/Rocket.luau")
local launch, doors = file.clips.Rocket_Launch, file.clips.Rocket_Doors

local marks = {}
for _, clip in { launch, doors } do
	for _, key in clip.keys do
		for _, name in key.markers do
			marks[name] = key.t
		end
	end
end
local KEEP = {
	HatchOpen = "HATCH_OPEN", HatchShut = "HATCH_SHUT", Ignite = "IGNITE", Full = "FULL", Liftoff = "LIFTOFF", Gone = "GONE",
	Back = "BACK", Landed = "LANDED", DoorsOpen = "DOORS_OPEN", DoorsWide = "DOORS_WIDE", DoorsShut = "DOORS_SHUT",
}
for mark, name in KEEP do
	check(mark .. " comes when the game expects it", marks[mark] ~= nil and math.abs(marks[mark] - Times[name]) < 1e-3, marks[mark])
end
check("both clips last as long as the show", launch.keys[#launch.keys].t == Times.LAST and doors.keys[#doors.keys].t == Times.LAST)

-- The pose of a joint at a time, between its keys (straight, which is near enough here)
local function at(clip: any, joint: string, t: number): { number }
	local before, after = nil, nil
	for _, key in clip.keys do
		local pose = key.poses[joint]
		if pose and key.t <= t then
			before = { key.t, pose }
		elseif pose and not after then
			after = { key.t, pose }
		end
	end
	if not before or not after then
		return (before or after :: any)[2]
	end
	local x = (t - before[1]) / (after[1] - before[1])
	local out = {}
	for i = 1, 6 do
		out[i] = before[2][i] + (after[2][i] - before[2][i]) * x
	end
	return out
end

-- From world2_rocket.py and world2_rocketshaft.py; the shaft's height is Rocket.luau's SHAFT_BOTTOM.
local FINS, HOLE, NOSE, FEET, HINGES = 10.5, 11.8, 57.7, 2, 73.3
local room, shut, drift, low = math.huge, 0, 0, 0
for i = 0, Times.LAST * 20 do
	local t = i / 20
	local body = at(launch, "RocketBody", t)
	local tilt = math.rad(math.max(math.abs(body[1]), math.abs(body[3])))
	local aside = math.sqrt(body[4] ^ 2 + body[6] ^ 2)
	low = math.min(low, body[5])
	if body[5] > 1 then
		drift = math.max(drift, aside)
	end
	if FEET + body[5] + NOSE > HINGES - 13 and FEET + body[5] < HINGES + 70 then
		room = math.min(room, HOLE - FINS - aside - math.sin(tilt) * NOSE / 2)
		for d = 1, 8 do
			shut = math.max(shut, 88 + at(doors, "RocketDoor" .. d, t)[1])
		end
	end
end
check("it goes through the roof without touching it", room > 0.2, room)
check("the doors hang out of its way, both times", shut < 4, shut)
check("it stays on its feet", low > -0.15, low)
-- The flames fit the engine's bell where they hang when they are lit, and further down, but not
-- higher: there they would come out through its sides (world2_rocket.py has checked the shapes).
local script = fs.readFile("assets/blender/world2_rocket.py")
local tip, top = string.match(script, "FLAME_TIP, FLAME_TOP = ([%d%.]+), ([%d%.]+)")
for _, letter in { "A", "B", "C" } do
	local length = tonumber(string.match(script, '"Flame' .. letter .. '": %(([%d%.]+)')) :: number
	local out = length + tonumber(tip) :: number - tonumber(top) :: number
	local highest, lowest, tilt = -math.huge, math.huge, 0
	for i = Times.IGNITE * 20, Times.LANDED * 20 + 8 do
		local pose = at(launch, "RocketFlame" .. letter, i / 20)
		highest, lowest = math.max(highest, pose[5]), math.min(lowest, pose[5])
		tilt = math.max(tilt, math.abs(pose[1]), math.abs(pose[3]))
	end
	check("flame " .. letter .. " stays inside the bell of the engine", highest <= -out + 0.01 and lowest > -out - 0.8 and tilt <= 1, string.format("%.2f to %.2f, from %.2f", highest, lowest, -out))
end
check("the hatch is shut before the server holds the passenger", math.abs(at(launch, "RocketHatchL", Times.ABOARD)[2]) < 2)
check("and open when they walk in", at(launch, "RocketHatchL", Times.WALK_IN + 0.2)[2] < -70, at(launch, "RocketHatchL", Times.WALK_IN + 0.2)[2])

-- Every joint of the clips is one that the builder makes.
local builder = fs.readFile("src/server/World/World2/Rocket.luau")
local missing = {}
for joint in file.parents do
	if not string.find(builder, '"' .. string.gsub(joint, "%d$", "") .. '"', 1, true) then
		table.insert(missing, joint)
	end
end
check("the builder makes every joint", #missing == 0, table.concat(missing, ", "))

print(if failed == 0 then "all good" else failed .. " failed")
if failed > 0 then
	process.exit(1)
end
