-- AdminService: the admin panel's server side. Every action checks AdminList
-- (src/server/Admins.luau) here, whatever the client sends.
--
--   AdminService.start()           after ChaseService and FarmAnimalService
--
-- PlayerState.adminPanel tells the client to show the Admin button, and
-- PlayerState.isAdmin to allow the perks, such as flying
-- (src/client/UI/AdminPanel.luau, src/client/Flight.luau).
--
-- Requests, admins only:
--   AdminSpawnAnimals {}  100 wild animals around you
--   AdminSpawnSized { class, finish? }  one random animal in front of you: "Normal", "Big",
--                         "Huge" or "Gigantic" (AnimalInfo.SIZE_CLASSES), and "Gold" or
--                         "Diamond" (Config/Finishes.luau): only
--                         kinds whose look is imported, each once before any repeats
--   AdminSpawnExact { variant, size, finish?, count? }  exactly this animal ("Horse_Bay") at
--                         exactly this size (1 to AnimalInfo.MAX_SPAWN_SIZE), 1 to
--                         MAX_EXACT at once, in front of you
--   AdminClearAnimals {}  removes the ones spawned in any of these ways
--   AdminVisit { userId } puts you beside that player, in whichever world they are
--   AdminBring { userId } puts that player beside you. Not in the middle of a chase or training,
--                         nor in a world that isn't open to them. An animal on their lasso, or one
--                         they ride, goes home as with any teleport, and a ticket they lose their
--                         trip on comes back
--   AdminSetCoins { coins, add? }  exactly that many coins for you, or with add that many more
--   AdminGiveItem { kind, id, count }  that many of any item, unopened crate or animal product, or
--                         any tier of your bucket, well, lasso or boots in place of the one you have
--                         (Config/AdminGifts.luau)
--   AdminLevelUp {}       one level up in Speed and Strength, up to your limit
--   AdminFindLevels { userId } or { name }  somebody's levels and how high they can go, also of a
--                         player who isn't here (AdminLevels)
--   AdminSetLevels { userId, speed, strength }  exactly those levels for that player, or for you
--   AdminReadyAnimals {}  every animal on your farm is ready to collect from
--   AdminClearIndex {}    shows you an empty animal index (your animals stay)
--   AdminFillIndex {}     shows you an index with every animal caught at every size.
--                         Both only last while your perks are on: your real index is
--                         kept, still counts your catches, and is back with them off
--   AdminMaxLand {}       your farm's land at its full size, for free
--   AdminReplayTutorial {}  the tutorial from its first step again
--   AdminBuryMine {}      the way into World 2 as for a new player: the mine is buried
--                         again and the portal in World 2 isn't linked
--   AdminRestart { everywhere }  this server restarts, or every server that is as old or
--                         older, and everyone comes back on the newest version (RestartService)
--   AdminAnnounce { text, everywhere }  shows your message to everyone in this server, or in
--                         every server (AnnounceService)
--   AdminMapMove { thing, cframe }, AdminMapDelete { thing }, AdminMapReset { thing }, AdminMapAdd { asset, cframe },
--   AdminMapBringBack {}, AdminMapUndo {}, AdminMapDiscard {}, AdminMapSave {}
--                         moving the map's pieces in the game (src/server/LiveMap.luau). What isn't
--                         saved yet is saved when you leave or turn your perks off
--   AdminListSaves {}     your saves: which there are, what is in them and which one you play
--   AdminUseSave { slot, fresh? }  keeps the farm you play as it is and joins you again in save
--                         `slot`, a new farm if that is empty. fresh: throws away what is in it
--                         first, never for save 1 (PlayerData.useSave)
--   AdminMatchStats { on }  whether chases use the animal's stats for yours. Sets
--                         your Player attribute MatchAnimalStats; off to start
--   AdminSetBattles { on }  whether walking up to animals starts a chase for you.
--                         Off sets your Player attribute BattlesOff, which the
--                         chase reads; it lasts until you turn it on or leave
--   AdminSetPerks { on }  off, as at the start of every visit: the game treats you
--                         as a regular player and refuses every request above.
--                         Turning it off also ends the two switches above. What
--                         you already got (coins, land, tiers, a zone you are in)
--                         stays
--
-- Characters are moved by their own client, so hiding the button can't stop a
-- cheater from flying. The server therefore watches everyone who isn't an
-- admin, and puts anybody who hangs in the air back on the ground. A rider is put down
-- together with their animal and isn't told off: it is rarely their doing.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local AnimalIndex = require(ReplicatedStorage.Shared.AnimalIndex)
local AnimalInfo = require(ReplicatedStorage.Shared.AnimalInfo)
local AnimalNav = require(ReplicatedStorage.Shared.AnimalNav)
local Animals = require(ReplicatedStorage.Shared.Animals)
local NewItems = require(ReplicatedStorage.Shared.NewItems)
local AdminGifts = require(ReplicatedStorage.Shared.Config.AdminGifts)
local FinishLook = require(ReplicatedStorage.Shared.FinishLook)
local Ground = require(ReplicatedStorage.Shared.Util.Ground)
local Sitting = require(ReplicatedStorage.Shared.Util.Sitting)
local Trading = require(ReplicatedStorage.Shared.Config.Trading)
local TrainingConfig = require(ReplicatedStorage.Shared.Training.Config)
local Finishes = require(ReplicatedStorage.Shared.Config.Finishes)
local LiveMap = require(script.Parent.Parent.LiveMap)
local AdminLevels = require(script.Parent.AdminLevels)
local AdminList = require(script.Parent.AdminList)
local AnnounceService = require(script.Parent.AnnounceService)
local ChaseService = require(script.Parent.ChaseService)
local FarmAnimalService = require(script.Parent.FarmAnimalService)
local LeadService = require(script.Parent.LeadService)
local LevelService = require(script.Parent.LevelService)
local MineService = require(script.Parent.MineService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)
local PlotService = require(script.Parent.PlotService)
local RestartService = require(script.Parent.RestartService)
local RideService = require(script.Parent.RideService)
local TicketService = require(script.Parent.TicketService)
local TravelService = require(script.Parent.TravelService)
local Valleys = require(ReplicatedStorage.Shared.Valleys)
local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)
local TutorialService = require(script.Parent.TutorialService)
local UpgradeService = require(script.Parent.UpgradeService)

