-- Pouring your bucket into another player's trough: the real WaterService.luau and WaterUI.luau
-- on pretend farms.
--   lune run tests/help_water/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3, Enum = roblox.Vector3, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Pretend instances ------------------------------------------------------------
local tagged: { any } = {}
local anything: any
anything = setmetatable({}, { __index = function()
	return anything
end, __call = function()
	return anything
end })
local function signal(): any
	local list = {}
	return { Connect = function(_, f)
		table.insert(list, f)
	end, Fire = function(_, ...)
		for _, f in list do
			f(...)
		end
	end }
end
local added = signal()
local function thing(class: string, props: any?): any
	local attributes, children = {}, {}
	local one: any = props or {}
	one.PromptButtonHoldBegan, one.PromptButtonHoldEnded, one.Triggered = signal(), signal(), signal()
	one.CharacterAdded, one.ChildAdded, one.ChildRemoved = signal(), signal(), signal()
	function one:IsA(name)
		return name == class
	end
	function one:GetAttribute(name)
		return attributes[name]
	end
	function one:SetAttribute(name, value)
		attributes[name] = value
	end
	function one:GetAttributeChangedSignal()
		return signal()
	end
	function one:AddTag()
		table.insert(tagged, one)
	end
	function one:GetChildren()
		return children
	end
	function one:WaitForChild(name)
		return one:FindFirstChild(name)
	end
	function one:FindFirstChild(name)
		for _, child in children do
			if child.Name == name then
				return child
			end
		end
		return nil
	end
	function one:FindFirstChildOfClass(name)
		return one[name]
	end
	function one:FindFirstAncestorWhichIsA()
		return one.Parent.Parent
	end
	function one:Destroy()
		one.Parent = nil
	end
	return setmetatable({}, { __index = one, __newindex = function(_, key, value)
		one[key] = value
		if key == "Parent" and value and value.GetChildren then
			table.insert(value:GetChildren(), one)
		end
	end })
end

local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, key)
		if key == "WaitForChild" or key == "FindFirstChild" then
			return function(_, child)
				return node(child)
			end
		end
		return node(key)
	end })
end
local Players = { PlayerRemoving = signal() }
local ProximityPromptService = { PromptShown = signal(), PromptHidden = signal(), PromptButtonHoldBegan = signal(), PromptButtonHoldEnded = signal() }
local heartbeat = signal()
local services: any = {
	ReplicatedStorage = node("ReplicatedStorage"),
	Players = Players,
	RunService = { Heartbeat = heartbeat, BindToRenderStep = function() end },
	ProximityPromptService = ProximityPromptService,
	UserInputService = {},
	CollectionService = {
		GetTagged = function()
			return tagged
		end,
		GetInstanceAddedSignal = function()
			return added
		end,
		GetInstanceRemovedSignal = signal,
	},
}
local modules: { [string]: any } = {}
local function load(path: string): any
	return luau.load(fs.readFile(path), {
		debugName = path,
		environment = {
			Enum = Enum, Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3, UDim2 = roblox.UDim2,
			math = math, table = table, string = string, task = { spawn = function(f, ...)
				f(...)
			end, delay = function() end },
			workspace = {}, script = node("script"),
			Instance = { new = thing },
			game = { GetService = function(_, name)
				return services[name]
			end },
			require = function(at)
				return modules[at.name] or anything
			end,
		},
	})()
end
local Water = load("src/shared/Config/Water.luau")
modules.Water = Water

-- Two farms --------------------------------------------------------------------
local plots, saves, dirty, fenced = {}, {}, {}, true
local LayoutChanged = signal()
modules.PlotService = {
	LayoutChanged = { Event = LayoutChanged },
	getPlotId = function(player)
		return if plots[player] then player else nil
	end,
	getPlotState = function(player)
		return plots[player]
	end,
	penAt = function()
		return if fenced then { key = "pen" } else nil
	end,
}
modules.PlayerData = { get = function(player)
	return saves[player]
end, markDirty = function(player)
	dirty[player] = true
end }
local Service = load("src/server/Services/WaterService.luau")
Service.start()

local function join(userId: number, name: string, tier: number, inBucket: number, at: number): (any, any, any)
	local player = thing("Player", { UserId = userId, DisplayName = name })
	local character = thing("Model")
	local body = thing("BasePart", { Name = "HumanoidRootPart", Position = Vector3.new(at, 0, 0) })
	body.Parent = character
	player.Character = character
	player.Backpack = thing("Backpack")
	local root = thing("BasePart", { Name = "Root", Position = Vector3.new(at, 0, 0) })
	local model = thing("Model", { PrimaryPart = root, GetPivot = function()
		return roblox.CFrame.new()
	end })
	root.Parent = model
	local rec = { uid = "t" .. userId, id = "trough_wooden", x = 0, z = 0, yaw = 0, water = 0 }
	plots[player] = { records = { [rec.uid] = rec }, models = { [rec.uid] = model } }
	saves[player] = { bucket = { tier = tier, water = inBucket }, upgrades = { well = 1 } }
	LayoutChanged:Fire(player)
	player:SetAttribute("BucketWater", inBucket)
	return player, rec, root
end
local owner, trough, root = join(1, "Olive", 1, 40, 0)
local helper, helperTrough = join(2, "Hank", 3, 500, 100)
local model = plots[owner].models[trough.uid]
local own, help = root:FindFirstChild("WaterPrompt"), root:FindFirstChild("HelpPrompt")

-- A hold of `seconds`, as the real one: began, frames, ended (and triggered when it is full).
local function hold(who: any, prompt: any, seconds: number, full: boolean?)
	prompt.PromptButtonHoldBegan:Fire(who)
	for _ = 1, math.floor(seconds * 20 + 0.5) do
		Service.step(1 / 20)
	end
	if full then
		prompt.Triggered:Fire(who)
	end
	prompt.PromptButtonHoldEnded:Fire(who)
