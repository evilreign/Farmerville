-- MineService: the way into World 2. A player digs out the abandoned mine at the end of World 1
-- (World1Layout.MINE), comes out of the tunnel behind World 2's hub, and links the dead portal there.
-- From then on every world portal takes them to World 2. Both steps are saved for each player
-- (PlayerData `unlocks`), and what is dug out is only gone on their own screen
-- (client/AbandonedMine.luau, client/LinkPortal.luau).
--
--   MineService.start()
--   MineService.bury(player)   forget both steps (AdminService, to try it again)
--
-- Who may do any of this is TravelService.mayVisit: everybody once World 2 is open
-- (Config/Worlds.luau), and until then only admins with their perks on. Digging also takes
-- Strength for the pickaxe and Speed for the shovel (Worlds.MINE_NEEDS). What is dug out stays so
-- after a rebirth.
--
-- Requests:
--   HoldDigTool { tool? }   "Pickaxe" or "Shovel" into the player's hand, without one put it away
--   DigMine {}              the entrance is dug out. The client holds the prompt and shows it
--   EnterMine {}            down into World 2
--   LeaveMine {}            from the tunnel behind World 2's hub back up to World 1's last zone. No
--                           ticket pays for that, so they can look round there but not catch (TicketService.visit)
--   LinkPortal { worldId }  the portal the player stands at in that world is theirs to use

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = ReplicatedStorage.Shared.Config
local Places = require(Config.Places)
local World1Layout = require(Config.World1Layout)
local World2Layout = require(Config.World2Layout)
local Worlds = require(Config.Worlds)

local DigTool = require(ReplicatedStorage.Shared.Models.DigTool)

local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local TicketService = require(script.Parent.TicketService)
local TravelService = require(script.Parent.TravelService)

local MineService = {}

MineService.WORLD = 2 -- where the mine leads
MineService.FROM = 1 -- and where it starts
MineService.REACH = 40 -- studs, from where the client's prompts are
MineService.TOOL_SECONDS = 12 -- a tool that nobody put away goes by itself. One hold is shorter

local function near(player: any, at: Vector3): boolean
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	return root ~= nil and (root.CFrame.Position - at).Magnitude <= MineService.REACH
end

-- Why a player can't use the mine now, or nil.
local function refuse(player: any): any
	if not PlayerData.isLoaded(player) then
		return Net.fail("Your farm is still loading.")
	elseif not TravelService.mayVisit(player, MineService.WORLD) then
		return Net.fail("The mine isn't open yet.")
	elseif not near(player, World1Layout.MINE.dig) then
		return Net.fail("Walk up to the mine first.")
	end
	return nil
end

-- Who has used the pickaxe since they came or the mine was buried. The rocks they broke stay
-- broken if they rebirth before they shovel.
local usedPickaxe: { [any]: boolean } = setmetatable({}, { __mode = "k" }) :: any

local function refuseTool(player: any, tool: string): any
	local no = refuse(player)
	if no then
		return no
	end
	local need = Worlds.MINE_NEEDS[tool]
	if not AdminList.isAdmin(player) and PlayerData.get(player).levels[need.stat].level < need.level then
		return Net.fail(string.format("You need %s %d for the %s.", need.name, need.level, string.lower(tool)))
	end
	return nil
end

-- Counts up each time a player's tool changes, so that only the last one's time runs out.
local turns: { [any]: number } = setmetatable({}, { __mode = "k" }) :: any

local function hold(player: any, tool: string?)
	local turn = (turns[player] or 0) + 1
	turns[player] = turn
	local character = player.Character
	if not character then
		return
	end
	DigTool.hold(character, tool)
	if tool then
		task.delay(MineService.TOOL_SECONDS, function()
			if turns[player] == turn and character.Parent then
				DigTool.hold(character, nil)
			end
		end)
	end
end

function MineService.bury(player: any)
	local unlocks = PlayerData.get(player).unlocks
	unlocks.mine, unlocks.world2, unlocks.visited2 = nil, nil, nil
	usedPickaxe[player] = nil
end