local AdminService = {}

AdminService.SPAWN_COUNT = 100
AdminService.MAX_SPAWNED = 300 -- at once, so repeated presses can't stall the server
AdminService.MAX_EXACT = 10 -- of one animal at once

local WATCH_INTERVAL = 0.5
local GROUND_REACH = 14 -- studs below the character that count as standing or jumping
local WALKING_HIP = 3 -- HipHeight of the tallest avatars on foot, about
local MAX_AIR_TIME = 4 -- seconds; a real fall from 500 studs takes about 2.3
local FIND_GROUND = 5000

-------------------------------------------------------------------------------
-- Requests
-------------------------------------------------------------------------------
local function register(action: string, handler: (any, any) -> any)
	Net.register(action, function(player, payload)
		if not AdminList.isAdmin(player) then
			return Net.fail("Admins only.")
		end
		return handler(player, payload)
	end)
end

local function rootOf(player: any): BasePart?
	local character = player.Character
	return character and character:FindFirstChild("HumanoidRootPart")
end

local function tooMany()
	return Net.fail(string.format("There are already %d spawned animals. Clear them first.", AdminService.MAX_SPAWNED))
end

local function spawnAnimals(player: any)
	local root = rootOf(player)
	if not root then
		return Net.fail("No character.")
	end
	local count = math.min(AdminService.SPAWN_COUNT, AdminService.MAX_SPAWNED - ChaseService.crowdSize())
	if count <= 0 then
		return tooMany()
	end
	local spawning = ChaseService.spawnCrowd(root.Position, count)
	if spawning == 0 then
		return Net.fail("No animals imported yet (see docs/ANIMALS.md).")
	end
	return { ok = true, noStateChange = true, count = spawning }
end

-- Which kinds each finish has still to show, so that every kind comes once, in random
-- order, before any comes again. A random pick alone often gives the same one three times.
local toShow: { [string]: { string } } = {}
local lastShown: { [string]: string } = {}

