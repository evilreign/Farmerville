-- Selling zone tickets back (TicketService's RefundTicket), and every way to earn coins with it.
--   lune run tests/ticket_refund/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Modules: a path stands for a ModuleScript, `require` runs the file, or gives the stub.
local handlers, profiles, admins = {}, {}, {}
local caveOpen, provider = false, nil :: any
local loaded: { [string]: any } = {
	["src/shared/AnimalNav"] = {}, -- not needed for the data
	["src/server/Services/AdminList"] = { isAdmin = function(player)
		return admins[player] == true
	end },
	["src/server/Services/LevelService"] = { coinMultiplier = function()
		return 1
	end },
	["src/server/Services/TravelService"] = { isReady = function(world)
		return world == 1 or caveOpen
	end, mayVisit = function(player, world)
		return world == 1 or caveOpen or admins[player] == true
	end },
	["src/server/Services/Net"] = {
		register = function(action, handler)
			handlers[action] = handler
		end,
		fail = function(message)
			return { ok = false, error = message }
		end,
		needCoins = function()
			return { ok = false, error = "coins" }
		end,
		commas = tostring,
		notify = function() end,
		addStateProvider = function(f)
			provider = f
		end,
		pushState = function() end,
		check = { int = function(v, low, high)
			return if type(v) == "number" and v % 1 == 0 and v >= low and v <= high then v else nil
		end },
	},
}
local barriers = {}
for zone = 1, 9 do
	barriers[zone] = { GetAttribute = function()
		return zone
	end, IsDescendantOf = function()
		return true
	end }
end
local node
local function run(path: string)
	if loaded[path] == nil then
		loaded[path] = luau.load(fs.readFile(path .. ".luau"), {
			debugName = path,
			environment = {
				require = function(n)
					return run(n.path)
				end,
				script = node(path),
				workspace = {},
				game = { GetService = function(_, name)
					return if name == "ReplicatedStorage" then { Shared = node("src/shared") } else { GetTagged = function()
						return barriers
					end }
				end },
				Color3 = roblox.Color3,
				Vector2 = roblox.Vector2,
				Vector3 = roblox.Vector3,
				CFrame = roblox.CFrame,
				Enum = roblox.Enum,
			},
		})()
	end
	return loaded[path]
end
function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "FindFirstChild" then
				return function() end
			end
			return node(if key == "Parent" then (string.match(path, "^(.*)/") :: string) else path .. "/" .. key)
		end,
	})
end

local PlayerData = run("src/server/Services/PlayerData")
PlayerData.get = function(player)
	return profiles[player]
end
PlayerData.markDirty = function() end
local Worlds = run("src/shared/Config/Worlds")
local TicketService = run("src/server/Services/TicketService")

local function join(raw: any): any
	local player = { attributes = {}, SetAttribute = function(self, name, value)
		self.attributes[name] = value
	end, GetAttribute = function(self, name)
		return self.attributes[name]
	end }
	profiles[player] = PlayerData.sanitize(raw)
	return player, profiles[player]
end
local function buy(player, zone: number)
	return handlers.BuyTicket(player, { worldId = 1, zoneId = zone, confirmed = true })
end
local function refund(player, zone: any)
	return handlers.RefundTicket(player, { worldId = 1, zoneId = zone })
end
local function price(zone: number): number
	return Worlds.zone(1, zone).price
end

-- A new player's first ticket is free.
local new, newData = join(nil)
check("a free first ticket can't be sold", not refund(new, 1).ok and newData.coins == 0 and newData.tickets["1_1"] == 1)

-- Every zone gives back what it cost, once.
for zone = 1, 9 do
	local player, data = join({ coins = 1e7, tickets = {}, ticketsPaid = {}, autoTickets = false })
	local bought = buy(player, zone).ok
	local after = data.coins
	local result = refund(player, zone)
	check("zone " .. zone .. " gives back its price", bought and after == 1e7 - price(zone) and result.ok and result.coins == price(zone) and data.coins == 1e7 and data.tickets["1_" .. zone] == nil)
	check("zone " .. zone .. " only once", not refund(player, zone).ok and data.coins == 1e7)
end

