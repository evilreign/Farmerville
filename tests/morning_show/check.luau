-- The show when the morning bonus starts (src/client/UI/MorningShow.luau, MorningBonus.luau).
--   lune run tests/morning_show/check.luau
--   lune run tests/morning_show/check.luau out.json   also writes moments of it, for tests/build_screen/draw.js
-- It comes once a morning, waits for room, makes way for a minigame, and flies into its sign.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local Instance, Vector2, Color3, UDim2 = roblox.Instance, roblox.Vector2, roblox.Color3, roblox.UDim2

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- The parts of Roblox that it uses. Time only passes when a check says so.
---------------------------------------------------------------------------
local nothing = { Connect = function()
	return { Disconnect = function() end }
end }
for class, names in { GuiObject = { "MouseEnter", "MouseLeave" }, GuiButton = { "Activated" }, Instance = { "Destroying" } } do
	for _, name in names do
		roblox.implementProperty(class, name, function()
			return nothing
		end)
	end
end
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function()
	return nothing
end)
local viewport = Vector2.new(1280, 720)
local SIGN_AT, SIGN_SIZE = Vector2.new(1000, 640), Vector2.new(120, 56)
roblox.implementProperty("GuiBase2d", "TestSize", function(self)
	return if self.Name == "MorningBonus" then SIGN_SIZE else viewport
end)
roblox.implementProperty("GuiBase2d", "TestPosition", function(self)
	return if self.Name == "MorningBonus" then SIGN_AT else Vector2.zero
end)
local crows: { any } = {}
roblox.implementMethod("Sound", "Play", function(self)
	table.insert(crows, self)
end)

local now, delayed, tweens = 0, {}, {}
local beat: (number) -> ()
local function mix(a: any, b: any, share: number): any
	return if type(a) == "number" then a + (b - a) * share else a:Lerp(b, share)
end
local function pass(seconds: number)
	local till = now + seconds
	while now < till - 1e-6 do
		now += 0.05
		beat(0.05)
		for i = #tweens, 1, -1 do
			local t = tweens[i]
			local x = math.clamp((now - t.from) / t.time, 0, 1)
			for key, to in t.goal do
				pcall(function() -- Roblox doesn't mind one that is gone; Lune does
					t.inst[key] = if x == 1 then to else mix(t.start[key], to, 1 - (1 - x) ^ 2)
				end)
			end
			if x == 1 then
				table.remove(tweens, i)
			end
		end
		local all = delayed
		delayed = {}
		for _, d in all do
			if d.at <= now + 1e-6 then
				d.f()
			else
				table.insert(delayed, d)
			end
		end
	end
end
local function delay(seconds: number, f: () -> ())
	table.insert(delayed, { at = now + seconds, f = f })
end

local node
node = function(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, name)
			if name == "Parent" then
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
local playerGui, soundService = Instance.new("Folder"), Instance.new("Folder")
local calm, phone, settings = false, 0, {}
local camera = { ViewportSize = viewport, GetPropertyChangedSignal = function()
	return nothing
end }
local services: any = {
	ReplicatedStorage = { FindFirstChild = function(_, name)
		return node("src/" .. string.lower(name))
	end },
	RunService = { Heartbeat = { Connect = function(_, f)
		beat = f
	end } },
	UserInputService = { TouchEnabled = false, KeyboardEnabled = true },
	SoundService = soundService,
	Debris = { AddItem = function(_, inst, seconds)
		delay(seconds, function()
			pcall(inst.Destroy, inst)
		end)
	end },
	TeleportService = {
		SetTeleportSetting = function(_, key, value)
			settings[key] = value
		end,
		GetTeleportSetting = function(_, key)
			return settings[key]
		end,
	},
	TweenService = { Create = function(_, inst, time, goal)
		return { Play = function()
			local start = {}
			for key in goal do
				start[key] = inst[key]
			end
			table.insert(tweens, { inst = inst, from = now, time = time, goal = goal, start = start })
		end }
	end },
}
local SUNRISE = 2400 * 5
local serverFrom = SUNRISE - 1 -- the server's time when `now` was 0
local stubs: any = {
	["src/client/Context"] = { playerGui = playerGui },
	["src/client/UI/Bubble"] = { create = function(opts) -- the words on pointing: tests/menus
		return { frame = opts.Parent and Instance.new("Frame") }
	end },
	["src/client/SoundMix"] = { effect = function() end },
	["src/client/PhoneMode"] = { level = function()
		return phone
	end },
	["src/client/Training/Motion"] = { isOff = function()
		return calm
	end },
}
local env: any = {
	game = { GetService = function(_, name)
		return services[name] or {}
	end },
	workspace = { CurrentCamera = camera, GetPropertyChangedSignal = camera.GetPropertyChangedSignal, GetServerTimeNow = function()
		return serverFrom + now
	end },
	task = { delay = delay },
	TweenInfo = { new = function(time)
		return time
	end },
}
for name, value in roblox do
	env[name] = env[name] or value
