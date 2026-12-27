-- Runs the real PrizeSpin and PrizeWheel, with stand-ins for what Lune hasn't got.
--   lune run tests/prize_wheel/check.luau
--   lune run tests/prize_wheel/check.luau film.json cow_milk:Big Big Gold   also writes every frame of one spin
-- 1. A spin only slows down, hangs between two posters and ends on the chosen one,
--    and the side it hangs on is no clue.
-- 2. For every size and finish, won or lost, the poster at the front is the good
--    that was given. The posters are a mix from the first frame, and none ever changes.
-- 3. The server's roll gives each kind as often as the wheel shows it.
-- 4. A row of animals is over soon, and nothing stays on the screen.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local CFrame, Vector3, Instance = roblox.CFrame, roblox.Vector3, roblox.Instance

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- A clock of our own
---------------------------------------------------------------------------
local FRAME = 1 / 60
local clock = 100
local sleeping = {}
local problems = {}
local function resume(co, ...)
	local ok, err = coroutine.resume(co, ...)
	if not ok then
		table.insert(problems, tostring(err))
	end
end
local fakeTask = {}
function fakeTask.spawn(f, ...)
	resume(coroutine.create(f), ...)
end
function fakeTask.wait(s)
	table.insert(sleeping, { at = clock + (s or 0), co = coroutine.running() })
	return coroutine.yield()
end
function fakeTask.delay(s, f)
	table.insert(sleeping, { at = clock + s, co = coroutine.create(f) })
end
local function step()
	clock += FRAME
	local due, rest = {}, {}
	for _, s in sleeping do
		table.insert(if s.at <= clock then due else rest, s)
	end
	sleeping = rest
	for _, s in due do
		resume(s.co, FRAME)
	end
end
local function runFor(seconds: number)
	for _ = 1, math.ceil(seconds / FRAME) do
		step()
	end
end

---------------------------------------------------------------------------
-- The parts of Roblox that the wheel uses
---------------------------------------------------------------------------
local function parts(model)
	local out = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(out, d)
		end
	end
	return out
end
-- Kept as attributes, which a clone takes along.
local function pivotOf(model)
	return model:GetAttribute("Pivot") or CFrame.new()
end
local function scaleOf(model)
	return model:GetAttribute("Scale") or 1
end
local function moveTo(self, to)
	if self:IsA("BasePart") then
		self.CFrame = to
		return
	end
	local by = to * pivotOf(self):Inverse()
	self:SetAttribute("Pivot", to)
	for _, d in self:GetDescendants() do
		if d:IsA("BasePart") then
			d.CFrame = by * d.CFrame
		elseif d:IsA("Model") then
			d:SetAttribute("Pivot", by * pivotOf(d))
		end
	end
end
roblox.implementMethod("PVInstance", "PivotTo", moveTo)
roblox.implementMethod("PVInstance", "GetPivot", pivotOf)
roblox.implementMethod("Model", "SetPivot", function(self, to)
	self:SetAttribute("Pivot", to)
end)
roblox.implementMethod("Model", "GetScale", scaleOf)
roblox.implementMethod("Model", "ScaleTo", function(self, to)
	local by, about = to / scaleOf(self), pivotOf(self).Position
	self:SetAttribute("Scale", to)
	for _, p in parts(self) do
		p.Size *= by
		p.CFrame = CFrame.new(about + (p.CFrame.Position - about) * by) * p.CFrame.Rotation
	end
end)
roblox.implementMethod("Model", "GetBoundingBox", function(self)
	local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
	for _, p in parts(self) do
		local c, h = p.CFrame, p.Size / 2
		local function reach(a)
			return math.abs(c.RightVector[a]) * h.X + math.abs(c.UpVector[a]) * h.Y + math.abs(c.LookVector[a]) * h.Z
		end
		local half = Vector3.new(reach("X"), reach("Y"), reach("Z"))
		lo, hi = lo:Min(p.CFrame.Position - half), hi:Max(p.CFrame.Position + half)
	end
	return CFrame.new((lo + hi) / 2), hi - lo
end)
local sounds = {}
roblox.implementMethod("Sound", "Play", function(self)
	local region = if self.PlaybackRegionsEnabled then self.PlaybackRegion else nil
	table.insert(sounds, { at = clock, id = self.SoundId, volume = self.Volume, speed = self.PlaybackSpeed, from = region and region.Min, to = region and region.Max })
end)

local function signal()
	return {
		Connect = function() end,
		Wait = function()
			return fakeTask.wait(0)
		end,
	}
