-- The items that turn in the menus get smooth edges: how many copies each is drawn with, how often
-- they turn, and that the copies go again. Runs the real src/client/UI/Viewport.luau.
--   lune run tests/smooth_items/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Instance, Vector2, Vector3, CFrame = roblox.Instance, roblox.Vector2, roblox.Vector3, roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

roblox.implementProperty("GuiBase2d", "TestSize", function()
	return Vector2.new(200, 130)
end)
local scrolled = 0 -- how far the page with many pictures is
roblox.implementProperty("GuiBase2d", "TestPosition", function(self)
	local row = string.match(self.Name, "^Row(%d+)$")
	return if row then Vector2.new(0, tonumber(row) * 30 - scrolled) else Vector2.zero
end)
roblox.implementMethod("Model", "PivotTo", function() end)
roblox.implementMethod("Model", "GetBoundingBox", function()
	return CFrame.new(), Vector3.one * 4
end)

local level, step = 0, nil
local speeds: { number } = {}
local fakes = {
	Theme = {},
	PhoneMode = {
		level = function()
			return level
		end,
	},
	DecorClips = {
		play = function(model)
			return if model:GetAttribute("Idle") then { Length = 1, TimePosition = 0, AdjustSpeed = function(_, speed)
				speeds[#speeds + 1] = speed
			end } else nil
		end,
	},
}
local node: any
node = setmetatable({}, {
	__index = function(_, name)
		return fakes[name] or node
	end,
})
local env = {
	script = node,
	require = function(what)
		return what
	end,
	game = {
		GetService = function()
			return { RenderStepped = {
				Connect = function(_, f)
					step = f
				end,
			} }
		end,
	},
}
for _, name in { "Instance", "Vector2", "Vector3", "CFrame", "Color3", "ColorSequence", "ColorSequenceKeypoint", "UDim2", "Enum" } do
	env[name] = (roblox :: any)[name]
end
-- Lune knows the real names, but not what they are.
local source = fs.readFile("src/client/UI/Viewport.luau"):gsub("AbsoluteSize", "TestSize"):gsub("AbsolutePosition", "TestPosition")
local Viewport = luau.load(source, { debugName = "Viewport", environment = env })()

local gui = Instance.new("ScreenGui")
gui.Enabled = true
local function show(idle: string?, still: boolean?)
	return Viewport.create(gui, function()
		local model = Instance.new("Model")
		Instance.new("Part").Parent = model
		if idle then
			Instance.new("AnimationController").Parent = model
			model:SetAttribute("Idle", idle)
		end
		return model
	end, { group = "shop", spin = not still })
end
local function copies(vp): number
	local n = 0
	for _, d in vp:GetChildren() do
		n += if d.Name == "Smooth" then 1 else 0
	end
	return n
end
local function run(frames: number)
	for _ = 1, frames do
		step(1 / 60)
	end
end
local function eye(vp): any
	return vp:FindFirstChildOfClass("Camera").CFrame
end
-- In how many of 60 frames the picture is drawn again.
local function turns(vp): number
	local n, last = 0, eye(vp)
	for _ = 1, 60 do
		step(1 / 60)
		if eye(vp) ~= last then
			n, last = n + 1, eye(vp)
		end
	end
	return n
end

local bag, crate = show(), show("Crate_Idle")
Viewport.setGroupActive("shop", true)
run(1)
check("one item a frame gets its copies", copies(bag) + copies(crate) == 3, copies(bag) + copies(crate))
run(5)
check("computer: an item is drawn four times", copies(bag) == 3, copies(bag) + 1)
check("computer: so is one that plays a clip", copies(crate) == 3, copies(crate) + 1)
check("computer: it turns in every frame", turns(bag) == 60)

level = 1
run(5)
check("phone: an item is drawn three times", copies(bag) == 2, copies(bag) + 1)
check("phone: so is one with a clip", copies(crate) == 2, copies(crate) + 1)
check("phone: its clip stands still in all three", #speeds == 3 and speeds[1] == 0 and speeds[2] == 0 and speeds[3] == 0)
local n = turns(bag)
check("phone: it turns 20 times a second", math.abs(n - 20) <= 1, n)
check("phone: no more drawing than once in every frame", n * 3 <= 63, n * 3)
n = turns(crate)
check("phone: one with a clip turns 20 times a second too", math.abs(n - 20) <= 1, n)
local before = eye(bag).Position
run(60)
local after = eye(bag).Position
local angle = math.deg(math.acos(math.clamp(Vector3.new(before.X, 0, before.Z).Unit:Dot(Vector3.new(after.X, 0, after.Z).Unit), -1, 1)))
check("phone: it turns as fast as ever", math.abs(angle - 28) < 2, angle)

bag.ImageTransparency = 0.25
run(1)
check("a dark shape has no copies", copies(bag) == 0)
bag.ImageTransparency = 0
bag.Visible = false
run(5)
check("a hidden one has none either", copies(bag) == 0)
bag.Visible = true
run(5)
check("they come back", copies(bag) == 2)

for _, slow in { 2, 3 } do
	level = slow
	run(5)
	check(`slow phone, level {slow}: both are drawn three times`, copies(bag) == 2 and copies(crate) == 2)
	run(30)
	check(`slow phone, level {slow}: and then never again`, turns(bag) == 0 and turns(crate) == 0)
end

level = 0
run(5)
check("back on a computer: four times again, and it turns", copies(bag) == 3 and turns(bag) == 60)

local tab = show(nil, true) -- like the icons of the inventory's tabs
for on = 0, 3 do
	level = on
	run(8)
	check(`level {on}: a picture that never turns is smooth too`, copies(tab) == (if on == 0 then 3 else 2) and turns(tab) == 0)
end

-- A page with hundreds, such as the animal index: 130 high, a picture every 30 (and 130 high itself).
level = 0
local page = Instance.new("ScrollingFrame")
page.Parent = gui
local built = 0
local many = {}
for i = 1, 300 do
	many[i] = Viewport.create(page, function()
		built += 1
		local model = Instance.new("Model")
		Instance.new("Part").Parent = model
		Instance.new("AnimationController").Parent = model
		return model
	end, { group = "index", many = true, Name = "Row" .. i })
end
local function models(): number
	local m = 0
	for _, vp in many do
		m += if vp:FindFirstChildOfClass("WorldModel") then 1 else 0
	end
	return m
end
local function scrollTo(y: number)
	scrolled = y
	page.CanvasPosition = Vector2.new(0, y)
end
local function rest()
	local stop = os.clock() + 0.2
	while os.clock() < stop do
		step(1 / 60)
	end
end
run(5)
check("many: nothing is built while the window isn't open", built == 0, built)
Viewport.setGroupActive("index", true)
run(5)
check("many: only what is on screen or close to it is built", built >= 4 and built <= 7, built)
rest()
check("many: what you see is smooth", copies(many[1]) == 2 and copies(many[4]) == 2, copies(many[1]) + 1)
check("many: what is only close isn't drawn more than once", copies(many[6]) == 0)
n = turns(many[1])
check("many: on a computer they turn 20 times a second too", math.abs(n - 20) <= 1, n)
many[2].ImageTransparency = 0.25
n = turns(many[2])
check("many: so does a dark shape", math.abs(n - 20) <= 1 and copies(many[2]) == 0, n)
local drawn, lastEye = 0, eye(many[20])
for y = 1, 300 do
	scrollTo(y * 2)
	step(1 / 60)
	if eye(many[20]) ~= lastEye then
		drawn, lastEye = drawn + 1, eye(many[20])
	end
end
check("many: while it scrolls nothing turns or gets copies", drawn == 1 and copies(many[20]) == 0, drawn)
check("many: but what comes into view is there", many[20]:FindFirstChildOfClass("WorldModel") ~= nil)
rest()
check("many: it gets them when it rests", copies(many[20]) == 2)
check("many: and what is gone lost them", copies(many[1]) == 0)
for y = 600, 8900, 20 do
	scrollTo(y)
	step(1 / 60)
end
rest()
check("many: never more than about 60 models at once", models() <= 61 and built >= 250, models())
scrollTo(0)
run(10)
check("many: the first ones are made again", many[1]:FindFirstChildOfClass("WorldModel") ~= nil)
level = 2
rest()
run(30)
check("many: on a slow phone they stand still, a dark shape as well", turns(many[1]) == 0 and turns(many[2]) == 0)

print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
