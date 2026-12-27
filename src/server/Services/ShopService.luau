-- ShopService: buying items, Diana's stock of crates and opening them.
--
-- Stock: window = floor(os.time() / ROTATION_SECONDS). In each window every crate is rolled
-- by itself, whether Diana has it and how many (Catalog's stockChance and stockMax). The
-- window's number is the seed, so every server has the same. Each player has that many to
-- buy, whatever the others do; what they bought is in their save (crateBuys), so leaving
-- and coming back doesn't fill the shelf up again.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage.Shared
local Config = Shared.Config
local Catalog = require(Config.Catalog)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local FeedService = require(script.Parent.FeedService)

local ShopService = {}

ShopService.MAX_QUANTITY = 100

function ShopService.windowAt(t: number): number
	return math.floor(t / Catalog.ROTATION_SECONDS)
end

-- How many of each crate Diana has in a window: { [crate id] = 1 or more }. A crate that
-- isn't in there is sold out.
function ShopService.stockForWindow(window: number): { [string]: number }
	local rng = Random.new(window * 7919 + 17)
	local stock = {}
	for _, crate in Catalog.CRATES do
		-- both rolls for every crate, so that one crate's luck doesn't move the next one's
		local there, count = rng:NextNumber() * 100 < crate.stockChance, rng:NextInteger(1, crate.stockMax)
		if there then
			stock[crate.id] = count
		end
	end
	return stock
end

local cachedWindow: number? = nil
local cachedStock: { [string]: number } = {}

local function currentStock(): (number, { [string]: number })
	local window = ShopService.windowAt(os.time())
	if window ~= cachedWindow then
		cachedWindow, cachedStock = window, ShopService.stockForWindow(window)
	end
	return window, cachedStock
end

-- What a player bought in this window: { [crate id] = count }, to read and to add to.
local function boughtIn(data: any, window: number): { [string]: number }
	if data.crateBuys.window ~= window then
		data.crateBuys = { window = window, bought = {} }
	end
	return data.crateBuys.bought
end

-- What is left for a player: { endsAt, stock = { [crate id] = 1 or more } }
function ShopService.stockFor(data: any)
	local window, stock = currentStock()
	local bought = boughtIn(data, window)
	local left = {}
	for id, count in stock do
		local n = count - (bought[id] or 0)
		if n > 0 then
			left[id] = n
		end
	end
	return { endsAt = (window + 1) * Catalog.ROTATION_SECONDS, stock = left }
end

local crateRng = Random.new()

function ShopService.rollCrate(crate: Catalog.Crate, rng: Random): Catalog.Odd
	local odds = Catalog.crateOdds(crate)
	local pick = rng:NextNumber()
	for _, odd in odds do
		pick -= odd.chance
		if pick < 0 then
			return odd
		end
	end
	return odds[1] -- only through rounding
end

-------------------------------------------------------------------------------
-- Actions
-------------------------------------------------------------------------------
local function addItem(data: any, itemId: string, count: number)
	data.inventory[itemId] = (data.inventory[itemId] or 0) + count
end

Net.register("BuyItem", function(player, payload)
	local itemId = Net.check.string(payload.itemId)
	local item = itemId and Catalog.get(itemId)
	if not item then
		return Net.fail("That item doesn't exist.")
	end
	local quantity = payload.quantity
	if quantity == nil then
		quantity = 1
	end
	quantity = Net.check.int(quantity, 1, ShopService.MAX_QUANTITY)
	if not quantity then
		return Net.fail("Choose a quantity from 1 to " .. ShopService.MAX_QUANTITY .. ".")
	end
	if item.price <= 0 then
		return Net.fail("That item isn't for sale.")
	end
	if Catalog.isCrateItem(item) then
		return Net.fail("Decorations only come out of Diana's crates.")
	end
	local data = PlayerData.get(player)
	local cost = item.price * quantity
	if data.coins < cost then
		return Net.needCoins(cost - data.coins)
	end
	data.coins -= cost
	addItem(data, item.id, quantity)
	if item.category == "Food" then
		FeedService.hold(player, item.id) -- they carry it home in their arms
	end
	return { ok = true }
end)

Net.register("BuyCrate", function(player, payload)
	local crateId = Net.check.string(payload.crateId)
	local crate = crateId and Catalog.CRATES_BY_ID[crateId]
	if not crate then
		return Net.fail("That crate doesn't exist.")
	end
	local data = PlayerData.get(player)
	if not ShopService.stockFor(data).stock[crate.id] then
		return Net.fail("That crate is sold out. Diana restocks every 30 minutes.")
	end
	if data.coins < crate.price then
		return Net.needCoins(crate.price - data.coins)
	end
	local odd = ShopService.rollCrate(crate, crateRng)
	local item = odd.item
	local bought = boughtIn(data, (currentStock()))
	bought[crate.id] = (bought[crate.id] or 0) + 1
	data.coins -= crate.price
	addItem(data, item.id, odd.count)
	Net.fireCrate(player, { crateId = crate.id, itemId = item.id, rarity = item.rarity, count = odd.count })
	return { ok = true, itemId = item.id, rarity = item.rarity, count = odd.count }
end)

-------------------------------------------------------------------------------
-- Lifecycle
-------------------------------------------------------------------------------
function ShopService.init()
	Net.addStateProvider(function(player, state)
		state.crateShop = ShopService.stockFor(PlayerData.get(player))
	end)
end

-- Checks every 5 seconds whether the stock window changed and pushes the new
-- stock to everyone.
function ShopService.start()
	local lastWindow = ShopService.windowAt(os.time())
	local acc = 0
	RunService.Heartbeat:Connect(function(dt)
		acc += dt
		if acc < 5 then
			return
		end
		acc = 0
		local window = ShopService.windowAt(os.time())
		if window ~= lastWindow then
			lastWindow = window
			for _, player in Players:GetPlayers() do
				if PlayerData.get(player) then
					Net.pushState(player)
					Net.notify(player, "Diana's Decorations has restocked its crates!", "info")
				end
			end
		end
	end)
end

return ShopService
