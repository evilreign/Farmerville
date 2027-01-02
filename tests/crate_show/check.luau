-- A crate opening: that the wheel stops on the item the server picked, shows only what can be in
-- that crate, and that the camera sees all of it on every screen.
--   lune run tests/crate_show/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function run(path: string): any
	return luau.load(fs.readFile(path), { debugName = path, injectGlobals = true, environment = { Color3 = roblox.Color3, Vector3 = roblox.Vector3 } })()
end
local CrateSpin = run("src/client/UI/CrateSpin.luau")
local PrizeSpin = run("src/client/UI/PrizeSpin.luau")
local clips = run("src/shared/Clips/Decor.luau").clips
local rigs = run("src/shared/Config/DecorRigs.luau")

local rng = { NextInteger = function(_, lo: number, hi: number)
	return math.random(lo, hi)
end }

-- The clip and the show go by the same clock.
local marks = {}
for _, key in clips.Crate_Drop.keys do
	for _, name in key.markers do
		marks[name] = key.t
	end
end
check("it lands when the clip does", marks.Land == CrateSpin.LAND and marks.Again == CrateSpin.AGAIN and marks.Open == CrateSpin.OPEN)
check("the wheel comes out of an open crate", CrateSpin.WHEEL >= CrateSpin.OPEN)
for id in rigs do
	if string.find(id, "^crate_") then
		check(id .. " has a lid that opens", rigs[id].joints ~= nil and rigs[id].joints[2][1] == "CrateLid")
	end
end

-- As in client/CrateShow.luau: which item is nearest to the top.
for _, count in { 8, 9, 10, 12, 18, 40 } do
	local ids = {}
	for i = 1, count do
		ids[i] = "item" .. i
	end
	local right, whole, clear = true, true, true
	for _ = 1, 300 do
		local chosen = ids[math.random(count)]
		local order = CrateSpin.order(ids, chosen, rng)
		local seen, n = {}, 0
		for _, id in order do
			if not seen[id] then
				seen[id] = true
				n += 1
			end
		end
		whole = whole and n == count and #order == count
		local spin = PrizeSpin.plan(CrateSpin.PACE)
		local left = spin.at(spin.total)
		right = right and math.abs(left) < 1e-6 and order[math.round(left) % #order + 1] == chosen
		-- No two of them in one place at any time
		left = spin.at(math.random() * spin.total)
		local slots = math.min(count, CrateSpin.SLOTS)
		local at = {}
		for i = 0, count - 1 do
			local offset = (i - left + count / 2) % count - count / 2
			if math.abs(offset) <= slots / 2 then
				local x, y = CrateSpin.slot(offset, slots, 1)
				for _, other in at do
					clear = clear and math.sqrt((x - other[1]) ^ 2 + (y - other[2]) ^ 2) > CrateSpin.ITEM
				end
				table.insert(at, { x, y })
			end
		end
		clear = clear and #at >= slots - 1
	end
	check(count .. " items: stops on the picked one", right)
	check(count .. " items: each once a round", whole)
	check(count .. " items: none in another's place", clear)
end

-- The bottom of the wheel is in the crate, where items change without anybody seeing it.
local _, low = CrateSpin.slot(CrateSpin.SLOTS / 2, CrateSpin.SLOTS, 1)
check("the bottom of the wheel is in the crate", low + CrateSpin.ITEM * 1.12 / 2 < CrateSpin.DARK and low - CrateSpin.ITEM / 2 > -0.3, low)
local _, gathered = CrateSpin.slot(0, CrateSpin.SLOTS, 0)
check("so are they all before and after", gathered + CrateSpin.ITEM * 1.12 / 2 < CrateSpin.DARK and gathered - CrateSpin.ITEM * 1.12 / 2 > -0.3, gathered)
local _, high = CrateSpin.slot(0, CrateSpin.SLOTS, 1)
check("the top is in the picture", high + CrateSpin.ITEM * CrateSpin.FRONT / 2 < CrateSpin.TOP and CrateSpin.WON_AT + CrateSpin.WON / 2 < CrateSpin.TOP)
check("the sides are in the picture", CrateSpin.RADIUS + CrateSpin.ITEM / 2 < CrateSpin.SIDE)
for name, size in { computer = { 1920, 1080 }, phone = { 844, 390 }, upright = { 390, 844 }, tablet = { 1024, 768 } } do
	local d = CrateSpin.distance(size[1] / size[2], 70)
	check("the camera on a " .. name, d > 7 and d < 28, string.format("%.1f studs", d))
end

-- Several beside each other: further back, and never closer than for one.
for _, aspect in { 16 / 9, 390 / 844 } do
	local one, two = CrateSpin.distance(aspect, 70), CrateSpin.distance(aspect, 70, 4.5)
	check("two crates fit", two >= one and (two - 0.5) * math.tan(math.rad(35)) * aspect >= CrateSpin.SIDE + 4.5 - 1e-6, string.format("%.1f studs", two))
end
-- At the end it goes into the ground, with its lid open: that is hinged 3.3 studs up and 4 long.
check("it sinks from where it stands until nothing of it is left", CrateSpin.sunk(0) == 0 and CrateSpin.sunk(CrateSpin.SINK) > 3.3 + 4)
check("the item is home before the crate is gone", CrateSpin.LEAVE < CrateSpin.SINK)
-- The server keeps a crate's place free of others until it is gone.
local stands = tonumber(string.match(fs.readFile("src/server/Services/CrateService.luau"), "CrateService%.STANDS = ([%d%.]+)")) :: number
local lasts = CrateSpin.WHEEL + PrizeSpin.plan(CrateSpin.PACE).total + CrateSpin.REVEAL + CrateSpin.HOLD + CrateSpin.SINK
check("the server knows how long it stands there", stands >= lasts and stands < lasts + 2, string.format("%.2f of %.0f seconds", lasts, stands))

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
