-- PlayerData: loads, keeps and saves each player's farm data.
--
-- DataStore "FarmervillePlayers_v1", key "u_<UserId>". Data is a plain table
-- (numbers, strings, arrays, string-keyed dictionaries) so it saves as JSON:
--   {
--     version = 1,
--     coins = number,
--     earned = number,   -- all the coins they ever earned: sold items, orders and animals, not trades or gifts (LevelService.earnCoins, OrderService).
--                        -- Older saves start with earnedAtLeast
--     inventory = { [itemId] = count },
--     landTier = number, barnTier = number,
--     barn = { x, z, yaw }?   -- plot-local barn position; nil = default spot
--     items = { { uid, id, x, y, z, yaw, len?, gate?, water?, feed?, lastFeed? } }  -- plot-local placed items
--     bucket = { tier, water }   -- Water.BUCKETS tier and the water in it
--     feedOpen = { [bag id] = units }   -- what is left in opened bags of feed (Shared/Config/Feed.luau)
--     animals = { { uid, variant, size, finish?, name, water, food, grow, homeward?, placed = { x, z, yaw, loose?, strayed?, up?, oldFence?, oldFeed? }? } }
--                             -- see Shared/AnimalInfo.luau; placed is plot-local, nil = in the bag,
--                             -- loose = it ran off the farm and has to be caught again; strayed = the
--                             -- seconds it has been loose, gone for good at FarmAnimalService.STRAY_SECONDS; up = on the barn's loft;
--                             -- homeward = on its way to their barn from a world in another place (LeadService.welcome)
--     goods = { [key] = count }  -- what the animals gave (Shared/Config/Goods.luau); kept by a rebirth
--     goodsAt = { [key] = os.time() }  -- when the last one of each was collected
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
--     unlockedZone = number    -- the furthest zone they have had a ticket for, counted on through the worlds, 0 = none (TicketService).
--                              -- Orders ask for items up to there. Older saves have deepestZone
--     orders = { window, list = { { buyer, items = { { key, count } }, pay, done } }, shown? }
--                             -- the order board (Shared/Config/Orders.luau); shown = the good on show
--     crates = { [crate id] = count }   -- bought and not opened yet (CrateService)
--     crateBuys = { window, bought = { [crate id] = count } }   -- bought from Diana's stock in
--                             -- that restock window (ShopService)
--     hotbar = { ["1"] = ref }       -- the numbered bar's slots (Shared/Config/Hotbar.luau)
--     newItems = { [ref] = true }    -- in the inventory and not looked at yet (Shared/NewItems.luau)
--     newIndex = { [ref] = true }    -- found for the index and not looked at yet (Shared/AnimalIndex.luau)
--     tutorial = { step, replay? }   -- Shared/Config/Tutorial.luau
--     buildLesson = boolean          -- has had the lesson in build mode (docs/TUTORIAL.md)
--     changelogSeen = number        -- the newest version whose changes they have seen (Config/Changelog.luau)
--     settings = { [id] = value }   -- what they changed in the settings menu (Config/Settings.luau)
--     trades = { [trade id] = { gave = Bundle, got = Bundle, with = name } }   -- trades whose
--                              -- outcome isn't settled yet: neither side has these things until then
--                              -- (TradeService). Bundle = { animals = {}, goods = {}, items = {}, coins = 0 }
--     unlocks = { [name] = true }   -- Worlds.UNLOCKS: "mine" is dug out, "world2" can be reached by portal, "visited2" has been there
--     savedAt = number         -- os.time() of the save. In a loaded profile it is awaySince,
--                              -- until FarmAnimalService has caught the farm up from then on
--     tripSeconds = number     -- how much of the time since then they were in a world in another place
--                              -- (Config/Places.luau): for the farm that is not being away
--     levelEdit = { speed, strength }?   -- levels an admin chose while another server had them: see editLevels
--   }
--
-- One server at a time: `session = { id, open }` in the save says which visit to a server
-- wrote it last, and whether that is still going on. The next server waits for the one they
-- left to finish saving, at most HANDOVER_SECONDS in case it crashed. A server that somebody
-- else has taken over from doesn't write any more, so an old save never replaces a newer one.
-- `fresh = true`: made by loading, nothing saved yet.
--
-- Up to place version 81 servers know nothing of visits: they save without `session`, and
-- wait for nobody. Around a publish they run beside these. So a save without one is loaded
-- at once, and one that such a server writes just after that is newer: checkOlder.
--
-- Several saves for one admin (AdminService, the Saves page): the key above always holds the one
-- they play, and `slot` in it says which one that is (1 when there is none). The others are parked
-- in DataStore "FarmervilleSaves_v1": "u_<UserId>_s<slot>" is a whole save, and "u_<UserId>_saves" =
-- { active, saves = { ["<slot>"] = Summary } } lists them. `active` only counts for a save without
-- `slot`, which a server from before this feature wrote. useSave changes to another one: see there.
--
-- Levels of somebody who isn't on this server (AdminLevels): editLevels changes them in the save
-- itself when nobody plays it. While a server has them, that server's next save would undo that, so it
-- only leaves `levelEdit` there. Whoever writes or loads that save next takes it over and removes it.
--
-- Profiles are keyed by the player object, so the logic works with any
-- table that has UserId and Name (used by the offline tests).

