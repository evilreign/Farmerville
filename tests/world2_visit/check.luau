-- Admins can look round World 2 while it is locked, and nobody else can
-- (src/server/Services/TravelService.luau, AdminList.luau).
--   lune run tests/world2_visit/check.luau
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

-- A script tree with only names in it: require loads the real file unless a stand-in is given.
local modules: any = {}
local function node(name: string, path: string): any
	local self: any = { Name = name, path = path }
	function self.WaitForChild(_, child)
		return self[child]
	end
	function self.FindFirstChild(_, child)
		return if modules[child] or fs.isFile(path .. "/" .. child .. ".luau") then self[child] else nil
	end
	return setmetatable(self, { __index = function(_, key)
		if key == "Parent" then
			return node("", (string.gsub(path, "/[^/]+$", "")))
		end
		return node(key, path .. "/" .. key)
	end })
end
-- What lune's Roblox library lacks
local CFrame = setmetatable({ lookAt = function(at, to)
	local back = (at - to).Unit
	local right = roblox.Vector3.yAxis:Cross(back).Unit
	return roblox.CFrame.fromMatrix(at, right, back:Cross(right), back)
end }, { __index = roblox.CFrame })

local ground: { any } = {} -- where there is ground
local workspace = { GetAttribute = function() end, FindFirstChildOfClass = function()
	return {}
end, Raycast = function(_, from, way)
	for _, at in ground do
		local d = at - from
		if (d.X * d.X + d.Z * d.Z) < 1 and d.Y <= 0 and d.Y >= way.Y then
			return { Position = at }
		end
	end
	return nil
end }
local services: any = { ReplicatedStorage = { Shared = node("Shared", "src/shared"), WaitForChild = function(self, child)
	return self[child]
end }, Workspace = workspace, RunService = { IsStudio = function()
	return true
end }, TeleportService = { TeleportInitFailed = { Connect = function() end } } }
local function load(path: string): any
	local env = {
		script = node("", (string.gsub(path, "%.luau$", ""))),
		task = { spawn = function() end }, -- PlaceTravel tells the other servers that this one is open
		game = { GetService = function(_, name)
			return services[name]
		end },
		workspace = workspace,
		CFrame = CFrame,
		RaycastParams = { new = function()
			return {}
		end },
		typeof = function(v)
			return if type(v) == "table" then "Instance" else typeof(v)
		end,
		require = function(which)
			local name = which.Name
			if modules[name] == nil then
				modules[name] = load(which.path .. ".luau")
			end
			return modules[name]
		end,
		warn = function(...)
			check("no warning", false, table.concat({ ... }, " "))
		end,
		Vector3 = roblox.Vector3,
		Vector2 = roblox.Vector2,
		Color3 = roblox.Color3,
		Enum = roblox.Enum,
	}
	return luau.load(luau.compile(fs.readFile(path)), { debugName = path, environment = env :: any })()
end

local usePortal: any, provider: any
modules.Net = {
	register = function(_, f)
		usePortal = f
	end,
	addStateProvider = function(f)
		provider = f
	end,
	fail = function(e)
		return { ok = false, error = e }
	end,
	check = { int = function(n)
		return n
	end },
}
modules.Admins = { "Boss" }
local unlocks: any = {} -- by player's name (tests/mine checks how they are got)
modules.PlayerData = { get = function(who)
	unlocks[who.Name] = unlocks[who.Name] or {}
	return { unlocks = unlocks[who.Name] }
end }
local Travel = load("src/server/Services/TravelService.luau")
local Worlds = modules.Worlds
Travel.start()
local travelTo = usePortal -- the rocket registers its own request in its place

local function player(name: string, perks: boolean): any
	local root: any = { Parent = true, CFrame = Travel.spots(0).portal, Size = roblox.Vector3.new(2, 2, 1), IsA = function()
		return true
	end }
	local character = { Parent = true, FindFirstChild = function()
		return root
	end, FindFirstChildOfClass = function()
		return { Health = 100, HipHeight = 2, RigType = roblox.Enum.HumanoidRigType.R15 }
	end, PivotTo = function(_, cf)
		root.CFrame = cf
	end }
	return {
		Name = name,
		Character = character,
		root = root,
		perks = perks,
		GetAttribute = function(self, attribute)
			return if attribute == "AdminPerksOn" then self.perks else nil
		end,
		RequestStreamAroundAsync = function() end,
	}
