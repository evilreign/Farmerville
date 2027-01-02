-- "Time to rebirth!": the sign during training and the screen after it (src/client/RebirthGuide.luau).
--   lune run tests/rebirth_sign/check.luau
--   lune run tests/rebirth_sign/check.luau out.json   also writes both, for tests/build_screen/draw.js
-- 1. On every screen the sign stays clear of the jump button, of the race's bar and of the bull's discs.
-- 2. It pops up in the middle of a round without ending it, stays from round to round on Auto, and
--    the full screen follows once. Its button leaves the round and opens the menu.
-- 3. The real sign and the real screen build without an error.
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
for class, names in { GuiObject = { "MouseEnter", "MouseLeave" }, GuiButton = { "Activated", "MouseButton1Down", "MouseButton1Up" }, Instance = { "Destroying" } } do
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

local problems = {}
local playerGui = Instance.new("Folder")
local camera = {
	ViewportSize = viewport,
	GetPropertyChangedSignal = function()
		return { Connect = function() end }
	end,
}

-- Time that only passes when a check says so.
local now, sleeping = 0, {}
local function resume(thread, ...)
	local ok, wait = coroutine.resume(thread, ...)
	if not ok then
		table.insert(problems, wait)
	elseif coroutine.status(thread) ~= "dead" then
		table.insert(sleeping, { thread = thread, from = now, at = now + (wait or 0.02) })
	end
end
local clock = {
	spawn = function(f, ...)
		resume(coroutine.create(f), ...)
	end,
	delay = function() end,
	wait = function(seconds)
		return coroutine.yield(seconds)
	end,
}
local function pass(seconds: number)
	local till = now + seconds
	while now < till do
		now += 0.05
		local all = sleeping
		sleeping = {}
		for _, s in all do
			if s.at <= now then
				resume(s.thread, now - s.from)
			else
				table.insert(sleeping, s)
			end
		end
	end
end

---------------------------------------------------------------------------
-- The game around it
---------------------------------------------------------------------------
local listeners = {}
local State = {
	current = { landTier = 1, barnTier = 1, rebirth = { count = 0, ready = false }, levels = { speed = { level = 1, limit = 50 }, strength = { level = 1, limit = 50 } } },
	Changed = { Connect = function(_, f)
		table.insert(listeners, f)
	end },
}
local function setReady(on: boolean)
	State.current.rebirth.ready = on
	for _, f in listeners do
		f()
	end
end
local training = { playing = false, card = false, left = 0 }
local opened, alert = {}, false
local Window = {
	current = nil :: any,
	isOpen = function()
		return false
	end,
	open = function(def)
		table.insert(opened, def)
	end,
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
	["src/client/UI/Window"] = Window,
	["src/client/UI/Hud"] = { setRebirthAlert = function(on)
		alert = on
	end },
	["src/client/UI/Notifications"] = { show = function() end },
	["src/client/UI/NamingScreen"] = { isOpen = function()
		return false
	end },
	["src/client/UI/RebirthMenu"] = { open = function()
		table.insert(opened, { name = "Rebirth" })
	end },
	["src/client/Build/BuildMode"] = { active = false },
	["src/client/Build/MapMode"] = { active = false },
	["src/client/Chase/Controller"] = { isBusy = function()
		return false
	end },
	["src/client/Training/Controller"] = {
		isPlaying = function()
			return training.playing
		end,
		training = function()
			return if training.playing then "speed" else nil
		end,
		isActive = function()
			return training.playing or training.card
		end,
		leave = function()
			training.left += 1
			clock.wait(0.5) -- a round takes a moment to end
			training.playing, training.card = false, false
		end,
	},
}
local env = {
	game = { GetService = function(_, name)
		return services[name] or {}
	end },
	workspace = { CurrentCamera = camera, GetPropertyChangedSignal = camera.GetPropertyChangedSignal },
	task = clock,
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
local Dock = load("src/client/UI/DockLayout")
local C = load("src/client/UI/Components")
local UIArt = load("src/shared/Config/UIArt")
local function scaleOf(x: number, y: number): number
	return math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25) -- Components.computeScale
end

---------------------------------------------------------------------------
-- 1. Where the sign goes: name, size of the screen, what the top bar takes, touch
---------------------------------------------------------------------------
local SCREENS = {
	{ "iPhone SE (1st)", 568, 320, 58, true },
	{ "small Android", 640, 360, 58, true },
	{ "iPhone SE", 667, 375, 58, true },
	{ "iPhone 14", 844, 390, 79, true },
	{ "wide Android", 915, 412, 58, true },
	{ "iPhone 14 upright", 390, 844, 100, true },
	{ "iPad mini", 1024, 768, 58, true },
	{ "iPad mini upright", 768, 1024, 58, true },
	{ "iPad Pro", 1366, 1024, 78, true },
	{ "small laptop", 1280, 720, 58, false },
	{ "full HD", 1920, 1080, 58, false },
}
for _, s in SCREENS do
	local x, y = s[2], s[3]
	local ui = scaleOf(x, y)
	local w, h = x / ui, (y - s[4]) / ui
	local scale = Dock.rebirthSignScale(w, h)
	local wide, tall = Dock.SIGN_WIDTH * scale, Dock.SIGN_HEIGHT * scale
	local left, top = w - Dock.RIGHT_CLEAR - wide, Dock.rebirthSignAt(s[5], w, h, ui) - tall / 2
	local areaScale = math.clamp(h / 760, 0.93, 1.2) -- the bull's discs: BullUI
	local discs = w / 2 + (1.5 * 132 + 48) * areaScale
	local discsTop = h - (if w >= 1100 then 48 else 140) - 380 * areaScale
	local ok = left >= 0
		and (not s[5] or tall * ui >= (if x < 600 then 38 else 40)) -- big enough for a thumb
		and top >= 125 -- the race's bar and place
		and (not s[5] or top + tall <= h - 46 - 110 - 6) -- the race's JUMP
		and (left >= discs or top + tall <= discsTop or h < 500) -- on the smallest phones it may touch the outer discs' path
	check(s[1], ok, string.format("%.0f to %.0f of %.0f wide, %.0f to %.0f of %.0f high, discs to %.0f, scale %.2f", left, left + wide, w, top, top + tall, h, discs, scale))
