-- One game server for tests, on a clock of its own: the real main script, PlayerData,
-- AnimalService, GoodsService, LeadService, FarmAnimalService, LeashService, RideService, LevelService,
-- TravelService and TradeService, with stand-ins for Roblox, the farm plots and the other services.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local World = {}
-- Lune's own CFrame.lookAt looks the other way.
local CFrame = setmetatable({ lookAt = function(at: any, to: any): any
	local way = to - at
	return roblox.CFrame.new(at) * roblox.CFrame.Angles(0, math.atan2(-way.X, -way.Z), 0)
end }, { __index = roblox.CFrame })
World.vector = roblox.Vector3.new

-------------------------------------------------------------------------------
-- The clock: task.wait and the rest only move `now` on
-------------------------------------------------------------------------------
local now = 0
local queue: { { at: number, order: number, thread: thread, args: { any } } } = {}
local order = 0
World.errors = {} :: { string }
World.warnings = {} :: { string }

local DEAD = "dead" -- what a thread of a crashed server waits for
local function schedule(seconds: number, thread: thread, ...)
	order += 1
	table.insert(queue, { at = now + seconds, order = order, thread = thread, args = { ... } })
end
local function step(thread: thread, ...)
	local ok, seconds = coroutine.resume(thread, ...)
	if not ok then
		table.insert(World.errors, tostring(seconds) .. "\n" .. debug.traceback(thread))
	elseif coroutine.status(thread) == "suspended" and type(seconds) == "number" then
		schedule(math.max(seconds, 1 / 60), thread, seconds)
	elseif coroutine.status(thread) == "suspended" and seconds ~= DEAD then
		table.insert(World.errors, "waits for something that isn't on this clock\n" .. debug.traceback(thread))
	end
end
local function threadOf(f: any): thread
	return if type(f) == "thread" then f else coroutine.create(f)
end
local task = {}
function task.wait(seconds: number?)
	return coroutine.yield(seconds or 0)
end
function task.spawn(f: any, ...): thread
	local thread = threadOf(f)
	step(thread, ...)
	return thread
end
function task.delay(seconds: number, f: any, ...): thread
	local thread = threadOf(f)
	schedule(seconds, thread, ...)
	return thread
end
function task.defer(f: any, ...): thread
	return task.delay(0, f, ...)
end
World.task = task
function World.now(): number
	return now
end
-- Lets `seconds` go by.
function World.run(seconds: number)
	local stop = now + seconds
	while true do
		local best = nil
		for i, one in queue do
			if one.at <= stop and (not best or one.at < queue[best].at or (one.at == queue[best].at and one.order < queue[best].order)) then
				best = i
			end
		end
		if not best then
			break
		end
		local one = table.remove(queue, best) :: any
		now = math.max(now, one.at)
		step(one.thread, table.unpack(one.args))
	end
	now = stop
end

-------------------------------------------------------------------------------
-- The data store, shared by every server. Saves go through JSON
-------------------------------------------------------------------------------
-- slow(verb) -> seconds an answer takes; fails(n, key) -> "before", "after" (it was
-- written, but says it failed) or nil
function World.newStore(): any
	local store = { saved = {} :: { [string]: string }, writes = 0, calls = 0, slow = function(): number
		return 0.2
	end, fails = function(_n: number, _key: string): string?
		return nil
	end }
	function store.read(key: string): any
		return if store.saved[key] then serde.decode("json", store.saved[key]) else nil
	end
	function store:GetAsync(key: string): any
		task.wait(store.slow())
		return store.read(key)
	end
	function store:UpdateAsync(key: string, change: (any) -> any): any
		store.calls += 1
		local n = store.calls
		task.wait(store.slow())
		local how = store.fails(n, key)
		if how == "before" then
			error("502: API Services rejected request with error")
		end
		local new = change(store.read(key))
		if new ~= nil then
			store.saved[key] = serde.encode("json", new)
			store.writes += 1
		end
		if how == "after" then
			error("504: no answer in time")
		end
		return new
	end
	return store
end

-------------------------------------------------------------------------------
-- Stand-ins
-------------------------------------------------------------------------------
local anything: any
anything = setmetatable({}, { __index = function(_, key)
	return if type(key) == "number" then nil else anything
end, __call = function()
	return anything
end, __iter = function()
	return next, {}
end })

