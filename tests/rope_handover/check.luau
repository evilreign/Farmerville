-- One rope at every moment when a caught animal goes from the chase lasso to
-- the lead rope (Alex, 27 Dec: "the rope that gets connected after the chase
-- is connecting too early creating a double rope effect").
--
-- Runs the real LeadService (server), LeadRopes and Watch (client) with
-- stand-ins for Roblox, and counts the ropes each client shows, frame by frame:
--   the catcher, with the lead rope's tag arriving before, with, after or
--     long after the chase ends (a slow connection), or never (no lead);
--   an onlooker, who sees the chase rope through LassoBy (Watch);
--   a failed chase, a lead that ends before its rope goes on (a teleport
--     home), the claim at the gate (naming screen), and a farm leash.
--   lune run tests/rope_handover/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3 = roblox.Vector3
local CFrame = roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function signal(): any
	local fns = {}
	return {
		Connect = function(_, f)
			table.insert(fns, f)
			return { Disconnect = function() end }
		end,
		Fire = function(_, ...)
			for _, f in fns do
				f(...)
			end
		end,
	}
end
local function anything(): any
	return setmetatable({}, {
		__index = function()
			return anything()
		end,
		__call = function()
			return anything()
		end,
	})
end
local function node(name: string): any
	return setmetatable({ name = name }, {
		__index = function(_, key)
			if key == "WaitForChild" or key == "FindFirstChild" then
				return function(_, child)
					local n = node(child)
					rawset(n, "IsA", function()
						return true
					end)
					return n
				end
			end
			return node(key)
		end,
	})
end

-------------------------------------------------------------------------------
-- One world: tags and attributes, as the server sets them. Each client sees
-- the server's changes when `deliver` hands them over (all changes of one
-- server step arrive together, as Roblox replicates them).
-------------------------------------------------------------------------------
local function newClient(name: string)
	local c = {
		name = name,
		tags = {} :: { [any]: { [string]: boolean } },
		attrs = {} :: { [any]: { [string]: any } },
		added = {} :: { [string]: any },
		removed = {} :: { [string]: any },
		render = signal(),
		lassos = {} :: { any }, -- every chase Lasso made on this client
	}
	return c
end

local server = { tags = {} :: { [any]: { [string]: boolean } }, attrs = {} :: { [any]: { [string]: any } }, pending = {} :: { any } }

local function serverSet(inst: any, k: string, v: any)
	server.attrs[inst] = server.attrs[inst] or {}
	server.attrs[inst][k] = v
	table.insert(server.pending, { "attr", inst, k, v })
end
local function serverTag(inst: any, tag: string, on: boolean)
	server.tags[inst] = server.tags[inst] or {}
	server.tags[inst][tag] = on or nil
	table.insert(server.pending, { "tag", inst, tag, on })
end
-- One server step's changes, to be delivered to each client.
local function flush(): { any }
	local out = server.pending
	server.pending = {}
	return out
end
local function deliver(c: any, batch: { any })
	for _, ch in batch do
		local kind, inst = ch[1], ch[2]
		if kind == "attr" then
			c.attrs[inst] = c.attrs[inst] or {}
			c.attrs[inst][ch[3]] = ch[4]
		end
	end
	for _, ch in batch do
		local kind, inst = ch[1], ch[2]
		if kind == "tag" then
			c.tags[inst] = c.tags[inst] or {}
			local had = c.tags[inst][ch[3]] == true
			c.tags[inst][ch[3]] = if ch[4] then true else nil
			if ch[4] and not had and c.added[ch[3]] then
				c.added[ch[3]]:Fire(inst)
			elseif not ch[4] and had and c.removed[ch[3]] then
				c.removed[ch[3]]:Fire(inst)
			end
		end
	end
end

-- Server-side instances.
local function serverThing(): any
	local t: any = { Parent = true }
	function t.GetAttribute(self, k)
		return (server.attrs[self] or {})[k]
	end
	function t.SetAttribute(self, k, v)
		serverSet(self, k, v)
	end
	t.PivotTo = function() end
	return t
end

