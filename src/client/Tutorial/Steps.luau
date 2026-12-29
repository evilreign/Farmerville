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
-- Every view is one small thing to do, and shows where: a marker in the world, a button on the
-- left, or, once a screen is open, the button on it (Hands.luau, by `want`).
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
	upgrades: number, -- bought, of every line together
}

export type Trough = { at: Vector3, works: boolean }

export type Upgrade = { id: string, tier: number, price: number }
export type Choice = { id: string, tier: number, price: number, name: string, line: string }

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
	bagged: string?, -- the uid of one of them
	speedMaxed: boolean, -- at the level limit, where training pays nothing
	strengthMaxed: boolean,
	waterFull: boolean, -- no trough that works has room for more
	feedFull: boolean,
	upgrades: { Upgrade }, -- the next tier of each of Steps.UPGRADES, but for those they have all of
	picked: string?, -- the id of the one they chose
	hasTicket: boolean, -- can walk into Zone 1
	freeTicket: boolean,
	bucketWater: number,
	ticketPrice: number,
	troughPrice: number,
	feedPrice: number,
	feedId: string,
	waterTroughId: string, -- the cheapest ones, to buy
	feedTroughId: string,
	waterTrough: Trough?,
	feedTrough: Trough?,
	ownsWaterTrough: string?, -- the id of one in the inventory
	ownsFeedTrough: string?,
	harvest: { name: string, at: Vector3, ready: boolean, seconds: number }?,
	stall: { id: string, name: string }?, -- the next one to visit
	at: { [string]: Vector3? }, -- race, bull, portal, seller, gate, wild, barn, well, hank, stall, loose, and the shops "water", "feed" and "training"
}

export type View = {
	text: string, -- the one thing to do now, in a few words a child knows
	detail: string?, -- a second, smaller line: why
	at: Vector3?, -- where the marker goes
	label: string?, -- on the marker
	button: string?, -- the button on the left to press: "Home", "Market" or "Inventory"
	want: any?, -- what to do on the screens that open on the way (Hands.Want)
	choices: { Choice }?, -- to pick one of, on the note itself
	again: boolean?, -- they can go back to those
}

Steps.STALLS = { "training", "decor", "fences", "water", "feed" } -- once round, ending at the feed
local STALL_LINES = {
	training = "Dusty sells boots and lassos.",
	decor = "Diana sells pretty things for your farm.",
	fences = "Fenwick sells fences.",
	water = "Marina sells water troughs.",
	feed = "Aemion sells animal food.",
}

-- What to spend the first coins on: lines of Config/Upgrades.luau, and where each is sold.
Steps.UPGRADES = {
	{ id = "race", name = "New rooster", line = "More Speed", text = "Walk to the rooster race", detail = "Buy your new rooster there.", spot = "race", label = "Rooster race" },
	{ id = "bull", name = "New bull", line = "More Strength", text = "Walk to the bull", detail = "Buy your new bull there.", spot = "bull", label = "Mechanical bull" },
	{ id = "boots", name = "New boots", line = "More Speed", text = "Walk to Dusty", detail = "Buy your new boots there.", spot = "training", label = "Dusty" },
	{ id = "lasso", name = "New lasso", line = "More Strength", text = "Walk to Dusty", detail = "Buy your new lasso there.", spot = "training", label = "Dusty" },
}

-- What the cheapest one costs. nil: they have them all.
local function cheapest(look: Look): number?
	local least: number? = nil
	for _, upgrade in look.upgrades do
		least = math.min(least or math.huge, upgrade.price)
	end
	return least
end

local function toMarket(look: Look, text: string, detail: string?, spot: string, label: string, want: any?): View
	if look.inWorld1 or not look.nearMarket then
		return { text = "Press Market", button = "Market", want = want }
	end
	return { text = text, detail = detail, at = look.at[spot], label = label, want = want }
end

-- nil when the player is on their farm already.
local function goHome(look: Look, want: any?): View?
	if not look.hasFarm then
		return { text = "All farms are taken", detail = "Join again later to get your own." }
	end
	if look.inWorld1 or not look.nearFarm then
		return { text = "Press My Farm", button = "Home", want = want }
	end
	return nil
end