end
local loaded: any = {}
local function load(path: string): any
	if stubs[path] then
		return stubs[path]
	elseif loaded[path] == nil then
		local own = table.clone(env)
		own.script = node(path)
		own.require = function(at)
			return load(at.path)
		end
		-- Lune knows these two, but nothing here works them out.
		local source = string.gsub(string.gsub(fs.readFile(path .. ".luau"), "%.AbsoluteSize", ".TestSize"), "%.AbsolutePosition", ".TestPosition")
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

local function dump(inst: any): any
	local out: any = { class = inst.ClassName, name = inst.Name, children = {} }
	for _, key in { "Size", "Position", "AnchorPoint", "BackgroundColor3", "BackgroundTransparency", "Visible", "ZIndex", "LayoutOrder", "AutomaticSize", "Text", "TextSize", "TextColor3", "TextXAlignment", "TextYAlignment", "TextWrapped", "LineHeight", "TextTransparency", "FontFace", "Image", "ImageColor3", "ImageTransparency", "ImageRectSize", "ScaleType", "SliceCenter", "SliceScale", "CornerRadius", "Color", "Thickness", "Transparency", "Enabled", "Rotation", "Scale", "Padding", "FillDirection", "HorizontalAlignment", "VerticalAlignment", "PaddingTop", "PaddingRight", "PaddingBottom", "PaddingLeft" } do
		local ok, v = pcall(function()
			return inst[key]
		end)
		if not ok or v == nil then
			continue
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
		elseif t == "Font" then
			v = v.Family .. " " .. v.Weight.Name
		elseif t == "ColorSequence" then
			local points = {}
			for _, p in v.Keypoints do
				table.insert(points, { p.Time, p.Value.R * 255, p.Value.G * 255, p.Value.B * 255 })
			end
			v = points
		elseif t ~= "string" and t ~= "number" and t ~= "boolean" then
			continue
		end
		out[key] = v
	end
	for _, child in inst:GetChildren() do
		table.insert(out.children, dump(child))
	end
	return out
end

local C, Show = load("src/client/UI/Components"), load("src/client/UI/MorningShow")
local film: any = {}
local function picture(name: string)
	local roots = {}
	for _, gui in { "FV_MorningBonus", "FV_MorningShow" } do
		table.insert(roots, dump(playerGui[gui].Root))
	end
	film[name] = { width = viewport.X, height = viewport.Y, top = 0, scale = C.currentScale, tree = { children = roots } }
end
local function shown(): any
	return playerGui:FindFirstChild("FV_MorningShow")
end
local function stage(): any
	return shown().Root.Stage
end

---------------------------------------------------------------------------
local free, room, events = true, true, {}
load("src/client/UI/MorningBonus").start(function()
	return free
end, function()
	return room
end, function(on)
	table.insert(events, on)
end)
local sign = playerGui.FV_MorningBonus.Root.MorningBonus
local function at(seconds: number) -- after the sunrise of this day
	serverFrom = SUNRISE + seconds - now