-- A free and a bought one together: only the bought one is worth coins, whichever is used.
local mixed, mixedData = join({ coins = 1000, tickets = { ["1_1"] = 1 }, ticketsPaid = {}, autoTickets = false })
buy(mixed, 1)
check("bought beside a free one", refund(mixed, 1).ok and mixedData.coins == 1000 and not refund(mixed, 1).ok and mixedData.tickets["1_1"] == 1)
buy(mixed, 1)
check("the free one is used first", TicketService.trySpend(mixed, 1, 1) and refund(mixed, 1).ok and mixedData.coins == 1000)
check("a ticket in use can't be sold", not refund(mixed, 1).ok and mixedData.coins == 1000)

-- In use, bought.
local inUse, inUseData = join({ coins = 1000, tickets = {}, ticketsPaid = {}, autoTickets = false })
buy(inUse, 1)
TicketService.trySpend(inUse, 1, 1)
check("a bought ticket in use can't be sold", not refund(inUse, 1).ok and inUseData.coins == 850)
TicketService.endTrip(inUse)
check("nor after the trip", not refund(inUse, 1).ok and inUseData.coins == 850)

-- Auto-buy uses the ticket at once.
local auto, autoData = join({ coins = 1000, tickets = {}, ticketsPaid = {}, autoTickets = true })
check("an auto-bought ticket can't be sold", TicketService.trySpend(auto, 1, 1) and not refund(auto, 1).ok and autoData.coins == 850)

-- The price changes between buying and selling, also over a save.
local zone2 = Worlds.zone(1, 2)
local old = zone2.price
local saver, saverData = join({ coins = 10000, tickets = {}, ticketsPaid = {}, autoTickets = false })
buy(saver, 2)
zone2.price = old * 3
local back, backData = join(PlayerData.serialize(saverData))
buy(back, 2)
local first, second = refund(back, 2), refund(back, 2)
check("each at the price it was bought for", first.coins == old * 3 and second.coins == old and backData.coins == 10000)
local before, beforeData = join({ coins = 0, tickets = { ["1_1"] = 1, ["1_2"] = 1 }, autoTickets = false })
check("a save without prices: Zone 1 counts as free", not refund(before, 1).ok and beforeData.coins == 0)
check("a save without prices: the lowest price there was", refund(before, 2).ok and beforeData.coins == old)
zone2.price = old

-- The free ticket for someone who is stuck.
local stuck, stuckData = join({ coins = 0, tickets = {}, ticketsPaid = {}, autoTickets = false })
check("a stuck player's free ticket can't be sold", TicketService.isStuck(stuck) and buy(stuck, 1).ok and not refund(stuck, 1).ok and stuckData.coins == 0)
local rich = join({ coins = old, tickets = {}, ticketsPaid = {}, autoTickets = false })
buy(rich, 2)
check("not stuck with a ticket that can be sold", not TicketService.isStuck(rich))

-- What a changed client could send, and admins.
for _, zone in { 0, 10, -1, 1.5, "1", {} } :: { any } do
	check("bad zone " .. type(zone) .. " " .. (if type(zone) == "table" then "" else zone), not refund(back, zone).ok)
end
local admin, adminData = join({ coins = 1000, tickets = {}, ticketsPaid = {}, autoTickets = false })
buy(admin, 1)
admins[admin] = true
check("admins have no tickets to sell", not refund(admin, 1).ok and adminData.coins == 850)

-- Anything in any order: coins plus what the tickets are worth never go up.
math.randomseed(7)
local ok = true
for _ = 1, 300 do
	local player, data = join({ coins = 20000, tickets = { ["1_1"] = 1 }, ticketsPaid = {}, autoTickets = math.random() < 0.3 })
	local most = 20000
	for _ = 1, 60 do
		local zone, what = math.random(1, 3), math.random(1, 5)
		if what <= 2 then
			buy(player, zone)
		elseif what == 3 then
			refund(player, zone)
		elseif what == 4 then
			TicketService.trySpend(player, 1, zone)
		else
			TicketService.endTrip(player)
		end
		local worth = data.coins
		for key, paid in data.ticketsPaid do
			ok = ok and #paid <= (data.tickets[key] or 0)
			for _, p in paid do
				worth += p
			end
		end
		ok = ok and worth <= most and data.coins >= 0
		most = worth
	end
end
check("no order of buying, using and selling earns coins", ok)

