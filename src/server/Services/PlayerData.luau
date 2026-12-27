-- PlayerData: loads, keeps and saves each player's farm data.
--
-- DataStore "FarmervillePlayers_v1", key "u_<UserId>". Data is a plain table
-- (numbers, strings, arrays, string-keyed dictionaries) so it saves as JSON:
--   {
--     version = 1,
--     coins = number,
--     inventory = { [itemId] = count },
--     landTier = number, barnTier = number,
--     barn = { x, z, yaw }?   -- plot-local barn position; nil = default spot
--     items = { { uid, id, x, y, z, yaw, len?, gate?, water?, feed? } }  -- plot-local placed items
--     bucket = { tier, water }   -- Water.BUCKETS tier and the water in it
--     feedOpen = { [bag id] = units }   -- what is left in opened bags of feed (Shared/Config/Feed.luau)
--     animals = { { uid, variant, size, finish?, name, water, food, grow, placed = { x, z, yaw, loose?, up? }? } }
--                             -- see Shared/AnimalInfo.luau; placed is plot-local, nil = in the bag,
--                             -- loose = it ran off the farm and has to be caught again; up = on the barn's loft
--     goods = { [key] = count }  -- what the animals gave (Shared/Config/Goods.luau); kept by a rebirth
--     index = { [variant] = { [size section] = number caught } }   -- Shared/AnimalIndex.luau. Real catches only
--     indexAdmin = the same?   -- the index an admin filled or cleared from the admin panel. It is
--                              -- shown in place of theirs while their perks are on (AnimalService)
--     indexReal = true         -- saved since those two are apart
--     sizeBands = number       -- the PlayerData.SIZE_BANDS it was saved with
--     levels = { speed = { level, xp }, strength = { level, xp }, scale }, rebirths = number
--                             -- Shared/Config/Levels.luau; rebirth resets levels only
--     upgrades = { well, pasture, lasso, boots, race, bull }   -- tiers (Shared/Config/Upgrades.luau); kept by a rebirth, saved by Upgrades.toSave
--     tickets = { ["<world>_<zone>"] = count }   -- zone tickets (Shared/Config/Worlds.luau)
--     ticketsPaid = { ["<world>_<zone>"] = { price } }   -- what each of those cost, the oldest
--                              -- first; the ones that were free are not in it (TicketService)
--     autoTickets = boolean    -- buy a missing ticket when walking through a gate. Saves
--                              -- without it are from when a ticket covered the zones before it too
--     unlockedZone = number    -- the furthest World 1 zone they have had a ticket for, 0 = none (TicketService).
--                              -- Orders ask for items up to there. Older saves have deepestZone
--     orders = { window, list = { { buyer, items = { { key, count } }, pay, done } }, shown? }
--                             -- the order board (Shared/Config/Orders.luau); shown = the good on show
--     tutorial = { step, replay? }   -- Shared/Config/Tutorial.luau
--     buildLesson = boolean          -- has had the lesson in build mode (docs/TUTORIAL.md)
--     savedAt = number         -- os.time() of the save. In a loaded profile it is awaySince,
--                              -- until FarmAnimalService has caught the farm up from then on
--   }
--
-- Profiles are keyed by the player object, so the logic works with any
-- table that has UserId and Name (used by the offline tests).

local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = Shared.Config
local AnimalIndex = require(Shared.AnimalIndex)
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local Catalog = require(Config.Catalog)
local PathLayers = require(Shared.PathLayers)
local Feed = require(Config.Feed)
local Finishes = require(Config.Finishes)
local Goods = require(Config.Goods)
local Levels = require(Config.Levels)
local Orders = require(Config.Orders)
local Progression = require(Config.Progression)
local Tutorial = require(Config.Tutorial)
local Upgrades = require(Config.Upgrades)
local Water = require(Config.Water)
local Worlds = require(Config.Worlds)

local AdminList = require(script.Parent.AdminList)

local PlayerData = {}