end
local screen = Instance.new("Folder")
local storage = Instance.new("Folder")
local soundService = Instance.new("Folder")
local loading = 0.2
local services = {
	ReplicatedStorage = storage,
	SoundService = soundService,
	ContentProvider = {
		PreloadAsync = function()
			fakeTask.wait(loading)
		end,
	},
	RunService = { RenderStepped = signal(), Heartbeat = signal() },
	Debris = {
		AddItem = function(_, item, seconds)
			fakeTask.delay(seconds, function()
				pcall(item.Destroy, item)
			end)
		end,
	},
}

-- What the wheel only draws with. Everything it hands over is set on real instances,
-- so a misspelt property is an error here too.
local function make(className: string, props)
	local inst = Instance.new(className)
	for k, v in props or {} do
		if k ~= "Parent" then
			(inst :: any)[k] = v
		end
	end
	inst.Parent = props and props.Parent
	return inst
end
local function pill(text, bg, _fg, o)
	return make("Frame", { Name = o.Name or "Pill", BackgroundColor3 = bg, ZIndex = o.ZIndex or 1, LayoutOrder = o.LayoutOrder or 0, Parent = o.Parent }), text
end
local said = {}
local Theme = {
	tint = function(c)
		return c
	end,
	corner = function(parent)
		return make("UICorner", { Parent = parent })
	end,
	stroke = function(parent, color, thickness, transparency)
		return make("UIStroke", { Color = color, Thickness = thickness, Transparency = transparency, Parent = parent })
	end,
	list = function(parent)
		return make("UIListLayout", { Parent = parent })
	end,
	tween = function(inst, _, props)
		for k, v in props do
			(inst :: any)[k] = v
		end
	end,
}
local C = {
	frame = function(props)
		return make("Frame", props)
	end,
	screen = function(name)
		local gui = make("ScreenGui", { Name = name, Parent = screen })
		return gui, make("Frame", { Name = "Root", Parent = gui })
	end,
	glow = function(parent, _, props)
		local holder = make("Frame", { Name = "Glow", Parent = parent })
		for k, v in props do
			(holder :: any)[k] = v
		end
		make("Frame", { Parent = holder })
		return holder
	end,
	pill = function(text, bg, fg, o)
		table.insert(said, text)
		return (pill(text, bg, fg, o))
	end,
	woodPill = function(text, o)
		table.insert(said, text)
		return make("Frame", o and { Name = o.Name, Position = o.Position, Parent = o.Parent })
	end,
}
local AnimalCard = {
	CLASS_COLORS = {},
	finishBadge = function(id, o)
		table.insert(said, id)
		return (pill(id, roblox.Color3.new(), nil, o))
	end,
}
for class, color in { Big = { 44, 110, 176 }, Huge = { 124, 62, 176 }, Gigantic = { 255, 205, 80 } } do
	AnimalCard.CLASS_COLORS[class] = { roblox.Color3.fromRGB(table.unpack(color)), roblox.Color3.new() }
end

---------------------------------------------------------------------------
-- Loading the real files. A script is its path, and children are looked up by name.
---------------------------------------------------------------------------
local phone = 0
local stubs = {
	["src/client/UI/Theme"] = Theme,
	["src/client/UI/Components"] = C,
	["src/client/UI/AnimalCard"] = AnimalCard,
	["src/client/PhoneMode"] = {
		level = function()
			return phone
		end,
	},
	["src/shared/Chase/SoundIds"] = { PosterWheel = 1, StandoffSting = 2 },
	-- Only the models matter here; the finish is read from this mark.
	["src/shared/FinishLook"] = {
		goodAsset = function(asset)
			return asset
		end,
		good = function(model, _, finish)
			make("Folder", { Name = "Finish_" .. (finish or "None"), Parent = model })
		end,
	},
}
local loaded = {}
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
services.ReplicatedStorage = setmetatable({}, {
	__index = {
		FindFirstChild = function(_, name)
			return if name == "Shared" then node("src/shared") else nil
		end,
	},
})
local env = {
	game = {
		GetService = function(_, name)
			return services[name]
		end,
	},
	workspace = {},
	task = fakeTask,
	os = { clock = function()
		return clock
	end },
	warn = function(...)
		table.insert(problems, table.concat({ ... }, " "))
	end,
	Enum = roblox.Enum,
}
for name, value in roblox do
	env[name] = env[name] or value
end
local function load(path: string)
	if stubs[path] then
		return stubs[path]
	elseif loaded[path] == nil then
		local own = table.clone(env)
		own.script = node(path)
		own.require = function(at)
			return load(at.path)
		end
		-- Two things Lune can't do itself: a pivot of one's own, and setting a reference to nil.
		local source = string.gsub(fs.readFile(path .. ".luau"), "(%w+)%.WorldPivot = ([%w%.%(%)]+)", "%1:SetPivot(%2)")
		source = string.gsub(source, "%w+%.PrimaryPart = nil", "")
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

