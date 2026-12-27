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

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Progression = require(Shared.Config.Progression)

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
	title: string,
	text: string,
	at: Vector3?, -- where the marker goes
	label: string?, -- on the marker
	button: string?, -- the button on the left that helps: "Home", "Market" or "Inventory"
}

Steps.STALLS = { "training", "decor", "fences", "water", "feed" } -- once round, ending at the feed
local STALL_LINES = {
	training = if Progression.BY_REBIRTH
		then "Dusty sells boots and lassos for faster training. Your land and barn grow when you rebirth."
		else "Dusty sells boots and lassos for faster training, more land and a bigger barn.",
	decor = "Diana sells crates with decorations and paths for your farm. She gets different crates in every 30 minutes.",
	fences = "Fenwick sells fences. Build a closed pen for animals you want outside the barn. Rarer animals need stronger fences.",
	water = "Marina sells water troughs, bigger buckets and faster wells. Bigger troughs hold more, so you fill them less often.",
	feed = "Aemion sells food troughs and animal feed. Rarer animals need better feed.",
}

local function goMarket(title: string, text: string): View
	return { title = title, text = text .. " Press the Market button to get there quickly.", button = "Market" }
end

local function toMarket(look: Look, title: string, text: string, spot: string, label: string): View
	if look.inWorld1 or not look.nearMarket then
		return goMarket(title, text)
	end
	return { title = title, text = text, at = look.at[spot], label = label }
end

-- nil when the player is on their farm already.
local function goHome(look: Look, title: string, text: string): View?
	if not look.hasFarm then
		return { title = title, text = "Every farm is taken right now. Join again later to get one of your own." }
	end
	if look.inWorld1 or not look.nearFarm then
		return { title = title, text = text .. " Press the My Farm button to go home.", button = "Home" }
	end
	return nil
end

-- Putting something from the bag into the barn.
local function intoBarn(look: Look, title: string, what: string, why: string): View
	if look.building then
		return { title = title, text = "Pick a spot on the barn floor and place it there." }
	end
	if not look.inBarn then
		return { title = title, text = string.format("%s Walk into your barn first.", why), at = look.at.barn, label = "Your barn" }
	end
	return { title = title, text = string.format("Open your Inventory, find %s and press Place.", what), button = "Inventory" }
end

local views: { [string]: (Look) -> View } = {}

-- Selling something first, for a player who can't pay for what the step needs.
local function forCoins(look: Look, what: string, price: number): View
	local view = table.clone(views.sell(look))
	view.text = string.format("%s %d coins, so you need %d more. ", what, price, price - look.counts.coins) .. view.text
	return view
end

function views.race(look: Look): View
	return toMarket(look, "Race a rooster", "Races raise your Speed, and faster farmers catch faster animals. Sign up at the race track and finish one race.", "race", "Rooster race")
end

function views.bull(look: Look): View
	return toMarket(look, "Ride the bull", "The mechanical bull raises your Strength, so animals can't pull free so easily. Sign up at a bull and take one ride.", "bull", "Mechanical bull")
end

function views.ticket(look: Look): View
	local title = "Use your first ticket"
	if not look.inWorld1 then
		-- With nothing to earn coins from, the ticket is free (TicketService.isStuck).
		local canEarn = look.counts.animals > 0 or look.counts.goods > 0
		if look.hasTicket or look.freeTicket or not canEarn or look.counts.coins >= look.ticketPrice then
			return toMarket(look, title, "Wild animals live in World 1. Step into the portal and choose World 1.", "portal", "World portal")
		end
		return forCoins(look, "A Zone 1 ticket costs", look.ticketPrice)
	end
	if look.hasTicket then
		return { title = title, text = "Walk through the glowing gate into Zone 1. That uses your ticket, and it lasts until you leave the zone.", at = look.at.gate, label = "Zone 1" }
	end
	local short = not look.freeTicket and look.counts.coins < look.ticketPrice
	if short and (look.counts.animals > 0 or look.counts.goods > 0) then
		return forCoins(look, "A Zone 1 ticket costs", look.ticketPrice)
	end
	local how = if look.freeTicket
		then "Tilly has a free ticket for you."
		elseif short then string.format("It costs %d coins. Tilly buys back tickets you haven't used, so sell her one of those first.", look.ticketPrice)
		else string.format("Tilly sells Zone 1 tickets for %d coins.", look.ticketPrice)
	return { title = title, text = "You need a ticket for Zone 1. " .. how, at = look.at.seller, label = "Tilly" }
end

