-- A level earned in a minigame is shown once, when it is earned (src/client/LevelUp.luau and Training/LevelBar.luau).
--   lune run tests/level_once/check.luau
-- The real two files, with the server's messages arriving in every order around the end of a round:
-- on Auto, at the finish, and leaving early. The admin menu and a rebirth keep their animation.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Instance, Vector3 = roblox.Instance, roblox.Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- Time that only passes when a check says so
---------------------------------------------------------------------------
local problems = {}
local now, sleeping = 0, {}
local function resume(thread, ...)
	local ok, wait = coroutine.resume(thread, ...)
	if not ok then
		table.insert(problems, wait)
	elseif coroutine.status(thread) ~= "dead" then
		table.insert(sleeping, { thread = thread, at = now + (wait or 0.02) })
	end
end
local clock = {
	spawn = function(f, ...)
		resume(coroutine.create(f), ...)
	end,
	delay = function(seconds, f)
		table.insert(sleeping, { thread = coroutine.create(f), at = now + seconds })
	end,
	wait = function(seconds)
		return coroutine.yield(seconds)
	end,
}
local function pass(seconds: number)
	local till = now + seconds
	while now < till do
		now += 0.02
		local all = sleeping
		sleeping = {}
		for _, s in all do
			if s.at <= now then
				resume(s.thread)
			else
				table.insert(sleeping, s)
			end
		end
	end
end

---------------------------------------------------------------------------
-- The game around it
---------------------------------------------------------------------------
local function signal()
	local all = {}
	return {
		Connect = function(_, f)
			table.insert(all, f)
			return { Disconnect = function()
				table.remove(all, table.find(all, f))
			end }
		end,
		Fire = function(_, ...)
			for _, f in table.clone(all) do
				f(...)
			end
		end,
	}
end
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function()
	return signal()
end)
roblox.implementProperty("Instance", "Destroying", signal)
roblox.implementProperty("BasePart", "TestPosition", function()
	return Vector3.new(0, 0, 0)
end)
roblox.implementMethod("ParticleEmitter", "Emit", function() end)

local function person(id: number)
	local root = Instance.new("Part")
	root.Name = "HumanoidRootPart"
	root.Size = Vector3.new(2, 2, 1)
	local character = Instance.new("Model")
	root.Parent = character
	local humanoid = Instance.new("Humanoid")
	humanoid.Parent = character
	local busy = false
	return {
		UserId = id,
		Parent = true,
		Character = {
			FindFirstChild = function()
				return root
			end,
			FindFirstChildOfClass = function()
				return { Health = 100, HipHeight = 2 }
			end,
		},
		GetAttribute = function()
			return busy
		end,
		setBusy = function(on: boolean)
			busy = on
		end,
		root = root,
	}
end
local me, other = person(1), person(2)
local shown = {} -- everything that was put on show
local Net = { Celebration = signal() }
local State = {
	current = { levels = { speed = { level = 3, limit = 50, xp = 10, needed = 100 } }, rebirth = { ready = false } },
	Changed = signal(),
}
local playerGui = Instance.new("Folder")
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
	Players = { LocalPlayer = me, GetPlayerByUserId = function(_, id)
		return if id == 1 then me else other
	end },
	Debris = { AddItem = function() end },
	ReplicatedStorage = { FindFirstChild = function()
		return node("src/shared")
	end, WaitForChild = function()
		return node("src/shared")
	end },
	TweenService = { Create = function(_, inst, _, props)
		return { Play = function()
			for k, v in props do
				(inst :: any)[k] = v
			end
		end, Cancel = function() end }
	end },
}
local stubs = {
	["src/client/Context"] = { playerGui = playerGui },
	["src/client/State"] = State,
	["src/shared/Riding"] = { SPEED = "RideSpeed" },
	["src/client/Net"] = Net,
	["src/client/Training/TrainingUI"] = { fit = function(_, place)
		place(false, 720, 1280)
	end },
	["src/client/Training/BullUI"] = {},
	["src/client/Training/CardLayout"] = { BAR_UP = 12 },
	["src/client/Chase/AnimationLibrary"] = { loadClip = function()
		table.insert(shown, "clip")
		return nil
	end },
}
local workspaceFolder = Instance.new("Folder")
local env = {
	game = { GetService = function(_, name)
		return services[name] or {}
	end },
	task = clock,
	TweenInfo = { new = function() end },
	warn = function(...)
		table.insert(problems, table.concat({ ... }, " "))
	end,
}
for name, value in roblox do
	env[name] = env[name] or value
end
-- Lights are left out, and banners and sparks are counted.
env.Instance = { new = function(class: string)
	local inst = Instance.new(class)
	if class == "ParticleEmitter" then
		table.insert(shown, "sparks")
	elseif class == "CanvasGroup" then
		table.insert(shown, "banner")
	elseif class == "Part" or class == "Weld" then
		return setmetatable({}, { __newindex = function() end })
	end
	return inst
end }
env.workspace = {
	CurrentCamera = {
		ViewportSize = roblox.Vector2.new(1280, 720),
		CFrame = { Position = Vector3.new(0, 0, 0) },
		GetPropertyChangedSignal = signal,
	},
	GetPropertyChangedSignal = signal,
}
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
		-- Lune has no Position for a part.
		local source = string.gsub(string.gsub(fs.readFile(path .. ".luau"), "root%.Position", "root.TestPosition"), "part%.Position", "part.TestPosition")
		loaded[path] = luau.load(source, { debugName = path, environment = own })()
	end
	return loaded[path]