local PrizeSpin = load("src/client/UI/PrizeSpin")
local PrizeWheel = load("src/client/UI/PrizeWheel")

---------------------------------------------------------------------------
-- 1. The spin by itself
---------------------------------------------------------------------------
do
	local steady, ends, between, on = true, true, true, 0
	local N = 4000
	for i = 1, N do
		local pace = PrizeSpin.pace(({ "Big", "Huge", "Gigantic" })[i % 3 + 1], nil)
		local spin = PrizeSpin.plan(pace)
		local before, speed = spin.at(0), math.huge
		if i <= 60 then
			for f = 1, math.floor(pace.seconds / FRAME) do
				local at = spin.at(f * FRAME)
				steady = steady and before - at > 0 and before - at <= speed + 1e-9
				before, speed = at, before - at
			end
		end
		ends = ends and math.abs((spin.at(spin.total))) < 1e-9
		local peg = spin.at(pace.seconds)
		between = between and math.abs(math.abs(peg) - 0.5) < 1e-9
		on += if peg > 0 then 1 else 0
	end
	check("it only ever slows down", steady)
	check("it hangs between two posters", between)
	check("it ends on the chosen poster", ends)
	check("it tips on as often as back", math.abs(on / N - 0.5) < 0.04, on / N)
	local order = {}
	for _, id in { "Big", "Huge", "Gigantic" } do
		table.insert(order, PrizeSpin.plan(PrizeSpin.pace(id, nil)).total)
	end
	check("bigger takes longer", order[1] < order[2] and order[2] < order[3], table.concat(order, ", ") .. " s")
end

---------------------------------------------------------------------------
-- 2. The whole wheel
---------------------------------------------------------------------------
local function viewOf()
	for _, d in screen:GetDescendants() do
		if d:IsA("ViewportFrame") then
			return d
		end
	end
	return nil
end
local function postersOf(view)
	local out = {}
	for _, m in view:GetChildren() do
		if m:FindFirstChild("Picture") then
			table.insert(out, m)
		end
	end
	return out
end
local function mark(poster): string
	for _, d in (poster :: any).Picture:GetChildren() do
		if string.sub(d.Name, 1, 7) == "Finish_" then
			return string.sub(d.Name, 8)
		end
	end
	return "?"
end
local function frontOf(view)
	local best, nearest = nil, -math.huge
	for _, poster in postersOf(view) do
		local z = pivotOf(poster).Position.Z
		if z > nearest then
			best, nearest = poster, z
		end
	end
	return best
end

-- Spins once; `each` is called every frame.
local function spinOnce(key: string, class: string?, finish: string?, each: ((view: any, t: number) -> ())?)
	local done, t = nil, 0
	fakeTask.spawn(function()
		PrizeWheel.spin(key, class, finish)
		done = t
	end)
	while not done and t < 20 do
		step()
		t += FRAME
		local view = viewOf()
		if view and each then
			each(view, t)
		end
	end
	if #problems > 0 then
		error(problems[1])
	end
	return done or t
end

local CASES = {
	{ "cow_milk:Big", "Big" }, { "cow_milk", "Big" }, { "cow_milk:Huge", "Huge" }, { "cow_milk", "Huge" },
	{ "chicken_egg:Gigantic", "Gigantic" }, { "chicken_egg", "Gigantic" },
	{ "cow_milk:Gold", nil, "Gold" }, { "cow_milk", nil, "Gold" },
	{ "duck_feather:Diamond", nil, "Diamond" }, { "duck_feather", nil, "Diamond" },
	{ "cow_milk:Big:Gold", "Big", "Gold" }, { "cow_milk:Gold", "Big", "Gold" }, { "cow_milk:Big", "Big", "Gold" }, { "cow_milk", "Big", "Gold" },
}
for _, case in CASES do
	local key, class, finish = case[1], case[2], case[3]
	local bits = string.split(key, ":")
	local got = if finish and table.find(bits, finish) then finish else "None"
	local sized = class ~= nil and bits[2] == class
	local right, same, mixed = 0, true, true
	local took = 0
	for i = 1, 6 do
		phone = i % 2
		local front, first
		took = spinOnce(key, class, finish, function(view)
			local look = {}
			for _, p in postersOf(view) do
				table.insert(look, mark(p) .. (if p:FindFirstChild("Band") then "+" else ""))
			end
			table.sort(look)
			local all = table.concat(look, " ")
			first = first or all
			same = same and all == first
			front = view
		end)
		local kinds = {}
		for _, look in string.split(first, " ") do
			kinds[look] = (kinds[look] or 0) + 1
		end
		for _, look in if finish and class then { finish .. "+", finish, "None+", "None" } elseif finish then { finish, "None" } else { "None+", "None" } do
			mixed = mixed and kinds[look] == (if finish and class then 2 else 4)
		end
		local view = front
		local poster = frontOf(view)
		local big = poster:FindFirstChild("Band") ~= nil
		right += if big == sized and mark(poster) == got then 1 else 0
		runFor(3)
	end
	local name = key .. " from a " .. table.concat({ class or "", finish or "", "animal" }, " ")
	check(name .. " stops on it", right == 6, string.format("%.1f s", took))
	check(name .. " has mixed posters that never change", mixed and same)