local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = Shared.Config
local AnimalIndex = require(Shared.AnimalIndex)
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local Catalog = require(Config.Catalog)
local Changelog = require(Config.Changelog)
local NewItems = require(Shared.NewItems)
local OpenZones = require(Shared.OpenZones)
local PathLayers = require(Shared.PathLayers)
local Feed = require(Config.Feed)
local Finishes = require(Config.Finishes)
local Goods = require(Config.Goods)
local Hotbar = require(Config.Hotbar)
local Levels = require(Config.Levels)
local Orders = require(Config.Orders)
local Places = require(Config.Places)
local Progression = require(Config.Progression)
local Settings = require(Config.Settings)
local Tutorial = require(Config.Tutorial)
local Upgrades = require(Config.Upgrades)
local Water = require(Config.Water)
local Worlds = require(Config.Worlds)

local AdminList = require(script.Parent.AdminList)

local PlayerData = {}

PlayerData.STORE_NAME = "FarmervillePlayers_v1"
PlayerData.SAVES_STORE_NAME = "FarmervilleSaves_v1"
PlayerData.SAVES = 5 -- how many an admin has. The first is their real farm and can't be started over
PlayerData.SCHEMA_VERSION = 1
-- Raise it when AnimalInfo.SIZE_CLASSES starts a class lower: owned animals that move
-- up a class then count there in the index too. 3 = Big over 1.75x, Huge over 3.5x, Gigantic over 5.5x.
PlayerData.SIZE_BANDS = 3
PlayerData.AUTOSAVE_SECONDS = 120
PlayerData.LOAD_RETRIES = 4
PlayerData.HANDOVER_SECONDS = 30 -- longer than FINAL_WAITS together
PlayerData.CLOSE_SECONDS = 28 -- Roblox gives a closing server 30
local HANDOVER_RETRY = 1 -- seconds between two looks
-- How soon after loading a save of version 81 that server's last one can still come in, and
-- when to look for it.
local OLDER_SECONDS = 20
local OLDER_LOOKS = { 5, 15 }
-- Seconds between the tries of one save. The last one, when they leave, has more of them.
local SAVE_WAITS = { 1, 2 }
local FINAL_WAITS = { 1, 2, 4, 6, 8 }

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
	session: string,
	loadedAt: number, -- os.clock()
	loadedSave: number, -- the savedAt of what was loaded
	releasing: boolean, -- they left: the last save is on its way
	leftAt: number?, -- os.time() then
	slot: number?, -- which of their saves this is, nil = not written down yet
	moving: boolean?, -- useSave is changing to another one
	replacement: any, -- that other one. From then on it is what gets saved, and `data` no longer counts
}

local profiles: { [any]: Profile } = {}
local loading = 0 -- players
local closing = false -- the server is shutting down
local store: any = nil
local savesStore: any = nil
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

local function cleanSlot(slot: any): number?
	return if finite(slot) and slot % 1 == 0 and slot >= 1 and slot <= PlayerData.SAVES then slot else nil
end

function PlayerData.defaultData()
	return {
		version = PlayerData.SCHEMA_VERSION,
		coins = Progression.STARTING_COINS,
		earned = 0,
		inventory = table.clone(PlayerData.STARTER_GIFT),
		landTier = 1,
		barnTier = 1,
		barn = nil,
		items = {},
		bucket = { tier = 1, water = 0 },
		feedOpen = {},
		animals = {},
		goods = {},
		goodsAt = {},
		index = {},
		levels = Levels.fresh(),
		rebirths = 0,
		upgrades = Upgrades.clean(nil),
		tickets = table.clone(Worlds.STARTING_TICKETS),
		ticketsPaid = {},
		autoTickets = false,
		unlockedZone = 0,
		orders = Orders.clean(nil),
		crates = {},
		crateBuys = { window = 0, bought = {} },
		hotbar = {},
		newItems = {},
		newIndex = {},
		tutorial = Tutorial.fresh(),
		buildLesson = false,
		changelogSeen = Changelog.LATEST, -- a new player has not missed anything
		settings = Settings.fresh(),
		trades = {},
		unlocks = {},
	}
end

-- What one side of a trade hands over.
export type Bundle = { animals: { any }, goods: { [string]: number }, items: { [string]: number }, coins: number }