-- An admin brings a player to them: no ticket for the way in, none lost for the way out.
do
	local start = { coins = 1e7, tickets = { ["1_1"] = 1, ["1_2"] = 1 }, ticketsPaid = {}, autoTickets = true }
	local player, data = join(start)
	TicketService.brought(player, 6)
	check("brought into zone 6: no ticket and no coins", TicketService.trySpend(player, 1, 6) and data.coins == 1e7 and data.tickets["1_1"] == 1 and data.tickets["1_2"] == 1)
	check("  and the gates on the way back are open", TicketService.trySpend(player, 1, 3) and data.tickets["1_1"] == 1)
	TicketService.brought(player, nil)
	TicketService.endTrip(player)
	check("  taken out again: nothing to give back", data.tickets["1_1"] == 1 and data.tickets["1_2"] == 1 and data.tickets["1_6"] == nil)

	player, data = join(start)
	TicketService.trySpend(player, 1, 1)
	TicketService.trySpend(player, 1, 2)
	check("on a trip of their own", data.tickets["1_1"] == nil and data.tickets["1_2"] == nil)
	TicketService.brought(player, 5)
	TicketService.trySpend(player, 1, 5)
	check("  brought deeper: still nothing spent", data.coins == 1e7)
	TicketService.brought(player, 0)
	TicketService.brought(player, 0)
	TicketService.endTrip(player)
	check("  brought out: both tickets are back, once", data.tickets["1_1"] == 1 and data.tickets["1_2"] == 1 and data.tickets["1_5"] == nil and data.coins == 1e7)

	player, data = join(start)
	TicketService.trySpend(player, 1, 1)
	player:SetAttribute("LeadingAnimal", "Duck")
	TicketService.brought(player, nil)
	TicketService.endTrip(player)
	check("with a catch on the lasso the ticket is used", data.tickets["1_1"] == nil)

	player, data = join({ coins = 0, tickets = {}, ticketsPaid = {}, autoTickets = false })
	TicketService.brought(player, 3)
	check("only as deep as the admin is", not TicketService.trySpend(player, 1, 4))
end