end

check("nothing at night", not sign.Visible and shown() == nil)
pass(1.5)
check("at sunrise the show starts", sign.Visible and shown() ~= nil and #events == 1 and events[1] == true)
check("the rooster crows once, and only that part of the file", #crows == 1 and crows[1].PlaybackRegionsEnabled and crows[1].PlaybackRegion.Min > 27 and crows[1].PlaybackRegion.Max < 31)
pass(0.25)
if shown() then
	picture("pc_1_burst")
end
pass(0.75)
picture("pc_2_words")
check("it says what you get", stage().Title.Text == "EARLY BIRD!" and stage().Line.Text == "Items come 2x as fast!" and stage().Title.Visible and stage().Line.Visible)
check("nothing in it takes a click", (function()
	for _, d in shown():GetDescendants() do
		if d:IsA("GuiButton") or (d:IsA("GuiObject") and d.Active) then
			return false
		end
	end
	return true
end)())
pass(1.9)
picture("pc_3_flies")
local last
for _ = 1, 40 do
	if not shown() then
		break
	end
	last = stage().Position
	pass(0.05)
end
local middle = (SIGN_AT + SIGN_SIZE / 2) / C.currentScale
check("it flies to the sign", shown() == nil and math.abs(last.X.Offset - middle.X) < 40 and math.abs(last.Y.Offset - middle.Y) < 40, last)
check("which jumps as it lands", sign:FindFirstChildOfClass("UIScale").Scale > 1.1 and events[2] == false)
pass(1)
check("and is its own size again", sign:FindFirstChildOfClass("UIScale").Scale == 1)
pass(20)
check("not twice in one morning", shown() == nil and #events == 2 and #crows == 1)
check("all of it is cleaned up", #soundService:GetChildren() == 0)

SUNRISE += 2400
room = false
at(5)
pass(20)
check("the next morning it waits while a window is open", sign.Visible and shown() == nil)
room = true
pass(0.5)
check("and comes after that", shown() ~= nil)
free = false
pass(0.5)
check("a minigame gets the screen at once", shown() == nil and not sign.Visible and events[#events] == false)
free = true
pass(6)
check("and it doesn't start over", shown() == nil and #events == 4)

SUNRISE += 2400
at(170)
pass(3)
check("not for the last seconds of the bonus", sign.Visible and shown() == nil)

SUNRISE += 2400
calm = true
at(5)
pass(1)
local still = stage().Position
check("reduce motion: no rays, no stars", stage():FindFirstChild("Rays") == nil and stage():FindFirstChild("Spark") == nil)
check("reduce motion: it has faded in", stage().Title.TextTransparency == 0 and stage().Title.Visible)
pass(1.5)
check("reduce motion: and stays where it is", stage().Position == still)
pass(2)
check("reduce motion: then it goes", shown() == nil)
calm = false

for _, s in { { "phone", 844, 390 }, { "phone_upright", 390, 844 } } do
	viewport = Vector2.new(s[2], s[3])
	SIGN_AT = viewport - Vector2.new(190, 150)
	camera.ViewportSize = viewport
	C.currentScale = 0.55
	phone = 1
	SUNRISE += 2400
	at(5)
	pass(1.5)
	local root = shown().Root
	root.UIScale.Scale = 0.55
	root.Size = UDim2.fromScale(1 / 0.55, 1 / 0.55)
	local low = (stage().Position.Y.Scale * s[3]) / 0.55 + stage().Line.Position.Y.Offset + 30
	check(s[1] .. ": the words fit", 560 < s[2] / 0.55 and low < s[3] / 0.55 * 0.65, low)
	picture(s[1] .. "_words")
	pass(6)
end

if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", film))
end
if failed > 0 then
	print(failed .. " failed")
	process.exit(1)
end