-- Putting something from the bag into the barn: from here on Hands points at each button.
local function intoBarn(look: Look, what: string, want: any): View
	if not look.inBarn and not look.building then
		return { text = "Walk into your barn", detail = string.format("Your %s goes in there.", what), at = look.at.barn, label = "Your barn", want = want }
	end
	return { text = "Press Inventory", detail = string.format("Your %s is in there.", what), button = "Inventory", want = want }
end

local views: { [string]: (Look) -> View } = {}

-- Selling something first, for a player who can't pay for what the step needs.
local function forCoins(look: Look, what: string, price: number): View
	local view = table.clone(views.sell(look))
	view.detail = string.format("You need %d more coins for %s.", price - look.counts.coins, what)
	return view
end

function views.race(look: Look): View
	return toMarket(look, "Walk to the rooster race", "Get faster to catch bigger animals.", "race", "Rooster race", { kind = "train" })
end

function views.bull(look: Look): View
	return toMarket(look, "Walk to the bull", "Get stronger to catch bigger animals.", "bull", "Mechanical bull", { kind = "train" })
end

function views.ticket(look: Look): View
	local canEarn = look.counts.animals > 0 or look.counts.goods > 0
	local short = not look.hasTicket and not look.freeTicket and look.counts.coins < look.ticketPrice
	if short and canEarn then
		return forCoins(look, "a ticket", look.ticketPrice)
	end
	if not look.inWorld1 then
		-- With nothing to earn coins from, the ticket is free (TicketService.isStuck).
		return toMarket(look, "Walk to the portal", "Wild animals live on the other side.", "portal", "World portal", { kind = "travel" })
	end
	if look.hasTicket then
		return { text = "Walk through the gate", detail = "Animals live behind it.", at = look.at.gate, label = "Zone 1" }
	end
	return {
		text = if short then "Sell Tilly a ticket" else "Walk to Tilly",
		detail = if look.freeTicket then "She has a free ticket for you." elseif short then string.format("You need %d more coins.", look.ticketPrice - look.counts.coins) else "Buy a ticket to go in.",
		at = look.at.seller,
		label = "Tilly",
		want = { kind = if short then "refund" else "ticket" },
	}
end

function views.catch(look: Look): View
	if look.leading then
		return { text = "Walk back through the gate", detail = "Your animal follows you.", at = look.at.gate, label = "Meadow Gate" }
	end
	if look.counts.zone < 1 then
		return views.ticket(look)
	end
	return { text = "Walk up to an animal", detail = "Then catch it!", at = look.at.wild or look.at.gate, label = "Wild animal" }
end

function views.place(look: Look): View
	if look.counts.animals < 1 then
		return views.catch(look)
	end
	if look.inBag < 1 then
		return { text = "Walk to your animal", detail = "It ran away. Catch it before it's gone!", at = look.at.loose or look.at.barn, label = "Your animal" }
	end
	local want = { kind = "animal", id = look.bagged }
	return goHome(look, want) or intoBarn(look, "animal", want)
end

-- A trough of the player's that works, or how to get one.
local function needTrough(look: Look, kind: "water" | "food", trough: Trough?, owned: string?): View?
	if trough and trough.works then
		return nil
	end
	if trough then
		return { text = "Click this trough", detail = "It has to stand in your barn.", at = trough.at, label = "Click here", want = { kind = "move" } }
	end
	if owned then
		return intoBarn(look, kind .. " trough", { kind = "place", id = owned })
	end
	if look.counts.coins < look.troughPrice then
		return forCoins(look, "a trough", look.troughPrice)
	end
	return if kind == "water"
		then toMarket(look, "Walk to Marina", "Buy a water trough to drink from.", "water", "Marina", { kind = "buy", id = look.waterTroughId, page = "Water Troughs" })
		else toMarket(look, "Walk to Aemion", "Buy a food trough to eat from.", "feed", "Aemion", { kind = "buy", id = look.feedTroughId, page = "Food Troughs" })
end