-- { [crate id] = count }
local function cleanCrates(raw: any): { [string]: number }
	local out = {}
	for id, count in if type(raw) == "table" then raw else {} do
		if Catalog.CRATES_BY_ID[id] and finite(count) and count >= 1 then
			out[id] = math.floor(count)
		end
	end
	return out
end

local function cleanCrateBuys(raw: any)
	local out = { window = 0, bought = {} }
	if type(raw) == "table" and finite(raw.window) and type(raw.bought) == "table" then
		out.window = raw.window
		out.bought = cleanCrates(raw.bought)
	end
	return out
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
		placed = { x = rec.placed.x, z = rec.placed.z, yaw = if finite(rec.placed.yaw) then rec.placed.yaw else 0, loose = rec.placed.loose == true or nil, strayed = if rec.placed.loose == true and finite(rec.placed.strayed) then math.max(0, rec.placed.strayed) else nil, up = rec.placed.up == true or nil, oldFence = rec.placed.oldFence == true or nil, oldFeed = rec.placed.oldFeed == true or nil }
	end
	return {
		uid = rec.uid,
		variant = rec.variant,
		size = size,
		finish = finish,
		name = if type(rec.name) == "string" and rec.name ~= "" then AnimalInfo.savedName(rec.name, rec.variant) else AnimalInfo.label(rec.variant, nil, finish),
		water = math.clamp(if finite(rec.water) then rec.water else AnimalInfo.START_WATER, 0, needs.maxWater),
		food = math.clamp(if finite(rec.food) then rec.food else AnimalInfo.START_FOOD, 0, needs.maxFood),
		grow = if finite(rec.grow) then math.max(0, rec.grow) else 0,
		homeward = if rec.homeward == true and not placed then true else nil,
		placed = placed,
	}
end

-- Things that are no longer sold turn into what replaced them.
local function currentId(id: any): any
	local feeder = Feed.REPLACED[id]
	return if feeder then feeder.id else Water.REPLACED[id] or id
end

local function cleanBundle(raw: any): Bundle
	local out: Bundle = { animals = {}, goods = {}, items = {}, coins = 0 }
	if type(raw) ~= "table" then
		return out
	end
	for _, rec in if type(raw.animals) == "table" then raw.animals else {} do
		local animal = cleanAnimal(rec)
		if animal then
			animal.placed = nil
			animal.homeward = nil
			table.insert(out.animals, animal)
		end
	end
	out.goods = Goods.clean(raw.goods)
	out.coins = if finite(raw.coins) then math.max(0, math.floor(raw.coins)) else 0
	for savedId, count in if type(raw.items) == "table" then raw.items else {} do
		local id = currentId(savedId)
		if type(id) == "string" and Catalog.get(id) and finite(count) and count >= 1 then
			out.items[id] = (out.items[id] or 0) + math.floor(count)
		end
	end
	return out
end

-- For loading and for saving: a copy that shares nothing with `raw`.
local function cleanTrades(raw: any)
	local out = {}
	if type(raw) == "table" then
		for id, trade in raw do
			if type(id) == "string" and type(trade) == "table" then
				out[id] = { gave = cleanBundle(trade.gave), got = cleanBundle(trade.got), with = if type(trade.with) == "string" then trade.with else "" }
			end
		end
	end
	return out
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
		if (data.tickets[Worlds.ticketKey(OpenZones.worldOf(zoneId))] or 0) > 0 then
			unlocked = math.max(unlocked, zoneId)
		end
	end
	if listedAdmin then
		return unlocked
	end
	return math.max(unlocked, if finite(raw.deepestZone) then raw.deepestZone else deepestFrom(data))
end