-- World 2 has its own tickets, limit and prices.
do
	local cave = Worlds.get(2)
	TicketService.start()
	local function shown(player): any
		local state: any = {}
		provider(player, state)
		return state.ticketsOnSale
	end
	local function buy2(player, zone: number, unsure: boolean?)
		return handlers.BuyTicket(player, { worldId = 2, zoneId = zone, confirmed = not unsure })
	end
	local function refund2(player, zone: number)
		return handlers.RefundTicket(player, { worldId = 2, zoneId = zone })
	end
	local strong = { speed = { level = 340, xp = 0 }, strength = { level = 340, xp = 0 }, scale = 3 }
	local start = { coins = 1e9, tickets = { ["1_1"] = 1, ["1_2"] = 2 }, ticketsPaid = {}, autoTickets = false, levels = strong, rebirths = 4, unlockedZone = 9 }

	-- One zone still waits for its animals, however many have theirs by now.
	local last = Worlds.zone(2, 9)
	local lastOpen = last.open
	last.open = false

	local boss, player, data = join(start), join(start)
	admins[boss] = true
	check("closed: not for sale", not buy2(player, 1).ok and data.coins == 1e9 and shown(player)["2_1"] == false and player.attributes.TicketsZone10 == 0)
	check("closed: an admin sees the counter as players will, and may go in", shown(boss)["2_1"] and shown(boss)["2_3"] and not shown(boss)["2_9"] and boss.attributes.TicketsZone10 > 0)
	caveOpen, cave.open = true, true
	local each = true
	for zone = 1, 4 do
		local cost = Worlds.zone(2, zone).price
		each = each and buy2(player, zone).ok and data.coins == 1e9 - cost and refund2(player, zone).coins == cost and data.coins == 1e9 and not refund2(player, zone).ok
	end
	check("each gives back what it cost, and World 1's tickets don't fill the pocket", each and data.tickets["1_2"] == 2)
	check("a zone without animals isn't for sale", not buy2(player, 9).ok and shown(player)["2_9"] == false and data.coins == 1e9)
	check("too hard for them: asks first", buy2(player, 3, true).needsConfirm and buy2(player, 1, true).ok)
	check("World 1's ticket doesn't open World 2's zone 2", not TicketService.trySpend(player, 2, 2) and data.tickets["1_2"] == 2 and data.tickets["2_1"] == 1)
	check("World 2's ticket opens its zone 1, and not World 1's", player.attributes.TicketsZone10 == 1 and TicketService.trySpend(player, 2, 1) and data.tickets["2_1"] == nil and data.tickets["1_1"] == 1 and player.attributes.TripZone == 10)
	for _ = 1, 3 do
		buy2(player, 1)
	end
	check("three for each world", data.tickets["2_1"] == 3 and not buy2(player, 1).ok and not buy(player, 1).ok)
	local _, saved = join(PlayerData.serialize(data))
	check("a save keeps them all", saved.tickets["2_1"] == 3 and saved.tickets["1_2"] == 2 and saved.tickets["1_1"] == 1 and #saved.ticketsPaid["2_1"] == 3)
	TicketService.endTrip(player)

	local auto2, autoData2 = join({ coins = 21e6, tickets = {}, ticketsPaid = {}, autoTickets = true, levels = strong, rebirths = 4, unlockedZone = 9 })
	check("auto-buy pays at World 2's gate", TicketService.trySpend(auto2, 2, 1) and autoData2.coins == 1e6)
	TicketService.brought(auto2, 12)
	check("brought by an admin to its zone 3 for free", TicketService.trySpend(auto2, 2, 3) and autoData2.coins == 1e6)
	check("which is no pass for World 1", not TicketService.trySpend(auto2, 1, 3))

	-- The whole way as somebody goes it who plays without admin perks: through all nine gates in one trip.
	local top = { speed = { level = 900, xp = 0 }, strength = { level = 900, xp = 0 }, scale = 3 }
	last.open = lastOpen
	local deep, deepData = join({ coins = 2e10, tickets = {}, ticketsPaid = {}, autoTickets = true, levels = top, rebirths = 9, unlockedZone = 9 })
	local through = true
	for zone = 1, 9 do
		through = through and Worlds.zone(2, zone).open and shown(deep)["2_" .. zone] and deep.attributes["TicketsZone" .. 9 + zone] == 1 and TicketService.trySpend(deep, 2, zone)
	end
	check("auto-buy takes them through all nine zones, for what the tickets cost", through and deepData.coins == 2e10 - Worlds.costTo(2, 9), deepData.coins)
	check("which unlocks their items for orders", deepData.unlockedZone == 18 and deep.attributes.TripZone == 18)
	TicketService.endTrip(deep)
	check("back in the hub they pay again", deepData.coins == 2e10 - Worlds.costTo(2, 9) and deep.attributes.TicketsZone10 == 1 and TicketService.trySpend(deep, 2, 1) and deepData.coins == 2e10 - Worlds.costTo(2, 9) - cave.zones[1].price)
	-- Back up through the old mine, into the last zone of World 1.
	local up, upData = join({ coins = 1e6, tickets = { ["1_9"] = 1 }, ticketsPaid = {}, autoTickets = true, levels = top, rebirths = 9, unlockedZone = 3 })
	check("without a visit nobody gets into Zone 9 past the others", not TicketService.trySpend(up, 1, 9) and up.attributes.NoCatch == nil)
	TicketService.visit(up, 1, 9)
	check("up from World 2 they get in for nothing, and may not catch", TicketService.trySpend(up, 1, 9) and upData.coins == 1e6 and upData.tickets["1_9"] == 1 and up.attributes.NoCatch == true and up.attributes.TripZone == 0)
	check("  through all the zones, and no orders for them", TicketService.trySpend(up, 1, 8) and up.attributes.TicketsZone9 == 1 and upData.unlockedZone == 3)
	TicketService.endTrip(up)
	check("  also when old positions make it look as if they left for a moment", TicketService.trySpend(up, 1, 9) and up.attributes.NoCatch == true)
	TicketService.release(up) -- the pass runs out
	TicketService.load(up)
	check("  until they are in the hub: then the gates want tickets again", up.attributes.NoCatch == nil and TicketService.trySpend(up, 1, 1) and up.attributes.NoCatch == nil and up.attributes.TripZone > 0 and upData.coins == 1e6 - Worlds.zone(1, 1).price)
	TicketService.visit(boss, 1, 9)
	check("  an admin may catch all the same", TicketService.trySpend(boss, 1, 9) and boss.attributes.NoCatch == nil)
	local weak, weakData = join({ coins = 2e10, tickets = {}, ticketsPaid = {}, autoTickets = true, levels = { speed = { level = 40, xp = 0 }, strength = { level = 40, xp = 0 }, scale = 3 }, rebirths = 8, unlockedZone = 9 })
	check("too weak for it: auto-buy doesn't spend their coins unasked", not TicketService.trySpend(weak, 2, 1) and weakData.coins == 2e10)
	check("  but they may say yes", handlers.AllowAutoTicket(weak, { worldId = 2, zoneId = 1 }).ok and TicketService.trySpend(weak, 2, 1))
	caveOpen, cave.open = false, false
end

if failed > 0 then
	error(failed .. " failed")
end
