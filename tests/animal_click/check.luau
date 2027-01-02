-- What a click means when animals, other players and something placed are close together: plays clicks and
-- taps through the real App, AnimalPick and Placement on the farm of tests/build_touch.
--   lune run tests/animal_click/check.luau
local roblox = require("@lune/roblox")
local F = require("../build_touch/farm")
local CFrame, Vector2, Vector3, Instance = roblox.CFrame, roblox.Vector2, roblox.Vector3, roblox.Instance

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- Everything App starts that has no part in a click does nothing.
---------------------------------------------------------------------------
local quiet
quiet = setmetatable({}, { __index = function()
	return quiet
end, __call = function() end })
local REAL = { ["src/client/App"] = true, ["src/client/AnimalPick"] = true, ["src/client/Build/Placement"] = true }
for path in REAL do
	F.stubs[path] = nil
end

local panel: any, wildSign: any, popup: any, selected: any = nil, nil, nil, nil
local animals = Instance.new("Folder")
animals.Name = "FarmAnimals"
animals.Parent = F.workspace
local wild = Instance.new("Folder")
wild.Name = "WildAnimals"
wild.Parent = F.workspace
local function farmAnimals(theirs: boolean)
	local list = {}
	for _, model in animals:GetChildren() do
		if (model:GetAttribute("OwnerUserId") ~= nil) == theirs then
			table.insert(list, model)
		end
	end
	return list
end
F.stubs["src/client/UI/AnimalPanel"] = {
	start = function() end,
	animals = function()
		return farmAnimals(false)
	end,
	theirs = function()
		return farmAnimals(true)
	end,
	shown = function()
		return panel
	end,
	show = function(model)
		panel = model
	end,
	hide = function()
		panel = nil
	end,
}
F.stubs["src/client/Chase/Scout"] = {
	start = function() end,
	animals = function()
		return wild:GetChildren()
	end,
	show = function(model)
		wildSign = model
	end,
	release = function()
		wildSign = nil
	end,
	clicked = function()
		return wildSign
	end,
}
F.stubs["src/client/UI/EnclosurePopup"] = {
	hide = function()
		popup = nil
	end,
	isOpen = function()
		return popup ~= nil
	end,
	show = function(model)
		popup = model
	end,
	showBarn = function(model)
		popup = model
	end,
	showWell = function(model)
		popup = model
	end,
}
local buildChanged = F.signal()
local BuildMode: any
BuildMode = {
	active = false,
	Changed = buildChanged,
	edit = function(model, plot)
		if plot ~= F.plot or model:GetAttribute("Uid") == "barn" then
			return false
		end
		BuildMode.active, selected = true, model
		buildChanged:Fire(true)
		return true
	end,
	exit = function()
		BuildMode.active, selected = false, nil
		buildChanged:Fire(false)
	end,
}
F.stubs["src/client/Build/BuildMode"] = BuildMode
F.stubs["src/client/Build/AnimalPlacer"] = { active = false, stop = function() end }
F.stubs["src/client/Build/MapMode"] = { active = false, init = function() end, start = function() end, stop = function() end }
F.stubs["src/client/Training/Controller"] = { start = function() end, isPlaying = function()
	return false
end }
F.stubs["src/client/Chase/Controller"] = { start = function() end, isBusy = function()
	return false
end }
local card: any = nil
local opening = function() end
F.stubs["src/client/UI/PlayerCard"] = {
	start = function(_, _, putAway)
		opening = putAway
	end,
	show = function(other)
		opening()
		card = other
	end,
	hide = function()
		card = nil
	end,
}
local tapped
F.stubs["src/client/TouchTap"] = { connect = function(_, f)
	tapped = f
end }
for _, name in { "Net", "UI/Notifications" } do
	F.stubs["src/client/" .. name] = quiet
end
setmetatable(F.stubs, { __index = function(_, path)
	return if REAL[path] then nil else quiet
end })
F.services.ReplicatedStorage.Shared = F.node("src/shared")
F.services.ContextActionService.BindActionAtPriority = function() end
F.services.ProximityPromptService = { PromptTriggered = F.signal() }
F.env.Enum = setmetatable({ ContextActionPriority = { High = { Value = 1 } } }, { __index = roblox.Enum })

