-- TradeService: two players in the same server swap animals, goods, items and coins (docs/TRADING.md).
--
--   TradeService.start()
--   TradeService.load(player)      after PlayerData.load: settles a trade that a server left half done
--   TradeService.release(player)   before anything else of theirs is released
--
-- Requests:
--   AskTrade { userId }                 asks somebody. If they asked first, the trade opens
--   AnswerTrade { userId, yes }         answers the one who asked
--   OfferTrade { kind, id, count }      "animal" (0 or 1), "good", "item" or "coins": how many of it to offer
--   AcceptTrade { version, on }         yes to exactly these two offers; on = false takes it back
--   LeaveTrade {}                       stops it. Nothing changes hands
-- Trade remote, server -> client:
--   { kind = "ask", userId, name, displayName, seconds } / { kind = "askOver", userId }
--   { kind = "view", view = Trading.View }
--   { kind = "over", done, message, got? }
--
-- An offer is only a list of what somebody would give. Everything stays with its owner, and can
-- be used, until both have accepted. Every second, and again in the moment of the swap, the lists
-- are checked against what the players really have. Any change takes back both yeses, and nobody can
-- say yes again for Trading.LOOK_SECONDS.
--
-- The swap must never give one thing to both, or to neither, not even when a save fails or the server
-- crashes between the two saves. So it goes in steps:
--   1. In one go, both hand their things over to a receipt in their own data (data.trades).
--   2. Both are saved, each with its receipt.
--   3. "done" is written under the trade's id in a data store of its own. That one write decides it for both.
--   4. Each gets what the other one gave, and the receipt goes.
-- A receipt found when loading means a server stopped in between. The next server writes
-- "cancelled" under that id, unless there is an answer already, and goes by what is there then:
-- "done" gives what they got, "cancelled" gives their own things back. Whoever writes first decides,
-- so both players always get the same answer. The answers are kept for good, they are tiny.

local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Catalog = require(Shared.Config.Catalog)
local Goods = require(Shared.Config.Goods)
local Trading = require(Shared.Config.Trading)
local NewItems = require(Shared.NewItems)
local TrainingConfig = require(Shared.Training.Config)