local function signal(): any
	local fns = {}
	return { Connect = function(_, f)
		table.insert(fns, f)
		return anything
	end, Fire = function(_, ...)
		for _, f in table.clone(fns) do
			task.spawn(f, ...)
		end
	end }
end

local Thing = {}
Thing.__index = Thing
local function thing(name: string): any
	return setmetatable({ Name = name, attributes = {}, pivot = roblox.CFrame.new() }, Thing)
end
function Thing.GetAttribute(self, name)
	return self.attributes[name]
end
function Thing.SetAttribute(self, name, value)
	self.attributes[name] = value
end
function Thing.GetJoinData(self)
	return { TeleportData = self.joinData }
end
function Thing.RequestStreamAroundAsync() end
function Thing.GetPivot(self)
	return self.pivot
end
function Thing.PivotTo(self, cframe)
	self.pivot = cframe
	if self.root then
		self.root.CFrame, self.root.Position = cframe, cframe.Position
	end
end
function Thing.GetExtentsSize()
	return roblox.Vector3.new(3, 5, 7)
end
function Thing.GetDescendants(self)
	return self.inside or {}
end
Thing.GetChildren = Thing.GetDescendants
function Thing.IsA(self, class)
	return class == "Model" or class == "BasePart"
end
function Thing.FindFirstChild(self, name)
	return if name == "HumanoidRootPart" then self.root else nil
end
function Thing.FindFirstChildOfClass(self, name)
	return if name == "Humanoid" then self.humanoid else nil
end

local random = { new = function(seed: number?)
	local state = seed or 7
	local function roll(): number
		state = (state * 16807) % 2147483647
		return state / 2147483647
	end
	return { NextNumber = function(_, a: number?, b: number?)
		return if a and b then a + roll() * (b - a) else roll()
	end, NextInteger = function(_, a: number, b: number)
		return a + math.floor(roll() * (b - a + 1))
	end }
end }

-------------------------------------------------------------------------------
-- A server
-------------------------------------------------------------------------------
-- Known beforehand: looking at files waits on Lune's own clock, not on this one.
local configs: { [string]: boolean } = {}
for _, file in fs.readDir("src/shared/Config") do
	configs[file] = true
end
local REAL = { "PlayerData", "AnimalService", "LeadService", "FarmAnimalService", "ReleaseService", "LeashService", "RideService", "BarnGateService", "LevelService", "TravelService", "PlaceTravel", "OfflineFarm", "GoodsService", "TradeService", "NewItemsService" }
local ids = 0