local function nextKind(finish: string): string?
	local colours: { [string]: { string } } = {}
	local bodies = {}
	for _, m in Animals.list() do
		if FinishLook.has(m.Name, finish) then
			local body = AnimalInfo.bodyOf(m.Name)
			if not colours[body] then
				colours[body] = {}
				table.insert(bodies, body)
			end
			table.insert(colours[body], m.Name)
		end
	end
	if #bodies == 0 then
		return nil
	end
	local deck = toShow[finish]
	if not deck or #deck == 0 then
		deck = bodies
		Random.new():Shuffle(deck)
		if #deck > 1 and deck[#deck] == lastShown[finish] then
			deck[1], deck[#deck] = deck[#deck], deck[1]
		end
		toShow[finish] = deck
	end
	local body = table.remove(deck) :: string
	lastShown[finish] = body
	local names = colours[body]
	return if names then names[math.random(#names)] else nextKind(finish)
end

local function spawnSized(player: any, payload: any)
	local class = Net.check.string(payload.class)
	local size = class and AnimalInfo.rollSizeIn(class, Random.new())
	local finish = Finishes.clean(payload.finish)
	if not size or finish ~= payload.finish then
		return Net.fail("Bad request.")
	end
	-- A gold or diamond one is of a kind whose look is imported.
	local variant: string? = nil
	if finish then
		variant = nextKind(finish)
		if not variant then
			return Net.fail("No animal has a " .. string.lower(finish) .. " look yet.")
		end
	end
	local root = rootOf(player)
	if not root then
		return Net.fail("No character.")
	end
	if ChaseService.crowdSize() >= AdminService.MAX_SPAWNED then
		return tooMany()
	end
	local model = ChaseService.spawnSized(root.Position, root.CFrame.LookVector, size, finish, variant)
	if not model then
		if #Animals.list() == 0 then
			return Net.fail("No animals imported yet (see docs/ANIMALS.md).")
		end
		return Net.fail("There's no room for one that big around here. Clear the animals, or go somewhere more open.")
	end
	local offset = model:GetPivot().Position - root.Position
	return {
		ok = true,
		noStateChange = true,
		label = AnimalInfo.label(model.Name, size, finish),
		size = size,
		distance = math.round(Vector3.new(offset.X, 0, offset.Z).Magnitude),
	}
end

local function isImported(variant: string): boolean
	for _, model in Animals.list() do
		if model.Name == variant then
			return true
		end
	end
	return false
end

local function spawnExact(player: any, payload: any)
	local variant = Net.check.string(payload.variant)
	local size = payload.size
	local finish = Finishes.clean(payload.finish)
	local count = if payload.count == nil then 1 else Net.check.int(payload.count, 1, AdminService.MAX_EXACT)
	if not variant or not Net.check.finite(size) or finish ~= payload.finish or not count then
		return Net.fail("Bad request.")
	end
	size = math.round(size * 100) / 100
	if size < 1 or size > AnimalInfo.MAX_SPAWN_SIZE then
		return Net.fail(string.format("Choose a size from 1 to %d.", AnimalInfo.MAX_SPAWN_SIZE))
	end
	if not isImported(variant) then
		return Net.fail("That animal isn't in the game yet.")
	end
	if finish and not FinishLook.has(variant, finish) then
		return Net.fail(string.format("%s doesn't have a %s look yet.", AnimalInfo.label(variant), string.lower(finish)))
	end
	local made, distance = 0, 0
	for i = 1, count do
		local root = rootOf(player) -- they may walk on, or leave, in between
		if not root then
			break
		end
		if ChaseService.crowdSize() >= AdminService.MAX_SPAWNED then
			if made == 0 then
				return tooMany()
			end
			break
		end
		local model = ChaseService.spawnSized(root.Position, root.CFrame.LookVector, size, finish, variant)
		if not model then
			break
		end
		made += 1
		if made == 1 then
			local offset = model:GetPivot().Position - root.Position
			distance = math.round(Vector3.new(offset.X, 0, offset.Z).Magnitude)
		end
		if i % 4 == 0 then
			task.wait()
		end
	end
	if made == 0 then
		return Net.fail(if rootOf(player) then "There's no room for one that big around here. Clear the animals, or go somewhere more open." else "No character.")
	end
	return {
		ok = true,
		noStateChange = true,
		label = AnimalInfo.label(variant, size, finish),
		size = size,
		count = made,
		distance = distance,
	}
end

local function clearAnimals()
	return { ok = true, noStateChange = true, count = ChaseService.clearCrowd() }
end

local function levelUp(player: any)
	local speed = LevelService.skipLevels(player, "speed", 1)
	local strength = LevelService.skipLevels(player, "strength", 1)
	return { ok = true, speed = speed.level, strength = strength.level }
end

local function setCoins(player: any, payload: any)
	local coins = Net.check.int(payload.coins, 0, AdminGifts.MAX_COINS)
	if not coins or (payload.add ~= nil and type(payload.add) ~= "boolean") then
		return Net.fail("Bad request.")
	end
	local data = PlayerData.get(player)
	data.coins = if payload.add then math.min(data.coins + coins, math.max(data.coins, AdminGifts.MAX_COINS)) else coins
	return { ok = true, coins = data.coins }
end

local function giveItem(player: any, payload: any)
	local kind, id = Net.check.string(payload.kind), Net.check.string(payload.id)
	local count = Net.check.int(payload.count, 1, AdminGifts.MAX_COUNT)
	local name = kind and id and AdminGifts.label(kind, id)
	if not kind or not id or not count or not name then
		return Net.fail("Bad request.")
	end
	local data = PlayerData.get(player)
	if kind == "gear" then
		local line, tier = AdminGifts.gear(id)
		UpgradeService.setTier(player, line :: any, tier)
		count = 1
	else
		local pile = if kind == "item" then data.inventory elseif kind == "crate" then data.crates else data.goods
		pile[id] = (pile[id] or 0) + count
		NewItems.mark(data, kind .. "/" .. id)
		if kind == "good" then
			data.goodsAt[id] = os.time()
		end
	end
	return { ok = true, name = name, count = count }
end

AdminService._give = giveItem -- for tests

local function readyAnimals(player: any)
	return { ok = true, noStateChange = true, count = FarmAnimalService.readyAll(player) }
end

local function clearIndex(player: any)
	local data = PlayerData.get(player)
	data.indexAdmin = {}
	data.newIndex = {}
	return { ok = true }
end

local function fillIndex(player: any)
	local variants = {}
	for _, model in Animals.list() do
		table.insert(variants, model.Name)
	end
	if #variants == 0 then
		return Net.fail("No animals imported yet (see docs/ANIMALS.md).")
	end
	local filled = {}
	AnimalIndex.fill(filled, variants)
	local data = PlayerData.get(player)
	data.indexAdmin = filled
	data.newIndex = {}
	return { ok = true, count = #variants }
end

local function setBattles(player: any, payload: any)
	if type(payload.on) ~= "boolean" then
		return Net.fail("Bad request.")
	end
	player:SetAttribute("BattlesOff", if payload.on then nil else true)
	return { ok = true, noStateChange = true }
end

local function setMatchStats(player: any, payload: any)
	if type(payload.on) ~= "boolean" then
		return Net.fail("Bad request.")
	end
	player:SetAttribute("MatchAnimalStats", if payload.on then true else nil)
	return { ok = true, noStateChange = true }
end

-- Registered without the perks check below, or nobody could turn them on again.
local function setPerks(player: any, payload: any)
	if not AdminList.isListed(player) then
		return Net.fail("Admins only.")
	end
	if type(payload.on) ~= "boolean" then
		return Net.fail("Bad request.")
	end
	player:SetAttribute(AdminList.PERKS_ON, if payload.on then true else nil)
	if not payload.on then
		player:SetAttribute("BattlesOff", nil)
		player:SetAttribute("MatchAnimalStats", nil)
		task.spawn(LiveMap.leave, player)
	end
	TicketService.load(player) -- which zone barriers are open for them
	return { ok = true }
end

local function maxLand(player: any)
	local size, err = PlotService.maxLand(player)
	if not size then
		return Net.fail(err or "That didn't work.")
	end
	return { ok = true, size = size }
end

local function replayTutorial(player: any)
	TutorialService.replay(player)
	return { ok = true }
end

local function buryMine(player: any)
	MineService.bury(player)
	return { ok = true }
end

-------------------------------------------------------------------------------
-- The map
-------------------------------------------------------------------------------
local function mapMove(player: any, payload: any)
	local to = Net.check.cframe(payload.cframe)
	return if to then LiveMap.move(player, payload.thing, to) else Net.fail("Bad request.")
end

local function mapAdd(player: any, payload: any)
	local to = Net.check.cframe(payload.cframe)
	return if to then LiveMap.add(player, payload.asset, to) else Net.fail("Bad request.")
end

local function mapDelete(player: any, payload: any)
	return LiveMap.delete(player, payload.thing)
end

local function mapReset(player: any, payload: any)
	return LiveMap.reset(player, payload.thing)
end

local function mapBringBack(player: any)
	local root = rootOf(player)
	return if root then LiveMap.bringBack(player, root.Position) else Net.fail("No character.")
end

-------------------------------------------------------------------------------
-- Saves
-------------------------------------------------------------------------------
local function listSaves(player: any)
	if not PlayerData.keepsSaves() then
		return Net.fail("Nothing is saved here, so there are no other saves.")
	end
	local saves, current = PlayerData.listSaves(player)
	if not saves then
		return Net.fail("Your saves couldn't be read. Try again in a moment.")
	end
	return { ok = true, noStateChange = true, saves = saves, current = current }
end

local function useSave(player: any, payload: any)
	local slot = Net.check.int(payload.slot, 1, PlayerData.SAVES)
	if not slot or (payload.fresh ~= nil and type(payload.fresh) ~= "boolean") then
		return Net.fail("Bad request.")
	elseif player:GetAttribute("MovingOn") then
		return Net.fail("You're already on your way.")
	elseif player:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true then
		return Net.fail("Finish your training first!")
	elseif player:GetAttribute(Trading.ATTRIBUTE) then
		return Net.fail("Finish your trade first.")
	end
	local blocked = TravelService.blocked(player)
	if blocked then
		return Net.fail(blocked)
	end
	LeadService.bringHome(player) -- the animal on their lasso belongs to the farm they leave
	player:SetAttribute("MovingOn", true) -- covers their screen
	local why = PlayerData.useSave(player, slot, payload.fresh == true)
	if why then
		player:SetAttribute("MovingOn", nil)
		return Net.fail(why)
	end
	task.spawn(RestartService.rejoin, player, string.format("Save %d is ready. Join again to play it!", slot))
	return { ok = true, noStateChange = true }
end

-------------------------------------------------------------------------------
-- To another player
-------------------------------------------------------------------------------
local BESIDE = 5 -- studs from them, more when they ride
local STEP = 6 -- how much higher or lower the ground there may be

-- Solid things only, without the players and what they ride.
local function solid(): RaycastParams
	local ignore: { Instance } = {}
	for _, other in Players:GetPlayers() do
		if other.Character then
			table.insert(ignore, other.Character)
		end
		local animal = RideService.animalOf(other)
		if animal then
			table.insert(ignore, animal)
		end
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true
	params.IgnoreWater = true
	return params
end

-- Where to stand beside them, on whatever is under them (a loft, a cave, the grass under
-- someone who flies), and facing them. Cast from where they are, because from above a ray
-- would stop on the roof.
local function besidePlayer(other: any, character: Model): CFrame
	local root = rootOf(other) :: BasePart
	local from = root.Position
	local params = solid()
	local down = Vector3.new(0, -FIND_GROUND, 0)
	local under = Workspace:Raycast(from, down, params)
	local floor = if under then under.Position else from - Vector3.new(0, Ground.feetToPivot(other.Character), 0)
	local look = root.CFrame.LookVector
	local ahead = Vector3.new(look.X, 0, look.Z)
	ahead = if ahead.Magnitude > 1e-3 then ahead.Unit else Vector3.new(0, 0, -1)
	local animal = RideService.animalOf(other)
	local away = BESIDE + (if animal then AnimalNav.body(animal).side else 0)
	local chest = floor + Vector3.new(0, 3, 0)
	local spot = floor
	for _, turn in { 90, -90, 180, 0 } do
		local way = CFrame.Angles(0, math.rad(turn), 0):VectorToWorldSpace(ahead) * away
		if not Workspace:Spherecast(chest, 1, way, params) then
			local ground = Workspace:Raycast(chest + way, Vector3.new(0, -3 - STEP, 0), params)
			if ground then
				spot = ground.Position
				break
			end
		end
	end
	local at = spot + Vector3.new(0, Ground.feetToPivot(character), 0)
	local toThem = Vector3.new(from.X - at.X, 0, from.Z - at.Z)
	return CFrame.lookAt(at, at + (if toThem.Magnitude > 0.1 then toThem else ahead))
end

local function standing(player: any): Model?
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	return if character and character.Parent and rootOf(player) and humanoid and humanoid.Health > 0 then character else nil
end

-- The other player of a request, or why the admin can't go to them or bring them now.
local function otherOf(player: any, payload: any): (any, string?)
	local other: any = nil
	for _, one in Players:GetPlayers() do
		if one.UserId == payload.userId then
			other = one
		end
	end
	if not other then
		return nil, "They have left the game."
	elseif other == player then
		return nil, "That's you."
	elseif not standing(other) then
		return nil, other.DisplayName .. " isn't on their feet right now. Try again in a moment."
	elseif player:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true then
		return nil, "Finish your training first!"
	end
	return other, TravelService.blocked(player)
end

local function putBeside(character: Model, other: any)
	local humanoid = character:FindFirstChildOfClass("Humanoid") :: Humanoid
	Sitting.standUp(humanoid)
	character:PivotTo(besidePlayer(other, character))
	local root = character:FindFirstChild("HumanoidRootPart") :: BasePart
	root.AssemblyLinearVelocity = Vector3.zero
end

local function visit(player: any, payload: any)
	local other, why = otherOf(player, payload)
	if why then
		return Net.fail(why)
	end
	local ok, message = TravelService.loadAhead(player, (rootOf(other) :: BasePart).Position)
	if not ok then
		return Net.fail(message or "You can't travel right now.")
	end
	-- That took a while: they may have moved on, died or left, or this admin may have
	-- turned their perks off.
	if not AdminList.isAdmin(player) then
		return Net.fail("Admins only.")
	elseif not other.Parent or not standing(other) then
		return Net.fail(other.DisplayName .. " is no longer there.")
	end
	-- First, because it takes the admin off an animal, which moves them.
	TravelService.leaving(player, TravelService.worldOf(other))
	local character = standing(player)
	if not character then
		return Net.fail("You can't travel right now.")
	end
	putBeside(character, other)
	return { ok = true, noStateChange = true, name = other.DisplayName }
end

local BROUGHT = "BroughtTo" -- Player attribute while they are brought: their screen is covered (client Loading)
local COVER = 0.5 -- seconds that takes

-- Why `other` can't be brought to the admin now.
local function cantBring(player: any, other: any): string?
	local name = other.DisplayName
	if not standing(other) then
		return name .. " isn't on their feet right now. Try again in a moment."
	elseif not PlayerData.get(other) then
		return name .. "'s farm is still loading. Try again in a moment."
	elseif other:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true then
		return name .. " is training. Try again when they're done."
	elseif TravelService.blocked(other) then
		return name .. " is in the middle of a chase. Try again when it's over."
	end
	local root = standing(player) and rootOf(player)
	if not root then
		return "You can't do that right now."
	end
	local world = TravelService.worldOf(player)
	if world ~= Worlds.HOME and not TravelService.mayVisit(other, world) then
		return (Worlds.get(world) :: Worlds.World).name .. " isn't open yet, so only admins can be here."
	elseif not Workspace:Raycast(root.Position, Vector3.new(0, -FIND_GROUND, 0), solid()) then
		return "There's no ground under you for them to stand on."
	end
	return nil
end

local function bringNow(player: any, other: any): any
	task.wait(COVER)
	if not other.Parent then
		return Net.fail(other.DisplayName .. " has left the game.")
	end
	local why = cantBring(player, other)
	if why then
		return Net.fail(why)
	end
	if not TravelService.loadAhead(other, (rootOf(player) :: BasePart).Position) then
		return Net.fail(other.DisplayName .. " can't be moved right now. Try again in a moment.")
	end
	-- That took a while, so everything is asked again.
	if not AdminList.isAdmin(player) then
		return Net.fail("Admins only.")
	elseif not other.Parent then
		return Net.fail(other.DisplayName .. " has left the game.")
	end
	why = TravelService.blocked(player) or cantBring(player, other)
	if why then
		return Net.fail(why)
	end
	-- Being brought costs no ticket, and nobody loses one over it.
	TicketService.brought(other, Valleys.zoneAt((rootOf(player) :: BasePart).Position))
	TravelService.leaving(other, TravelService.worldOf(player))
	local character = standing(other)
	if not character then
		return Net.fail(other.DisplayName .. " can't be moved right now. Try again in a moment.")
	end
	putBeside(character, player)
	Net.notify(other, player.DisplayName .. " brought you to them.", "info")
	return { ok = true, noStateChange = true, name = other.DisplayName }
end

local function bring(player: any, payload: any)
	local other, why = otherOf(player, payload)
	why = why or cantBring(player, other)
	if why then
		return Net.fail(why)
	elseif other:GetAttribute(BROUGHT) then
		return Net.fail(other.DisplayName .. " is already on their way.")
	end
	other:SetAttribute(BROUGHT, player.DisplayName)
	local ok, result = pcall(bringNow, player, other)
	other:SetAttribute(BROUGHT, nil) -- whatever happened, or their screen stays covered
	if not ok then
		error(result, 0)
	end
	return result
end

-------------------------------------------------------------------------------
-- No flying for anyone else
-------------------------------------------------------------------------------
local airborneSince: { [any]: number } = {}

local function castParams(character: Model): RaycastParams
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { character }
	params.RespectCanCollide = true
	params.IgnoreWater = false
	return params
end

local function watch(player: Player, now: number)
	local character = player.Character
	local root = rootOf(player)
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if
		AdminList.isAdmin(player)
		or not character
		or not root
		or not humanoid
		or humanoid.Health <= 0
		or humanoid.SeatPart
		or RideService.isGuest(player) -- they go where their rider goes
		or root.Anchored
	then
		airborneSince[player] = nil
		return
	end
	local params = castParams(character)
	-- On a tall animal the server itself holds them up (RideService).
	local reach = GROUND_REACH + math.max(0, humanoid.HipHeight - WALKING_HIP)
	if Workspace:Blockcast(CFrame.new(root.Position), Vector3.new(4, 1, 4), Vector3.new(0, -reach, 0), params) then
		airborneSince[player] = nil
		return
	end
	local since = airborneSince[player]
	if not since then
		airborneSince[player] = now
		return
	end
	if now - since < MAX_AIR_TIME then
		return
	end
	airborneSince[player] = nil
	local ground = Workspace:Raycast(root.Position, Vector3.new(0, -FIND_GROUND, 0), params)
	if ground and RideService.animalOf(player) then
		-- As high as the animal is. Lower down, its body would be pushed through the ground.
		RideService.putDown(player, ground.Position)
		return
	elseif ground then
		character:PivotTo(root.CFrame.Rotation + ground.Position + Vector3.new(0, 4, 0))
		root.AssemblyLinearVelocity = Vector3.zero
	else
		player:LoadCharacter() -- out over nothing: back to the spawn
	end
	Net.notify(player, "Only admins can fly.", "error")
end
AdminService._watch = watch -- for tests

local function restart(_player: Player, payload: any)
	if type(payload.everywhere) ~= "boolean" then
		return Net.fail("Bad request.")
	end
	return RestartService.ask(payload.everywhere)
end

local function announce(player: Player, payload: any)
	return AnnounceService.ask(player, payload.text, payload.everywhere)
end

function AdminService.start()
	register("AdminSpawnAnimals", spawnAnimals)
	register("AdminSpawnSized", spawnSized)
	register("AdminSpawnExact", spawnExact)
	register("AdminVisit", visit)
	register("AdminBring", bring)
	register("AdminClearAnimals", clearAnimals)
	register("AdminSetCoins", setCoins)
	register("AdminGiveItem", giveItem)
	register("AdminLevelUp", levelUp)
	register("AdminFindLevels", AdminLevels.find)
	register("AdminSetLevels", AdminLevels.set)
	register("AdminReadyAnimals", readyAnimals)
	register("AdminClearIndex", clearIndex)
	register("AdminFillIndex", fillIndex)
	register("AdminSetBattles", setBattles)
	register("AdminMatchStats", setMatchStats)
	Net.register("AdminSetPerks", setPerks)
	register("AdminMaxLand", maxLand)
	register("AdminReplayTutorial", replayTutorial)
	register("AdminBuryMine", buryMine)
	register("AdminRestart", restart)
	register("AdminAnnounce", announce)
	register("AdminMapMove", mapMove)
	register("AdminMapAdd", mapAdd)
	register("AdminMapDelete", mapDelete)
	register("AdminMapReset", mapReset)
	register("AdminMapBringBack", mapBringBack)
	register("AdminMapUndo", LiveMap.undo)
	register("AdminMapDiscard", LiveMap.discard)
	register("AdminMapSave", LiveMap.save)
	register("AdminListSaves", listSaves)
	register("AdminUseSave", useSave)
	Net.addStateProvider(function(player, state)
		state.isAdmin = AdminList.isAdmin(player)
		state.adminPanel = AdminList.isListed(player)
	end)
	Players.PlayerRemoving:Connect(function(player)
		airborneSince[player] = nil
	end)
	task.spawn(function()
		while true do
			task.wait(WATCH_INTERVAL)
			local now = os.clock()
			for _, player in Players:GetPlayers() do
				local ok, err = pcall(watch, player, now)
				if not ok then
					warn("[AdminService] flight check failed:", err)
				end
			end
		end
	end)
end

return AdminService
