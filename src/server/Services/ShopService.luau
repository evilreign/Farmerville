-- ShopService: buying items, Diana's rotating stock of crates and opening them.
--
-- Rotation: window = floor(os.time() / ROTATION_SECONDS). The crates are shuffled
-- like a deck and dealt out over a few windows, so each one is back in stock at least
-- once per deck. The seed is the deck's number, so every server shows the same stock.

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

-- The ids of the crates in stock in a window.
function ShopService.cratesForWindow(window: number): { string }
	local n, slots = #Catalog.CRATES, math.min(Catalog.CRATE_SLOTS, #Catalog.CRATES)
	local deals = math.ceil(n / slots)
	local rng = Random.new(math.floor(window / deals) * 7919 + 17)
	local deck = {}
	for i, crate in Catalog.CRATES do
		deck[i] = crate.id
	end
	for i = n, 2, -1 do
		local j = rng:NextInteger(1, i)
		deck[i], deck[j] = deck[j], deck[i]
	end
	local out = {}
	for i = 0, slots - 1 do
		-- the last deal is filled up from the start of the deck
		table.insert(out, deck[((window % deals) * slots + i) % n + 1])
	end
	return out
end

local cachedWindow: number? = nil
local cachedRotation: any = nil

-- { endsAt, crates = { crateId } }
function ShopService.getRotation()
	local window = ShopService.windowAt(os.time())
	if window ~= cachedWindow then
		cachedWindow = window
		cachedRotation = { endsAt = (window + 1) * Catalog.ROTATION_SECONDS, crates = ShopService.cratesForWindow(window) }
	end
	return cachedRotation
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
	if not Catalog.isSold(item) then
		return Net.fail("That isn't for sale yet.")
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
	if not table.find(ShopService.getRotation().crates, crate.id) then
		return Net.fail("That crate isn't in stock right now.")
	end
	local data = PlayerData.get(player)
	if data.coins < crate.price then
		return Net.needCoins(crate.price - data.coins)
	end
	local odd = ShopService.rollCrate(crate, crateRng)
	local item = odd.item
	data.coins -= crate.price
	addItem(data, item.id, odd.count)
	Net.fireCrate(player, { crateId = crate.id, itemId = item.id, rarity = item.rarity, count = odd.count })
	return { ok = true, itemId = item.id, rarity = item.rarity, count = odd.count }
end)

-------------------------------------------------------------------------------
-- Lifecycle
-------------------------------------------------------------------------------
function ShopService.init()
	Net.addStateProvider(function(_player, state)
		local rot = ShopService.getRotation()
		state.shopRotation = { endsAt = rot.endsAt, crates = table.clone(rot.crates) }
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
					Net.notify(player, "Diana's Decorations has new crates in!", "info")
				end
			end
		end
	end)
end

return ShopService
