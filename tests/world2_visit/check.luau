-- Admins can look round World 2 while it is locked, and nobody else can
-- (src/server/Services/TravelService.luau, AdminList.luau, src/client/World2Barriers.luau).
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
local workspace = { FindFirstChildOfClass = function()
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
local services: any = { ReplicatedStorage = { Shared = node("Shared", "src/shared") }, Workspace = workspace }
local function load(path: string): any
	local env = {
		script = node("", (string.gsub(path, "%.luau$", ""))),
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

local usePortal, provider: any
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
local Travel = load("src/server/Services/TravelService.luau")
local Worlds = modules.Worlds
Travel.start()

local function player(name: string, perks: boolean): any
	local root = { CFrame = Travel.spots(0).portal, Size = roblox.Vector3.new(2, 2, 1), IsA = function()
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
check("World 2 is still locked", Worlds.get(2).open == false)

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
-- The barriers between the zones
-------------------------------------------------------------------------------
local function barrier(): any
	return { CanCollide = true, IsA = function()
		return true
	end }
end
local here, late = barrier(), barrier()
local tagged, added, changed = { here }, nil :: any, nil :: any
services.CollectionService = {
	GetTagged = function(_, tag)
		return if tag == "W2_Barrier" then tagged else {}
	end,
	GetInstanceAddedSignal = function()
		return { Connect = function(_, f)
			added = f
		end }
	end,
}
local perks: any = nil
load("src/client/World2Barriers.luau").start({
	GetAttribute = function()
		return perks
	end,
	GetAttributeChangedSignal = function()
		return { Connect = function(_, f)
			changed = f
		end }
	end,
})
check("barriers are shut for players", here.CanCollide)
perks = true
changed()
table.insert(tagged, late)
added(late)
check("open for an admin, also one that streams in later", not here.CanCollide and not late.CanCollide)
perks = false
changed()
check("shut again with the perks off", here.CanCollide and late.CanCollide)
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
		require = function()
			return layout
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
local prompt: any = { Triggered = { Connect = function(_, f)
	hold = f
end } }
tagged = { prompt }
services.CollectionService.GetTagged = function(_, tag)
	return if tag == "FV_RocketPrompt" then tagged else {}
end
modules.TravelService = Travel
modules.Rocket = { PROMPT_TAG = "FV_RocketPrompt" }
local told: { string } = {}
modules.Net.notify = function(_, message)
	table.insert(told, message)
end
load("src/server/Services/RocketService.luau").start()
check("the rocket says Coming soon", prompt.ActionText == "Coming soon" and prompt.ObjectText == "Rocket to World 3", prompt.ActionText)
boss.perks = true
local before = boss.root.CFrame
hold(boss)
hold(plain)
check("...to an admin too, and nobody goes anywhere", #told == 2 and boss.root.CFrame == before and string.find(told[1], "coming soon", 1, true) ~= nil, told[1])
-- Once World 3 is open and built, the same prompt flies there.
Worlds.get(3).open = true
local spots = Travel.spots
local landing = roblox.CFrame.new(20000, 0, 0)
Travel.spots = function(world)
	return if world == 3 then { arrival = landing, portal = landing } else spots(world)
end
table.insert(ground, landing.Position + FLOOR)
load("src/server/Services/RocketService.luau").start()
check("when World 3 opens it says Fly", prompt.ActionText == "Fly", prompt.ActionText)
hold(plain)
check("...and takes a player there", Travel.worldOf(plain) == 3, told[3])

print(if failed == 0 then "all good" else failed .. " failed")
if failed > 0 then
	require("@lune/process").exit(1)
end