Net.register("HoldDigTool", function(player, payload)
	local tool = payload.tool
	if tool ~= nil then
		local no = if DigTool.isTool(tool) then refuseTool(player, tool) else Net.fail("There is no such tool.")
		if no then
			return no
		elseif tool == "Pickaxe" then
			usedPickaxe[player] = true
		end
	end
	hold(player, tool)
	return { ok = true, noStateChange = true }
end)

Net.register("DigMine", function(player)
	local no = (if usedPickaxe[player] then nil else refuseTool(player, "Pickaxe")) or refuseTool(player, "Shovel")
	if no then
		return no
	end
	hold(player, nil)
	PlayerData.get(player).unlocks.mine = true
	return { ok = true }
end)

Net.register("EnterMine", function(player)
	local no = refuse(player)
	if no then
		return no
	elseif not PlayerData.get(player).unlocks.mine then
		return Net.fail("The way in is still buried.")
	end
	local ok, message = TravelService.travel(player, MineService.WORLD, "entry")
	if not ok then
		return Net.fail(message :: string)
	elseif not Places.holds(MineService.WORLD) then
		return { ok = true, noStateChange = true } -- they are gone: arrived() there does the rest
	end
	PlayerData.get(player).unlocks.visited2 = true
	return { ok = true }
end)

-- Up at the old mine, which no ticket pays for.
local function visitAbove(player: any)
	TicketService.visit(player, MineService.FROM, #(Worlds.get(MineService.FROM) :: Worlds.World).zones)
end

-- Through the mine from the other world's place, or by portal.
local function arrived(player: any, spot: string?)
	local here, unlocks = Places.here(), PlayerData.get(player).unlocks
	if here == MineService.WORLD and not unlocks.visited2 then
		unlocks.visited2 = true
		PlayerData.markDirty(player)
	end
	local spots = here and TravelService.spots(here)
	if spot ~= "entry" or not (spots and spots.entry and unlocks.mine) then
		return
	end
	if here == MineService.FROM then
		visitAbove(player) -- before they stand in the zone
		if TravelService.put(player, spots.entry) then
			visitAbove(player) -- again: waiting for the land took some of its time
		end
	else
		TravelService.put(player, spots.entry)
	end
end

Net.register("LeaveMine", function(player)
	if not PlayerData.isLoaded(player) then
		return Net.fail("Your farm is still loading.")
	elseif not near(player, World2Layout.ENTRY_BACK) then
		return Net.fail("Walk into the mine first.")
	end
	local unlocks = PlayerData.get(player).unlocks
	if not unlocks.mine then
		-- They came by portal. On their screen its other end still lies under the rocks.
		if not AdminList.isAdmin(player) then
			return Net.fail("The other end is still buried. Dig it out from World 1 first.")
		end
		unlocks.mine = true
	end
	local ok, message = TravelService.travel(player, MineService.FROM, "entry")
	if not ok then
		return Net.fail(message :: string)
	elseif not Places.holds(MineService.FROM) then
		return { ok = true, noStateChange = true }
	end
	-- Nothing has waited since they were moved, so the valley hasn't asked for their ticket yet.
	visitAbove(player)
	return { ok = true }
end)

Net.register("LinkPortal", function(player, payload)
	local worldId = Net.check.int(payload.worldId, 0, 100)
	local world = worldId and Worlds.get(worldId)
	local spots = worldId and TravelService.spots(worldId)
	if not (world and world.unlock and spots) then
		return Net.fail("There is nothing to link there.")
	elseif not PlayerData.isLoaded(player) then
		return Net.fail("Your farm is still loading.")
	elseif not TravelService.mayVisit(player, world.id) then
		return Net.fail(world.name .. " isn't open yet.")
	elseif not near(player, spots.portal.Position) then
		return Net.fail("Walk up to the portal first.")
	end
	PlayerData.get(player).unlocks[world.unlock] = true
	return { ok = true }
end)

function MineService.start()
	TravelService.onArrive(arrived)
	Net.addStateProvider(function(player, state)
		state.unlocks = table.clone(PlayerData.get(player).unlocks)
		state.mineOpen = TravelService.mayVisit(player, MineService.WORLD)
	end)
end

return MineService