PlayerData.STORE_NAME = "FarmervillePlayers_v1"
PlayerData.SCHEMA_VERSION = 1
-- Raise it when AnimalInfo.SIZE_CLASSES starts a class lower: owned animals that move
-- up a class then count there in the index too. 3 = Big over 1.75x, Huge over 3.5x, Gigantic over 5.5x.
PlayerData.SIZE_BANDS = 3
PlayerData.AUTOSAVE_SECONDS = 120
PlayerData.LOAD_RETRIES = 4

-- All a new player's bag holds (owner's request).
PlayerData.STARTER_GIFT = {
	trough_plastic = 1,
	feedtrough_plastic = 1,
}

type Profile = {
	data: any,
	dirty: boolean,
	canSave: boolean, -- false when loading failed, so real data is never overwritten
	saving: boolean,
	lastSave: number,
}

local profiles: { [any]: Profile } = {}
local store: any = nil
local storeUnavailable = false
local warnedUnavailable = false

local function warnUnavailable(reason: any)
	storeUnavailable = true
	if not warnedUnavailable then
		warnedUnavailable = true
		warn("[PlayerData] DataStores unavailable, using default data and not saving:", reason)
	end
end

local function getStore()
	if store or storeUnavailable then
		return store
	end
	local ok, result = pcall(function()
		return DataStoreService:GetDataStore(PlayerData.STORE_NAME)
	end)
	if ok and result then
		store = result
	else
		warnUnavailable(result)
	end
	return store
end

-- Errors that mean "this place cannot use DataStores at all" (Studio without
-- API access, unpublished place), as opposed to a temporary failure.
local function isAccessError(err: any): boolean
	local s = string.lower(tostring(err))
	return string.find(s, "studio", 1, true) ~= nil
		or string.find(s, "not allowed", 1, true) ~= nil
		or string.find(s, "403", 1, true) ~= nil
		or string.find(s, "publish", 1, true) ~= nil
end

local function keyFor(userId: number): string
	return "u_" .. tostring(userId)
end

local function finite(n: any): boolean
	return type(n) == "number" and n == n and n ~= math.huge and n ~= -math.huge
end

function PlayerData.defaultData()
	return {
		version = PlayerData.SCHEMA_VERSION,
		coins = Progression.STARTING_COINS,
		inventory = table.clone(PlayerData.STARTER_GIFT),
		landTier = 1,
		barnTier = 1,
		barn = nil,
		items = {},
		bucket = { tier = 1, water = 0 },
		feedOpen = {},
		animals = {},
		goods = {},
		index = {},
		levels = Levels.fresh(),
		rebirths = 0,
		upgrades = Upgrades.clean(nil),
		tickets = table.clone(Worlds.STARTING_TICKETS),
		ticketsPaid = {},
		autoTickets = false,
		unlockedZone = 0,
		orders = Orders.clean(nil),
		tutorial = Tutorial.fresh(),
		buildLesson = false,
	}
end

-- A clean copy of a saved animal, or nil if it can't be used.
local function cleanAnimal(rec: any)
	if
		type(rec) ~= "table"
		or type(rec.uid) ~= "string"
		or type(rec.variant) ~= "string"
		or not AnimalInfo.SPECIES[AnimalInfo.speciesOf(rec.variant)]
	then
		return nil
	end
	local size = if finite(rec.size) then math.max(1, rec.size) else 1
	local finish = Finishes.clean(rec.finish)
	local needs = AnimalInfo.derive(rec.variant, size)
	local placed = nil
	if type(rec.placed) == "table" and finite(rec.placed.x) and finite(rec.placed.z) then
		placed = { x = rec.placed.x, z = rec.placed.z, yaw = if finite(rec.placed.yaw) then rec.placed.yaw else 0, loose = rec.placed.loose == true or nil, up = rec.placed.up == true or nil }
	end
	return {
		uid = rec.uid,
		variant = rec.variant,
		size = size,
		finish = finish,
		name = if type(rec.name) == "string" and rec.name ~= "" then rec.name else AnimalInfo.label(rec.variant, nil, finish),
		water = math.clamp(if finite(rec.water) then rec.water else AnimalInfo.START_WATER, 0, needs.maxWater),
		food = math.clamp(if finite(rec.food) then rec.food else AnimalInfo.START_FOOD, 0, needs.maxFood),
		grow = if finite(rec.grow) then math.max(0, rec.grow) else 0,
		placed = placed,
	}