end
local function shown(who: any): any
	local state: any = {}
	provider(who, state)
	return state.worlds
end

local boss, plain, cheat = player("boss", true), player("Boss", false), player("Somebody", true)
Worlds.get(2).open = false -- as it was at first, for admins alone; at the end as it is now

-- An older place, without the cave
check("no ground: an admin can't go either", usePortal(boss, { worldId = 2 }).ok == false and Travel.worldOf(boss) == 0)
check("no ground: locked in an admin's menu too", shown(boss)["2"] == false)

-- World 2 has a roof as well. Rays down stop at the first they meet, so it comes first.
local FLOOR, ROOF = roblox.Vector3.new(0, 2, 0), roblox.Vector3.new(0, 80, 0)
table.insert(ground, Travel.spots(2).arrival.Position + ROOF)
for world = 0, 2 do
	table.insert(ground, Travel.spots(world).arrival.Position + FLOOR)
end
for _, who in { plain, cheat } do
	local result = usePortal(who, { worldId = 2 })
	check((if who == plain then "an admin without their perks" else "anyone else") .. " is refused", not result.ok and Travel.worldOf(who) == 0, result.error)
	check("...and sees it locked", shown(who)["2"] == false and shown(who)["0"] and shown(who)["1"])
end
check("closed for the game itself (tickets)", not Travel.isReady(2))
check("a portal is built there, for the way back", Travel.isBuilt(2))
check("an admin sees it open", shown(boss)["2"] == true)
check("World 3 stays closed for an admin", shown(boss)["3"] ~= true and not usePortal(boss, { worldId = 3 }).ok)

local moves = {}
Travel.onTravel(function(_, from, to)
	table.insert(moves, from .. ">" .. to)
end)
local result = usePortal(boss, { worldId = 2 })
check("an admin gets there", result.ok and Travel.worldOf(boss) == 2, result.error)
local layout = modules.World2Layout
check("...on the floor of the cave, not on its roof", math.abs(boss.root.CFrame.Position.Y - 5) < 1.5, boss.root.CFrame.Position.Y)
check("...in the hub", layout.zoneAt(boss.root.CFrame.Position) == 0)
check("...within reach of the way back", (boss.root.CFrame.Position - Travel.spots(2).portal.Position).Magnitude < Travel.PORTAL_REACH)

local arrived = boss.root.CFrame
for _, zone in layout.ZONES do
	boss.root.CFrame = roblox.CFrame.new(layout.toWorld(0, 3, (zone.top + zone.bottom) / 2))
	if Travel.worldOf(boss) ~= 2 or layout.zoneAt(boss.root.CFrame.Position) ~= zone.id then
		check("zone " .. zone.id .. " belongs to World 2", false, Travel.worldOf(boss))
	end
end
boss.root.CFrame = arrived
boss.perks = false
result = usePortal(boss, { worldId = 0 })
check("back to the farm, even with the perks off", result.ok and Travel.worldOf(boss) == 0, result.error)
check("...and then it is locked again", not usePortal(boss, { worldId = 2 }).ok)
check("both trips are told", table.concat(moves, " ") == "0>2 2>0", table.concat(moves, " "))

-------------------------------------------------------------------------------
-- The barriers between the zones (who gets through: tests/valleys and tests/ticket_refund)
-------------------------------------------------------------------------------
services.CollectionService = { GetTagged = function()
	return {}
end, GetInstanceAddedSignal = function()
	return { Connect = function() end }
end }
local builder = fs.readFile("src/server/World/World2/init.luau")
check("the builder uses that tag", string.find(builder, 'AddTag("W2_Barrier")', 1, true) ~= nil)

