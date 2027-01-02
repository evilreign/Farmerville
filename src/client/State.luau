-- The latest PlayerState from the server plus a Changed signal.
--   State.current            the newest state table (always has every field)
--   State.Changed:Connect(fn) fn(newState, oldState)
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Progression = require(Shared.Config.Progression)
local WorldLayout = require(Shared.Config.WorldLayout)
local AnimalIndex = require(Shared.AnimalIndex)
local AnimalInfo = require(Shared.AnimalInfo)
local Changelog = require(Shared.Config.Changelog)
local Hotbar = require(Shared.Config.Hotbar)
local Levels = require(Shared.Config.Levels)
local Orders = require(Shared.Config.Orders)
local Settings = require(Shared.Config.Settings)
local Tutorial = require(Shared.Config.Tutorial)
local Upgrades = require(Shared.Config.Upgrades)
local Worlds = require(Shared.Config.Worlds)
local Signal = require(script.Parent.Signal)

export type LevelInfo = { level: number, xp: number, needed: number, limit: number }
export type RebirthInfo = {
	count: number,
	ready: boolean,
	reason: string?, -- what is missing, when not ready
	trainingMultiplier: number, -- from rebirths only
	coinMultiplier: number,
}

export type OrderBoard = {
	window: number, -- which 5 minutes the board belongs to
	endsAt: number, -- os.time() of the next one
	list: { Orders.Order },
	shown: string?, -- the good being advertised for the next board
	shown2: string?, -- and the one in the second place
	slots: number, -- how many they can advertise at once: 2 once they have been in World 2
}

export type PlayerState = {
	coins: number,
	inventory: { [string]: number },
	feedOpen: { [string]: number }, -- what is left in opened bags of feed, by bag
	plotId: number?,
	landTier: number,
	barnTier: number,
	crates: { [string]: number }, -- bought and not opened yet, by crate
	crateShop: { endsAt: number, stock: { [string]: number } }, -- how many of each crate are left for you
	animals: { AnimalInfo.AnimalRecord }, -- every owned animal, placed or in the bag
	goods: { [string]: number }, -- what the animals gave, by key (Config/Goods.luau)
	goodsAt: { [string]: number }, -- when the last one of each was collected
	index: AnimalIndex.Caught, -- what has ever been caught, by variant and size or finish
	newIndex: AnimalIndex.Refs, -- what was found for the index and wasn't looked at yet
	newItems: { [string]: boolean }, -- what came into the inventory and wasn't looked at yet (Shared/NewItems.luau)
	hotbar: Hotbar.Slots, -- what the numbered bar's slots are for
	tickets: { [string]: number }, -- zone tickets by Worlds.ticketKey
	ticketsPaid: { [string]: { number } }, -- what they cost, without the free ones. The last is refunded first
	freeTicket: boolean, -- can't pay to get into Zone 1: the World 1 Zone 1 ticket is free
	autoTickets: boolean, -- buy a missing zone ticket when walking through its gate
	ticketsOnSale: { [string]: boolean }, -- by Worlds.ticketKey: the zone is open and built
	worlds: { [string]: boolean }, -- world id (as a string) -> the portal can go there
	unlocks: { [string]: boolean }, -- what the player has opened for themselves (Worlds.UNLOCKS)
	mineOpen: boolean, -- the abandoned mine can be dug out: World 2 is open, or they are an admin
	levels: { speed: LevelInfo, strength: LevelInfo },
	rebirth: RebirthInfo,
	trainingBoost: { speed: number, strength: number }, -- everything that multiplies XP, gear and rebirths together
	orders: OrderBoard,
	upgrades: { [string]: number }, -- Upgrades line id -> tier
	boards: { [string]: number }?, -- your scores for the global leaderboards, nil for who isn't on them (Config/Leaderboards.luau)
	isStudio: boolean,
	isAdmin: boolean, -- has the admin perks now, such as flying
	adminPanel: boolean, -- sees the Admin button, also with the perks turned off
	tutorial: Tutorial.Saved, -- how far the player is in it
	buildLesson: boolean, -- has had the lesson in build mode
	changelogSeen: number, -- the newest version whose changes they have seen
	settings: Settings.Values, -- as they were when they joined; from then on client/Settings.luau has them
}

local State = {}

local function levelInfo(raw: any): LevelInfo
	local s = if type(raw) == "table" then raw else {}
	return {
		level = tonumber(s.level) or 1,
		xp = tonumber(s.xp) or 0,
		needed = tonumber(s.needed) or Levels.needed(1),
		limit = tonumber(s.limit) or Levels.limit(0),
	}
end

local function rebirthInfo(raw: any): RebirthInfo
	local s = if type(raw) == "table" then raw else {}
	return {
		count = tonumber(s.count) or 0,
		ready = s.ready == true,
		reason = if type(s.reason) == "string" then s.reason else nil,
		trainingMultiplier = tonumber(s.trainingMultiplier) or 1,
		coinMultiplier = tonumber(s.coinMultiplier) or 1,
	}
end

local function trainingBoost(raw: any): { speed: number, strength: number }
	local s = if type(raw) == "table" then raw else {}
	return { speed = tonumber(s.speed) or 1, strength = tonumber(s.strength) or 1 }
end

