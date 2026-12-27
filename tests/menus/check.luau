-- The menus that used to be white panels: the animal menu, placing an animal, the animal index,
-- the suggestion board, the Admin menu, the inventory's cards and the naming screen.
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
for class, names in { GuiObject = { "MouseEnter", "MouseLeave", "InputBegan", "InputEnded" }, GuiButton = { "Activated", "MouseButton1Down", "MouseButton1Up" }, TextBox = { "FocusLost" }, Instance = { "Destroying" } } do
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
roblox.implementProperty("GuiBase2d", "TestSize", function()
	return viewport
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
	UserId = 1,
	GetAttribute = function() end,
	GetAttributeChangedSignal = function(_, name)
		return signal("player/@" .. name)
	end,
}
local input = { TouchEnabled = false, KeyboardEnabled = true }
for _, name in { "InputBegan", "InputEnded" } do
	input[name] = signal("input/" .. name)
end
function input.GetMouseLocation()
	return Vector2.zero
end
function input.GetLastInputType()
	return Enum.UserInputType.MouseMovement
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
	Players = { LocalPlayer = player, PlayerRemoving = signal("PlayerRemoving"), GetPlayers = function()
		return others
	end },
	Workspace = { GetServerTimeNow = function()
		return serverTime
	end },
	UserInputService = input,
	GuiService = { TouchControlsEnabled = true },
	Lighting = Instance.new("Folder"),
	RunService = { Heartbeat = signal("Heartbeat"), RenderStepped = signal("RenderStepped") },
	CollectionService = { GetTagged = function()
		return {}
	end },
	ProximityPromptService = { PromptTriggered = signal("PromptTriggered") },
	ReplicatedStorage = {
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
		end }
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
		coins = 125000,
		isAdmin = true,
		adminPanel = true,
		plotId = 1,
		upgrades = { speed = 2, strength = 3, race = 2, bull = 3 },
		feedOpen = { food_common = 3 },
		inventory = { trough_wooden = 2, feedtrough_wooden = 1, food_common = 12, fence_t2 = 40 },
		goods = { cow_milk = 6, ["cow_milk:Big"] = 1 },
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
local answers = {
	RenameAnimal = { ok = true, name = "Daisy" },
	PlaceAnimal = { ok = true, needsConfirm = true },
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
local stubs = {
	["src/client/Context"] = { playerGui = playerGui, player = player },
	["src/client/State"] = State,
	["src/client/Net"] = { Trade = signal("Trade"), call = function(name, args)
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
	["src/client/Flight"] = { Changed = signal("Flight"), toggle = function() end, setAllowed = function() end },
	["src/client/UI/PhoneStats"] = none,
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
			return Instance.new("Model"), Instance.new("Highlight")
		end,
		screenRay = function()
			return { Origin = Vector3.zero, Direction = Vector3.new(0, -1, 0) }
		end,
		rayPlane = function()
			return Vector3.zero
		end,
		makeCFrame = function()
			return CFrame.new()
		end,
		setGhostValid = function() end,
	},
	["src/client/Build/Overlay"] = none,
	["src/client/Build/Prompts"] = none,
	["src/shared/AnimalNav"] = { ground = function()
		return 0
	end },
	["src/shared/FarmPens"] = none,
	["src/shared/FinishLook"] = { has = function()
		return true
	end },
	["src/shared/Models"] = { build = picture.of, buildFence = picture.of },
	["src/shared/Models/Good"] = { build = picture.of },
	["src/shared/Animals"] = {
		ZONES = luau.load("return " .. string.match(fs.readFile("src/shared/Animals.luau"), "Animals%.ZONES = (%b{})") :: string)(),
		list = function()
			local list = {}
			for _, name in ANIMALS do
				table.insert(list, { Name = name })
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
		finishOf = function(model)
			return model:GetAttribute("Finish")
		end,
	},
}
local env = {
	game = setmetatable({ GetService = function(_, name)
		return services[name] or {}
	end }, {}),
	workspace = { CurrentCamera = camera, GetPropertyChangedSignal = camera.GetPropertyChangedSignal, FindFirstChild = function() end, Raycast = function() end },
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
		own.script = node(path)
		own.require = function(at)
			return load(at.path)
		end
		-- Lune knows AbsoluteSize, but nothing here works it out.
		local source = string.gsub(fs.readFile(path .. ".luau"), "%.AbsoluteSize", ".TestSize")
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
	for _, group in { UIArt.Icons, UIArt.Kit } do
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
-- (The inventory's bag covers the panel that it is in, and the pills are a rarity's own color.)
-- A surface that is light and has hardly any colour: what the old menus were made of.
local function pale(root): string?
	for _, d in root:GetDescendants() do
		if d:IsA("GuiObject") and d.ClassName ~= "ViewportFrame" and d.BackgroundTransparency < 0.5 and d.Name ~= "Backdrop" and d.Name ~= "Pill" and not d:FindFirstChild("Bag", true) and shown(d, root) then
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
		tree.full = playerGui[gui].IgnoreGuiInset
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
	if s[3] == llama then
		fire(find(root, "Collect"), "Activated")
	end
	fire(find(root, "ToBag"), "Activated")
	check(s[1] .. ": collect and put away", table.concat(asked, " ") == (if s[3] == llama then "Collect StoreAnimal" else "StoreAnimal"), table.concat(asked, " "))
	AnimalPanel.show(s[3])
	fire(find(root, "Close"), "Activated")
	check(s[1] .. ": closes", find(root, "AnimalPanel") == nil)
end

local AnimalPlacer = load("src/client/Build/AnimalPlacer")
for _, s in { { "place", PC }, { "place_phone", PHONE }, { "place_small_phone", SMALL }, { "place_upright_phone", UPRIGHT } } do
	on(s[2])
	AnimalPlacer.start("b")
	send("RenderStepped")
	look(s[1], s[2], { "FV_AnimalPlacer" })
	fire(find(playerGui.FV_AnimalPlacer, "Button", "Place"), "Activated")
	look(s[1] .. "_unfenced", s[2], { "FV_AnimalPlacer", "FV_AnimalWarning" })
	fire(find(playerGui.FV_AnimalWarning, "Button", "Pick another spot"), "Activated")
	check(s[1] .. ": pick another spot", playerGui:FindFirstChild("FV_AnimalWarning") == nil and AnimalPlacer.active)
	fire(find(playerGui.FV_AnimalPlacer, "Button", "Cancel"), "Activated")
	check(s[1] .. ": cancel", playerGui:FindFirstChild("FV_AnimalPlacer") == nil)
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
local usual = table.clone(ANIMALS)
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
closed("inventory")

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
local nothing = { animals = {}, goods = {}, items = {} }
local cows = { animals = { mine[1], mine[2] }, goods = { cow_milk = 4 }, items = { fence_t2 = 12 } }
local frogs = { animals = { record("z", "Frog_Tree", "Hopscotch the Magnificent", 6, "Diamond") }, goods = { ["llama_wool:Big:Gold"] = 2 }, items = {} }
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

State.current.isAdmin = true
on(PC)
load("src/client/UI/AdminPanel").init()
local admin = playerGui.FV_Admin
fire(find(admin, "Toggle"), "Activated")
look("admin", PC, { "FV_Admin" })
fire(find(admin, "Tab2"), "Activated")
check("admin: second page", find(admin, "Page2").Visible and not find(admin, "Page1").Visible)
look("admin_2", PC, { "FV_Admin" })
for name, screen in { phone = PHONE, small_phone = SMALL, upright_phone = UPRIGHT } do
	on(screen)
	fire(admin.Root, ".AbsoluteSize")
	for page = 1, 2 do
		fire(find(admin, "Tab" .. page), "Activated")
		look((if page == 1 then "admin_" else "admin_2_") .. name, screen, { "FV_Admin" })
		-- What is over the page, the page and the frame under it.
		local view = find(admin, "Pages")
		local bottom = find(admin, "Menu").Position.Y.Offset + 39 + 28 + 4 + 32 + 4 + view.Size.Y.Offset + C.PANEL_EDGE
		local height = (screen[2] - screen[3]) / C.currentScale
		check(string.format("admin_%s: page %d ends on the screen", name, page), bottom <= height, string.format("%d of %d", bottom, height))
		check(string.format("admin_%s: page %d scrolls if it has to", name, page), view.ScrollingEnabled == (screen == SMALL))
	end
end
on(PC)
fire(admin.Root, ".AbsoluteSize")
State.current.isAdmin = false
send("State")
look("admin_perks_off", PC, { "FV_Admin" })

if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", film))
end
print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