function views.catch(look: Look): View
	local title = "Catch an animal"
	if look.leading then
		return { title = title, text = string.format("Got it! Lead your %s back out through the Meadow Gate to keep it.", look.leading), at = look.at.gate, label = "Meadow Gate" }
	end
	if look.counts.zone < 1 then
		return views.ticket(look)
	end
	return { title = title, text = "Walk right up to a wild animal to start the chase. Ducks and frogs are the easiest. If one gets away, just try another.", at = look.at.wild, label = "Wild animal" }
end

function views.place(look: Look): View
	if look.counts.animals < 1 then
		return views.catch(look)
	end
	local title = "Give it a home"
	if look.inBag < 1 then
		return { title = title, text = "Your animal ran off your farm! Walk up to it to catch it again. It can't run away from the barn.", at = look.at.loose, label = "Your animal" }
	end
	return goHome(look, title, "Your new animal is in your bag.")
		or intoBarn(look, title, "your animal under Animals", "Your animal is safe in the barn, and it can't run away from there.")
end

-- A trough of the player's that works, or how to get one.
local function needTrough(look: Look, title: string, kind: "water" | "food", trough: Trough?, owned: boolean): View?
	if trough and trough.works then
		return nil
	end
	if trough then
		return { title = title, text = string.format("Your %s trough only works in the barn or inside a closed fence. Click it and move it into the barn.", kind), at = trough.at, label = "Trough" }
	end
	if owned then
		return intoBarn(look, title, string.format("your %s trough under Food & Water", kind), string.format("Animals eat and drink from troughs, and you have a %s trough already.", kind))
	end
	if look.counts.coins < look.troughPrice then
		return forCoins(look, string.format("A %s trough costs", kind), look.troughPrice)
	end
	return toMarket(look, title, string.format("You need a %s trough.", kind), if kind == "water" then "water" else "feed", if kind == "water" then "Marina" else "Aemion")
end

function views.water(look: Look): View
	local title = "Water your animal"
	-- One to buy is at the market, not at home.
	local view = if look.waterTrough or look.ownsWaterTrough then goHome(look, title, "Your animal gets thirsty.") else nil
	view = view or needTrough(look, title, "water", look.waterTrough, look.ownsWaterTrough)
	if view then
		return view
	end
	if look.bucketWater < 1 then
		return { title = title, text = "Go to the well beside your barn, and hold the button there to fill your bucket.", at = look.at.well, label = "Your well" }
	end
	return { title = title, text = "Carry the bucket to your trough, and hold the button there to pour the water in.", at = (look.waterTrough :: Trough).at, label = "Water trough" }
end

function views.collect(look: Look): View
	if look.counts.placed < 1 then
		return views.place(look)
	end
	local title = "Collect what it makes"
	local view = goHome(look, title, "Your animals make things you can sell.")
	if view then
		return view
	end
	local harvest = look.harvest
	if not harvest then
		return { title = title, text = "Your animals make things you can sell. A picture floats over one when it's ready." }
	end
	if harvest.ready then
		return { title = title, text = string.format("%s has something for you! Walk up and collect it.", harvest.name), at = harvest.at, label = "Ready!" }
	end
	return {
		title = title,
		text = string.format("%s is making something you can sell. Ready in about %d seconds.", harvest.name, math.max(5, math.ceil(harvest.seconds / 5) * 5)),
		at = harvest.at,
		label = harvest.name,
	}
end

function views.sell(look: Look): View
	if look.counts.goods < 1 then
		return views.collect(look)
	end
	return toMarket(look, "Sell it to Hank", "Hank buys everything your animals make. Look at his orders first, because they pay 2 to 3 times as much.", "hank", "Hank")
end

function views.market(look: Look): View
	local title = "Meet the market"
	local stall = look.stall
	if not stall then
		return { title = title, text = "That's everyone in the market square!" }
	end
	return toMarket(look, title, STALL_LINES[stall.id], "stall", stall.name)
end

function views.buy(look: Look): View
	if look.counts.coins >= look.feedPrice then
		return toMarket(look, "Buy some feed", string.format("Buy a bag of %s from Aemion for %d coins.", look.feedName, look.feedPrice), "feed", "Aemion")
	end
	return forCoins(look, "Feed costs", look.feedPrice)
end

function views.feed(look: Look): View
	if look.counts.bags < 1 then
		return views.buy(look)
	end
	local title = "Feed your animal"
	local view = if look.feedTrough or look.ownsFeedTrough then goHome(look, title, "Time to eat!") else nil
	return view
		or needTrough(look, title, "food", look.feedTrough, look.ownsFeedTrough)
		or { title = title, text = "Go to your food trough, and hold the button there to pour the feed in.", at = (look.feedTrough :: Trough).at, label = "Food trough" }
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
