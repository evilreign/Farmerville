--!strict
-- World 1 and World 2 while the game runs: who is in a hub or in which zone, tickets at
-- the barriers, and the wild animals of the two valleys (docs/WORLD1.md, docs/WORLD2.md).
-- Zones are counted on through the worlds (Shared/Valleys.luau): 1 to 9 are World 1's and
-- 10 to 18 World 2's.
--
--   World1Service.start()               after ChaseService.start()
--   World1Service.EnteredZone           BindableEvent (player, zone), also between zones
--   World1Service.LeftZone              BindableEvent (player, zone, how): the trip is
--             over. Not fired when walking from one zone into another.
--       how = "barrier": walked back through the first barrier into the hub
--             (this is when a led animal is claimed)
--       how = "other": teleported, died, flew out or left the game
--   World1Service.zoneOf(player)        0 in a hub, 1 to 18 in a zone, nil elsewhere
--   World1Service.setTicketGate(spend)  spend(player, zone) -> (ok, message?).
--       Called each time a player crosses into a deeper zone; it takes a ticket,
--       lets them through on the one they used, or refuses. Without a gate the
--       zones are free to enter. Going back towards the hub is always free.
--       While a world isn't open, only admins get through its gates.
--
-- The Player attribute World1Zone mirrors zoneOf for clients, in both worlds, and ValleyWorld
-- says which of the two it is.
--
-- Animals: at most MAX_ANIMALS live in each zone, of the species that
-- Animals.ZONES gives it, the weakest in Zone 1. A zone it has no species for
-- stays empty. New ones walk out of a tunnel at random
-- intervals. One that has been there a good while walks back into a tunnel and
-- only then despawns, so there is always someone new on the way. It can still
-- be chased on its way there. Animals spawned by other code (the admin panel)
-- aren't counted, but they leave the same way.
--
-- A world that players have to find first (Worlds `unlock`) gets the animals of a zone when
-- the first player comes near it: on many servers nobody ever does.
--
-- Now and then one is gold or diamond (Config/Finishes.luau). It stays longer. Nobody is
-- told: players find it by looking.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local AnimalHerd = require(Shared:WaitForChild("AnimalHerd"))
local Finishes = require(Shared:WaitForChild("Config"):WaitForChild("Finishes"))
local FinishLook = require(Shared:WaitForChild("FinishLook"))
local Trails = require(Shared:WaitForChild("Trails"))
local Valleys = require(Shared:WaitForChild("Valleys"))
local WildOdds = require(Shared:WaitForChild("WildOdds"))
local Worlds = require(Shared:WaitForChild("Config"):WaitForChild("Worlds"))

local ChaseService = require(script.Parent.ChaseService)
local Net = require(script.Parent.Net)
local TravelService = require(script.Parent.TravelService)

local World1Service = {}

World1Service.EnteredZone = Instance.new("BindableEvent")
World1Service.LeftZone = Instance.new("BindableEvent")

World1Service.MAX_ANIMALS = 16 -- in each zone
local START_ANIMALS = 9 -- in each zone, already grazing when the server starts
local SPAWN_EVERY = NumberRange.new(5, 16) -- seconds between animals coming out
local STAY = NumberRange.new(240, 480) -- seconds before one thinks of leaving
local TRY_AGAIN = NumberRange.new(30, 60) -- seconds, if it was stopped on its way out
local COMPANY = 22 -- it doesn't set off with a player this close, who may be after it
local ROAM = 36 -- how far it wanders round its spot
local LONGEST_WALK_OUT = 11 -- seconds; slower animals trot out instead
local LONGEST_WAIT_INSIDE = 12 -- seconds one waits in the tunnel while others stand in front of it
local LONGEST_WALK_HOME = 40 -- the same for the way back to a tunnel

type Resident = { model: Model, zone: number, leaveAt: number, busy: boolean, resting: boolean, leaving: boolean, tries: number }
local residents: { Resident } = {}
local rngRest = Random.new()
local lastTunnel: { [number]: number } = {}
local started = false

