-- Plays the tutorial with the real Guide and Steps against a small stand-in for Roblox.
--   lune run tests/tutorial/check.luau
-- 1. A new player who only does what the note says gets through every step, in order.
-- 2. Every look at the game gives something to do, whatever the player has or lacks.
-- 3. Leaving half way goes on from there, and nobody with animals gets it unasked.
-- 4. An admin's replay doesn't count what they already have, and Skip works.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- Modules: a path stands for a ModuleScript, `require` runs the file
---------------------------------------------------------------------------
local clock = 1000
local sleeping = {}
local fakeTask = {}
function fakeTask.spawn(f, ...)
	local co = if type(f) == "thread" then f else coroutine.create(f)
	local ok, err = coroutine.resume(co, ...)
	assert(ok, err)
	return co
end
function fakeTask.wait(s)
	table.insert(sleeping, { at = clock + (s or 0), co = coroutine.running() })
	return coroutine.yield()
end
local function pass(seconds: number)
	local stop = clock + seconds
	while clock < stop do
		clock += 0.05
		for i = #sleeping, 1, -1 do
			if sleeping[i].at <= clock then
				fakeTask.spawn(table.remove(sleeping, i).co)
			end
		end
	end
end

local stubs: { [string]: any } = {}
local loaded: { [string]: any } = {}
local services: { [string]: any } = {}
local fakeWorkspace: any = {}
local function quiet()
	return { Connect = function() end }
end
services.CollectionService = { GetTagged = function()
	return {}
end, GetInstanceAddedSignal = quiet, GetInstanceRemovedSignal = quiet }
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "IsA" or key == "GetChildren" then
				return function()
					return {}
				end
			elseif key == "Parent" then
				return node(string.match(path, "^(.*)/[^/]+$") :: string)
			elseif key == "WaitForChild" or key == "FindFirstChild" then
				return function(_, name)
					return node(path .. "/" .. name)
				end
			end
			return node(path .. "/" .. key)
		end,
	})
end
services.ReplicatedStorage = setmetatable({}, {
	__index = function(_, key)
		return if key == "Shared" then node("src/shared") else function(_, name)
			return if name == "Shared" then node("src/shared") else nil
		end
	end,
})
local function load(path: string)
	if stubs[path] then
		return stubs[path]
	end
	if loaded[path] == nil then
		local file = if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
		loaded[path] = luau.load(luau.compile(fs.readFile(file)), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					return services[name] or {}
				end },
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				workspace = fakeWorkspace,
				task = fakeTask,
				os = { clock = function()
					return clock
				end, time = os.time },
				warn = function(...)
					check("no warnings", false, table.concat({ ... }, " "))
				end,
				Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = CFrame, Color3 = roblox.Color3, Enum = roblox.Enum,
				Instance = roblox.Instance, Rect = roblox.Rect, UDim2 = roblox.UDim2, UDim = roblox.UDim,
				ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint,
				NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
				RaycastParams = { new = function()
					return {}
				end },
				NumberRange = roblox.NumberRange, Font = roblox.Font, Random = { new = function()
					return {}
				end },
			},
		})()
	end
	return loaded[path]
end

---------------------------------------------------------------------------
-- The game around the guide
---------------------------------------------------------------------------
local Tutorial = load("src/shared/Config/Tutorial")
local Steps = load("src/client/Tutorial/Steps")
local WorldLayout = load("src/shared/Config/WorldLayout")
local World1Layout = load("src/shared/Config/World1Layout")
local plot = WorldLayout.PLOTS[2]

local function part(at)
	return { Position = at, CFrame = CFrame.new(at), IsA = function(_, class)
		return class == "BasePart"
	end }
end
local function model(at, attributes)
	return {
		Name = attributes.Name,
		at = at,
		attributes = attributes,
		IsA = function(_, class)
			return class == "Model"
		end,
		GetAttribute = function(_, key)
			return attributes[key]
		end,
		GetPivot = function(self)
			return if typeof(self.at) == "CFrame" then self.at else CFrame.new(self.at)
		end,
		GetBoundingBox = function(self)
			return CFrame.new(self.at), Vector3.new(2, 2, 2)
		end,
	}
