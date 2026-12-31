-- Runs the real Loading and LoadingScreen against a small stand-in for Roblox.
--   lune run tests/loading/check.luau
-- The screen has to be covered before a portal trip starts and until the ground, the end of
-- the pause and the models are there, and it must always come down again.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local Vector3 = require("@lune/roblox").Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local clock, sleeping = 0, {}
local beat: ((number) -> ())? = nil -- what the loading screen moves with
local task = {}
function task.spawn(f, ...)
	local co = if type(f) == "thread" then f else coroutine.create(f)
	local ok, err = coroutine.resume(co, ...)
	assert(ok, err)
	return co
end
function task.wait(s)
	table.insert(sleeping, { at = clock + math.max(s or 0, 0.016), co = coroutine.running() })
	return coroutine.yield()
end
function task.delay(s, f)
	return task.spawn(function()
		task.wait(s)
		f()
	end)
end
local function pass(seconds: number)
	local stop = clock + seconds
	while clock < stop do
		clock += 0.01
		if beat then
			beat(0.01)
		end
		local due = {}
		for i = #sleeping, 1, -1 do
			if sleeping[i].at <= clock then
				table.insert(due, table.remove(sleeping, i))
			end
		end
		for _, one in due do
			task.spawn(one.co)
		end
	end
end

local function any(): any -- stands for whatever the test doesn't look at
	return setmetatable({}, { __index = function()
		return any()
	end, __call = function()
		return any()
	end })
end

local function world(screen: { X: number, Y: number }?, drop: string?, touch: boolean?)
	sleeping = {}
	local w = { made = {}, loadedX = {}, downloads = 0.5, preloaded = 0 } :: any
	local onSpawn
	local root = { Position = Vector3.new(0, 3, 0) }
	w.root = root
	local character = {
		FindFirstChild = function()
			return root
		end,
		WaitForChild = function()
			return root
		end,
	}
	w.player = {
		Character = character,
		GameplayPaused = false,
		WaitForChild = any,
		GetAttribute = function(_, name)
			return if name == "BroughtTo" then w.by else nil
		end,
		GetAttributeChangedSignal = function(_, name)
			return { Connect = function(_, fn)
				if name ~= "BroughtTo" then
					return
				end
				w.bring = function(by)
					w.by = by
					task.spawn(fn)
				end
			end }
		end,
		CharacterAdded = { Connect = function(_, fn)
			onSpawn = fn
		end },
	}
	w.respawn = function()
		task.spawn(onSpawn, character)
	end
	local function part(name, x)
		return { MeshId = name, TextureID = "", Name = name, Transparency = 0, Position = Vector3.new(x, 0, 0), Size = Vector3.one, IsA = function(_, class)
			return class == "MeshPart"
		end }
	end
	local services = {
		Players = { LocalPlayer = w.player },
		TweenService = { Create = any },
		UserInputService = { TouchEnabled = touch == true },
		RunService = { Heartbeat = { Connect = function(_, fn)
			beat = fn
			return { Disconnect = function()
				beat = nil
			end }
		end } },
		TeleportService = { GetLocalPlayerTeleportData = function()
			return w.trip
		end, SetTeleportGui = function() end },
		GuiService = { SetGameplayPausedNotificationEnabled = function(_, on)
			w.robloxSign = on
		end },
		ContentProvider = { PreloadAsync = function(_, list)
			task.wait(w.downloads)
			w.preloaded += #list
		end },
	} :: any
	local modules = {
		Places = { holds = function()
			return true
		end },
		Worlds = { HOME = 0, get = function() end },
		World2Layout = { contains = function(at)
			return at.X > 9000
		end },
		State = { received = false, plotInfo = function()
			return w.plot
		end },
		Bubble = { create = function()
			w.sign = { frame = { Visible = false } }
			return w.sign
		end },
		Components = { screen = function()
			return nil, nil
		end },
		-- as if every picture was uploaded, but for `drop`
		UIArt = luau.load(luau.compile((string.gsub(fs.readFile("src/shared/Config/UIArt.luau"), "([%w_]+) = { id = \"%d*\"", function(name)
			return name .. (if name == drop then ' = { id = ""' else ' = { id = "1"')
		end))), { environment = setmetatable({ Vector2 = any(), Rect = any() } :: any, { __index = getfenv() }) })(),
	} :: any
	w.state = modules.State
	-- `require(script.Parent.X)`: a path that remembers its last name
	local function node(name: string): any
		return setmetatable({ last = name }, { __index = function(_, key)
			if key == "WaitForChild" then
				return function(_, child)
					return node(child)
				end
			end
			return node(key)
		end })
	end
	local function load(path: string)
		return luau.load(luau.compile(fs.readFile(path)), { debugName = path, environment = setmetatable({
			game = { GetService = function(_, name)
				return services[name]
			end },
			print = function() end,
			workspace = {
				DistributedGameTime = 0,
				Raycast = function(_, from, way)
					if way.Y > 0 and way.X < 0 and w.noWall then
						return nil -- the rock on one side of the cave isn't there yet
					end
					return if w.loadedX[from.X] then {} else nil
				end,
				GetDescendants = function()
					return { part("Tree", 5000), part("Tree", 5010), part("Rock", 5020), part("Far", 9000) }
				end,
			},
			script = node("script"),
			require = function(what)
				return assert(modules[what.last], what.last)
			end,
			task = task,
			os = { clock = function()
				return clock
			end },
			Instance = { new = function()
				local made = setmetatable({ AbsoluteSize = screen or { X = 1600, Y = 740 }, ImageTransparency = 0 }, { __index = any })
				table.insert(w.made, made)
				return made
			end },
			RaycastParams = { new = function()
				return {}
			end },
			Enum = any(), UDim2 = any(), Vector2 = any(), Color3 = any(), ColorSequence = any(), ColorSequenceKeypoint = any(), Font = any(), TweenInfo = any(),
			Vector3 = Vector3,
		} :: any, { __index = getfenv() }) } :: any)()
	end
	w.screen = load("src/shared/LoadingScreen.luau")
	modules.LoadingScreen = w.screen
	services.ReplicatedStorage = node("ReplicatedStorage")
	w.loading = load("src/client/Loading.luau")
	w.look = function() -- which look is up: "Farm", "Portal" or nil
		for _, inst in w.made do
			if (inst.Name == "Farm" or inst.Name == "Portal") and inst.Visible == true then
				return inst.Name
			end
		end
		return nil
	end
	w.shown = function()
		return w.screen.isShown()
	end
	return w