local AnimalService = require(script.Parent.AnimalService)
local FarmAnimalService = require(script.Parent.FarmAnimalService)
local FeedService = require(script.Parent.FeedService)
local GoodsService = require(script.Parent.GoodsService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local TravelService = require(script.Parent.TravelService)

local TradeService = {}

TradeService.STORE_NAME = "FarmervilleTrades_v1"
local DONE, CANCELLED = "done", "cancelled"
local DECIDE_WAITS = { 1, 2, 4 } -- seconds between the tries while the players watch
local LATER_WAITS = { 10, 20, 40, 60 } -- and after that, the last one again and again

type Trade = {
	players: { any },
	offers: { [any]: Trading.Offer },
	accepted: { [any]: boolean },
	version: number,
	acceptFrom: number, -- Workspace:GetServerTimeNow()
	saving: boolean,
}

local trades: { [any]: Trade } = {}
local asks: { [any]: { [any]: number } } = {} -- who was asked -> who asked -> until when (os.clock)
local refused: { [any]: { [any]: number } } = {} -- who said no -> to whom -> until when

-------------------------------------------------------------------------------
-- Who can trade
-------------------------------------------------------------------------------
local function otherOf(trade: Trade, player: any): any
	return if trade.players[1] == player then trade.players[2] else trade.players[1]
end

local function isBusy(player: any): boolean
	return TravelService.blocked(player) ~= nil or player:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true
end

local function findPlayer(userId: any): any
	for _, player in Players:GetPlayers() do
		if player.UserId == userId then
			return player
		end
	end
	return nil
end

-- Why these two can't start a trade now, for `player`.
local function cantTrade(player: any, other: any): string?
	if not other or other == player then
		return "That player isn't here any more."
	elseif not PlayerData.get(other) or PlayerData.isLeaving(other) then
		return other.DisplayName .. "'s farm is still loading. Try again in a moment."
	elseif PlayerData.isUnsaved(player) then
		return "Your farm couldn't be loaded, so you can't trade now. Please leave and join again."
	elseif PlayerData.isUnsaved(other) then
		return other.DisplayName .. " can't trade right now."
	elseif trades[player] then
		return "You're already trading."
	elseif trades[other] then
		return other.DisplayName .. " is trading with someone else."
	elseif isBusy(player) then
		return "Finish what you're doing first."
	elseif isBusy(other) then
		return other.DisplayName .. " is busy right now. Try again in a moment."
	end
	return nil
end

-------------------------------------------------------------------------------
-- Offers
-------------------------------------------------------------------------------
-- How many coins, or of a good or an item, they could give away.
local function owned(player: any, kind: string, id: string): number
	local data = PlayerData.get(player)
	if kind == "coins" then
		return math.max(0, math.floor(data.coins))
	elseif kind == "good" then
		return GoodsService.count(player, id)
	end
	return math.max(0, Trading.sealed(data.inventory[id] or 0, data.feedOpen[id] ~= nil))
end

-- Takes out of the offer what they no longer have or can't give now. Says what the first
-- of those was, or nil when all of it still stands.
local function trim(player: any, offer: Trading.Offer): string?
	local gone: string? = nil
	for uid in table.clone(offer.animals) do
		local rec = AnimalService.find(player, uid)
		if not rec or FarmAnimalService.keptBy(player, rec) then
			offer.animals[uid] = nil
			gone = gone or (if rec then rec.name else "an animal")
		end
	end
	for kind, list in { good = offer.goods, item = offer.items } do
		for id, count in table.clone(list) do
			local have = owned(player, kind, id)
			if have < count then
				list[id] = if have > 0 then have else nil
				gone = gone or (if kind == "good" then Goods.label(id) else (Catalog.get(id) :: any).name)
			end
		end
	end
	if offer.coins > owned(player, "coins", Trading.COINS) then
		offer.coins = owned(player, "coins", Trading.COINS)
		gone = gone or "Some of the coins"
	end
	return gone
end

local function show(player: any, offer: Trading.Offer): Trading.Shown
	local animals = {}
	for uid in offer.animals do
		local rec = AnimalService.find(player, uid)
		if rec then
			table.insert(animals, { uid = rec.uid, variant = rec.variant, size = rec.size, finish = rec.finish, name = rec.name })
		end
	end
	table.sort(animals, function(a, b)
		return a.uid < b.uid
	end)
	return { animals = animals, goods = table.clone(offer.goods), items = table.clone(offer.items), coins = offer.coins }
end

local function push(trade: Trade)
	for _, player in trade.players do
		local other = otherOf(trade, player)
		local view: Trading.View = {
			version = trade.version,
			partner = { userId = other.UserId, name = other.Name, displayName = other.DisplayName },
			mine = show(player, trade.offers[player]),
			theirs = show(other, trade.offers[other]),
			accepted = trade.accepted[player] == true,
			theyAccepted = trade.accepted[other] == true,
			acceptFrom = trade.acceptFrom,
			saving = trade.saving,
		}
		Net.fireTrade(player, { kind = "view", view = view })
	end
end

-- After any change to either offer.
local function changed(trade: Trade)
	trade.version += 1
	trade.accepted = {}
	trade.acceptFrom = Workspace:GetServerTimeNow() + Trading.LOOK_SECONDS
	push(trade)
end

-- Both offers against what the players have. False, and both see it, when something had to go.
local function stands(trade: Trade): boolean
	local ok = true
	for _, player in trade.players do
		local gone = trim(player, trade.offers[player])
		if gone then
			ok = false
			Net.notify(player, gone .. " can't be traded any more. Your offer changed.", "info")
			Net.notify(otherOf(trade, player), string.format("%s's offer changed. Take another look.", player.DisplayName), "info")
		end
	end
	if not ok then
		changed(trade)
	end
	return ok
end

-------------------------------------------------------------------------------
-- Opening and ending
-------------------------------------------------------------------------------
local function forgetAsks(player: any)
	for asker in asks[player] or {} do
		Net.fireTrade(player, { kind = "askOver", userId = asker.UserId })
	end
	asks[player] = nil
	for target, from in asks do
		if from[player] then
			from[player] = nil
			Net.fireTrade(target, { kind = "askOver", userId = player.UserId })
		end
	end
end

local function open(a: any, b: any)
	forgetAsks(a)
	forgetAsks(b)
	local trade: Trade = {
		players = { a, b },
		offers = { [a] = Trading.newOffer(), [b] = Trading.newOffer() },
		accepted = {},
		version = 0,
		acceptFrom = 0,
		saving = false,
	}
	trades[a], trades[b] = trade, trade
	a:SetAttribute(Trading.ATTRIBUTE, true)
	b:SetAttribute(Trading.ATTRIBUTE, true)
	changed(trade)
end

local function forget(trade: Trade)
	for _, player in trade.players do
		if trades[player] == trade then
			trades[player] = nil
			player:SetAttribute(Trading.ATTRIBUTE, nil)
		end
	end
end

-- Stops a trade that hasn't been accepted by both. messages: by player, nil to say nothing.
local function stop(trade: Trade, messages: { [any]: string })
	if trade.saving then
		return
	end
	forget(trade)
	for _, player in trade.players do
		Net.fireTrade(player, { kind = "over", done = false, message = messages[player] })
	end
end

-------------------------------------------------------------------------------
-- The swap
-------------------------------------------------------------------------------
-- Writes how a trade ended, unless that is written already. What it says then, or nil
-- when the data store doesn't answer.
local answers: any = nil
local function decide(id: string, answer: string): string?
	local ok, result = pcall(function()
		answers = answers or DataStoreService:GetDataStore(TradeService.STORE_NAME)
		local now = answer
		answers:UpdateAsync("t_" .. id, function(old)
			now = old or answer
			return if old then nil else answer
		end)
		return now
	end)
	if not ok then
		warn("[TradeService] trade " .. id .. ": " .. tostring(result))
		return nil
	end
	return result
end

-- Takes the offer out of their hands and into `bundle`, which holds just what was really taken
-- at any moment. False when that isn't all of it. The caller has checked that it is all there.
local function handOver(player: any, offer: Trading.Offer, bundle: PlayerData.Bundle): boolean
	local data = PlayerData.get(player)
	local all = true
	for uid in offer.animals do
		local rec = AnimalService.find(player, uid)
		local ok, err = pcall(FarmAnimalService.toBag, player, rec)
		if not ok then
			warn("[TradeService] " .. tostring(err))
		end
		table.insert(bundle.animals, AnimalService.remove(player, uid))
	end
	for key, count in offer.goods do
		local before = GoodsService.count(player, key)
		pcall(GoodsService.take, player, key, count)
		local taken = before - GoodsService.count(player, key)
		bundle.goods[key] = if taken > 0 then taken else nil
		all = all and taken == count
	end
	for id, count in offer.items do
		local left = data.inventory[id] - count
		data.inventory[id] = if left > 0 then left else nil
		bundle.items[id] = count
	end
	bundle.coins = math.min(offer.coins, owned(player, "coins", Trading.COINS))
	data.coins -= bundle.coins
	return all and bundle.coins == offer.coins
end

local function copy(bundle: PlayerData.Bundle): PlayerData.Bundle
	local animals = {}
	for i, rec in bundle.animals do
		animals[i] = table.clone(rec)
	end
	return { animals = animals, goods = table.clone(bundle.goods), items = table.clone(bundle.items), coins = bundle.coins }
end

-- What they hold and see, after things came or went. Never stops a swap halfway.
local function refresh(player: any)
	local ok, err = pcall(function()
		FeedService.bagsChanged(player)
		Net.pushState(player)
	end)
	if not ok then
		warn("[TradeService] " .. tostring(err))
	end
end

-- The last step, for one player. Without a receipt there is nothing to do: it was settled.
local function settle(player: any, id: string, answer: string): PlayerData.Bundle?
	local data = PlayerData.get(player)
	local receipt = data and data.trades[id]
	if not receipt then
		return nil
	end
	data.trades[id] = nil
	local bundle: PlayerData.Bundle = if answer == DONE then receipt.got else receipt.gave
	for _, rec in bundle.animals do
		AnimalService.give(player, rec)
	end
	for key, count in bundle.goods do
		GoodsService.add(player, key, count)
	end
	for itemId, count in bundle.items do
		data.inventory[itemId] = (data.inventory[itemId] or 0) + count
	end
	if answer == DONE then -- their own things back are not new
		for _, rec in bundle.animals do
			NewItems.mark(data, "animal/" .. rec.uid)
		end
		for key in bundle.goods do
			NewItems.mark(data, "good/" .. key)
		end
		for itemId in bundle.items do
			NewItems.mark(data, "item/" .. itemId)
		end
	end
	data.coins += bundle.coins -- not LevelService.earnCoins: they were earned already
	PlayerData.markDirty(player)
	refresh(player)
	return bundle
end

local function saveBoth(players: { any }): boolean
	local left, ok = #players, true
	for _, player in players do
		task.spawn(function()
			local went, saved = pcall(PlayerData.save, player)
			ok = ok and went and saved
			left -= 1
		end)
	end
	while left > 0 do
		task.wait(0.1)
	end
	return ok
end

local function swap(trade: Trade)
	-- 1. Nothing in this step waits, so nothing can come in between.
	local a, b = trade.players[1], trade.players[2]
	trade.saving = true
	push(trade)
	local id = string.gsub(HttpService:GenerateGUID(false), "-", "")
	local gave = {}
	local complete = true
	for _, player in trade.players do
		gave[player] = { animals = {}, goods = {}, items = {}, coins = 0 }
		complete = handOver(player, trade.offers[player], gave[player]) and complete
	end
	for _, player in trade.players do
		local other = otherOf(trade, player)
		PlayerData.get(player).trades[id] = { gave = gave[player], got = copy(gave[other]), with = other.Name }
		PlayerData.markDirty(player)
	end
	refresh(a)
	refresh(b)

	-- 2 and 3.
	local answer: string? = if complete then DONE else CANCELLED
	if complete and PlayerData.keepsSaves() then
		if saveBoth(trade.players) then
			answer = decide(id, DONE)
			for _, seconds in DECIDE_WAITS do
				if answer then
					break
				end
				task.wait(seconds)
				answer = decide(id, DONE)
			end
		else
			-- One of them may be saved with the receipt. Nobody has written "done", so
			-- wherever that is loaded they get their own things back too.
			answer = CANCELLED
		end
	end

	-- 4.
	forget(trade)
	local function finish(how: string)
		for _, player in trade.players do
			local got = settle(player, id, how)
			local message = if how == DONE
				then string.format("You traded with %s!", otherOf(trade, player).DisplayName)
				else "The trade couldn't be saved, so you both have your own things back. Your animals are in your inventory."
			Net.fireTrade(player, { kind = "over", done = how == DONE, message = message, got = if how == DONE then got else nil })
		end
	end
	if answer then
		finish(answer)
		return
	end
	-- It may have been written or not. The things stay on the receipts until that is known.
	for _, player in trade.players do
		Net.fireTrade(player, { kind = "over", done = false, message = "Your trade is still being saved. Your things will be in your inventory in a moment." })
	end
	local try = 1
	while not answer and (PlayerData.get(a) or PlayerData.get(b)) do
		task.wait(LATER_WAITS[math.min(try, #LATER_WAITS)])
		try += 1
		answer = decide(id, DONE)
	end
	if answer then
		finish(answer)
	end
end

-- For a receipt that came with the save.
local function settleOld(player: any, id: string)
	local data = PlayerData.get(player)
	local try = 1
	while PlayerData.get(player) == data and data.trades[id] do
		local answer = decide(id, CANCELLED)
		if answer then
			if PlayerData.get(player) == data then
				local with = data.trades[id].with
				settle(player, id, answer)
				Net.notify(player, if answer == DONE then "Your trade with " .. with .. " went through. Look in your inventory!" else "Your trade with " .. with .. " didn't go through. Your things are back in your inventory.", "info")
			end
			return
		end
		task.wait(LATER_WAITS[math.min(try, #LATER_WAITS)])
		try += 1
	end
end

-------------------------------------------------------------------------------
-- Requests
-------------------------------------------------------------------------------
local OK = { ok = true, noStateChange = true }
local function fine(): any
	return table.clone(OK)
end

local function isAsked(target: any, asker: any): boolean
	local till = asks[target] and asks[target][asker]
	return till ~= nil and os.clock() < till
end

local function ask(player: any, payload: any): any
	local other = findPlayer(payload.userId)
	local why = cantTrade(player, other)
	if why then
		return Net.fail(why)
	end
	if isAsked(player, other) then
		open(other, player)
		return fine()
	end
	if refused[other] and os.clock() < (refused[other][player] or 0) then
		return Net.fail(other.DisplayName .. " said no just now. Try again later.")
	end
	if isAsked(other, player) then
		return Net.fail("You already asked " .. other.DisplayName .. ".")
	end
	asks[other] = asks[other] or {}
	asks[other][player] = os.clock() + Trading.ASK_SECONDS
	Net.fireTrade(other, { kind = "ask", userId = player.UserId, name = player.Name, displayName = player.DisplayName, seconds = Trading.ASK_SECONDS })
	return fine()
end

local function answerAsk(player: any, payload: any): any
	local other = findPlayer(payload.userId)
	if not other or not isAsked(player, other) then
		return Net.fail("They're not asking any more.")
	end
	if payload.yes ~= true then
		asks[player][other] = nil
		refused[player] = refused[player] or {}
		refused[player][other] = os.clock() + Trading.ASK_AGAIN
		Net.notify(other, player.DisplayName .. " doesn't want to trade right now.", "info")
		return fine()
	end
	local why = cantTrade(player, other)
	if why then
		return Net.fail(why)
	end
	open(other, player)
	return fine()
end

-- The trade they are in, while the offers can still change.
local function openTrade(player: any): (Trade?, any)
	local trade = trades[player]
	if not trade then
		return nil, Net.fail("That trade is over.")
	elseif trade.saving then
		return nil, Net.fail("You both said yes already!")
	end
	return trade, nil
end

local function offerThing(player: any, payload: any): any
	local trade, refusal = openTrade(player)
	if not trade then
		return refusal
	end
	local kind, id = payload.kind, Net.check.string(payload.id)
	local offer: any = trade.offers[player]
	if kind == "coins" then
		local coins = Net.check.int(payload.count, 0, Trading.MAX_COINS)
		if not coins then
			return Net.fail("That can't be traded.")
		elseif owned(player, kind, Trading.COINS) < coins then
			return Net.fail("You don't have that many coins.")
		elseif offer.coins == 0 and coins > 0 and Trading.count(offer) >= Trading.MAX_KINDS then
			return Net.fail(string.format("You can offer %d different things in one trade.", Trading.MAX_KINDS))
		elseif offer.coins ~= coins then
			offer.coins = coins
			changed(trade)
		end
		return fine()
	end
	local count = Net.check.int(payload.count, 0, 1e9)
	local listName = if type(kind) == "string" then Trading.KINDS[kind] else nil
	if not listName or not id or not count then
		return Net.fail("That can't be traded.")
	end
	local list = offer[listName]
	if count > 0 then
		if kind == "animal" then
			local rec = AnimalService.find(player, id)
			local why = if rec then FarmAnimalService.keptBy(player, rec) else "That animal isn't yours."
			if why then
				return Net.fail(why)
			end
		elseif (kind == "good" and not Goods.parse(id)) or (kind == "item" and not Catalog.get(id)) then
			return Net.fail("That can't be traded.")
		elseif owned(player, kind, id) < count then
			return Net.fail("You don't have that many.")
		end
		if not list[id] and Trading.count(offer) >= Trading.MAX_KINDS then
			return Net.fail(string.format("You can offer %d different things in one trade.", Trading.MAX_KINDS))
		end
	end
	local new: any = if count == 0 then nil elseif kind == "animal" then true else count
	if list[id] ~= new then
		list[id] = new
		changed(trade)
	end
	return fine()
end

local function accept(player: any, payload: any): any
	local trade, refusal = openTrade(player)
	if not trade then
		return refusal
	end
	if payload.on == false then
		trade.accepted[player] = nil
		push(trade)
		return fine()
	end
	-- Yes to the offers they were looking at, and to no others.
	if payload.version ~= trade.version then
		return Net.fail("The offer just changed. Take another look.")
	end
	if Workspace:GetServerTimeNow() < trade.acceptFrom - 0.25 then
		return Net.fail("Take a moment to look at the offer first.")
	end
	local other = otherOf(trade, player)
	if Trading.count(trade.offers[player]) + Trading.count(trade.offers[other]) == 0 then
		return Net.fail("Add something to trade first.")
	end
	if not stands(trade) then
		return fine()
	end
	trade.accepted[player] = true
	if not trade.accepted[other] then
		push(trade)
		return fine()
	end
	if PlayerData.isLeaving(player) or PlayerData.isLeaving(other) or PlayerData.isUnsaved(player) or PlayerData.isUnsaved(other) then
		stop(trade, { [player] = "The trade couldn't be finished. Nothing changed hands.", [other] = "The trade couldn't be finished. Nothing changed hands." })
		return fine()
	end
	task.spawn(swap, trade)
	return fine()
end

local function leave(player: any): any
	local trade = trades[player]
	if trade then
		if trade.saving then
			return Net.fail("You both said yes already!")
		end
		stop(trade, { [otherOf(trade, player)] = player.DisplayName .. " left the trade. Nothing changed hands." })
	end
	return fine()
end

-------------------------------------------------------------------------------
-- Players and time
-------------------------------------------------------------------------------
function TradeService.load(player: any)
	local data = PlayerData.get(player)
	for id in if data then table.clone(data.trades) else {} do
		task.spawn(settleOld, player, id)
	end
end

function TradeService.release(player: any)
	local trade = trades[player]
	if trade then
		-- One that is being saved goes on: its receipts take care of whoever isn't here.
		stop(trade, { [otherOf(trade, player)] = player.DisplayName .. " left the game. Nothing changed hands." })
	end
	forgetAsks(player)
	refused[player] = nil
	for _, by in refused do
		by[player] = nil
	end
end

-- Once a second.
function TradeService.step()
	local seen: { [Trade]: boolean } = {}
	for _, trade in table.clone(trades) do
		if seen[trade] or trade.saving then
			continue
		end
		seen[trade] = true
		local busy = if isBusy(trade.players[1]) then trade.players[1] elseif isBusy(trade.players[2]) then trade.players[2] else nil
		if busy then
			stop(trade, { [otherOf(trade, busy)] = busy.DisplayName .. " went off to do something else. Nothing changed hands." })
		else
			stands(trade)
		end
	end
	for target, from in asks do
		for asker, till in table.clone(from) do
			if os.clock() >= till then
				from[asker] = nil
				Net.fireTrade(target, { kind = "askOver", userId = asker.UserId })
				Net.notify(asker, target.DisplayName .. " didn't answer.", "info")
			end
		end
	end
end

function TradeService.start()
	Net.register("AskTrade", ask)
	Net.register("AnswerTrade", answerAsk)
	Net.register("OfferTrade", offerThing)
	Net.register("AcceptTrade", accept)
	Net.register("LeaveTrade", leave)
	task.spawn(function()
		while true do
			task.wait(1)
			local ok, err = pcall(TradeService.step)
			if not ok then
				warn("[TradeService] " .. tostring(err))
			end
		end
	end)
end

return TradeService
