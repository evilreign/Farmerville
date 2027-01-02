-- The menus that used to be white panels: the animal menu, placing an animal, the animal index,
-- the suggestion board, the changelog, the emotes, the Admin menu, the inventory's cards, the naming screen and the card of a trough. And the sign
-- with the odds of a find, in the black bar over the chase's close-ups.
--   lune run tests/menus/check.luau
--   lune run tests/menus/check.luau out.json   also writes the screens for tests/build_screen/draw.js
-- Each one builds without an error, has no white or gray surface left, and its buttons still work.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local Instance, Vector2, Vector3, CFrame, Color3, Enum = roblox.Instance, roblox.Vector2, roblox.Vector3, roblox.CFrame, roblox.Color3, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- The parts of Roblox that the menus use
---------------------------------------------------------------------------
local handlers = {} -- "id/signal" -> functions
local nextId = 0
local function idOf(inst): string
	local id = inst:GetAttribute("TestId")
	if not id then
		nextId += 1
		id = tostring(nextId)
		inst:SetAttribute("TestId", id)
	end
	return id
end
local function signal(key: string)
	return {
		Connect = function(_, f)
			handlers[key] = handlers[key] or {}
			table.insert(handlers[key], f)
			return { Disconnect = function()
				local i = table.find(handlers[key], f)
				if i then
					table.remove(handlers[key], i)
				end
			end }
		end,
	}
end
local function send(key: string, ...)
	for _, f in table.clone(handlers[key] or {}) do
		f(...)
	end
end
local function fire(inst, name: string, ...)
	send(idOf(inst) .. "/" .. name, ...)
end
for class, names in { GuiObject = { "MouseEnter", "MouseLeave", "InputBegan", "InputEnded" }, GuiButton = { "Activated", "MouseButton1Down", "MouseButton1Up" }, TextBox = { "Focused", "FocusLost" }, Instance = { "Destroying" } } do
	for _, name in names do
		roblox.implementProperty(class, name, function(self)
			return signal(idOf(self) .. "/" .. name)
		end)
	end
end
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function(self, name)
	return signal(idOf(self) .. "/." .. name)
end)
roblox.implementMethod("Instance", "GetAttributeChangedSignal", function(self, name)
	return signal(idOf(self) .. "/@" .. name)
end)
roblox.implementProperty("NumberValue", "Changed", function(self)
	return signal(idOf(self) .. "/Changed")
end)
roblox.implementMethod("TextBox", "ReleaseFocus", function() end)
roblox.implementMethod("TextBox", "CaptureFocus", function() end)
roblox.implementMethod("Model", "GetPivot", function()
	return CFrame.new()
end)
roblox.implementMethod("Model", "GetBoundingBox", function()
	return CFrame.new(), Vector3.one
end)
roblox.implementMethod("Model", "PivotTo", function() end)
roblox.implementMethod("Model", "GetExtentsSize", function()
	return Vector3.new(4, 4, 4)
end)
local viewport = Vector2.new(1280, 720)
local measured: { [string]: { Vector2 } } = {} -- by name: size and position on the screen, where a test needs them
roblox.implementProperty("GuiBase2d", "TestSize", function(self)
	return if measured[self.Name] then measured[self.Name][1] else viewport
end)
roblox.implementProperty("GuiBase2d", "TestPosition", function(self)
	return if measured[self.Name] then measured[self.Name][2] else Vector2.zero
end)

local problems = {}
local playerGui = Instance.new("Folder")
local camera = {
	ViewportSize = viewport,
	GetPropertyChangedSignal = function()
		return signal("camera")
	end,
}
local player = {
	DisplayName = "Alex",
	Name = "alex_farms",
	UserId = 1,
	GetAttribute = function() end,
	GetAttributeChangedSignal = function(_, name)
		return signal("player/@" .. name)
	end,
}
local input = { TouchEnabled = false, KeyboardEnabled = true }
for _, name in { "InputBegan", "InputChanged", "InputEnded", "LastInputTypeChanged" } do
	input[name] = signal("input/" .. name)
end
function input.GetMouseLocation()
	return Vector2.zero
end
local lastInput = Enum.UserInputType.MouseMovement
local bound: { [string]: any } = {}
function input.GetLastInputType()
	return lastInput
end

local others, serverTime = { player } :: { any }, 1000
local node
node = function(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, name)
			if name == "IsA" then
				return function()
					return true
				end
			elseif name == "Parent" then
				return node((string.gsub(path, "/[^/]+$", "")))
			elseif name == "FindFirstChild" or name == "WaitForChild" then
				return function(_, child)
					return node(path .. "/" .. child)
				end
			end
			return node(path .. "/" .. name)
		end,
	})
end
local services = {
	Players = { LocalPlayer = player, GetPlayerByUserId = function(_, id)
		for _, other in others do
			if other.UserId == id then
				return other
			end
		end
		return nil
	end, PlayerAdded = signal("PlayerAdded"), PlayerRemoving = signal("PlayerRemoving"), GetPlayers = function()
		return others
	end },
	Workspace = { GetServerTimeNow = function()
		return serverTime
	end },
	UserInputService = input,
	GuiService = { TouchControlsEnabled = true, GetPropertyChangedSignal = function(_, name)
		return signal("gui/." .. name)
	end },
	Lighting = Instance.new("Folder"),
	RunService = { Heartbeat = signal("Heartbeat"), RenderStepped = signal("RenderStepped") },
	ContextActionService = { BindActionAtPriority = function(_, name, f)
		bound[name] = f
	end, UnbindAction = function(_, name)
		bound[name] = nil
	end },
	CollectionService = { GetTagged = function()
		return {}
	end },
	ProximityPromptService = { PromptTriggered = signal("PromptTriggered") },
	ReplicatedStorage = {
		Shared = node("src/shared"),
		FindFirstChild = function(_, name)
			return if name == "Shared" then node("src/shared") else nil
		end,
		WaitForChild = function()
			return node("src/shared")
		end,
	},
	TweenService = { Create = function(_, inst, _, props)
		return { Play = function()
			for k, v in props do
				(inst :: any)[k] = v
			end
		end, Cancel = function() end }
	end },
}

---------------------------------------------------------------------------
-- A player with some of everything
---------------------------------------------------------------------------
local ANIMALS = { "Cow_Holstein", "Cow_Highland", "Frog_Green", "Frog_Brown", "Frog_Tree", "Duck_White", "Duck_Mallard", "Duck_Black", "Llama_White", "Llama_Brown" }
local function record(uid: string, variant: string, name: string, size: number, finish: string?)
	return { uid = uid, variant = variant, name = name, size = size, finish = finish }
end
local State = {
	current = {
		unlocks = { mine = true, world2 = true },
		coins = 125000,
		isAdmin = true,
		adminPanel = true,
		plotId = 1,
		upgrades = { speed = 2, strength = 3, race = 2, bull = 3 },
		feedOpen = { food_common = 3 },
		crates = { crate_water = 1, crate_grand = 12 },
		inventory = { trough_wooden = 2, feedtrough_wooden = 1, food_common = 12, fence_t2 = 40 },
		goods = { cow_milk = 6, ["cow_milk:Big"] = 1 },
		goodsAt = {},
		newItems = {},
		newIndex = {},
		index = { Cow_Holstein = { Normal = 5, Big = 1 }, Frog_Green = { Normal = 5 }, Frog_Tree = { Normal = 1 }, Duck_Mallard = { Normal = 3 }, Duck_White = { Normal = 2 }, Llama_White = { Normal = 1, Gold = 1 } },
		animals = { record("a", "Cow_Holstein", "Holstein Cow", 1.2), record("b", "Llama_White", "Sir Fluffington the Third", 2.1, "Gold"), record("c", "Frog_Tree", "Hoppy", 6), record("d", "Duck_Mallard", "Mallard Duck", 1) },
	},
	Changed = signal("State"),
	landSize = function()
		return 100
	end,
	plotModel = function()
		return nil
	end,
}
local asked = {}
local riding: any = nil
local answers = {
	RenameAnimal = { ok = true, name = "Daisy" },
	PlaceAnimal = { ok = true, needsConfirm = true },
	SellAnimals = { ok = true, paid = 1114, count = 3 },
	ReadSuggestions = {
		ok = true,
		page = 1,
		pages = 3,
		total = 23,
		notes = {
			{ id = "1", name = "Dusty", at = 1798300000, text = "Please add a tractor that I can drive around my farm!" },
			{ id = "2", name = "Marina", at = 1798200000, text = "More ducks. A pond for the ducks, and a little boat to row on it with my friends." },
		},
	},
}
local lastArgs: any = nil
local function ask(name: string, args: any)
	lastArgs = args
	table.insert(asked, name)
	return answers[name] or { ok = true, size = 1, count = 1, coins = 1, speed = 1, strength = 1 }