end

local game_: any
local function newGame()
	table.clear(sleeping)
	loaded["src/client/Tutorial/Guide"] = nil
	local g: any = { attributes = { TicketsZone1 = 1, BucketWater = 0 }, items = {}, farm = {}, playing = false, position = plot.front, sent = {} }
	game_ = g
	g.state = {
		coins = 0,
		inventory = { trough_plastic = 1, feedtrough_plastic = 1 },
		goods = {},
		animals = {},
		freeTicket = false,
		levels = { speed = { level = 1, xp = 0 }, strength = { level = 1, xp = 0 } },
		tutorial = Tutorial.fresh(),
	}
	g.barn = model(plot.cframe, { BarnTier = 1 })
	local plotModel = { FindFirstChild = function(_, name)
		if name == "Barn" then
			return g.barn
		elseif name == "WellSpot" then
			return part(plot.center)
		end
		return { GetChildren = function()
			return g.items
		end }
	end }
	local changed = {}
	stubs["src/client/State"] = {
		received = true,
		current = g.state,
		plotInfo = function()
			return plot
		end,
		plotModel = function()
			return plotModel
		end,
		Changed = { Connect = function(_, f)
			table.insert(changed, f)
		end },
	}
	function g.push()
		for _, f in changed do
			f()
		end
	end
	stubs["src/client/Net"] = { request = function(_, payload)
		table.insert(g.sent, payload.step)
		g.state.tutorial = { step = payload.step, replay = g.state.tutorial.replay }
		g.push()
		return { ok = true }
	end }
	stubs["src/client/Harvest"] = { SIGN_SIZE = 3, isReady = function(m)
		return m.attributes.Grow >= 60
	end }
	stubs["src/client/Build/AnimalPlacer"] = { active = false }
	stubs["src/client/Build/BuildMode"] = { active = false }
	stubs["src/client/Chase/Controller"] = { isBusy = function()
		return false
	end }
	stubs["src/client/Chase/Scout"] = { animals = function()
		return { model(World1Layout.toWorld(0, 0, -200), { Name = "Turkey_Bronze" }), model(World1Layout.toWorld(30, 0, -230), { Name = "Duck_Mallard" }) }
	end }
	stubs["src/client/Training/Controller"] = { isActive = function()
		return g.playing
	end }
	stubs["src/client/UI/AnimalPanel"] = { animals = function()
		return g.farm
	end }
	stubs["src/client/UI/AreYouSure"] = { ask = function(question)
		g.question = question
	end }
	stubs["src/client/UI/NamingScreen"] = { isOpen = function()
		return false
	end }
	stubs["src/client/UI/Window"] = { isOpen = function()
		return false
	end }
	stubs["src/client/UI/Hud"] = { setHint = function(id)
		g.hint = id
	end }
	stubs["src/client/UI/TutorialCard"] = { show = function(note)
		g.note = note
	end, hide = function()
		g.note = nil
	end }
	stubs["src/client/Tutorial/Pointer"] = { set = function(at, label)
		g.at, g.label = at, label
	end }
	services.UserInputService = { TouchEnabled = false, KeyboardEnabled = true }
	fakeWorkspace.FindFirstChild = function()
		return nil
	end
	g.player = {
		GetAttribute = function(_, key)
			return g.attributes[key]
		end,
		Character = {
			FindFirstChild = function()
				return part(g.position)
			end,
			GetPivot = function()
				return CFrame.new(g.position)
			end,
		},
	}
	function g.start()
		load("src/client/Tutorial/Guide").start(g.player)
		pass(0.1)
	end
	return g
end

