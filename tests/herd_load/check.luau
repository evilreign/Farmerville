-- What a big herd costs the server: the real Animals.wander, AnimalHerd, PenWalk, PathGround and
-- AnimalNav.footing, for 100 and 200 animals that are spawned around a player (ChaseService.spawnCrowd).
--   lune run tests/herd_load/check.luau [animals] [seconds] [seed] [slow] [farm or field] [who]
-- `slow`: how many times slower the server is than this computer. `who`: name those that stand long.
-- Time here isn't time on Roblox's servers, but before and after compare.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Vector2, Vector3, CFrame = roblox.Vector2, roblox.Vector3, roblox.CFrame

local ANIMALS, SECONDS = tonumber(process.args[1]) or 100, tonumber(process.args[2]) or 60
local seed = tonumber(process.args[3]) or 7
math.randomseed(seed)
-- How many times slower than here a server is, and whether they stand on a farm full of fences and paths.
local SLOW, FARM = tonumber(process.args[4]) or 1, process.args[5] ~= "field"

local function read(path: string): string
	return fs.readFile(path)
end
local function node(path: string): any
	return setmetatable({ path = path }, { __index = function(_, key)
		return node(if key == "Parent" then (string.gsub(path, "/[^/]+$", "")) else path .. "/" .. key)
	end })
end

-- A clock of our own, with the threads that wait for it.
local clock = 1000
local queue: { { at: number, co: thread } } = {}
local cost, worst, over = 0, 0, 0 -- seconds of real time
local function push(at: number, co: thread)
	table.insert(queue, { at = at, co = co })
end
local fakeTask = {}
function fakeTask.spawn(f)
	assert(coroutine.resume(if type(f) == "thread" then f else coroutine.create(f)))
end
function fakeTask.wait(s)
	push(clock + math.max(s or 0, 1 / 60), coroutine.running())
	return coroutine.yield()
end
function fakeTask.delay(s, f)
	push(clock + s, coroutine.create(f))
end

local casts, looks = 0, 0
local tagged, added = {}, {}
local collection = {
	GetTagged = function()
		return tagged
	end,
	GetInstanceAddedSignal = function()
		return { Connect = function(_, f)
			table.insert(added, f)
		end }
	end,
	GetInstanceRemovedSignal = function()
		return { Connect = function() end }
	end,
}
local fakeWorkspace = { GetServerTimeNow = function()
	return clock
end, FindFirstChildOfClass = function()
	return nil
end }
local env: any = {
	Vector2 = Vector2,
	Vector3 = Vector3,
	CFrame = setmetatable({}, { __index = CFrame }),
	Color3 = roblox.Color3,
	Enum = roblox.Enum,
	NumberRange = roblox.NumberRange,
	task = fakeTask,
	workspace = fakeWorkspace,
	RaycastParams = { new = function()
		return {}
	end },
	OverlapParams = { new = function()
		return {}
	end },
	game = { GetService = function(_, name)
		return if name == "CollectionService" then collection elseif name == "Players" then { GetPlayers = function()
			return {}
		end } else {}
	end },
	Random = { new = function()
		return { NextNumber = function(_, a, b)
			return (a or 0) + math.random() * ((b or 1) - (a or 0))
		end }
	end },
}
-- Our clock, plus what the work in this frame has taken so far.
local frameBegan = os.clock()
env.os = { clock = function()
	return clock + (os.clock() - frameBegan) * SLOW
end }
env.typeof = function(v)
	return if type(v) == "userdata" then (if pcall(function()
		return v.Z
	end) then "Vector3" else "Vector2") else type(v)
end
local loaded: { [string]: any } = {}
local function load(at: any): any
	if loaded[at.path] == nil then
		local e = table.clone(env)
		e.script, e.require = at, load
		loaded[at.path] = luau.load(read(at.path .. ".luau"), { debugName = at.path, environment = e })()
	end
	return loaded[at.path]
end
local function shared(name: string): any
	return load(node("src/shared/" .. name))
end
local PenWalk = shared("PenWalk")
shared("Util/Ground").override = function()
	casts += 1
	return 0
end
local AnimalNav = shared("AnimalNav")

