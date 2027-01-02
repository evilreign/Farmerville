-- Several crates open at once: they land beside each other, each has its own show, and the bottom
-- of the screen says what came out of each, also when you walk away.
--   lune run tests/crate_several/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Instance, Vector2, Vector3, Color3, Enum = roblox.Instance, roblox.Vector2, roblox.Vector3, roblox.Color3, roblox.Enum
-- Lune's own lookAt turns the wrong way.
local CFrame = setmetatable({ lookAt = function(from, to)
	local z = (from - to).Unit
	local x = Vector3.yAxis:Cross(z).Unit
	return roblox.CFrame.fromMatrix(from, x, z:Cross(x), z)
end }, { __index = roblox.CFrame })

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- Where they land (server/Services/CrateSpot.luau)
---------------------------------------------------------------------------
-- Flat ground, and walls: planes { at, normal } that nothing gets through.
local walls: { { at: Vector3, normal: Vector3 } } = {}
local ground = { Raycast = function(_, from)
	return { Position = Vector3.new(from.X, 0, from.Z) }
end, Spherecast = function(_, from, radius, way)
	local nearest = nil
	for _, wall in walls do
		local speed = -way:Dot(wall.normal)
		local far = ((from - wall.at):Dot(wall.normal) - radius) / speed
		if speed > 0 and far <= 1 and (nearest == nil or far < nearest) then
			nearest = math.max(far, 0)
		end
	end
	return if nearest then { Distance = nearest * way.Magnitude } else nil
end }
local CrateSpot = luau.load(fs.readFile("src/server/Services/CrateSpot.luau"), {
	environment = { workspace = ground, RaycastParams = { new = function()
		return {}
	end }, Enum = Enum, CFrame = CFrame, Vector2 = Vector2, Vector3 = Vector3 },
})()
local function standing(at: CFrame): any
	return { FindFirstChild = function()
		return { Position = at.Position + Vector3.new(0, 3, 0), CFrame = at }
	end }
end
local function apart(places: { Vector3 }): number
	local least = math.huge
	for i, a in places do
		for j = i + 1, #places do
			least = math.min(least, (a - places[j]).Magnitude)
		end
	end
	return least
end
local function place(n: number, where: (number) -> CFrame): { Vector3 }
	local places = {}
	for i = 1, n do
		table.insert(places, CrateSpot.find(standing(where(i)), table.clone(places)).Position)
	end
	return places
end
local here = CFrame.new(10, 0, 20)
local row = place(6, function()
	return here
end)
check("the first lands straight ahead", (row[1] - Vector3.new(10, 0, 12.5)).Magnitude < 0.01, row[1])
check("six from one place stand clear of each other", apart(row) >= CrateSpot.APART[1] - 0.01, string.format("%.1f studs", apart(row)))
check("the second and third are beside it", math.abs(row[2].Z - row[1].Z) < 0.01 and math.abs(row[3].Z - row[1].Z) < 0.01)
local onYou, facing = math.huge, true
for i, at in row do
	onYou = math.min(onYou, (at - here.Position).Magnitude)
	local crate = CrateSpot.find(standing(here), { table.unpack(row, 1, i - 1) })
	facing = facing and crate.LookVector:Dot((here.Position - crate.Position).Unit) > 0.99
end
check("none on the player", onYou > 4.4, string.format("%.1f studs", onYou))
check("each looks at the player", facing)
math.randomseed(5)
local wandering = math.huge
for _ = 1, 60 do
	wandering = math.min(wandering, apart(place(8, function()
		return CFrame.new(math.random() * 14, 0, math.random() * 14) * CFrame.Angles(0, math.random() * 6.28, 0)
	end)))
end
check("also while walking and turning round", wandering >= CrateSpot.APART[1] - 0.5, string.format("%.1f studs", wandering))
check("a crate on another floor is no bother", (CrateSpot.find(standing(here), { row[1] + Vector3.new(0, 20, 0) }).Position - row[1]).Magnitude < 0.01)
walls = { { at = Vector3.new(0, 0, 0), normal = Vector3.new(1, 0, 0) }, { at = Vector3.new(24, 0, 0), normal = Vector3.new(-1, 0, 0) }, { at = Vector3.new(0, 0, 0), normal = Vector3.new(0, 0, 1) }, { at = Vector3.new(0, 0, 24), normal = Vector3.new(0, 0, -1) } }
local indoors = place(4, function()
	return CFrame.new(12, 0, 15)
end)
local inside = true
for _, at in indoors do
	inside = inside and at.X > 1.5 and at.X < 22.5 and at.Z > 1.5 and at.Z < 22.5