-------------------------------------------------------------------------------
-- Players and the barrier
-------------------------------------------------------------------------------
-- awayUntil: just teleported out of a valley, awayFrom. For a moment after that the server can
-- still get old positions from the player's own computer, back in the zone they left.
-- Those must not count as walking in, or they would cost a ticket or turn them back.
type Presence = { zone: number?, last: Vector3?, character: Model?, valley: Valleys.Valley?, awayUntil: number?, awayFrom: number? }
local AWAY_TIME = 5 -- seconds
local presence: { [Player]: Presence } = {}
local spendTicket: ((Player, number) -> (boolean, string?))? = nil

function World1Service.zoneOf(player: Player): number?
	local p = presence[player]
	return p and p.zone
end

local ticketed: { [Instance]: boolean } = {}

-- Lets the clients know that a barrier wants a ticket.
local function markBarriers()
	for _, valley in Valleys.LIST do
		for _, barrier in CollectionService:GetTagged(valley.barrier) do
			if not ticketed[barrier] then
				ticketed[barrier] = true
				barrier:SetAttribute("NeedsTicket", true)
			end
		end
	end
end

function World1Service.setTicketGate(spend: (Player, number) -> (boolean, string?))
	spendTicket = spend
	markBarriers()
end

local function setZone(player: Player, p: Presence, zone: number?, valley: Valleys.Valley?)
	p.zone = zone
	p.valley = valley
	player:SetAttribute(Valleys.ATTRIBUTE, valley and valley.world)
	player:SetAttribute("World1Zone", zone)
end

-- Whether a player may go on into this zone. Message: what it cost or why not.
local function admit(player: Player, valley: Valleys.Valley, zone: number): (boolean, string?)
	local world = Worlds.get(valley.world)
	if not (world and world.open) and not TravelService.mayVisit(player, valley.world) then
		return false, "This zone isn't open yet."
	elseif spendTicket then
		return spendTicket(player, zone)
	end
	return true, nil
end

-- Back in front of the barrier they tried to pass: the one after `from`, by the valley's own count.
local function turnBack(character: Model, root: BasePart, valley: Valleys.Valley, from: number)
	local Layout = valley.layout
	local here = Layout.toLocal(root.Position)
	local half = Layout.BARRIER_WIDTH / 2 - 3
	local to = Layout.toWorld(math.clamp(here.X, -half, half), root.Position.Y, Layout.ZONES[from + 1].top + 5)
	root.AssemblyLinearVelocity = Vector3.zero
	character:PivotTo(CFrame.new(to) * character:GetPivot().Rotation)
end

local STEP_LIMIT = 30 -- studs between two looks: further than this is a teleport

local function track(player: Player, p: Presence)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local alive = character ~= nil and root ~= nil and root:IsA("BasePart") and humanoid ~= nil and humanoid.Health > 0
	local position = if alive then (root :: BasePart).Position else nil
	local valley = position and Valleys.at(position)
	local now = position and Valleys.zoneAt(position)
	if p.awayUntil then
		if os.clock() > p.awayUntil or p.character ~= character then
			p.awayUntil = nil
		elseif valley and valley.world == p.awayFrom then
			valley, now = nil, nil
		end
	end
	if p.zone and p.valley ~= valley then
		-- Out of the valley they were in. Into the other one, they start there from nothing.
		local zone = p.zone
		setZone(player, p, nil, nil)
		if zone > 0 then
			World1Service.LeftZone:Fire(player, zone, "other")
		end
	end
	local before = p.zone
	local jumped = not position or not p.last or p.character ~= character or (position - p.last).Magnitude > STEP_LIMIT
	p.last = position
	p.character = character
	if now == before then
		return
	end
	if before and before > 0 and now and now > 0 and now < before then
		setZone(player, p, now, valley) -- back towards the hub, on the same ticket
		World1Service.EnteredZone:Fire(player, now)
	elseif before and before > 0 and not (now and now > 0) then
		local how = "other"
		if now == 0 and position and valley and not jumped then
			local Layout = valley.layout
			local at = Layout.toLocal(position)
			if math.abs(at.X) <= Layout.BARRIER_WIDTH / 2 + 2 and at.Y < Layout.BARRIER_HEIGHT + 10 then
				how = "barrier"
			end
		end
		setZone(player, p, now, valley)
		World1Service.LeftZone:Fire(player, before, how)
	elseif now and now > 0 and valley then
		local ok, message = admit(player, valley, now)
		if ok then
			setZone(player, p, now, valley)
			World1Service.EnteredZone:Fire(player, now)
		else
			turnBack(character :: Model, root :: BasePart, valley, math.max((before or 0) - valley.before, 0))
			p.last = (root :: BasePart).Position
			if before == nil then
				setZone(player, p, 0, valley)
			end
			Net.notify(player, message or ("You need a Zone " .. now - valley.before .. " ticket."), "error")
		end
	else
		setZone(player, p, now, valley)
	end