-- For a save from before earnings were counted: what they have, and what their upgrades cost.
local function earnedAtLeast(data: any): number
	local total = data.coins
	for _, line in Upgrades.LINES do
		for tier = 2, math.min(data.upgrades[line.id] or 1, #line.tiers) do
			total += line.tiers[tier].cost
		end
	end
	return total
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
				-- The feed it remembers; in a save from before that, what there is most of in it.
				local lastFeed: string? = nil
				if feedTrough then
					local most = Feed.mostOf(feed)
					lastFeed = if type(rec.lastFeed) == "string" and Feed.BAGS_BY_ID[rec.lastFeed] then rec.lastFeed elseif most then most.id else nil
				end
				table.insert(items, { uid = rec.uid, id = id, x = rec.x, y = rec.y, z = rec.z, yaw = rec.yaw, len = rec.len, gate = if rec.gate == 1 or rec.gate == -1 then rec.gate else nil, water = water, feed = feed, lastFeed = lastFeed, curved = if rec.curved == true and PathLayers.isPath(id) then true else nil })
			end
		end
		if raw.flatPaths ~= true then
			PathLayers.fromOldTiles(items, data.barn, Progression.BARN_TIERS[data.barnTier])
		end
		if raw.pathsJoined ~= true then
			-- The paths had other surfaces: what stands on them comes along.
			PathLayers.settle(items, nil, data.barn, Progression.BARN_TIERS[data.barnTier])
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
	if raw.nineFences ~= true then
		-- From before the fences past Mythic: what stands on the farm stays held by the fence it has.
		for _, animal in data.animals do
			if animal.placed and Feed.tierOfSpecies(AnimalInfo.speciesOf(animal.variant)) > Catalog.OLD_BEST_FENCE then
				animal.placed.oldFence = true
			end
		end
	end
	if raw.nineFeeds ~= true then
		-- From before the feeds past Mythic: what stands on the farm goes on eating Mythic.
		for _, animal in data.animals do
			if animal.placed and Feed.tierOfSpecies(AnimalInfo.speciesOf(animal.variant)) > Feed.OLD_BEST then
				animal.placed.oldFeed = true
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
	data.goodsAt = Goods.cleanTimes(raw.goodsAt, data.goods)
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
	data.earned = if finite(raw.earned) then math.max(0, math.floor(raw.earned)) else earnedAtLeast(data)
	data.orders = Orders.clean(raw.orders)
	if not finite(raw.unlockedZone) then
		data.orders.window = -1 -- made by the older rules: they get a new board
	end
	data.crates = cleanCrates(raw.crates)
	data.crateBuys = cleanCrateBuys(raw.crateBuys)
	data.hotbar = Hotbar.clean(raw.hotbar, function(uid)
		for _, animal in data.animals do
			if animal.uid == uid then
				return true
			end
		end
		return false
	end)
	data.newItems = NewItems.clean(raw.newItems)
	data.newIndex = AnimalIndex.cleanNew(raw.newIndex, data.indexAdmin or data.index)
	-- isNew: never got an animal or coins. The rest played before there was a tutorial, and don't get it.
	local isNew = #data.animals == 0 and next(data.index) == nil and next(data.goods) == nil and data.coins == 0 and data.rebirths == 0
	data.tutorial = Tutorial.clean(raw.tutorial, isNew)
	data.buildLesson = raw.buildLesson == true
	data.changelogSeen = if finite(raw.changelogSeen) then raw.changelogSeen elseif isNew then Changelog.LATEST else 0
	data.settings = Settings.clean(raw.settings)
	data.trades = cleanTrades(raw.trades)
	data.unlocks = Worlds.cleanUnlocks(raw.unlocks)
	data.awaySince = if finite(raw.savedAt) then raw.savedAt else nil
	data.tripSeconds = if finite(raw.tripSeconds) then math.max(0, raw.tripSeconds) else nil
	return data
end

-- The levels an admin left in a save for whoever has it, or nil.
export type LevelEdit = { speed: number, strength: number }
local function levelEditOf(raw: any): LevelEdit?
	local edit = if type(raw) == "table" then raw.levelEdit else nil
	if type(edit) ~= "table" or not finite(edit.speed) or not finite(edit.strength) then
		return nil
	end
	return { speed = math.floor(edit.speed), strength = math.floor(edit.strength) }
end

local levelsEdited: (any) -> () = function() end

-- fn(player) runs when levels that an admin chose on another server have come in.
function PlayerData.onLevelsEdited(fn: (any) -> ())
	levelsEdited = fn
end

-- `old` is what the store has now: did a server that doesn't know about visits write it since
-- this one loaded, and is it newer? Right after loading it is the end of the visit before
-- this one, and after they left it is from a visit after it.
local function isOlderServers(p: Profile, old: any): boolean
	if type(old) ~= "table" or type(old.session) == "table" then
		return false
	end
	local savedAt = if finite(old.savedAt) then old.savedAt else 0
	return (os.clock() - p.loadedAt < OLDER_SECONDS and savedAt >= p.loadedSave) or (p.leftAt ~= nil and savedAt > p.leftAt)
end

-- Their farm here is from before the end of their last visit. Nothing has happened to it
-- yet, so they load it again.
local function sendAway(player: any, p: Profile)
	p.canSave = false
	if not p.releasing then
		pcall(function()
			player:Kick("Your farm was still being saved by the server you came from. It's safe now, so please join again!")
		end)
	end
end

-- After loading a save of version 81.
local function checkOlder(player: any, p: Profile)
	for _, after in OLDER_LOOKS do
		task.delay(after, function()
			local ds = getStore()
			if profiles[player] ~= p or p.releasing or not p.canSave or not ds then
				return
			end
			local newer = false
			pcall(function()
				ds:UpdateAsync(keyFor(player.UserId), function(old)
					newer = isOlderServers(p, old)
					return nil -- changes nothing
				end)
			end)
			if newer and profiles[player] == p then
				sendAway(player, p)
			end
		end)
	end
end

-- Loads (or creates) a player's data. Yields while the DataStore answers, and while the
-- server they just left is still saving (see "One server at a time" above). Nil when
-- wanted() says that they left during that wait.
function PlayerData.load(player: any, wanted: (() -> boolean)?)
	if profiles[player] then
		return profiles[player].data
	end
	local profile: Profile = { data = nil, dirty = false, canSave = false, saving = false, lastSave = os.clock(), session = HttpService:GenerateGUID(false), loadedAt = 0, loadedSave = 0, releasing = false }
	local fromOlder = false
	local ds = getStore()
	if ds then
		loading += 1
		local key = keyFor(player.UserId)
		local loaded, raw = false, nil
		local failures = 0
		local holder, patience = nil :: any, 0 -- the visit being waited for, and until when
		while not loaded and not closing do
			local held = false
			local ok, err = pcall(function()
				ds:UpdateAsync(key, function(old)
					local session = if type(old) == "table" then old.session else nil
					held = type(session) == "table" and session.open == true and session.id ~= profile.session
					if held and session.id ~= holder then
						holder, patience = session.id, os.clock() + PlayerData.HANDOVER_SECONDS
					end
					held = held and os.clock() < patience
					if held then
						return nil -- changes nothing
					end
					local edit = levelEditOf(old)
					if edit then
						old = table.clone(old)
						old.levelEdit = nil
						local rebirths = Levels.cleanRebirths(old.rebirths)
						old.levels = Levels.set(Levels.clean(old.levels, rebirths), rebirths, edit)
					end
					raw = old
					local new: any
					if type(old) == "table" then
						new = table.clone(old)
					else
						new = PlayerData.serialize(PlayerData.defaultData()) -- one that every version can load
						new.fresh = true
					end
					new.session = { id = profile.session, open = true }
					return new
				end)
			end)
			if ok and held then
				task.wait(HANDOVER_RETRY)
				if wanted and not wanted() then
					loading -= 1
					return nil
				end
			elseif ok then
				loaded = true
			elseif isAccessError(err) then
				warnUnavailable(err)
				break
			else
				failures += 1
				warn(string.format("[PlayerData] load attempt %d for %s failed: %s", failures, key, tostring(err)))
				if failures >= PlayerData.LOAD_RETRIES then
					break
				end
				task.wait(failures * 1.5)
			end
		end
		if loaded and type(raw) == "table" then
			profile.slot = cleanSlot(raw.slot)
		end
		if not loaded or (type(raw) == "table" and raw.fresh) then
			raw = nil
		end
		if type(raw) == "table" then
			fromOlder = type(raw.session) ~= "table"
			profile.loadedSave = if finite(raw.savedAt) then raw.savedAt else 0
		end
		profile.loadedAt = os.clock()
		profile.data = PlayerData.sanitize(raw, AdminList.isListed(player))
		profile.canSave = loaded
		if not Places.holds(Worlds.HOME) then
			profile.data.tripSince = os.time() -- their farm waits in another place
		end
		loading -= 1
		if not loaded and not storeUnavailable then
			warn("[PlayerData] could not load data for " .. key .. "; this session will not be saved")
		end
	else
		profile.data = PlayerData.defaultData()
	end
	profiles[player] = profile
	if fromOlder then
		checkOlder(player, profile)
	end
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

-- True when a loading error means that nothing of this visit is kept. Not in Studio
-- without DataStores.
function PlayerData.isUnsaved(player: any): boolean
	local p = profiles[player]
	return p ~= nil and not p.canSave and not storeUnavailable
end

-- False in Studio without DataStores: nothing is saved there, and that is fine.
function PlayerData.keepsSaves(): boolean
	return getStore() ~= nil and not storeUnavailable
end

-- True from the moment they leave, or go to another of their saves.
function PlayerData.isLeaving(player: any): boolean
	local p = profiles[player]
	return p == nil or p.releasing or p.moving == true or closing
end

-- A plain copy of the data as stored.
function PlayerData.serialize(data: any)
	local trip = (data.tripSeconds or 0) + (if data.tripSince then math.max(0, os.time() - data.tripSince) else 0)
	local inv = {}
	for id, count in data.inventory do
		if count > 0 then
			inv[id] = count
		end
	end
	local items = {}
	for _, rec in data.items do
		table.insert(items, { uid = rec.uid, id = rec.id, x = rec.x, y = rec.y, z = rec.z, yaw = rec.yaw, len = rec.len, gate = rec.gate, water = rec.water, feed = rec.feed and table.clone(rec.feed), lastFeed = rec.lastFeed, curved = rec.curved })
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
			homeward = rec.homeward,
			placed = rec.placed and { x = rec.placed.x, z = rec.placed.z, yaw = rec.placed.yaw, loose = rec.placed.loose, strayed = rec.placed.strayed, up = rec.placed.up, oldFence = rec.placed.oldFence, oldFeed = rec.placed.oldFeed } or nil,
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
		earned = data.earned,
		inventory = inv,
		landTier = data.landTier,
		barnTier = data.barnTier,
		barn = data.barn and { x = data.barn.x, z = data.barn.z, yaw = data.barn.yaw } or nil,
		items = items,
		flatPaths = true, -- the farm has been through PathLayers.fromOldTiles
		pathsJoined = true, -- and what stands on its paths is at the height they have now
		bucket = { tier = data.bucket.tier, water = data.bucket.water },
		feedOpen = table.clone(data.feedOpen),
		animals = animals,
		nineFences = true, -- made since there are fences past Mythic
		nineFeeds = true, -- and feeds
		goods = table.clone(data.goods),
		goodsAt = Goods.cleanTimes(data.goodsAt, data.goods), -- a trade takes goods without them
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
		crates = cleanCrates(data.crates),
		crateBuys = cleanCrateBuys(data.crateBuys),
		hotbar = Hotbar.clean(data.hotbar),
		newItems = NewItems.clean(data.newItems),
		newIndex = table.clone(data.newIndex),
		tutorial = Tutorial.toSave(data.tutorial),
		buildLesson = data.buildLesson,
		changelogSeen = data.changelogSeen,
		settings = Settings.toSave(data.settings),
		trades = cleanTrades(data.trades),
		unlocks = Worlds.cleanUnlocks(data.unlocks),
		savedAt = data.awaySince or os.time(), -- not caught up yet: that time still counts
		tripSeconds = if trip > 0 then trip else nil,
	}