end
check("in a room they stay inside", inside)
check("and still don't stand in each other", apart(indoors) >= 4.3, string.format("%.1f studs", apart(indoors)))
walls = {}

---------------------------------------------------------------------------
-- The parts of Roblox that the show uses
---------------------------------------------------------------------------
local now = 100
local FRAME = 1 / 30
local problems = {}
local waiting: { { at: number, thread: thread, args: { any } } } = {}
local frames: { thread } = {} -- waiting for RenderStepped
local steppers: { (number) -> () } = {}
local function go(thread: thread, ...)
	local ok, why = coroutine.resume(thread, ...)
	if not ok then
		table.insert(problems, tostring(why))
	end
end
local function later(seconds: number, f: any, ...)
	table.insert(waiting, { at = now + seconds, thread = if type(f) == "thread" then f else coroutine.create(f), args = { ... } })
end
local function pass(seconds: number, each: (() -> ())?)
	local stop = now + seconds
	while now < stop do
		now += FRAME
		for _, f in table.clone(steppers) do
			f(FRAME)
		end
		local due = frames
		frames = {}
		for _, thread in due do
			go(thread, FRAME)
		end
		for i = #waiting, 1, -1 do
			local one = waiting[i]
			if one.at <= now then
				table.remove(waiting, i)
				go(one.thread, table.unpack(one.args))
			end
		end
		if each then
			each()
		end
	end
end
local RenderStepped = {
	Wait = function()
		table.insert(frames, coroutine.running())
		return coroutine.yield()
	end,
	Connect = function(_, f)
		table.insert(steppers, f)
		return { Disconnect = function()
			table.remove(steppers, table.find(steppers, f))
		end }
	end,
}
local function signal()
	local all = {}
	return {
		Connect = function(_, f)
			table.insert(all, f)
			return { Disconnect = function() end }
		end,
		Fire = function(_, ...)
			for _, f in all do
				f(...)
			end
		end,
	}
end

roblox.implementMethod("Model", "PivotTo", function(self, at)
	self:SetAttribute("At", at.Position)
end)
roblox.implementMethod("Model", "GetPivot", function()
	return CFrame.new()
end)
roblox.implementMethod("Model", "GetBoundingBox", function()
	return CFrame.new(), Vector3.one
end)
roblox.implementMethod("Model", "ScaleTo", function() end)
roblox.implementMethod("Sound", "Play", function() end)
roblox.implementMethod("ParticleEmitter", "Emit", function() end)

local world = Instance.new("Folder")
local terrain = Instance.new("Folder")
terrain.Name, terrain.Parent = "TestTerrain", world
local HOME = CFrame.new(0, 12, 14)
local camera = { ViewportSize = Vector2.new(1280, 720), FieldOfView = 70, CFrame = HOME, CameraType = Enum.CameraType.Custom }
roblox.implementProperty("Folder", "TestCamera", function()
	return camera
end)
roblox.implementMethod("Folder", "Spherecast", function() end)

local playerGui = Instance.new("Folder")
local attributes = {}
local humanoid = { Health = 100, MoveDirection = Vector3.zero, Jump = false }
local root = { Position = Vector3.new(0, 3, 0), Parent = world }
local held: string? = nil
local character = { FindFirstChildOfClass = function(_, class)
	return if class == "Humanoid" then humanoid elseif class == "Tool" and held then { held } else nil
end, FindFirstChild = function()
	return root
end }
local player = { UserId = 1, DisplayName = "Alex", Character = character, GetAttribute = function(_, name)
	return attributes[name]
end, FindFirstChildOfClass = function()
	return playerGui
end }

local buttons: { [string]: { inst: any, click: () -> () } } = {}
local function gui(class: string)
	return function(props)
		local inst = Instance.new(class)
		for key, value in props do
			if key ~= "Parent" then
				inst[key] = value
			end
		end
		inst.Parent = props.Parent
		return inst
	end
end
local function pill(text: string, opts)
	local label = Instance.new("TextLabel")
	label.Name, label.Text, label.LayoutOrder, label.Parent = "Pill", text, opts.LayoutOrder, opts.Parent
	return label
end

