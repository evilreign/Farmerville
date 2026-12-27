--!strict
-- What each step of the tutorial says, where it points, and when it is done.
--   Steps.view(step, look) -> View           what to show now
--   Steps.isDone(step, look, start, replay)  `start`: the counts when the step began
--
-- Pure logic, so it can be tested without Roblox (tests/tutorial/check.luau). Guide.luau
-- looks at the game and fills in a Look.
--
-- A step that needs something the player doesn't have shows how to get that first
-- (buying feed without the coins for it says to sell something), so nobody gets stuck.
-- There is no way to skip a step, so each has to be possible, or done, for everyone.

local Steps = {}

-- isDone compares them with what they were when the step began, or with 0.
export type Counts = {
	speed: number, -- 0 without any Speed XP
	strength: number,
	zone: number, -- 1 inside a zone of World 1
	animals: number, -- owned
	placed: number, -- on the farm
	water: number, -- in troughs that work
	feed: number,
	poured: number, -- out of the bucket and out of bags since the tutorial started:
	fed: number, -- a big herd can empty a trough as fast as it fills
	goods: number, -- in the bag
	coins: number,
	bags: number, -- of feed
	stalls: number, -- visited on the walk round the market
}

export type Trough = { at: Vector3, works: boolean }

export type Look = {
	counts: Counts,
	inWorld1: boolean,
	nearMarket: boolean,
	nearFarm: boolean,
	hasFarm: boolean,
	inBarn: boolean,
	building: boolean, -- placing something now
	leading: string?, -- the animal on the lasso
	inBag: number, -- animals that aren't out on the farm
	speedMaxed: boolean, -- at the level limit, where training pays nothing
	strengthMaxed: boolean,
	waterFull: boolean, -- no trough that works has room for more
	feedFull: boolean,
	hasTicket: boolean, -- can walk into Zone 1
	freeTicket: boolean,
	bucketWater: number,
	ticketPrice: number,
	troughPrice: number,
	feedPrice: number,
	feedName: string,
	waterTrough: Trough?,
	feedTrough: Trough?,
	ownsWaterTrough: boolean, -- in the inventory
	ownsFeedTrough: boolean,
	harvest: { name: string, at: Vector3, ready: boolean, seconds: number }?,
	stall: { id: string, name: string }?, -- the next one to visit
	at: { [string]: Vector3? }, -- race, bull, portal, seller, gate, wild, barn, well, hank, stall, loose, and the shops "water" and "feed"
}

export type View = {
	text: string, -- what to do, in a few words
	detail: string?, -- a second, smaller line, only where it can't do without
	at: Vector3?, -- where the marker goes
	label: string?, -- on the marker
	button: string?, -- the button on the left to press: "Home", "Market" or "Inventory"
}

Steps.STALLS = { "training", "decor", "fences", "water", "feed" } -- once round, ending at the feed
local STALL_LINES = {
	training = "Meet Dusty: training gear",
	decor = "Meet Diana: decorations",
	fences = "Meet Fenwick: fences",
	water = "Meet Marina: water troughs",
	feed = "Meet Aemion: animal feed",
}

local function toMarket(look: Look, text: string, spot: string, label: string): View
	if look.inWorld1 or not look.nearMarket then
		return { text = "Press Market", button = "Market" }
	end
	return { text = text, at = look.at[spot], label = label }
end

-- nil when the player is on their farm already.
local function goHome(look: Look): View?
	if not look.hasFarm then
		return { text = "All farms are taken", detail = "Join again later to get your own." }
	end
	if look.inWorld1 or not look.nearFarm then
		return { text = "Press My Farm", button = "Home" }
	end
	return nil
end

-- Putting something from the bag into the barn.
local function intoBarn(look: Look, what: string): View
	if look.building then
		return { text = "Place it in your barn" }
	end
	if not look.inBarn then
		return { text = "Walk into your barn", at = look.at.barn, label = "Your barn" }
	end
	return { text = "Press Inventory", detail = string.format("Place your %s.", what), button = "Inventory" }
end

local views: { [string]: (Look) -> View } = {}

-- Selling something first, for a player who can't pay for what the step needs.
local function forCoins(look: Look, what: string, price: number): View
	local view = table.clone(views.sell(look))
	view.detail = view.detail or string.format("You need %d more coins for %s.", price - look.counts.coins, what)
	return view
end

function views.race(look: Look): View
	return toMarket(look, "Race a rooster", "race", "Rooster race")
end

function views.bull(look: Look): View
	return toMarket(look, "Ride the bull", "bull", "Mechanical bull")
end

function views.ticket(look: Look): View
	local canEarn = look.counts.animals > 0 or look.counts.goods > 0
	local short = not look.hasTicket and not look.freeTicket and look.counts.coins < look.ticketPrice
	if short and canEarn then
		return forCoins(look, "a ticket", look.ticketPrice)
	end
	if not look.inWorld1 then
		-- With nothing to earn coins from, the ticket is free (TicketService.isStuck).
		return toMarket(look, "Take the portal to World 1", "portal", "World portal")
	end
	if look.hasTicket then
		return { text = "Walk through the gate", at = look.at.gate, label = "Zone 1" }
	end
	return {
		text = if look.freeTicket then "Get your free ticket" elseif short then "Sell a ticket you don't need" else "Buy a Zone 1 ticket",
		detail = if short then string.format("You need %d more coins.", look.ticketPrice - look.counts.coins) else nil,
		at = look.at.seller,
		label = "Tilly",
	}
