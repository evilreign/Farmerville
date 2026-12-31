-- OrderService: Hank's Trading Post. The order board, showing off an item, and
-- selling the animals' items for coins (docs/ORDERS.md).
--
-- Every player has their own board of Orders.COUNT orders. All boards change at
-- the same moment, every Orders.REFRESH_SECONDS of the real clock, and a board
-- is saved with the number of the 5 minutes it belongs to, so rejoining can't
-- bring a new one early or open a filled order again.
--
-- Requests, all near the trader:
--   FillOrder { window, index, items } -> { paid }   hand over the items of an order.
--                                 items = one goods key for each single item, any size
--   FillOrders { window, confirmed = true } -> { paid, count }   everything they can fill,
--                                 for the highest total pay
--   RefreshOrders {}              -> {}         admins only: a new board right away
--   ShowGood { key, slot? }       -> {}         the next board asks for it a few times. slot 2 is
--                                 for who has been in World 2 (slotsOf)
--   HideGood { slot }             -> {}         takes what is advertised there out again
--   SellHeldGood { key }          -> { paid }   one of what is in the player's hand
--   SellAllGoods { confirmed = true } -> { paid, count }
--   SellAnimals { uids, confirmed = true } -> { paid, count }   gone for good (Orders.animalPrice);
--                                 all of them or, when one can't be sold now, none
--
--   OrderService.load(player)     the player's data is ready

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local Feed = require(Shared.Config.Feed)
local Goods = require(Shared.Config.Goods)
local Orders = require(Shared.Config.Orders)
local Trading = require(Shared.Config.Trading)
local Worlds = require(Shared.Config.Worlds)
local OpenZones = require(Shared.OpenZones)

local AdminList = require(script.Parent.AdminList)
local AnimalService = require(script.Parent.AnimalService)
local FarmAnimalService = require(script.Parent.FarmAnimalService)
local GoodsService = require(script.Parent.GoodsService)
local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local OrderService = {}

OrderService.TAG = "FV_Trader" -- the trader's HumanoidRootPart (World/TradingPost.luau)

local rng = Random.new()

local zoneOfSpecies: { [string]: number } = {}
for zoneId, list in Animals.ZONES do
	for _, species in list do
		zoneOfSpecies[species] = zoneId
	end
end

-- math.huge for an animal that is in no zone yet: nobody has its item, so no order asks for it.
local function zoneOf(good: Goods.Good): number
	local zoneId = math.huge
	for _, species in good.species do
		zoneId = math.min(zoneId, zoneOfSpecies[species] or math.huge)
	end
	return zoneId
end

-- The rarity of the animal a good comes from, as for its feed and fence.
local function rarityOf(good: Goods.Good): number
	local tier = 1
	for _, species in good.species do
		tier = Feed.tierOfSpecies(species)
	end
	return tier
end