end

-- Things that are no longer sold turn into what replaced them.
local function currentId(id: any): any
	local feeder = Feed.REPLACED[id]
	return if feeder then feeder.id else Water.REPLACED[id] or id
end

-- For saves from before zones were kept: the furthest zone that something of theirs comes from.
-- Animals can only be caught by walking into their zone, past all the zones before it.
local function deepestFrom(data: any): number
	local has: { [string]: boolean } = {} -- species
	for _, animal in data.animals do
		has[AnimalInfo.speciesOf(animal.variant)] = true
	end
	for key, count in data.goods do
		local good = Goods.parse(key)
		if good and count > 0 then
			for _, species in good.species do
				has[species] = true
			end
		end
	end
	for variant in data.index do
		has[AnimalInfo.speciesOf(variant)] = true
	end
	local deepest = 0
	for zoneId, list in Animals.ZONES do
		for _, species in list do
			if has[species] then
				deepest = math.max(deepest, zoneId)
			end
		end
	end
	return deepest
end

-- The furthest zone unlocked, for a save from before unlockedZone. An admin's index, animals
-- and visits can all come from testing, so for them only the tickets they hold count.
local function unlockedFrom(raw: any, data: any, listedAdmin: boolean?): number
	local unlocked = 0
	for zoneId in Animals.ZONES do
		if (data.tickets[Worlds.ticketKey(Orders.WORLDS[1], zoneId)] or 0) > 0 then
			unlocked = math.max(unlocked, zoneId)
		end
	end
	if listedAdmin then
		return unlocked
	end
	return math.max(unlocked, if finite(raw.deepestZone) then raw.deepestZone else deepestFrom(data))
end

