--!strict
-- The lasso: after a won chase in World 1 or 2 the animal walks along behind the
-- player on a rope, and is only claimed (into the bag, then the naming
-- screen) when they walk it back through the Zone 1 barrier to the hub.
-- They stay in that world until they take the portal home (docs/CHASE.md, "The lasso").
--
--   LeadService.start(hooks)                   once, from ChaseService.start
--   LeadService.shouldLead(player) -> bool     a catch here goes on the lasso (in a zone of World 1 or 2)
--   LeadService.isLeading(player) -> bool      one animal at a time
--   LeadService.lead(player, animal, variant, size, delay)  puts it on the lasso after `delay` s
--   LeadService.claim(player)                  bag + naming screen (also used for an instant claim)
--   LeadService.bringHome(player)              the same, on any other way out: it goes to their farm
--   LeadService.setHome(place)                 place(player, record) -> bool: puts a claimed animal in
--             their barn, false when there is no room (FarmAnimalService). Then it stays in the bag
--   LeadService.welcome(player)                puts the animals in their barn that were sent home
--             from a world in another place, once their farm is here (init.server)
--   LeadService.release(player)                lets it go: it turns wild again where it stands
--   LeadService.letGo(player) -> (ok, message?)  the player chose to (the LetGoAnimal action)
--
-- World1Service (built in the World 1 thread) is looked up by name, so either
-- can merge first: LeftZone(player, zone, "barrier") claims. On any other way out
-- (a teleport, dying, leaving the game) the animal goes home to the farm. Outside
-- World 1 (the farm world, admin spawns) a catch is claimed at once.
--
-- The rope (tag FV_Lassoed, drawn by each client from the Blender rope
-- pieces) runs from the player's hand to the animal's neck. It doesn't pull anything: the server walks the animal after the player with
-- Animals.moveTo, so its Walk / Run clips play as usual.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local Places = require(Shared:WaitForChild("Config"):WaitForChild("Places"))
local Worlds = require(Shared:WaitForChild("Config"):WaitForChild("Worlds"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local NewItems = require(Shared:WaitForChild("NewItems"))
local Valleys = require(Shared:WaitForChild("Valleys"))
local AnimalStats = require(Shared:WaitForChild("Chase"):WaitForChild("AnimalStats"))

local AnimalService = require(script.Parent.AnimalService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local LeadService = {}

LeadService.ROPE_TAG = "FV_Lassoed"

export type Hooks = {
	setLoose: (Model, Vector3, number) -> (), -- turns it wild again
	remove: (Model) -> (), -- takes it out of the world
	wary: (Model, Player) -> (), -- this player can't chase it for a while
}

type Lead = {
	player: Player,
	animal: Model,
	variant: string,
	size: number,
	running: boolean,
	roped: boolean,
}

local FOLLOW_GAP = 3.5 -- studs between the player and the animal's near end
local TICK = 0.25
local SNAP_DISTANCE = 60 -- further behind its place than this (a teleport): it appears right there

local hooks: Hooks? = nil
local leads: { [Player]: Lead } = {}
local World1: any = nil
local placeAtHome: ((any, any) -> boolean)? = nil

function LeadService.setHome(place: (any, any) -> boolean)
	placeAtHome = place
end

local function rootOf(player: Player): BasePart?
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function lengthOf(animal: Model): number
	local size = animal:GetExtentsSize()
	return math.max(size.X, size.Z)
end

-- The rope is drawn by every client (src/client/Chase/LeadRopes.luau) from
-- the Blender rope pieces, for each animal with this tag and LedBy set.
-- The chase rope (LassoBy, drawn by onlookers' Watch) comes off in the same
-- step the lead rope goes on, so every client swaps one for the other in one
-- frame. The catcher's own chase rope waits for this tag too (LeadRopes.handover).
local function chaseRopeOff(animal: Model)
	if animal.Parent then
		animal:SetAttribute("LassoBy", nil)
		animal:SetAttribute("LassoState", nil)
	end
end

local function makeRope(lead: Lead)
	chaseRopeOff(lead.animal)
	CollectionService:AddTag(lead.animal, LeadService.ROPE_TAG)
	lead.roped = true
end

local function stop(lead: Lead)
	lead.running = false
	if leads[lead.player] == lead then
		leads[lead.player] = nil
	end
	local animal = lead.animal
	chaseRopeOff(animal) -- ended before the lead rope went on
	if lead.roped then
		lead.roped = false
		CollectionService:RemoveTag(animal, LeadService.ROPE_TAG)
	end
	if animal.Parent then
		animal:SetAttribute("LedBy", nil)
	end
	lead.player:SetAttribute("LeadingAnimal", nil)
end

-- Studs a second for each stud it is behind. More for a very fast player, or the rope would
-- get longer the faster they run, up to where it is put next to them.
function LeadService.eager(playerSpeed: number): number
	return 1.4 * math.max(1, playerSpeed / 36)
end

-- Every TICK: walk (or trot) to just behind the player.
local function follow(lead: Lead)
	local animal = lead.animal
	local species = (animal:GetAttribute("Species") :: string?) or Animals.speciesOf(lead.variant)
	local walk = Animals.pace(species, "Walk", lead.size)
	local want = lengthOf(animal) / 2 + FOLLOW_GAP
	local legTarget: Vector3? = nil
	while lead.running and animal.Parent do
		local root = rootOf(lead.player)
		if root then
			local here = Animals.currentCFrame(animal).Position
			local toP = flat(root.Position - here)
			local d = toP.Magnitude
			-- Counted from its place behind the player: a giant's middle is always
			-- a long way back.
			if d > want + SNAP_DISTANCE then
				local back = flat(root.CFrame.LookVector)
				back = if back.Magnitude > 0.01 then back.Unit else Vector3.zAxis
				local at = root.Position - back * want
				animal:SetAttribute("MoveToken", ((animal:GetAttribute("MoveToken") :: number?) or 0) + 1)
				Animals.setState(animal, "Idle")
				animal:PivotTo(CFrame.lookAt(at, at + back))
				legTarget = nil
			elseif d > want + 1.5 then
				local target = root.Position - toP.Unit * want
				if not legTarget or (flat(target - legTarget)).Magnitude > 1.5 then
					local humanoid = lead.player.Character and lead.player.Character:FindFirstChildOfClass("Humanoid")
					-- It keeps up with any player; its legs go as fast as they can
					-- (Animals.MAX_CLIP_RATE).
					local theirs = humanoid and humanoid.WalkSpeed or 16
					local top = math.max(theirs * 1.15, walk)
					local speed = math.clamp((d - want) * LeadService.eager(theirs) + walk * 0.5, walk, top)
					-- Clients pick the clip that suits the speed (Animals.gaitAt).
					local gait: "Walk" | "Run" = if speed > walk * 1.6 then "Run" else "Walk"
					animal:SetAttribute("MoveToken", ((animal:GetAttribute("MoveToken") :: number?) or 0) + 1)
					animal:PivotTo(Animals.currentCFrame(animal))
					Animals.moveTo(animal, target, gait, speed)
					legTarget = target
				end
			elseif legTarget and d < want - 0.5 then
				Animals.halt(animal)
				legTarget = nil
			end
		end
		task.wait(TICK)
	end
end

function LeadService.isLeading(player: Player): boolean
	return leads[player] ~= nil
end

-- A catch goes on the lasso only in a zone of World 1 or 2, and only once the World 1
-- code that fires the barrier event is there.
function LeadService.shouldLead(player: Player): boolean
	local zone = player:GetAttribute("World1Zone")
	return World1 ~= nil and type(zone) == "number" and zone >= 1
end

function LeadService.lead(player: Player, animal: Model, variant: string, size: number, delay: number)
	local old = leads[player]
	if old then
		LeadService.bringHome(player)
	end
	local lead: Lead = { player = player, animal = animal, variant = variant, size = size, running = true, roped = false }
	leads[player] = lead
	-- Keeps clearCrowd and spawn caps off it (it is still marked Caught).
	animal:SetAttribute("LedBy", player.UserId)
	player:SetAttribute("LeadingAnimal", AnimalStats.get(variant, Animals.finishOf(animal)).cinematic.displayName)
	task.delay(delay, function()
		if leads[player] ~= lead or not animal.Parent then
			return
		end
		makeRope(lead)
		local valley = Valleys.of(player)
		Net.notify(player, string.format("Lasso on! Take it back to the %s to claim it.", if valley then valley.gate else "gate"), "info")
		follow(lead)
	end)
end

local function intoBarn(player: Player, record: any, name: string)
	local ok, placed = false, false :: any
	if placeAtHome then
		ok, placed = pcall(placeAtHome, player, record)
		if not ok then
			warn("[Farmerville] Lasso: couldn't put an animal in the barn:", placed)
		end
	end
	if ok and placed then
		Net.pushState(player)
		Net.notify(player, "Your " .. name .. " went home! It's in your barn.", "success")
	else
		NewItems.mark(PlayerData.get(player), "animal/" .. record.uid)
		Net.pushState(player)
		Net.notify(player, "Your " .. name .. " went home! It didn't fit in your barn, so it's in your inventory.", "success")
	end
end

function LeadService.welcome(player: Player)
	local data = PlayerData.get(player)
	for _, record in if data then table.clone(data.animals) else {} do
		if record.homeward then
			record.homeward = nil
			PlayerData.markDirty(player)
			intoBarn(player, record, AnimalInfo.withClass(AnimalStats.get(record.variant, record.finish).cinematic.displayName, record.size))
			Net.fireClaimed(player, record) -- they couldn't name it when it left
		end
	end
end

-- Into the bag, or with `home` into their barn if it fits, and the naming screen opens on
-- the player's screen. The lead ends first, so one animal can't be claimed twice.
function LeadService.claim(player: Player, animal: Model?, variant: string?, size: number?, home: boolean?): AnimalInfo.AnimalRecord?
	local lead = leads[player]
	if lead then
		stop(lead)
		animal, variant, size = lead.animal, lead.variant, lead.size
	end
	if not variant then
		return nil
	end
	local s = size or 1
	local finish = if animal then Animals.finishOf(animal) else nil
	local record = AnimalService.capture(player, variant, s, finish, if animal then AnimalService.released[animal] else nil)
	if record then
		local name = AnimalStats.get(variant, finish).cinematic.displayName
		name = AnimalInfo.withClass(name, s)
		if home and not Places.holds(Worlds.HOME) then
			-- Their barn is in another place. welcome() does the rest when they get there.
			record.homeward = true
			Net.notify(player, "Your " .. name .. " is on its way to your farm!", "success")
		elseif home then
			intoBarn(player, record, name)
		else
			NewItems.mark(PlayerData.get(player), "animal/" .. record.uid)
			Net.pushState(player)
			Net.notify(player, "You wrangled the " .. name .. "! It's in your inventory." .. (if lead then " The portal takes you home to your farm." else ""), "success")
		end
		if not record.homeward then
			Net.fireClaimed(player, record)
		end
	end
	if lead and animal and animal.Parent and hooks then
		if record then
			hooks.remove(animal)
		else
			-- Their data isn't loaded: don't lose it, let it go instead.
			leads[player] = lead
			LeadService.release(player)
			Net.notify(player, "Couldn't save that animal right now, so it got loose. Try again in a moment.", "error")
		end
	end
	return record
end

-- However they leave without walking out through the gate, the animal is theirs.
function LeadService.bringHome(player: Player)
	if leads[player] then
		LeadService.claim(player, nil, nil, nil, true)
	end
end

-- Lets it go: it turns back into a wild animal where it stands.
function LeadService.release(player: Player)
	local lead = leads[player]
	if not lead then
		return
	end
	stop(lead)
	local animal = lead.animal
	if animal.Parent and hooks then
		local here = Animals.currentCFrame(animal)
		-- On the ground, also when it was following somebody through the air.
		local at = Vector3.new(here.X, AnimalNav.ground(here.X, here.Z, here.Y), here.Z)
		animal:SetAttribute("MoveToken", ((animal:GetAttribute("MoveToken") :: number?) or 0) + 1)
		animal:PivotTo(here.Rotation + at)
		animal:SetAttribute("Caught", nil)
		Animals.setState(animal, "Idle")
		local brokeLoose = (if World1 then World1.brokeLoose else nil) :: any
		local centre = if type(brokeLoose) == "function" then (brokeLoose :: any)(animal, at) else nil
		hooks.setLoose(animal, centre or at, 30)
	end
end

-- The player lets it go. Their trip goes on: only leaving the zones ends that.
function LeadService.letGo(player: Player): (boolean, string?)
	local lead = leads[player]
	if not lead then
		return false, "You don't have an animal on your lasso."
	elseif not lead.roped then
		return false, "Wait until the lasso is on."
	end
	if hooks then
		hooks.wary(lead.animal, player)
	end
	local name = AnimalInfo.withClass(AnimalStats.get(lead.variant).cinematic.displayName, lead.size)
	LeadService.release(player)
	local valley = Valleys.of(player)
	local ticket = if valley and Valleys.hasTickets(valley) then "Your ticket is still good, so you can" else "You can"
	Net.notify(player, string.format("You let the %s go. %s catch another one!", name, ticket), "info")
	return true, nil
end

Net.register("LetGoAnimal", function(player)
	local ok, message = LeadService.letGo(player)
	if not ok then
		return Net.fail(message :: string)
	end
	return { ok = true, noStateChange = true }
end)

local function findService(name: string): any
	local m = script.Parent:FindFirstChild(name)
	if not m or not m:IsA("ModuleScript") then
		return nil
	end
	local ok, mod = pcall(require, m)
	if not ok then
		warn("[Farmerville] Lasso: couldn't load " .. name .. ":", mod)
		return nil
	end
	return mod
end

function LeadService.start(h: Hooks)
	hooks = h
	World1 = findService("World1Service")
	if World1 and World1.LeftZone then
		World1.LeftZone.Event:Connect(function(player: Player, _zone: any, how: string)
			if not leads[player] then
				return
			end
			if how == "barrier" then
				LeadService.claim(player)
			else
				LeadService.bringHome(player)
			end
		end)
	elseif World1 then
		warn("[Farmerville] Lasso: World1Service has no LeftZone event, so catches are claimed at once.")
		World1 = nil
	end
	local Travel: any = findService("TravelService")
	local onTravel = (if Travel then Travel.onTravel else nil) :: any
	if type(onTravel) == "function" then
		(onTravel :: any)(function(player: Player)
			LeadService.bringHome(player)
		end)
	end
	local function watch(player: Player)
		player.CharacterRemoving:Connect(function()
			LeadService.bringHome(player)
		end)
	end
	for _, p in Players:GetPlayers() do
		watch(p)
	end
	Players.PlayerAdded:Connect(watch)
	-- Leaving the game: the main script calls bringHome before it saves their data. And
	-- when the server closes, before everybody's is saved.
	PlayerData.onClosing(function()
		for player in table.clone(leads) do
			LeadService.bringHome(player)
		end
	end)
	-- An animal that is somehow destroyed while on the lasso.
	CollectionService:GetInstanceRemovedSignal(Animals.TAG):Connect(function(inst)
		for player, lead in table.clone(leads) do
			if lead.animal == inst then
				LeadService.bringHome(player)
			end
		end
	end)
end

return LeadService