end

-------------------------------------------------------------------------------
-- Animals
-------------------------------------------------------------------------------
-- Forget the ones that were caught or are gone.
local function tidy()
	for i = #residents, 1, -1 do
		local r = residents[i]
		-- One being led (LedBy) may still break loose, so it keeps its place.
		local ours = r.busy or r.resting or CollectionService:HasTag(r.model, ChaseService.TAG) or r.model:GetAttribute("LedBy") ~= nil
		if not r.model.Parent or not ours then
			table.remove(residents, i)
		end
	end
end

-- How many of our animals live in `zone` (nil: in all of them).
function World1Service.animalCount(zone: number?): number
	tidy()
	local count = 0
	for _, r in residents do
		if not zone or r.zone == zone then
			count += 1
		end
	end
	return count
end

-- A spot in a zone for an animal to roam round, at most `reach` studs along
-- the valley from `z`, far enough from the barriers that it stays in its zone. Beside the
-- trail, on the side where the animal at `from` is, so that it doesn't have to go over it.
local function roamSpot(rng: Random, zone: number, z: number?, reach: number, from: Vector3?): Vector3
	local valley, line = Valleys.zone(zone)
	assert(valley and line, "no such zone")
	local top, bottom = line.top - 85, line.bottom + 62
	local at = if z then math.clamp(z + rng:NextNumber(-reach, reach), bottom, top) else rng:NextNumber(bottom, top)
	local own = if from then valley.layout.toLocal(from) else nil
	local side = if own then (if own.X < valley.layout.trailX(own.Z) then -1 else 1) elseif rng:NextNumber() < 0.5 then -1 else 1
	return valley.layout.toWorld(Trails.spot(valley.layout, at, side, rng:NextNumber()), 0, at)
end

local function moveIn(model: Model, zone: number, rng: Random): Resident
	local stay = rng:NextNumber(STAY.Min, STAY.Max) * (if Animals.finishOf(model) then Finishes.STAY_LONGER else 1)
	local r: Resident = { model = model, zone = zone, leaveAt = os.clock() + stay, busy = false, resting = false, leaving = false, tries = 0 }
	table.insert(residents, r)
	return r
end

-- Walking, or a trot if that would take too long.
local function marchGait(model: Model, to: Vector3): "Walk" | "Run"
	local distance = (to - model:GetPivot().Position).Magnitude
	local walk = Animals.pace(model:GetAttribute("Species") :: string, "Walk", Animals.sizeOf(model))
	return if distance / walk > LONGEST_WALK_OUT then "Run" else "Walk"
end

-- Walks in a straight line.
local function march(model: Model, to: Vector3): number
	return Animals.moveTo(model, to, marchGait(model, to))
end

-- Waits for the animals in front of a tunnel to move on, for a while.
local function waitForRoom(model: Model, to: Vector3)
	local d = to - model:GetPivot().Position
	local distance = Vector2.new(d.X, d.Z).Magnitude
	local speed = Animals.pace(model:GetAttribute("Species") :: string, marchGait(model, to), Animals.sizeOf(model))
	local giveUp = os.clock() + LONGEST_WAIT_INSIDE
	while model.Parent and os.clock() < giveUp do
		local others = AnimalHerd.near(model, distance)
		if AnimalHerd.limit(model, others, math.atan2(d.Z, d.X), distance, speed) >= distance then
			return
		end
		task.wait(0.5)
	end
end

type Tunnel = { zone: number, z: number, inward: Vector3, hidden: Vector3, void: Vector3, front: Vector3 }