-------------------------------------------------------------------------------
-- The dark shell round the cave, which hides the sky while the rock comes in
-------------------------------------------------------------------------------
do
	local beat: any
	local place: any = roblox.Instance.new("Folder")
	local camera = { CFrame = roblox.CFrame.new(0, 10, 0) }
	services.RunService = { Heartbeat = { Connect = function(_, f)
		beat = f
	end } }
	services.Lighting = {}
	services.ReplicatedStorage.WaitForChild = function(self, name)
		return self[name]
	end
	local env: any = {
		script = node("", "src/client/World2Light"),
		game = { GetService = function(_, name)
			return services[name]
		end },
		workspace = setmetatable({}, { __index = function(_, key)
			if key == "CurrentCamera" then
				return camera
			end
			return function(_, name)
				return place:FindFirstChild(name)
			end
		end }),
		require = function(module)
			return if module.Name == "Signal" then luau.load(fs.readFile("src/client/Signal.luau"))() else layout
		end,
		Instance = roblox.Instance,
		Vector3 = roblox.Vector3,
		CFrame = roblox.CFrame,
		Color3 = roblox.Color3,
		Enum = roblox.Enum,
	}
	-- Lune's parts can't go into a stand-in for workspace, so they go into the folder.
	local source = string.gsub(fs.readFile("src/client/World2Light.luau"), "Parent = workspace", "Parent = PLACE")
	env.PLACE = place
	luau.load(luau.compile(source), { debugName = "World2Light", environment = env })().start()
	beat(1)
	check("no shell on the farm", place:FindFirstChild("CaveShell") == nil)
	camera.CFrame = roblox.CFrame.new(layout.toWorld(0, 10, 0))
	beat(1)
	local shell = place:FindFirstChild("CaveShell")
	check("a shell at once in the cave, before the server's marks", shell ~= nil)
	local solid, long, lo, hi = 0, 0, roblox.Vector3.one * math.huge, roblox.Vector3.one * -math.huge
	for _, part in if shell then shell:GetChildren() else {} do
		solid += if part.CanCollide or part.CanQuery then 1 else 0
		long = math.max(long, part.Size.X, part.Size.Y, part.Size.Z)
		lo, hi = lo:Min(layout.toLocal(part.CFrame.Position - part.Size / 2)), hi:Max(layout.toLocal(part.CFrame.Position + part.Size / 2))
	end
	check("nothing to bump into, and no part too long for Roblox", solid == 0 and long <= 2048, long)
	local reach = layout.EDGE_WIDTH
	check("it lies outside all the rock", lo.X < -layout.VALLEY_HALF_WIDTH - reach and hi.X > layout.VALLEY_HALF_WIDTH + reach and lo.Z < layout.VALLEY_END_Z - reach and hi.Z > layout.HUB_RADIUS + reach and hi.Y > 200, lo)
	camera.CFrame = roblox.CFrame.new(0, 10, 0)
	beat(1)
	check("and it is gone outside", place:FindFirstChild("CaveShell") == nil)
end

-------------------------------------------------------------------------------
-- The rocket to World 3
-------------------------------------------------------------------------------
local hold: any = nil
local hatch = roblox.CFrame.new(layout.toWorld(-50, 15.5, -3590))
local prompt: any = { Parent = { CFrame = hatch }, Triggered = { Connect = function(_, f)
	hold = f
end } }
local tagged = { prompt }
services.CollectionService.GetTagged = function(_, tag)
	return if tag == "FV_RocketPrompt" then tagged else {}
end
services.Players = { GetPlayers = function()
	return { boss, plain }
end }
modules.TravelService = Travel
modules.Rocket = { PROMPT_TAG = "FV_RocketPrompt" }
local told: { string }, launches: { any } = {}, {}
modules.Net.notify = function(_, message)
	table.insert(told, message)
end
modules.Net.fireRocket = function(to, info)
	table.insert(launches, { to = to, info = info })
end
for _, who in { boss, plain } do
	local set = {}
	who.UserId = if who == boss then 1 else 2
	who.GetAttribute = function(self, name)
		return if name == "AdminPerksOn" then self.perks else set[name]
	end
	who.SetAttribute = function(_, name, value)
		set[name] = value
	end
end
-- Time passes only while the service waits. `during` looks on.
local clock, during = 0, nil :: ((number) -> ())?
local function loadRocket(): any
	usePortal = nil
	local source = fs.readFile("src/server/Services/RocketService.luau")
	source = string.gsub(source, "os%.clock", "CLOCK")
	local service = luau.load(luau.compile(source), { debugName = "RocketService", environment = {
		script = node("", "src/server/Services/RocketService"),
		game = { GetService = function(_, name)
			return services[name]
		end },
		require = function(which)
			if modules[which.Name] == nil then
				modules[which.Name] = load(which.path .. ".luau")
			end
			return modules[which.Name]
		end,
		CLOCK = function()
			return clock
		end,
		task = { wait = function(dt)
			clock += dt
			if during then
				during(clock)
			end
		end },
		CFrame = CFrame,
		Vector3 = roblox.Vector3,
		math = math,
		table = table,
	} :: any })()
	service.start()
	return service