end
local function near(a: number, b: number): boolean
	return math.abs(a - b) < 1e-6
end

print("-- the server")
check("a trough has a prompt for its owner and one for helpers", own ~= nil and help ~= nil)
check("the one for helpers says whose trough it is", help.ObjectText == "Olive's trough", help.ObjectText)
hold(helper, help, 1)
check("too far away: nothing is poured", trough.water == 0 and saves[helper].bucket.water == 500, trough.water)
local body = helper.Character:FindFirstChild("HumanoidRootPart")
body.Position = Vector3.new(3, 0, 0)
hold(helper, own, 1)
hold(owner, help, 1)
check("nobody pours with the other one's prompt", trough.water == 0, trough.water)

local heard: { any } = {}
table.insert(Service.fillHandlers, function(who, uid)
	table.insert(heard, { who, uid })
end)
table.clear(dirty)
hold(helper, help, 1)
check("the helper's water goes in the owner's trough", near(trough.water, 250), trough.water)
check("out of the helper's bucket", near(saves[helper].bucket.water, 250), saves[helper].bucket.water)
check("not out of the owner's, nor in the helper's trough", saves[owner].bucket.water == 40 and helperTrough.water == 0)
check("both get saved", dirty[owner] == true and dirty[helper] == true)
check("the owner's animals hear of it", #heard == 1 and heard[1][1] == owner and heard[1][2] == trough.uid)

trough.water = 550
hold(helper, help, 0.2, true)
check("it stops when the trough is full", near(trough.water, 600) and near(saves[helper].bucket.water, 200), trough.water)
check("the owner can't pour in a full trough then", own.Enabled == false)

trough.water, fenced = 0, false
hold(helper, help, 1)
check("not without a fence around it", trough.water == 0)
fenced = true

-- An empty bucket: the hold only takes it out.
local equipped: { [any]: number } = {}
modules.Bucket = { build = function()
	local tool = thing("Tool", { Name = "Bucket" })
	tool:SetAttribute("FV_Bucket", 1)
	return tool
end, setFill = function() end }
for _, who in { owner, helper } do
	who.Character.Humanoid = { Health = 100, EquipTool = function(_, tool)
		equipped[who] = (equipped[who] or 0) + 1
		tool.Parent = who.Character
	end }
	saves[who].bucket.water = 0
end
trough.water = 0
Service.refresh(owner)
table.clear(heard)
check("the owner's prompt shows with an empty bucket", own.Enabled == true and own.ActionText == "Bucket is empty", own.ActionText)
hold(owner, own, 0.25, true)
hold(helper, help, 0.25, true)
check("the owner's empty bucket comes out", equipped[owner] == 1, equipped[owner])
check("so does a helper's", equipped[helper] == 1, equipped[helper])
check("nothing is poured, and no animal is called", trough.water == 0 and #heard == 0, trough.water)
saves[helper].bucket.water = 200
help.PromptButtonHoldBegan:Fire(helper)
Service.step(0.1)
plots[owner], root.Parent = nil, nil
help.Parent = nil
local ok, why = pcall(function()
	Service.step(0.1)
	help.PromptButtonHoldEnded:Fire(helper)
end)
check("the owner leaving halfway is fine", ok, why)

print("-- the screen")
root.Parent, help.Parent = model, root
model:SetAttribute("Water", 0)
model:SetAttribute("TroughActive", true)
local State = { current = { upgrades = { bucket = 3 } } }
modules.State = State
modules.HotbarShown = { HEIGHT = 80 }
modules.Components = setmetatable({ currentScale = 1, woodPill = function()
	local pill = thing("Frame")
	local text = thing("TextLabel", { Name = "Text" })
	text.Parent = pill
	return pill
end }, { __index = anything })
load("src/client/UI/WaterUI.luau").start(helper)
local function tick()
	heartbeat:Fire(0.3)
end
helper:SetAttribute("BucketWater", 500)
tick()
check("a helper doesn't get the owner's prompt", own.MaxActivationDistance == 0)
check("but does get the one for helpers", help.MaxActivationDistance > 0 and help.Enabled == true)
check("and says what it does", help.ActionText == "Pour water", help.ActionText)
check("its ring takes as long as the bucket needs", near(help.HoldDuration, 2), help.HoldDuration)
local mine = plots[helper].models[helperTrough.uid].PrimaryPart
check("at their own trough it is the other way round", mine:FindFirstChild("WaterPrompt").MaxActivationDistance > 0 and mine:FindFirstChild("HelpPrompt").MaxActivationDistance == 0)
model:SetAttribute("Water", 475)
tick()
check("a nearly full trough takes shorter", near(help.HoldDuration, 0.5), help.HoldDuration)
ProximityPromptService.PromptButtonHoldBegan:Fire(help)
helper:SetAttribute("BucketWater", 0)
tick()
check("nothing changes while they hold it", help.Enabled == true and near(help.HoldDuration, 0.5))
ProximityPromptService.PromptButtonHoldEnded:Fire(help)
tick()
check("an empty bucket: it says so, and still takes the bucket out", help.Enabled == true and help.ActionText == "Bucket is empty", help.ActionText)
helper:SetAttribute("BucketWater", 500)
model:SetAttribute("Water", 600)
tick()
check("a full trough: no prompt", help.Enabled == false)
model:SetAttribute("Water", 0)
model:SetAttribute("TroughActive", false)
tick()
check("no fence around it: no prompt", help.Enabled == false)

print(if failed == 0 then "All fine." else failed .. " failed.")
if failed > 0 then
	error("failed", 0)
end
