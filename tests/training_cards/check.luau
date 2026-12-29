-- The cards before and after a round on touch screens (TrainingUI.signUp and result, CardLayout.luau).
--   lune run tests/training_cards/check.luau
--   lune run tests/training_cards/check.luau out.json   also writes the screens, to be drawn as tests/build_screen/draw.js does
-- On every phone and tablet, both ways up, they stay on the screen with their sign and their small
-- text is large enough to read, and each bull and rooster shows its own face. The result is clear of the dock, Rebirth, Shop, the jump button and
-- the level bar.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local Instance, Vector2 = roblox.Instance, roblox.Vector2

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- The parts of Roblox that the screen uses
---------------------------------------------------------------------------
local handlers = {} -- "id/signal" -> functions
local ids, nextId = setmetatable({}, { __mode = "k" }), 0
local function idOf(inst): string
	local id = inst:GetAttribute("TestId")
	if not id then
		nextId += 1
		id = tostring(nextId)
		inst:SetAttribute("TestId", id)
	end
	return id
end
local function signal(inst, name: string)
	local key = idOf(inst) .. "/" .. name
	return {
		Connect = function(_, f)
			handlers[key] = handlers[key] or {}
			table.insert(handlers[key], f)
			return { Disconnect = function()
				table.remove(handlers[key], table.find(handlers[key], f))
			end }
		end,
	}
end
local function fire(inst, name: string, ...)
	for _, f in handlers[idOf(inst) .. "/" .. name] or {} do
		f(...)
	end
end
for class, names in { GuiObject = { "MouseEnter", "MouseLeave", "InputBegan", "InputEnded" }, GuiButton = { "Activated", "MouseButton1Down", "MouseButton1Up" }, Instance = { "Destroying" } } do
	for _, name in names do
		roblox.implementProperty(class, name, function(self)
			return signal(self, name)
		end)
	end
end
roblox.implementMethod("Model", "PivotTo", function() end) -- the bulls are built where they stand
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function(self, name)
	return signal(self, "." .. name)
end)
local viewport = Vector2.new(1280, 720)
roblox.implementProperty("GuiBase2d", "TestSize", function()
	return viewport
end)