function views.water(look: Look): View
	-- One to buy is at the market, not at home.
	local view = if look.waterTrough or look.ownsWaterTrough then goHome(look) else nil
	view = view or needTrough(look, "water", look.waterTrough, look.ownsWaterTrough)
	if view then
		return view
	end
	if look.bucketWater < 1 then
		return { text = "Walk to your well", detail = "Fill your bucket with water.", at = look.at.well, label = "Your well" }
	end
	return { text = "Walk to the water trough", detail = "Pour the water in. Animals drink it.", at = (look.waterTrough :: Trough).at, label = "Water trough" }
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
		return { text = "Wait for your animal", detail = "It is making something for you to sell.", at = look.at.barn, label = "Your barn" }
	end
	if harvest.ready then
		return { text = "Walk to your animal", detail = "Collect what it made, then sell it!", at = harvest.at, label = "Ready!" }
	end
	return {
		text = string.format("Wait %d seconds", math.max(5, math.ceil(harvest.seconds / 5) * 5)),
		detail = "Your animal is making something to sell.",
		at = harvest.at,
		label = harvest.name,
	}
end

function views.sell(look: Look): View
	if look.counts.goods < 1 then
		return views.collect(look)
	end
	return toMarket(look, "Walk to Hank", "Sell your item. Coins buy upgrades!", "hank", "Hank", { kind = "sell" })
end

-- Only what they can pay for now is shown. The first sale is enough for the race and the bull.
function views.upgrade(look: Look): View
	local least = cheapest(look)
	if not least then
		return { text = "You have every upgrade!" }
	elseif look.counts.coins < least then
		return forCoins(look, "an upgrade", least)
	end
	local choices: { Choice } = {}
	for _, line in Steps.UPGRADES do
		for _, upgrade in look.upgrades do
			if upgrade.id ~= line.id or upgrade.price > look.counts.coins then
				continue
			end
			if look.picked == line.id then
				local view = toMarket(look, line.text, line.detail, line.spot, line.label, { kind = "upgrade", id = line.id })
				view.again = true
				return view
			end
			table.insert(choices, { id = line.id, tier = upgrade.tier, price = upgrade.price, name = line.name, line = line.line })
		end
	end
	return { text = "Pick an upgrade to buy!", detail = "You have coins now. Which one do you want?", choices = choices }
end

function views.market(look: Look): View
	local stall = look.stall
	if not stall then
		return { text = "You've met everyone!" }
	end
	return toMarket(look, "Walk to " .. stall.name, STALL_LINES[stall.id], "stall", stall.name)
end

function views.buy(look: Look): View
	if look.counts.coins >= look.feedPrice then
		return toMarket(look, "Walk to Aemion", "Buy food for your animals.", "feed", "Aemion", { kind = "buy", id = look.feedId, page = "Animal Feed" })
	end
	return forCoins(look, "food", look.feedPrice)
end

function views.feed(look: Look): View
	if look.counts.bags < 1 then
		return views.buy(look)
	end
	local view = if look.feedTrough or look.ownsFeedTrough then goHome(look) else nil
	return view
		or needTrough(look, "food", look.feedTrough, look.ownsFeedTrough)
		or { text = "Walk to the food trough", detail = "Pour the food in. Animals eat it.", at = (look.feedTrough :: Trough).at, label = "Food trough" }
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
	upgrade = { "upgrades" },
	buy = { "bags", "feed" },
	feed = { "feed", "fed" },
}

local function always(): boolean
	return true
end

-- When an admin goes through it again: whether what a step asks for can be done once more
-- now. If not, having it already is enough.
local ANEW: { [string]: (Look) -> boolean } = {
	race = function(look)
		return not look.speedMaxed
	end,
	bull = function(look)
		return not look.strengthMaxed
	end,
	ticket = function(look)
		return look.counts.zone < 1
	end,
	catch = always,
	place = function(look)
		return look.inBag > 0
	end,
	water = function(look)
		return not look.waterFull
	end,
	collect = always,
	sell = always,
	upgrade = function(look)
		local least = cheapest(look)
		return least ~= nil and look.counts.coins >= least
	end,
	buy = always,
	feed = function(look)
		return look.counts.bags > 0 and not look.feedFull
	end,
}

function Steps.isDone(step: string, look: Look, start: Counts, replay: boolean): boolean
	local now, before = look.counts :: any, start :: any
	if step == "market" then
		return now.stalls >= #Steps.STALLS
	end
	local anew = replay and ANEW[step](look)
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
