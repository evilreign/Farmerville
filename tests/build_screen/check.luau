-- Build mode's screen (src/client/Build/BuildUI.luau and BuildLayout.luau).
--   lune run tests/build_screen/check.luau
--   lune run tests/build_screen/check.luau out.json   also writes the screens for tests/build_screen/draw.js
-- 1. On every screen the board stays on it, wide enough to use, and clear of the dock,
--    the hotbar and the jump button.
-- 2. The real screen builds without an error, and its tabs, slots, keys and buttons
--    show what belongs to each mode.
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
			return { Disconnect = function() end }
		end,
	}
end
local function fire(inst, name: string)
	for _, f in handlers[idOf(inst) .. "/" .. name] or {} do
		f()
	end
end
for class, names in { GuiObject = { "MouseEnter", "MouseLeave", "InputBegan" }, GuiButton = { "Activated", "MouseButton1Down", "MouseButton1Up" }, TextBox = { "Focused", "FocusLost" }, Instance = { "Destroying" } } do
	for _, name in names do
		roblox.implementProperty(class, name, function(self)
			return signal(self, name)
		end)
	end
end
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function(self, name)
	return signal(self, "." .. name)
end)
local viewport = Vector2.new(1280, 720)
local released = 0
roblox.implementMethod("TextBox", "ReleaseFocus", function()
	released += 1
end)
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
	current = { inventory = {} },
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
local services = {
	GuiService = { GetGuiInset = function()
		return Vector2.new(0, 58)
	end },
	ReplicatedStorage = { FindFirstChild = function(_, name)
		return if name == "Shared" then node("src/shared") else nil
	end },
	TweenService = { Create = function(_, inst, _, props)
		return { Play = function()
			for k, v in props do
				(inst :: any)[k] = v
			end
		end }
	end },
}
local stubs = {
	["src/client/Context"] = { playerGui = playerGui },
	["src/client/State"] = State,
	["src/shared/AnimalNav"] = {}, -- not needed for the catalog
	["src/client/UI/Viewport"] = {
		create = function(parent, _, o)
			local vp = Instance.new("ViewportFrame")
			vp.BackgroundTransparency = 1
			vp.Size, vp.Position, vp.ZIndex = o.Size, o.Position, o.ZIndex
			vp.Parent = parent
			return vp
		end,
		cancelGroup = function() end,
	},
	["src/client/UI/LevelBars"] = { HEIGHT = 58 * 2 + 7 },
	["src/client/UI/Notifications"] = { setTop = function() end },
	["src/client/UI/KeyPictures"] = { HEIGHT = 128 },
	["src/client/UI/AnimalRow"] = { HEIGHT = 158 },
	["src/client/UI/PickRow"] = { HEIGHT = 216 },
	["src/client/UI/ItemCard"] = {
		CATEGORY_NAMES = {},
		accentFor = function()
			return roblox.Color3.fromRGB(176, 136, 88)
		end,
	},
}
local env = {
	game = setmetatable({ GetService = function(_, name)
		return services[name] or {}
	end }, {}),
	workspace = { CurrentCamera = camera, GetPropertyChangedSignal = camera.GetPropertyChangedSignal },
	task = { delay = function(_, f)
		f()
	end, spawn = function(f)
		f()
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
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

local Layout = load("src/client/Build/BuildLayout")
local Dock = load("src/client/UI/DockLayout")
local UIArt = load("src/shared/Config/UIArt")
local C = load("src/client/UI/Components")
local BuildUI = load("src/client/Build/BuildUI")
local Catalog = load("src/shared/Config/Catalog")

---------------------------------------------------------------------------
-- 1. Where the board goes: name, size of the screen, what the top bar takes, touch
---------------------------------------------------------------------------
local SCREENS = {
	{ "iPhone SE (1st)", 568, 320, 58, true },
	{ "small Android", 640, 360, 58, true },
	{ "iPhone SE", 667, 375, 58, true },
	{ "iPhone 14", 844, 390, 79, true },
	{ "wide Android", 915, 412, 58, true },
	{ "iPhone Pro Max", 932, 430, 79, true },
	{ "iPhone 14 upright", 390, 844, 100, true },
	{ "iPad mini", 1024, 768, 58, true },
	{ "iPad mini upright", 768, 1024, 58, true },
	{ "iPad Pro", 1366, 1024, 78, true },
	{ "small laptop", 1280, 720, 58, false },
	{ "laptop", 1440, 900, 58, false },
	{ "full HD", 1920, 1080, 58, false },
}
local function scaleOf(x: number, y: number): number
	return math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25) -- Components.computeScale
end
for _, s in SCREENS do
	local x, y, touch = s[2], s[3], s[5]
	local ui = scaleOf(x, y)
	local w, h = x / ui, (y - s[4]) / ui
	local l = Layout.place(w, h, ui, touch)
	local right, top = l.left + l.width, h - l.bottom - Layout.HEIGHT - Layout.TABS
	local ok = l.left >= 0 and right <= w and l.width >= 560 and top > 0
	if touch then
		local jump = if math.min(x, y) <= 500 then { 95, 90 } else { 170, 210 }
		local dock = Dock.touch(h, 4, 58 * 2 + 7)
		local dockRight, dockBottom = Dock.LEFT + Dock.BUTTON * dock.scale, dock.top + Dock.length(4) * dock.scale
		ok = ok and (right <= w - jump[1] / ui or l.bottom >= jump[2] / ui) -- the jump button
			and (l.left >= dockRight or top >= dockBottom)
			and l.controls >= jump[2] / ui
			and l.controls + 276 <= h -- turn, cancel and place stay on the screen, and three rows for a fence
			and (l.controls >= l.bottom + Layout.HEIGHT + Layout.TABS or right <= w - 16 - 236 or l.bottom + Layout.HEIGHT <= l.controls)
	else
		ok = ok and l.bottom * ui >= 70 -- the hotbar
	end
	if touch and x > y then
		-- The lesson's note stays clear of the buttons at the edge, and wide enough to read.
		for _, wide in { 236, 180 } do
			local limit = w - 16 - wide - 20
			local note = Dock.note(true, w, h, 58 * 2 + 7, limit)
			ok = ok and note.middle + note.width / 2 <= limit + 1e-6 and note.width >= 280
		end
	end
	check(s[1], ok, string.format("board %.0f to %.0f of %.0f, top %.0f of %.0f", l.left, right, w, top, h))
end

-- The tutorial's arrow at a button: clear of the note above it, on the screen, and as big as it can be.
do
	local Hint = load("src/client/UI/ButtonHint")
	local bad = nil
	for _, height in { 476, 604, 760, 1352 } do
		for clear = 0, 190, 10 do
			for top = 100, height - 60, 7 do
				local bottom = top + 50
				local side, big = Hint.place(top, bottom, height, clear)
				local far = if side < 0 then top - 222 * big else bottom + 222 * big -- at the end of its bounce
				if clear > 0 and height > 500 and top > clear + 60 and (if side < 0 then far < clear else far > height) then
					bad = bad or string.format("height %d, note to %d, button at %d: %d %.2f", height, clear, top, side, big)
				end
			end
		end
	end
	check("the arrow stays clear of the note", bad == nil, bad)
	local side, big = Hint.place(350, 440, 476, 185) -- Snap on the smallest phone
	check("also on the smallest phone", side == -1 and 350 - 222 * big >= 185 and big > 0.7, big)
end

---------------------------------------------------------------------------
-- 2. The real screen
---------------------------------------------------------------------------
if process.args[1] then
	-- Pictures that aren't uploaded yet have no id. Their name stands in for it.
	for _, group in { UIArt.Icons, UIArt.Kit } do
		for name, picture in group do
			picture.id = name
		end
	end
end
local names = {
	fence_t2 = "Fence",
	trough_wooden = "Trough",
	feedtrough_wooden = "Trough",
	land_path_cobble = "Path",
	path_brick = "Path",
	land_flower_bed = "Garden",
	land_hedge = "Garden",
	land_planter = "Garden",
	deco_gnome = "Decor",
	deco_flowerpot = "Decor",
	deco_lamp_post = "Decor",
}
for id in names do
	State.current.inventory[id] = 1 + #id % 9
end

local function find(root, name: string)
	return root:FindFirstChild(name, true)
end
local heard = {}
local function hear(name: string)
	return function(...)
		table.insert(heard, table.concat({ name, ... }, " "))
	end
end
local function open(x: number, y: number, taken: number, touch: boolean)
	C.currentScale = scaleOf(x, y)
	viewport = Vector2.new(x, y - taken)
	camera.ViewportSize = Vector2.new(x, y)
	return BuildUI.create({ snap = true, touch = touch, onSelectTool = hear("select"), onPickItem = hear("pick"), onSnap = hear("snap"), onCurves = hear("curves"), onExit = hear("exit"), onTurn = hear("turn"), onConfirm = hear("confirm"), onCancel = hear("cancel") })
end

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
	for _, key in { "Size", "Position", "AnchorPoint", "BackgroundColor3", "BackgroundTransparency", "Visible", "ZIndex", "LayoutOrder", "AutomaticSize", "Text", "TextSize", "TextColor3", "TextXAlignment", "TextYAlignment", "ClipsDescendants", "TextTruncate", "TextWrapped", "LineHeight", "TextTransparency", "FontFace", "Image", "ImageColor3", "ImageRectSize", "ScaleType", "SliceCenter", "SliceScale", "TileSize", "CornerRadius", "Color", "Thickness", "Enabled", "Rotation", "Scale", "Padding", "FillDirection", "HorizontalAlignment", "VerticalAlignment", "PaddingTop", "PaddingRight", "PaddingBottom", "PaddingLeft", "CellSize", "CellPadding" } do
		put(key)
	end
	if inst:IsA("TextBox") and inst.Text == "" then
		out.Text, out.TextColor3 = inst.PlaceholderText, { math.round(inst.PlaceholderColor3.R * 255), math.round(inst.PlaceholderColor3.G * 255), math.round(inst.PlaceholderColor3.B * 255) }
	end
	for _, child in inst:GetChildren() do
		table.insert(out.children, dump(child))
	end
	return out
end

local film = {}
local first = "trough_wooden"
for _, s in { { "computer", 1280, 720, 58, false, "select" }, { "computer_placing", 1280, 720, 58, false, "place" }, { "phone", 844, 390, 0, true, "select" }, { "small_phone_placing", 568, 320, 0, true, "place" }, { "phone_fence", 844, 390, 0, true, "select" }, { "phone_placing", 844, 390, 0, true, "place" }, { "computer_search", 1280, 720, 58, false, "select" }, { "phone_search", 844, 390, 0, true, "select" }, { "computer_paths", 1280, 720, 58, false, "select" }, { "phone_paths", 844, 390, 0, true, "select" }, { "console", 1920, 1080, 58, false, "select" }, { "console_fence", 1920, 1080, 58, false, "select" }, { "console_placing", 1920, 1080, 58, false, "place" } } do
	local ui = open(s[2], s[3], s[4], s[5])
	local pad = string.find(s[1], "^console") ~= nil
	ui:setPad(pad)
	ui:setMode(s[6], if s[6] == "place" then first else nil)
	if string.find(s[1], "_paths$") then
		ui:setCurves(true)
		fire(find(find(ui.gui, "Tabs"), "Path"), "Activated")
	end
	if s[1] == "phone_fence" or s[1] == "console_fence" then
		local list = {}
		for i, a in { { "Move", "Move" }, { "Move all", "Move" }, { "Turn", "Turn" }, { "Store", "Store" }, { "Sure? 24", "Store" }, { "No gate", "Fence" } } do
			list[i] = { text = a[1], icon = UIArt.Icons[a[2]], emoji = "", fn = hear(""), key = ({ "RT", "LT", "RB", "Y", "R3", "X" })[i], style = if i == 5 then "danger" else nil }
		end
		ui:setActions(list, pad)
	end
	if not pad and (s[6] ~= "select" or s[1] == "phone_fence") then
		-- With the lesson's note (Tutorial/BuildLesson.luau).
		services.UserInputService = { TouchEnabled = s[5], KeyboardEnabled = not s[5] }
		loaded["src/client/UI/TutorialCard"] = nil
		local Card = load("src/client/UI/TutorialCard")
		ui:setHelpShown(true)
		local panel = if s[1] == "phone_fence" then 236 else 180
		Card.show({ step = "10 of 13", text = if s[1] == "phone_fence" then "Press Gate" else "Drag it with your finger", detail = if s[1] == "phone_fence" then "It puts a gate in the fence." else "Use a second finger to look around.", onClose = function() end, right = if s[5] then s[2] / C.currentScale - 16 - panel - 20 else nil })
		local screen = playerGui:FindFirstChild("FV_Tutorial")
		find(screen, "Note").Parent = ui.root
		screen:Destroy()
	end
	if string.find(s[1], "_search$") then
		local box = find(find(ui.gui, "Search"), "Box")
		box.Text = "trough"
		fire(box, ".Text")
	end
	film[s[1]] = { width = s[2], height = s[3], top = s[4], scale = C.currentScale, tree = dump(ui.gui) }
	if string.find(s[1], "_paths$") then
		fire(find(find(ui.gui, "Tabs"), "All"), "Activated")
	end
	local touch, placing = s[5], s[6] == "place"
	check(s[1] .. ": turn and place buttons", find(ui.gui, "TouchControls").Visible == (touch and placing))
	check(s[1] .. ": one check mark", find(ui.gui, "Done").Visible == not (touch and placing))
	local keys = 0
	for _, child in find(ui.gui, "Keys"):GetChildren() do
		keys += if child:IsA("Frame") and child.Name ~= "Search" then 1 else 0
	end
	check(s[1] .. ": keys shown", keys == (if s[1] == "console" then 3 elseif s[1] == "console_placing" then 4 elseif touch then 0 elseif placing then 3 else 1), keys)
	ui:destroy()
end

local ui = open(1280, 720, 58, false)
local function shown(): number
	local n = 0
	for _, child in find(ui.gui, "Slots"):GetChildren() do
		n += if child:IsA("TextButton") and child.Visible then 1 else 0
	end
	return n
end
local all = 0
for _ in State.current.inventory do
	all += 1
end
check("every item has a slot", shown() == all and all >= 8, all)
for _, group in { "Fence", "Trough", "Path", "Garden", "Decor" } do
	local count = 0
	for _, g in names do
		count += if g == group then 1 else 0
	end
	fire(find(find(ui.gui, "Tabs"), group), "Activated")
	check("tab " .. group, count > 0 and shown() == count, shown())
end
-- The search: through every kind of item, whichever tab was open.
do
	local box, tabs = find(find(ui.gui, "Search"), "Box"), find(ui.gui, "Tabs")
	local function type(text: string)
		box.Text = text
		fire(box, ".Text")
	end
	check("the search is there", find(ui.gui, "Search").Visible)
	type(" GNOME ")
	check("search: from another tab, capitals and spaces don't matter", shown() == 1 and find(ui.gui, "Slot_deco_gnome").Visible, shown())
	type("path")
	check("search: a kind of item", shown() == 2, shown())
	check("search: the next item is one it found", ui:nextItem(1) == "path_brick" or ui:nextItem(1) == "land_path_cobble")
	ui:refreshSlots()
	check("search: it stays when the inventory changes", shown() == 2)
	type("zzz")
	check("search: nothing fits", shown() == 0 and find(ui.gui, "Empty").Visible and ui:nextItem(1) == nil)
	fire(find(tabs, "Garden"), "Activated")
	check("search: a tab ends it", box.Text == "" and shown() == 3 and not find(ui.gui, "Empty").Visible, shown())
	type("gnome")
	fire(find(find(ui.gui, "Search"), "Clear"), "Activated")
	fire(box, ".Text")
	check("search: the cross shows everything", shown() == all, shown())
	type("gnome")
	ui:showAll()
	check("search: showAll ends it", box.Text == "" and shown() == all)
	type("gnome")
	ui:setPad(true)
	check("search: not on a gamepad", not find(ui.gui, "Search").Visible and shown() == all)
	ui:setPad(false)
	for _, s in SCREENS do
		if s[5] then
			local phone = open(s[2], s[3], s[4], true)
			local function room(): number
				local bar = find(phone.gui, "Search")
				local wide = if bar.Visible then bar.Size.X.Offset + 7 else 0
				for _, name in { "Tabs", "Keys" } do
					for _, child in find(phone.gui, name):GetChildren() do
						wide += if child:IsA("GuiButton") and child.Visible then child.Size.X.Offset + 7 else 0
					end
				end
				return phone.boardWidth - 28 - (wide - 7)
			end
			local free = room()
			local there = find(phone.gui, "Search").Visible
			phone:setMode("place", "path_dirt")
			check("search on " .. s[1], there and free >= 0 and room() >= 0, find(phone.gui, "Search").Size.X.Offset)
			phone:destroy()
		end
	end
	released = 0
	local other = open(1280, 720, 58, false)
	other:destroy()
	check("search: closing build mode lets go of the keyboard", released > 0)
	open(1280, 720, 58, false):destroy()
	C.currentScale, viewport = scaleOf(1280, 720), Vector2.new(1280, 662)
	fire(find(tabs, "Decor"), "Activated")
end
-- The switch for round paths: with the paths, on a computer beside Snap, on a touch screen over the board.
do
	local function curves()
		return find(ui.gui, "Curves")
	end
	check("no switch for round paths at the decorations", not curves().Visible)
	for _, touch in { false, true } do
		ui:setTouch(touch)
		fire(find(find(ui.gui, "Tabs"), "Path"), "Activated")
		heard = {}
		fire(curves(), "Activated")
		local slots, buttons = find(ui.gui, "Slots"), find(ui.gui, "Buttons")
		check((if touch then "touch" else "computer") .. ": the switch is with the paths", curves().Visible and curves().Parent.Name == (if touch then "Keys" else "Buttons") and heard[1] == "curves" and -slots.Size.X.Offset >= buttons.Size.X.Offset)
		fire(find(find(ui.gui, "Tabs"), "All"), "Activated")
		check("and not with everything", not curves().Visible)
		ui:setMode("place", "path_dirt")
		check("but while a path is placed", curves().Visible)
		ui:setMode("select", nil)
	end
	ui:setTouch(false)
end
fire(find(find(ui.gui, "Tabs"), "All"), "Activated")
local slot = find(ui.gui, "Slot_" .. first)
heard = {}
fire(slot, "Activated")
ui:setMode("place", first)
fire(slot, "Activated")
fire(find(ui.gui, "Snap"), "Activated")
fire(find(ui.gui, "TurnLeft"), "Activated")
fire(find(ui.gui, "TurnRight"), "Activated")
fire(find(ui.gui, "Cancel"), "Activated")
fire(find(ui.gui, "Confirm"), "Activated")
fire(find(ui.gui, "Done"), "Activated")
local said = table.concat(heard, ", ")
check("buttons", said == "pick " .. first .. ", select, snap, turn 1, turn -1, cancel, confirm, exit", said)
ui:setSnap(false)
check("snap says off", find(find(ui.gui, "Snap"), "Label").Text == "Snap off")
heard = {}
ui:setActions({ { text = "Move", icon = UIArt.Icons.Move, emoji = "", fn = hear("move") }, { text = "Store", icon = UIArt.Icons.Store, emoji = "", fn = hear("store") } })
local actions = find(ui.gui, "TouchActions")
fire(find(actions, "Move"), "Activated")
fire(find(actions, "Store"), "Activated")
check("touch: buttons for the selected item", actions.Visible and table.concat(heard, ", ") == "move, store")
-- One to five of them: the panel is filled from the bottom, nothing overlaps or sticks out.
for n = 1, 5 do
	local list = {}
	for i = 1, n do
		list[i] = { text = "B" .. i, icon = UIArt.Icons.Move, emoji = "", fn = hear("b") }
	end
	ui:setActions(list)
	local rows, first = {}, nil
	for _, b in actions:GetChildren() do
		local y = b.Position.Y.Offset
		rows[y] = rows[y] or {}
		table.insert(rows[y], b)
		first = if b.Name == "B1" then b else first
	end
	local ok, wide = true, actions.Size.X.Offset
	for y, row in rows do
		local sum = 12 * (#row - 1)
		for _, b in row do
			sum += b.Size.X.Offset
			ok = ok and b.Position.X.Offset - b.Size.X.Offset >= -wide and y - b.Size.Y.Offset >= -actions.Size.Y.Offset
		end
		ok = ok and sum == wide
	end
	check("touch: " .. n .. " buttons fill their rows", ok and first.Position.X.Offset == 0 and first.Position.Y.Offset == 0)
end
ui:setActions(nil)
check("and they go away", not actions.Visible and find(actions, "Move") == nil)
ui:setMode("fence", "x")
check("no turning while drawing a fence", not find(ui.gui, "TurnLeft").Visible)
State.current.inventory = {}
for _, f in changed do
	pcall(f)
end
ui:refreshSlots()
check("nothing to place", shown() == 0 and find(ui.gui, "Empty").Visible)
ui:destroy()
check("closed", #playerGui:GetChildren() == 0)
check("no warnings", #problems == 0, table.concat(problems, "; "))

if process.args[1] then
	-- What stands over a trough that is selected (BuildMode's showActionBar).
	-- On a touch screen they are in the corner.
	local bar = Instance.new("Frame")
	bar.BackgroundTransparency = 1
	bar.Size = roblox.UDim2.fromOffset(256, 92)
	load("src/client/UI/Theme").list(bar, roblox.Enum.FillDirection.Horizontal, 6, roblox.Enum.HorizontalAlignment.Center, roblox.Enum.VerticalAlignment.Center)
	for i, word in { "Move", "Turn", "Store" } do
		BuildUI.tile({ Name = word, icon = UIArt.Icons[word], emoji = "", text = word, Size = Vector2.new(76, 76), LayoutOrder = i, Parent = bar })
	end
	film.bar = dump(bar)
	fs.writeFile(process.args[1], serde.encode("json", film))
end
if failed > 0 then
	error(failed .. " failed")
end