end

-- One save, with its retries. The caller holds p.saving. `taken`: another server has them now.
local function write(player: any, p: Profile, ds: any, final: boolean?): (boolean, boolean)
	local key = keyFor(player.UserId)
	local ok, err, taken = false, nil, false
	local waits = if final then FINAL_WAITS else SAVE_WAITS
	local edit: LevelEdit? = nil -- kept for the next try: a write that seemed to fail may have removed it
	for attempt = 1, #waits + 1 do
		p.dirty = false -- what changes from here on is for the next save
		local snapshot: any = if p.replacement then table.clone(p.replacement) else PlayerData.serialize(p.data)
		snapshot.slot = p.slot
		snapshot.session = { id = p.session, open = not final }
		ok, err = pcall(function()
			ds:UpdateAsync(key, function(old)
				local session = if type(old) == "table" then old.session else nil
				taken = type(session) == "table" and session.id ~= p.session or isOlderServers(p, old)
				if taken then
					return nil
				end
				edit = if p.replacement then nil else levelEditOf(old) or edit
				if edit then
					snapshot.levels = Levels.set(snapshot.levels, snapshot.rebirths, edit)
				end
				return snapshot
			end)
		end)
		if ok then
			break
		end
		p.dirty = true
		warn(string.format("[PlayerData] save attempt %d for %s failed: %s", attempt, key, tostring(err)))
		if isAccessError(err) then
			break
		end
		if waits[attempt] then
			task.wait(waits[attempt])
		end
	end
	if ok and not taken then
		p.lastSave = os.clock()
	end
	if edit and not taken then
		p.data.levels = Levels.set(p.data.levels, p.data.rebirths, edit)
		p.dirty = true -- they may have got XP since the snapshot
		if not p.releasing then
			task.spawn(levelsEdited, player)
		end
	end
	return ok and not taken, taken