-- What this player's orders can be made from (Orders.MIX).
local function poolsFor(data: any): Orders.Pools
	-- Unlocked: every zone up to the furthest one they had a ticket for, Zone 1 always, and the
	-- zone of each animal they own, however they got it. Items from other zones don't count.
	local ticketZone = math.max(1, data.unlockedZone)
	local unlocked: { [number]: boolean } = {}
	for zoneId = 1, ticketZone do
		unlocked[zoneId] = true
	end
	for _, animal in data.animals do
		local zoneId = zoneOfSpecies[AnimalInfo.speciesOf(animal.variant)]
		if zoneId then
			unlocked[zoneId] = true
		end
	end
	local bag: { [string]: number } = {}
	local fromAnimals: { [string]: boolean } = {}
	local rarities: { [number]: boolean } = {}
	for key, count in data.goods do
		local good = Goods.parse(key)
		if good and count > 0 and unlocked[zoneOf(good)] then
			bag[good.id] = (bag[good.id] or 0) + count
			rarities[rarityOf(good)] = true
		end
	end
	for _, animal in data.animals do
		local good = Goods.forSpecies(AnimalInfo.speciesOf(animal.variant))
		if good then
			fromAnimals[good.id] = true
			rarities[rarityOf(good)] = true
		end
	end
	local nextWorld, nextOwn = OpenZones.worldOf(ticketZone + 1)
	local nextZone = Worlds.zone(nextWorld, nextOwn)
	local onward = nextZone ~= nil and nextZone.open and (Worlds.get(nextWorld) :: Worlds.World).open
	local pools: Orders.Pools = { bag = bag, animals = {}, rarity = {}, reach = {}, ahead = {}, shown = Orders.shownIn(data.orders), zonesBack = {}, special = {}, last = {} }
	for key, count in data.goods do
		local good, class, finish = Goods.parse(key)
		if good and count > 0 and (class or finish) then
			pools.special[good.id] = true
		end
	end
	for _, order in data.orders.list do
		for _, item in order.items do
			pools.last[item.key] = true
		end
	end
	for _, good in Goods.LIST do
		local id = good.id
		if fromAnimals[id] then
			table.insert(pools.animals, id)
		end
		local zoneId = zoneOf(good)
		pools.zonesBack[id] = math.max(0, ticketZone - zoneId) -- an animal from further on is new too
		if not unlocked[zoneId] then
			if onward and zoneId == ticketZone + 1 then
				table.insert(pools.ahead, id)
				pools.zonesBack[id] = -1
			end
		else
			table.insert(pools.reach, id)
			-- Those of their newest zone count whatever their rarity.
			if (rarities[rarityOf(good)] or zoneId >= ticketZone) and not fromAnimals[id] and not bag[id] then
				table.insert(pools.rarity, id)
			end
		end
	end
	return pools
end

-- A clean copy of the keys the player hands in and how many there are of each, or
-- nil if they don't fit the order.
local function handedIn(order: Orders.Order, raw: any): ({ string }?, { [string]: number })
	local keys, counts = {}, {}
	for i, id in Orders.units(order) do
		local key = if type(raw) == "table" then raw[i] else nil
		local good = Goods.parse(key)
		if not good or good.id ~= id then
			return nil, counts
		end
		keys[i] = key
		counts[key] = (counts[key] or 0) + 1
	end
	return keys, counts
end

local function newBoard(player: any, data: any)
	data.orders = { window = Orders.windowAt(os.time()), list = Orders.generate(rng, poolsFor(data)), shown = nil }
	PlayerData.markDirty(player)
end

-- Gives the player a new board if theirs is from an earlier 5 minutes.
local function refresh(player: any, data: any): boolean
	if data.orders.window == Orders.windowAt(os.time()) then
		return false
	end
	newBoard(player, data)
	return true
end

local function nearTrader(player: any): boolean
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not root then
		return false
	end
	for _, trader in CollectionService:GetTagged(OrderService.TAG) do
		if trader:IsDescendantOf(workspace) and (trader.Position - root.Position).Magnitude <= Orders.REACH then
			return true
		end
	end
	return false
end

-- The player's data once they are at the trader, or nil and why not.
local function atTrader(player: any): (any, any)
	if not nearTrader(player) then
		return nil, Net.fail("Go to " .. Orders.TRADER.name .. " at the trading post first.")
	end
	return PlayerData.get(player), nil
end

local function fillOrder(player: any, payload: any): any
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	local index = Net.check.int(payload.index, 1, Orders.COUNT)
	if not index then
		return Net.fail("That order doesn't exist.")
	end
	if refresh(player, data) or payload.window ~= data.orders.window then
		Net.pushState(player)
		return Net.fail("New orders just came in. Take another look.")
	end
	local order: Orders.Order = data.orders.list[index]
	if order.done then
		return Net.fail("You already filled that order.")
	end
	local keys, counts = handedIn(order, payload.items)
	if not keys then
		return Net.fail("Those items don't fit that order.")
	end
	for key, count in counts do
		if GoodsService.count(player, key) < count then
			return Net.fail("You don't have everything for that order yet.")
		end
	end
	for key, count in counts do
		GoodsService.take(player, key, count)
	end
	order.done = true
	return { ok = true, paid = LevelService.earnCoins(player, Orders.payout(order, keys)) }