-- Does what the note says, like a player who has never seen the game.
local function obey(g)
	local s = g.state
	if g.hint == "Market" then
		g.position = Vector3.new(0, 3, 44)
	elseif g.hint == "Home" then
		g.position, g.attributes.World1Zone = plot.cframe * Vector3.new(0, 3, -58), nil
	elseif g.hint == "Inventory" then
		local text = g.note.text
		if string.find(text, "Animals") then
			s.animals[1].placed = { x = 0, z = 0 }
			g.farm = { model(plot.center, { Variant = "Duck_Mallard", AnimalName = "Duck", Grow = 30 }) }
		else
			local id = if string.find(text, "water") then "trough_plastic" else "feedtrough_plastic"
			s.inventory[id] = nil
			table.insert(g.items, model(plot.center, { ItemId = id, TroughActive = true, Water = 0, Feed = 0 }))
		end
	elseif g.at then
		g.position = Vector3.new(g.at.X, 3, g.at.Z)
		local function trough(key)
			for _, item in g.items do
				if string.find(item.attributes.ItemId, if key == "Feed" then "^feed" else "^trough") then
					return item.attributes
				end
			end
			return nil
		end
		if g.label == "Rooster race" then
			s.levels.speed.xp = 5
		elseif g.label == "Mechanical bull" then
			s.levels.strength.level = 2
		elseif g.label == "World portal" then
			g.position, g.attributes.World1Zone = World1Layout.ARRIVAL_CFRAME.Position, 0
		elseif g.label == "Zone 1" then
			g.position, g.attributes.World1Zone, g.attributes.TicketsZone1 = World1Layout.toWorld(0, 3, -80), 1, 1
		elseif g.label == "Wild animal" then
			if not g.escaped then
				-- The first one gets away, and they leave the zone: the ticket is used up.
				g.escaped = true
				g.position, g.attributes.World1Zone, g.attributes.TicketsZone1, s.freeTicket = World1Layout.toWorld(0, 3, 0), 0, 0, true
			else
				g.attributes.LeadingAnimal = "Duck"
			end
		elseif g.label == "Tilly" then
			s.freeTicket, g.attributes.TicketsZone1 = false, 1
		elseif g.label == "Meadow Gate" then
			g.position, g.attributes.World1Zone, g.attributes.LeadingAnimal, g.attributes.TicketsZone1 = World1Layout.toWorld(0, 3, 0), 0, nil, 0
			table.insert(s.animals, { uid = "a" })
		elseif g.label == "Your well" then
			g.attributes.BucketWater = 100
		elseif g.label == "Water trough" then
			trough("Water").Water, g.attributes.BucketWater = 100, 0
		elseif g.label == "Ready!" then
			g.farm[1].attributes.Grow, s.goods.duck_feather = 0, 1
		elseif g.label == "Hank" then
			s.goods.duck_feather, s.coins = nil, s.coins + (if g.poor and s.coins == 0 then 60 else 130)
		elseif g.label == "Aemion" and string.find(g.note.text, "Buy") then
			s.coins -= 100
			s.inventory.food_common = 1
		elseif g.label == "Food trough" then
			trough("Feed").Feed, s.inventory.food_common = 100, nil
		end
	end
	if g.farm[1] then
		g.farm[1].attributes.Grow += 1
	end
	g.push()
	pass(1)
end

