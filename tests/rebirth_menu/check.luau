-- The rebirth menu on every screen (RebirthMenu.luau, RebirthLayout.luau).
--   lune run tests/rebirth_menu/check.luau
--   lune run tests/rebirth_menu/check.luau out.json   also writes the screens, to be drawn as tests/build_screen/draw.js does
-- It stays on the screen, nothing in it lies over anything else or over the frame, its text is large
-- enough to read, and the button asks twice. A computer keeps the layout it had.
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
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function(self, name)
	return signal(self, "." .. name)
end)
local viewport = Vector2.new(1280, 720)
roblox.implementProperty("GuiBase2d", "TestSize", function()
	return viewport
end)

local problems, changed, asked = {}, {}, {}
local playerGui = Instance.new("Folder")
local camera = {
	ViewportSize = viewport,
	GetPropertyChangedSignal = function()
		return { Connect = function() return { Disconnect = function() end } end }
	end,
}
local level = { level = 42, limit = 100, xp = 340, needed = 900 }
local State = {
	current = {
		levels = { speed = level, strength = level },
		rebirth = { count = 1, ready = false, reason = "Reach level 100 in Speed and Strength to rebirth." },
		landTier = 3,
		barnTier = 3,
		animals = table.create(123, 1),
	},
	Changed = { Connect = function(_, f)
		table.insert(changed, f)
		return { Disconnect = function()
			table.remove(changed, table.find(changed, f))
		end }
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
local stubs = {
	["src/client/Context"] = { playerGui = playerGui },
	["src/client/State"] = State,
	["src/client/Net"] = { call = function(name)
		table.insert(asked, name)
		return { ok = true }
	end },
	["src/client/UI/Viewport"] = { cancelGroup = function() end, setGroupActive = function() end },
	["src/client/UI/Stall"] = {},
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

local C = load("src/client/UI/Components")
local Window = load("src/client/UI/Window")
local RebirthMenu = load("src/client/UI/RebirthMenu")
local RebirthLayout = load("src/client/UI/RebirthLayout")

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
-- Nothing here works out sizes or tells a button's label of its new text, so do that before drawing.
local function picture()
	local root = playerGui.FV_Windows.Root
	local window = root.Window
	local room, most = Window.room(), window:FindFirstChildOfClass("UISizeConstraint").MaxSize
	window.Size = roblox.UDim2.fromOffset(math.min(room.X, most.X), math.min(room.Y, most.Y))
	for _, d in root:GetDescendants() do
		if d:IsA("TextButton") and d:FindFirstChild("Text") then
			d:FindFirstChild("Text").Text = d.Text
		end
	end
	return { children = { dump(root) } }
end
local function names(look): { [string]: any }
	return { poster = look.poster, lost = look.lost, kept = look.kept, speed = look.speed, strength = look.strength, status = look.status, buttons = if look.buttonsAt == roblox.Enum.HorizontalAlignment.Right then { x = look.buttons.x + look.buttons.w - look.goWidth, y = look.buttons.y, w = look.goWidth, h = look.buttons.h } else look.buttons }
end
for _, s in SCREENS do
	local name, x, y = s[1], s[2], s[3]
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25) -- Components.computeScale
	C.currentScale = ui
	viewport = Vector2.new(x - s[4] - s[6], y - s[5] - s[7])
	camera.ViewportSize = Vector2.new(x, y)
	local room = Window.room()
	local look = RebirthLayout.of(room.X, room.Y)
	local why = nil
	local function need(yes: boolean, what: string)
		why = why or if yes then nil else what
	end
	need(look.width <= room.X + 0.01 and look.height <= room.Y + 0.01, "larger than the screen")
	local wide, high = look.width / look.scale, look.height / look.scale
	local boxes = names(look)
	for a, one in boxes do
		need(one.x >= 0 and one.x + one.w <= wide + 0.01 and one.y >= 79 and one.y + one.h <= high - 25, a .. " over the frame")
		for b, two in boxes do
			need(a == b or one.x + one.w <= two.x or two.x + two.w <= one.x or one.y + one.h <= two.y or two.y + two.h <= one.y, a .. " over " .. b)
		end
	end
	need(look.rowTop + 3 * look.rowStep + look.rowHeight <= look.poster.h - 4, "the farm's row over the edge of its paper")
	need(look.listTop + look.listLines + 4 * 22.5 <= look.kept.h - 4, "the lines of what you keep over the edge")
	need(look.listTop + look.listLines + 2 * 22.5 <= look.lost.h - 4, "the lines of what starts over, over the edge")
	need(look.buttonsAt ~= roblox.Enum.HorizontalAlignment.Right or look.status.x + look.statusAsking <= look.buttons.x + look.buttons.w - look.cancelWidth - look.goWidth - 14, "the question under the buttons")
	need(look.cancelWidth + look.goWidth + 14 <= look.buttons.w, "the two buttons too wide")
	local least = 17 * look.scale * ui
	need(least >= (if math.min(x, y) <= 320 then 8.5 else 9.3), "too small to read")
	RebirthMenu.open()
	need(Window.current ~= nil and playerGui.FV_Windows:FindFirstChild("Poster", true) ~= nil, "didn't open")
	check(name, why == nil, string.format("%s%s, smallest text %.1f", if why then why .. ": " else "", look.name, least))
	film[name] = { width = x, height = y, left = s[4], top = s[5], right = s[6], bottom = s[7], scale = ui, tree = picture() }
	Window.close()
end

-- A computer: as it was before phones had their own.
services.UserInputService.TouchEnabled = false
local old = RebirthLayout.of(1286, 653)
local function same(one, x: number, y: number, w: number, h: number): boolean
	return one.x == x and one.y == y and one.w == w and one.h == h
end
check(
	"a computer keeps its layout",
	old.width == 920 and old.height == 590 and old.scale == 1 and same(old.poster, 38, 84, 500, 268) and same(old.lost, 552, 84, 330, 100) and same(old.kept, 552, 196, 330, 156) and same(old.speed, 38, 364, 415, 66) and same(old.strength, 467, 364, 415, 66) and same(old.status, 38, 462, 844, 30) and same(old.buttons, 0, 494, 920, 62)
)

-- Ready, on the smallest phone: it asks first.
local function press(name: string)
	for _, d in playerGui.FV_Windows:GetDescendants() do
		if d:IsA("GuiButton") and d:FindFirstAncestor("Buttons") and (d.Name == name or d.Parent.Name == name) then
			fire(d, "Activated")
			return
		end
	end
	error("no button " .. name)
end
State.current.rebirth = { count = 1, ready = true }
level.level = 100
for _, s in { { "ready on a small phone", 568, 320 }, { "ready upright", 390, 780 }, { "ready on a computer", 1366, 768 } } do
	local x, y = s[2], s[3]
	C.currentScale = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25)
	viewport = Vector2.new(x, y - 58)
	table.clear(asked)
	RebirthMenu.open()
	press("Rebirth")
	local first = #asked
	film[s[1]] = { width = x, height = y, left = 0, top = 58, right = 0, bottom = 0, scale = C.currentScale, tree = picture() }
	press("Rebirth")
	check(s[1] .. ": asks, then does it", first == 0 and asked[1] == "Rebirth" and Window.current == nil)
end

-- Turned over while it is open.
C.currentScale = 0.55
viewport = Vector2.new(390, 680)
RebirthMenu.open()
local before = Window.current
viewport = Vector2.new(780, 332)
fire(playerGui.FV_Windows.Root, ".TestSize")
fire(playerGui.FV_Windows.Root, ".AbsoluteSize")
check("turned over: the other layout", Window.current ~= nil and Window.current ~= before)
Window.close()

check("no problems", #problems == 0, table.concat(problems, "; "))
if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", film))
end
if failed > 0 then
	error(failed .. " failed")
end