end

---------------------------------------------------------------------------
-- 2. When it shows
---------------------------------------------------------------------------
local player = Instance.new("Folder")
local Guide = load("src/client/RebirthGuide")
local function sign()
	return playerGui:FindFirstChild("FV_RebirthSign")
end
local function names(): string
	local out = {}
	for _, def in opened do
		table.insert(out, def.name)
	end
	return table.concat(out, " ")
end
Guide.start(player)
pass(10)
check("nothing before it is time", not sign() and names() == "" and not alert)

local function begin()
	training.playing, training.card, training.left = true, false, 0
	player:SetAttribute("InMinigame", true)
	table.clear(opened)
end
local function finish()
	training.playing = false
	player:SetAttribute("InMinigame", false)
end
begin()
pass(5)
setReady(true)
check("in a round it pops up at once", sign() ~= nil and alert)
pass(60)
check("the round goes on, and on Auto the sign stays", sign() ~= nil and training.playing and training.left == 0 and names() == "")
finish()
training.card = true
pass(1)
check("the round is over: the sign goes, the screen waits for the result", not sign() and names() == "")
training.card = false
pass(5)
check("then the full screen, once", names() == "RebirthReady", names())
pass(60)
check("and not again", names() == "RebirthReady" and not sign(), names())
setReady(false)
check("no mark after the rebirth", not alert)

begin()
setReady(true)
setReady(false)
finish()
pass(1)
setReady(true)
pass(5)
begin()
pass(1)
check("after \"Later\" the sign is back in the next round", sign() ~= nil and names() == "")
finish()
pass(5)
check("and goes with it, without the full screen again", not sign() and names() == "", names())
setReady(false)

local function title(): string
	return sign():FindFirstChild("Title", true).Text
end
begin()
State.current.levels.speed.level = 50
setReady(false)
check("only this stat maxed out: the sign says to train the other", sign() ~= nil and title() == "Speed is maxed!", sign() and title())
clock.spawn(fire, sign():FindFirstChild("Go", true), "Activated")
pass(3)
player:SetAttribute("InMinigame", false)
check("its button leaves the round, and opens nothing", training.left == 1 and not sign() and names() == "", names())
begin()
pass(1)
State.current.levels.strength.level = 50
setReady(true)
check("both maxed out: the same sign turns to rebirth", title() == "Time to rebirth!", title())
finish()
pass(1)
State.current.levels.speed.level, State.current.levels.strength.level = 1, 50
setReady(false)
begin()
pass(1)
check("the other one maxed out: no sign", not sign())
finish()
pass(1)

begin()
setReady(true)
clock.spawn(fire, sign():FindFirstChild("Go", true), "Activated")
pass(3)
player:SetAttribute("InMinigame", false)
pass(10)
check("its button leaves the round and opens the menu, nothing else", training.left == 1 and names() == "Rebirth" and not sign(), names())
setReady(false)

table.clear(opened)
setReady(true)
pass(5)
check("outside training the full screen comes by itself", names() == "RebirthReady" and not sign(), names())
setReady(false)
begin()
setReady(true)
setReady(false)
pass(1)
finish()
pass(10)
check("no longer possible: the sign goes and nothing opens", not sign() and names() == "", names())

---------------------------------------------------------------------------
-- 3. The real thing
---------------------------------------------------------------------------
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

if process.args[1] then
	for _, group in { UIArt.Icons, UIArt.Kit } do
		for name, picture in group do
			picture.id = name
		end
	end
end
stubs["src/client/UI/RebirthMenu"].open = function() end
local film = {}
local Sign, Ready = load("src/client/UI/RebirthSign"), load("src/client/UI/RebirthReady")
for _, s in { { "computer", 1280, 720, 58 }, { "phone", 844, 390, 0 }, { "phone_small", 667, 375, 0 } } do
	C.currentScale = scaleOf(s[2], s[3])
	viewport = Vector2.new(s[2], s[3] - s[4])
	camera.ViewportSize = Vector2.new(s[2], s[3])
	local shown = Sign.show(function() end)
	film[s[1]] = { width = s[2], height = s[3], top = s[4], scale = C.currentScale, tree = dump(sign()) }
	shown.hide()
	local train = Sign.show(function() end, "strength")
	film[s[1] .. "_train"] = { width = s[2], height = s[3], top = s[4], scale = C.currentScale, tree = dump(sign()) }
	train.hide()

	table.clear(opened)
	Ready.open()
	local def = opened[1]
	local gui, root = C.screen("Screen", 1)
	local most = (s[3] - s[4]) / C.currentScale * 0.92
	check(s[1] .. ": the full screen fits", def.height <= most, string.format("%d of %.0f", def.height, most))
	local content = C.frame({ Name = "Window", AnchorPoint = Vector2.new(0.5, 0.5), Position = roblox.UDim2.fromScale(0.5, 0.5), Size = roblox.UDim2.fromOffset(def.width, def.height), Parent = root })
	def.build({ content = content, close = function() end })
	film[s[1] .. "_screen"] = { width = s[2], height = s[3], top = s[4], scale = C.currentScale, tree = dump(gui) }
end
check("no problems", #problems == 0, table.concat(problems, "; "))
if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", film))
end
if failed > 0 then
	error(failed .. " failed")
end