roblox.implementMethod("Model", "GetBoundingBox", function(model)
	local body = model:FindFirstChild("Body")
	return body.CFrame, body.Size
end)

-- An animal that looks towards +X. Its head is up in the shape a ray can hit; `down` is where
-- the bones have it, in a trough.
local function animal(parent, at: Vector3, down: boolean?)
	local model = Instance.new("Model")
	local function box(name, size, offset)
		local part = Instance.new("Part")
		part.Name, part.Size, part.CFrame, part.Transparency = name, size, CFrame.new(at + offset), 1
		part.Parent = model
	end
	box("Body", Vector3.new(6, 3, 2.4), Vector3.new(0, 3, 0))
	box("Head", Vector3.new(1.6, 1.6, 1.2), Vector3.new(3.8, 4.8, 0))
	local last: any = model
	for _, offset in { Vector3.new(-2.5, 3.2, 0), Vector3.new(0, 3.2, 0), Vector3.new(2.5, 3.4, 0), if down then Vector3.new(4, 2, 0) else Vector3.new(3.8, 4.8, 0) } do
		local bone = Instance.new("Bone")
		bone.TransformedWorldCFrame = CFrame.new(at + offset)
		bone.Parent = last
		last = bone
	end
	model.Parent = parent
	return model
end

F.camera.FieldOfView = 70
local barn = F.barn()
local wall = Instance.new("Part")
wall.Size, wall.CFrame, wall.Parent = Vector3.new(16, 12, 1), CFrame.new(0, 6, 26), barn
barn:FindFirstChild("Root").CanQuery = false
F.load("src/client/App").start({ FindFirstChildOfClass = function()
	return quiet
end, CharacterAdded = F.signal() })

local function click(x: number, y: number, z: number, away: Vector2?)
	F.mouseAt = F.screen(x, y, z) + F.INSET + (away or Vector2.zero)
	popup = nil -- the sign closes on any press
	for _, name in { "InputBegan", "InputEnded" } do
		F.UIS[name]:Fire({ UserInputType = roblox.Enum.UserInputType.MouseButton1 }, false)
	end
end
local function calm()
	if BuildMode.active then
		BuildMode.exit()
	end
	panel, wildSign, popup, card = nil, nil, nil, nil
end

---------------------------------------------------------------------------
local cow = animal(animals, Vector3.new(-5, 0, 6), true)
local trough = F.put("trough", F.build("trough_wooden", Vector3.new(3, 2, 8)), 0.5, 6)
click(-6, 3, 6)
check("a click on an animal opens its panel", panel == cow)
click(0.2, 2, 5)
check("then one on the trough it eats from selects the trough", selected == trough and panel == nil)
calm()
click(-5, 3, 6)
click(-0.9, 2, 9.6)
check("the raised head that isn't drawn takes no click", panel == nil and selected == trough)
calm()
click(-1.2, 2.2, 6)
check("a click on its lowered head is for the animal", panel == cow)
calm()

local gnome = F.put("gnome", F.build("deco_gnome", Vector3.new(2, 3, 2)), -5, 3)
click(-7.4, 3, 6)
check("the animal beside a gnome", panel == cow)
click(-5, 2.6, 2)
check("then the gnome in front of it", selected == gnome and panel == nil)
calm()
gnome.Parent = nil

local other = animal(animals, Vector3.new(-5, 0, 14))
click(-6, 3, 6)
click(-6, 3.2, 14)
check("from one animal straight to another", panel == other)
calm()
local wolf = animal(wild, Vector3.new(14, 0, 14))
click(-6, 3, 6)
click(14, 3.2, 14)
check("from your own to a wild one, and its panel closes", wildSign == wolf and panel == nil)
click(-6, 3, 6)
check("and back", panel == cow and wildSign == nil)
click(6, 9, 25.5)
check("the barn shows its sign, and the panel closes", popup == barn and panel == nil)
calm()