end

local function takenOver(player: any, p: Profile)
	sendAway(player, p)
	warn("[PlayerData] another server has " .. keyFor(player.UserId) .. " now, so this one no longer saves it")
end

-- Saves a player's data as it is now, after a save that is still going. `final` is the last
-- one: it tries for longer, and lets the next server have them.
function PlayerData.save(player: any, final: boolean?): boolean
	local p = profiles[player]
	while p and p.saving do
		task.wait(0.1)
		p = profiles[player]
	end
	local ds = if p and p.canSave and not storeUnavailable then getStore() else nil
	if not p or not ds then
		return false
	end
	p.saving = true
	local ok, taken = write(player, p, ds, final)
	p.saving = false
	if taken then
		takenOver(player, p)
	end
	return ok
end

-------------------------------------------------------------------------------
-- Somebody who isn't on this server
-------------------------------------------------------------------------------
-- open: a server has them now, or one that had them crashed. waiting: levels are still waiting
-- for that server, and speed and strength are those.
export type Away = { speed: number, strength: number, rebirths: number, open: boolean, waiting: boolean }

local function awayFrom(raw: any): Away
	local rebirths = Levels.cleanRebirths(raw.rebirths)
	local edit = levelEditOf(raw)
	local levels = Levels.clean(raw.levels, rebirths)
	if edit then
		levels = Levels.set(levels, rebirths, edit)
	end
	return {
		speed = levels.speed.level,
		strength = levels.strength.level,
		rebirths = rebirths,
		open = type(raw.session) == "table" and raw.session.open == true,
		waiting = edit ~= nil,
	}
end