local function playThrough(g): { string }
	local order = {}
	for _ = 1, 400 do
		if g.state.tutorial.step ~= order[#order] then
			table.insert(order, g.state.tutorial.step)
		end
		if g.state.tutorial.step == Tutorial.DONE then
			break
		end
		obey(g)
	end
	return order
end

---------------------------------------------------------------------------
local everything = table.concat(Tutorial.STEPS, " ") .. " done"
do
	local g = newGame()
	g.start()
	check("starts with the race, far from it: the Market button", g.hint == "Market" and g.note.step == "Step 1 of 11", g.note.text)
	local order = playThrough(g)
	check("a new player gets through all of it in order", table.concat(order, " ") == everything, table.concat(order, " "))
	check("ends with a last word", g.note ~= nil and g.note.button == "Got it", g.note and g.note.title)
	pass(30)
	check("which goes away by itself", g.note == nil and g.at == nil and g.hint == nil)
end
do
	local g = newGame()
	g.poor = true
	g.start()
	local order = playThrough(g)
	check("too few coins for feed: sells more first", table.concat(order, " ") == everything)
end
do
	local g = newGame()
	g.start()
	g.playing = true
	g.state.levels.speed.xp = 5
	pass(5)
	check("nothing shows or moves on during a round", g.note == nil and g.at == nil and g.state.tutorial.step == "race")
	g.playing = false
	pass(3)
	check("the round counts afterwards", g.state.tutorial.step == "bull")
end
do
	local g = newGame()
	g.state.tutorial = { step = "water" }
	g.state.animals = { { uid = "a", placed = { x = 0, z = 0 } } }
	g.start()
	check("goes on where they left", g.note.step == "Step 6 of 11", g.note.title)
end
do
	local g = newGame()
	g.state.tutorial = { step = Tutorial.DONE }
	g.start()
	check("nothing for a player who is done", g.note == nil)
	g.state.coins, g.state.goods, g.state.animals = 5000, { duck_feather = 3 }, { { uid = "a", placed = { x = 0, z = 0 } } }
	g.state.levels.speed.level = 40
	g.state.tutorial = { step = "race", replay = true }
	g.push()
	pass(5)
	check("a replay waits for a real race", g.state.tutorial.step == "race" and g.note ~= nil)
	g.state.levels.speed.xp = 10
	pass(3)
	check("and goes on after one", g.state.tutorial.step == "bull")
	for _ = 1, 10 do
		if g.state.tutorial.step ~= Tutorial.DONE then
			g.note.onButton()
			g.question.no()
			pass(1)
		end
	end
	check("skipping step by step gets to the end", g.state.tutorial.step == Tutorial.DONE and g.note == nil, table.concat(g.sent, " "))
	g.state.tutorial = { step = "race", replay = true }
	g.push()
	pass(1)
	g.note.onButton()
	g.question.yes()
	pass(1)
	check("a second replay, skipped at once", g.state.tutorial.step == Tutorial.DONE and g.note == nil)
end

---------------------------------------------------------------------------
-- Every mix of having and lacking things
do
	local flags = { "inWorld1", "nearMarket", "nearFarm", "hasFarm", "inBarn", "hasTicket", "freeTicket", "ownsWaterTrough", "ownsFeedTrough", "building" }
	local spots = {}
	for _, name in { "race", "bull", "portal", "seller", "gate", "wild", "barn", "well", "hank", "stall", "water", "feed" } do
		spots[name] = Vector3.zero
	end
	local rng, looks, bad = 12345, 0, nil
	local function some(n: number): number
		rng = (rng * 1103515245 + 12345) % 2147483648
		return rng // 65536 % n
	end
	for _ = 1, 60000 do
		local look: any = { at = spots, bucketWater = some(2) * 50, ticketPrice = 150, feedPrice = 100, feedName = "Mix", counts = {} }
		for _, key in { "speed", "strength", "zone", "animals", "placed", "water", "feed", "goods", "bags" } do
			look.counts[key] = some(2)
		end
		look.counts.stalls, look.counts.coins = some(5), some(4) * 60
		for _, flag in flags do
			look[flag] = some(2) == 1
		end
		look.leading = if some(4) == 0 then "Duck" else nil
		look.waterTrough = if some(2) == 0 then { at = Vector3.zero, works = some(2) == 0 } else nil
		look.feedTrough = if some(2) == 0 then { at = Vector3.zero, works = some(2) == 0 } else nil
		look.harvest = if some(2) == 0 then { name = "Duck", at = Vector3.zero, ready = some(2) == 0, seconds = 12 } else nil
		look.stall = { id = Steps.STALLS[look.counts.stalls + 1], name = "Dusty" }
		for _, step in Tutorial.STEPS do
			looks += 1
			local ok, view = pcall(Steps.view, step, look)
			if not ok or #view.text < 10 or #view.text > 230 then
				bad = bad or (step .. ": " .. (if ok then view.text else tostring(view)))
			end
		end
	end
	check("every look gives something to do", bad == nil, bad or looks)
end
do
	check("a save from before: a player with animals is left alone", Tutorial.clean(nil, false).step == Tutorial.DONE)
	check("one who never began gets it", Tutorial.clean(nil, true).step == "race")
	check("an unknown step ends it", Tutorial.clean({ step = "gone" }, true).step == Tutorial.DONE)
	check("no shop without a line about it", #Steps.STALLS == #load("src/shared/Config/Shops"))
end

if failed > 0 then
	error(failed .. " failed")
end
