-- The leaderboards behind the spawn (src/server/World/Leaderboards.luau, WorldLayout.LEADERBOARDS_CFRAME).
--   lune run tests/leaderboards/place.luau
-- Puts them up in the real village and market with the models from assets/Props, and checks that they face the
-- market with their words in front of the wood, clear of the paths, the spawn, Hank's stall, his truck and
-- each other, that nothing grows on or before them, and that doing it twice changes nothing.
local fs = require("@lune/fs")
local process = require("@lune/process")
local T = require("../village_props/world")
local Vector3 = T.Vector3
local failed = 0
local function check(what: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. what .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
for _, name in { "Props", "Flowers", "Trees", "Bushes", "Rocks", "Lamps", "Grass" } do
	local into = T.category(name)
	for _, file in fs.readDir("assets/" .. name) do
		if string.match(file, "%.glb$") and (not string.match(file, "^FarmPack_") or file == "FarmPack_Leaderboards.glb") then
			for model, parts in T.readGlb("assets/" .. name .. "/" .. file) do
				T.template(into, model, parts)
			end
		end
	end
end
local world = T.Instance.new("Folder")
world.Name = "World"
world.Parent = T.place
local shared = T.replicated.Shared
local WL, Config = T.load(shared.Config.WorldLayout), T.load(shared.Config.Leaderboards)
T.load(T.node("src/server/World/Nature")).build(world)
T.load(T.node("src/server/World/Village")).build(world)
-- As in a world that was baked before there were boards.
local bush = T.Instance.new("Model")
bush.Name = "OldBush"
local stem = T.Instance.new("Part")
stem.CFrame, stem.Parent = WL.LEADERBOARDS_CFRAME, bush
bush.PrimaryPart = stem
bush.Parent = world.Nature:FindFirstChild("Bushes")

local Boards = T.load(T.node("src/server/World/Leaderboards"))
local parts = Boards.ensure(world)
local again = Boards.ensure(world)
local folders = 0
for _, c in world:GetChildren() do
	folders += if c.Name == "Leaderboards" then 1 else 0
end
check("there is one set of boards, also after a second time", folders == 1 and again.money ~= nil and parts.money ~= again.money)
check("the bush of an older bake is gone", bush.Parent == nil)

local spawn, hank = WL.SPAWN_CFRAME.Position, WL.TRADING_POST_CFRAME.Position
local Truck = T.load(shared.Config.OrderTruck)
-- How close the truck comes to a box, standing with its tailgate down or on its way: both in steps of a stud.
local function truckGap(lo, hi, frame)
	local least = math.huge
	for _, phase in { "leaving", "coming" } do
		for t = 0, if phase == "leaving" then Truck.LEAVING else Truck.COMING, 0.1 do
			local pose = Truck.pose(phase, t).frame
			for x = -3.2, 3.2, 0.8 do
				for z = -7.2, 9.2, 0.8 do
					local p = frame:PointToObjectSpace((pose * T.CFrame.new(x, 0, z)).Position)
					local dx, dz = math.max(lo.X - p.X, 0, p.X - hi.X), math.max(lo.Z - p.Z, 0, p.Z - hi.Z)
					least = math.min(least, math.sqrt(dx * dx + dz * dz))
				end
			end
		end
	end
	return least
end
local boxes = {}
for i, board in Config.LIST do
	local text = again[board.id]
	local model = text.Parent
	local spot = WL.leaderboard(i)
	local wood = model:FindFirstChild("Board", true)
	local look = text.CFrame.LookVector
	check(board.id .. ": faces the market", look:Dot(-Vector3.new(text.CFrame.Position.X, 0, text.CFrame.Position.Z).Unit) > 0.9, look)
	local ribbons = model:FindFirstChild("Rosettes", true)
	local ahead = spot:PointToObjectSpace(text.CFrame.Position).Z
	check(board.id .. ": the words are in front of the wood and the ribbons", ahead < spot:PointToObjectSpace(ribbons.CFrame.Position).Z and spot:PointToObjectSpace(ribbons.CFrame.Position).Z < spot:PointToObjectSpace(wood.CFrame.Position).Z)
	check(board.id .. ": as big as the wood", math.abs(text.Size.X / text.Size.Y - 770 / 790) < 0.01 and math.abs(text.Size.X - 6.62) < 0.05, text.Size)
	local lo, hi = T.bounds(T.partsOf(model), spot)
	check(board.id .. ": stands on the ground", math.abs(lo.Y) < 0.6 and hi.Y < 17, lo.Y)
	local path, near, stall = 99, 99, 99
	for _, x in { lo.X, hi.X } do
		for _, z in { lo.Z, hi.Z } do
			local p = (spot * T.CFrame.new(x, 0, z)).Position
			path, near, stall = math.min(path, (WL.distanceToPath(p.X, p.Z))), math.min(near, (p - spawn).Magnitude), math.min(stall, (p - hank).Magnitude)
		end
	end
	check(board.id .. ": off the paths", path > 2, path)
	check(board.id .. ": room round the spawn", near > 12, near)
	check(board.id .. ": clear of Hank", stall > WL.TRADING_POST_RADIUS, stall)
	local truck = truckGap(lo, hi, spot)
	check(board.id .. ": room to walk between it and Hank's truck", truck > 2, truck)
	table.insert(boxes, { lo = lo, hi = hi, spot = spot })
end
T.load(T.node("src/server/World/TradingPost")).build(world)
for _, thing in world.TradingPost:GetChildren() do
	local lo, hi = T.bounds(T.partsOf(thing), T.CFrame.new())
	local truck = truckGap(lo, hi, T.CFrame.new())
	check("room to walk between Hank's truck and " .. thing.Name, truck > 2, truck)
end
check("from the left: money, earned, level", again.money.CFrame.Position.X > again.earned.CFrame.Position.X and again.earned.CFrame.Position.X > again.level.CFrame.Position.X)
for i = 1, 2 do
	local a, b = boxes[i], boxes[i + 1]
	local gap = math.huge
	for _, z in { b.lo.Z, b.hi.Z } do
		gap = math.min(gap, a.lo.X - a.spot:PointToObjectSpace((b.spot * T.CFrame.new(b.hi.X, 0, z)).Position).X)
	end
	check("boards " .. i .. " and " .. i + 1 .. " don't touch", gap > 0, gap)
end
local inWay = {}
for _, place in { world.Nature, world.Village } do
	for _, folder in place:GetChildren() do
		for _, m in folder:GetChildren() do
			if m:IsA("Model") then
				local at = WL.LEADERBOARDS_CFRAME:PointToObjectSpace(T.getPivot(m).Position)
				if math.abs(at.X) < 16 and at.Z < 3 and at.Z > -12 then
					table.insert(inWay, m.Name)
				end
			end
		end
	end
end
check("nothing stands on or before them", #inWay == 0, table.concat(inWay, ", "))
print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