end

-- Fills everything at once, for the highest total pay (Orders.fillAll).
local function fillOrders(player: any, payload: any): any
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	if payload.confirmed ~= true then
		return Net.fail("Confirm filling your orders first.")
	end
	if refresh(player, data) or payload.window ~= data.orders.window then
		Net.pushState(player)
		return Net.fail("New orders just came in. Take another look.")
	end
	local fills = Orders.fillAll(data.orders.list, data.goods)
	if #fills == 0 then
		return Net.fail("You don't have everything for any of these orders yet.")
	end
	local paid = 0
	for _, fill in fills do
		local order: Orders.Order = data.orders.list[fill.index]
		for _, key in fill.keys do
			GoodsService.take(player, key, 1)
		end
		order.done = true
		paid += LevelService.earnCoins(player, Orders.payout(order, fill.keys))
	end
	return { ok = true, paid = paid, count = #fills }
end

-- For everyone in Admins.luau, with their perks on or off. Only their own board changes.
local function refreshOrders(player: any): any
	if not AdminList.isListed(player) then
		return Net.fail("Admins only.")
	end
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	newBoard(player, data)
	return { ok = true }
end

-- How many items a player can advertise at once: 2 from the moment they have been in World 2, also
-- when they have linked its portal or had a ticket there from before that was kept.
local function slotsOf(player: any, data: any): number
	local been = data.unlocks.visited2 or data.unlocks.world2 or OpenZones.worldOf(data.unlockedZone) >= 2
	return if been or AdminList.isAdmin(player) then 2 else 1
end

local function showGood(player: any, payload: any): any
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	local key = Net.check.string(payload.key, 64)
	if not key or not Goods.parse(key) then
		return Net.fail("That item doesn't exist.")
	end
	local slot = if payload.slot == nil then 1 else Net.check.int(payload.slot, 1, 2)
	if not slot then
		return Net.fail("You can't advertise there.")
	elseif slot > slotsOf(player, data) then
		return Net.fail("Reach World 2 to advertise two items at once.")
	end
	refresh(player, data)
	if (data.goods[key] or 0) < 1 then
		return Net.fail("You need one of those to show it off.")
	end
	local field, other = "shown", "shown2"
	if slot == 2 then
		field, other = other, field
	end
	-- The very same item, that is: a Big and a Diamond one of the same good can go together.
	if data.orders[other] == key then
		return Net.fail("Hank is already advertising that one.")
	end
	data.orders[field] = key
	return { ok = true }
end

local function hideGood(player: any, payload: any): any
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	local slot = Net.check.int(payload.slot, 1, 2)
	if not slot then
		return Net.fail("Nothing is advertised there.")
	end
	refresh(player, data)
	data.orders[if slot == 2 then "shown2" else "shown"] = nil
	return { ok = true }
end

local function sellHeld(player: any, payload: any): any
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	local held = player:GetAttribute("HeldGood")
	if type(held) ~= "string" then
		return Net.fail("You're not holding anything to sell.")
	end
	-- The key the player was shown, so a quick swap can't sell the wrong item.
	if payload.key ~= held then
		return Net.fail("You're holding something else now. Take another look.")
	end
	local price = Orders.price(held)
	if price <= 0 or not GoodsService.take(player, held, 1) then
		return Net.fail("You're not holding anything to sell.")
	end
	return { ok = true, paid = LevelService.earnCoins(player, price) }
end

local function sellAll(player: any, payload: any): any
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	if payload.confirmed ~= true then
		return Net.fail("Confirm selling everything first.")
	end
	local coins, count = 0, 0
	for key, n in table.clone(data.goods) do
		local price = Orders.price(key)
		if price > 0 and n > 0 and GoodsService.take(player, key, n) then
			coins += price * n
			count += n
		end
	end
	if count == 0 then
		return Net.fail("You have nothing to sell yet. Collect items from your animals first.")
	end
	return { ok = true, paid = LevelService.earnCoins(player, coins), count = count }
end

local function sellAnimals(player: any, payload: any): any
	local data, refused = atTrader(player)
	if not data then
		return refused
	end
	if payload.confirmed ~= true then
		return Net.fail("Confirm selling your animals first.")
	end
	if player:GetAttribute(Trading.ATTRIBUTE) then
		return Net.fail("Finish your trade first.")
	end
	local uids = payload.uids
	if type(uids) ~= "table" or #uids == 0 or #uids > #data.animals then
		return Net.fail("Choose which animals to sell.")
	end
	local recs, seen, price = {}, {}, 0
	for _, uid in uids do
		local rec = AnimalService.find(player, uid)
		if not rec or seen[uid] then
			return Net.fail("One of those animals isn't yours any more. Take another look.")
		end
		seen[uid] = true
		local kept = FarmAnimalService.keptBy(player, rec)
		if kept then
			return Net.fail(kept)
		elseif rec.placed then
			return Net.fail(rec.name .. " is on your farm. Put it in your inventory first.")
		end
		local class = AnimalInfo.sizeClass(rec.size)
		price += Orders.animalPrice(AnimalInfo.speciesOf(rec.variant), class and class.id, rec.finish)
		table.insert(recs, rec)
	end
	for _, rec in recs do
		AnimalService.remove(player, rec.uid)
	end
	-- Not LevelService.earnCoins: the rebirth bonus would make catching animals to sell them pay.
	data.coins += price
	data.earned += price
	PlayerData.markDirty(player)
	return { ok = true, paid = price, count = #recs }
end

function OrderService.load(player: any)
	local data = PlayerData.get(player)
	if data then
		refresh(player, data)
	end
end

-- Runs when the 5 minutes are over.
function OrderService.refreshAll(players: { any })
	for _, player in players do
		local data = PlayerData.get(player)
		if data then
			local shown = Orders.shownIn(data.orders)
			if refresh(player, data) then
				Net.pushState(player)
				if #shown > 0 then
					local wanting, both = {}, 0
					for i, key in shown do
						shown[i] = (Goods.parse(key) :: Goods.Good).id -- any size and finish fits
					end
					local a, b = shown[1], shown[2]
					for _, order in data.orders.list do
						local found = 0
						for _, item in order.items do
							if table.find(shown, item.key) then -- an order lists each good once
								wanting[item.key] = (wanting[item.key] or 0) + 1
								found += if a == b then math.min(2, item.count) else 1
							end
						end
						both += if found == 2 then 1 else 0
					end
					local text = string.format("Advertising worked! %d new orders want your %s", wanting[a] or 0, Goods.label(a))
					if a == b and both > 0 then
						text ..= string.format(". %d of them %s two", both, if both == 1 then "wants" else "want")
					elseif b and a ~= b then
						text ..= string.format(" and %d your %s", wanting[b] or 0, Goods.label(b))
						if both > 0 then
							text ..= string.format(". %d of them %s both", both, if both == 1 then "wants" else "want")
						end
					end
					Net.notify(player, text .. ".", "success")
				end
			end
		end
	end
end

function OrderService.start()
	Net.register("FillOrder", fillOrder)
	Net.register("FillOrders", fillOrders)
	Net.register("RefreshOrders", refreshOrders)
	Net.register("ShowGood", showGood)
	Net.register("HideGood", hideGood)
	Net.register("SellHeldGood", sellHeld)
	Net.register("SellAllGoods", sellAll)
	Net.register("SellAnimals", sellAnimals)
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		local orders = data.orders
		state.orders = {
			window = orders.window,
			endsAt = Orders.windowEnd(orders.window),
			list = orders.list,
			shown = orders.shown,
			shown2 = orders.shown2,
			slots = slotsOf(player, data),
		}
	end)
	task.spawn(function()
		local Players = game:GetService("Players")
		while true do
			local now = os.time()
			task.wait(math.max(1, Orders.windowEnd(Orders.windowAt(now)) - now))
			OrderService.refreshAll(Players:GetPlayers())
		end
	end)
end

return OrderService
