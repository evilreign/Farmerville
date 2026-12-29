-- Gates that open by themselves up close: the real BarnGateService on a pretend server
-- (tests/leaving/server.luau has the clock).
--   lune run tests/gate_near/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local World = require("../leaving/server")
local Vector2, Vector3, CFrame = roblox.Vector2, roblox.Vector3, roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function thing(kind: string, name: string): any
	local attributes, children = {}, {}
	local one: any = { Name = name, attributes = attributes, children = children }
	function one:IsA(class)
		return class == kind
	end
	function one:GetAttribute(key)
		return attributes[key]
	end
	function one:SetAttribute(key, value)
		attributes[key] = value
	end
	function one:GetChildren()
		return children
	end
	one.GetDescendants = one.GetChildren
	function one:FindFirstChild(child)
		for _, c in children do
			if c.Name == child then
				return c
			end
		end
		return nil
	end
	function one:FindFirstChildWhichIsA()
		return children[1]
	end
	function one:IsDescendantOf()
		return true
	end
	function one:GetPivot()
		return one.CFrame
	end
	function one:GetBoundingBox()
		return children[1].CFrame
	end
	return one
end

local BarnGate = luau.load(fs.readFile("src/shared/BarnGate.luau"), { debugName = "BarnGate", environment = { Vector2 = Vector2, Vector3 = Vector3, math = math } })()
local gates, animals, players = {}, {}, {}
local function never()
	return { Connect = function() end }
end
local services: any = {
	CollectionService = {
		GetTagged = function(_, tag)
			return if tag == BarnGate.TAG then gates else animals
		end,
		GetInstanceAddedSignal = never,
		GetInstanceRemovedSignal = never,
	},
	Players = { GetPlayers = function()
		return players
	end },
	ReplicatedStorage = { Shared = { Animals = "Animals", BarnGate = "BarnGate", Riding = "Riding" } },
}
local layoutChanged: any = nil
local farm = {}
local modules: any = {
	BarnGate = BarnGate,
	Animals = { TAG = "FV_Animal", currentCFrame = function(one)
		return one.CFrame
	end },
	Riding = { gateReach = function(one)
		return BarnGate.REACH + one.long
	end },
	Net = { register = function() end },
	PlotService = { LayoutChanged = { Event = { Connect = function(_, f)
		layoutChanged = f
	end } }, getPlotId = function()
		return 1
	end, getPlotState = function()
		return { model = farm }
	end },
	RideService = { animalOf = function(player)
		return player.animal
	end, isGuest = function(player)
		return player.guest == true
	end },
}

local parent = {}
for _, name in { "Net", "PlotService", "RideService" } do
	parent[name] = name
end

-- 8 wide along X, at x = 0, z = 0.
local base = thing("BasePart", "GateBase")
base.CFrame, base.Size = CFrame.new(0, 0.1, 0), Vector3.one * 0.2
local part = thing("BasePart", "Barrier")
part.CFrame, part.Size, part.CanCollide = CFrame.new(0, 2, 0), Vector3.new(8, 4, 0.4), true
local leaf = thing("Model", "Leaf")
leaf.CFrame, leaf.children[1] = CFrame.new(-4, 0, 0), part
local gate = thing("Model", "BarnGate")
gate.children[1], gate.children[2] = base, leaf
table.insert(gates, gate)
local prompt: any
local Instance = { new = function(class)
	local one = thing(class, class)
	if class == "ProximityPrompt" then
		prompt = one
		one.Triggered = { Connect = function(_, f)
			one.press = f
		end }
	end
	return one
end }

local Service = luau.load(fs.readFile("src/server/Services/BarnGateService.luau"), {
	debugName = "BarnGateService",
	environment = {
		Vector2 = Vector2, Vector3 = Vector3, math = math, Enum = roblox.Enum, Instance = Instance, workspace = {}, task = World.task,
		os = { clock = World.now },
		script = { Parent = parent },
		game = { GetService = function(_, name)
			return services[name]
		end },
		require = function(name)
			return modules[name]
		end,
	},
})()

local root = thing("BasePart", "HumanoidRootPart")
root.AssemblyLinearVelocity = Vector3.zero
local character = thing("Model", "Character")
character.children[1] = root
local player: any = { Character = character }
table.insert(players, player)
local function stand(x: number, z: number, y: number?)
	root.Position = Vector3.new(x, y or 3, z)
end
local function isOpen(): boolean
	return gate:GetAttribute("Open") == true