local function tunnelsOf(zone: number): { Tunnel }
	local list = {}
	local valley, line = Valleys.zone(zone)
	if not valley or not line then
		return list
	end
	for _, t in valley.layout.TUNNELS do
		if t.zone == line.id then
			-- The layout's height is not quite the real floor's (2 studs under it in the cave), and in
			-- the dark there may be no ground to find: an animal in there stands as high as outside.
			local up = Vector3.new(0, AnimalNav.ground(t.front.X, t.front.Z, t.front.Y) - t.front.Y, 0)
			table.insert(list, { zone = zone, z = t.z, inward = t.inward, hidden = t.hidden + up, void = t.void + up, front = t.front + up })
		end
	end
	return list
end

local function comeOut(zone: number, rng: Random)
	local variant = WildOdds.pick(rng, zone)
	if not variant then
		return
	end
	local tunnels = tunnelsOf(zone)
	local pick = rng:NextInteger(1, #tunnels)
	if pick == lastTunnel[zone] then
		pick = pick % #tunnels + 1
	end
	lastTunnel[zone] = pick
	local tunnel = tunnels[pick]
	local model = ChaseService.spawnAt(CFrame.lookAt(tunnel.hidden, tunnel.hidden + tunnel.inward), variant.Name, AnimalInfo.rollSize(rng), FinishLook.roll(variant.Name, rng))
	if not model then
		return
	end
	-- Start far enough back that its nose isn't through the black yet.
	local start = Animals.enterPortal(model, tunnel.void, tunnel.inward)
	model:PivotTo(CFrame.lookAt(start, start + tunnel.inward))
	local resident = moveIn(model, zone, rng)
	resident.busy = true
	task.spawn(function()
		-- It can't be chased until it is out in the open.
		waitForRoom(model, tunnel.front)
		if model.Parent then
			task.wait(march(model, tunnel.front) + 0.1)
		end
		if model.Parent then
			Animals.leavePortal(model)
			ChaseService.roam(model, roamSpot(rng, zone, tunnel.z, 90, tunnel.front), ROAM)
		end
		resident.busy = false
	end)
end

local function playerNear(position: Vector3, distance: number): boolean
	for player in presence do
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
		if root and root:IsA("BasePart") and (root.Position - position).Magnitude < distance then
			return true
		end
	end
	return false
end

-- The nearest tunnel an animal can get to: one of the zone it is in, since the
-- barriers are between the others.
local function nearestTunnel(from: Vector3, fallback: number?): Tunnel?
	local zone = Valleys.zoneAt(from)
	local tunnels = tunnelsOf(if zone and zone > 0 then zone else fallback or 0)
	local tunnel: Tunnel? = nil
	local best = math.huge
	for _, t in tunnels do
		local d = (t.front - from).Magnitude
		if d < best then
			tunnel, best = t, d
		end
	end
	return tunnel
end

-- Walks to the tunnel, into the dark, and only then leaves the world. It can
-- be chased until it is in front of the opening. False when it didn't leave:
-- somebody chased it, or it couldn't get there. `goingIn` is called when it
-- can no longer be stopped.
local function leaveBy(model: Model, tunnel: Tunnel, hurry: boolean, goingIn: (() -> ())?): boolean
	local species = model:GetAttribute("Species") :: string
	local size = Animals.sizeOf(model)
	local distance = (Animals.currentCFrame(model).Position - tunnel.front).Magnitude
	local run = hurry or distance / Animals.pace(species, "Walk", size) > LONGEST_WALK_HOME
	local gait: "Walk" | "Run" = if run then "Run" else "Walk"
	ChaseService.travel(model, tunnel.front, gait)
	-- Twice the time the straight way takes, for walking round things.
	local giveUp = os.clock() + 30 + 2 * distance / Animals.pace(species, gait, size)
	while true do
		task.wait(0.5)
		if not model.Parent or model:GetAttribute("ChasedBy") or not CollectionService:HasTag(model, ChaseService.TAG) then
			return false -- somebody else is looking after it now
		end
		local here = Animals.currentCFrame(model).Position
		if (Vector3.new(here.X, 0, here.Z) - Vector3.new(tunnel.front.X, 0, tunnel.front.Z)).Magnitude < 2 then
			break
		elseif os.clock() > giveUp then
			return false
		end
	end
	if goingIn then
		goingIn()
	end
	ChaseService.hold(model)
	local inside = Animals.enterPortal(model, tunnel.void, tunnel.inward)
	task.wait((if hurry then Animals.moveTo(model, inside, "Run") else march(model, inside)) + 0.1)
	ChaseService.remove(model)
	return true
end

-- An animal that was led on a lasso is loose at `at`, perhaps far from the zone it
-- came from. It belongs to the zone it is in now: one that still counted for a zone
-- nobody is in would stand still there. Returns the middle of where it can roam,
-- clear of the gates, or nil outside the zones.
function World1Service.brokeLoose(model: Model, at: Vector3): Vector3?
	local valley, zone = Valleys.at(at), Valleys.zoneAt(at)
	if not valley or not zone then
		return nil
	end
	zone = math.max(zone, valley.before + 1) -- led just past the first gate: back into its first zone
	for _, r in residents do
		if r.model == model then
			r.zone = zone
			r.resting = false
			r.tries = 0
			r.leaveAt = math.max(r.leaveAt, os.clock() + TRY_AGAIN.Max)
		end
	end
	return roamSpot(rngRest, zone, valley.layout.toLocal(at).Z, 0, at)
end

-- A resident has had enough of the meadow.
local function goHome(resident: Resident, rng: Random)
	local model = resident.model
	local tunnel = nearestTunnel(Animals.currentCFrame(model).Position, resident.zone)
	if not tunnel then
		resident.leaveAt = os.clock() + STAY.Min
		return
	end
	if resident.tries > 1 then
		-- It keeps failing, so there may be no way through for one this big: try another.
		local tunnels = tunnelsOf(Valleys.zoneAt(tunnel.front) or resident.zone)
		tunnel = tunnels[rng:NextInteger(1, #tunnels)]
	end
	resident.tries += 1
	resident.leaving = true
	local left = leaveBy(model, tunnel, false, function()
		resident.busy = true
	end)
	resident.busy = false
	resident.leaving = false
	if left then
		return
	end
	resident.leaveAt = os.clock() + rng:NextNumber(TRY_AGAIN.Min, TRY_AGAIN.Max)
	if model.Parent and not model:GetAttribute("ChasedBy") and CollectionService:HasTag(model, ChaseService.TAG) then
		ChaseService.hold(model) -- stop here, not at the end of the leg it is on
		local at = model:GetPivot().Position
		local valley = Valleys.at(at)
		local z = if valley then valley.layout.toLocal(at).Z else nil
		ChaseService.roam(model, roamSpot(rng, resident.zone, z, 60, at), ROAM)
	end
end

-- ChaseService.sendHome: a spawned animal runs home. If it can't get there it
-- stays, and the admin panel's next clear takes it.
local function sendHome(model: Model): boolean
	local at = Animals.currentCFrame(model).Position
	local tunnel = if Valleys.at(at) then nearestTunnel(at) else nil
	if not tunnel then
		return false
	end
	task.spawn(function()
		if not leaveBy(model, tunnel, true) then
			if model.Parent and not model:GetAttribute("ChasedBy") and CollectionService:HasTag(model, ChaseService.TAG) then
				ChaseService.hold(model)
				ChaseService.roam(model, model:GetPivot().Position, ROAM)
			end
		end
	end)
	return true
end

-- Nobody within sight of a zone: its animals stand still and nothing comes or
-- goes, so nine zones cost the server no more than the ones being played in.
local SIGHT = 160 -- studs beyond the zone's ends

local function zoneWatched(valley: Valleys.Valley, zone: Valleys.Zone): boolean
	local Layout = valley.layout
	for player in presence do
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
		if root and root:IsA("BasePart") and Layout.contains(root.Position) then
			local z = Layout.toLocal(root.Position).Z
			if z < zone.top + SIGHT and z > zone.bottom - SIGHT then
				return true
			end
		end
	end
	return false
end

local function rest(zone: number, resting: boolean)
	tidy()
	for _, r in residents do
		if r.zone ~= zone or r.busy or r.resting == resting or r.model:GetAttribute("ChasedBy") or r.model:GetAttribute("LedBy") then
			continue
		end
		r.resting = resting
		if resting then
			ChaseService.hold(r.model)
		else
			local here = r.model:GetPivot().Position
			local valley = Valleys.at(here)
			ChaseService.roam(r.model, roamSpot(rngRest, zone, if valley then valley.layout.toLocal(here).Z else nil, 20, here), ROAM)
		end
	end
end

local function populate(zone: number, rng: Random)
	for _ = 1, START_ANIMALS do
		local variant = WildOdds.pick(rng, zone)
		if not variant then
			return
		end
		local at = roamSpot(rng, zone, nil, 0)
		local model = ChaseService.spawnAt(CFrame.new(at) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0), variant.Name, AnimalInfo.rollSize(rng), FinishLook.roll(variant.Name, rng))
		if model then
			local spot = AnimalHerd.freeSpot(model, Vector2.new(at.X, at.Z), 30, rng)
			if spot then
				model:PivotTo(model:GetPivot().Rotation + Vector3.new(spot.X, AnimalNav.ground(spot.X, spot.Y, 0), spot.Y))
			end
			moveIn(model, zone, rng)
			ChaseService.roam(model, at, ROAM)
		end
	end
end

-- Animals come and go in this zone from now on.
local function startZone(valley: Valleys.Valley, line: Valleys.Zone)
	local zone = valley.before + line.id
	local world = Worlds.get(valley.world)
	local rng = Random.new()
	local populated = world ~= nil and world.open and world.unlock == nil
	if populated then
		populate(zone, rng)
	end
	local watched = populated
	task.spawn(function()
		while true do
			task.wait(1)
			watched = zoneWatched(valley, line)
			local ok, err = pcall(function()
				if watched and not populated then
					populated = true
					populate(zone, rng)
				end
				rest(zone, not watched)
			end)
			if not ok then
				warn("[Farmerville] Wild animals:", err)
			end
		end
	end)
	task.spawn(function()
		while true do
			task.wait(rng:NextNumber(SPAWN_EVERY.Min, SPAWN_EVERY.Max))
			if not watched then
				continue
			end
			local ok, err = pcall(function()
				if World1Service.animalCount(zone) < World1Service.MAX_ANIMALS then
					comeOut(zone, rng)
				end
				for _, r in residents do
					if r.zone == zone and not r.busy and not r.leaving and not r.resting and os.clock() > r.leaveAt and not r.model:GetAttribute("ChasedBy") and not r.model:GetAttribute("LedBy") then
						if not playerNear(Animals.currentCFrame(r.model).Position, COMPANY) then
							task.spawn(goHome, r, rng)
							break -- one at a time
						end
					end
				end
			end)
			if not ok then
				warn("[Farmerville] Wild animals:", err)
			end
		end
	end)
end

-------------------------------------------------------------------------------
function World1Service.start()
	if started then
		return
	end
	started = true

	local function join(player: Player)
		if not presence[player] then
			presence[player] = {}
		end
	end
	for _, player in Players:GetPlayers() do
		join(player)
	end
	for _, valley in Valleys.LIST do
		CollectionService:GetInstanceAddedSignal(valley.barrier):Connect(function()
			if spendTicket then
				markBarriers()
			end
		end)
	end
	Players.PlayerAdded:Connect(join)
	TravelService.onTravel(function(player: Player, from: number, to: number)
		local p = presence[player]
		if p then
			p.awayUntil = if from ~= Worlds.HOME and to ~= from then os.clock() + AWAY_TIME else nil
			p.awayFrom = from
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		local p = presence[player]
		presence[player] = nil
		if p and p.zone and p.zone > 0 then
			World1Service.LeftZone:Fire(player, p.zone, "other")
		end
	end)
	task.spawn(function()
		while true do
			task.wait(0.1)
			for player, p in presence do
				local ok, err = pcall(track, player, p)
				if not ok then
					warn("[Farmerville] A zone's barrier:", err)
				end
			end
		end
	end)

	if #Animals.list() == 0 then
		warn("[Farmerville] No animals in ReplicatedStorage.Assets.Animals, so none will come out of the tunnels (see docs/ANIMALS.md).")
		return
	end
	ChaseService.sendHome = sendHome
	for _, valley in Valleys.LIST do
		-- Not in an older baked place without this valley.
		if #CollectionService:GetTagged(valley.barrier) > 0 then
			for _, line in valley.layout.ZONES do
				local species = Animals.ZONES[valley.before + line.id]
				if species and #species > 0 then
					startZone(valley, line)
				end
			end
		end
	end
	print(string.format("[Farmerville] %d wild animals in the valleys", #residents))
end

return World1Service