end
local Times = load("src/shared/RocketTimes.luau")
modules.RocketTimes = Times
loadRocket()
local skip = usePortal
check("the rocket says Coming soon", prompt.ActionText == "Coming soon" and prompt.ObjectText == "Rocket to World 3", prompt.ActionText)

local before = plain.root.CFrame
hold(plain)
check("...to a player, and nothing happens", #told == 1 and #launches == 0 and plain.root.CFrame == before and string.find(told[1], "coming soon", 1, true) ~= nil, told[1])

boss.perks = true
local held, refused = nil :: any, nil :: any
during = function(t)
	if t > Times.ABOARD + 1 and not held then
		held = { anchored = boss.root.Anchored, at = hatch:PointToObjectSpace(boss.root.CFrame.Position) }
		refused = Travel.blocked(boss)
		hold(boss) -- once is enough
	end
end
hold(boss)
local stands = hatch:PointToObjectSpace(boss.root.CFrame.Position)
check("an admin can launch it to look at it, and everybody sees it", #launches == 2 and launches[1].info.userId == 1 and launches[1].info.trip == false, #launches)
check("...is held in the cabin on the way", held.anchored and math.abs(held.at.X) < 0.1 and held.at.Z < -8 and held.at.Y > -1 and held.at.Y < 1, held.at)
check("...can't be teleported out of it", refused ~= nil, refused)
check("...and stands at the hatch again after it", clock > Times.GONE - 0.1 and clock < Times.GONE + 0.2 and boss.root.Anchored == false and stands.Z > 3 and math.abs(stands.Y - held.at.Y) < 0.1, clock)
check("...free to do anything else", not boss:GetAttribute("InRocket") and not boss:GetAttribute("InMinigame") and Travel.blocked(boss) == nil and string.find(told[#told], "coming soon", 1, true) ~= nil, told[#told])

during = function(t)
	if t > 6 then
		skip(boss)
	end
end
clock = 0
hold(boss)
check("skipping it ends it", clock < 6.3 and not boss:GetAttribute("InRocket"), clock)
clock = 0
during = function(t)
	if t > 6 then
		boss.Character = nil -- they reset
	end
end
local body = boss.Character
hold(boss)
check("nobody is stuck in it when they reset", clock < 6.3 and not boss:GetAttribute("InRocket") and not boss:GetAttribute("InMinigame") and Travel.blocked(boss) == nil, clock)
boss.Character, during = body, nil

-- Once World 3 is open and built, the same prompt flies there.
Worlds.get(3).open = true
local spots = Travel.spots
local landing = roblox.CFrame.new(20000, 0, 0)
Travel.spots = function(world)
	return if world == 3 then { arrival = landing, portal = landing } else spots(world)
end
table.insert(ground, landing.Position + FLOOR)
loadRocket()
check("when World 3 opens it says Fly", prompt.ActionText == "Fly", prompt.ActionText)
hold(plain)
check("...and takes a player there", Travel.worldOf(plain) == 3 and launches[#launches].info.trip == true and not plain:GetAttribute("InRocket"), told[#told])

-- World 2 open to everyone, as it is now
Travel.spots = spots
Worlds.get(3).open, Worlds.get(2).open = false, true
local someone = player("Somebody else", false)
result = travelTo(someone, { worldId = 2 })
check("a player who hasn't linked it hears that there is a way", not result.ok and result.error == Worlds.get(2).unlockHint and shown(someone)["2"] == false, result.error)
unlocks[someone.Name] = { mine = true, world2 = true }
check("linked, their portals go there", shown(someone)["2"] and travelTo(someone, { worldId = 2 }).ok and Travel.worldOf(someone) == 2)
check("...into the hub", layout.zoneAt(someone.root.CFrame.Position) == 0)
result = travelTo(someone, { worldId = 0 })
check("and home again", result.ok and Travel.worldOf(someone) == 0, result.error)
check("tickets are sold there", Travel.isReady(2))

print(if failed == 0 then "all good" else failed .. " failed")
if failed > 0 then
	require("@lune/process").exit(1)
end