end
-- How often it opened or shut in that time.
local function flaps(seconds: number, each: ((number) -> ())?): number
	local count, last = 0, isOpen()
	for i = 1, math.floor(seconds / 0.05) do
		if each then
			each(i)
		end
		World.run(0.05)
		if isOpen() ~= last then
			count += 1
			last = isOpen()
		end
	end
	return count
end

stand(0, 30)
Service.start()
World.run(1)
check("far away: shut", not isOpen() and part.CanCollide)
stand(0, 3)
World.run(2)
check("near, not really close: still shut", not isOpen())
stand(0, 2)
World.run(0.2)
check("really close: open, and you can walk through", isOpen() and not part.CanCollide)
check("standing there for a minute: it stays open", flaps(60) == 0 and isOpen())
stand(0, 0)
check("standing in it too", flaps(20) == 0 and isOpen())
stand(0, -20)
World.run(0.5)
check("walked on: not shut at once", isOpen())
World.run(1)
check("  but soon", not isOpen())
World.run(1)
check("  and it stops people again", part.CanCollide)
stand(5.5, 0)
World.run(0.2)
check("at the end of a wide gate is close as well", isOpen())
stand(0, 30)
World.run(3)

check("back and forth at the edge of near: opens once", flaps(20, function(i)
	stand(0, 2.2 + 0.4 * (i % 3 - 1))
end) == 1 and isOpen())
check("back and forth at the edge of away: doesn't flap", flaps(20, function(i)
	stand(0, 5.2 + 0.4 * (i % 3 - 1))
end) == 0)
stand(0, 30)
World.run(3)

stand(0, 8)
root.AssemblyLinearVelocity = Vector3.new(0, 0, -16)
World.run(0.5)
check("walking up to it from 8 studs: still shut", not isOpen())
root.AssemblyLinearVelocity = Vector3.new(0, 0, -45)
World.run(0.2)
check("a fast one: open before they get there", isOpen())
root.AssemblyLinearVelocity = Vector3.zero
stand(0, 30)
World.run(3)
stand(0, 2, 20)
World.run(1)
check("a floor up: shut", not isOpen())

print("-- the button")
stand(0, 7)
World.run(1)
prompt.press()
World.run(5)
check("E from a distance: open", isOpen())
stand(0, 30)
World.run(1)
check("  for its 8 seconds, also when you leave", isOpen())
World.run(4)
check("  then shut", not isOpen())
stand(0, 2)
World.run(1)
prompt.press()
World.run(5)
check("shut with E while you stand there: it stays shut", not isOpen())
stand(0, 0)
prompt.press()
World.run(0.2)
prompt.press()
World.run(3)
check("shut with E while you stand in it: nobody gets stuck", not isOpen() and not part.CanCollide)
stand(0, 30)
World.run(1)
check("  solid when you are out", part.CanCollide)
stand(0, 2)
World.run(0.3)
check("  and next time it opens by itself again", isOpen())
stand(0, 30)
World.run(3)

print("-- animals")
local horse = thing("Model", "Horse")
horse.CFrame, horse.long = CFrame.new(0, 0, 6), 4
stand(0, 6, 9)
player.animal = horse
World.run(0.3)
check("riding: open when its nose is close, however high you sit", isOpen())
player.animal = nil
stand(0, 30)
World.run(3)
stand(0, 2)
World.run(0.3)
table.insert(animals, horse)
horse.CFrame = CFrame.new(0, 0, 2)
stand(0, -20)
World.run(4)
check("an animal in it that follows nobody: shut", not isOpen())
stand(0, 2)
World.run(0.3)
horse:SetAttribute("Leashed", 1)
stand(0, -20)
World.run(6)
check("one on a rope: open until it is through", isOpen())
horse.CFrame = CFrame.new(0, 0, -15)
World.run(1.5)
check("  then shut", not isOpen())

print("-- joined to a pen")
World.run(1)
gate:SetAttribute(BarnGate.HELD, true)
layoutChanged(player)
World.run(20)
check("held open: stays open with nobody there", isOpen() and prompt.Enabled == false)
gate:SetAttribute(BarnGate.HELD, false)
layoutChanged(player)
World.run(1.5)
check("no longer: shut", not isOpen() and prompt.Enabled == true)
stand(0, 2)
World.run(0.5)
check("building beside an open gate doesn't shut it", flaps(5, function(i)
	if i % 10 == 0 then
		layoutChanged(player)
	end
end) == 0)

print(if failed == 0 then "All fine." else failed .. " failed.")
if failed > 0 then
	error("failed")
end