end

local function joined()
	local w = world()
	w.state.received = true
	w.loadedX[0] = true
	w.loading.start(w.player)
	pass(12)
	assert(not w.shown(), "still joining")
	return w
end

do -- from a world in another place: a slow phone, where neither the rock nor the models come in
	local w = world()
	w.trip, w.noWall, w.downloads = { trip = {} }, true, 100
	w.state.received, w.loadedX[10000] = true, true
	w.root.Position = Vector3.new(10000, 5, 0)
	w.screen.joining = w.screen.hold("Traveling", 0)
	w.loading.start(w.player)
	pass(4)
	check("another place: covered while its rock may still come", w.shown())
	pass(4)
	check("another place: open after 8 seconds at most", not w.shown())
	w = world()
	w.trip, w.state.received = { trip = {} }, true
	w.loadedX[10000] = true
	w.root.Position = Vector3.new(10000, 5, 0)
	w.screen.joining = w.screen.hold("Traveling", 0)
	w.loading.start(w.player)
	pass(0.8)
	check("another place: covered until the rock is drawn", w.shown())
	pass(0.7)
	check("another place: and then open at once", not w.shown())
end
do -- joining
	local w = world()
	w.plot = { cframe = { Position = Vector3.new(5000, 0, 0) } }
	w.screen.joining = w.screen.hold("Welcome", 0)
	w.loading.start(w.player)
	check("Roblox's own pause screen is off", w.robloxSign == false)
	local told = false
	w.screen.whenClear(function()
		told = true
	end)
	pass(3)
	w.state.received = true
	w.loadedX[0] = true
	pass(1)
	check("joining: covered until the player is on their farm", w.shown() and w.look() == "Farm")
	w.root.Position = Vector3.new(5000, 3, 0)
	pass(1)
	check("joining: covered until the farm's ground is there", w.shown() and not told)
	w.loadedX[5000] = true
	pass(0.5)
	check("joining: covered until the models are there", w.shown())
	pass(1)
	check("joining: then it goes, and the messages show", not w.shown() and told)
	check("each model is loaded once, and only what is near", w.preloaded == 2, w.preloaded)
end
do
	local w = world()
	w.loading.start(w.player)
	pass(40)
	check("joining: goes by itself when nothing ever loads", not w.shown())
end
do -- a portal
	local w = joined()
	local coveredFirst, result = false, nil
	task.spawn(function()
		result = w.loading.travel("Going", nil, function()
			coveredFirst = w.shown() and w.look() == "Portal"
			task.wait(2)
			w.root.Position = Vector3.new(5000, 3, 0)
			w.player.GameplayPaused = true
			return { ok = true }
		end, 1)
	end)
	pass(1)
	check("portal: covered before the server is asked", coveredFirst)
	check("portal: a second trip doesn't start", w.loading.travel("Again", nil, error) == nil)
	w.loadedX[5000] = true
	pass(3)
	check("portal: covered while Roblox has the game paused", w.shown() and result == nil)
	w.player.GameplayPaused = false
	pass(1.5)
	check("portal: open once it is all there", not w.shown() and result.ok)
	pass(1)
	check("nothing moves or shows behind the game", w.look() == nil and beat == nil)
	w.player.GameplayPaused = true
	pass(0.3)
	check("a short pause while walking shows nothing", not w.sign.frame.Visible)
	pass(0.5)
	check("a longer one shows the small sign, not the screen", w.sign.frame.Visible and not w.shown())
	w.player.GameplayPaused = false
	pass(0.2)
	check("and it goes with the pause", not w.sign.frame.Visible)