-- Looks at their save, and with `wanted` changes the levels in it. Returns how it is afterwards, or nil
-- and why not. Yields. The levels have to be within the limit of the rebirths in the save.
function PlayerData.editLevels(userId: number, wanted: LevelEdit?): (Away?, string?)
	local ds = getStore()
	if not ds or storeUnavailable then
		return nil, "Nothing is saved here, so only players in this server can be changed."
	end
	local found: Away?, why: string? = nil, nil
	for attempt = 1, #SAVE_WAITS + 1 do
		local ok, err = pcall(function()
			ds:UpdateAsync(keyFor(userId), function(old)
				found, why = nil, nil
				-- A fresh one that nobody is playing has nothing in it yet.
				if type(old) ~= "table" or (old.fresh and not (type(old.session) == "table" and old.session.open)) then
					why = "They haven't played Farmerville yet."
					return nil
				end
				local now = awayFrom(old)
				if not wanted then
					found = now
					return nil -- changes nothing
				end
				local limit = Levels.limit(now.rebirths)
				if wanted.speed > limit or wanted.strength > limit then
					why = string.format("With %d rebirth%s their levels can't go over %d.", now.rebirths, if now.rebirths == 1 then "" else "s", limit)
					return nil
				end
				local new = table.clone(old)
				if now.open then
					new.levelEdit = { speed = wanted.speed, strength = wanted.strength }
				else
					new.levels = Levels.set(Levels.clean(old.levels, now.rebirths), now.rebirths, wanted)
					new.levelEdit = nil
				end
				found = awayFrom(new)
				return new
			end)
		end)
		if ok then
			return found, why
		end
		warn(string.format("[PlayerData] levels of %s attempt %d failed: %s", keyFor(userId), attempt, tostring(err)))
		if isAccessError(err) then
			break
		end
		if SAVE_WAITS[attempt] then
			task.wait(SAVE_WAITS[attempt])
		end
	end
	return nil, "Their save couldn't be reached. Try again in a moment."
end

-------------------------------------------------------------------------------
-- An admin's other saves
-------------------------------------------------------------------------------
export type Summary = { coins: number, animals: number, rebirths: number, land: number }

