-- The rooster race on a touch screen (TrainingUI.raceBar and Input.swipe).
--   lune run tests/race_pads/check.luau
--   lune run tests/race_pads/check.luau out.json   also writes the screens, to be drawn as tests/build_screen/draw.js does
-- 1. On every phone and tablet, both ways up, the arrows and JUMP are on the screen, under the
--    thumbs, large enough, and clear of Auto, Leave, the level bar and each other.
-- 2. Swipes: what counts as one, how soon, and that a swipe and a button never both act.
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

local problems, changed = {}, {}
local playerGui = Instance.new("Folder")
local camera = {
	ViewportSize = viewport,
	GetPropertyChangedSignal = function()
		return { Connect = function() return { Disconnect = function() end } end }
	end,
}
local State = {
	current = { levels = { speed = { level = 175, limit = 175, xp = 0, needed = 900 } }, rebirth = { ready = false } },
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
	["src/client/Training/Faces"] = {},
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
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

local C = load("src/client/UI/Components")
local TrainingUI = load("src/client/Training/TrainingUI")
local LevelBar = load("src/client/Training/LevelBar")
local DockLayout = load("src/client/UI/DockLayout")
local Input = load("src/client/Training/Input")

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

---------------------------------------------------------------------------
-- 1. The buttons: name, size of the screen, and what the top bar, the notch and the
--    home bar take from its left, top, right and bottom
---------------------------------------------------------------------------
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
	{ "iPad Pro upright", 1024, 1366, 0, 78, 0, 20 },
}
type Box = { x0: number, y0: number, x1: number, y1: number }
local film = {}
for _, s in SCREENS do
	local name, x, y = s[1], s[2], s[3]
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25) -- Components.computeScale
	C.currentScale = ui
	viewport = Vector2.new(x - s[4] - s[6], y - s[5] - s[7])
	camera.ViewportSize = Vector2.new(x, y)
	local bar = TrainingUI.raceBar("Clucky")
	local overlay = TrainingUI.overlay("speed", false, function() end, function() end)
	local level = LevelBar.new("speed")
	bar.update(0.4, 0.3, 700)
	bar.streak(128, 0.4)
	-- In points of the glass, from the top left of the part that is free.
	local function box(inst): Box
		local w, h = inst.Size.X.Offset * ui, inst.Size.Y.Offset * ui
		local left = viewport.X * inst.Position.X.Scale + inst.Position.X.Offset * ui - inst.AnchorPoint.X * w
		local top = viewport.Y * inst.Position.Y.Scale + inst.Position.Y.Offset * ui - inst.AnchorPoint.Y * h
		return { x0 = left, y0 = top, x1 = left + w, y1 = top + h }
	end
	local pads = { box(bar.left), box(bar.right), box(bar.jump) }
	local others = { box(playerGui.TrainingLevel.Root.LevelBar) }
	for _, child in overlay.root:GetChildren() do
		if child:IsA("TextButton") and child.Text ~= "" then
			table.insert(others, box(child))
		end
	end
	local ok, why = #others == 3, "Auto, Leave or the level bar is missing"
	local function need(yes: boolean, what: string)
		if ok and not yes then
			ok, why = false, what
		end
	end
	-- "LEVEL UP!" is on the screen, clear of the buttons, the race's bar and the words in the middle.
	local up = playerGui.TrainingLevel.Root.LevelUp
	local k = up:FindFirstChildOfClass("UIScale").Scale
	local w, h = up.Size.X.Offset * k * ui, up.Size.Y.Offset * k * ui
	local cx, cy = viewport.X * up.Position.X.Scale + up.Position.X.Offset * ui, viewport.Y * up.Position.Y.Scale + up.Position.Y.Offset * ui
	local words: Box = { x0 = cx - w / 2, y0 = cy - h / 2, x1 = cx + w / 2, y1 = cy + h / 2 }
	need(words.x0 >= 5 and words.x1 <= viewport.X - 5, "LEVEL UP! is off the screen")
	need(w >= 130, "LEVEL UP! is too small")
	local function strip(wide: number, y0: number, y1: number): Box
		return { x0 = viewport.X / 2 - wide * ui / 2, y0 = y0, x1 = viewport.X / 2 + wide * ui / 2, y1 = y1 }
	end
	-- Maxed out: "NO XP!" is on the screen, under the race's bar, and clear of what you press
	-- and of the sign by the Rebirth button.
	local nag = playerGui.TrainingLevel.Root.NoXp
	local nk = nag:FindFirstChildOfClass("UIScale").Scale
	local plate: Box = box(nag)
	local half = (plate.x1 - plate.x0) / 2
	plate = { x0 = plate.x0 + half * (1 - nk), x1 = plate.x1 - half * (1 - nk), y0 = plate.y0, y1 = plate.y0 + (plate.y1 - plate.y0) * nk }
	need(nk >= 0.8, "NO XP! is too small")
	need(nag.Visible, "NO XP! doesn't show")
	need(plate.x0 >= 5 and plate.x1 <= viewport.X - 5 and plate.y0 >= 124 * ui, "NO XP! is off the screen or over the race's bar")
	local wide, tall = viewport.X / ui, viewport.Y / ui
	local signScale = DockLayout.rebirthSignScale(wide, tall) * 1.1 -- as it hops
	local signRight = wide - DockLayout.RIGHT_CLEAR
	local signTop = DockLayout.rebirthSignAt(true, wide, tall, ui) - DockLayout.SIGN_HEIGHT * signScale / 2
	need(plate.x1 <= (signRight - DockLayout.SIGN_WIDTH * signScale) * ui or plate.y1 <= signTop * ui, "NO XP! is over the sign")
	for _, o in { pads[1], pads[2], pads[3], others[1], others[2], others[3] } do
		need(plate.x1 <= o.x0 or o.x1 <= plate.x0 or plate.y1 <= o.y0, "NO XP! is over a button")
	end
	for what, o in { ["the race's bar"] = strip(560, 0, 124 * ui), ["TOO TALL! GO AROUND!"] = strip(600, viewport.Y * 0.3 - 24 * ui, viewport.Y * 0.3 + 24 * ui), Left = pads[1], Right = pads[2], Jump = pads[3] } do
		need(words.x1 <= o.x0 or o.x1 <= words.x0 or words.y1 <= o.y0 or o.y1 <= words.y0, "LEVEL UP! is over " .. what)
	end
	-- The hot streak: on the screen, beside who is ahead and above NO XP!
	local track = bar.root:FindFirstChild("Streak", true).Parent
	local function inBar(inst, scale: number): Box
		local w, h = inst.Size.X.Offset * scale, inst.Size.Y.Offset * scale
		local left = (viewport.X / ui - 560) / 2 + 560 * inst.Position.X.Scale + inst.Position.X.Offset - inst.AnchorPoint.X * w
		local y0 = 60 + inst.Position.Y.Offset - inst.AnchorPoint.Y * h
		return { x0 = left * ui, y0 = y0 * ui, x1 = (left + w) * ui, y1 = (y0 + h) * ui }
	end
	local row, extra = track:FindFirstChild("Streak"), track:FindFirstChild("ExtraXp")
	local counted, more = inBar(row, row:FindFirstChildOfClass("UIScale").Scale), inBar(extra, 1)
	need(row.Flame.Visible and row.Count.Text == "128" and extra.Text == "+40% XP", "the hot streak doesn't show")
	need(counted.x0 >= 2 and more.x1 - 20 * ui <= viewport.X, "the hot streak is off the screen")
	need(counted.y1 <= plate.y0 and more.y1 <= plate.y0, "the hot streak is under NO XP!")
	for i, p in pads do
		need(p.x0 >= 5 and p.x1 <= viewport.X - 5 and p.y0 >= 0 and p.y1 <= viewport.Y, "off the screen")
		need(p.x1 - p.x0 >= 60 and p.y1 - p.y0 >= 80, "too small")
		for j, o in pads do
			need(j <= i or p.x1 + 5 <= o.x0 or o.x1 + 5 <= p.x0, "touch each other")
		end
		for _, o in others do
			need(p.x1 + 3 <= o.x0 or o.x1 + 3 <= p.x0 or p.y1 + 3 <= o.y0 or o.y1 + 3 <= p.y0, "over Auto, Leave or the level bar")
		end
		local up = y - s[7] - s[5] - (p.y0 + p.y1) / 2
		need(up >= 60 and up <= 220, "not where a thumb rests")
	end
	local jump = pads[3]
	need((jump.x1 - jump.x0) * (jump.y1 - jump.y0) >= 2 * 170 * 110 * ui * ui, "JUMP is not twice what it was")
	check(name, ok, if ok then string.format("arrows %.0fx%.0f, jump %.0fx%.0f, %.0f up", pads[1].x1 - pads[1].x0, pads[1].y1 - pads[1].y0, jump.x1 - jump.x0, jump.y1 - jump.y0, viewport.Y - jump.y1) else why)
	if process.args[1] then
		local tree = dump(bar.root)
		for _, more in { overlay.root, playerGui.TrainingLevel.Root } do
			for _, child in dump(more).children do
				table.insert(tree.children, child)
			end
		end
		film[name] = { width = x, height = y, left = s[4], top = s[5], right = s[6], bottom = s[7], scale = ui, tree = { children = { tree } } }
	end
	bar.destroy()
	overlay.destroy()
	level.destroy()