-------------------------------------------------------------------------------
-- LeadService (server)
-------------------------------------------------------------------------------
local later: { () -> () } = {}
local leftZone, added = signal(), signal()
local LeadService
do
	local modules: any = {
		Animals = {
			TAG = "FV_Animal",
			finishOf = function() return nil end,
			currentCFrame = function() return CFrame.new() end,
			setState = function() end,
			pace = function() return 8 end,
			moveTo = function() end,
			halt = function() end,
			speciesOf = function(v) return v end,
		},
		AnimalInfo = { withClass = function(name) return name end },
		AnimalNav = { ground = function() return 0 end },
		AnimalStats = { get = function(variant) return { cinematic = { displayName = variant } } end },
		AnimalService = { released = {}, capture = function(_, variant, size) return { uid = "1", variant = variant, size = size } end },
		Net = {
			register = function() end,
			notify = function() end,
			fireClaimed = function() end,
			pushState = function() end,
			fail = function(e) return { ok = false, error = e } end,
		},
		PlayerData = { get = function() return {} end, onClosing = function() end },
		World1Service = { LeftZone = { Event = leftZone } },
		TravelService = { onTravel = function() end },
	}
	local env: any = {
		script = node("script"),
		require = function(at)
			return modules[at.name] or anything()
		end,
		typeof = typeof,
		warn = function() end,
		Vector3 = Vector3,
		CFrame = CFrame,
		task = {
			delay = function(_, f)
				table.insert(later, f)
			end,
			wait = function()
				coroutine.yield()
			end,
		},
		game = {
			GetService = function(_, name)
				if name == "Players" then
					return { GetPlayers = function() return {} end, PlayerAdded = added, PlayerRemoving = signal() }
				elseif name == "CollectionService" then
					return {
						AddTag = function(_, inst, tag) serverTag(inst, tag, true) end,
						RemoveTag = function(_, inst, tag) serverTag(inst, tag, false) end,
						GetInstanceRemovedSignal = function() return signal() end,
					}
				end
				return node(name)
			end,
		},
	}
	LeadService = luau.load(fs.readFile("src/server/Services/LeadService.luau"), { debugName = "LeadService", environment = env })()
	LeadService.start({
		setLoose = function() end,
		remove = function(a) a.Parent = nil end,
		wary = function() end,
	})
	LeadService.setHome(function() return true end)
end

-------------------------------------------------------------------------------
-- Client modules: LeadRopes and Watch on a client, with stand-in Lasso and
-- RopeMesh that remember what's visible.
-------------------------------------------------------------------------------
local CATCHER_ID, ONLOOKER_ID = 1, 2

local function loadClient(c: any, localId: number, players: { [number]: any })
	local RopeMesh = {
		tierOf = function() return 1 end,
		sag = function(a, b) return { a, b } end,
		rope = function()
			local r = { visible = true, dead = false }
			function r:setVisible(on) self.visible = on end
			function r:setPath() end
			function r:destroy() self.dead = true end
			c.ropes = c.ropes or {}
			table.insert(c.ropes, r)
			return r
		end,
		loop = function()
			local l = { visible = true, dead = false }
			function l:setVisible(on) self.visible = on end
			function l:setRingOnly() end
			function l:place(at) return at end
			function l:destroy() self.dead = true end
			return l
		end,
	}
	local Lasso = {
		neckOf = function()
			return function()
				return Vector3.new(0, 3, -4), Vector3.new(0, 0, 1), nil
			end, 1, 1, 1
		end,
		handOf = function()
			return function() return Vector3.new(0, 3, 0) end
		end,
		new = function()
			local l = { dead = false, state = "none" }
			function l:swing() self.state = "swing" end
			function l:throw() self.state = "throw" end
			function l:tight() self.state = "tight" end
			function l:update() end
			function l:destroy() self.dead = true end
			table.insert(c.lassos, l)
			return l
		end,
	}
	local function inst(i: any): any
		-- A client's view of a server instance.
		return i
	end
	local CollectionService = {
		GetTagged = function(_, tag)
			local out = {}
			for i, tags in c.tags do
				if tags[tag] then
					table.insert(out, inst(i))
				end
			end
			return out
		end,
		GetInstanceAddedSignal = function(_, tag)
			c.added[tag] = c.added[tag] or signal()
			return c.added[tag]
		end,
		GetInstanceRemovedSignal = function(_, tag)
			c.removed[tag] = c.removed[tag] or signal()
			return c.removed[tag]
		end,
	}
	local Players = {
		LocalPlayer = players[localId],
		GetPlayerByUserId = function(_, id) return players[id] end,
	}
	local workspace = { CurrentCamera = { CFrame = CFrame.new() } }
	local env: any = {
		script = node("script"),
		require = function(at)
			if at.name == "Lasso" then return Lasso end
			if at.name == "RopeMesh" then return RopeMesh end
			if at.name == "Animals" then return { TAG = "FV_Animal" } end
			if at.name == "AnimalAnimator" then return { preload = function() end } end
			return anything()
		end,
		typeof = typeof,
		warn = function(...) print("warn", ...) end,
		print = print,
		pcall = pcall,
		Vector3 = Vector3,
		CFrame = CFrame,
		workspace = workspace,
		os = os,
		math = math,
		table = table,
		setmetatable = setmetatable,
		Instance = { new = function() return { Destroy = function() end } end },
		game = {
			GetService = function(_, name)
				if name == "CollectionService" then return CollectionService end
				if name == "Players" then return Players end
				if name == "RunService" then return { RenderStepped = c.render } end
				return node(name)
			end,
		},
	}
	c.LeadRopes = luau.load(fs.readFile("src/client/Chase/LeadRopes.luau"), { debugName = "LeadRopes", environment = env })()
	c.Watch = luau.load(fs.readFile("src/client/Chase/Watch.luau"), { debugName = "Watch", environment = env })()
	c.LeadRopes.start()
	c.Watch.start()
