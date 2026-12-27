-- Plays the tutorial with the real Guide and Steps against a small stand-in for Roblox.
--   lune run tests/tutorial/check.luau
-- 1. A new player who only does what the note says gets through every step, in order.
-- 2. Every look at the game gives something to do, whatever the player has or lacks.
-- 3. Leaving half way goes on from there. Everyone gets it once more in a new round.
-- 4. Players who have been playing get through it too, whatever they have: at the level
--    limit, with full troughs, without coins, with their animals in the bag or run off.
-- 5. A step that can't be done ends by itself, and nothing can be skipped.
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
	local g: any = { attributes = { TicketsZone1 = 1, BucketWater = 0 }, items = {}, farm = {}, playing = false, position = plot.front, sent = {}, feedPrice = load("src/shared/Config/Feed").BAGS[1].price }
	game_ = g
	g.state = {
		coins = 0,
		inventory = { trough_plastic = 1, feedtrough_plastic = 1 },
		goods = {},
		animals = {},
		freeTicket = false,
		levels = { speed = { level = 1, xp = 0, limit = 50 }, strength = { level = 1, xp = 0, limit = 50 } },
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
		g.state.tutorial = Tutorial.at(payload.step, g.state.tutorial.replay)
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
	stubs["src/client/UI/NamingScreen"] = { isOpen = function()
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
		local text = g.note.detail
		if string.find(text, "animal") then
			s.animals[1].placed = { x = 0, z = 0 }
			table.clear(g.farm)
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
			s.levels.speed.xp += 5
		elseif g.label == "Mechanical bull" then
			s.levels.strength.level += 1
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
			table.insert(s.animals, { uid = "a", variant = "Duck_Mallard" })
		elseif g.label == "Your well" then
			g.attributes.BucketWater = 100
		elseif g.label == "Water trough" then
			g.attributes.BucketWater = 0
			trough("Water").Water += if g.thirsty then 0 else 100
		elseif g.label == "Ready!" then
			g.farm[1].attributes.Grow, s.goods.duck_feather = 0, 1
		elseif g.label == "Hank" then
			s.goods.duck_feather, s.coins = nil, s.coins + (if g.poor and s.coins == 0 then 60 else 130)
		elseif g.label == "Aemion" and string.find(g.note.text, "Buy") then
			s.coins -= g.feedPrice
			s.inventory.food_common = 1
		elseif g.label == "Food trough" then
			trough("Feed").Feed += 100
			s.inventory.food_common = nil
		elseif g.label == "Your animal" then
			s.animals[1].placed = nil
			g.farm = {}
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
	check("starts with the race, far from it: the Market button", g.hint == "Market" and g.note.step == "1 of 11", g.note.text)
	local order = playThrough(g)
	check("a new player gets through all of it in order", table.concat(order, " ") == everything, table.concat(order, " "))
	check("ends with a last word", g.note ~= nil and g.note.button == "Got it", g.note and g.note.text)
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
	g.state.animals = { { uid = "a", variant = "Duck_Mallard", placed = { x = 0, z = 0 } } }
	g.start()
	check("goes on where they left", g.note.step == "6 of 11", g.note.text)
end
do
	local g = newGame()
	g.state.tutorial = Tutorial.at(Tutorial.DONE)
	g.start()
	check("nothing for a player who is done", g.note == nil)
end

-- Someone who has been playing: `change` makes them who they are.
local function veteran(change: ((any) -> ())?)
	local g = newGame()
	local s = g.state
	s.tutorial = Tutorial.load({ step = Tutorial.DONE }, false)
	s.coins, s.goods, s.inventory = 5000, { duck_feather = 3 }, { food_common = 2 }
	s.animals = { { uid = "a", variant = "Duck_Mallard", placed = { x = 0, z = 0 } } }
	s.levels.speed.level, s.levels.strength.level = 40, 40
	g.farm = { model(plot.center, { Variant = "Duck_Mallard", AnimalName = "Duck", Grow = 30 }) }
	g.items = {
		model(plot.center, { ItemId = "trough_plastic", TroughActive = true, Water = 50 }),
		model(plot.center, { ItemId = "feedtrough_plastic", TroughActive = true, Feed = 50 }),
	}
	g.attributes.TicketsZone1 = 0
	if change then
		change(g)
	end
	g.start()
	return g
end
local function goesThrough(name: string, change: ((any) -> ())?, expected: string)
	local g = veteran(change)
	local order = playThrough(g)
	check(name, table.concat(order, " ") == expected, table.concat(order, " "))
	return g
end
do
	local g = veteran()
	check("a player from before starts at the race, with nothing to skip it", g.note.step == "1 of 11" and g.note.button == nil)
	pass(5)
	check("and has to finish one", g.state.tutorial.step == "race")
end
local usual = "race bull water market feed done"
goesThrough("they do again what costs them nothing", nil, usual)
goesThrough("at the level limit: no training", function(g)
	g.state.levels.speed.level, g.state.levels.strength.level = 50, 50
end, "water market feed done")
goesThrough("full troughs: nothing to pour", function(g)
	g.items[1].attributes.Water, g.items[2].attributes.Feed = 200, 200
end, "race bull market done")
goesThrough("a herd that drinks as fast as they pour", function(g)
	g.thirsty = true
end, usual)
goesThrough("no troughs, coins, items or feed", function(g)
	g.items, g.state.coins, g.state.goods, g.state.inventory = {}, 0, {}, { trough_plastic = 1, feedtrough_plastic = 1 }
end, "race bull water collect sell market buy feed done")
goesThrough("animals in the bag", function(g)
	g.state.animals[1].placed, g.farm = nil, {}
end, "race bull place water market feed done")
goesThrough("animals that ran off", function(g)
	g.state.animals[1].placed.loose = true
	g.farm[1].attributes.Loose = true
end, "race bull place water market feed done")
goesThrough("a player who skipped it all and has nothing", function(g)
	g.state.animals, g.farm, g.items, g.state.goods, g.state.coins = {}, {}, {}, {}, 0
	g.state.inventory = { trough_plastic = 1, feedtrough_plastic = 1 }
	g.state.freeTicket = true
end, everything)
do
	local g = veteran()
	for i = 1, 4 * 60 * 9 do
		g.position += Vector3.new(if i % 2 == 0 then 3 else -3, 0, 0)
		pass(0.25)
	end
	check("nine minutes in a step: still in it", g.state.tutorial.step == "race")
	pass(60 * 60)
	check("standing still doesn't count", g.state.tutorial.step == "race")
	for i = 1, 4 * 60 * 2 do
		g.position += Vector3.new(if i % 2 == 0 then 3 else -3, 0, 0)
		pass(0.25)
	end
	check("but after ten of walking it ends", g.state.tutorial.step == "bull")
end
do
	local g = veteran(function(g)
		g.state.tutorial = Tutorial.at(Tutorial.DONE)
	end)
	g.state.tutorial = Tutorial.at("race", true)
	g.push()
	pass(1)
	check("the Admin menu's replay starts right away", g.note ~= nil and g.note.step == "1 of 11")
end

---------------------------------------------------------------------------
-- Every mix of having and lacking things
do
	local flags = { "inWorld1", "nearMarket", "nearFarm", "hasFarm", "inBarn", "hasTicket", "freeTicket", "ownsWaterTrough", "ownsFeedTrough", "building" }
	local spots = {}
	for _, name in { "race", "bull", "portal", "seller", "gate", "loose", "wild", "barn", "well", "hank", "stall", "water", "feed" } do
		spots[name] = Vector3.zero
	end
	local rng, looks, bad = 12345, 0, nil
	local function some(n: number): number
		rng = (rng * 1103515245 + 12345) % 2147483648
		return rng // 65536 % n
	end
	for _ = 1, 60000 do
		local look: any = { at = spots, bucketWater = some(2) * 50, ticketPrice = 150, troughPrice = 500, inBag = some(2), feedPrice = 100, feedName = "Gourmet Harvest Medley", counts = {} }
		for _, key in { "speed", "strength", "zone", "animals", "placed", "water", "feed", "poured", "fed", "goods", "bags" } do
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
			if not ok or #view.text < 8 or #view.text > 34 or #(view.detail or "") > 44 then
				bad = bad or (step .. ": " .. (if ok then view.text else tostring(view)))
			end
		end
	end
	check("every look gives something to do, in few words", bad == nil, bad or looks)
end
do
	local function is(saved, step, replay)
		return saved.step == step and saved.replay == replay and saved.round == Tutorial.ROUND
	end
	check("a save from before the tutorial", is(Tutorial.load(nil, false), "race", true))
	check("one who never began", is(Tutorial.load(nil, true), "race", nil))
	check("finished or skipped the first round: once more", is(Tutorial.load({ step = "done" }, false), "race", true))
	check("half way in the first round: only what they haven't done", is(Tutorial.load({ step = "sell" }, false), "race", nil))
	check("done in this round stays done", is(Tutorial.load(Tutorial.at("done"), false), "done", nil))
	check("half way in this round stays there", is(Tutorial.load(Tutorial.at("sell", true), false), "sell", true))
	check("an unknown step ends it", is(Tutorial.clean({ step = "gone" }), "done", nil))
	check("no shop without a line about it", #Steps.STALLS == #load("src/shared/Config/Shops"))
end

if failed > 0 then
	error(failed .. " failed")
end