-- Fills missing fields and drops anything invalid from loaded data. `listedAdmin` = the
-- save of someone in Admins.luau.
function PlayerData.sanitize(raw: any, listedAdmin: boolean?)
	local data = PlayerData.defaultData()
	if type(raw) ~= "table" then
		return data
	end
	if finite(raw.coins) then
		data.coins = math.max(0, math.floor(raw.coins))
	end
	local refund = 0 -- for things that are no longer in the game (Catalog.REMOVED)
	if type(raw.inventory) == "table" then
		local inv = {}
		for savedId, count in raw.inventory do
			local id = currentId(savedId)
			if type(id) == "string" and Catalog.get(id) and finite(count) and count >= 1 then
				inv[id] = (inv[id] or 0) + math.floor(count)
			elseif Catalog.REMOVED[savedId] and finite(count) and count >= 1 then
				refund += Catalog.REMOVED[savedId] * math.floor(count)
			end
		end
		data.inventory = inv
	end
	if finite(raw.landTier) then
		data.landTier = math.clamp(math.floor(raw.landTier), 1, #Progression.LAND_TIERS)
	end
	if finite(raw.barnTier) then
		data.barnTier = math.clamp(math.floor(raw.barnTier), 1, #Progression.BARN_TIERS)
	end
	if type(raw.barn) == "table" and finite(raw.barn.x) and finite(raw.barn.z) and finite(raw.barn.yaw) then
		data.barn = { x = raw.barn.x, z = raw.barn.z, yaw = raw.barn.yaw }
	end
	if type(raw.items) == "table" then
		local items, seen = {}, {}
		for _, rec in raw.items do
			if type(rec) == "table" and type(rec.uid) == "string" and not seen[rec.uid] and Catalog.REMOVED[rec.id] then
				seen[rec.uid] = true
				refund += Catalog.REMOVED[rec.id]
			elseif
				type(rec) == "table"
				and type(rec.uid) == "string"
				and not seen[rec.uid]
				and type(rec.id) == "string"
				and Catalog.get(currentId(rec.id))
				and finite(rec.x)
				and finite(rec.y)
				and finite(rec.z)
				and finite(rec.yaw)
				and (rec.len == nil or (finite(rec.len) and rec.len > 0))
			then
				seen[rec.uid] = true
				local id = currentId(rec.id)
				if Feed.REPLACED[rec.id] and not Feed.fitsOldSpot(rec.id) then
					-- The new trough is bigger than the feeder that stood here.
					data.inventory[id] = (data.inventory[id] or 0) + 1
					continue
				end
				local trough = Water.TROUGHS_BY_ID[id]
				local water = if trough and finite(rec.water) then math.clamp(rec.water, 0, trough.capacity) else nil
				local feedTrough = Feed.TROUGHS_BY_ID[id]
				local feed = if feedTrough then Feed.cleanMix(rec.feed, feedTrough.capacity) else nil
				table.insert(items, { uid = rec.uid, id = id, x = rec.x, y = rec.y, z = rec.z, yaw = rec.yaw, len = rec.len, gate = if rec.gate == 1 or rec.gate == -1 then rec.gate else nil, water = water, feed = feed })
			end
		end
		if raw.flatPaths ~= true then
			PathLayers.fromOldTiles(items, data.barn, Progression.BARN_TIERS[data.barnTier])
		end
		if raw.pathsUnder ~= true then
			PathLayers.fromNewestOnTop(items, data.barn, Progression.BARN_TIERS[data.barnTier])
		end
		data.items = items
	end
	data.coins += math.ceil(refund - 1e-6)
	if type(raw.bucket) == "table" and finite(raw.bucket.tier) and finite(raw.bucket.water) then
		local tier = math.clamp(math.floor(raw.bucket.tier), 1, #Water.BUCKETS)
		data.bucket = { tier = tier, water = math.clamp(raw.bucket.water, 0, Water.BUCKETS[tier].capacity) }
	end
	data.feedOpen = Feed.cleanOpen(raw.feedOpen, data.inventory)
	if type(raw.animals) == "table" then
		local seen = {}
		for _, rec in raw.animals do
			local animal = cleanAnimal(rec)
			if animal and not seen[animal.uid] then
				seen[animal.uid] = true
				table.insert(data.animals, animal)
			end
		end
	end
	if raw.feedOpen == nil then
		-- From before there was food to buy: everyone starts well fed.
		for _, animal in data.animals do
			animal.food = AnimalInfo.derive(animal.variant, animal.size).maxFood
		end
	end
	data.goods = Goods.clean(raw.goods)
	data.index = AnimalIndex.clean(raw.index, data.animals)
	if listedAdmin and raw.indexReal ~= true and type(raw.index) == "table" then
		-- The admin buttons used to change the real index. Theirs is made again from the
		-- animals they own, and the old one becomes the one shown with the perks on.
		data.indexAdmin = data.index
		data.index = AnimalIndex.fromOwned(data.animals)
	elseif type(raw.indexAdmin) == "table" then
		data.indexAdmin = AnimalIndex.clean(raw.indexAdmin, {})
	end
	if raw.sizeBands ~= PlayerData.SIZE_BANDS then
		AnimalIndex.addOwned(data.index, data.animals)
	end
	data.rebirths = Levels.cleanRebirths(raw.rebirths)
	data.levels = Levels.clean(raw.levels, data.rebirths)
	data.upgrades = Upgrades.clean(raw.upgrades)
	data.tickets = Worlds.cleanTickets(raw.tickets)
	data.ticketsPaid = Worlds.cleanPaid(raw.ticketsPaid, data.tickets)
	if type(raw.autoTickets) == "boolean" then
		data.autoTickets = raw.autoTickets
	else
		-- A ticket used to cover the zones before it, and cost as much as all of theirs
		-- together. It is for its own zone now, so give back the rest of its price.
		for _, world in Worlds.LIST do
			for _, zone in world.zones do
				data.coins += (data.tickets[Worlds.ticketKey(world.id, zone.id)] or 0) * (Worlds.costTo(world.id, zone.id) - zone.price)
			end
		end
	end
	local unlocked = if finite(raw.unlockedZone) then raw.unlockedZone else unlockedFrom(raw, data, listedAdmin)
	data.unlockedZone = math.clamp(math.floor(unlocked), 0, #Animals.ZONES)
	data.orders = Orders.clean(raw.orders)
	if not finite(raw.unlockedZone) then
		data.orders.window = -1 -- made by the older rules: they get a new board
	end
	-- isNew: never got an animal or coins. The rest played before there was a tutorial, and don't get it.
	local isNew = #data.animals == 0 and next(data.index) == nil and next(data.goods) == nil and data.coins == 0 and data.rebirths == 0
	data.tutorial = Tutorial.clean(raw.tutorial, isNew)
	data.buildLesson = raw.buildLesson == true
	data.awaySince = if finite(raw.savedAt) then raw.savedAt else nil
	return data
end

-- Loads (or creates) a player's data. Yields while the DataStore answers.
function PlayerData.load(player: any)
	if profiles[player] then
		return profiles[player].data
	end
	local profile: Profile = { data = nil, dirty = false, canSave = false, saving = false, lastSave = os.clock() }
	local ds = getStore()
	if ds then
		local key = keyFor(player.UserId)
		local loaded, raw = false, nil
		for attempt = 1, PlayerData.LOAD_RETRIES do
			local ok, result = pcall(function()
				return ds:GetAsync(key)
			end)
			if ok then
				loaded, raw = true, result
				break
			elseif isAccessError(result) then
				warnUnavailable(result)
				break
			else
				warn(string.format("[PlayerData] load attempt %d for %s failed: %s", attempt, key, tostring(result)))
				if attempt < PlayerData.LOAD_RETRIES then
					task.wait(attempt * 1.5)
				end
			end
		end
		profile.data = PlayerData.sanitize(raw, AdminList.isListed(player))
		profile.canSave = loaded
		if not loaded and not storeUnavailable then
			warn("[PlayerData] could not load data for " .. key .. "; this session will not be saved")
		end
	else
		profile.data = PlayerData.defaultData()
	end
	profiles[player] = profile
	return profile.data
end

function PlayerData.get(player: any)
	local p = profiles[player]
	return p and p.data
end

function PlayerData.markDirty(player: any)
	local p = profiles[player]
	if p then
		p.dirty = true
	end
end

function PlayerData.isLoaded(player: any): boolean
	return profiles[player] ~= nil
end

-- A plain copy of the data as stored.
function PlayerData.serialize(data: any)
	local inv = {}
	for id, count in data.inventory do
		if count > 0 then
			inv[id] = count
		end
	end
	local items = {}
	for _, rec in data.items do
		table.insert(items, { uid = rec.uid, id = rec.id, x = rec.x, y = rec.y, z = rec.z, yaw = rec.yaw, len = rec.len, gate = rec.gate, water = rec.water, feed = rec.feed and table.clone(rec.feed) })
	end
	local animals = {}
	for _, rec in data.animals do
		table.insert(animals, {
			uid = rec.uid,
			variant = rec.variant,
			size = rec.size,
			finish = rec.finish,
			name = rec.name,
			water = rec.water,
			food = rec.food,
			grow = rec.grow,
			placed = rec.placed and { x = rec.placed.x, z = rec.placed.z, yaw = rec.placed.yaw, loose = rec.placed.loose, up = rec.placed.up } or nil,
		})
	end
	local function copyIndex(caught: AnimalIndex.Caught): AnimalIndex.Caught
		local copy = {}
		for variant, sizes in caught do
			copy[variant] = table.clone(sizes)
		end
		return copy
	end
	return {
		version = PlayerData.SCHEMA_VERSION,
		coins = data.coins,
		inventory = inv,
		landTier = data.landTier,
		barnTier = data.barnTier,
		barn = data.barn and { x = data.barn.x, z = data.barn.z, yaw = data.barn.yaw } or nil,
		items = items,
		flatPaths = true, -- the farm has been through PathLayers.fromOldTiles
		pathsUnder = true, -- and its paths are listed from the lowest to the highest
		bucket = { tier = data.bucket.tier, water = data.bucket.water },
		feedOpen = table.clone(data.feedOpen),
		animals = animals,
		goods = table.clone(data.goods),
		levels = { speed = table.clone(data.levels.speed), strength = table.clone(data.levels.strength), scale = data.levels.scale },
		index = copyIndex(data.index),
		indexAdmin = data.indexAdmin and copyIndex(data.indexAdmin) or nil,
		indexReal = true,
		sizeBands = PlayerData.SIZE_BANDS,
		rebirths = data.rebirths,
		upgrades = Upgrades.toSave(data.upgrades),
		tickets = table.clone(data.tickets),
		ticketsPaid = Worlds.cleanPaid(data.ticketsPaid, data.tickets),
		autoTickets = data.autoTickets,
		unlockedZone = data.unlockedZone,
		orders = Orders.clean(data.orders),
		tutorial = table.clone(data.tutorial),
		buildLesson = data.buildLesson,
		savedAt = data.awaySince or os.time(), -- not caught up yet: that time still counts
	}
end

function PlayerData.save(player: any): boolean
	local p = profiles[player]
	if not p or not p.canSave or storeUnavailable then
		return false
	end
	local ds = getStore()
	if not ds or p.saving then
		return false
	end
	p.saving = true
	local snapshot = PlayerData.serialize(p.data)
	local key = keyFor(player.UserId)
	local ok, err = false, nil
	for attempt = 1, 3 do
		ok, err = pcall(function()
			ds:UpdateAsync(key, function(_old)
				return snapshot
			end)
		end)
		if ok then
			break
		end
		warn(string.format("[PlayerData] save attempt %d for %s failed: %s", attempt, key, tostring(err)))
		if isAccessError(err) then
			warnUnavailable(err)
			break
		end
		if attempt < 3 then
			task.wait(attempt)
		end
	end
	p.saving = false
	if ok then
		p.dirty = false
		p.lastSave = os.clock()
	end
	return ok
end

-- Saves and forgets a player's data (on leave).
function PlayerData.release(player: any)
	if profiles[player] then
		PlayerData.save(player)
		profiles[player] = nil
	end
end

function PlayerData.saveAll()
	for player in profiles do
		PlayerData.save(player)
	end
end

-- fn() runs when the server shuts down, before everyone is saved. It mustn't wait.
local closing: { () -> () } = {}
function PlayerData.onClosing(fn: () -> ())
	table.insert(closing, fn)
end

-- Autosave dirty profiles every AUTOSAVE_SECONDS (driven by Heartbeat so it
-- never blocks anything) and save everyone when the server shuts down.
function PlayerData.start()
	local RunService = game:GetService("RunService")
	local acc = 0
	RunService.Heartbeat:Connect(function(dt)
		acc += dt
		if acc < PlayerData.AUTOSAVE_SECONDS then
			return
		end
		acc = 0
		for player, p in profiles do
			if p.dirty and p.canSave then
				task.spawn(PlayerData.save, player)
			end
		end
	end)
	pcall(function()
		game:BindToClose(function()
			for _, fn in closing do
				local ok, err = pcall(fn)
				if not ok then
					warn("[PlayerData] closing failed:", err)
				end
			end
			local threads = 0
			for player in profiles do
				threads += 1
				task.spawn(function()
					PlayerData.save(player)
					threads -= 1
				end)
			end
			local t0 = os.clock()
			while threads > 0 and os.clock() - t0 < 25 do
				task.wait(0.1)
			end
		end)
	end)
end

-- For tests.
function PlayerData._reset()
	profiles = {}
	store = nil
	storeUnavailable = false
	warnedUnavailable = false
end

return PlayerData