end

-- A fresh world: a catcher, an onlooker and one animal.
local function world()
	server.tags, server.attrs, server.pending = {}, {}, {}
	later = {}
	local character = { Parent = true }
	local catcherPlayer: any = serverThing()
	catcherPlayer.UserId, catcherPlayer.Character, catcherPlayer.CharacterRemoving = CATCHER_ID, character, signal()
	local onlookerPlayer: any = serverThing()
	onlookerPlayer.UserId, onlookerPlayer.Character = ONLOOKER_ID, { Parent = true }
	added:Fire(catcherPlayer)
	local players = { [CATCHER_ID] = catcherPlayer, [ONLOOKER_ID] = onlookerPlayer }

	local animal: any = { Parent = true, Name = "Frog" }
	local catcher, onlooker = newClient("catcher"), newClient("onlooker")
	-- Model methods answer from the calling client's view; one client runs at a time.
	local current: any = nil
	function animal.GetAttribute(_, k)
		if current then
			return (current.attrs[animal] or {})[k]
		end
		return (server.attrs[animal] or {})[k]
	end
	function animal.SetAttribute(_, k, v)
		serverSet(animal, k, v)
	end
	function animal.HasTag(_, tag)
		return current ~= nil and (current.tags[animal] or {})[tag] == true
	end
	function animal.IsA(_, cls) return cls == "Model" end
	function animal.IsDescendantOf() return true end
	function animal.GetExtentsSize() return Vector3.new(2, 2, 4) end
	function animal.GetPivot() return CFrame.new(0, 0, -6) end
	animal.PivotTo = function() end

	loadClient(catcher, CATCHER_ID, players)
	loadClient(onlooker, ONLOOKER_ID, players)
	-- Both clients already know the animal is wild (FV_WildAnimal).
	serverTag(animal, "FV_WildAnimal", true)

	local w = { animal = animal, catcher = catcher, onlooker = onlooker, player = catcherPlayer, character = character }
	function w.run(c: any, f: () -> ())
		current = c
		f()
		current = nil
	end
	function w.deliver(c: any, batch: { any })
		w.run(c, function()
			deliver(c, batch)
		end)
	end
	-- One rendered frame on a client.
	function w.frame(c: any)
		w.run(c, function()
			c.render:Fire(1 / 60)
		end)
	end
	-- How many ropes this client shows on the animal now.
	function w.ropes(c: any): number
		local n = 0
		for _, l in c.lassos do
			if not l.dead and l.state ~= "none" then
				n += 1
			end
		end
		for _, r in c.ropes or {} do
			if not r.dead and r.visible then
				n += 1
			end
		end
		return n
	end
	return w
end

-- The chase, from the catcher's Controller: the lasso it draws and the
-- calls it makes into LeadRopes (src/client/Chase/Controller.luau).
local function chaseOn(w: any)
	local l
	w.run(w.catcher, function()
		l = { dead = false, state = "tight" }
		function l:update() end
		function l:destroy() self.dead = true end
		table.insert(w.catcher.lassos, l)
		w.catcher.LeadRopes.hold(w.animal)
	end)
	-- The chaser's sync (ChaseService.onSync): onlookers draw it too.
	serverSet(w.animal, "LassoBy", CATCHER_ID)
	serverSet(w.animal, "LassoState", "tight")
	local b = flush()
	w.deliver(w.catcher, b)
	w.deliver(w.onlooker, b)
	return l
end

-- ChaseService's catch, as it sets things (mirrored here: ChaseService is too
-- big to load with stand-ins). LeadService below is the real one.
local function serverCatch(w: any, leading: boolean)
	serverSet(w.animal, "ChasedBy", nil)
	serverSet(w.animal, "LassoState", "tight")
	serverTag(w.animal, "FV_WildAnimal", false)
	if leading then
		LeadService.lead(w.player, w.animal, "Frog", 1, 4.2)
	else
		serverSet(w.animal, "LassoBy", nil)
		serverSet(w.animal, "LassoState", nil)
	end
	return flush()