-- Trees and rocks, one per 25 studs or so.
local trees = {}
for _ = 1, 120 do
	table.insert(trees, { x = (math.random() - 0.5) * 300, z = (math.random() - 0.5) * 300, yaw = math.random() * 6, sx = 1 + math.random() * 5, sz = 1 + math.random() * 5 })
end
-- Pens with a gate on one side, and paths between them.
local ground = nil
if FARM then
	for i = -2, 1 do
		for j = -2, 1 do
			local x, z = i * 40 + 20, j * 40 + 20
			for side = 0, 3 do
				local a = side * math.pi / 2
				local far, long = 15, if side == 0 then 20 else 30
				table.insert(trees, { x = x + math.cos(a) * far, z = z + math.sin(a) * far, yaw = -a, sx = 0.6, sz = long })
			end
		end
	end
	ground = shared("PathGround").of(function(x, z)
		return math.abs((x + 20) % 40 - 20) < 2.5 or math.abs((z + 20) % 40 - 20) < 2.5
	end)
end
-- As parts, for the real AnimalNav.around.
local parts = {}
for _, t in trees do
	table.insert(parts, {
		CFrame = CFrame.new(t.x, 5, t.z) * CFrame.Angles(0, t.yaw, 0),
		Position = Vector3.new(t.x, 5, t.z),
		Size = Vector3.new(t.sx, 10, t.sz),
		CanCollide = true,
		Parent = fakeWorkspace,
		GetAttribute = function() end,
		IsA = function(_, class)
			return class == "BasePart"
		end,
	})
end
function fakeWorkspace.Raycast()
	casts += 0.5
	return nil
end
function fakeWorkspace.GetPartBoundsInBox(_, cf, size)
	looks += 1
	local out = {}
	for _, p in parts do
		if math.abs(p.Position.X - cf.X) < (size.X + p.Size.X + p.Size.Z) / 2 and math.abs(p.Position.Z - cf.Z) < (size.Z + p.Size.X + p.Size.Z) / 2 then
			table.insert(out, p)
		end
	end
	return out
end
AnimalNav.body = function(model)
	return model.body
end
AnimalNav.ground = function()
	casts += 3
	return 0
end

local source = read("src/shared/Animals.luau")
local function cut(from: string, to: string): string
	local a = assert(string.find(source, from, 1, true), from)
	local b = assert(select(2, string.find(source, to, a, true)), to)
	return string.sub(source, a, b)
end
local Animals: any = {
	speed = function(_, gait, size)
		return (if gait == "Run" then 14 else 4.5) * (size or 1)
	end,
	turnRate = PenWalk.turnRate,
	sizeOf = function(model)
		return model:GetAttribute("Size")
	end,
}
do
	local e = table.clone(env)
	luau.load(
		"local Animals, PenWalk, PathGround, AnimalNav, AnimalHerd = ...\n"
			.. cut("function Animals.pace", "\nend\n")
			.. cut("function Animals.setState", "\nend\n")
			.. cut("local function flatYaw", "\nend\n")
			.. cut("function Animals.moveTo", "\nend\n")
			.. cut("local LONGEST_LEG", "return os.clock() - came\nend\n")
			.. cut("local PATH_PACE", "\nend\n"),
		{ environment = e }
	)(Animals, PenWalk, shared("PathGround"), AnimalNav, shared("AnimalHerd"))
end

local moveTo = Animals.moveTo
function Animals.moveTo(model, ...)
	local duration = moveTo(model, ...)
	model.till = clock + duration
	return duration
end