end

---------------------------------------------------------------------------
-- 2. Swipes
---------------------------------------------------------------------------
local heard = {}
local button = Instance.new("TextButton")
Input.hold(button, function(down)
	if down then
		table.insert(heard, "button")
	end
end)
local stop = Input.swipe(function(way)
	table.insert(heard, way)
end)
local Touch, State_ = roblox.Enum.UserInputType.Touch, roblox.Enum.UserInputState
local function finger(x: number, y: number, processed: boolean?)
	local input = { UserInputType = Touch, UserInputState = State_.Begin, Position = Vector2.new(x, y) }
	fire(touches, "TouchStarted", input, processed == true)
	return {
		input = input,
		to = function(nx: number, ny: number)
			input.UserInputState, input.Position = State_.Change, Vector2.new(nx, ny)
			fire(touches, "TouchMoved", input)
		end,
		up = function(state)
			input.UserInputState = state or State_.End
			fire(touches, "TouchEnded", input)
		end,
	}
end
local function expect(name: string, wanted: string)
	local got = table.concat(heard, " ")
	check(name, got == wanted, got)
	table.clear(heard)
end
for way, by in { left = { -1, 0.3 }, right = { 1, -0.3 }, up = { 0.3, -1 }, down = { -0.3, 1 } } do
	local f = finger(200, 200)
	f.to(200 + by[1] * 10, 200 + by[2] * 10)
	expect(way .. ": not yet at 10 pixels", "")
	f.to(200 + by[1] * 20, 200 + by[2] * 20)
	expect(way .. ": at 20 pixels, before the finger lets go", way)
	for i = 30, 200, 10 do
		f.to(200 + by[1] * i, 200 + by[2] * i)
	end
	f.up()
	expect(way .. ": a long swipe counts once", "")