end
local LevelUp = load("src/client/LevelUp")
local LevelBar = load("src/client/Training/LevelBar")
local seen = LevelUp.seen
LevelUp.seen = function(kind, level)
	table.insert(shown, "bar " .. level)
	seen(kind, level)
end
LevelUp.start()

local function state(level: number)
	State.current = { levels = { speed = { level = level, limit = 50, xp = 10, needed = 100 } }, rebirth = { ready = false } }
	State.Changed:Fire(State.current)
end
local function celebration(level: number, who: number?)
	Net.Celebration:Fire({ userId = who or 1, kind = "speed", level = level, training = true })
end
local function expect(name: string, wanted: string)
	local got = table.concat(shown, ", ")
	check(name, got == wanted, got)
	table.clear(shown)
end
-- In a race you see yourself as a copy, far from your real character.
local racer = me.root:Clone()
do
	local copy, humanoid = Instance.new("Model"), Instance.new("Humanoid")
	humanoid.RigType, humanoid.HipHeight = roblox.Enum.HumanoidRigType.R15, 2
	humanoid.Parent, racer.Parent = copy, copy
end
local bar
local function begin()
	me.setBusy(true)
	bar = LevelBar.new("speed", { body = function()
		return racer
	end, cheer = function()
		table.insert(shown, "cheer")
	end })
end
local function over()
	bar.destroy()
	me.setBusy(false)
	pass(20)
end

begin()
state(4)
celebration(4)
pass(1)
expect("in the round: on the bar", "bar 4, sparks, cheer")
check("the light is on the racer you see", racer:FindFirstChild("FV_LevelUpSparks") ~= nil and racer.FV_LevelUpSparks:FindFirstChildOfClass("ParticleEmitter").LockedToPart and me.root:FindFirstChild("FV_LevelUpSparks") == nil)
pass(30)
state(5)
celebration(5)
pass(1)
expect("the next round on Auto", "bar 5, sparks, cheer")
over()
expect("nothing when it is over", "")

begin()
celebration(6)
state(6)
over()
expect("left while the bar was filling: once, right then, without the clip", "banner, sparks")

begin()
celebration(7)
over()
state(7)
pass(20)
expect("left before the new state came", "banner, sparks")

begin()
over()
state(8)
celebration(8)
pass(0.1)
expect("left before either came", "banner, sparks")
pass(20)

begin()
state(9)
over()
celebration(9)
pass(20)
expect("the state came, and word of the level after leaving", "banner, sparks")

begin()
state(10)
pass(1)
over()
celebration(10)
pass(20)
expect("seen on the bar, and word of the level after leaving", "bar 10, sparks, cheer")

begin()
state(12)
celebration(12)
pass(3)
over()
expect("two levels at once", "bar 11, bar 12, sparks, cheer")

other.setBusy(true)
celebration(4, 2)
pass(0.1)
expect("someone else: sparks at once", "sparks")
other.setBusy(false)
pass(20)
expect("and nothing after their round", "")

Net.Celebration:Fire({ userId = 1, kind = "rebirth", level = 1 })
pass(20)
expect("a rebirth has its animation", "clip, banner, sparks")
begin()
state(2)
celebration(2)
over()
expect("levels are shown again after a rebirth", "banner, sparks")
Net.Celebration:Fire({ userId = 1, kind = "speed", level = 3 })
pass(20)
expect("the admin menu has its animation", "clip, banner, sparks")

-- The server says which levels were earned in a minigame.
local sent = {}
local data = { rebirths = 0, levels = { speed = { level = 1, xp = 0 }, strength = { level = 1, xp = 0 } } }
services.Players.GetPlayers = function()
	return { me }
end
stubs["src/server/Services/PlayerData"] = { get = function()
	return data
end, markDirty = function() end }
stubs["src/server/Services/Net"] = {
	check = { finite = function(n)
		return type(n) == "number" and n == n and math.abs(n) < math.huge
	end },
	pushState = function() end,
	fireCelebration = function(_, info)
		table.insert(sent, info)
	end,
}
me.SetAttribute = function() end
me.Character = nil
env.Instance = { new = function()
	return { Fire = function() end }
end }
local LevelService = load("src/server/Services/LevelService")
LevelService.award(me, "speed", 1e4)
LevelService.skipLevels(me, "strength", 1)
check("the server marks a minigame's level, and only that", #sent == 2 and sent[1].training == true and sent[1].level > 1 and sent[2].training == nil and sent[2].level == 2)

check("no problems", #problems == 0, table.concat(problems, "; "))
if failed > 0 then
	error(failed .. " failed")
end