end
local picture = {}
function picture.of(id: string)
	-- A real model where one is put beside another (Inventory's tabs), with the name of its picture.
	local model = Instance.new("Model")
	model.Name = id
	return model
end
local none = setmetatable({}, { __index = function()
	return function() end
end })
local ground = Instance.new("Folder") -- what placing an animal puts in the world
local held: any = nil -- the highlight round the animal
local pens = { at = function(): any
	return nil
end }
local stubs = {
	["src/client/Context"] = { playerGui = playerGui, player = player },
	["src/client/State"] = State,
	["src/client/Net"] = { Trade = signal("Trade"), Announcement = signal("Announcement"), call = function(name, args)
		return ask(name, args)
	end, request = function(name, args)
		return ask(name, args)
	end },
	["src/client/UI/Hud"] = { setTradeActive = function() end },
	["src/client/Harvest"] = { isReady = function(model)
		return model:GetAttribute("Ready") == true
	end, collect = function()
		table.insert(asked, "Collect")
	end },
	["src/client/Riding"] = { animal = function()
		return riding
	end, getOn = function(model)
		table.insert(asked, "On")
		riding = model
		return true
	end, getOff = function()
		table.insert(asked, "Off")
		riding = nil
	end },
	["src/client/CrateShow"] = { open = function(id)
		table.insert(asked, "Open " .. id)
	end },
	["src/client/Flight"] = { Changed = signal("Flight"), toggle = function() end, setAllowed = function() end },
	["src/client/Chase/AnimationLibrary"] = none,
	["src/client/UI/PhoneStats"] = none,
	["src/client/SoundMix"] = none,
	["src/client/SunShadows"] = none,
	["src/client/PhoneMode"] = none,
	["src/client/UI/Notifications"] = none,
	["src/client/UI/HeldKeys"] = { released = function(f)
		f()
		return function() end
	end },
	["src/client/UI/Viewport"] = {
		create = function(parent, build, o)
			local vp = Instance.new("ViewportFrame")
			vp.BackgroundTransparency = 1
			vp.Size, vp.Position, vp.ZIndex = o.Size or roblox.UDim2.fromScale(1, 1), o.Position or roblox.UDim2.new(), o.ZIndex or 1
			vp.AnchorPoint = o.AnchorPoint or Vector2.zero
			local made = build()
			vp.Name = "View_" .. (if made then made.Name else "")
			vp.Parent = parent
			return vp
		end,
		backdrop = function(parent, color)
			local wash = Instance.new("Frame")
			wash.Name = "Backdrop"
			wash.BorderSizePixel = 0
			wash.BackgroundColor3 = color:Lerp(Color3.new(1, 1, 1), 0.65)
			wash.Size = roblox.UDim2.fromScale(1, 1)
			wash.Parent = parent
			return wash
		end,
		cancelGroup = function() end,
		setGroupActive = function() end,
	},
	["src/client/Build/Fingers"] = { watch = function()
		return function() end
	end },
	["src/client/Build/Placement"] = {
		plotFrame = function()
			return CFrame.new()
		end,
		groundY = function()
			return 0
		end,
		makeGhost = function()
			held = Instance.new("Highlight")
			return Instance.new("Model"), held
		end,
		screenRay = function()
			return { Origin = Vector3.zero, Direction = Vector3.new(0, -1, 0) }
		end,
		raycast = function() end,
		modelSize = function()
			return Vector3.new(3, 4, 5)
		end,
		rayPlane = function()
			return Vector3.zero
		end,
		makeCFrame = function()
			return CFrame.new()
		end,
		setGhostValid = function() end,
		clientFolder = function()
			return ground
		end,
		VALID_COLOR = Color3.fromRGB(130, 220, 120),
		INVALID_COLOR = Color3.fromRGB(235, 40, 32),
	},
	["src/client/Build/Overlay"] = none,
	["src/client/Build/Prompts"] = none,
	["src/shared/AnimalNav"] = { ground = function()
		return 0
	end },
	["src/shared/FarmPens"] = setmetatable(pens, getmetatable(none)),
	["src/shared/FinishLook"] = { has = function()
		return true
	end },
	["src/shared/Models"] = { build = picture.of, buildFence = picture.of, buildCrate = picture.of },
	["src/shared/Models/Good"] = { build = picture.of },
	["src/shared/Animals"] = {
		ZONES = luau.load("return " .. string.match(fs.readFile("src/shared/Animals.luau"), "Animals%.ZONES = (%b{})") :: string)(),
		list = function(species)
			local list = {}
			for _, name in ANIMALS do
				if species == nil or string.match(name, "^[^_]+") == species then
					table.insert(list, { Name = name })
				end
			end
			-- One that isn't in ANIMALS has two variants here.
			if species and #list == 0 then
				list = { { Name = species .. "_One" }, { Name = species .. "_Two" } }
			end
			return list
		end,
		build = function(variant)
			return picture.of(variant)
		end,
		stats = function()
			return { speed = 3, strength = 4 }
		end,
		sizeOf = function(model)
			return model:GetAttribute("Size")
		end,
		modelScale = function(model)
			return model:GetAttribute("Size")
		end,
		speciesOf = function(name)
			return string.match(name, "^[^_]+")
		end,
		finishOf = function(model)
			return model:GetAttribute("Finish")
		end,
	},
}
local env = {
	game = setmetatable({ GetService = function(_, name)
		return services[name] or {}
	end }, {}),
	workspace = { CurrentCamera = camera, GetPropertyChangedSignal = camera.GetPropertyChangedSignal, FindFirstChild = function() end, Raycast = function() end, GetServerTimeNow = function()
		return serverTime
	end },
	RaycastParams = { new = function()
		return {}
	end },
	os = { clock = os.clock, date = function()
		return "Dec 26, 18:12"
	end },
	task = { delay = function(_, f)
		f()
	end, defer = function() end, wait = coroutine.yield, spawn = function(f, ...)
		local ok, why = coroutine.resume(coroutine.create(f), ...)
		if not ok then
			table.insert(problems, tostring(why))
		end
	end },
	TweenInfo = { new = function() end },
	Random = { new = function()
		return {
			NextNumber = function(_, low: number?, high: number?)
				return (low or 0) + math.random() * ((high or 1) - (low or 0))
			end,
			NextInteger = function(_, low: number, high: number)
				return math.random(low, high)
			end,
		}
	end },
	warn = function(...)
		local words = {}
		for _, word in { ... } do
			table.insert(words, tostring(word))
		end
		table.insert(problems, table.concat(words, " "))
	end,
}
for name, value in roblox do
	env[name] = env[name] or value
end
local loaded = {}
local function load(path: string)
	if stubs[path] then
		return stubs[path]
	elseif loaded[path] == nil then
		local own = table.clone(env)
		own.script = node((string.gsub(path, "/init$", "")))
		own.require = function(at)
			return load(at.path)
		end
		-- Lune knows AbsoluteSize, but nothing here works it out.
		local source = string.gsub(fs.readFile(path .. ".luau"), "%.AbsoluteSize", ".TestSize")
		source = string.gsub(source, "%.AbsolutePosition", ".TestPosition")
		source = string.gsub(source, "IsDescendantOf%(workspace%)", 'IsA("Model")') -- workspace is only a table here
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

local function dump(inst)
	fire(inst, ".Text") -- a button with art keeps its text on a label, which follows it
	local out = { class = inst.ClassName, name = inst.Name, children = {} }
	local function put(key: string)
		local ok, v = pcall(function()
			return (inst :: any)[key]
		end)
		if not ok or v == nil or typeof(v) == "Instance" then -- a child can have a property's name
			return
		end
		local t = typeof(v)
		if t == "UDim2" then
			v = { v.X.Scale, v.X.Offset, v.Y.Scale, v.Y.Offset }
		elseif t == "UDim" then
			v = { v.Scale, v.Offset }
		elseif t == "Vector2" then
			v = { v.X, v.Y }
		elseif t == "Color3" then
			v = { math.round(v.R * 255), math.round(v.G * 255), math.round(v.B * 255) }
		elseif t == "Rect" then
			v = { v.Min.X, v.Min.Y, v.Max.X, v.Max.Y }
		elseif t == "EnumItem" then
			v = v.Name
		elseif t == "ColorSequence" then
			local points = {}
			for _, p in v.Keypoints do
				table.insert(points, { p.Time, p.Value.R * 255, p.Value.G * 255, p.Value.B * 255 })
			end
			v = points
		elseif t == "Font" then
			v = v.Family .. " " .. v.Weight.Name
		end
		out[key] = v
	end
	for _, key in { "Size", "Position", "AnchorPoint", "BackgroundColor3", "BackgroundTransparency", "Visible", "ZIndex", "LayoutOrder", "AutomaticSize", "Text", "RichText", "TextScaled", "MaxTextSize", "MaxSize", "PlaceholderText", "TextSize", "TextColor3", "TextXAlignment", "TextYAlignment", "ClipsDescendants", "TextTruncate", "TextWrapped", "LineHeight", "TextTransparency", "FontFace", "Image", "ImageColor3", "ImageTransparency", "ImageRectSize", "ScaleType", "SliceCenter", "SliceScale", "TileSize", "CornerRadius", "Color", "Thickness", "Enabled", "Rotation", "Scale", "Padding", "FillDirection", "HorizontalAlignment", "VerticalAlignment", "PaddingTop", "PaddingRight", "PaddingBottom", "PaddingLeft", "CellSize", "CellPadding" } do
		put(key)
	end
	for _, child in inst:GetChildren() do
		table.insert(out.children, dump(child))
	end
	return out
end

---------------------------------------------------------------------------
-- What there is to look at
---------------------------------------------------------------------------
local C = load("src/client/UI/Components")
local Window = load("src/client/UI/Window")
if process.args[1] then
	local UIArt = load("src/shared/Config/UIArt")
	for _, group in { UIArt.Icons, UIArt.Kit, UIArt.Emotes } do
		for name, art in group do
			art.id = name -- stands in for the number
		end
	end
end

local function find(root, name: string, text: string?)
	for _, d in root:GetDescendants() do
		if d.Name == name and (text == nil or (d:IsA("TextButton") or d:IsA("TextLabel")) and d.Text == text) then
			return d
		end
	end
	return nil
end
local function shown(inst, top): boolean
	while inst and inst ~= top do
		if inst:IsA("GuiObject") and not inst.Visible then
			return false
		end
		inst = inst.Parent
	end
	return true
end
-- (The inventory's bag, the order board and Hank's menu cover the panel that they are in, the pills are a rarity's own color,
-- a coin has a shine, and a button that is switched off is gray on purpose.)
-- A surface that is light and has hardly any colour: what the old menus were made of.
local function pale(root): string?
	for _, d in root:GetDescendants() do
		if d:IsA("GuiObject") and d.ClassName ~= "ViewportFrame" and d.BackgroundTransparency < 0.5 and d.Name ~= "Backdrop" and d.Name ~= "Pill" and d.Name ~= "Shine" and not (d:IsA("TextButton") and not d.Active) and not d:FindFirstChild("Bag", true) and not (d.Name == "Body" and (d:FindFirstChild("BiggerBanner", true) or d:FindFirstChild("Awning", true) or d:FindFirstChild("Speech", true))) and shown(d, root) then
			local gradient = d:FindFirstChildOfClass("UIGradient")
			local points = if gradient then gradient.Color.Keypoints else { { Value = Color3.new(1, 1, 1) } }
			local tint = d.BackgroundColor3
			local all = true
			for _, point in points do
				local r, g, b = point.Value.R * tint.R, point.Value.G * tint.G, point.Value.B * tint.B
				all = all and math.min(r, g, b) > 0.7 and math.max(r, g, b) - math.min(r, g, b) < 0.06
			end
			if all then
				return d:GetFullName()
			end
		end
	end
	return nil
end

local film = {}
local PC, PHONE = { 1280, 720, 58, false }, { 844, 390, 58, true }
local SMALL, UPRIGHT, TINY = { 568, 320, 58, true }, { 390, 780, 58, true }, { 320, 568, 58, true }
local function on(screen)
	C.currentScale = math.clamp(math.min(screen[1] / 1280, screen[2] / 760), 0.55, 1.25)
	viewport = Vector2.new(screen[1], screen[2] - screen[3])
	camera.ViewportSize = Vector2.new(screen[1], screen[2])
	camera.CFrame = CFrame.new(0, 20, 0) * CFrame.Angles(math.rad(-45), 0, 0)
	input.TouchEnabled, input.KeyboardEnabled = screen[4], not screen[4]
end
-- Roblox gives something with an automatic height all the height there is when a frame in it
-- is as high as it is and has something of its own in it. (Only Studio shows it.)
local function stretched(root): string?
	for _, d in root:GetDescendants() do
		if d:IsA("GuiObject") and string.find(d.AutomaticSize.Name, "Y") then
			for _, child in d:GetChildren() do
				if child.ClassName == "Frame" and child.AutomaticSize == Enum.AutomaticSize.None and child.Size.Y.Scale > 0 and child:FindFirstChildWhichIsA("GuiObject", true) then
					return child:GetFullName() .. " stretches it"
				end
			end
		end
	end
	return nil
end
-- The smallest text size counts in pixels of the screen, while a menu is scaled down on a phone:
-- text that may not shrink enough loses its last word there.
local function cutOff(root): string?
	for _, d in root:GetDescendants() do
		if d.ClassName == "UITextSizeConstraint" and d.MinTextSize > 1 then
			return d.Parent:GetFullName() .. " can't shrink to fit"
		end
	end
	return nil
end
local function look(name: string, screen, guis: { string })
	local why = if #problems > 0 then table.concat(problems, "; ") else nil
	table.clear(problems)
	local roots = {}
	for _, gui in guis do
		local root = playerGui[gui].Root
		why = why or pale(root) or stretched(root) or cutOff(root)
		local tree = dump(root)
		local known, full = pcall(function() -- newer versions of Lune don't know its default
			return playerGui[gui].IgnoreGuiInset
		end)
		tree.full = known and full or gui == "FV_HudTop"
		table.insert(roots, tree)
	end
	check(name, why == nil, why)
	film[name] = { width = screen[1], height = screen[2], top = screen[3], scale = C.currentScale, tree = { children = roots } }
end

local AnimalPanel = load("src/client/UI/AnimalPanel")
local function animal(variant: string, name: string, size: number, more: { [string]: any })
	local model = Instance.new("Model")
	more.AnimalUid, more.Variant, more.AnimalName, more.Size = "x", variant, name, size
	for key, value in more do
		model:SetAttribute(key, value)
	end
	return model
end
local cow = animal("Cow_Holstein", "Holstein Cow", 1.2, { Food = 60, Water = 20, Grow = 100, Penned = true })
local llama = animal("Llama_White", "Sir Fluffington the Third", 2.1, { Finish = "Gold", Food = 40, Water = 0, Grow = 1e6, Ready = true })
for _, s in { { "animal", PC, cow }, { "animal_ready", PC, llama }, { "animal_phone", PHONE, llama }, { "animal_small_phone", SMALL, llama }, { "animal_upright_phone", UPRIGHT, cow } } do
	on(s[2])
	AnimalPanel.show(s[3])
	look(s[1], s[2], { "FV_AnimalPanel" })
	local root = playerGui.FV_AnimalPanel
	local kind = find(root, "Kind").Text
	check(s[1] .. ": says what it is", string.find(kind, if s[3] == llama then "Big Gold Llama" else "Holstein Cow", 1, true) == 1, kind)
	table.clear(asked)
	fire(find(root, "Leash"), "Activated")
	check(s[1] .. ": leash", asked[1] == "LeashAnimal", asked[1])
	AnimalPanel.show(s[3])
	table.clear(asked)
	fire(find(root, "Ride"), "Activated")
	check(s[1] .. ": getting on closes it", asked[1] == "On" and find(root, "AnimalPanel") == nil, asked[1])
	s[3]:SetAttribute("RiddenBy", 1)
	AnimalPanel.show(s[3])
	check(s[1] .. ": says you ride it", string.find(find(root, "Status").Text, "You're riding it", 1, true) == 1)
	fire(find(root, "Ride"), "Activated")
	check(s[1] .. ": getting off", asked[2] == "Off", asked[2])
	s[3]:SetAttribute("RiddenBy", nil)
	AnimalPanel.hide()
	AnimalPanel.show(s[3])
	table.clear(asked)
	if s[3] == llama then
		fire(find(root, "Collect"), "Activated")
	end
	fire(find(root, "ToBag"), "Activated")
	check(s[1] .. ": collect and put away", table.concat(asked, " ") == (if s[3] == llama then "Collect StoreAnimal" else "StoreAnimal"), table.concat(asked, " "))
	AnimalPanel.show(s[3])
	fire(find(root, "Close"), "Activated")
	check(s[1] .. ": closes", find(root, "AnimalPanel") == nil)
end

-- Somebody else's animal: only its name, what it is, its size and whose it is.
do
	local free = true
	local put = 0
	AnimalPanel.start(function()
		return free
	end, function()
		put += 1
	end)
	local plain = animal("Cow_Holstein", "Bessie", 1.24, { OwnerUserId = 12, OwnerName = "marina_farms" })
	local gold = animal("Quetzalcoatlus_TealCrest", "Sir Fluffington the Third", 12.75, { OwnerUserId = 13, OwnerName = "a_name_as_long_as_20", Finish = "Gold", Ready = true, Grow = 1e6 })
	for name, screen in { animal_theirs = PC, animal_theirs_phone = PHONE, animal_theirs_small_phone = SMALL, animal_theirs_upright_phone = UPRIGHT, animal_theirs_tiny_phone = TINY } do
		on(screen)
		AnimalPanel.show(gold)
		look(name .. "_gold", screen, { "FV_AnimalPanel" })
		local root = playerGui.FV_AnimalPanel.Root
		check(name .. ": a gold one", find(root, "Finish") ~= nil and find(root, "Kind").Text == "Gigantic Gold Quetzalcoatlus", find(root, "Kind").Text)
		AnimalPanel.show(plain)
		look(name, screen, { "FV_AnimalPanel" })
		check(name .. ": name, size and owner", find(root, "Title", "Bessie") ~= nil and find(find(root, "Size"), "Value").Text == "1.24x" and find(root, "Owner").Text == "Belongs to marina_farms", find(root, "Owner").Text)
		local button = nil
		for _, id in { "Collect", "Ride", "Leash", "ToBag", "Hunger", "Harvest" } do
			button = button or find(root, id)
		end
		check(name .. ": nothing to do with it", button == nil, button)
		fire(find(root, "Close"), "Activated")
		check(name .. ": closes", AnimalPanel.shown() == nil and find(root, "AnimalPanel") == nil)
	end
	on(PC)
	free = false
	AnimalPanel.show(plain)
	check("animal of another: not while something else has the screen", AnimalPanel.shown() == nil)
	free = true
	local before = lastInput
	lastInput = Enum.UserInputType.Gamepad1
	AnimalPanel.show(plain)
	check("animal of another, gamepad: shows", AnimalPanel.shown() == plain)
	bound.FV_AnimalCard("FV_AnimalCard", Enum.UserInputState.Begin)
	check("animal of another, gamepad: B closes it", AnimalPanel.shown() == nil and bound.FV_AnimalCard == nil)
	lastInput = before
end

do
	on(PC)
	local root = playerGui.FV_AnimalPanel
	AnimalPanel.show(animal("Chicken_White", "Peck", 1, { Food = 6, Water = 2, Grow = 100 }))
	check("animal: a small one can't be ridden", find(root, "Ride") == nil and find(root, "Leash") ~= nil)
	AnimalPanel.hide()
	AnimalPanel.show(animal("Chicken_White", "Pecker", 2.5, { Food = 6, Water = 2, Grow = 100 }))
	check("animal: a big one of the same kind can", find(root, "Ride") ~= nil)
	AnimalPanel.hide()

	-- The bar of its item: by how much has grown, whatever the pace is.
	local before = serverTime
	local grow = load("src/shared/AnimalInfo").derive("Chicken_White", 1).growSeconds
	local function bar(part: number, water: number, at: number): (number, string)
		serverTime = at
		AnimalPanel.show(animal("Chicken_White", "Peck", 1, { Food = 6, Water = water, Grow = grow * part }))
		local harvest = find(root, "Harvest")
		local full, time = harvest.Track.Fill.Size.X.Scale, harvest.Time.Text
		AnimalPanel.hide()
		return full, time
	end
	local usual, usualTime = bar(0.5, 2, 300)
	local morning, morningTime = bar(0.5, 2, 1)
	local thirsty, thirstyTime = bar(0.5, 0, 300)
	check("animal: its item's bar is half full halfway, at any pace", math.abs(usual - 0.5) < 0.01 and math.abs(morning - 0.5) < 0.01 and math.abs(thirsty - 0.5) < 0.01, usual .. " " .. morning .. " " .. thirsty)
	check("animal: and the time left stays above it", usualTime ~= morningTime and usualTime ~= thirstyTime, usualTime .. " " .. morningTime .. " " .. thirstyTime)
	local full, ready = bar(1, 2, 300)
	check("animal: a full bar when it is ready", full == 1 and ready == "Ready!", ready)
	check("animal: an empty one at the start", bar(0, 2, 300) < 0.01)
	serverTime = before
end

local AnimalPlacer = load("src/client/Build/AnimalPlacer")
for _, s in { { "place", PC }, { "place_phone", PHONE }, { "place_small_phone", SMALL }, { "place_upright_phone", UPRIGHT } } do
	on(s[2])
	AnimalPlacer.start("b")
	send("RenderStepped")
	look(s[1], s[2], { "FV_AnimalPlacer" })
	local thumbs = playerGui.FV_AnimalPlacer.Root.TouchControls
	check(s[1] .. ": big buttons for a thumb on a touch screen only", thumbs.Visible == (s[2][4] == true))
	if thumbs.Visible then
		lastInput = Enum.UserInputType.Touch
	end
	fire(if thumbs.Visible then thumbs.Confirm else find(playerGui.FV_AnimalPlacer, "Button", "Place"), "Activated")
	look(s[1] .. "_unfenced", s[2], { "FV_AnimalPlacer", "FV_AnimalWarning" })
	fire(find(playerGui.FV_AnimalWarning, "Button", "Pick another spot"), "Activated")
	check(s[1] .. ": pick another spot", playerGui:FindFirstChild("FV_AnimalWarning") == nil and AnimalPlacer.active)
	fire(if thumbs.Visible then thumbs.Cancel else find(playerGui.FV_AnimalPlacer, "Button", "Cancel"), "Activated")
	lastInput = Enum.UserInputType.MouseMovement
	check(s[1] .. ": cancel", playerGui:FindFirstChild("FV_AnimalPlacer") == nil)
end
do
	on(PC)
	lastInput = Enum.UserInputType.Gamepad1
	AnimalPlacer.start("b")
	send("RenderStepped")
	look("place_gamepad", PC, { "FV_AnimalPlacer" })
	check("a gamepad: its keys are shown", playerGui.FV_AnimalPlacer.Root.Keys.Visible)
	local function press(key)
		for _, state in { Enum.UserInputState.Begin, Enum.UserInputState.End } do
			if bound.FV_AnimalPad then
				bound.FV_AnimalPad("FV_AnimalPad", state, { KeyCode = key })
			end
		end
		send("RenderStepped")
	end
	press(Enum.KeyCode.ButtonR1)
	press(Enum.KeyCode.ButtonR2)
	local warning = playerGui:FindFirstChild("FV_AnimalWarning")
	check("a gamepad: RT places, and the question has a button chosen", warning ~= nil)
	press(Enum.KeyCode.ButtonB)
	check("a gamepad: B closes the question", playerGui:FindFirstChild("FV_AnimalWarning") == nil and AnimalPlacer.active)
	press(Enum.KeyCode.ButtonB)
	check("a gamepad: B again puts the animal back", not AnimalPlacer.active and bound.FV_AnimalPad == nil)
	lastInput = Enum.UserInputType.MouseMovement
end

do
	-- The flash round the animal: its color says whether the spot works.
	local Placement = stubs["src/client/Build/Placement"]
	local oldAt, oldAnswer = pens.at, answers.PlaceAnimal
	local function flashes(color): boolean
		AnimalPlacer.start("b")
		send("RenderStepped")
		send("RenderStepped") -- the server's answer shows from the next frame
		local ok = held.FillColor == color and held.OutlineColor == color and #ground:GetChildren() == 2
		for _, disc in ground:GetChildren() do
			ok = ok and disc.Color == color and not disc.CanCollide and not disc.CanQuery
		end
		AnimalPlacer.stop()
		return ok and #ground:GetChildren() == 0
	end
	on(PC)
	check("flash: gold where it isn't fenced in", flashes(load("src/client/UI/Theme").Colors.gold))
	pens.at = function()
		return { inside = true }
	end
	check("flash: green where it can stand", flashes(Placement.VALID_COLOR))
	answers.PlaceAnimal = { ok = true, problem = "Too close to another animal" }
	check("flash: red where it doesn't fit", flashes(Placement.INVALID_COLOR))
	pens.at, answers.PlaceAnimal = oldAt, oldAnswer

	local highlight = Instance.new("Highlight")
	local glow = load("src/client/Build/SpotGlow").new(highlight, Vector3.new(3, 4, 5))
	local function lookAt(color, clock: number): number
		glow.step(CFrame.new(), color, clock)
		return highlight.OutlineTransparency
	end
	local green, red = Placement.VALID_COLOR, Placement.INVALID_COLOR
	local bright, faint, again = lookAt(green, 10), lookAt(green, 10.55), lookAt(green, 11.1)
	check("flash: goes up and down", faint - bright > 0.4 and math.abs(again - bright) < 0.01, faint)
	lookAt(green, 11.6)
	check("flash: another color starts at its brightest", math.abs(lookAt(red, 11.65) - bright) < 0.01)
	glow.destroy()
end

local function windows(name: string, screen, open: () -> ())
	on(screen)
	open()
	look(name, screen, { "FV_Windows" })
end
local function closed(name: string)
	fire(find(playerGui.FV_Windows, "Close"), "Activated")
	check(name .. ": closes", Window.current == nil)
end
local Index = load("src/client/UI/IndexWindow")
windows("index", PC, Index.open)
fire(find(playerGui.FV_Windows, "Section_Gold"), "Activated")
look("index_gold", PC, { "FV_Windows" })
fire(find(playerGui.FV_Windows, "Section_Normal"), "Activated")
closed("index")
windows("index_phone", PHONE, Index.open)
windows("index_upright_phone", UPRIGHT, Index.open)
windows("index_small_phone", SMALL, Index.open)
windows("index_tiny_phone", TINY, Index.open)
do
	-- What is new: a number on the tabs, and "New" on the cards for as long as they look.
	local ours = State.current
	local function badge(tab: string): any
		return find(find(playerGui.FV_Windows, "Section_" .. tab), "NewCount")
	end
	local function tag(page: string, variant: string): any
		return find(find(playerGui.FV_Windows, "Animals" .. page), "Index_" .. variant):FindFirstChild("NewTag")
	end
	for name, screen in { index_new = PC, index_new_phone = PHONE, index_new_small_phone = SMALL, index_new_upright_phone = UPRIGHT, index_new_tiny_phone = TINY, index_new_console = { 1920, 1080, 58, false } } do
		on(screen)
		ours.newIndex = { ["Normal/Frog_Tree"] = true, ["Normal/Duck_White"] = true, ["Big/Cow_Holstein"] = true, ["Gold/Llama_White"] = true, ["Huge/Frog_Tree"] = true }
		table.clear(asked)
		Index.open()
		look(name, screen, { "FV_Windows" })
		check(name .. ": the new ones on the open page say so", tag("Sizes", "Frog_Tree") ~= nil and tag("Sizes", "Duck_White") ~= nil and tag("Sizes", "Cow_Holstein") == nil)
		check(name .. ": looking at them counts", #asked == 1 and asked[1] == "IndexSeen" and #lastArgs.refs == 2 and not badge("Normal").Visible)
		check(name .. ": the other tabs say how many", badge("Big").Visible and badge("Big").Text.Text == "1" and badge("Gold").Text.Text == "1")
		check(name .. ": not one that was never caught", not badge("Huge").Visible)
		send("State")
		check(name .. ": they say so until another tab", tag("Sizes", "Frog_Tree") ~= nil and #asked == 1)
		fire(find(playerGui.FV_Windows, "Section_Big"), "Activated")
		check(name .. ": the same cards on another page", tag("Sizes", "Cow_Holstein") ~= nil and tag("Sizes", "Frog_Tree") == nil and not badge("Big").Visible)
		fire(find(playerGui.FV_Windows, "Section_Gold"), "Activated")
		look(name .. "_gold", screen, { "FV_Windows" })
		check(name .. ": gold too", #find(playerGui.FV_Windows, "AnimalsGold"):GetDescendants() > 0 and find(playerGui.FV_Windows, "AnimalsGold"):FindFirstChild("NewTag", true) ~= nil and not badge("Gold").Visible)
		fire(find(playerGui.FV_Windows, "Section_Normal"), "Activated")
		check(name .. ": back at the first tab nothing is new", tag("Sizes", "Frog_Tree") == nil)
		ours.newIndex["Normal/Frog_Tree"] = true
		send("State")
		check(name .. ": one that comes in while they look", tag("Sizes", "Frog_Tree") ~= nil and ours.newIndex["Normal/Frog_Tree"] == nil)
		closed(name)
	end
	ours.newIndex = {}
end
local usual = table.clone(ANIMALS)
do
	-- Hundreds of cards: only those near the screen have something in them.
	for i = 1, 60 do
		table.insert(ANIMALS, "Cow_Test" .. i)
	end
	on(PC)
	measured.Place = { Vector2.new(174, 178), Vector2.new(0, 5000) } -- far below the screen
	Index.open()
	local function filled(): number
		local n = 0
		for _, d in find(playerGui.FV_Windows, "AnimalsSizes"):GetDescendants() do
			n += if d.Name == "Place" and #d:GetChildren() > 0 then 1 else 0
		end
		return n
	end
	send("Heartbeat")
	check("index_many: it opens with the first cards only", filled() == 12, filled())
	measured.Place = { Vector2.new(174, 178), Vector2.new(0, 100) }
	for _ = 1, 200 do
		send("Heartbeat")
	end
	check("index_many: the others are filled when they come near", filled() == #ANIMALS, filled())
	local card = find(find(playerGui.FV_Windows, "AnimalsSizes"), "Index_Cow_Test9")
	check("index_many: with what they should say", find(card, "Status").Text == "Not caught yet")
	measured.Place = nil
	closed("index_many")
	table.clear(ANIMALS)
	table.move(usual, 1, #usual, 1, ANIMALS)
end
table.clear(ANIMALS) -- the longest names there are
for _, name in { "KomodoDragon_Black", "KomodoDragon_Olive", "KomodoDragon_Grey" } do
	table.insert(ANIMALS, name)
end
for name, screen in { index_long = PC, index_long_phone = PHONE, index_long_upright_phone = UPRIGHT, index_long_tiny_phone = TINY } do
	windows(name, screen, Index.open)
	fire(find(playerGui.FV_Windows, "Section_Diamond"), "Activated")
	look(name .. "_diamond", screen, { "FV_Windows" })
	fire(find(playerGui.FV_Windows, "Section_Normal"), "Activated")
end
table.clear(ANIMALS)
table.move(usual, 1, #usual, 1, ANIMALS)

local Suggestions = load("src/client/UI/SuggestionUI")
local function board()
	Suggestions.open({ Position = Vector3.zero })
end
windows("suggestions_read_small_phone", SMALL, board)
windows("suggestions_read_upright_phone", UPRIGHT, board)
windows("suggestions_read", PC, board)
closed("suggestions")
State.current.isAdmin = false
windows("suggestions", PC, board)
windows("suggestions_small_phone", SMALL, board)
windows("suggestions_upright_phone", UPRIGHT, board)
windows("suggestions_phone", PHONE, board)
local note = find(playerGui.FV_Windows, "Note")
note.Text = "More ducks"
fire(note, ".Text")
table.clear(asked)
fire(find(playerGui.FV_Windows, "SendButton"), "Activated")
check("suggestions: pin it up", asked[1] == "LeaveSuggestion", asked[1])
closed("suggestions_phone")

local Inventory = load("src/client/UI/Inventory")
Inventory.setAnimalPlaceHandler(function() end)
windows("inventory_small_phone", SMALL, Inventory.open)
windows("inventory_upright_phone", UPRIGHT, Inventory.open)
windows("inventory_tiny_phone", TINY, Inventory.open)
windows("inventory", PC, Inventory.open)
fire(find(playerGui.FV_Windows, "Tab_Food & Water"), "Activated")
look("inventory_items", PC, { "FV_Windows" })
fire(find(playerGui.FV_Windows, "Tab_Goods"), "Activated")
look("inventory_goods", PC, { "FV_Windows" })
do
	local before = { State.current.goods, State.current.goodsAt }
	State.current.goods = { cow_milk = 6, ["cow_milk:Big"] = 1, chicken_egg = 40, lion_hair = 2, ["chicken_egg:Gold"] = 1, trex_tooth = 1 }
	State.current.goodsAt = { chicken_egg = 90, cow_milk = 80 }
	send("State")
	local function first(): string
		local best, at = "", math.huge
		for _, d in find(playerGui.FV_Windows, "Grid"):GetChildren() do
			if string.find(d.Name, "^Good_") and d.LayoutOrder < at then
				best, at = d.Name, d.LayoutOrder
			end
		end
		return best
	end
	check("goods: the dearest first", first() == "Good_trex_tooth", first())
	for _, way in { { "newest", "Good_chicken_egg" }, { "name", "Good_chicken_egg:Gold" }, { "rarity", "Good_trex_tooth" }, { "price", "Good_trex_tooth" } } do
		fire(find(playerGui.FV_Windows, "Sort_" .. way[1]), "Activated")
		check("goods: sort by " .. way[1], first() == way[2], first())
	end
	for name, screen in { inventory_goods_sort = PC, inventory_goods_sort_phone = PHONE, inventory_goods_sort_small_phone = SMALL, inventory_goods_sort_upright_phone = UPRIGHT, inventory_goods_sort_tiny_phone = TINY } do
		windows(name, screen, Inventory.open)
	end
	check("goods: the buttons are there", find(playerGui.FV_Windows, "Sort").Visible)
	fire(find(playerGui.FV_Windows, "Tab_Animals"), "Activated")
	check("animals: no sort buttons", not find(playerGui.FV_Windows, "Sort").Visible)
	State.current.goods, State.current.goodsAt = before[1], before[2]

	-- What is behind an animal's picture is the color of its rarity, gold ones too.
	local Rarity, AnimalCard = load("src/shared/Config/Rarity"), load("src/client/UI/AnimalCard")
	check("animals: colors by rarity", AnimalCard.rarityColor("Frog_Green") == Rarity.get("Common").color and AnimalCard.rarityColor("Lion_Golden") == Rarity.get("Legendary").color)
	local herd = State.current.animals
	State.current.animals = { record("r1", "Cow_Holstein", "Holstein Cow", 1.2), record("r2", "Llama_White", "Llama", 1), record("r3", "Frog_Tree", "Hoppy", 1, "Gold"), record("r4", "Lion_Golden", "Leo", 1), record("r5", "TRex_Green", "Sir Fluffington the Third", 6.02, "Diamond") }
	for name, screen in { inventory_animals_rarity = PC, inventory_animals_phone = PHONE, inventory_animals_small_phone = SMALL, inventory_animals_upright_phone = UPRIGHT, inventory_animals_tiny_phone = TINY } do
		windows(name, screen, Inventory.open)
	end
	local odds = load("src/shared/WildOdds")
	local card = find(playerGui.FV_Windows, "Animal_r3")
	check("animals: the odds of a chase's sign", string.find(find(card, "Odds").Text, odds.text(odds.chance("Frog_Tree", 1, "Gold")), 1, true) ~= nil, find(card, "Odds").Text)
	for name, screen in { release = PC, release_phone = PHONE, release_upright_phone = UPRIGHT } do
		windows(name .. "_inventory", screen, Inventory.open)
		table.clear(asked)
		fire(find(find(playerGui.FV_Windows, "Animal_r5"), "Release"), "Activated")
		look(name, screen, { "FV_Windows" })
		check(name .. ": asks first", #asked == 0 and find(playerGui.FV_Windows, "Warning") ~= nil)
		fire(find(playerGui.FV_Windows, "No"), "Activated")
		check(name .. ": keeping it goes back", #asked == 0 and find(playerGui.FV_Windows, "Animal_r5") ~= nil)
		fire(find(find(playerGui.FV_Windows, "Animal_r5"), "Release"), "Activated")
		fire(find(playerGui.FV_Windows, "Yes"), "Activated")
		check(name .. ": lets it go", asked[1] == "ReleaseAnimal" and lastArgs.uid == "r5" and lastArgs.confirmed == true and Window.current == nil, asked[1])
	end
	on(PC)
	Inventory.open()
	State.current.animals = herd
end
closed("inventory")
do
	-- What is new: a number on the tabs, and "New" on the cards for as long as they look.
	local ours = State.current
	local before = { ours.inventory, ours.goods, ours.newItems }
	local function badge(tab: string): any
		return find(find(playerGui.FV_Windows, "Tab_" .. tab), "NewCount")
	end
	local function tag(card: string): any
		return find(playerGui.FV_Windows, card):FindFirstChild("NewTag")
	end
	for name, screen in { inventory_new = PC, inventory_new_phone = PHONE, inventory_new_small_phone = SMALL, inventory_new_upright_phone = UPRIGHT, inventory_new_console = { 1920, 1080, 58, false } } do
		on(screen)
		ours.inventory = { trough_wooden = 2, feedtrough_wooden = 1, food_common = 12, fence_t2 = 40 }
		ours.goods = { cow_milk = 6, ["cow_milk:Big"] = 1, chicken_egg = 3 }
		Inventory.open()
		fire(find(playerGui.FV_Windows, "Tab_Fences"), "Activated")
		ours.newItems = { ["animal/b"] = true, ["animal/c"] = true, ["good/cow_milk:Big"] = true, ["item/food_common"] = true, ["crate/crate_water"] = true }
		send("State")
		check(name .. ": every tab says how many", badge("Animals").Text.Text == "2" and badge("Goods").Text.Text == "1" and badge("Food & Water").Visible and badge("Landscape & Decor").Visible and not badge("Fences").Visible)
		table.clear(asked)
		fire(find(playerGui.FV_Windows, "Tab_Animals"), "Activated")
		look(name, screen, { "FV_Windows" })
		check(name .. ": the new ones say so", tag("Animal_b") ~= nil and tag("Animal_c") ~= nil and tag("Animal_a") == nil)
		check(name .. ": looking at them counts", asked[1] == "NewItemsSeen" and #lastArgs.refs == 2 and not badge("Animals").Visible and ours.newItems["animal/b"] == nil)
		send("State")
		check(name .. ": they say so until another tab", tag("Animal_b") ~= nil and #asked == 1)
		fire(find(playerGui.FV_Windows, "Tab_Goods"), "Activated")
		look(name .. "_goods", screen, { "FV_Windows" })
		check(name .. ": goods too", tag("Good_cow_milk:Big") ~= nil and tag("Good_cow_milk") == nil and not badge("Goods").Visible)
		ours.goods.cow_milk += 1
		ours.newItems["good/cow_milk"] = true
		send("State")
		check(name .. ": one that comes in while they look", tag("Good_cow_milk") ~= nil and ours.newItems["good/cow_milk"] == nil)
		fire(find(playerGui.FV_Windows, "Tab_Animals"), "Activated")
		check(name .. ": back at the first tab nothing is new", tag("Animal_b") == nil)
		fire(find(playerGui.FV_Windows, "Tab_Landscape & Decor"), "Activated")
		check(name .. ": crates too", tag("Crate_crate_water") ~= nil)
		fire(find(playerGui.FV_Windows, "Tab_Food & Water"), "Activated")
		look(name .. "_items", screen, { "FV_Windows" })
		check(name .. ": and items", tag("Inv_food_common") ~= nil and next(ours.newItems) == nil)
		-- What the search leaves out hasn't been seen.
		ours.newItems = { ["item/food_common"] = true, ["item/trough_wooden"] = true }
		local box = find(playerGui.FV_Windows, "Search"):FindFirstChildWhichIsA("TextBox", true)
		box.Text = "trough"
		fire(box, ".Text")
		send("State")
		check(name .. ": but not what the search hides", ours.newItems["item/food_common"] and not ours.newItems["item/trough_wooden"])
		box.Text = ""
		fire(box, ".Text")
		check(name .. ": until it is shown again", next(ours.newItems) == nil)
		closed(name)
	end
	ours.inventory, ours.goods, ours.newItems = before[1], before[2], before[3]
end
for name, screen in { inventory_crates = PC, inventory_crates_phone = PHONE, inventory_crates_small_phone = SMALL, inventory_crates_upright_phone = UPRIGHT } do
	on(screen)
	Inventory.open()
	fire(find(playerGui.FV_Windows, "Tab_Landscape & Decor"), "Activated")
	look(name, screen, { "FV_Windows" })
	table.clear(asked)
	local card = find(playerGui.FV_Windows, "Crate_crate_water")
	fire(find(card, "Open"), "Activated")
	check(name .. ": opens the one that was picked", asked[1] == "Open crate_water", asked[1])
	if Window.current then
		closed(name)
	end
end

-- The order board, with the longest names of items there are.
local Trading = load("src/client/UI/TradingUI")
local wanted = { "komodo_scale", "tortoise_egg", "cheetah_fur", "cow_milk", "zebra_hair", "tree_frog_slime" }
local orders = { window = 1, endsAt = os.time() + 200, list = {}, slots = 1 }
for i = 1, 10 do
	local items = {}
	for j = 1, 3 do
		items[j] = { key = wanted[(i + j - 2) % #wanted + 1], count = j }
	end
	local order = { buyer = "Farmer " .. i, items = items, pay = 0, done = false }
	order.pay = math.floor(load("src/shared/Config/Orders").sellValue(order) * (2 + i / 10))
	if i == 10 then
		order.items, order.pay = { { key = "cow_milk", count = 1 } }, 999999
	end
	orders.list[i] = order
end
State.current.orders = orders
State.current.rebirth = { coinMultiplier = 1 }
for name, screen in { orders = PC, orders_phone = PHONE, orders_small_phone = SMALL, orders_upright_phone = UPRIGHT } do
	windows(name, screen, Trading.openOrders)
	local names = 0
	for _, d in playerGui.FV_Windows:GetDescendants() do
		if d.Name == "Name" and d:IsA("TextLabel") and d.Text == "Komodo Dragon Scale" then
			names += if d.TextScaled then 1 else 0
		end
	end
	check(name .. ": long names shrink", names > 0, names)
	local board = find(playerGui.FV_Windows, "Board")
	check(name .. ": one board for every world", find(board, "Title").Text == "Orders" and board:FindFirstChild("Worlds") == nil)
	local first, last = find(playerGui.FV_Windows, "Order1"), find(playerGui.FV_Windows, "Order10")
	local much, little = find(first, "Amount").Text, find(last, "Amount").Text
	check(name .. ": prices", string.match(much, "^%d+%.?%d*M$") ~= nil and string.match(find(first, "More").Text, "^%+%d+%.?%d*M more") ~= nil and little == "999,999", much .. " and " .. little)
	closed(name)
end

-- Advertising: one place, and the second one from World 2 on.
do
	local goods, good = State.current.goods, load("src/shared/Config/Goods")
	State.current.goods = { komodo_scale = 3, ["cheetah_fur:Big:Gold"] = 1, cow_milk = 1200, tortoise_egg = 2 }
	for name, screen in { advertise = PC, advertise_phone = PHONE, advertise_small_phone = SMALL, advertise_upright_phone = UPRIGHT } do
		orders.shown, orders.shown2, orders.slots = nil, nil, 1
		windows(name .. "_locked", screen, Trading.openOrders)
		local root = playerGui.FV_Windows
		local function press(what: string)
			fire(find(root, what), "Activated")
		end
		check(name .. ": the second place is locked", find(find(root, "Slot2"), "Lock").Visible and not find(find(root, "Slot1"), "Lock").Visible and find(root, "Go2").Text == "Unlocks in World 2" and not find(root, "Go2").Active)
		press("Slot2")
		press("komodo_scale")
		check(name .. ": an item goes to the first place", find(root, "Go1").Active and find(find(root, "Slot2"), "Empty").Visible == false)
		closed(name)
		orders.slots = 2
		Trading.openOrders()
		root = playerGui.FV_Windows
		press("komodo_scale")
		table.clear(asked)
		press("Go1")
		check(name .. ": advertises in the first place", asked[1] == "ShowGood" and lastArgs.key == "komodo_scale" and lastArgs.slot == 1, asked[1])
		-- The new state isn't here yet: the next item still leaves the first place alone.
		check(name .. ": says so", find(root, "Go1").Text == "Take out" and find(root, "Running1").Visible and not find(root, "Running2").Visible and not find(root, "Go2").Active)
		press("cheetah_fur:Big:Gold")
		check(name .. ": the second item goes to the free place", find(root, "Go1").Text == "Take out" and find(root, "Go2").Text == "Advertise" and find(root, "Go2").Active)
		look(name .. "_second", screen, { "FV_Windows" })
		press("komodo_scale")
		press("Slot1")
		press("tortoise_egg")
		press("cheetah_fur:Big:Gold")
		press("Go2")
		check(name .. ": and is advertised there", lastArgs.key == "cheetah_fur:Big:Gold" and lastArgs.slot == 2 and find(root, "Go1").Text == "Take out" and find(root, "Go2").Text == "Take out")
		orders.shown, orders.shown2 = "komodo_scale", "cheetah_fur"
		closed(name)
		windows(name .. "_both", screen, Trading.openOrders)
		root = playerGui.FV_Windows
		check(name .. ": both", find(root, "Go2").Text == "Take out" and string.find(find(root, "Hint").Text, good.label("cheetah_fur"), 1, true) ~= nil)
		table.clear(asked)
		press("cow_milk")
		check(name .. ": a third one replaces neither", #asked == 0 and find(root, "Go1").Text == "Take out" and find(root, "Go2").Text == "Take out" and string.find(find(root, "Hint").Text, good.label("komodo_scale"), 1, true) ~= nil)
		press("Go1")
		check(name .. ": takes the first one out", asked[1] == "HideGood" and lastArgs.slot == 1 and find(root, "Go1").Text == "Advertise" and not find(root, "Go1").Active and find(find(root, "Slot1"), "Empty").Visible and find(root, "Go2").Text == "Take out", asked[1])
		press("cow_milk")
		press("Go1")
		check(name .. ": and another one in", lastArgs.key == "cow_milk" and lastArgs.slot == 1 and find(root, "Go1").Text == "Take out")
		closed(name)
		-- A Big and a Diamond one of the same good.
		local usualGoods = State.current.goods
		State.current.goods = { ["komodo_scale:Gigantic:Diamond"] = 1, ["komodo_scale:Gigantic:Gold"] = 1, komodo_scale = 3 }
		orders.shown, orders.shown2 = nil, nil
		Trading.openOrders()
		root = playerGui.FV_Windows
		press("komodo_scale:Gigantic:Diamond")
		press("Go1")
		press("komodo_scale:Gigantic:Gold")
		check(name .. ": another kind of the same item goes beside it", find(root, "Go1").Text == "Take out" and find(root, "Go2").Active and find(root, "Go2").Text == "Advertise")
		press("Go2")
		check(name .. ": and is advertised too", lastArgs.key == "komodo_scale:Gigantic:Gold" and lastArgs.slot == 2 and find(root, "Go1").Text == "Take out" and find(root, "Go2").Text == "Take out")
		closed(name)
		orders.shown, orders.shown2 = "komodo_scale:Gigantic:Diamond", "komodo_scale:Gigantic:Gold"
		State.current.goods = { ["komodo_scale:Gigantic:Gold"] = 1, komodo_scale = 3 }
		windows(name .. "_same", screen, Trading.openOrders)
		root = playerGui.FV_Windows
		check(name .. ": both stay, also when one is handed in", find(root, "Go1").Text == "Take out" and find(root, "Go2").Text == "Take out" and string.find(find(root, "Hint").Text, "Gigantic Diamond and Gigantic Gold Komodo Dragon Scale", 1, true) ~= nil, find(root, "Hint").Text)
		closed(name)
		State.current.goods = usualGoods
	end
	orders.shown, orders.shown2, orders.slots = nil, nil, 1
	State.current.goods = goods
end

-- Hank's menu, and choosing animals to sell there.
do
	local before = State.current.animals
	local herd = {}
	for i, variant in { "Cow_Holstein", "Llama_White", "Frog_Tree", "Duck_Mallard", "Cow_Highland", "Frog_Green", "Duck_White" } do
		herd[i] = record("s" .. i, variant, if i == 2 then "Sir Fluffington the Third" else variant, if i == 2 then 2.1 else 1, if i == 2 then "Gold" else nil)
	end
	herd[1].placed = { x = 0, z = 0, yaw = 0 }
	herd[7].placed = { x = 0, z = 0, yaw = 0, loose = true }
	for name, screen in { sell = PC, sell_phone = PHONE, sell_small_phone = SMALL, sell_upright_phone = UPRIGHT } do
		State.current.animals = herd
		windows(name .. "_menu", screen, Trading.openMenu)
		local root = playerGui.FV_Windows
		fire(find(root, "Choice4"), "Activated")
		look(name .. "_none", screen, { "FV_Windows" })
		local function card(i: number)
			return find(root, "Animal_s" .. i)
		end
		check(name .. ": only the animals in the inventory", card(1) == nil and card(2) ~= nil and card(6) ~= nil and card(7) == nil)
		check(name .. ": nothing to sell yet", not find(root, "Sell").Active)
		for _, i in { 6, 4, 2, 6, 3 } do -- 6 twice: off again
			fire(find(card(i), "Pick"), "Activated")
		end
		check(name .. ": an X on the chosen ones", find(card(4), "Cross").Visible and find(card(2), "Cross").Visible and not find(card(6), "Cross").Visible)
		look(name .. "_chosen", screen, { "FV_Windows" })
		table.clear(asked)
		fire(find(root, "Sell"), "Activated")
		look(name .. "_question", screen, { "FV_Windows" })
		check(name .. ": asks first", #asked == 0 and string.find(find(root, "Warning").Text, "1,114 coins", 1, true) ~= nil, find(root, "Warning").Text)
		fire(find(root, "Keep"), "Activated")
		check(name .. ": keeping them sells nothing", #asked == 0 and find(root, "Question") == nil and find(card(4), "Cross").Visible)
		fire(find(root, "Sell"), "Activated")
		fire(find(root, "SellYes"), "Activated")
		table.sort(lastArgs.uids)
		check(name .. ": sells those", asked[1] == "SellAnimals" and lastArgs.confirmed == true and table.concat(lastArgs.uids, " ") == "s2 s3 s4", table.concat(lastArgs.uids, " "))
		State.current.animals = { herd[1], herd[5], herd[6] }
		send("State")
		check(name .. ": they are gone", card(4) == nil and card(5) ~= nil and not find(root, "Sell").Active)
		fire(find(root, "Back"), "Activated")
		check(name .. ": back to Hank", find(root, "Choice1") ~= nil)
		closed(name)
	end
	State.current.animals = before
end

local Naming = load("src/client/UI/NamingScreen")
local mine = State.current.animals
local Feed = load("src/shared/Config/Feed")
local Zoo = load("src/shared/Animals")
-- One animal of each rarity that has any, from the first zone with it.
local ofRarity: { [string]: string } = {}
for _, list in Zoo.ZONES do
	local rarity = Feed.rarityOfSpecies(list[1])
	ofRarity[rarity] = ofRarity[rarity] or list[1]
end
local screens = {
	{ "naming", PC, "open", mine[1], "UNCOMMON" },
	{ "naming_gold_phone", PHONE, "open", mine[2], Feed.rarityOfSpecies("Llama"):upper() .. " BIG GOLD" },
	{ "rename", PC, "rename", mine[3], Feed.rarityOfSpecies("Frog"):upper() .. " GIGANTIC" },
	{ "rename_upright_phone", UPRIGHT, "rename", mine[2], Feed.rarityOfSpecies("Llama"):upper() .. " BIG GOLD" },
	{ "rename_small_phone", SMALL, "rename", mine[2], Feed.rarityOfSpecies("Llama"):upper() .. " BIG GOLD" },
	{ "naming_gold_small_phone", SMALL, "open", mine[2], Feed.rarityOfSpecies("Llama"):upper() .. " BIG GOLD" },
}
for rarity, species in ofRarity do
	table.insert(screens, { "naming_" .. rarity, PC, "open", record("r", species, species, 1), rarity:upper() })
	-- The widest row there can be
	table.insert(screens, { "naming_" .. rarity .. "_upright_phone", UPRIGHT, "open", record("r", species, species, 7, "Diamond"), rarity:upper() .. " GIGANTIC DIAMOND" })
end
for _, s in screens do
	on(s[2])
	Naming[s[3]](s[4])
	look(s[1], s[2], { "FV_Naming" })
	local gui = playerGui.FV_Naming
	local badges = {}
	for _, pill in find(gui, "Badges"):GetChildren() do
		if pill:IsA("Frame") then
			table.insert(badges, pill)
		end
	end
	table.sort(badges, function(a, b)
		return a.LayoutOrder < b.LayoutOrder
	end)
	local words = {}
	for _, pill in badges do
		table.insert(words, find(pill, "Text").Text)
	end
	check(s[1] .. ": shows the rarity", table.concat(words, " ") == s[5], table.concat(words, " "))
	find(gui, "NameBox").Text = "Daisy"
	table.clear(asked)
	fire(find(gui, "Confirm"), "Activated")
	check(s[1] .. ": saves the name", asked[1] == "RenameAnimal" and not Naming.isOpen(), asked[1])
end

-- Where an animal's details stand, for every place a card can have
local Card = load("src/client/UI/AnimalCard")
local worst = nil
for _, area in { Vector2.new(990, 540), Vector2.new(990, 350), Vector2.new(605, 860), Vector2.new(620, 300) } do
	for _, size in { Vector2.new(134, 160), Vector2.new(290, 98), Vector2.new(440, 98) } do
		for x = 0, area.X - size.X, 20 do
			for y = -60, area.Y - 40, 20 do
				local anchor, spot = Card.tooltipSpot(Vector2.new(x, y), size, area)
				local corner = spot - anchor * Vector2.new(300, 185)
				if corner.X < 0 or corner.Y < 0 or corner.X + 300 > area.X or corner.Y + 185 > area.Y then
					worst = string.format("card %s at %d, %d in %s: %s", tostring(size), x, y, tostring(area), tostring(corner))
				end
			end
		end
	end
end
check("an animal's details stay on the board", worst == nil, worst)

-- Trading
local Trade = load("src/client/UI/TradeUI")
Trade.start(player, function()
	return false
end, function() end)
local function another(id: number, display: string, name: string, attributes: any)
	return { UserId = id, DisplayName = display, Name = name, GetAttribute = function(_, key)
		return attributes[key]
	end }
end
local marina = { userId = 2, name = "marina_farms", displayName = "Marina" }
local function offers(mine: any, theirs: any, more: any?)
	local v = { version = 1, partner = marina, mine = mine, theirs = theirs, accepted = false, theyAccepted = false, acceptFrom = 0, saving = false }
	for key, value in more or {} do
		v[key] = value
	end
	send("Trade", { kind = "view", view = v })
end
local nothing = { animals = {}, goods = {}, items = {}, coins = 0 }
local cows = { animals = { mine[1], mine[2] }, goods = { cow_milk = 4 }, items = { fence_t2 = 12 }, coins = 1500 }
local frogs = { animals = { record("z", "Frog_Tree", "Montgomery the Thunderer", 6, "Diamond") }, goods = { ["llama_wool:Big:Gold"] = 2 }, items = {}, coins = 50000000000 }
for _, s in { { "", PC }, { "_phone", PHONE }, { "_small_phone", SMALL }, { "_upright_phone", UPRIGHT } } :: { { any } } do
	local to, screen = s[1], s[2]
	others = { player }
	windows("trade_nobody" .. to, screen, Trade.toggle)
	Window.close()
	others = { player, marina and another(2, "Marina", "marina_farms", {}), another(3, "TheLongestDisplayName", "a_name_as_long_as_20", { Trading = true }), another(4, "Dusty", "dusty77", { InMinigame = true }) }
	windows("trade_list" .. to, screen, Trade.toggle)
	table.clear(asked)
	fire(find(find(playerGui.FV_Windows, "Player_2"), "Ask"), "Activated")
	check("trade" .. to .. ": asks", asked[1] == "AskTrade" and lastArgs.userId == 2)
	Window.close()
	send("Trade", { kind = "ask", userId = 2, name = marina.name, displayName = marina.displayName, seconds = 30 })
	Trade.toggle()
	send("Trade", { kind = "askOver", userId = 2 })
	send("Trade", { kind = "ask", userId = 2, name = marina.name, displayName = marina.displayName, seconds = 30 })
	check("trade" .. to .. ": no question over the list", playerGui:FindFirstChild("FV_TradeAsk") == nil)
	Window.close()
	Trade.toggle()
	look("trade_asked" .. to, screen, { "FV_Windows" })
	check("trade" .. to .. ": the list says who asks", find(find(playerGui.FV_Windows, "Players"), "Title").Text == "Marina wants to trade with you!" and find(find(playerGui.FV_Windows, "Player_2"), "Ask").Text == "Say yes!")
	Window.close()
	send("Trade", { kind = "ask", userId = 2, name = marina.name, displayName = marina.displayName, seconds = 30 })
	look("trade_question" .. to, screen, { "FV_TradeAsk" })
	fire(find(playerGui.FV_TradeAsk, "Yes"), "Activated")
	check("trade" .. to .. ": says yes", asked[2] == "AnswerTrade" and lastArgs.yes == true and playerGui:FindFirstChild("FV_TradeAsk") == nil)
	offers(nothing, nothing)
	check("trade" .. to .. ": opens by itself", Window.current ~= nil and Window.current.name == "Trade")
	look("trade_empty" .. to, screen, { "FV_Windows" })
	offers(cows, frogs, { acceptFrom = serverTime + 2 })
	look("trade_wait" .. to, screen, { "FV_Windows" })
	offers(cows, nothing)
	check("trade" .. to .. ": a renamed animal shows its kind", string.find(find(find(playerGui.FV_Windows, "Tile_b"), "Kind").Text, "Llama") ~= nil and find(find(playerGui.FV_Windows, "Tile_a"), "Kind") == nil)
	check("trade" .. to .. ": warns about nothing", string.find(find(playerGui.FV_Windows, "Line").Text, "you get nothing") ~= nil)
	offers(cows, frogs, { theyAccepted = true, version = 7 })
	look("trade_offers" .. to, screen, { "FV_Windows" })
	-- Their animal, on the right (below, on an upright phone), in a window that is scaled.
	local board = if to == "_upright_phone" then Vector2.new(709, 960) elseif to == "_small_phone" then Vector2.new(980, 470) elseif to == "_phone" then Vector2.new(1080, 560) else Vector2.new(1080, 680)
	local from = Vector2.new(30, 20)
	local at = if to == "" then Vector2.new(702, 133) elseif to == "_upright_phone" then Vector2.new(353, 540) elseif to == "_small_phone" then Vector2.new(509, 231) else Vector2.new(558, 230)
	local size = if to == "" then Vector2.new(139, 165) elseif to == "_upright_phone" then Vector2.new(290, 108) elseif to == "_small_phone" then Vector2.new(410, 103) else Vector2.new(460, 103)
	measured = { Ruler = { Vector2.new(100, 100) * C.currentScale, from }, Board = { board * C.currentScale, from }, Tile_z = { size * C.currentScale, from + at * C.currentScale } }
	fire(find(playerGui.FV_Windows, "Tile_z"), "MouseEnter")
	measured = {}
	local tip = nil
	for _, d in playerGui.FV_Windows:GetDescendants() do
		tip = if d.Name == "AnimalTooltip" and d.Visible then d else tip
	end
	local left = if tip then tip.Position.X.Offset - tip.AnchorPoint.X * 300 else -1
	check("trade" .. to .. ": an animal's details are on the board", tip ~= nil and left >= 0 and left + 300 <= board.X and tip.Position.Y.Offset >= 0 and tip.Position.Y.Offset <= board.Y, if tip then tostring(tip.Position) else "not shown")
	look("trade_details" .. to, screen, { "FV_Windows" })
	fire(find(playerGui.FV_Windows, "Tile_z"), "MouseLeave")
	fire(find(playerGui.FV_Windows, "Accept"), "Activated")
	check("trade" .. to .. ": accepts what is shown", asked[#asked] == "AcceptTrade" and lastArgs.version == 7 and lastArgs.on == true)
	fire(find(playerGui.FV_Windows, "Tile_a"), "Activated")
	check("trade" .. to .. ": a tap takes it out", asked[#asked] == "OfferTrade" and lastArgs.id == "a" and lastArgs.count == 0)
	fire(find(playerGui.FV_Windows, "Add"), "Activated")
	local sheet = find(playerGui.FV_Windows, "Picker")
	look("trade_animals" .. to, screen, { "FV_Windows" })
	fire(find(sheet, "Tile_c"), "Activated")
	check("trade" .. to .. ": offers an animal", lastArgs.kind == "animal" and lastArgs.id == "c" and lastArgs.count == 1)
	fire(find(sheet, "Tab_Items"), "Activated")
	fire(find(sheet, "Tile_food_common"), "Activated")
	fire(find(sheet, "StepAll"), "Activated")
	check("trade" .. to .. ": the open bag stays", lastArgs.id == "food_common" and lastArgs.count == 11, lastArgs.count)
	fire(find(sheet, "Tile_fence_t2"), "Activated")
	look("trade_amount" .. to, screen, { "FV_Windows" })
	fire(find(sheet, "Step+10"), "Activated")
	check("trade" .. to .. ": ten more", lastArgs.id == "fence_t2" and lastArgs.count == 22, lastArgs.count)
	fire(find(sheet, "Tab_Coins"), "Activated")
	look("trade_coins" .. to, screen, { "FV_Windows" })
	check("trade" .. to .. ": shows the coins offered", find(sheet, "Box").Text == "1,500", find(sheet, "Box").Text)
	for _, typed in { { "2,000", 2000 }, { "3.5k", 3500 }, { "9b", 125000 }, { "", 0 } } :: { { any } } do
		fire(find(sheet, "Box"), "Focused")
		find(sheet, "Box").Text = typed[1]
		fire(find(sheet, "Box"), "FocusLost")
		check("trade" .. to .. ": typing " .. typed[1], lastArgs.kind == "coins" and lastArgs.count == typed[2], lastArgs.count)
	end
	fire(find(sheet, "Plus2"), "Activated")
	check("trade" .. to .. ": more coins with a button", lastArgs.count == 11500, lastArgs.count)
	fire(find(sheet, "All"), "Activated")
	check("trade" .. to .. ": all coins", lastArgs.count == 125000, lastArgs.count)
	fire(find(sheet, "Box"), "Focused")
	find(sheet, "Box").Text = "many"
	local before = #asked
	fire(find(sheet, "Box"), "FocusLost")
	check("trade" .. to .. ": words are no amount", #asked == before and find(sheet, "Box").Text == "1,500")
	fire(find(sheet, "Tab_Animals"), "Activated")
	fire(find(sheet, "Done"), "Activated")
	check("trade" .. to .. ": back to the offers", find(playerGui.FV_Windows, "Picker") == nil)
	offers(cows, frogs, { accepted = true, theyAccepted = true, saving = true })
	look("trade_saving" .. to, screen, { "FV_Windows" })
	send("Trade", { kind = "over", done = true, message = "You traded with Marina!", got = frogs })
	look("trade_done" .. to, screen, { "FV_Windows" })
	fire(find(playerGui.FV_Windows, "Great"), "Activated")
	offers(cows, frogs)
	table.clear(asked)
	fire(find(playerGui.FV_Windows, "Close"), "Activated")
	check("trade" .. to .. ": closing leaves", asked[1] == "LeaveTrade" and Window.current == nil, asked[1])
end

-- The card of another player
do
	local Card = load("src/client/UI/PlayerCard")
	local free = true
	local put = 0 -- times what else was up got put away
	Card.start(player, function()
		return free
	end, function()
		put += 1
	end)
	local traits: any = { Speed = 128, Strength = 1140 }
	local friend = another(12, "Marina", "marina_farms", traits)
	local long = another(13, "TheLongestDisplayName", "a_name_as_long_as_20", { Speed = 12345678, Strength = 98765432, Trading = true })
	local new = another(14, "Dusty", "dusty77", {})
	for name, screen in { player_card = PC, player_card_phone = PHONE, player_card_small_phone = SMALL, player_card_upright_phone = UPRIGHT, player_card_tiny_phone = TINY } do
		on(screen)
		local root = function()
			return playerGui.FV_PlayerCard.Root
		end
		Card.show(long)
		look(name .. "_long", screen, { "FV_PlayerCard" })
		check(name .. ": somebody who trades can't be asked", find(root(), "Trade").Text == "Trading" and not find(root(), "Trade").Active)
		put = 0
		Card.show(friend)
		check(name .. ": from one player to another", Card.shown() == friend and put == 1 and #root():GetChildren() == 3, #root():GetChildren()) -- the scale, the card and the outline
		look(name, screen, { "FV_PlayerCard" })
		check(name .. ": name, Speed and Strength", find(root(), "Title", "Marina") ~= nil and find(root(), "Account").Text == "@marina_farms" and find(find(root(), "Speed"), "Value").Text == "128" and find(find(root(), "Strength"), "Value").Text == "1,140")
		table.clear(asked)
		fire(find(root(), "Trade"), "Activated")
		check(name .. ": asks for a trade", asked[1] == "AskTrade" and lastArgs.userId == 12)
		check(name .. ": and says so", find(root(), "Trade").Text == "Asked..." and not find(root(), "Trade").Active, find(root(), "Trade").Text)
		fire(find(root(), "Trade"), "Activated")
		check(name .. ": once", #asked == 1, #asked)
		send("PlayerRemoving", friend) -- also forgets that they were asked
		check(name .. ": closes when they leave", Card.shown() == nil)
		Card.show(new)
		check(name .. ": no levels yet", find(find(root(), "Speed"), "Value").Text == "...")
		fire(find(root(), "Close"), "Activated")
		check(name .. ": closes", Card.shown() == nil and find(root(), "PlayerCard") == nil)
	end
	on(PC)
	free = false
	Card.show(friend)
	check("player card: not while something else has the screen", Card.shown() == nil)
	free = true
	lastInput = Enum.UserInputType.Gamepad1
	Card.show(friend)
	check("player card, gamepad: the button is chosen", services.GuiService.SelectedObject == find(playerGui.FV_PlayerCard, "Trade"))
	fire(find(playerGui.FV_PlayerCard, "Trade"), "Activated")
	check("player card, gamepad: free to walk after asking", services.GuiService.SelectedObject == nil and Card.shown() == friend)
	bound.FV_PlayerCard("FV_PlayerCard", Enum.UserInputState.Begin)
	check("player card, gamepad: B closes it", Card.shown() == nil and bound.FV_PlayerCard == nil)
	lastInput = Enum.UserInputType.MouseMovement
	check("player card: no errors", #problems == 0, problems[1])
end

State.current.isAdmin = true
on(PC)
local visited: any, brought: any = nil, nil
load("src/client/UI/AdminPanel").init(function(other)
	visited = other
end, function(other)
	brought = other
end)
local admin = playerGui.FV_Admin
answers.AdminListSaves = { ok = true, current = 1, saves = {} }
-- Items and spawn come further down: their long lists are only made then, and make everything after slower.
local PAGES = { "levels", "players", "quick", "farm", "training", "map", "saves", "talk" }
local function adminEnd(): number -- where the page and the frame under it end
	local view = find(admin, "Pages")
	return find(admin, "Menu").Position.Y.Offset + 39 + 32 + 4 + view.Size.Y.Offset + C.PANEL_EDGE
end
fire(find(admin, "Toggle"), "Activated")
check("admin: opens on the list of pages", find(admin, "Page_home").Visible and not find(admin, "Header").Visible)
look("admin", PC, { "FV_Admin" })
for _, id in PAGES do
	fire(find(admin, "Open_" .. id), "Activated")
	local up = {}
	for _, frame in find(admin, "Pages"):GetChildren() do
		if frame.Name ~= "UIListLayout" and frame:IsA("Frame") and frame.Visible then
			table.insert(up, frame.Name)
		end
	end
	check("admin: opens " .. id, #up == 1 and up[1] == "Page_" .. id and find(admin, "Header").Visible and find(admin, "Heading").Text == find(admin, "Open_" .. id).Text, table.concat(up, " "))
	look("admin_" .. id .. "_pc", PC, { "FV_Admin" })
	fire(find(admin, "Back"), "Activated")
	check("admin: and back to the list", find(admin, "Page_home").Visible and not find(admin, "Header").Visible and not find(admin, "Page_" .. id).Visible)
end
for i, everywhere in { false, true } do
	-- Nothing restarts until the second yes.
	table.clear(asked)
	fire(find(find(admin, "Restarts"), "Row" .. i), "Activated")
	local question = playerGui.FV_Windows
	check("admin restart: asks first", #asked == 0 and find(question, "Yes") ~= nil)
	look(if everywhere then "admin_restart_all" else "admin_restart", PC, { "FV_Windows" })
	fire(find(question, "No"), "Activated")
	check("admin restart: cancel does nothing", #asked == 0)
	fire(find(find(admin, "Restarts"), "Row" .. i), "Activated")
	answers.AdminRestart = { ok = true, seconds = 30 }
	fire(find(playerGui.FV_Windows, "Yes"), "Activated")
	check("admin restart: then asks the server once", #asked == 1 and asked[1] == "AdminRestart", table.concat(asked, " "))
end
for name, screen in { phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT } do
	on(screen)
	fire(admin.Root, ".AbsoluteSize")
	for _, page in { "home", "quick", "map", "levels" } do
		if page == "home" then
			fire(find(admin, "Back"), "Activated")
		else
			fire(find(admin, "Open_" .. page), "Activated")
		end
		look("admin_" .. page .. "_" .. name, screen, { "FV_Admin" })
		local height = (screen[2] - screen[3]) / C.currentScale
		check(string.format("admin_%s: %s ends on the screen", name, page), adminEnd() <= height, string.format("%d of %d", adminEnd(), height))
	end
	fire(find(admin, "Back"), "Activated")
	check(string.format("admin_%s: the list scrolls if it has to", name), find(admin, "Pages").ScrollingEnabled == (screen ~= UPRIGHT), find(admin, "Pages").Size.Y.Offset)
end
on(PC)
fire(admin.Root, ".AbsoluteSize")
do
	-- The saves: the one you play, one with a farm in it and three empty ones
	local page = find(admin, "Page_saves")
	local function press(row: string, name: string)
		fire(find(find(page, row), name), "Activated")
	end
	local function answer(name: string)
		fire(find(playerGui.FV_Windows, name), "Activated")
	end
	answers.AdminListSaves = { ok = true, current = 1, saves = { { used = true, coins = 1284500, animals = 143, rebirths = 12, land = 5 }, { used = true, coins = 50, animals = 1, rebirths = 0, land = 1 }, { used = false }, { used = false }, { used = false } } }
	answers.AdminUseSave = { ok = true }
	for name, screen in { pc = PC, phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT } do
		on(screen)
		fire(admin.Root, ".AbsoluteSize")
		fire(find(admin, "Open_saves"), "Activated")
		look("admin_saves_" .. name, screen, { "FV_Admin" })
	end
	on(PC)
	fire(admin.Root, ".AbsoluteSize")
	check("admin saves: only a save that isn't the first and isn't empty can be started over", find(find(page, "Save1"), "Over") == nil and find(find(page, "Save2"), "Over") ~= nil and find(find(page, "Save3"), "Over") == nil)
	table.clear(asked)
	press("Save1", "Play")
	check("admin saves: the one you play does nothing", #asked == 0)
	press("Save2", "Play")
	look("admin_saves_play", PC, { "FV_Windows" })
	answer("No")
	check("admin saves: asks first", #asked == 0)
	press("Save2", "Play")
	answer("Yes")
	check("admin saves: then opens it", #asked == 1 and asked[1] == "AdminUseSave" and lastArgs.slot == 2 and not lastArgs.fresh, table.concat(asked, " "))
	press("Save3", "Play")
	look("admin_saves_new", PC, { "FV_Windows" })
	answer("Yes")
	check("admin saves: an empty one too", lastArgs.slot == 3 and not lastArgs.fresh)
	press("Save2", "Over")
	look("admin_saves_over", PC, { "FV_Windows" })
	table.clear(asked)
	answer("No")
	check("admin saves: starting over asks first", #asked == 0)
	press("Save2", "Over")
	answer("Yes")
	check("admin saves: and then does it", #asked == 1 and lastArgs.slot == 2 and lastArgs.fresh == true)
	answers.AdminListSaves = { ok = false, error = "Your saves couldn't be read. Try again in a moment." }
	fire(find(admin, "Open_saves"), "Activated")
	look("admin_saves_error", PC, { "FV_Admin" })
	check("admin saves: says when they can't be read", find(page, "Save1") == nil)
end
do
	-- Anybody's levels
	local page, editor = find(admin, "Page_levels"), find(admin, "Page_levelEdit")
	local function press(name: string, root: any?)
		fire(find(root or editor, name), "Activated")
	end
	local function answer(name: string)
		fire(find(playerGui.FV_Windows, name), "Activated")
	end
	local zoe = { UserId = 21, DisplayName = "Zoe", Name = "zoe_1" }
	others = { player, zoe }
	press("Open_levels", admin)
	look("admin_levels", PC, { "FV_Admin" })
	check("admin levels: you first, then who is here", find(page, "Level_" .. player.Name).LayoutOrder == 1 and find(page, "Level_zoe_1").LayoutOrder == 2)
	answers.AdminFindLevels = { ok = true, userId = player.UserId, name = player.Name, displayName = player.DisplayName, speed = 40, strength = 12, rebirths = 1, limit = 100, where = "here" }
	answers.AdminSetLevels = { ok = true, speed = 90, strength = 13, where = "here" }
	table.clear(asked)
	press("Level_" .. player.Name, page)
	check("admin levels: looks them up", asked[1] == "AdminFindLevels" and lastArgs.userId == player.UserId and editor.Visible and not page.Visible)
	check("admin levels: shows theirs", find(find(editor, "Level_speed"), "Box").Text == "40" and find(find(editor, "Level_strength"), "Box").Text == "12" and string.find(find(editor, "Info").Text, "1 rebirth, levels go up to 100", 1, true) ~= nil, find(editor, "Info").Text)
	find(find(editor, "Level_speed"), "Box").Text = "90"
	press("More", find(editor, "Level_strength"))
	table.clear(asked)
	press("Set")
	check("admin levels: yours right away", #asked == 1 and asked[1] == "AdminSetLevels" and lastArgs.userId == player.UserId and lastArgs.speed == 90 and lastArgs.strength == 13, table.concat(asked, " "))
	check("admin levels: and shows what they are now", string.find(find(editor, "Title_speed").Text, "now 90", 1, true) ~= nil, find(editor, "Title_speed").Text)
	for typed, level in { ["500"] = 100, ["0"] = 1, ["x"] = 90, [""] = 90, ["7.9"] = 7 } do
		find(find(editor, "Level_speed"), "Box").Text = "90"
		fire(find(find(editor, "Level_speed"), "Box"), "FocusLost")
		find(find(editor, "Level_speed"), "Box").Text = typed
		press("Set")
		check(string.format("admin levels: %q", typed), lastArgs.speed == level, lastArgs.speed)
	end
	fire(find(admin, "Back"), "Activated")
	check("admin levels: back to the players", page.Visible and not editor.Visible)
	table.clear(asked)
	press("Find", page)
	check("admin levels: nothing typed, nothing asked", #asked == 0)
	answers.AdminFindLevels = { ok = false, error = "x" }
	find(page, "NameBox").Text = "PrincessRrain123"
	press("Find", page)
	check("admin levels: nobody found, stays there", lastArgs.name == "PrincessRrain123" and page.Visible)
	answers.AdminFindLevels = { ok = true, userId = 99, name = "PrincessRrain123", displayName = "PrincessRrain123", speed = 575, strength = 575, rebirths = 6, limit = 575, where = "elsewhere" }
	press("Find", page)
	for name, screen in { pc = PC, phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT } do
		on(screen)
		fire(admin.Root, ".AbsoluteSize")
		look("admin_level_edit_" .. name, screen, { "FV_Admin" })
		check("admin_level_edit_" .. name .. ": ends on the screen", adminEnd() <= (screen[2] - screen[3]) / C.currentScale, adminEnd())
	end
	on(PC)
	fire(admin.Root, ".AbsoluteSize")
	find(find(editor, "Level_speed"), "Box").Text = "500"
	find(find(editor, "Level_strength"), "Box").Text = "500"
	table.clear(asked)
	answers.AdminSetLevels = { ok = true, speed = 500, strength = 500, where = "elsewhere" }
	press("Set")
	look("admin_level_sure", PC, { "FV_Windows" })
	check("admin levels: somebody else's only after a question", #asked == 0)
	answer("No")
	check("admin levels: cancel changes nothing", #asked == 0)
	press("Set")
	answer("Yes")
	check("admin levels: then once", #asked == 1 and lastArgs.userId == 99 and lastArgs.speed == 500 and lastArgs.strength == 500, table.concat(asked, " "))

	-- With a gamepad
	local gui = services.GuiService
	lastInput = Enum.UserInputType.Gamepad1
	gui.SelectedObject = find(editor, "Set")
	send("gui/.SelectedObject")
	press("Set")
	check("admin, gamepad: the question starts on Cancel", gui.SelectedObject == find(playerGui.FV_Windows, "No"))
	bound.FV_AreYouSure(nil, Enum.UserInputState.Begin)
	check("admin, gamepad: B closes it, and back to the button", gui.SelectedObject == find(editor, "Set") and bound.FV_AreYouSure == nil)
	send("gui/.SelectedObject")
	bound.FV_AdminMenu(nil, Enum.UserInputState.Begin)
	check("admin, gamepad: B goes a page back", page.Visible and gui.SelectedObject == find(admin, "Back"))
	bound.FV_AdminMenu(nil, Enum.UserInputState.Begin)
	check("admin, gamepad: and to the list, on the page it was", find(admin, "Page_home").Visible and gui.SelectedObject == find(admin, "Open_levels"))
	press("Open_talk", admin)
	check("admin, gamepad: a page starts on its back button", gui.SelectedObject == find(admin, "Back"))
	bound.FV_AdminMenu(nil, Enum.UserInputState.Begin)
	bound.FV_AdminMenu(nil, Enum.UserInputState.Begin)
	fire(find(admin, "Menu"), ".Visible")
	check("admin, gamepad: then B closes the menu and lets go", not find(admin, "Menu").Visible and gui.SelectedObject == nil and bound.FV_AdminMenu == nil)
	fire(find(admin, "Toggle"), "Activated")
	check("admin, gamepad: opening it chooses its first button", find(admin, "Menu").Visible and gui.SelectedObject ~= nil and gui.SelectedObject:IsDescendantOf(find(admin, "Menu")))
	gui.SelectedObject = nil
	send("gui/.SelectedObject")
	lastInput = Enum.UserInputType.MouseMovement
	others = { player }
	send("PlayerRemoving", zoe)
	check("admin levels: gone when they leave", find(page, "Level_zoe_1") == nil and find(page, "Level_" .. player.Name) ~= nil)
end
do
	-- Coins to any amount, and any thing in the game
	local page, list = find(admin, "Page_items"), find(admin, "Page_itemList")
	local function press(name: string, root: any?)
		fire(find(root or page, name), "Activated")
	end
	answers.AdminSetCoins = { ok = true, coins = 5 }
	answers.AdminGiveItem = { ok = true, name = "x", count = 1 }
	press("Open_items", admin)
	check("admin items: the page is up", page.Visible and not list.Visible)
	look("admin_items", PC, { "FV_Admin" })
	local box = find(page, "CoinBox")
	table.clear(asked)
	press("Set coins")
	check("admin items: nothing typed, nothing asked", #asked == 0)
	for typed, coins in { ["5000"] = 5000, ["2.5m"] = 2500000, [" 1,234,567 "] = 1234567, ["0"] = 0, ["9000t"] = 1e15 } do
		box.Text = typed
		press("Set coins")
		check(string.format("admin items: coins %q", typed), lastArgs.coins == coins and lastArgs.add == false, lastArgs.coins)
	end
	box.Text = "750"
	press("Add coins")
	check("admin items: adding", asked[#asked] == "AdminSetCoins" and lastArgs.coins == 750 and lastArgs.add == true)
	press("Item")
	check("admin items: the list takes its place", list.Visible and not page.Visible)
	look("admin_items_list", PC, { "FV_Admin" })
	local Catalog, Goods = load("src/shared/Config/Catalog"), load("src/shared/Config/Goods")
	local missing = {}
	local function has(id: string)
		if not find(list, "Pick_" .. id) then
			table.insert(missing, id)
		end
	end
	for _, item in Catalog.ITEMS do
		has("item/" .. item.id)
	end
	for _, crate in Catalog.CRATES do
		has("crate/" .. crate.id)
	end
	for _, good in Goods.LIST do
		has("good/" .. good.id)
	end
	for line, last in { bucket = 10, well = 5, lasso = 11, boots = 11 } do
		has("gear/" .. line .. ":1")
		has("gear/" .. line .. ":" .. last)
	end
	check("admin items: everything is in the list", #missing == 0, table.concat(missing, " "))
	local search = find(list, "Search")
	search.Text = "golden l"
	fire(search, ".Text")
	check("admin items: the search", find(list, "Pick_gear/lasso:6").Visible and not find(list, "Pick_item/fence_t1").Visible)
	search.Text = ""
	fire(search, ".Text")
	local function given(): any
		table.clear(asked)
		press("Give")
		check("admin items: asks the server once", #asked == 1 and asked[1] == "AdminGiveItem", table.concat(asked, " "))
		return lastArgs
	end
	press("Pick_item/fence_t6", list)
	check("admin items: back on the page, without sizes", page.Visible and not list.Visible and not find(page, "Sizes").Visible and find(page, "Count").Visible)
	find(page, "CountBox").Text = "2,500" -- and straight to the button
	local sent = given()
	check("admin items: 2,500 fences", sent.kind == "item" and sent.id == "fence_t6" and sent.count == 2500, sent.count)
	press("10")
	press("More", find(page, "Count"))
	check("admin items: 11 of them", given().count == 11)
	press("Item")
	press("Pick_good/cow_milk", list)
	press("Huge")
	press("Gold")
	sent = given()
	check("admin items: a huge gold milk", sent.kind == "good" and sent.id == "cow_milk:Huge:Gold", sent.id)
	for name, screen in { pc = PC, phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT, tiny_phone = TINY } do
		on(screen)
		fire(admin.Root, ".AbsoluteSize")
		press("Open_items", admin)
		look("admin_items_good_" .. name, screen, { "FV_Admin" })
		local menu = find(admin, "Menu")
		check("admin items: fits across, " .. name, menu.Size.X.Offset + 20 <= screen[1] / C.currentScale, screen[1] / C.currentScale)
	end
	on(PC)
	fire(admin.Root, ".AbsoluteSize")
	press("Item")
	press("Pick_crate/crate_grand", list)
	sent = given()
	check("admin items: a crate, ordinary again", sent.kind == "crate" and sent.id == "crate_grand", sent.id)
	press("Item")
	press("Pick_gear/boots:11", list)
	look("admin_items_gear", PC, { "FV_Admin" })
	sent = given()
	check("admin items: boots, one of them", sent.kind == "gear" and sent.id == "boots:11" and sent.count == 1 and not find(page, "Count").Visible)
end
do
	-- Any animal, in any look, at exactly the size that was typed
	local page, list = find(admin, "Page_spawn"), find(admin, "Page_animalList")
	local function press(name: string, root: any?)
		fire(find(root or page, name), "Activated")
	end
	local function spawned(): any
		table.clear(asked)
		press("Spawn")
		check("admin spawn: asks the server once", #asked == 1 and asked[1] == "AdminSpawnExact", table.concat(asked, " "))
		return lastArgs
	end
	answers.AdminSpawnExact = { ok = true, label = "x", size = 1, count = 1, distance = 30 }
	press("Open_spawn", admin)
	check("admin spawn: the page is up", page.Visible and not list.Visible and find(page, "LookName").Text == "Brown Frog", find(page, "LookName").Text)
	look("admin_spawn", PC, { "FV_Admin" })
	press("Animal")
	check("admin spawn: the list takes its place", list.Visible and not page.Visible)
	look("admin_list", PC, { "FV_Admin" })
	local Zones = load("src/shared/Animals").ZONES
	local missing = {}
	for _, zone in Zones do
		for _, species in zone do
			-- Only what is imported: here that is what ANIMALS has.
			local has = false
			for _, name in ANIMALS do
				has = has or string.match(name, "^[^_]+") == species
			end
			if (find(list, "Pick_" .. species) ~= nil) ~= has then
				table.insert(missing, species)
			end
		end
	end
	check("admin spawn: every imported animal is in the list, and no other", #missing == 0, table.concat(missing, " "))
	local search = find(list, "Search")
	search.Text = " HIGHL"
	fire(search, ".Text")
	check("admin spawn: the search looks at the looks too", find(list, "Pick_Cow").Visible and not find(list, "Pick_Frog").Visible and not find(list, "None").Visible)
	search.Text = "zzz"
	fire(search, ".Text")
	check("admin spawn: and says when there is nothing", find(list, "None").Visible and not find(list, "Pick_Cow").Visible)
	search.Text = ""
	fire(search, ".Text")
	press("Pick_Cow", list)
	check("admin spawn: back on the page with that animal", page.Visible and not list.Visible and find(page, "LookName").Text == "Highland Cow", find(page, "LookName").Text)
	press("More", find(page, "Look"))
	check("admin spawn: the next look", find(page, "LookName").Text == "Holstein Cow")
	local box = find(page, "SizeBox")
	for typed, size in { ["3.37"] = 3.37, ["7,25x"] = 7.25, [" 2 "] = 2, ["0"] = 1, ["900"] = 25, ["1.239"] = 1.24 } do
		box.Text = typed
		fire(box, "FocusLost")
		local sent = spawned()
		check(string.format("admin spawn: size %q", typed), sent.size == size and sent.variant == "Cow_Holstein" and sent.finish == nil and sent.count == 1, sent.size)
	end
	for _, typed in { "", "big", "1.2.3", ".", "-4", "nan", "inf", "0x10" } do
		press("2x")
		box.Text = typed
		fire(box, "FocusLost")
		local sent = spawned().size
		check(string.format("admin spawn: %q keeps the size there was", typed), sent == (if typed == "0x10" then 10 else 2) and box.Text ~= "", sent)
	end
	press("6x")
	press("More", find(page, "Size"))
	press("Diamond")
	press("5")
	local sent = spawned()
	check("admin spawn: all choices together", sent.size == 6.5 and sent.finish == "Diamond" and sent.count == 5 and find(page, "LookName").Text == "Diamond Cow", find(page, "LookName").Text)
	check("admin spawn: a diamond cow has one look", not find(find(page, "Look"), "More").Active)
	press("Ordinary")
	check("admin spawn: an ordinary one has more", find(find(page, "Look"), "More").Active and spawned().finish == nil)

	-- To another player
	local function other(id: number, name: string, account: string)
		return { UserId = id, DisplayName = name, Name = account }
	end
	others = { player }
	press("Open_players", admin)
	check("admin players: alone", find(admin, "Nobody").Visible)
	look("admin_players_alone", PC, { "FV_Admin" })
	local zoe, dusty = other(21, "Zoe", "zoe_1"), other(22, "Dusty", "dusty_farms_with_a_very_long_name")
	others = { player, zoe, dusty }
	send("PlayerAdded")
	check("admin players: both are there, by name", not find(admin, "Nobody").Visible and find(admin, "Visit_" .. dusty.Name).LayoutOrder < find(admin, "Visit_zoe_1").LayoutOrder and find(admin, "Visit_" .. player.DisplayName) == nil)
	press("Visit_zoe_1", admin)
	check("admin players: goes to the one that was pressed", visited == zoe and brought == nil)
	look("admin_players", PC, { "FV_Admin" })
	visited = nil
	press("Bring", admin)
	look("admin_players_bring", PC, { "FV_Admin" })
	press("Visit_zoe_1", admin)
	check("admin players: or brings them", visited == nil and brought == zoe and find(admin, "Visit_zoe_1").Active)
	press("Go", admin)
	press("Visit_" .. dusty.Name, admin)
	check("admin players: and back", visited == dusty and brought == zoe)
	send("PlayerRemoving", zoe)
	check("admin players: gone when they leave", find(admin, "Visit_zoe_1") == nil and find(admin, "Visit_" .. dusty.Name) ~= nil)
	for name, screen in { phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT } do
		on(screen)
		fire(admin.Root, ".AbsoluteSize")
		for tab, title in { spawn = "admin_spawn_", players = "admin_players_" } do
			press("Open_" .. tab, admin)
			look(title .. name, screen, { "FV_Admin" })
			check(title .. name .. ": ends on the screen", adminEnd() <= (screen[2] - screen[3]) / C.currentScale, adminEnd())
		end
	end
	others = { player }
	send("PlayerRemoving", dusty)
	press("Open_quick", admin)
end
do
	-- Talking to everybody
	local page = find(admin, "Page_talk")
	local box = find(page, "Box")
	local function press(name: string, root: any)
		fire(find(root, name), "Activated")
	end
	local function write(text: string)
		box.Text = text
		fire(box, ".Text")
		fire(box, ".Text") -- cutting it off changes it again
	end
	table.clear(asked)
	on(PC)
	fire(admin.Root, ".AbsoluteSize")
	press("Open_talk", admin)
	look("admin_talk_empty", PC, { "FV_Admin" })
	check("admin talk: nothing to send yet", page.Visible and not find(page, "This server").Active and not find(page, "All servers").Active)
	write(string.rep("é", 230))
	check("admin talk: stops at 200 characters", utf8.len(box.Text) == 200 and find(page, "Count").Text == "200 / 200", find(page, "Count").Text)
	local text = "The game updates in 5 minutes! Finish your chase, your farm is saved and you come right back."
	for name, screen in { phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT, pc = PC } do
		on(screen)
		fire(admin.Root, ".AbsoluteSize")
		press("Open_talk", admin)
		write(text)
		look("admin_talk_" .. name, screen, { "FV_Admin" })
		check("admin talk: fits across, " .. name, find(admin, "Menu").Size.X.Offset + 20 <= screen[1] / C.currentScale, screen[1] / C.currentScale)
	end
	answers.AdminAnnounce = { ok = false, error = "x" }
	press("This server", page)
	check("admin talk: this server, right away", #asked == 1 and asked[1] == "AdminAnnounce" and lastArgs.text == text and lastArgs.everywhere == false)
	check("admin talk: the text stays if it wasn't sent", box.Text == text and find(page, "This server").Active)
	answers.AdminAnnounce = { ok = true }
	table.clear(asked)
	press("All servers", page)
	check("admin talk: all servers asks first", #asked == 0)
	look("admin_talk_all", PC, { "FV_Windows" })
	press("No", playerGui.FV_Windows)
	check("admin talk: cancel sends nothing and keeps the text", #asked == 0 and box.Text == text)
	press("All servers", page)
	press("Yes", playerGui.FV_Windows)
	check("admin talk: then sends it once", #asked == 1 and lastArgs.text == text and lastArgs.everywhere == true, table.concat(asked, " "))
	check("admin talk: and empties the box", box.Text == "" and find(page, "Count").Text == "0 / 200", find(page, "Count").Text)
	press("Open_quick", admin)

	-- What everybody sees
	stubs["src/client/UI/Notifications"] = nil
	stubs["src/shared/LoadingScreen"] = { isShown = function()
		return false
	end }
	load("src/client/UI/Announcement").start(function()
		return false
	end)
	for name, screen in { announcement_phone = PHONE, announcement_small_phone = SMALL, announcement_upright_phone = UPRIGHT, announcement = PC } do
		on(screen)
		local toasts = playerGui:FindFirstChild("FV_Toasts")
		if toasts then
			find(toasts, "Announcement"):Destroy()
		end
		loaded["src/client/UI/Announcement"], loaded["src/client/UI/Notifications"] = nil, nil
		if toasts then
			toasts:Destroy()
		end
		handlers.Announcement = nil
		load("src/client/UI/Announcement").start(function()
			return false
		end)
		send("Announcement", { from = "PrincessRrain123", text = text })
		look(name, screen, { "FV_Toasts" })
		check(name .. ": on the screen", find(playerGui.FV_Toasts, "Text", text) ~= nil)
	end
	playerGui.FV_Toasts:Destroy()
	stubs["src/client/UI/Notifications"] = none
end

-- A new item: its picture with "+1" and its name
do
	stubs["src/client/UI/Notifications"] = nil
	stubs["src/shared/LoadingScreen"] = { isShown = function()
		return false
	end }
	loaded["src/client/UI/Notifications"] = nil
	local later: { () -> () } = {}
	local delay = env.task.delay
	env.task.delay = function(_, f)
		table.insert(later, f)
	end
	local Notifications = load("src/client/UI/Notifications")
	local function get(name: string, count: number)
		Notifications.item(name, count, function()
			return picture.of(name)
		end)
	end
	for name, screen in { item_phone = PHONE, item_small_phone = SMALL, item_upright_phone = UPRIGHT, item = PC } do
		on(screen)
		get("Cow Milk", 1)
		get("Diamond Gigantic Cow Milk", 1)
		look(name, screen, { "FV_Toasts" })
		local toasts = playerGui.FV_Toasts
		local body = find(toasts, "Text", "+1 Cow Milk").Parent
		check(name .. ": shows the item", body:FindFirstChild("View_Cow Milk") ~= nil and not body:FindFirstChild("Badge"))
		get("Cow Milk", 1)
		check(name .. ": more of the same adds up", find(toasts, "Text", "+2 Cow Milk") ~= nil and find(toasts, "Text", "+1 Cow Milk") == nil)
		table.remove(later, 1)()
		check(name .. ": and stays up longer", not body.Parent:GetAttribute("Dismissing"))
		while #later > 0 do
			table.remove(later, 1)()
		end
		check(name .. ": then all are gone", find(toasts, "Toast") == nil)
		get("Cow Milk", 1)
		check(name .. ": and it starts at one again", find(toasts, "Text", "+1 Cow Milk") ~= nil)
		while #later > 0 do
			table.remove(later, 1)()
		end
	end
	env.task.delay = delay
	playerGui.FV_Toasts:Destroy()
	stubs["src/client/UI/Notifications"] = none
end
on(PC)
fire(admin.Root, ".AbsoluteSize")
State.current.isAdmin = false
send("State")
look("admin_perks_off", PC, { "FV_Admin" })

---------------------------------------------------------------------------
-- What's new, and the HUD's button for it
---------------------------------------------------------------------------
do
	local Changelog = load("src/shared/Config/Changelog")
	local Menu = load("src/client/UI/ChangelogMenu")
	for name, screen in { changelog = PC, changelog_phone = PHONE, changelog_small_phone = SMALL, changelog_upright_phone = UPRIGHT } do
		on(screen)
		State.current.changelogSeen = 0
		table.clear(asked)
		Menu.open()
		look(name, screen, { "FV_Windows" })
		local root = playerGui.FV_Windows
		local count = 0
		for _, update in Changelog.LIST do
			count += if find(root, "Update" .. update.version) then 1 else 0
		end
		check(name .. ": every update, at most ten", count == math.min(#Changelog.LIST, 10), count)
		check(name .. ": only the newest says NEW", find(root, "Update" .. Changelog.LATEST):FindFirstChild("New", true) ~= nil and find(root, "Update" .. Changelog.LIST[2].version):FindFirstChild("New", true) == nil)
		check(name .. ": the server hears that it was seen", table.find(asked, "ChangelogSeen") ~= nil and State.current.changelogSeen == Changelog.LATEST)
		fire(find(root, "Close"), "Activated")
		check(name .. ": the red X closes it", Window.current == nil)
	end
	table.clear(asked)
	Menu.toggle()
	check("changelog: seen before, so nothing to tell the server", #asked == 0 and Window.isOpen())
	Menu.toggle()
	check("changelog: and N closes it again", not Window.isOpen())

	local keep = stubs["src/client/UI/Hud"]
	stubs["src/client/UI/Hud"] = nil
	local level = { level = 12, xp = 340, needed = 900, limit = 50 }
	State.current.levels = { speed = level, strength = level }
	State.current.rebirth = { count = 2, ready = false }
	State.current.isStudio = false
	for name, screen in { hud = PC, hud_phone = PHONE, hud_small_phone = SMALL, hud_upright_phone = UPRIGHT, hud_console = { 1920, 1080, 58, false } } do
		on(screen)
		measured.FV_HudTop = { Vector2.new(screen[1] - 170, 58), Vector2.new(170, 0) }
		local old = playerGui:FindFirstChild("FV_Hud")
		if old then
			old:Destroy()
			playerGui.FV_HudTop:Destroy()
		end
		local opened = 0
		loaded["src/client/UI/Hud"], loaded["src/client/NewItems"], loaded["src/client/NewFinds"] = nil, nil, nil
		handlers["input/LastInputTypeChanged"] = nil -- the one before is gone
		handlers.Heartbeat = nil
		local Hud, NewItems, NewFinds = load("src/client/UI/Hud"), load("src/client/NewItems"), load("src/client/NewFinds")
		Hud.init({ onNews = function()
			opened += 1
		end, onEmotes = function()
			opened += 10
		end, onSettings = function()
			opened += 100
		end })
		local new = find(find(playerGui.FV_Hud, "Inventory"), "NewCount")
		check(name .. ": nothing new, no number", not new.Visible)
		State.current.newItems = { ["animal/b"] = true, ["good/cow_milk"] = true, ["item/fence_t2"] = true }
		NewItems.Changed:Fire()
		local found = find(find(playerGui.FV_Hud, "Index"), "NewCount")
		check(name .. ": nothing found, no number", not found.Visible)
		State.current.newIndex = { ["Normal/Frog_Tree"] = true, ["Gold/Llama_White"] = true }
		NewFinds.Changed:Fire()
		check(name .. ": two new finds in the index", found.Visible and found.Text.Text == "2", found.Text.Text)
		local bag = find(playerGui.FV_Hud, "Inventory")
		local plain = bag.BackgroundColor3
		Hud.setBuildActive(true)
		check(name .. ": building leaves the Inventory button its color", bag.BackgroundColor3 == plain and not find(playerGui.FV_Hud, "ActiveHalo").Visible)
		Hud.setBuildActive(false)
		look(name, screen, { "FV_Hud", "FV_HudTop" })
		check(name .. ": three new things in the inventory", new.Visible and new.Text.Text == "3", new.Text.Text)
		State.current.newItems, State.current.newIndex = {}, {}
		NewItems.Changed:Fire()
		NewFinds.Changed:Fire()
		check(name .. ": and no finds", not found.Visible)
		check(name .. ": and none once they were seen", not new.Visible)
		fire(find(playerGui.FV_HudTop, "News"), "Activated")
		check(name .. ": News opens it", opened == 1)
		fire(find(playerGui.FV_Hud, "Emotes"), "Activated")
		check(name .. ": and Emotes the emotes", opened == 11)
		fire(find(playerGui.FV_HudTop, "Settings"), "Activated")
		check(name .. ": and Settings the settings", opened == 111)
		local stack = find(playerGui.FV_Hud, "Buttons")
		check(name .. ": the buttons on the left are a list, so always one column", stack:FindFirstChildOfClass("UIGridLayout") == nil and stack:FindFirstChildOfClass("UIListLayout") ~= nil)
		local button = find(playerGui.FV_Hud, "Emotes")
		check(name .. ": the button shows its key", (button:FindFirstChild("KeyHint") ~= nil) == not screen[4] and not find(button, "PadHint").Visible)
		lastInput = Enum.UserInputType.Gamepad1
		send("input/LastInputTypeChanged", lastInput)
		check(name .. ": or the gamepad's button", find(button, "PadHint").Visible and not (button:FindFirstChild("KeyHint") and button.KeyHint.Visible))
		Hud.setRebirthAlert(true)
		look(name .. "_gamepad", screen, { "FV_Hud", "FV_HudTop" })
		Hud.setRebirthAlert(false)
		do
			local strip, column, gui = find(playerGui.FV_HudTop, "Strip"), find(playerGui.FV_Hud, "RightButtons"), services.GuiService
			local around = { free = true, busy = false, window = nil :: any, closed = 0 }
			handlers["gui/.SelectedObject"], handlers["input/InputBegan"] = nil, nil
			Hud.start({ isFree = function()
				return around.free
			end, isBusy = function()
				return around.busy
			end, window = function()
				return around.window
			end, closeWindow = function()
				around.closed += 1
				around.window = nil
			end })
			local function choose(object: any)
				gui.SelectedObject = object
				send("gui/.SelectedObject")
			end
			local function right()
				send("input/InputBegan", { KeyCode = Enum.KeyCode.DPadRight }, false)
				send("gui/.SelectedObject")
			end
			choose(nil)
			around.free = false
			right()
			check(name .. ": D-pad right does nothing while something else needs it", gui.SelectedObject == nil and bound.FV_HudBack == nil)
			around.free = true
			right()
			check(name .. ": else it goes to the buttons on the right", gui.SelectedObject == find(column, "Rebirth") and bound.FV_HudBack ~= nil)
			bound.FV_HudBack(nil, Enum.UserInputState.Begin)
			send("gui/.SelectedObject")
			check(name .. ": B goes back to walking", gui.SelectedObject == nil and bound.FV_HudBack == nil and around.closed == 0)
			right()
			around.window = Instance.new("Frame")
			choose(Instance.new("TextButton"))
			check(name .. ": B also works in the window it opened", bound.FV_HudBack ~= nil)
			bound.FV_HudBack(nil, Enum.UserInputState.Begin)
			send("gui/.SelectedObject")
			check(name .. ": and closes that", around.closed == 1 and gui.SelectedObject == nil and bound.FV_HudBack == nil)
			right()
			around.busy = true
			send("Heartbeat", 1)
			check(name .. ": a minigame has the top to itself", not strip.Visible and not find(column, "EmotesSpot").Visible and gui.SelectedObject == nil)
			around.busy = false
			send("Heartbeat", 1)
			send("gui/.SelectedObject")
			check(name .. ": and then they are back", strip.Visible and find(column, "EmotesSpot").Visible)
			check(name .. ": a gamepad gets from there to the top", find(column, if screen[4] then "Shop" else "Rebirth").NextSelectionUp == find(strip, "Settings"))
		end
		lastInput = Enum.UserInputType.MouseMovement
		send("input/LastInputTypeChanged", lastInput)
		-- The morning bonus: a sign in the corner for three minutes, and its words on pointing or a tap.
		loaded["src/client/UI/MorningBonus"], loaded["src/client/UI/AnimalPanel"] = nil, nil
		local free = true
		load("src/client/UI/MorningBonus").start(function()
			return free
		end)
		local sign, words = find(playerGui.FV_MorningBonus, "MorningBonus"), find(playerGui.FV_MorningWords, "MorningWords")
		check(name .. ": its words lie over the rest", playerGui.FV_MorningWords.DisplayOrder > 50)
		check(name .. ": no morning bonus by day", not sign.Visible and not words.Visible)
		local before = serverTime
		serverTime = 2400 * 2 + 8
		send("Heartbeat", 1)
		check(name .. ": the morning bonus counts down", sign.Visible and not words.Visible and find(sign, "Time").Text == "2:52", find(sign, "Time").Text)
		if screen == PC then
			fire(sign, "MouseEnter")
			check(name .. ": pointing at it says what it does", words.Visible)
		else
			lastInput = Enum.UserInputType.Touch
			fire(sign, "MouseEnter")
			fire(sign, "Activated")
			check(name .. ": a tap says what it does", words.Visible)
		end
		look(name .. "_morning", screen, { "FV_Hud", "FV_HudTop", "FV_MorningBonus", "FV_MorningWords" })
		if screen == PC then
			fire(sign, "MouseLeave")
		else
			send("Heartbeat", 7)
			lastInput = Enum.UserInputType.MouseMovement
		end
		check(name .. ": and the words go away again", sign.Visible and not words.Visible)
		free = false
		send("Heartbeat", 1)
		check(name .. ": not while something else needs the corner", not sign.Visible)
		free = true
		send("Heartbeat", 1)
		if screen == PC then
			local Panel = load("src/client/UI/AnimalPanel")
			Panel.show(cow)
			local panel = find(playerGui, "AnimalPanel")
			check("an animal's panel stands above it", panel.Position.Y.Offset <= -72, panel.Position.Y.Offset)
			look(name .. "_morning_panel", screen, { "FV_Hud", "FV_HudTop", "FV_MorningBonus", "FV_AnimalPanel" })
			serverTime = 2400 * 2 + 181
			send("Heartbeat", 1)
			check("and comes down when it is gone", panel.Position.Y.Offset == -16, panel.Position.Y.Offset)
			Panel.hide()
		end
		serverTime = 2400 * 2 + 181
		send("Heartbeat", 1)
		check(name .. ": after three minutes it is gone", not sign.Visible)
		serverTime = before
		playerGui.FV_MorningBonus:Destroy()
		playerGui.FV_MorningWords:Destroy()
		loaded["src/client/UI/AnimalPanel"] = AnimalPanel -- the one that the rest here uses
		Menu.open()
		look(name .. "_changelog", screen, { "FV_Hud", "FV_HudTop", "FV_WindowDim", "FV_Windows" })
		Window.close()
	end
	playerGui.FV_Hud:Destroy()
	playerGui.FV_HudTop:Destroy()
	handlers.Heartbeat = nil
	stubs["src/client/UI/Hud"] = keep
	on(PC)
end

---------------------------------------------------------------------------
-- The settings
---------------------------------------------------------------------------
do
	local Config, Settings, Menu = load("src/shared/Config/Settings"), load("src/client/Settings"), load("src/client/UI/SettingsMenu")
	local Credits = load("src/shared/Config/Credits")
	State.received, State.current.settings = true, Config.fresh()
	Settings.start()
	for name, screen in { settings = PC, settings_phone = PHONE, settings_small_phone = SMALL, settings_upright_phone = UPRIGHT } do
		on(screen)
		Menu.toggle()
		look(name, screen, { "FV_WindowDim", "FV_Windows" })
		local root = playerGui.FV_Windows
		local count = 0
		for _, setting in Config.LIST do
			count += if find(root, setting.id) then 1 else 0
		end
		check(name .. ": all of them", count == #Config.LIST, count)
		local music, calm = find(root, "music"), find(root, "calm")
		fire(find(music, "Less"), "Activated")
		check(name .. ": minus turns the music down", Settings.get("music") == 90 and find(music, "Value").Text == "90%", Settings.get("music"))
		fire(find(music, "More"), "Activated")
		fire(find(music, "More"), "Activated")
		check(name .. ": plus up, no further than full", Settings.get("music") == 100)
		measured.Bar = { Vector2.new(200, 36), Vector2.new(100, 0) }
		local press = { UserInputType = Enum.UserInputType.MouseButton1, Position = Vector3.new(160, 5, 0) }
		fire(find(music, "Bar"), "InputBegan", press)
		check(name .. ": a press on the bar", Settings.get("music") == 30, Settings.get("music"))
		send("input/InputChanged", { UserInputType = Enum.UserInputType.MouseMovement, Position = Vector3.new(20, 5, 0) })
		check(name .. ": dragged off its end: off", Settings.get("music") == 0 and find(music, "Value").Text == "Off" and not find(music, "Fill").Visible)
		send("input/InputEnded", press)
		send("input/InputChanged", { UserInputType = Enum.UserInputType.MouseMovement, Position = Vector3.new(200, 5, 0) })
		check(name .. ": let go, it stays", Settings.get("music") == 0)
		measured.Bar = nil
		check(name .. ": motion starts as normal", find(calm, "Control").Text == "Off")
		fire(find(calm, "Control"), "Activated")
		check(name .. ": a switch", Settings.get("calm") == true and find(calm, "Control").Text == "On")
		look(name .. "_changed", screen, { "FV_WindowDim", "FV_Windows" })
		Settings.set("calm", false)
		Settings.set("music", 100)
		check(name .. ": no credits button without credits", (find(root, "Foot") ~= nil) == (#Credits.LIST > 0))
		fire(find(root, "Close"), "Activated")
		check(name .. ": closes", not Window.isOpen())
	end
	-- The sound credits, with some that show how long they can get.
	local real = table.clone(Credits.LIST)
	table.clear(Credits.LIST)
	for i, use in { "Koala", "Koala", "Koala", "Kangaroo", "Emu", "Wombat" } do
		table.insert(Credits.LIST, {
			use = use,
			title = if i % 3 == 1 then "Grunting in a tree at night, close by" else nil,
			author = if i == 2 then "somebody_with_a_really_long_name" else "Dusty Miller",
			source = "iNaturalist observation 252689328",
			license = "CC BY 4.0",
			changes = "Cut short, with noise removed and the tone and pitch adjusted.",
		})
	end
	for name, screen in { credits = PC, credits_phone = PHONE, credits_small_phone = SMALL, credits_upright_phone = UPRIGHT } do
		on(screen)
		Menu.toggle()
		look(name .. "_button", screen, { "FV_WindowDim", "FV_Windows" })
		local root = playerGui.FV_Windows
		fire(find(root, "Credits"), "Activated")
		look(name, screen, { "FV_WindowDim", "FV_Windows" })
		local count = 0
		for i in Credits.LIST do
			count += if find(root, "Credit" .. i) then 1 else 0
		end
		check(name .. ": all of them", Window.current.name == "Credits" and count == #Credits.LIST, count)
		fire(find(root, "Close"), "Activated")
		check(name .. ": closing it goes back to the settings", Window.isOpen() and Window.current.name == "Settings")
		Window.close()
	end
	table.clear(Credits.LIST)
	table.move(real, 1, #real, 1, Credits.LIST)
	on(PC)
end

---------------------------------------------------------------------------
-- The emotes
---------------------------------------------------------------------------
do
	local Menu, Emotes = load("src/client/UI/EmoteMenu"), load("src/client/Emotes")
	local current, played, answer = nil, {}, nil
	Emotes.current = function()
		return current
	end
	Emotes.play = function(id)
		table.insert(played, id)
		return answer
	end
	Emotes.stop = function()
		table.insert(played, "stop")
	end
	for name, screen in { emotes = PC, emotes_phone = PHONE, emotes_small_phone = SMALL, emotes_upright_phone = UPRIGHT } do
		on(screen)
		current = "disco"
		lastInput = Enum.UserInputType.Gamepad1
		Menu.toggle()
		check(name .. ": a gamepad starts on the first card", services.GuiService.SelectedObject == find(playerGui.FV_Windows, "wave"))
		bound.FV_Emotes(nil, Enum.UserInputState.Begin)
		check(name .. ": and B closes it", not Window.isOpen())
		lastInput = Enum.UserInputType.MouseMovement
		Menu.toggle()
		look(name, screen, { "FV_WindowDim", "FV_Windows" })
		local root = playerGui.FV_Windows
		local count = 0
		for _, emote in Emotes.LIST do
			count += if find(root, emote.id) then 1 else 0
		end
		check(name .. ": a wave and four dances", count == 5, count)
		check(name .. ": the one you do says Stop", find(find(root, "disco"), "Label").Text == "Stop" and find(find(root, "wave"), "Label").Text == "Wave")
		table.clear(played)
		fire(find(root, "wave"), "Activated")
		check(name .. ": a card closes the menu and starts it", not Window.isOpen() and played[1] == "wave" and #played == 1)
	end
	Menu.toggle()
	fire(find(playerGui.FV_Windows, "disco"), "Activated")
	check("emotes: the one you do stops", played[#played] == "stop")
	Menu.toggle()
	Menu.toggle()
	check("emotes: C closes it again", not Window.isOpen())
	on(PC)
end

---------------------------------------------------------------------------
-- The odds of a find
---------------------------------------------------------------------------
local WildOdds = load("src/shared/WildOdds")
local Info = load("src/shared/AnimalInfo")
do
	-- What the server lets out, counted, against what the sign says.
	local seed = 1
	local rng = { NextNumber = function()
		seed = seed * 16807 % 2147483647
		return seed / 2147483647
	end }
	function rng:NextInteger(low, high)
		return low + math.floor(rng:NextNumber() * (high - low + 1))
	end
	local N = 60000
	local Finishes = load("src/shared/Config/Finishes")
	for zone, species in Zoo.ZONES do
		if #species == 0 then
			continue -- no animals yet, so none come out (World1Service)
		end
		-- One example of each kind, by the words on the sign: "Zebra Big nil".
		local count, example = {}, {}
		for _ = 1, N do
			local name, size, finish = WildOdds.pick(rng, zone).Name, Info.rollSize(rng), Finishes.roll(rng)
			local class = Info.sizeClass(size)
			local kind = Info.speciesOf(name) .. " " .. (if class then class.id else "ordinary") .. " " .. tostring(finish)
			count[kind] = (count[kind] or 0) + 1
			example[kind] = { name, size, finish }
		end
		local off, worst = 0, ""
		for kind, n in count do
			local expected = N * WildOdds.chance(table.unpack(example[kind], 1, 3))
			local by = math.abs(n - expected) / math.sqrt(expected)
			if expected > 20 and by > off then
				off, worst = by, kind
			end
		end
		check("odds: zone " .. zone .. " matches what comes out", off < 4.5, string.format("%s is off the most: %.1f deviations", worst, off))
		local total = 0
		for _, one in species do
			for _, size in { 1, 1.76, 3.51, 5.51 } do
				for _, finish in { "none", "Gold", "Diamond" } do
					total += WildOdds.chance(one .. "_X", size, if finish == "none" then nil else finish)
				end
			end
		end
		check("odds: zone " .. zone .. " adds up to 1", math.abs(total - 1) < 1e-9, total)
	end
	-- Alex's zebra: the sign said 1 in 930, for that coat and at least that size.
	local zebra = WildOdds.text(WildOdds.chance("Zebra_Brown", 3.46, nil))
	check("odds: a Big zebra", zebra == "1 in 49", zebra)
	local huge, gigantic = WildOdds.text(WildOdds.chance("Zebra_Brown", 3.6, nil)), WildOdds.text(WildOdds.chance("Zebra_Brown", 5.6, nil))
	check("odds: a Huge and a Gigantic zebra", huge == "1 in 268" and gigantic == "1 in 2,457", huge .. " and " .. gigantic)
	check("odds: every Big zebra has the same", zebra == WildOdds.text(WildOdds.chance("Zebra_Dark", 1.76, nil)))
	for chance, text in { [1 / 4.4] = "1 in 4.4", [1 / 87] = "1 in 87", [1 / 2481] = "1 in 2,481", [1 / 1234567] = "1 in 1,234,567", [0.25] = "1 in 4", [1] = "1 in 1" } do
		check("odds: " .. text, WildOdds.text(chance) == text, WildOdds.text(chance))
	end
end
do
	-- The chase's own screen: it comes, moves with the bar when the phone is turned, and goes.
	services.Workspace = { CurrentCamera = camera, GetPropertyChangedSignal = camera.GetPropertyChangedSignal }
	on(PC)
	local ui = load("src/client/Chase/QteUI/init").new(playerGui)
	local gui = playerGui.FV_ChaseQTE
	ui:odds({ variant = "Llama_White", size = 2.31, finish = "Gold" })
	local sign = find(gui, "Odds")
	check("odds: the sign is up at the start of a chase", sign ~= nil and math.abs(sign.Position.Y.Offset - (760 * 0.225 - 9)) < 0.1, sign and sign.Position)
	check("odds: with the odds of that animal", sign ~= nil and find(sign, "Chance").Text == "ODDS: " .. string.upper(WildOdds.text(WildOdds.chance("Llama_White", 2.31, "Gold"))), sign and find(sign, "Chance").Text)
	check("odds: and what they are of", sign ~= nil and find(sign, "What").Text == "for a Big Gold Llama (2.31x)", sign and find(sign, "What").Text)
	ui:odds(nil)
	check("odds: and gone before the poster", find(gui, "Odds") == nil and #problems == 0, problems[1])
	-- What lies along the edges of the screen goes under a phone's notch too; the buttons don't.
	local edges = playerGui:FindFirstChild("FV_ChaseEdges")
	check("chase: the edge effects reach the edges of the glass", edges ~= nil and edges.ScreenInsets == roblox.Enum.ScreenInsets.None, edges and edges.ScreenInsets)
	check("chase: under the buttons and words", edges ~= nil and edges.DisplayOrder < gui.DisplayOrder)
	ui:destroy()
	check("chase: and gone with it", playerGui:FindFirstChild("FV_ChaseEdges") == nil)
	local film2d = load("src/client/Chase/Effects/Screen").new(playerGui, camera)
	check("chase: so do the dark edges and the bars", film2d.gui.ScreenInsets == roblox.Enum.ScreenInsets.None, film2d.gui.ScreenInsets)
	film2d.destroy()
	services.Workspace = nil
end
local OddsSign = load("src/client/Chase/QteUI/OddsSign")
local finds = {
	common = { variant = "Frog_Tree", size = 1 },
	big_gold = { variant = "Llama_White", size = 2.31, finish = "Gold" },
	widest = { variant = "TreeFrog_Strawberry", size = 12.34, finish = "Diamond" },
	legendary = { variant = "Lion_Lioness", size = 3.9 },
	zebra = { variant = "Zebra_Brown", size = 3.46 },
}
for screenName, screen in { pc = PC, phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT, tiny_phone = TINY } do
	for findName, found in finds do
		on(screen)
		local scale = math.clamp(math.min(screen[1] / 1280, screen[2] / 760), 0.5, 1.4) -- as in QteUI
		local gui = Instance.new("ScreenGui")
		gui.Name, gui.IgnoreGuiInset = "FV_ChaseQTE", true
		local root = Instance.new("Frame")
		root.Name, root.BackgroundTransparency, root.Size, root.Parent = "Root", 1, roblox.UDim2.fromScale(1, 1), gui
		gui.Parent = playerGui
		for y = 0, 1 do
			local bar = Instance.new("Frame")
			bar.Name, bar.BorderSizePixel, bar.BackgroundColor3 = "Bar", 0, Color3.new()
			bar.AnchorPoint, bar.Position, bar.Size, bar.Parent = Vector2.new(0, y), roblox.UDim2.fromScale(0, y), roblox.UDim2.fromScale(1, 0.225), root
		end
		local sign = OddsSign.new(root, found, env.Random.new())
		local height = screen[2] / scale
		OddsSign.fit(sign, height)
		local bottom = sign.holder.Position.Y.Offset
		local top = bottom - sign.holder.Size.Y.Offset * sign.scale.Scale
		local name = "odds_" .. findName .. "_" .. screenName
		check(name .. ": inside the black bar", top >= 0 and bottom < height * 0.225, string.format("%d to %d of %d", top, bottom, height * 0.225))
		check(name .. ": inside the width", sign.holder.Size.X.Offset * sign.scale.Scale < screen[1] / scale)
		look(name, screen, { "FV_ChaseQTE" })
		film[name].scale = scale
		gui:Destroy()
	end
end

---------------------------------------------------------------------------
-- The card of a trough, and the words over the "!" of one that animals can't use
---------------------------------------------------------------------------
do
	local TroughCard = load("src/client/UI/TroughCard")
	local function trough(id: string, more: { [string]: any })
		local model = Instance.new("Model")
		more.ItemId = id
		more[if string.find(id, "^feed") then "FeedCapacity" else "WaterCapacity"] = 1
		for key, value in more do
			model:SetAttribute(key, value)
		end
		return model
	end
	local names = "Sir Fluffington the Third, Montgomery the Thunderer, Daisy and 12 more"
	local everything = "Common 1200 · Uncommon 800 · Rare 400 · Epic 300 · Legendary 600 · Mythic 350 · Exotic 300 · Ancient 350 · Divine 250"
	local cases = {
		{ "water", trough("trough_wooden", { TroughActive = true, Water = 450 }), "Wooden Trough", "UNCOMMON", "450 / 600 water" },
		{ "no_fence", trough("trough_plastic", { TroughActive = false, CantReach = "", Water = 0 }), "Plastic Trough", "COMMON", "Empty", "Needs a fence around it", "Close a fence" },
		{ "feed", trough("feedtrough_aluminum", { TroughActive = true, Feed = 620, FeedMix = "Common 120 · Rare 500" }), "Aluminum Food Trough", "RARE", "620 / 1,500 feed" },
		{ "no_room", trough("feedtrough_gilded", { TroughActive = true, CantReach = names, Feed = 4550, FeedMix = everything }), "Gilded Wooden Food Trough", "LEGENDARY", "4,550 / 5,000 feed", "Animals can't reach it", "Sir Fluffington the Third" },
	} :: { { any } }
	for screenName, screen in { [""] = PC, _phone = PHONE, _small_phone = SMALL, _upright_phone = UPRIGHT } :: { [string]: any } do
		on(screen)
		for _, case in cases do
			local name = "trough_" .. case[1] .. screenName
			local gui, root = C.screen("FV_TroughCard", 28, true)
			local card = TroughCard.create(root)
			card.show(case[2], true)
			card.moveTo(Vector2.new(screen[1] / 2 - 140 * math.max(C.currentScale, 0.9), 14))
			look(name, screen, { "FV_TroughCard" })
			local holder = card.holder
			check(name .. ": name, rarity and amount", find(holder, "Title").Text == case[3] and find(find(holder, "Line"), "Text").Text == case[4] and find(holder, "Holds").Text == case[5], find(holder, "Holds").Text)
			local problem = find(holder, "Problem")
			if case[6] then
				check(name .. ": says what is wrong", problem ~= nil and find(problem, "What").Text == case[6] and string.find(find(problem, "Fix").Text, case[7], 1, true) ~= nil)
				card.show(case[2], false)
				check(name .. ": but only to its owner", find(holder, "Problem") == nil)
			else
				check(name .. ": nothing is wrong", problem == nil)
			end
			local rows = 0
			for _, bag in load("src/shared/Config/Feed").BAGS do
				local line = find(holder, "Feed_" .. bag.rarity)
				local amount = string.match(tostring(case[2]:GetAttribute("FeedMix")), bag.rarity .. " (%d+)")
				rows += if (line ~= nil) == (amount ~= nil) and (not line or (string.gsub(find(line, "FeedName").Text, "<[^>]*>", "") == bag.name and string.find(find(line, "FeedName").Text, ">" .. bag.rarity .. "<", 1, true) ~= nil and string.gsub(find(line, "Amount").Text, ",", "") == amount)) then 1 else 0
			end
			check(name .. ": each feed in it", rows == 9, rows)
			gui:Destroy()
		end
	end

	-- While it is eaten from, only the numbers change: nothing on the card is made again.
	do
		on(PC)
		local gui, root = C.screen("FV_TroughCard", 28, true)
		local card = TroughCard.create(root)
		local eaten = trough("feedtrough_aluminum", { TroughActive = true, Feed = 620, FeedMix = "Common 120 · Rare 500" })
		card.show(eaten, true)
		local fill, line = find(card.holder, "Fill"), find(card.holder, "Feed_Common")
		eaten:SetAttribute("Feed", 600)
		eaten:SetAttribute("FeedMix", "Common 100 · Rare 500")
		card.show(eaten, true)
		check("a trough's card isn't rebuilt while animals eat", fill == find(card.holder, "Fill") and math.abs(fill.Size.X.Scale - 0.4) < 1e-6 and line == find(card.holder, "Feed_Common") and find(line, "Amount").Text == "100" and find(card.holder, "Holds").Text == "600 / 1,500 feed")
		gui:Destroy()
	end

	-- On the screen, off the trough and off the prompts, wherever the trough is.
	local bad = nil
	for _, area in { Vector2.new(1280, 720), Vector2.new(1920, 1080), Vector2.new(844, 390) } do
		for _, size in { Vector2.new(264, 75), Vector2.new(264, 240) } do
			for x = 5, area.X - 5, 45 do
				for y = 5, area.Y - 5, 35 do
					local point = Vector2.new(x, y)
					local about = { low = point - Vector2.new(60, 30), high = point + Vector2.new(60, 30) }
					for _, taken in { {}, { { low = point - Vector2.new(135, 42), high = point + Vector2.new(135, 42) } } } do
						local corner = TroughCard.spot(about, size, area, taken)
						local far = corner + size
						local out = corner.X < 0 or corner.Y < 0 or far.X > area.X or far.Y > area.Y
						local room = area.Y > 700 -- a phone hasn't got it for everything at once
						local over = false
						for _, box in { about, taken[1] } do
							over = over or (corner.X < box.high.X and far.X > box.low.X and corner.Y < box.high.Y and far.Y > box.low.Y)
						end
						if out or (room and over) then
							bad = bad or string.format("%s at %s on %s, %d taken: %s", tostring(size), tostring(point), tostring(area), #taken, tostring(corner))
						end
					end
				end
			end
		end
	end
	check("a trough's card stays on the screen and off the prompts", bad == nil, bad)
	do
		local screen, size = Vector2.new(1280, 720), Vector2.new(264, 120)
		local about = { low = Vector2.new(580, 380), high = Vector2.new(700, 440) }
		local keeper = TroughCard.keeper()
		local first = keeper.step(about, size, screen, {}, 0.016)
		-- An animal's prompt walks up to the card, through it and away again.
		local last, most, turns, way = first, 0, 0, 0
		for i = 0, 240 do
			local y = 420 - math.sin(i / 240 * math.pi) * 90
			local now = keeper.step(about, size, screen, { { low = Vector2.new(505, y - 42), high = Vector2.new(775, y + 42) } }, 0.016)
			local moved = now - last
			most = math.max(most, moved.Magnitude)
			if moved.Magnitude > 0.05 and math.sign(moved.Y) ~= way then
				turns, way = turns + 1, math.sign(moved.Y)
			end
			last = now
		end
		check("a passing prompt moves it once, smoothly", most < 12 and turns == 1, string.format("%.1f pixels a frame, %d turns", most, turns))
		local moved = keeper.step({ low = about.low + Vector2.new(7, 3), high = about.high + Vector2.new(7, 3) }, size, screen, {}, 0.016)
		check("it follows the view without lagging behind", (moved - last - Vector2.new(7, 3)).Magnitude < 0.5, tostring(moved - last))
	end

	-- Pointing with a mouse, a finger and a gamepad
	on(PC)
	local model, over = cases[2][2], true
	local building, placer = nil :: any, load("src/client/Build/AnimalPlacer")
	local tap: any, signsAt, explained = nil, nil :: any, nil :: any
	stubs["src/client/Build/BuildMode"] = { getSession = function()
		return building
	end }
	stubs["src/client/TouchTap"] = { connect = function(_, f)
		tap = f
	end }
	stubs["src/client/TroughSigns"] = { at = function()
		return signsAt
	end, setExplained = function(which)
		explained = which
	end }
	stubs["src/client/UI/HotbarShown"] = { HEIGHT = 70 }
	local Placement = stubs["src/client/Build/Placement"]
	local oldRaycast = Placement.raycast
	Placement.raycast = function()
		return if over then { Instance = model } else nil
	end
	Placement.placedModelFrom = function()
		return model
	end
	Placement.isFence = function(what)
		return what.Name == "Rail"
	end
	model.Parent = playerGui
	State.plotModel = function()
		return playerGui
	end
	services.ProximityPromptService.PromptShown, services.ProximityPromptService.PromptHidden = signal("PromptShown"), signal("PromptHidden")
	services.ProximityPromptService.PromptButtonHoldBegan, services.ProximityPromptService.PromptButtonHoldEnded = signal("HoldBegan"), signal("HoldEnded")
	services.CollectionService.GetInstanceAddedSignal = function()
		return signal("Tagged")
	end
	services.CollectionService.GetInstanceRemovedSignal = function()
		return signal("Untagged")
	end
	camera.WorldToViewportPoint = function()
		return Vector3.new(700, 300, 20)
	end
	services.RunService.BindToRenderStep = function(_, _, _, f)
		handlers.Frame = { f }
	end
	player.CharacterAdded = signal("CharacterAdded")
	local where = Vector3.zero
	player.Character = { GetPivot = function()
		return CFrame.new(where)
	end, ChildAdded = signal("ChildAdded"), ChildRemoved = signal("ChildRemoved"), FindFirstChildOfClass = function() end }
	input.MouseEnabled = true
	load("src/client/UI/WaterUI").start(player)
	local holder = find(playerGui.FV_TroughCard, "TroughCard")
	local function tick(): boolean
		send("Heartbeat", 0.3)
		return holder.Visible
	end
	check("a mouse on a trough shows its card", tick() and explained == model)
	local stood = holder.Position
	input.GetMouseLocation = function()
		return Vector2.new(720, 330)
	end
	tick()
	send("Frame", 0.016)
	check("it stands still while the mouse moves over the trough", holder.Position == stood, holder.Position)
	local rail = Instance.new("Model")
	rail.Name = "Rail"
	Placement.raycast = function(_, _, past)
		return { Instance = if past and table.find(past, rail) then model else rail }
	end
	Placement.placedModelFrom = function(part)
		return part
	end
	check("a fence rail in front of the trough doesn't hide it", tick() and explained == model)
	Placement.raycast = function()
		return if over then { Instance = model } else nil
	end
	over = false
	send("Heartbeat", 0.06)
	check("slipping off for a moment doesn't hide it", holder.Visible)
	over = true
	tick()
	check("and what is wrong, for its owner", find(holder, "Problem") ~= nil)
	over = false
	check("off it, the card goes", not tick() and explained == nil)
	signsAt = model
	check("a mouse on the ! shows it too", tick())
	signsAt, over = nil, true
	building = { mode = "place" }
	check("not while placing something", not tick())
	building = { mode = "select" }
	check("but it does in build mode", tick())
	building = nil
	placer.active = true
	check("nor while placing an animal", not tick())
	placer.active = false
	AnimalPanel.show(animal("Chicken_White", "Peck", 1, { Food = 6, Water = 2, Grow = 100 }))
	check("nor beside an animal's menu", not tick())
	AnimalPanel.hide()
	lastInput = Enum.UserInputType.Gamepad1
	check("a gamepad: the trough in the middle of the view", tick())
	where = Vector3.new(200, 0, 0)
	check("a gamepad: not from far away", not tick())
	lastInput, input.MouseEnabled = Enum.UserInputType.Touch, false
	check("a finger: nothing without a tap", not tick())
	tap(Vector2.new(100, 100))
	check("a finger: a tap shows it", tick())
	over = false
	tap(Vector2.new(400, 100))
	check("a finger: a tap beside it hides it", not tick())
	lastInput = Enum.UserInputType.MouseMovement
	Placement.raycast = oldRaycast
	State.plotModel = function()
		return nil
	end

	-- The words over the sign itself
	stubs["src/client/TroughSigns"] = nil
	stubs["src/client/Harvest"].disc = function(parent)
		local disc = Instance.new("Frame")
		disc.Parent = parent
		return disc
	end
	stubs["src/client/Harvest"].lift = function()
		return 0
	end
	stubs["src/client/Harvest"].SIGN_DISTANCE = 140
	local plot = Instance.new("Model")
	plot:SetAttribute("OwnerUserId", 1)
	Placement.placedModelFrom = function(of)
		return of, plot
	end
	local tag = load("src/shared/Config/Water").BLOCKED_TAG
	local near, far = cases[2][2], cases[4][2]
	for x, blocked in { near, far } do
		local part = Instance.new("Part")
		part.Name, part.Position, part.Parent = "Root", Vector3.new(x * 10, 0, 0), blocked
		blocked.PrimaryPart = part
		blocked:AddTag(tag)
	end
	services.CollectionService.GetTagged = function()
		return { near, far }
	end
	local Signs = load("src/client/TroughSigns")
	Signs.start()
	local function said(): string
		send("Heartbeat", 0.3)
		local list = {}
		for _, gui in playerGui:GetChildren() do
			if gui.Name == "FV_TroughWords" and gui.Enabled then
				table.insert(list, find(gui, "Text").Text)
			end
		end
		return table.concat(list, ", ")
	end
	where = Vector3.zero
	check("the nearest sign says why", said() == "Needs a fence around it", said())
	where = Vector3.new(30, 0, 0)
	check("and then the other one", said() == "Animals can't reach it", said())
	Signs.setExplained(far)
	check("no words while its card is up", said() == "", said())
	Signs.setExplained(nil)
	where = Vector3.new(300, 0, 0)
	check("nor from far away", said() == "", said())
	camera.FieldOfView = 70
	check("the ! can be pointed at", Signs.at(Vector2.new(705, 305)) ~= nil and Signs.at(Vector2.new(900, 300)) == nil)
	send("Untagged", near)
	send("Untagged", far)
	check("the signs go when animals can use it", playerGui:FindFirstChild("FV_TroughWords") == nil and playerGui:FindFirstChild("FV_TroughSign") == nil)
end

if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", film))
end
print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