local node
node = function(path: string)
	return setmetatable({ path = path }, { __index = function(_, name)
		if name == "Parent" then
			return node((string.gsub(path, "/[^/]+$", "")))
		elseif name == "FindFirstChild" or name == "WaitForChild" then
			return function(_, child)
				return node(path .. "/" .. child)
			end
		end
		return node(path .. "/" .. name)
	end })
end

-- The server, as CrateService: the item is there before the show.
local State = { current = { crates = { crate_path = 3, crate_garden = 1 }, inventory = {} } }
local Net = { CrateOpened = signal() }
local asked, took = {}, {}
local stands: { Vector3 } = {}
local PRIZES = { "one", "two", "three", "four", "five", "six", "seven", "eight" }
function Net.request(name: string, args: any)
	table.insert(asked, name)
	if name == "HoldCrate" then
		held = args.crateId
	elseif name == "OpenCrate" then
		later(0.1, coroutine.running()) -- there and back
		coroutine.yield()
		local left = State.current.crates[args.crateId]
		if not left then
			return { ok = false }
		end
		held = nil
		State.current.crates[args.crateId] = if left > 1 then left - 1 else nil
		local at = CrateSpot.find(standing(CFrame.new(root.Position.X, 0, root.Position.Z)), stands)
		table.insert(stands, at.Position)
		local itemId = PRIZES[#stands]
		table.insert(took, itemId)
		Net.CrateOpened:Fire({ userId = 1, crateId = args.crateId, itemId = itemId, at = at })
	end
	return { ok = true }
end
Net.call = Net.request
local told = {}
local crateOdds = {}
for i, id in PRIZES do
	crateOdds[i] = { item = { id = id }, chance = 1 / #PRIZES }
end
local none = setmetatable({}, { __index = function()
	return function() end
end })
local fonts = setmetatable({}, { __index = function()
	return roblox.Font.fromEnum(Enum.Font.SourceSans)
end })
local ink = setmetatable({}, { __index = function()
	return Color3.new()
end })
local stubs = {
	["src/client/DecorClips"] = none,
	["src/client/Net"] = Net,
	["src/client/PhoneMode"] = { level = function()
		return 0
	end },
	["src/client/State"] = State,
	["src/client/UI/Window"] = none,
	["src/client/UI/Notifications"] = { show = function(message)
		table.insert(told, message)
	end },
	["src/client/UI/ItemCard"] = { buildPreview = function(id)
		local model = Instance.new("Model")
		model.Name = "Prize_" .. id
		return model
	end },
	["src/client/UI/Components"] = {
		screen = function(name)
			local screen, top = Instance.new("ScreenGui"), Instance.new("Frame")
			screen.Name, screen.Parent, top.Parent = name, playerGui, screen
			return screen, top
		end,
		frame = gui("Frame"),
		label = gui("TextLabel"),
		button = function(props)
			local inst = Instance.new("TextButton")
			inst.Name, inst.Text, inst.Parent = "Button", props.text, props.Parent
			buttons[props.text] = { inst = inst, click = props.onClick }
			return inst
		end,
		rarityPill = function(name, opts)
			return pill(name, opts)
		end,
		woodPill = pill,
	},
	["src/client/UI/Theme"] = {
		Fonts = fonts, Colors = ink,
		tint = function(color)
			return color
		end,
		list = function() end,
		textStroke = function(parent)
			local stroke = Instance.new("UIStroke")
			stroke.Parent = parent
			return stroke
		end,
		tween = function(inst, _, props)
			for key, value in props do
				inst[key] = value
			end
		end,
	},
	["src/shared/Chase/SoundIds"] = { PosterWheel = 1, StandoffSting = 1 },
	["src/shared/Models/DecorRig"] = { TAG = "Decor" },
	["src/shared/Models"] = { buildCrate = function(id)
		local model = Instance.new("Model")
		model.Name = id
		return model
	end },
	["src/shared/Config/Catalog"] = {
		CRATES_BY_ID = { crate_path = { id = "crate_path" }, crate_garden = { id = "crate_garden" } },
		get = function(id)
			return { id = id, name = "Item " .. id, rarity = "Common" }
		end,
		crateOdds = function()
			return crateOdds
		end,
	},
}
local mayOpen = true
local services = {
	Debris = { AddItem = function() end },
	Players = { LocalPlayer = player, GetPlayerByUserId = function(_, id)
		return if id == 1 then player else nil
	end },
	ReplicatedStorage = { FindFirstChild = function()
		return node("src/shared")
	end },
	RunService = { RenderStepped = RenderStepped },
}
local task = {
	wait = function()
		later(0, coroutine.running())
		return coroutine.yield()
	end,
	delay = later,
	spawn = function(f, ...)
		go(coroutine.create(f), ...)
	end,
	defer = function(f, ...)
		later(0, f, ...)
	end,
}
local env = {
	game = { GetService = function(_, name)
		return services[name]
	end },
	workspace = world,
	task = task,
	debug = { traceback = tostring }, -- Lune's errors aren't strings
	os = { clock = function()
		return now
	end },
	RaycastParams = { new = function()
		return {}
	end },
	Random = { new = function()
		return { NextInteger = function(_, lo, hi)
			return math.random(lo, hi)
		end }
	end },
	warn = function(...)
		table.insert(problems, table.concat({ ... }, " "))
	end,
}
for name, value in roblox do
	env[name] = env[name] or value
end
local loaded = {}
local function load(path: string): any
	if stubs[path] then
		return stubs[path]
	elseif loaded[path] == nil then
		local own = table.clone(env)
		own.script, own.CFrame = node(path), CFrame
		own.require = function(at)
			return load(at.path)
		end
		-- Lune keeps these two to itself.
		local source = string.gsub(fs.readFile(path .. ".luau"), "workspace%.CurrentCamera", "workspace.TestCamera")
		source = string.gsub(source, "workspace%.Terrain", "workspace.TestTerrain")
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end

---------------------------------------------------------------------------
-- The show (client/CrateShow.luau, client/UI/CrateWords.luau)
---------------------------------------------------------------------------
local CrateShow = load("src/client/CrateShow")
local CrateSpin = load("src/client/UI/CrateSpin")
CrateShow.start(player, function()
	return mayOpen
end)
CrateShow.setBottom(function()
	return 180
end)

local function crates(): number
	local n = 0
	for _, child in world:GetChildren() do
		n += if string.match(child.Name, "^crate_") then 1 else 0
	end
	return n
end
-- What stands at the bottom of the screen: the lines, and the large name.
local function stack(): any
	return playerGui:FindFirstChild("ItemName", true).Parent
end
local function lines(): { string }
	local out = {}
	for _, child in stack():GetChildren() do
		if child.Name == "Got" then
			local words = {}
			for _, word in child:GetChildren() do
				if word:IsA("TextLabel") then
					table.insert(words, word.Text)
				end
			end
			table.insert(out, table.concat(words, " "))
		end
	end
	return out
end
local function largeName(): string?
	local label = stack():FindFirstChild("ItemName")
	return if label.Visible and stack():FindFirstChild("Pills") then label.Text else nil
end
local function has(text: string): boolean
	local button = buttons[text]
	return button ~= nil and button.inst.Parent ~= nil and button.inst.Parent.Visible
end
local function start(id: string)
	task.spawn(CrateShow.open, id)
end
local function quiet(name: string)
	check(name .. ": nothing went wrong", #problems == 0, problems[1])
	table.clear(problems)
	check(name .. ": all is gone and the camera is back", crates() == 0 and #lines() == 0 and largeName() == nil and not CrateShow.mine() and #steppers == 0 and camera.CameraType == Enum.CameraType.Custom)
	table.clear(stands)
	table.clear(took)
end
local SHOW = CrateSpin.WHEEL + load("src/client/UI/PrizeSpin").plan(CrateSpin.PACE).total + CrateSpin.REVEAL + CrateSpin.HOLD + CrateSpin.SINK

-- One, as it always was
start("crate_path")
pass(1.5)
check("one: the camera is on it", CrateShow.watching() and camera.CameraType == Enum.CameraType.Scriptable)
check("one: the next of the pile is in your arms", held == "crate_path")
check("one: you can skip it or open another", has("Skip") and has("Open another (2 left)"))
pass(SHOW - 5)
check("one: the item is told in the middle", largeName() == "Item one" and #lines() == 0, largeName())
check("one: and Done is there", has("Done"))
local deepest, last, upAgain = 0, 0, false
pass(10, function()
	local crate = world:FindFirstChild("crate_path")
	local y = if crate then crate:GetAttribute("At").Y else last
	upAgain = upAgain or y > last + 1e-4
	deepest, last = math.min(deepest, y), y
end)
check("one: the crate sinks into the ground before it goes", deepest < -0.9 * CrateSpin.DEPTH and not upAgain, string.format("%.1f studs", deepest))
quiet("one")

-- Three, one after another
State.current.crates = { crate_path = 3, crate_garden = 1 }
start("crate_path")
pass(1)
local alone = camera.CFrame.Position
task.spawn(buttons["Open another (2 left)"].click)
pass(1)
check("several: the second opens while the first does", crates() == 2 and CrateShow.watching())
held = nil
start("crate_garden")
pass(1)
check("several: and a third, of another kind", crates() == 3)
check("several: apart from each other", apart(stands) >= 8.99, string.format("%.1f studs", apart(stands)))
-- All of them in the picture, as far out as the wheel and up to its top
local seen = true
local tall = math.tan(math.rad(camera.FieldOfView / 2))
for _, at in stands do
	for _, corner in { Vector3.new(CrateSpin.RADIUS, 1, 0), Vector3.new(-CrateSpin.RADIUS, 1, 0), Vector3.new(0, CrateSpin.TOP - 1, 0) } do
		local p = camera.CFrame:PointToObjectSpace(at + corner)
		seen = seen and p.Z < 0 and math.abs(p.Y / p.Z) < tall and math.abs(p.X / p.Z) < tall * 1280 / 720
	end
end
check("several: the camera has them all in view", seen and (camera.CFrame.Position - alone).Magnitude > 1)
local most, everTold = 0, {}
pass(SHOW + 8, function()
	most = math.max(most, #lines())
	for _, line in lines() do
		everTold[line] = true
	end
	if largeName() then
		everTold["You got: " .. largeName() :: string .. " Common"] = true
	end
end)
local all = true
for _, id in { "one", "two", "three" } do
	all = all and everTold["You got: Item " .. id .. " Common"] == true
end
check("several: it says what came out of each", all and most >= 2, most .. " lines at once")
quiet("several")

-- Walking away while it still turns
State.current.crates = { crate_path = 2 }
start("crate_path")
pass(2)
humanoid.MoveDirection = Vector3.xAxis
root.Position = Vector3.new(60, 3, 0)
pass(1.5)
check("walking away: the camera is yours", not CrateShow.watching() and camera.CameraType == Enum.CameraType.Custom)
check("walking away: no buttons in the way", not has("Skip") and not has("Open another (1 left)"))
check("walking away: no names going by", not stack():FindFirstChild("ItemName").Visible)
pass(SHOW - 7)
check("walking away: it says what you got", lines()[1] == "You got: Item one Common", lines()[1])
check("walking away: over the button for the next crate", stack().Position.Y.Offset == -180, stack().Position.Y.Offset)
humanoid.MoveDirection = Vector3.zero
start("crate_path")
pass(1)
check("walking away: the next one can open there", crates() >= 1 and CrateShow.watching() and (stands[2] - root.Position).Magnitude < 12)
pass(SHOW + 8)
quiet("walking away")

-- The same with several of them
root.Position = Vector3.new(0, 3, 0)
State.current.crates = { crate_path = 6 }
for _ = 1, 4 do
	held = nil
	start("crate_path")
	pass(0.3)
end
pass(1)
humanoid.MoveDirection = Vector3.xAxis
pass(1)
humanoid.MoveDirection = Vector3.zero
most = 0
pass(SHOW, function()
	most = math.max(most, #lines())
end)
check("walking away from four: all four are told", most == 4, most)
pass(8)
quiet("walking away from four")

-- Skip, Done, and no more than fit
State.current.crates = { crate_path = 9 }
for _ = 1, 6 do
	held = nil
	start("crate_path")
	pass(0.3)
end
check("six at once", crates() == 6)
start("crate_path")
pass(0.3)
check("a seventh waits, and stays yours", crates() == 6 and State.current.crates.crate_path == 3 and #told == 1, told[1])
check("no button for it either", not has("Open another (3 left)"))
task.spawn(buttons.Skip.click)
pass(2.2)
check("Skip hurries them all", #lines() + (if largeName() then 1 else 0) == 6 and has("Done"), #lines())
task.spawn(buttons.Done.click)
pass(CrateSpin.SINK + 1)
quiet("skipped")

-- Pressed twice before the server has answered
State.current.crates = { crate_path = 1 }
table.clear(asked)
start("crate_path")
start("crate_path")
pass(1)
check("a double click opens one", #took == 1 and #asked == 1, #asked)
-- Something else takes the camera, such as a race
attributes.InMinigame = true
camera.CameraType = Enum.CameraType.Custom
pass(SHOW + 8)
attributes.InMinigame = nil
quiet("in a race")

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