end

function views.catch(look: Look): View
	if look.leading then
		return { text = "Lead it out through the gate", at = look.at.gate, label = "Meadow Gate" }
	end
	if look.counts.zone < 1 then
		return views.ticket(look)
	end
	return { text = "Walk up to an animal", at = look.at.wild, label = "Wild animal" }
end

function views.place(look: Look): View
	if look.counts.animals < 1 then
		return views.catch(look)
	end
	if look.inBag < 1 then
		return { text = "Catch your runaway animal", at = look.at.loose, label = "Your animal" }
	end
	return goHome(look) or intoBarn(look, "animal")
end

-- A trough of the player's that works, or how to get one.
local function needTrough(look: Look, kind: "water" | "food", trough: Trough?, owned: boolean): View?
	if trough and trough.works then
		return nil
	end
	if trough then
		return { text = "Move this trough into your barn", at = trough.at, label = "Trough" }
	end
	if owned then
		return intoBarn(look, kind .. " trough")
	end
	if look.counts.coins < look.troughPrice then
		return forCoins(look, "a trough", look.troughPrice)
	end
	return toMarket(look, string.format("Buy a %s trough", kind), if kind == "water" then "water" else "feed", if kind == "water" then "Marina" else "Aemion")
end

function views.water(look: Look): View
	-- One to buy is at the market, not at home.
	local view = if look.waterTrough or look.ownsWaterTrough then goHome(look) else nil
	view = view or needTrough(look, "water", look.waterTrough, look.ownsWaterTrough)
	if view then
		return view
	end
	if look.bucketWater < 1 then
		return { text = "Fill your bucket", at = look.at.well, label = "Your well" }
	end
	return { text = "Pour the water in the trough", at = (look.waterTrough :: Trough).at, label = "Water trough" }
end

function views.collect(look: Look): View
	if look.counts.placed < 1 then
		return views.place(look)
	end
	local view = goHome(look)
	if view then
		return view
	end
	local harvest = look.harvest
	if not harvest then
		return { text = "Wait for your animal's item" }
	end
	if harvest.ready then
		return { text = "Collect the item", at = harvest.at, label = "Ready!" }
	end
	return {
		text = string.format("Item ready in %d seconds", math.max(5, math.ceil(harvest.seconds / 5) * 5)),
		at = harvest.at,
		label = harvest.name,
	}
end

function views.sell(look: Look): View
	if look.counts.goods < 1 then
		return views.collect(look)
	end
	return toMarket(look, "Sell your items to Hank", "hank", "Hank")
end

function views.market(look: Look): View
	local stall = look.stall
	if not stall then
		return { text = "You've met everyone!" }
	end
	return toMarket(look, STALL_LINES[stall.id], "stall", stall.name)
end

function views.buy(look: Look): View
	if look.counts.coins >= look.feedPrice then
		return toMarket(look, "Buy " .. look.feedName, "feed", "Aemion")
	end
	return forCoins(look, "feed", look.feedPrice)
end

function views.feed(look: Look): View
	if look.counts.bags < 1 then
		return views.buy(look)
	end
	local view = if look.feedTrough or look.ownsFeedTrough then goHome(look) else nil
	return view
		or needTrough(look, "food", look.feedTrough, look.ownsFeedTrough)
		or { text = "Pour the feed in the trough", at = (look.feedTrough :: Trough).at, label = "Food trough" }
end

function Steps.view(step: string, look: Look): View
	return views[step](look)
end

-- What has to go up for a step to be done. Whoever already has one of these is past the
-- step: they did it before the tutorial asked, or before they left last time.
local GOALS: { [string]: { string } } = {
	race = { "speed" },
	bull = { "strength" },
	ticket = { "zone", "animals" },
	catch = { "animals" },
	place = { "placed" },
	water = { "water", "poured" },
	collect = { "goods", "coins" },
	sell = { "coins" },
	buy = { "bags", "feed" },
	feed = { "feed", "fed" },
}

-- The steps that a player who has been playing already does once more, unless that can't be
-- done now. The rest would cost them a ticket, coins or a wait for what they already have.
local ANEW: { [string]: (Look) -> boolean } = {
	race = function(look)
		return not look.speedMaxed
	end,
	bull = function(look)
		return not look.strengthMaxed
	end,
	water = function(look)
		return not look.waterFull
	end,
	feed = function(look)
		return look.counts.bags > 0 and not look.feedFull
	end,
}

function Steps.isDone(step: string, look: Look, start: Counts, replay: boolean): boolean
	local now, before = look.counts :: any, start :: any
	if step == "market" then
		return now.stalls >= #Steps.STALLS
	end
	local anew = replay and ANEW[step] ~= nil and ANEW[step](look)
	for _, key in GOALS[step] do
		if now[key] > before[key] or (not anew and now[key] > 0) then
			return true
		end
	end
	return false
end

-- Drinking, selling and spending bring counts down: what comes after that is new again.
function Steps.lower(start: Counts, now: Counts)
	for key, value in now :: any do
		(start :: any)[key] = math.min((start :: any)[key], value)
	end
end

return Steps