-- `swap`: other files to run in place of these, by path. `root`: the folder with the src of
-- another version of the game, for a server that runs that one.
-- `before`: gets the server and `run` when its scripts are still to start, to change what they find.
function World.newServer(store: any, swap: { [string]: string }?, root: string?, before: ((any, (string) -> any) -> ())?): any
	local server: any = { told = {}, named = {}, trade = {}, requests = {}, removed = 0, loose = 0, dead = false }
	local loaded: { [string]: any } = {}
	local tagged: { [string]: { [any]: boolean } } = {}
	local gone: { [string]: any } = {}
	local cameIn: { [string]: any } = {}
	local heartbeat, players = signal(), {}
	server.heartbeat = heartbeat
	local Players: any = { PlayerAdded = signal(), PlayerRemoving = signal(), GetPlayers = function()
		return table.clone(players)
	end }
	local closers: { () -> () } = {}
	local function of(list: any, tag: string): any
		list[tag] = list[tag] or signal()
		return list[tag]
	end
	local function newInstance(class: string): any
		local made = thing(class)
		made.Event, made.Triggered = signal(), signal()
		return made
	end
	local workspace: any = setmetatable({
		GetServerTimeNow = function()
			return now
		end,
		Raycast = function() end,
		Spherecast = function() end,
		Blockcast = function() end,
		FindFirstChild = function() end,
		FindFirstChildOfClass = function() end,
		FallenPartsDestroyHeight = -500,
	}, { __index = anything })
	local gameTable: any = { BindToClose = function(_, f)
		table.insert(closers, f)
	end }
	local services: any = {
		Players = Players,
		Workspace = workspace,
		DataStoreService = { GetDataStore = function()
			return { UpdateAsync = function(_, key, change)
				if server.dead then
					coroutine.yield(DEAD)
				end
				return store:UpdateAsync(key, change)
			end }
		end },
		HttpService = { GenerateGUID = function()
			ids += 1
			return string.format("%010d-test", ids)
		end },
		RunService = { Heartbeat = heartbeat, IsStudio = function()
			return false
		end },
		CollectionService = {
			AddTag = function(_, one, tag)
				tagged[tag] = tagged[tag] or {}
				tagged[tag][one] = true
				of(cameIn, tag):Fire(one)
			end,
			RemoveTag = function(_, one, tag)
				if tagged[tag] and tagged[tag][one] then
					tagged[tag][one] = nil
					of(gone, tag):Fire(one)
				end
			end,
			HasTag = function(_, one, tag)
				return tagged[tag] ~= nil and tagged[tag][one] == true
			end,
			GetTagged = function(_, tag)
				local list = {}
				for one in tagged[tag] or {} do
					table.insert(list, one)
				end
				return list
			end,
			GetInstanceAddedSignal = function(_, tag)
				return of(cameIn, tag)
			end,
			GetInstanceRemovedSignal = function(_, tag)
				return of(gone, tag)
			end,
		},
		TextService = { FilterStringAsync = function(_, name)
			task.wait(server.filterTakes or 0.1)
			return { GetNonChatStringForBroadcastAsync = function()
				return name
			end }
		end },
	}
	function Thing.Destroy(self)
		self.Parent = nil
		for tag, list in tagged do
			if list[self] then
				list[self] = nil
				of(gone, tag):Fire(self)
			end
		end
	end

	-- After server.dead = true (a crash) nothing on it goes on past its next wait or save.
	local ownTask = table.clone(task)
	function ownTask.wait(seconds: number?)
		local waited = coroutine.yield(seconds or 0)
		if server.dead then
			coroutine.yield(DEAD)
		end
		return waited
	end

	local run
	local function node(path: string): any
		return setmetatable({ path = path }, { __index = function(_, key)
			if key == "WaitForChild" then
				return function(_, name)
					return node(path .. "/" .. name)
				end
			elseif key == "FindFirstChild" then
				return function(_, name)
					local there = string.find(path, "^src/server") ~= nil or string.find(path, "Config$") ~= nil and configs[name .. ".luau"]
					return if there then node(path .. "/" .. name) else nil
				end
			elseif key == "IsA" then
				return function()
					return true
				end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/") :: string else path .. "/" .. key)
		end })
	end
	services.ReplicatedStorage = node("src")
	function gameTable.GetService(_, name)
		return services[name] or anything
	end
	server.services, server.game = services, gameTable
	local real = {}
	for _, name in REAL do
		real["src/server/Services/" .. name] = true
	end
	function run(path: string): any
		path = string.gsub(path, "^src/Shared", "src/shared")
		if loaded[path] == nil then
			local isServer = string.find(path, "^src/server/") ~= nil
			if isServer and not real[path] and path ~= "src/server/init.server" then
				loaded[path] = anything
				return anything
			end
			local at = (if root then root .. "/" else "") .. path
			local file = (if swap then swap[path] else nil) or at .. ".luau"
			if not fs.isFile(file) then
				file = at .. "/init.luau"
			end
			loaded[path] = luau.load(fs.readFile(file), {
				debugName = path,
				environment = {
					game = gameTable,
					workspace = workspace,
					script = node(if path == "src/server/init.server" then "src/server" else path),
					require = function(at)
						return if at == anything then anything else run(at.path)
					end,
					task = ownTask,
					os = setmetatable({ clock = function()
						return now
					end, time = function()
						return 1800000000 + math.floor(now)
					end }, { __index = os }),
					warn = function(...)
						table.insert(World.warnings, table.concat({ ... } :: any, " "))
					end,
					print = function() end,
					typeof = function(value)
						return if getmetatable(value) == Thing then "Instance" else roblox.typeof and roblox.typeof(value) or typeof(value)
					end,
					Instance = { new = newInstance },
					Random = random,
					Vector2 = roblox.Vector2,
					Vector3 = roblox.Vector3,
					CFrame = CFrame,
					Color3 = roblox.Color3,
					ColorSequence = roblox.ColorSequence,
					ColorSequenceKeypoint = roblox.ColorSequenceKeypoint,
					NumberSequence = roblox.NumberSequence,
					NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
					NumberRange = roblox.NumberRange,
					UDim = roblox.UDim,
					UDim2 = roblox.UDim2,
					Rect = roblox.Rect,
					Font = roblox.Font,
					BrickColor = roblox.BrickColor,
					Enum = roblox.Enum,
					PhysicalProperties = { new = function() end },
					RaycastParams = { new = function()
						return {}
					end },
					OverlapParams = { new = function()
						return {}
					end },
				},
			})()
			if loaded[path] == nil then
				loaded[path] = true
			end
		end
		return loaded[path]
	end

	-- TravelService only requires a world's layout once somebody travels or rides, and here that
	-- would be in the middle of a request: reading a file waits, and not on this clock.
	for file in configs do
		local name = string.match(file, "^(World%d+Layout)%.luau$")
		if name then
			run("src/shared/Config/" .. name)
		end
	end

	-- Animals without their meshes.
	loaded["src/shared/FinishLook"] = anything
	loaded["src/shared/AnimalClipBuilder"] = anything
	loaded["src/shared/Models/GroundSpill"] = anything
	loaded["src/shared/Models/Good"] = anything
	local AnimalNav = run("src/shared/AnimalNav")
	function AnimalNav.body()
		return { side = 2, spine = 2, height = 5 }
	end
	function AnimalNav.ground(_, _, fallback)
		return fallback
	end
	function AnimalNav.around()
		return {}
	end
	local Animals = run("src/shared/Animals")
	function Animals.build(variant, size, finish)
		local model = thing(variant)
		model:SetAttribute("Species", Animals.speciesOf(variant))
		model:SetAttribute("Size", size or 1)
		model:SetAttribute("Finish", finish)
		local mesh = thing("Mesh")
		mesh.Anchored, mesh.CFrame, mesh.Parent = true, roblox.CFrame.new(), model
		model.inside = { mesh }
		return model
	end

	loaded["src/server/StudioLeftovers"] = { clear = function()
		return 0
	end }
	loaded["src/server/WorldBuilder"] = { isBaked = function()
		return false
	end, build = function() end, keepOwnWorlds = function() end }
	loaded["src/server/Services/AdminList"] = { isListed = function()
		return false
	end, isAdmin = function()
		return false
	end }
	local Check = setmetatable({ finite = function(value)
		return type(value) == "number" and value == value and math.abs(value) ~= math.huge
	end, string = function(value)
		return if type(value) == "string" then value else nil
	end, int = function(value, min, max)
		return if type(value) == "number" and value % 1 == 0 and value >= min and value <= max then value else nil
	end }, { __index = anything })
	loaded["src/server/Services/Net"] = setmetatable({ check = Check, register = function(name, f)
		server.requests[name] = f
	end, notify = function(_, text)
		table.insert(server.told, text)
	end, fireClaimed = function(_, record)
		table.insert(server.named, record)
	end, fireTrade = function(player, info)
		server.trade[player] = info
	end, fail = function(message)
		return { ok = false, error = message }
	end, pushState = function() end, addStateProvider = function() end }, { __index = anything })

	loaded["src/server/Services/RestartService"] = { isStopover = function()
		return false
	end, start = function() end }

	-- Every player's plot, one after the other, with only a barn on it.
	local FarmPens, Progression = run("src/shared/FarmPens"), run("src/shared/Config/Progression")
	local plots: { [any]: any } = {}
	local PlayerData = run("src/server/Services/PlayerData")
	local count = 0
	loaded["src/server/Services/PlotService"] = setmetatable({
		LayoutChanged = { Event = signal() },
		penMovers = {},
		claim = function(player)
			local data = PlayerData.get(player)
			if data then
				count += 1
				data.barn = data.barn or { x = 0, z = 20, yaw = 0 }
				plots[player] = {
					data = data,
					records = {},
					info = { id = count, cframe = roblox.CFrame.new(count * 1000, 0, 0) },
					pens = FarmPens.build({}, data.barn, Progression.BARN_TIERS[data.barnTier]),
				}
			end
		end,
		release = function(player)
			plots[player] = nil
		end,
		getPlotId = function(player)
			return if plots[player] then player else nil
		end,
		getPlotState = function(id)
			return plots[id]
		end,
		pensOf = function(player)
			return if plots[player] then plots[player].pens else nil
		end,
		penAt = function(player, x, z)
			return if plots[player] then FarmPens.at(plots[player].pens, x, z) else nil
		end,
		fencesOf = function()
			return {}
		end,
		yawOf = function(cframe)
			local look = cframe.LookVector
			return math.atan2(-look.X, -look.Z)
		end,
	}, { __index = anything })
	loaded["src/server/Services/World1Service"] = { LeftZone = { Event = signal() }, start = function() end }
	loaded["src/server/Services/ChaseService"] = setmetatable({ catchHandlers = {}, start = function()
		run("src/server/Services/LeadService").start({ setLoose = function()
			server.loose += 1
		end, remove = function(animal)
			server.removed += 1
			animal:Destroy()
		end, wary = function() end })
	end }, { __index = anything })
	for _, name in { "WaterService", "FeedService" } do
		loaded["src/server/Services/" .. name] = setmetatable({ fillHandlers = {} }, { __index = anything })
	end

	if before then
		before(server, run)
	end
	run("src/server/init.server")
	server.PlayerData = PlayerData
	server.LeadService = run("src/server/Services/LeadService")
	server.FarmAnimalService = run("src/server/Services/FarmAnimalService")
	server.RideService = run("src/server/Services/RideService")
	server.TravelService = run("src/server/Services/TravelService")
	server.Animals = Animals
	server.portal = run("src/shared/Config/World1Layout").ARRIVAL_CFRAME
	server.plots = plots
	server.PlotService = loaded["src/server/Services/PlotService"]
	server.run = run
	server.workspace = workspace
	-- One of the services that are left out, for real. `with`: stand-ins for it, by path.
	function server.real(name: string, with: { [string]: any }?): any
		local path = "src/server/Services/" .. name
		for at, standIn in with or {} do
			loaded[at] = standIn
		end
		real[path], loaded[path] = true, nil
		return run(path)
	end
	function server.tag(one: any, tag: string)
		services.CollectionService:AddTag(one, tag)
	end
	function server.animals(): { any }
		return services.CollectionService:GetTagged(Animals.TAG)
	end

	local function character(player: any)
		local one = thing("Character")
		one.Parent, one.root, one.humanoid = true, thing("HumanoidRootPart"), { Health = 100, WalkSpeed = 16, HipHeight = 2, JumpHeight = 7.2, JumpPower = 50, RigType = roblox.Enum.HumanoidRigType.R15, Died = signal() }
		local satChanged = signal()
		function one.humanoid.GetPropertyChangedSignal()
			return satChanged
		end
		one.root.Size, one.root.AssemblyLinearVelocity = roblox.Vector3.new(2, 2, 1), roblox.Vector3.zero
		one:PivotTo(roblox.CFrame.new(0, 3, 0))
		player.Character = one
	end
	function server.join(userId: number, data: any?): any
		local player = thing("Player" .. userId)
		player.joinData = data
		player.UserId, player.Parent, player.CharacterRemoving, player.CharacterAdded = userId, Players, signal(), signal()
		player.DisplayName = player.Name
		function player.Kick(_, why)
			player.kicked = why
			server.leave(player)
		end
		character(player)
		table.insert(players, player)
		Players.PlayerAdded:Fire(player)
		return player
	end
	function server.respawn(player: any)
		player.CharacterRemoving:Fire(player.Character)
		character(player)
	end
	function server.leave(player: any)
		table.remove(players, table.find(players, player) :: number)
		player.Parent = nil
		Players.PlayerRemoving:Fire(player)
	end
	-- Everyone is sent away, and the server waits for its closers, 30 seconds at most.
	-- `first`: the closers start before the players are gone.
	function server.close(first: boolean)
		local function closing()
			for _, f in closers do
				task.spawn(f)
			end
		end
		if first then
			closing()
		end
		for _, player in table.clone(players) do
			server.leave(player)
		end
		if not first then
			closing()
		end
	end
	-- Puts a caught animal on their lasso.
	function server.catch(player: any, variant: string, size: number)
		player:SetAttribute("World1Zone", 1)
		local animal = Animals.spawn(variant, roblox.CFrame.new(), true, size)
		server.LeadService.lead(player, animal, variant, size, 3)
		return animal
	end
	function server.ask(name: string, player: any, payload: any, done: ((any) -> ())?)
		task.spawn(function()
			local result = server.requests[name](player, payload)
			if done then
				done(result)
			end
		end)
	end
	return server
end

return World