end
do
	local w = joined()
	w.downloads = 100
	local start, took = clock, nil
	task.spawn(function()
		w.loading.travel("Going", nil, function()
			w.root.Position = Vector3.new(5000, 3, 0)
			w.loadedX[5000] = true
			return { ok = true }
		end)
		took = clock - start
	end)
	pass(9)
	check("portal: never waits long for models that don't load", took ~= nil and took < 7.5 and not w.shown(), took)
	task.spawn(function()
		w.loading.travel("Going", nil, function()
			return { ok = false }
		end)
	end)
	pass(0.6)
	check("a refused trip opens the screen at once", not w.shown())
end
do -- the cave of World 2
	local w = joined()
	w.noWall = true
	local function trip()
		task.spawn(function()
			w.loading.travel("Going", nil, function()
				w.root.Position = Vector3.new(10000, 5, 0)
				w.loadedX[10000] = true
				return { ok = true }
			end, 2)
		end)
	end
	trip()
	pass(5)
	check("cave: covered while rock is missing on one side", w.shown())
	w.noWall = false
	pass(0.8)
	check("cave: and until it can be drawn", w.shown())
	pass(3)
	check("cave: then it opens", not w.shown())
	w.root.Position, w.noWall = Vector3.new(0, 3, 0), true
	trip()
	pass(16)
	check("cave: opens by itself when the rock never comes", not w.shown())
end
do -- My Farm and Market
	local w = joined()
	local ever = false
	local function go(seconds)
		return function()
			task.wait(seconds)
			ever = ever or w.shown()
			return { ok = true }
		end
	end
	task.spawn(function()
		w.loading.travel("Home", Vector3.new(0, 0, 0), go(0.3))
	end)
	pass(2)
	check("a short trip over loaded land isn't covered", not ever and not w.shown())
	task.spawn(function()
		w.loading.travel("Home", Vector3.new(0, 0, 0), go(2))
	end)
	pass(1.5)
	check("a slow one is, after a moment", w.shown())
	pass(5)
	check("and opens again", ever and not w.shown())
	task.spawn(function()
		w.loading.travel("Home", Vector3.new(777, 0, 0), go(0.1))
	end)
	pass(0.2)
	check("a trip to land that isn't loaded is covered at once, by the farm", w.shown() and w.look() == "Farm")
	pass(5)
	w.root.Position = Vector3.new(777, 3, 0)
	w.respawn()
	check("respawning on land that isn't loaded is covered", w.shown())
	w.loadedX[777] = true
	pass(3)
	check("until it is there", not w.shown())
	w.respawn()
	check("respawning on loaded land isn't", not w.shown())
end

do -- brought to an admin
	local w = joined()
	w.bring("Boss")
	pass(0.5)
	check("brought: covered before they are moved", w.shown())
	check("brought: no trip of their own meanwhile", w.loading.travel("Home", nil, error) == nil)
	w.root.Position = Vector3.new(5000, 3, 0)
	w.bring(nil)
	pass(1)
	check("brought: covered until the ground is there", w.shown())
	w.loadedX[5000] = true
	pass(3)
	check("brought: then it opens", not w.shown())
	w.bring("Boss")
	pass(1)
	w.bring(nil)
	pass(4)
	check("brought: opens again when they weren't moved after all", not w.shown())
	w.bring("Boss")
	pass(25)
	check("brought: opens by itself when the server says nothing more", not w.shown())
	w.bring(nil)
	pass(1)
	check("brought: and stays open", not w.shown())
end

do -- the sharp pieces
	local function count(w, name: string): number
		local n = 0
		for _, inst in w.made do
			if type(rawget(inst, "Name")) == "string" and string.match(inst.Name, "^" .. name .. "%d+$") and inst.Visible ~= false then
				n += 1
			end
		end
		return n
	end
	local function farm(screen, drop: string?, touch: boolean?)
		local w = world(screen, drop, touch)
		w.screen.hold("Hi", 0)
		return count(w, "Farm4K_"), count(w, "Farm_"), count(w, "Sign_")
	end
	local large, small, sign = farm({ X = 3840, Y = 2160 })
	check("a 4K screen gets the 4K farm and sign", large == 12 and small == 0 and sign == 2)
	large, small, sign = farm({ X = 850, Y = 390 })
	check("a phone doesn't load them", large == 0 and small == 4 and sign == 0)
	large, small = farm({ X = 1080, Y = 810 }, nil, true)
	check("nor does a tablet", large == 0 and small == 4)
	large, small = farm({ X = 1180, Y = 820 }, nil, true)
	check("nor a larger tablet, whose picture is over 1400 wide", large == 0 and small == 4)
	large, small = farm({ X = 3840, Y = 2160 }, "Farm4K_7")
	check("with one missing the smaller ones show", large == 0 and small == 4)
	local w = world({ X = 3840, Y = 2160 })
	w.screen.hold("Hi", 0, 1)()
	pass(1)
	w.screen.hold("Hi", 0, 2)
	check("the portal has its swirl, and only the world it goes to", count(w, "Swirl_") == 16 and count(w, "World_2_") == 4 and count(w, "World_1_") == 0)
end

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