type Shown = { legs: number, idle: number, moving: number, late: number }
local shown: Shown = { legs = 0, idle = 0, moving = 0, late = 0 }
local AnimalInfo = shared("AnimalInfo")
local dice = env.Random.new()
for i = 1, ANIMALS do
	local size = AnimalInfo.rollSize(dice)
	local side, spine = (0.7 + math.random()) * size, (0.8 + math.random() * 2.2) * size
	local a, r = i * 2.39996, 12 + 63 * math.sqrt(i / ANIMALS)
	local at = Vector3.new(math.cos(a) * r, 0, math.sin(a) * r)
	local attributes: any = { Species = "Cow", Size = size, AnimalState = "Idle" }
	local body = { side = side + 0.7, spine = spine, height = 3 * size }
	-- Where there is room for it, as ChaseService does.
	for try = 1, 80 do
		local spot = AnimalNav.freeSpot(Vector2.new(at.X, at.Z), 12, body, dice)
		if spot then
			at = Vector3.new(spot.X, 0, spot.Y)
			break
		end
		at = Vector3.new((math.random() - 0.5) * 150, 0, (math.random() - 0.5) * 150)
	end
	local pivot = CFrame.new(at) * CFrame.Angles(0, math.random() * 6, 0)
	local model: any = { Parent = 1, body = body }
	function model:IsA()
		return true
	end
	function model:GetPivot()
		return pivot
	end
	function model:PivotTo(cf)
		pivot = cf
	end
	function model:GetAttribute(k)
		return attributes[k]
	end
	function model:SetAttribute(k, v)
		attributes[k] = v
		if k == "MoveStart" and v then
			-- The game keeps the legs going for a quarter of a second between two walks.
			local gap = clock - (model.till or -99)
			model.till = nil
			if gap > 0.25 and gap < 0.95 then
				shown.late += 1
			end
			shown.legs += 1
		end
	end
	model.attributes = attributes
	table.insert(tagged, model)
	Animals.wander(model, at, 34, ground and function()
		return ground
	end)
end

local finish = clock + SECONDS
local samples = 0
local frames = {}
while clock < finish do
	clock += 1 / 60
	local due = {}
	for i = #queue, 1, -1 do
		if queue[i].at <= clock then
			table.insert(due, table.remove(queue, i))
		end
	end
	local before = os.clock()
	frameBegan = before
	for _, d in due do
		local ok, err = coroutine.resume(d.co)
		if not ok then
			error(err)
		end
	end
	local took = os.clock() - before
	table.insert(frames, took)
	cost += took
	worst = math.max(worst, took)
	samples += 1
	for _, model in tagged do
		if model.attributes.MoveStart then
			shown.moving += 1
			model.stood = 0
		else
			model.stood = (model.stood or 0) + 1 / 60
			model.longest = math.max(model.longest or 0, model.stood)
		end
	end
end
table.sort(frames)
print(string.format("%d animals, %d seconds: %.1f ms of work a second, worst frame %.1f ms, 99%% of frames under %.1f ms", ANIMALS, SECONDS, cost / SECONDS * 1000, worst * 1000, frames[math.ceil(#frames * 0.99)] * 1000))
print(string.format("rays %d a second, looks around %d a second, %.0f%% of the time on their way, %.1f legs a minute each", casts * 2 / SECONDS, looks / SECONDS, shown.moving / samples / ANIMALS * 100, shown.legs / ANIMALS / SECONDS * 60))
print(string.format("%d of %d walks began late enough to see the legs stop first", shown.late, shown.legs))

if process.args[6] then
	for i, model in tagged do
		if (model.longest or 0) > 25 then
			local b, p = model.body, model:GetPivot()
			print(string.format("%d: %.0f s, size %.1f, side %.1f, spine %.1f, at %.0f %.0f", i, model.longest, model.attributes.Size, b.side, b.spine, p.X, p.Z))
		end
	end
end
local stood = {}
for _, model in tagged do
	table.insert(stood, model.longest or 0)
end
table.sort(stood)
print(string.format("longest anyone stood still: %.0f s; half of them never over %.0f s, 9 in 10 never over %.0f s", stood[#stood], stood[#stood // 2], stood[#stood * 9 // 10]))

-- Other animals and the ground are looked at for every way an animal tries, so this is what
-- grows out of hand first. The time is not checked closely: it depends on the computer.
assert(looks / SECONDS < 0.75 * ANIMALS + 40, "too many looks around")
assert(casts * 2 / SECONDS < 9 * ANIMALS + 100, "too many rays")
assert(shown.moving / samples / ANIMALS > 0.4, "they hardly walk")
assert(shown.late < shown.legs * 0.03, "walks begin too late")
assert(cost / SECONDS < 0.3, "too much of the server's time")
-- A giant between two fences may have nowhere to go at all; everybody else gets a turn.
assert(stood[#stood * 9 // 10] < 25, "some hardly ever get to walk")
print("ok")
