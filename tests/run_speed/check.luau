-- How fast the Speed level makes a player run (src/shared/Config/Levels.luau).
--   lune run tests/run_speed/check.luau
-- 1. A new player runs at Roblox's own speed, and every level is faster than the one before.
-- 2. It is clearly faster than it was before 29 Dec from the first rebirth on, and never past 50.
-- 3. A led animal keeps up with the fastest player, also on a mount, without being put next to them.
local Levels = require("../../src/shared/Config/Levels")
local fs = require("@lune/fs")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function before(level: number): number
	return 16 + 20 * (1 - math.exp(-(level - 1) / 42))
end

check("a new player", Levels.runSpeed(1) == 16)
local rising, slower = true, nil
for level = 2, 700 do
	rising = rising and Levels.runSpeed(level) > Levels.runSpeed(level - 1)
	slower = slower or (if Levels.runSpeed(level) <= before(level) then level else nil)
end
check("each level is faster", rising)
check("no level is slower than it was", slower == nil, slower)
for _, level in { 1, 5, 10, 20, 30, 50, 100, 175, 250, 350, 700 } do
	print(string.format("      Speed %3d: %.1f, was %.1f", level, Levels.runSpeed(level), before(level)))
end
check("a sixth faster at the first limit", Levels.runSpeed(50) / before(50) > 1.16)
check("never past 50", Levels.runSpeed(1e6) <= 50)

-- LeadService needs a server, so its one formula is read from the file.
local source = fs.readFile("src/server/Services/LeadService.luau")
local base, from = source:match("return ([%d%.]+) %* math%.max%(1, playerSpeed / (%d+)%)")
local snap = tonumber(source:match("SNAP_DISTANCE = (%d+)"))
check("found how a led animal keeps up", base ~= nil and from ~= nil and snap ~= nil)
for _, speed in { 36, 50, 75 } do -- 75: the fastest player on the fastest mount
	local behind, moving = 0, 0
	for _ = 1, 200 do -- a look every quarter of a second
		moving = math.min(speed * 1.15, behind * base * math.max(1, speed / from))
		behind += (speed - moving) * 0.25
	end
	check(string.format("at %d studs a second the animal stays near", speed), behind + speed * 0.25 < snap, string.format("%.0f studs behind", behind))
end

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