end

-- The delayed step: the lead rope goes on.
local function serverRopeOn(): { any }
	for _, f in later do
		local co = coroutine.create(f)
		coroutine.resume(co) -- runs until follow() waits a tick
	end
	later = {}
	return flush()
end

local function cleanup(w: any, l: any, success: boolean, serverLed: boolean?)
	w.run(w.catcher, function()
		if l and success and serverLed ~= false then
			w.catcher.LeadRopes.handover(w.animal, l)
		else
			if l then
				l:destroy()
			end
			w.catcher.LeadRopes.drop(w.animal)
		end
	end)
end

-------------------------------------------------------------------------------
-- The catcher: the tag arrives at frame `tagAt`, the chase ends at frame
-- `endAt` (out of 600). The rope count must be 1 at every frame.
-------------------------------------------------------------------------------
local function catcherRun(tagAt: number, endAt: number): (number, number, number)
	local w = world()
	local l = chaseOn(w)
	local catchBatch = serverCatch(w, true)
	local ropeBatch = serverRopeOn()
	local minN, maxN, swaps = math.huge, 0, 0
	local last = "chase"
	w.deliver(w.catcher, catchBatch)
	for f = 1, 600 do
		if f == tagAt then
			w.deliver(w.catcher, ropeBatch)
		end
		if f == endAt then
			cleanup(w, l, true, true)
		end
		w.frame(w.catcher)
		local n = w.ropes(w.catcher)
		minN, maxN = math.min(minN, n), math.max(maxN, n)
		local now = if l.dead then "lead" else "chase"
		if now ~= last then
			swaps += 1
			last = now
		end
	end
	return minN, maxN, swaps
end

for _, case in {
	{ "the tag arrives well before the chase ends (the bug)", 100, 300 },
	{ "the tag arrives in the frame the chase ends", 300, 300 },
	{ "the tag arrives a frame before", 299, 300 },
	{ "the tag arrives just after", 302, 300 },
	{ "a slow connection: the tag comes 4 s after the chase ends", 540, 300 },
} do
	local minN, maxN, swaps = catcherRun(case[2], case[3])
	check("catcher: " .. case[1] .. ": always one rope", minN == 1 and maxN == 1, minN .. "-" .. maxN)
	check("catcher: " .. case[1] .. ": swapped once", swaps == 1, swaps)
end

-- No lead (claimed at once, outside World 1): the rope goes with the chase.
do
	local w = world()
	local l = chaseOn(w)
	w.deliver(w.catcher, serverCatch(w, false))
	cleanup(w, l, true, false)
	w.frame(w.catcher)
	check("catcher: claimed at once: no rope after the chase", w.ropes(w.catcher) == 0)
end

-- The answer comes after the chase ends and says no lead: the handed-over rope goes.
do
	local w = world()
	local l = chaseOn(w)
	w.deliver(w.catcher, serverCatch(w, false))
	cleanup(w, l, true, nil) -- answer pending: handed over
	w.frame(w.catcher)
	local before = w.ropes(w.catcher)
	w.run(w.catcher, function()
		w.catcher.LeadRopes.drop(w.animal) -- the Controller, on r.led == false
	end)
	w.frame(w.catcher)
	check("catcher: a late 'no lead' answer takes the rope away", before == 1 and w.ropes(w.catcher) == 0, before .. " then " .. w.ropes(w.catcher))
end

-- A failed chase: the lasso goes, nothing else comes.
do
	local w = world()
	local l = chaseOn(w)
	l:destroy()
	cleanup(w, nil, false, nil)
	serverSet(w.animal, "LassoBy", nil)
	serverSet(w.animal, "LassoState", nil)
	local b = flush()
	w.deliver(w.catcher, b)
	w.deliver(w.onlooker, b)
	w.frame(w.catcher)
	w.frame(w.onlooker)
	check("failed chase: no rope for the catcher", w.ropes(w.catcher) == 0)
	check("failed chase: no rope for an onlooker", w.ropes(w.onlooker) == 0)
end