local problems, changed = {}, {}
local playerGui = Instance.new("Folder")
local camera = {
	ViewportSize = viewport,
	GetPropertyChangedSignal = function()
		return { Connect = function() return { Disconnect = function() end } end }
	end,
}
local State = {
	current = { levels = { speed = { level = 12, limit = 40, xp = 340, needed = 900 } }, rebirth = { ready = false } },
	Changed = { Connect = function(_, f)
		table.insert(changed, f)
		return { Disconnect = function() end }
	end },
}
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
local touches = Instance.new("Folder")
local services = {
	ReplicatedStorage = { FindFirstChild = function(_, name)
		return if name == "Shared" then node("src/shared") else nil
	end, WaitForChild = function()
		return node("src/shared")
	end },
	UserInputService = {
		TouchEnabled = true,
		GetLastInputType = function()
			return roblox.Enum.UserInputType.Touch
		end,
		TouchStarted = signal(touches, "TouchStarted"),
		TouchMoved = signal(touches, "TouchMoved"),
		TouchEnded = signal(touches, "TouchEnded"),
	},
	TweenService = { Create = function(_, inst, _, props)
		return { Play = function()
			for k, v in props do
				(inst :: any)[k] = v
			end
		end }
	end },
}
local aimed = {} -- what each close-up shows: { the model's name, the spot, the height }
local stubs = {
	["src/shared/Util/Assets"] = { get = function() end }, -- no pack: the bulls are the plain ones
	["src/shared/Animals"] = {
		SPECIES = { Chicken = { eyes = { restLeft = roblox.Vector3.new(-0.104, 0.109, -0.123), restRight = roblox.Vector3.new(0.104, 0.109, -0.123) } } },
		folder = function()
			return { FindFirstChild = function()
				return true
			end }
		end,
		modelScale = function()
			return 1
		end,
		build = function(name)
			local model = Instance.new("Model")
			model.Name = name
			local head = Instance.new("Bone")
			head.Name = "Head"
			head.Parent = model
			return model
		end,
	},
	["src/client/UI/Viewport"] = { create = function(parent, build, o)
		local model = build()
		local spot, height = o.aim(model)
		table.insert(aimed, { name = model.Name, spot = spot, height = height })
		local view = Instance.new("ViewportFrame")
		view.Name, view.Size, view.Position = "View_" .. model.Name, o.Size, o.Position
		view.Parent = parent
		return view
	end },
	["src/client/Context"] = { playerGui = playerGui },
	["src/client/State"] = State,
	["src/client/LevelUp"] = { live = function() end, seen = function() end, shine = function() end },
	["src/client/TouchTap"] = { under = function(at)
		return at.X < 0, at.Y < 0 -- the test says so with a place outside the screen
	end },
}
local env = {
	game = setmetatable({ GetService = function(_, name)
		return services[name] or {}
	end }, {}),
	workspace = { CurrentCamera = camera, GetPropertyChangedSignal = camera.GetPropertyChangedSignal },
	task = { delay = function(_, f)
		f()
	end, spawn = function(f)
		local ok, err = coroutine.resume(coroutine.create(f)) -- up to its first wait
		if not ok then
			table.insert(problems, err)
		end
	end, wait = function()
		coroutine.yield()
	end, defer = function() end },
	TweenInfo = { new = function() end },
	warn = function(...)
		table.insert(problems, table.concat({ ... }, " "))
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
		source = string.gsub(source, "%.WorldPosition", ".CFrame.Position") -- the only bone hangs from nothing
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

local C = load("src/client/UI/Components")
local TrainingUI = load("src/client/Training/TrainingUI")
local LevelBar = load("src/client/Training/LevelBar")
local DockLayout = load("src/client/UI/DockLayout")
local LevelBars = load("src/client/UI/LevelBars")

local function dump(inst)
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
	for _, key in { "Size", "Position", "AnchorPoint", "BackgroundColor3", "BackgroundTransparency", "Visible", "ZIndex", "LayoutOrder", "AutomaticSize", "Text", "TextSize", "TextColor3", "TextXAlignment", "TextTruncate", "TextWrapped", "LineHeight", "TextTransparency", "FontFace", "Image", "ImageColor3", "ImageRectSize", "ScaleType", "SliceCenter", "SliceScale", "TileSize", "CornerRadius", "Color", "Thickness", "Enabled", "Rotation", "Scale", "Padding", "FillDirection", "HorizontalAlignment", "VerticalAlignment", "PaddingTop", "PaddingRight", "PaddingBottom", "PaddingLeft", "CellSize", "CellPadding" } do
		put(key)
	end
	for _, child in inst:GetChildren() do
		table.insert(out.children, dump(child))
	end
	return out
end

-- name, size of the screen, and what the top bar, the notch and the home bar take from its left,
-- top, right and bottom
local SCREENS = {
	{ "iPhone SE (1st)", 568, 320, 0, 58, 0, 0 },
	{ "iPhone SE (1st) upright", 320, 568, 0, 58, 0, 0 },
	{ "small Android", 640, 360, 0, 58, 0, 0 },
	{ "small Android upright", 360, 640, 0, 58, 0, 0 },
	{ "iPhone SE", 667, 375, 0, 58, 0, 0 },
	{ "iPhone SE upright", 375, 667, 0, 58, 0, 0 },
	{ "iPhone 14", 844, 390, 47, 58, 47, 21 },
	{ "iPhone 14 upright", 390, 844, 0, 105, 0, 34 },
	{ "wide Android", 915, 412, 32, 58, 0, 0 },
	{ "wide Android upright", 412, 915, 0, 90, 0, 0 },
	{ "iPhone Pro Max", 932, 430, 59, 58, 59, 21 },
	{ "iPhone Pro Max upright", 430, 932, 0, 117, 0, 34 },
	{ "unfolded phone", 841, 701, 0, 58, 0, 0 },
	{ "unfolded phone upright", 701, 841, 0, 58, 0, 0 },
	{ "iPad mini", 1024, 768, 0, 58, 0, 0 },
	{ "iPad mini upright", 768, 1024, 0, 58, 0, 0 },
	{ "iPad Pro", 1366, 1024, 0, 78, 0, 20 },
	{ "Android upright", 390, 780, 0, 100, 0, 0 },
	{ "iPad Pro upright", 1024, 1366, 0, 78, 0, 20 },
}
if process.args[1] then
	local UIArt = load("src/shared/Config/UIArt")
	for _, group in { UIArt.Icons, UIArt.Kit } do
		for name, picture in group do
			picture.id = name -- stands in for the number
		end
	end
end
local film = {}
local longest = { ok = true, stars = 2, total = 1234, levelsGained = 0, level = 50, maxed = "Get Strength to level 50 too, then rebirth to go higher." }
local levelled = { ok = true, stars = 3, total = 128, levelsGained = 1, level = 13 }
for n, s in SCREENS do
	local name, x, y = s[1], s[2], s[3]
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25) -- Components.computeScale
	C.currentScale = ui
	viewport = Vector2.new(x - s[4] - s[6], y - s[5] - s[7])
	camera.ViewportSize = Vector2.new(x, y)
	local level = LevelBar.new("speed")
	level.lower()
	local reply = if n % 4 < 2 then longest else levelled
	local close = TrainingUI.result("speed", "The rooster wins this one", "12 tumbles, 12 of 24 corn, 10 last-moment jumps", reply, function() end, function() end)
	local root = playerGui.TrainingResult.Root
	local card = root.Card
	local scale = card:FindFirstChildOfClass("UIScale").Scale
	-- In points of the glass, from the top left of the part that is free.
	local wide, high = card.Size.X.Offset * scale * ui, card.Size.Y.Offset * scale * ui
	local left, boardTop = card.Position.X.Offset * ui - wide / 2, card.Position.Y.Offset * ui - high / 2
	local right, bottom = left + wide, boardTop + high
	local top = boardTop + card.Body.Sign.Position.Y.Offset * scale * ui
	local h = viewport.Y / ui
	local dock = DockLayout.touch(h, 4, LevelBars.HEIGHT)
	local dockRight = (DockLayout.LEFT + DockLayout.BUTTON * dock.scale) * ui
	local rebirthLeft = viewport.X - (DockLayout.EDGE + DockLayout.BUTTON * DockLayout.RIGHT_SCALE) * ui
	local bar = playerGui.TrainingLevel.Root.LevelBar
	local barTop = viewport.Y + (bar.Position.Y.Offset - bar.Size.Y.Offset) * ui
	local small = math.min(x, y) <= 500 -- Roblox's own rule for the size of its jump button
	local jumpLeft, jumpTop = viewport.X - (if small then 95 else 170), viewport.Y - (if small then 90 else 210)
	local why = nil
	local function need(yes: boolean, what: string)
		why = why or if yes then nil else what
	end
	need(left >= 0 and right <= viewport.X and top >= 0, "off the screen")
	need(bottom <= barTop - 3, "over the level bar")
	need(left >= dockRight, "over the dock")
	need(right <= rebirthLeft, "over Rebirth or Shop")
	need(right <= jumpLeft or bottom <= jumpTop, "over the jump button")
	local least = math.min(card.Body.Note.TextSize, card.Body.Line.TextSize) * scale * ui
	need(least >= (if x < 350 then 11.5 else 13), "too small to read")
	need(card.Body.Done.Size.Y.Offset * scale * ui >= 32, "buttons too low")
	check(name, why == nil, string.format("%s%.0fx%.0f, smallest text %.1f, scale %.2f", if why then why .. ": " else "", wide, high, least, scale))
	if process.args[1] then
		local tree = dump(root)
		for _, child in dump(playerGui.TrainingLevel.Root).children do
			table.insert(tree.children, child)
		end
		film[name] = { width = x, height = y, left = s[4], top = s[5], right = s[6], bottom = s[7], scale = ui, tree = { children = { tree } } }
	end
	close()
	level.destroy()

	close = TrainingUI.signUp(if n % 2 == 0 then "speed" else "strength", {
		tier = 2,
		coins = if n % 4 < 2 then 1e9 else 0,
		boost = 1,
		maxed = if n % 4 < 2 then longest.maxed else nil,
		auto = n % 4 < 2,
		onStart = function() end,
		onUpgrade = function() end,
		onAuto = function() end,
		onClose = function() end,
		onCycle = if n % 3 == 0 then function() end else nil,
	})
	root = playerGui.TrainingSignUp.Root
	card = root.Card
	scale = card:FindFirstChildOfClass("UIScale").Scale
	wide, high = card.Size.X.Offset * scale * ui, card.Size.Y.Offset * scale * ui
	left, top = card.Position.X.Offset * ui - wide / 2, card.Position.Y.Offset * ui - high / 2 + card.Body.Sign.Position.Y.Offset * scale * ui
	bottom = card.Position.Y.Offset * ui + high / 2
	least = card.Body.How.TextSize * scale * ui
	why = nil
	need(left >= 0 and left + wide <= viewport.X and top >= 0 and bottom <= viewport.Y, "off the screen")
	need(least >= (if math.min(x, y) <= 320 then 10 else 11.5), "too small to read")
	check(name .. ": before a round", why == nil, string.format("%s%.0fx%.0f, smallest text %.1f, scale %.2f", if why then why .. ": " else "", wide, high, least, scale))
	if process.args[1] then
		film[name .. " before"] = { width = x, height = y, left = s[4], top = s[5], right = s[6], bottom = s[7], scale = ui, tree = { children = { dump(root) } } }
	end
	close()
end

-- Every bull and rooster.
local Themes = load("src/shared/Training/RaceThemes")
for tier, look in load("src/shared/Training/BullModels").LOOKS do
	table.clear(aimed)
	load("src/client/Training/Faces").portrait(playerGui, "strength", tier, {}):Destroy()
	local bull = aimed[1]
	check(string.format("face of bull %d", tier), bull.spot ~= nil and bull.spot.Y > 4 and bull.spot.Z < -3.5 and bull.height > 3 and bull.height < 4.5, look.model)
end
-- (World 2's wear tall things on their heads, so theirs show more.)
for tier, theme in Themes do
	table.clear(aimed)
	load("src/client/Training/Faces").portrait(playerGui, "speed", tier, {}):Destroy()
	local bird = aimed[1]
	check(string.format("face of rooster %d", tier), bird.name == theme.chicken and bird.spot ~= nil and bird.spot.Z < 0 and bird.height < 1.35, bird.name)
end

-- A computer.
services.UserInputService.TouchEnabled = false
C.currentScale = 1
viewport = Vector2.new(1920, 1022)
local close = TrainingUI.result("speed", "You beat the rooster!", "No tumbles", levelled, function() end, function() end)
local card = playerGui.TrainingResult.Root.Card
film.computer = { width = 1920, height = 1022, left = 0, top = 0, right = 0, bottom = 0, scale = 1, tree = { children = { dump(playerGui.TrainingResult.Root) } } }
check("computer", card.Size == roblox.UDim2.fromOffset(460, 344) and card:FindFirstChildOfClass("UIScale").Scale == 1)
close()
close = TrainingUI.signUp("speed", { tier = 17, coins = 0, boost = 45, auto = false, onStart = function() end, onUpgrade = function() end, onAuto = function() end, onClose = function() end })
film["computer before"] = { width = 1920, height = 1022, left = 0, top = 0, right = 0, bottom = 0, scale = 1, tree = { children = { dump(playerGui.TrainingSignUp.Root) } } }
close()

check("no problems", #problems == 0, table.concat(problems, "; "))
if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", film))
end
if failed > 0 then
	error(failed .. " failed")
end