local function upgradeTiers(raw: any): { [string]: number }
	local out = {}
	for _, line in Upgrades.LINES do
		local tier = if type(raw) == "table" then tonumber(raw[line.id]) else nil
		out[line.id] = math.clamp(tier or 1, 1, #line.tiers)
	end
	return out
end

State.received = false -- true once the server has sent a state
State.current = {
	coins = 0,
	inventory = {},
	feedOpen = {},
	plotId = nil,
	landTier = 1,
	barnTier = 1,
	crates = {},
	crateShop = { endsAt = 0, stock = {} },
	animals = {},
	goods = {},
	goodsAt = {},
	index = {},
	newIndex = {},
	newItems = {},
	hotbar = {},
	tickets = {},
	ticketsPaid = {},
	freeTicket = false,
	autoTickets = false,
	ticketsOnSale = {},
	worlds = {},
	unlocks = {},
	mineOpen = false,
	levels = { speed = levelInfo(nil), strength = levelInfo(nil) },
	rebirth = rebirthInfo(nil),
	trainingBoost = trainingBoost(nil),
	orders = { window = -1, endsAt = 0, list = {}, shown = nil, shown2 = nil, slots = 1 },
	upgrades = upgradeTiers(nil),
	isStudio = false,
	isAdmin = false,
	adminPanel = false,
	tutorial = Tutorial.clean(nil),
	buildLesson = false,
	changelogSeen = Changelog.LATEST,
	settings = Settings.fresh(),
} :: PlayerState

State.Changed = Signal.new()

local function sanitize(raw: any): PlayerState
	local s = if type(raw) == "table" then raw else {}
	local crateShop = if type(s.crateShop) == "table" then s.crateShop else {}
	local plotId = tonumber(s.plotId)
	if plotId and not WorldLayout.PLOTS[plotId] then
		plotId = nil
	end
	local orders = if type(s.orders) == "table" then s.orders else {}
	return {
		coins = tonumber(s.coins) or 0,
		inventory = if type(s.inventory) == "table" then s.inventory else {},
		feedOpen = if type(s.feedOpen) == "table" then s.feedOpen else {},
		plotId = plotId,
		landTier = math.clamp(tonumber(s.landTier) or 1, 1, #Progression.LAND_TIERS),
		barnTier = math.clamp(tonumber(s.barnTier) or 1, 1, #Progression.BARN_TIERS),
		crates = if type(s.crates) == "table" then s.crates else {},
		crateShop = {
			endsAt = tonumber(crateShop.endsAt) or 0,
			stock = if type(crateShop.stock) == "table" then crateShop.stock else {},
		},
		animals = if type(s.animals) == "table" then s.animals else {},
		goods = if type(s.goods) == "table" then s.goods else {},
		goodsAt = if type(s.goodsAt) == "table" then s.goodsAt else {},
		index = if type(s.index) == "table" then s.index else {},
		newIndex = if type(s.newIndex) == "table" then s.newIndex else {},
		newItems = if type(s.newItems) == "table" then s.newItems else {},
		hotbar = Hotbar.clean(s.hotbar),
		tickets = if type(s.tickets) == "table" then s.tickets else {},
		ticketsPaid = if type(s.ticketsPaid) == "table" then s.ticketsPaid else {},
		freeTicket = s.freeTicket == true,
		autoTickets = s.autoTickets == true,
		ticketsOnSale = if type(s.ticketsOnSale) == "table" then s.ticketsOnSale else {},
		worlds = if type(s.worlds) == "table" then s.worlds else {},
		unlocks = Worlds.cleanUnlocks(s.unlocks),
		mineOpen = s.mineOpen == true,
		levels = {
			speed = levelInfo(type(s.levels) == "table" and s.levels.speed),
			strength = levelInfo(type(s.levels) == "table" and s.levels.strength),
		},
		rebirth = rebirthInfo(s.rebirth),
		trainingBoost = trainingBoost(s.trainingBoost),
		orders = {
			window = tonumber(orders.window) or -1,
			endsAt = tonumber(orders.endsAt) or 0,
			list = if type(orders.list) == "table" then orders.list else {},
			shown = if type(orders.shown) == "string" then orders.shown else nil,
			shown2 = if type(orders.shown2) == "string" then orders.shown2 else nil,
			slots = if orders.slots == 2 then 2 else 1,
		},
		upgrades = upgradeTiers(s.upgrades),
		boards = if type(s.boards) == "table" then s.boards else nil,
		isStudio = s.isStudio == true,
		isAdmin = s.isAdmin == true,
		adminPanel = s.adminPanel == true,
		tutorial = Tutorial.clean(s.tutorial),
		buildLesson = s.buildLesson == true,
		changelogSeen = tonumber(s.changelogSeen) or Changelog.LATEST,
		settings = Settings.clean(s.settings),
	}
end

function State.set(raw: any)
	local old = State.current
	State.current = sanitize(raw)
	State.received = true
	State.Changed:Fire(State.current, old)
end

function State.count(itemId: string): number
	return tonumber(State.current.inventory[itemId]) or 0
end

function State.plotInfo(): WorldLayout.PlotInfo?
	local id = State.current.plotId
	return if id then WorldLayout.PLOTS[id] else nil
end

-- The player's plot model, or nil if there is none or it has not streamed in.
function State.plotModel(): Model?
	local id = State.current.plotId
	if not id then
		return nil
	end
	local plots = workspace:FindFirstChild("Plots")
	local plot = plots and plots:FindFirstChild("Plot_" .. id)
	return plot :: Model?
end

-- Side length of the unlocked land square in studs.
function State.landSize(): number
	local plot = State.plotModel()
	local attr = plot and plot:GetAttribute("LandSize")
	local fromTier = Progression.LAND_TIERS[State.current.landTier].size
	if type(attr) == "number" and attr > 0 then
		-- Trust whichever is newer: the state arrives before the plot attribute replicates.
		return math.max(attr, fromTier)
	end
	return fromTier
end

function State.landTierInfo(): Progression.LandTier
	return Progression.LAND_TIERS[State.current.landTier]
end

function State.barnTierInfo(): Progression.BarnTier
	return Progression.BARN_TIERS[State.current.barnTier]
end

return State