-------------------------------------------------------------------------------
-- An onlooker: Watch draws the chase rope from LassoBy; the server takes it
-- off in the step the tag goes on.
-------------------------------------------------------------------------------
do
	local w = world()
	local l = chaseOn(w)
	w.frame(w.onlooker)
	for _ = 1, 20 do
		w.frame(w.onlooker) -- Watch scans every 0.25 s
	end
	local during = w.ropes(w.onlooker)
	local catchBatch = serverCatch(w, true)
	w.deliver(w.onlooker, catchBatch)
	w.deliver(w.catcher, catchBatch)
	cleanup(w, l, true, true)
	local minN, maxN = math.huge, 0
	for _ = 1, 120 do
		w.frame(w.onlooker)
		local n = w.ropes(w.onlooker)
		minN, maxN = math.min(minN, n), math.max(maxN, n)
	end
	check("onlooker: the chase rope stays on after the catch", during == 1 and minN == 1 and maxN == 1, during .. ", " .. minN .. "-" .. maxN)
	local ropeBatch = serverRopeOn()
	local takesOff, tags = false, false
	for _, ch in ropeBatch do
		if ch[1] == "attr" and ch[3] == "LassoBy" and ch[4] == nil then
			takesOff = true
		elseif ch[1] == "tag" and ch[3] == "FV_Lassoed" and ch[4] then
			tags = true
		end
	end
	check("server: the chase rope comes off in the step the lead rope goes on", takesOff and tags)
	w.deliver(w.onlooker, ropeBatch)
	w.deliver(w.catcher, ropeBatch)
	w.frame(w.catcher)
	w.frame(w.onlooker)
	local at = w.ropes(w.onlooker)
	minN, maxN = math.huge, 0
	for _ = 1, 120 do
		w.frame(w.onlooker)
		local n = w.ropes(w.onlooker)
		minN, maxN = math.min(minN, n), math.max(maxN, n)
	end
	check("onlooker: one rope in the handover frame and after", at == 1 and minN == 1 and maxN == 1, at .. ", " .. minN .. "-" .. maxN)
	local lead = 0
	for _, r in w.onlooker.ropes or {} do
		if not r.dead and r.visible then
			lead += 1
		end
	end
	check("onlooker: and it is the lead rope", lead == 1)

	-- The claim at the gate (naming screen): the lead rope goes.
	LeadService.claim(w.player)
	local b = flush()
	w.deliver(w.onlooker, b)
	w.deliver(w.catcher, b)
	w.frame(w.onlooker)
	w.frame(w.catcher)
	check("claimed at the gate: no rope left", w.ropes(w.onlooker) == 0 and w.ropes(w.catcher) == 0, w.ropes(w.onlooker) .. "/" .. w.ropes(w.catcher))
end

-- Teleported home before the lead rope went on: the chase rope comes off too.
do
	local w = world()
	local l = chaseOn(w)
	local catchBatch = serverCatch(w, true)
	w.deliver(w.onlooker, catchBatch)
	w.deliver(w.catcher, catchBatch)
	for _ = 1, 20 do
		w.frame(w.onlooker)
	end
	cleanup(w, l, true, true)
	LeadService.bringHome(w.player)
	local b = flush()
	w.deliver(w.onlooker, b)
	w.deliver(w.catcher, b)
	for _ = 1, 20 do
		w.frame(w.onlooker)
	end
	-- The catcher's handed-over rope waits for a tag that won't come; the
	-- model goes (hooks.remove), which ends it.
	w.animal.Parent = nil
	w.frame(w.catcher)
	check("home before the rope went on: onlooker sees none", w.ropes(w.onlooker) == 0, w.ropes(w.onlooker))
	check("home before the rope went on: catcher sees none", w.ropes(w.catcher) == 0, w.ropes(w.catcher))
end

-- A farm animal on a leash (LeashService): tag and LedBy together, one rope.
do
	local w = world()
	serverSet(w.animal, "LedBy", CATCHER_ID)
	serverTag(w.animal, "FV_Lassoed", true)
	local b = flush()
	w.deliver(w.onlooker, b)
	w.deliver(w.catcher, b)
	w.frame(w.onlooker)
	w.frame(w.catcher)
	check("farm leash: one rope for its owner and for others", w.ropes(w.catcher) == 1 and w.ropes(w.onlooker) == 1, w.ropes(w.catcher) .. "/" .. w.ropes(w.onlooker))
	serverTag(w.animal, "FV_Lassoed", false)
	serverSet(w.animal, "LedBy", nil)
	b = flush()
	w.deliver(w.onlooker, b)
	w.deliver(w.catcher, b)
	w.frame(w.onlooker)
	w.frame(w.catcher)
	check("farm leash put away: none", w.ropes(w.catcher) == 0 and w.ropes(w.onlooker) == 0)
end

print(if failed == 0 then "all ok" else failed .. " failed")
if failed > 0 then
	error(failed .. " checks failed")
end