local fence = F.put("fence", F.buildFence("fence_wood", 12), 14, 11)
wolf.Parent = nil
local pig = animal(animals, Vector3.new(14, 0, 14))
click(14, 3.4, 14)
check("an animal behind a fence is still clicked through it", panel == pig)
click(9, 0.6, 10.4)
check("then the fence itself", selected == fence and panel == nil)
calm()
click(30, 0, 5)
check("a click on nothing opens nothing", panel == nil and popup == nil and selected == nil)
tapped(F.screen(-8, 2.5, 6) + F.INSET + Vector2.new(-15, 0), false)
check("a tap near an animal, with nothing else there, is for the animal", panel == cow)

-- In build mode
calm()
BuildMode.active, selected = true, trough
local function clickBuild(x, y, z, hit)
	return BuildMode.onClick(F.screen(x, y, z) + F.INSET, hit:FindFirstChild("Root"), false)
end
check("in build mode a click on the trough stays with the trough", clickBuild(0.2, 2, 5, trough) == false and BuildMode.active)
check("in build mode a click on an animal goes to it", clickBuild(-6, 3, 6, fence) == true and panel == cow and not BuildMode.active)

-- Another player's animal
calm()
local theirs = animal(animals, Vector3.new(-16, 0, 6))
theirs:SetAttribute("OwnerUserId", 99)
click(-17, 3.2, 6)
check("a click on another player's animal opens its panel", panel == theirs)
click(-6, 3, 6)
check("and one on your own goes back to that", panel == cow)
calm()
tapped(F.screen(-16, 3, 6) + F.INSET, true)
check("also a tap where the thumbstick is", panel == theirs)
calm()
BuildMode.active, selected = true, trough
check("in build mode a click on it stays with building", clickBuild(-17, 3.2, 6, trough) == false and BuildMode.active and panel == nil)
local far = Instance.new("Model")
Instance.new("Part", far).Name = "Root"
check("also with nothing of yours there", clickBuild(-17, 3.2, 6, far) == false and BuildMode.active and panel == nil)
theirs.Parent = nil

-- Another player
calm()
local function person(name: string, at: Vector3)
	local character = Instance.new("Model")
	character.Name = name
	local body = Instance.new("Part")
	body.Name, body.Size, body.CFrame = "Body", Vector3.new(3, 5, 1.5), CFrame.new(at + Vector3.new(0, 2.5, 0))
	body.Parent = character
	character.Parent = F.workspace
	return { Name = name, Character = character }
end
local friend = person("Friend", Vector3.new(24, 0, 0))
local people = { friend }
F.services.Players.GetPlayers = function()
	return people
end
click(24, 3, 0)
check("a click on another player shows their card", card == friend and panel == nil)
click(-6, 3, 6)
check("then one on an animal closes it", card == nil and panel == cow)
click(24, 3, 0)
check("and back", card == friend and panel == nil)
calm()
tapped(F.screen(24, 2.5, 0) + F.INSET + Vector2.new(-32, 0), false)
check("a tap just beside a player is for them", card == friend)
calm()
tapped(F.screen(24, 2.5, 0) + F.INSET, true)
check("also where the thumbstick is", card == friend)
calm()
click(30, 0, 20)
check("a click far from everybody isn't", card == nil)

local behind = person("Behind", Vector3.new(14, 0, 18))
table.insert(people, behind)
pig.Parent = nil
click(14, 3.6, 18)
check("a player behind a fence", card == behind and selected == nil)
calm()
click(9, 0.6, 10.4)
check("the fence itself still opens build mode", selected == fence and card == nil)
calm()
pig.Parent = animals
behind.Character:FindFirstChild("Body").CFrame = CFrame.new(14, 2.5, 17)
click(14, 3.4, 14)
check("an animal in front of a player is for the animal", panel == pig and card == nil)
calm()
local inFront = person("InFront", Vector3.new(0.5, 0, 0))
table.insert(people, inFront)
click(0.5, 3, 0)
check("a player in front of a trough", card == inFront and selected == nil)
calm()
inFront.Character:FindFirstChild("Body").CFrame = CFrame.new(0.5, 2.5, 9)
click(0.5, 2, 5)
check("a trough in front of a player", selected == trough and card == nil)
check("in build mode a click on a player opens nothing", clickBuild(24, 3, 0, trough) == false and BuildMode.active and card == nil)

check("no errors", #F.problems == 0, F.problems[1])
print(if failed == 0 then "\nall good" else "\n" .. failed .. " failed")
if failed > 0 then
	error("failed")
end