end
loading = 1e9
check("a picture that never loads holds it up 2 seconds", math.abs(spinOnce("cow_milk:Big", "Big") - 6.8) < 0.3)
runFor(3)
loading = 0.2
check("nothing left on the screen", #screen:GetChildren() == 0, #screen:GetChildren())
check("it makes a sound", #sounds > 0)
check("no errors", #problems == 0, problems[1])

---------------------------------------------------------------------------
-- 3. The odds
---------------------------------------------------------------------------
do
	local Goods = load("src/shared/Config/Goods")
	local function share(class: string?, finish: string?): { [string]: number }
		local counts = {}
		for _ = 1, 40000 do
			local key = Goods.roll("Cow", class, math.random(), finish, math.random())
			counts[key] = (counts[key] or 0) + 1 / 40000
		end
		return counts
	end
	local function near(a: number?, b: number): boolean
		return a ~= nil and math.abs(a - b) < 0.015
	end
	local gold, both = share(nil, "Gold"), share("Big", "Gold")
	check("a gold animal gives gold half the time", near(gold["cow_milk:Gold"], 0.5) and near(gold.cow_milk, 0.5), gold["cow_milk:Gold"])
	check("a big gold one gives each of the four a quarter of the time", near(both["cow_milk:Big:Gold"], 0.25) and near(both["cow_milk:Gold"], 0.25) and near(both["cow_milk:Big"], 0.25) and near(both.cow_milk, 0.25))
	check("a big one as before", near(share("Big", nil)["cow_milk:Big"], 0.5))
	check("an ordinary one never", share(nil, nil).cow_milk > 0.999)
end

---------------------------------------------------------------------------
-- 4. Ten big animals one after another
---------------------------------------------------------------------------
do
	local left, t, first = 10, 0, nil
	for _ = 1, 10 do
		fakeTask.spawn(function()
			PrizeWheel.spin("cow_milk:Big", "Big")
			left -= 1
			first = first or t
		end)
	end
	while left > 0 and t < 90 do
		step()
		t += FRAME
	end
	check("ten in a row are over soon", left == 0 and t < 20, string.format("%.1f s, the first %.1f", t, first or 0))
	runFor(3)
	check("no errors in a row", #problems == 0, problems[1])
end

---------------------------------------------------------------------------
-- Every frame of one spin, to draw it elsewhere
---------------------------------------------------------------------------
local out, key, class = process.args[1], process.args[2], process.args[3] :: string?
if class == "" then
	class = nil -- an animal of ordinary size
end
if out then
	local frames = {}
	local function round(x)
		return math.round(x * 1e4) / 1e4
	end
	local function record()
		local view = viewOf()
		if not view then
			table.insert(frames, false)
			return
		end
		local f = { fov = view.Camera.FieldOfView, posters = {} }
		for _, name in { "Wheel", "Mount" } do
			local c = pivotOf(view:FindFirstChild(name))
			f[name] = { round(c.Position.Y), round(math.atan2(c.LookVector.X, c.LookVector.Z)) }
		end
		for _, p in postersOf(view) do
			local c = {}
			for i, v in { pivotOf(p):GetComponents() } do
				c[i] = round(v)
			end
			table.insert(f.posters, { cf = c, big = p:FindFirstChild("Band") ~= nil, finish = mark(p) })
		end
		local glow = view.Parent.Glow
		local c = glow.Frame.BackgroundColor3
		f.glow = { round(glow.Size.X.Scale), c.R, c.G, c.B }
		table.insert(frames, f)
	end
	phone = 0
	table.clear(sounds)
	local from = clock
	local took = spinOnce(key, class, process.args[4], record)
	for _ = 1, 60 do
		step()
		record()
	end
	for _, sound in sounds do
		sound.at -= from
	end
	fs.writeFile(out, serde.encode("json", { took = took, sounds = sounds, frames = frames }))
end

process.exit(if failed > 0 then 1 else 0)