end
local f = finger(200, 200)
f.to(203, 196)
f.up()
expect("a tap is no swipe", "")
f = finger(200, 200)
f.input.Position = Vector2.new(260, 200)
f.up()
expect("a flick that is over at once", "right")
f = finger(200, 200)
f.to(240, 200)
f.to(225, 195)
f.up()
expect("the finger springs back a little", "right")
f = finger(200, 200)
f.to(240, 200)
f.to(240, 150)
f.to(190, 150)
f.up()
expect("right, up and left without letting go", "right up left")
local g = finger(100, 200)
f = finger(400, 200)
g.to(60, 200)
f.to(400, 150)
g.up()
f.up()
expect("two fingers at once", "left up")
f = finger(200, 200)
f.to(230, 200)
fire(button, "InputBegan", f.input)
fire(button, "InputEnded", f.input)
f.up()
expect("a swipe over a button doesn't press it", "right")
local press = { UserInputType = Touch, UserInputState = State_.Begin, Position = Vector2.new(200, -1) }
fire(button, "InputBegan", press)
fire(touches, "TouchStarted", press, true)
press.Position = Vector2.new(300, 0)
fire(touches, "TouchMoved", press)
fire(button, "InputEnded", press)
fire(touches, "TouchEnded", press)
expect("a press that slides is no swipe", "button")
f = finger(200, 200, true)
f.to(260, 200)
f.up()
expect("a touch on Roblox's own menu is no swipe", "")
f = finger(-1, 200, true)
f.to(50, 200)
f.up()
expect("where the thumbstick was, it still counts", "right")
f = finger(200, 200)
f.input.Position = Vector2.new(260, 200)
f.up(State_.Cancel)
expect("a touch the phone took away", "")
stop()
f = finger(200, 200)
f.to(260, 200)
f.up()
expect("nothing after the race", "")
check("no warnings", #problems == 0, table.concat(problems, "; "))
if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", film))
end
if failed > 0 then
	error(failed .. " failed")
end
