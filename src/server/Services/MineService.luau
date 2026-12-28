-- MineService: the way into World 2. A player digs out the abandoned mine at the end of World 1
-- (World1Layout.MINE), goes down it into World 2's first zone, and links the dead portal there.
-- From then on every world portal takes them to World 2. Both steps are saved for each player
-- (PlayerData `unlocks`), and what is dug out is only gone on their own screen
-- (client/AbandonedMine.luau, client/LinkPortal.luau).
--
--   MineService.start()
--   MineService.bury(player)   forget both steps (AdminService, to try it again)
--
-- Who may do any of this is TravelService.mayVisit: everybody once World 2 is open
-- (Config/Worlds.luau), and until then only admins with their perks on.
--
-- Requests:
--   DigMine {}              the entrance is dug out. The client holds the prompt and shows it
--   EnterMine {}            down into World 2
--   LinkPortal { worldId }  the portal the player stands at in that world is theirs to use

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = ReplicatedStorage.Shared.Config
local World1Layout = require(Config.World1Layout)
local Worlds = require(Config.Worlds)

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local TravelService = require(script.Parent.TravelService)

local MineService = {}

MineService.WORLD = 2 -- where the mine leads
MineService.REACH = 40 -- studs, from where the client's prompts are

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

function MineService.bury(player: any)
	local unlocks = PlayerData.get(player).unlocks
	unlocks.mine, unlocks.world2 = nil, nil
end

Net.register("DigMine", function(player)
	local no = refuse(player)
	if no then
		return no
	end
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
	local spots = TravelService.spots(MineService.WORLD)
	local ok, message = TravelService.travel(player, MineService.WORLD, spots and spots.linkArrival)
	if not ok then
		return Net.fail(message :: string)
	end
	return { ok = true, noStateChange = true }
end)

Net.register("LinkPortal", function(player, payload)
	local worldId = Net.check.int(payload.worldId, 0, 100)
	local world = worldId and Worlds.get(worldId)
	local spots = worldId and TravelService.spots(worldId)
	if not (world and world.unlock and spots and spots.link) then
		return Net.fail("There is nothing to link there.")
	elseif not PlayerData.isLoaded(player) then
		return Net.fail("Your farm is still loading.")
	elseif not TravelService.mayVisit(player, world.id) then
		return Net.fail(world.name .. " isn't open yet.")
	elseif not near(player, spots.link.Position) then
		return Net.fail("Walk up to the portal first.")
	end
	PlayerData.get(player).unlocks[world.unlock] = true
	return { ok = true }
end)

function MineService.start()
	Net.addStateProvider(function(player, state)
		state.unlocks = table.clone(PlayerData.get(player).unlocks)
		state.mineOpen = TravelService.mayVisit(player, MineService.WORLD)
	end)
end

return MineService