local function summary(data: any): Summary
	return { coins = data.coins, animals = #data.animals, rebirths = data.rebirths, land = data.landTier }
end

local function savesKey(player: any): string
	return keyFor(player.UserId) .. "_saves"
end

-- UpdateAsync with retries. An error after the last one.
local function change(key: string, fn: (any) -> any)
	for attempt = 1, #SAVE_WAITS + 1 do
		local ok, err = pcall(function()
			savesStore = savesStore or DataStoreService:GetDataStore(PlayerData.SAVES_STORE_NAME)
			savesStore:UpdateAsync(key, fn)
		end)
		if ok then
			return
		end
		warn(string.format("[PlayerData] %s attempt %d failed: %s", key, attempt, tostring(err)))
		if not SAVE_WAITS[attempt] then
			error("the data store doesn't answer", 0)
		end
		task.wait(SAVE_WAITS[attempt])
	end
end

-- Not with GetAsync, which can answer with what was there a few seconds ago.
local function readNow(key: string): any
	local found: any = nil
	change(key, function(old)
		found = old
		return nil -- changes nothing
	end)
	return found
end

-- What is parked, and which one they play. An error when the data store doesn't answer.
local function readSaves(player: any, p: Profile): ({ [string]: any }, number)
	local list = readNow(savesKey(player))
	list = if type(list) == "table" then list else {}
	return if type(list.saves) == "table" then list.saves else {}, p.slot or cleanSlot(list.active) or 1
end

-- All of their saves in order, `used = false` for one that hasn't been started, and the number of
-- the one they play. Nil when the data store doesn't answer.
function PlayerData.listSaves(player: any): ({ any }?, number?)
	local p = profiles[player]
	if not p or not p.canSave then
		return nil, nil
	end
	local ok, parked, current = pcall(readSaves, player, p)
	if not ok then
		return nil, nil
	end
	local out = {}
	for slot = 1, PlayerData.SAVES do
		local info = if slot == current then summary(p.data) else parked[tostring(slot)]
		local one: any = if type(info) == "table" then table.clone(info) else {}
		one.used = type(info) == "table"
		out[slot] = one
	end
	return out, current
end

-- The steps of useSave. Whatever stops it before the last one, the save they play is still the
-- one under their own key, so nothing is lost. Returns why it stopped, and whether another
-- server has them.
local function changeTo(player: any, p: Profile, ds: any, slot: number, fresh: boolean): (string?, boolean?)
	local parked, current = readSaves(player, p)
	if slot == current and not fresh then
		return "You're already playing that save."
	end
	-- 1. The new one.
	local target: any = nil
	if not fresh and parked[tostring(slot)] then
		target = readNow(keyFor(player.UserId) .. "_s" .. slot)
		if type(target) ~= "table" then
			return "That save couldn't be read, so nothing was changed."
		end
		target.savedAt = os.time() -- no time has passed there
		target.tripSeconds = nil
	else
		target = PlayerData.serialize(PlayerData.defaultData())
		target.fresh = true -- load() makes a new player of it
	end
	-- 2. The one they play says which one it is, before `active` below says something else.
	p.slot = current
	local ok, taken = write(player, p, ds)
	if not ok then
		return "Your farm couldn't be saved, so nothing was changed. Please try again.", taken
	end
	-- 3. From here on what happens on this server no longer counts, so nothing gets lost in between.
	if next(p.data.trades) then
		return "Your last trade is still being finished. Try again in a moment."
	end
	local now, info = PlayerData.serialize(p.data), summary(p.data)
	p.replacement = target
	if slot ~= current then
		change(keyFor(player.UserId) .. "_s" .. current, function()
			return now
		end)
	end
	change(savesKey(player), function(old)
		local list = if type(old) == "table" then old else {}
		list.saves = if type(list.saves) == "table" then list.saves else {}
		if slot ~= current then
			list.saves[tostring(current)] = info
		end
		list.active = slot
		return list
	end)
	-- 4. This one write makes the change.
	p.slot = slot
	ok, taken = write(player, p, ds)
	if not ok then
		p.slot = current
		return "The other save couldn't be opened, so nothing was changed. Please try again.", taken
	end
	return nil
end

-- Parks the save they play and puts save `slot` in its place, as it was left; a new farm if there
-- is none yet, or if `fresh`. They have to join again after it: this server still shows the old
-- one, and saves nothing more of it. Returns why not, or nil when it is done.
function PlayerData.useSave(player: any, slot: number, fresh: boolean): string?
	local p = profiles[player]
	local ds = if p and p.canSave and not storeUnavailable then getStore() else nil
	if not p or not ds then
		return "Your farm isn't being saved right now, so you can't change saves."
	elseif cleanSlot(slot) ~= slot or (slot == 1 and fresh) then
		return "Save 1 is your main farm and can't be started over."
	elseif p.moving or p.releasing then
		return "You're already on your way."
	end
	p.moving = true
	while p.saving do
		task.wait(0.1)
	end
	p.saving = true
	local ok, why, taken = pcall(changeTo, player, p, ds, slot, fresh)
	if not ok then
		warn("[PlayerData] changing saves failed: " .. tostring(why))
		why, taken = "The data store doesn't answer, so nothing was changed. Please try again.", false
	end
	if why then
		p.replacement = nil
		p.moving = nil
		p.dirty = true
	end
	p.saving = false
	if taken then
		takenOver(player, p)
	end
	return why
end

-- After loading failed: it may have been written after all that this visit is going on, and
-- then the next server would wait for nothing.
local function endVisit(player: any, id: string)
	local ds = getStore()
	pcall(function()
		(ds :: any):UpdateAsync(keyFor(player.UserId), function(old)
			local session = if type(old) == "table" then old.session else nil
			if type(session) ~= "table" or session.id ~= id or not session.open then
				return nil
			end
			local new = table.clone(old)
			new.session = { id = id, open = false }
			return new
		end)
	end)
end

-- Saves and forgets a player's data (on leave).
function PlayerData.release(player: any)
	local p = profiles[player]
	if not p then
		return
	end
	if p.releasing then
		while profiles[player] == p do
			task.wait(0.1)
		end
		return
	end
	p.releasing = true
	p.leftAt = os.time()
	if PlayerData.isUnsaved(player) then
		endVisit(player, p.session)
	else
		PlayerData.save(player, true)
	end
	profiles[player] = nil
end

-- fn() runs when the server shuts down, before everyone is saved. It mustn't wait.
local closingHandlers: { () -> () } = {}
function PlayerData.onClosing(fn: () -> ())
	table.insert(closingHandlers, fn)
end

local function close()
	closing = true
	for _, fn in closingHandlers do
		local ok, err = pcall(fn)
		if not ok then
			warn("[PlayerData] closing failed:", err)
		end
	end
	local t0 = os.clock()
	while (next(profiles) ~= nil or loading > 0) and os.clock() - t0 < PlayerData.CLOSE_SECONDS do
		for player, p in table.clone(profiles) do
			if not p.releasing then
				task.spawn(PlayerData.release, player)
			end
		end
		task.wait(0.1)
	end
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
		for player, p in table.clone(profiles) do
			if p.dirty and p.canSave and not p.saving then
				task.spawn(PlayerData.save, player)
			end
		end
	end)
	pcall(function()
		game:BindToClose(close)
	end)
end

-- For tests.
function PlayerData._reset()
	profiles = {}
	loading = 0
	closing = false
	store = nil
	savesStore = nil
	storeUnavailable = false
	warnedUnavailable = false
end

return PlayerData
