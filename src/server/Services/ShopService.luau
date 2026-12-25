-- ShopService: the rotating decoration stock, buying items and opening crates.
--
-- Rotation: window = floor(os.time() / ROTATION_SECONDS), seeded with
-- Random.new(window * 7919 + 17), so every server shows the same stock.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage.Shared
local Config = Shared.Config
local Catalog = require(Config.Catalog)
local Rarity = require(Config.Rarity)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local FeedService = require(script.Parent.FeedService)

local ShopService = {}

ShopService.MAX_QUANTITY = 100

-- Decorations by rarity name, in catalog order (deterministic).
local decorationsByRarity: { [string]: { any } } = {}
for _, info in Rarity.LIST do
	decorationsByRarity[info.name] = {}
end
for _, item in Catalog.ITEMS do
	if item.category == "Decoration" and item.rarity then
		table.insert(decorationsByRarity[item.rarity], item)
	end
end

-- Rarity names to try, starting at `name`, then lower, then higher.
local function fallbackOrder(name: string): { string }
	local order = Rarity.get(name).order
	local out = { name }
	for o = order - 1, 1, -1 do
		table.insert(out, Rarity.LIST[o].name)
	end
	for o = order + 1, #Rarity.LIST do
		table.insert(out, Rarity.LIST[o].name)
	end
	return out
end

function ShopService.windowAt(t: number): number
	return math.floor(t / Catalog.ROTATION_SECONDS)
end

-- The stock for a given time window: { endsAt, items = { itemId } }.
function ShopService.rotationForWindow(window: number)
	local rng = Random.new(window * 7919 + 17)
	local chosen: { [string]: boolean } = {}
	local items = {}
	for _ = 1, Catalog.ROTATION_SLOTS do
		local rolled = Rarity.roll(rng, "shopWeight")
		for _, rarityName in fallbackOrder(rolled) do
			local candidates = {}
			for _, item in decorationsByRarity[rarityName] do
				if not chosen[item.id] then
					table.insert(candidates, item)
				end
			end
			if #candidates > 0 then
				local pick = candidates[rng:NextInteger(1, #candidates)]
				chosen[pick.id] = true
				table.insert(items, pick.id)
				break
			end
		end
	end
	return { endsAt = (window + 1) * Catalog.ROTATION_SECONDS, items = items }
end

local cachedWindow: number? = nil
local cachedRotation: any = nil

function ShopService.getRotation()
	local window = ShopService.windowAt(os.time())
	if window ~= cachedWindow then
		cachedWindow = window
		cachedRotation = ShopService.rotationForWindow(window)
	end
	return cachedRotation
end

function ShopService.isInRotation(itemId: string): boolean
	return table.find(ShopService.getRotation().items, itemId) ~= nil
end

-------------------------------------------------------------------------------
-- Crates
-------------------------------------------------------------------------------
local crateRng = Random.new()

-- Rolls a rarity with crateWeight * rarityBoost^(order - 1).
function ShopService.rollCrateRarity(crate: any, rng: Random): string
	local total = 0
	local weights = {}
	for i, info in Rarity.LIST do
		local w = info.crateWeight * (crate.rarityBoost ^ (info.order - 1))
		weights[i] = w
		total += w
	end
	local pick = rng:NextNumber() * total
	for i, info in Rarity.LIST do
		pick -= weights[i]
		if pick <= 0 then
			return info.name
		end
	end
	return Rarity.LIST[1].name
end

-- Returns itemId, rarity of a crate roll.
function ShopService.rollCrate(crate: any, rng: Random): (string?, string?)
	local rolled = ShopService.rollCrateRarity(crate, rng)
	local themes = {}
	for _, t in crate.themes do
		themes[t] = true
	end
	local order = Rarity.get(rolled).order
	-- nearest lower rarity with items, then higher as a last resort
	local tryOrder = {}
	for o = order, 1, -1 do
		table.insert(tryOrder, o)
	end
	for o = order + 1, #Rarity.LIST do
		table.insert(tryOrder, o)
	end
	for _, o in tryOrder do
		local name = Rarity.LIST[o].name
		local pool = {}
		for _, item in decorationsByRarity[name] do
			if item.theme and themes[item.theme] then
				table.insert(pool, item)
			end
		end
		if #pool > 0 then
			return pool[rng:NextInteger(1, #pool)].id, name
		end
	end
	return nil, nil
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
	if item.category == "Decoration" then
		if not ShopService.isInRotation(item.id) then
			return Net.fail("That decoration isn't in stock right now.")
		end
		if quantity ~= 1 then
			return Net.fail("Rotating stock is sold one at a time.")
		end
	end
	local data = PlayerData.get(player)
	local cost = item.price * quantity
	if data.coins < cost then
		return Net.fail("You need " .. cost - data.coins .. " more coins.")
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
	if data.coins < crate.price then
		return Net.fail("You need " .. crate.price - data.coins .. " more coins.")
	end
	local itemId, rarity = ShopService.rollCrate(crate, crateRng)
	if not itemId then
		return Net.fail("This crate is empty right now.")
	end
	data.coins -= crate.price
	addItem(data, itemId, 1)
	Net.fireCrate(player, { crateId = crate.id, itemId = itemId, rarity = rarity })
	return { ok = true, itemId = itemId, rarity = rarity }
end)

-------------------------------------------------------------------------------
-- Lifecycle
-------------------------------------------------------------------------------
function ShopService.init()
	Net.addStateProvider(function(_player, state)
		local rot = ShopService.getRotation()
		state.shopRotation = { endsAt = rot.endsAt, items = table.clone(rot.items) }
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
			ShopService.getRotation()
			for _, player in Players:GetPlayers() do
				if PlayerData.get(player) then
					Net.pushState(player)
					Net.notify(player, "Diana's Decorations has fresh stock!", "info")
				end
			end
		end
	end)
end

return ShopService
