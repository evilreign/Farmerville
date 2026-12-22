--!strict
-- World 1 while the game runs: who is in the hub or in Zone 1, tickets at the
-- barrier, and the wild animals of the meadow (docs/WORLD1.md).
--
--   World1Service.start()               after ChaseService.start()
--   World1Service.EnteredZone           BindableEvent (player, zone)
--   World1Service.LeftZone              BindableEvent (player, zone, how)
--       how = "barrier": walked back through the barrier into the hub (this is
--             when a led animal is claimed)
--       how = "other": teleported, died, flew out or left the game
--   World1Service.zoneOf(player)        0 in the hub, 1 in Zone 1, nil elsewhere
--   World1Service.setTicketGate(spend)  spend(player, zone) -> (ok, message?).
--       Called as a player crosses into a zone; it takes a ticket or refuses.
--       Without one, the zone is free to enter. Coming back out is always free.
--
-- The Player attribute World1Zone mirrors zoneOf for clients.
--
-- Animals: at most MAX_ANIMALS live in the meadow. New ones walk out of a
-- tunnel at random intervals. One that has been there a good while, with
-- nobody near it, strolls back into a tunnel, so there is always someone new
-- on the way. Animals spawned by other code (the admin panel) aren't counted.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local Layout = require(Shared:WaitForChild("Config"):WaitForChild("World1Layout"))

local ChaseService = require(script.Parent.ChaseService)
local Net = require(script.Parent.Net)

local World1Service = {}

World1Service.EnteredZone = Instance.new("BindableEvent")
World1Service.LeftZone = Instance.new("BindableEvent")

World1Service.MAX_ANIMALS = 20
local START_ANIMALS = 10 -- already grazing when the server starts
local SPAWN_EVERY = NumberRange.new(5, 16) -- seconds between animals coming out
local STAY = NumberRange.new(240, 480) -- seconds before one thinks of leaving
local SHY_DISTANCE = 60 -- it only leaves with no player this close
local ROAM = 42 -- how far it wanders round its spot
local LONGEST_WALK_OUT = 11 -- seconds; slower animals trot out instead

-- How often each species turns up in Zone 1. Ostriches and emus aren't
-- meadow animals: they are left for a later zone.
World1Service.MEADOW = {
	Rabbit = 10,
	Sheep = 10,
	Cow = 9,
	Chicken = 9,
	Goat = 8,
	Pig = 8,
	Duck = 8,
	Horse = 7,
	Donkey = 7,
	Turkey = 6,
	Llama = 5,
	Frog = 5,
	Buffalo = 4,
} :: { [string]: number }

type Resident = { model: Model, leaveAt: number, busy: boolean }
local residents: { Resident } = {}
local lastTunnel = 0
local started = false

-------------------------------------------------------------------------------
-- Players and the barrier
-------------------------------------------------------------------------------
type Presence = { zone: number?, last: Vector3?, character: Model? }
local presence: { [Player]: Presence } = {}
local spendTicket: ((Player, number) -> (boolean, string?))? = nil

function World1Service.zoneOf(player: Player): number?
	local p = presence[player]
	return p and p.zone
end

local function barrierPart(): BasePart?
	for _, b in CollectionService:GetTagged("W1_Barrier") do
		if b:IsA("BasePart") and b:IsDescendantOf(workspace) then
			return b
		end
	end
	return nil
end

function World1Service.setTicketGate(spend: (Player, number) -> (boolean, string?))
	spendTicket = spend
	local barrier = barrierPart()
	if barrier then
		barrier:SetAttribute("NeedsTicket", true)
	end
end

local function setZone(player: Player, p: Presence, zone: number?)
	p.zone = zone
	player:SetAttribute("World1Zone", zone)
end

-- Back on the hub side of the barrier, where they came from.
local function turnBack(character: Model, root: BasePart)
	local here = Layout.toLocal(root.Position)
	local half = Layout.BARRIER_WIDTH / 2 - 3
	local to = Layout.toWorld(math.clamp(here.X, -half, half), root.Position.Y, Layout.BARRIER_Z + 5)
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
	local now = position and Layout.zoneAt(position)
	local before = p.zone
	local jumped = not position or not p.last or p.character ~= character or (position - p.last).Magnitude > STEP_LIMIT
	p.last = position
	p.character = character
	if now == before then
		return
	end
	if before and before > 0 then
		local how = "other"
		if now == 0 and position and not jumped then
			local at = Layout.toLocal(position)
			if math.abs(at.X) <= Layout.BARRIER_WIDTH / 2 + 2 and at.Y < Layout.BARRIER_HEIGHT + 10 then
				how = "barrier"
			end
		end
		setZone(player, p, now)
		World1Service.LeftZone:Fire(player, before, how)
	elseif now and now > 0 then
		local ok, message = true, nil :: string?
		if spendTicket then
			ok, message = spendTicket(player, now)
		end
		if ok then
			setZone(player, p, now)
			World1Service.EnteredZone:Fire(player, now)
		else
			turnBack(character :: Model, root :: BasePart)
			p.last = (root :: BasePart).Position
			if before == nil then
				setZone(player, p, 0)
			end
			Net.notify(player, message or ("You need a Zone " .. now .. " ticket."), "error")
		end
	else
		setZone(player, p, now)
	end
end

-------------------------------------------------------------------------------
-- Animals
-------------------------------------------------------------------------------
local function pickVariant(rng: Random): Model?
	local bySpecies: { [string]: { Model } } = {}
	local total = 0
	for _, m in Animals.list() do
		local species = Animals.speciesOf(m.Name)
		local weight = World1Service.MEADOW[species]
		if weight then
			if not bySpecies[species] then
				bySpecies[species] = {}
				total += weight
			end
			table.insert(bySpecies[species], m)
		end
	end
	local roll = rng:NextNumber() * total
	for species, list in bySpecies do
		roll -= World1Service.MEADOW[species]
		if roll <= 0 then
			return list[rng:NextInteger(1, #list)]
		end
	end
	return nil
end

-- Forget the ones that were caught or are gone.
local function tidy()
	for i = #residents, 1, -1 do
		local r = residents[i]
		-- One being led (LedBy) may still break loose, so it keeps its place.
		local ours = r.busy or CollectionService:HasTag(r.model, ChaseService.TAG) or r.model:GetAttribute("LedBy") ~= nil
		if not r.model.Parent or not ours then
			table.remove(residents, i)
		end
	end
end

function World1Service.animalCount(): number
	tidy()
	return #residents
end

-- A spot on the meadow for an animal to roam round, at most `reach` studs
-- along the valley from `z`.
local function roamSpot(rng: Random, z: number?, reach: number): Vector3
	local top, bottom = Layout.BARRIER_Z - 95, Layout.VALLEY_END_Z + 45
	local at = if z then math.clamp(z + rng:NextNumber(-reach, reach), bottom, top) else rng:NextNumber(bottom, top)
	return Layout.toWorld(rng:NextNumber(-34, 34), 0, at)
end

local function moveIn(model: Model, rng: Random): Resident
	local r: Resident = { model = model, leaveAt = os.clock() + rng:NextNumber(STAY.Min, STAY.Max), busy = false }
	table.insert(residents, r)
	return r
end

-- Walks in a straight line, at a trot if walking would take too long.
local function march(model: Model, to: Vector3): number
	local distance = (to - model:GetPivot().Position).Magnitude
	local walk = Animals.speed(model:GetAttribute("Species") :: string, "Walk", Animals.sizeOf(model))
	return Animals.moveTo(model, to, if distance / walk > LONGEST_WALK_OUT then "Run" else "Walk")
end

local function comeOut(rng: Random)
	local variant = pickVariant(rng)
	if not variant then
		return
	end
	local pick = rng:NextInteger(1, #Layout.TUNNELS)
	if pick == lastTunnel then
		pick = pick % #Layout.TUNNELS + 1
	end
	lastTunnel = pick
	local tunnel = Layout.TUNNELS[pick]
	local model = ChaseService.spawnAt(CFrame.lookAt(tunnel.hidden, tunnel.hidden + tunnel.inward), variant.Name, AnimalInfo.rollSize(rng))
	if not model then
		return
	end
	-- Start far enough back that its nose isn't through the black yet.
	local body = AnimalNav.body(model)
	local start = tunnel.void - tunnel.inward * (body.side + body.spine + 1)
	model:PivotTo(CFrame.lookAt(start, start + tunnel.inward))
	local resident = moveIn(model, rng)
	resident.busy = true
	task.spawn(function()
		-- It can't be chased until it is out in the open.
		task.wait(march(model, tunnel.front) + 0.1)
		if model.Parent then
			ChaseService.roam(model, roamSpot(rng, tunnel.z, 110), ROAM)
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

-- Strolls to the nearest tunnel and disappears into the dark. A player who
-- comes close, or a chase, changes its mind.
local function goHome(resident: Resident, rng: Random)
	local model = resident.model
	local here = Animals.currentCFrame(model).Position
	local tunnel, best = Layout.TUNNELS[1], math.huge
	for _, t in Layout.TUNNELS do
		local d = (t.front - here).Magnitude
		if d < best then
			tunnel, best = t, d
		end
	end
	resident.leaveAt = os.clock() + rng:NextNumber(STAY.Min, STAY.Max) -- if this doesn't work out
	ChaseService.roam(model, tunnel.front, 7)
	local giveUp = os.clock() + 120
	while os.clock() < giveUp do
		task.wait(1)
		if not model.Parent or model:GetAttribute("ChasedBy") or not CollectionService:HasTag(model, ChaseService.TAG) then
			return -- somebody else is looking after it now
		end
		here = Animals.currentCFrame(model).Position
		if playerNear(here, SHY_DISTANCE * 0.6) then
			break
		end
		if (here - tunnel.front).Magnitude < 12 then
			resident.busy = true
			ChaseService.hold(model)
			-- First in line with the opening, then straight in.
			task.wait(march(model, tunnel.front) + 0.1)
			task.wait(march(model, tunnel.hidden) + 0.1)
			ChaseService.remove(model)
			resident.busy = false
			return
		end
	end
	ChaseService.roam(model, roamSpot(rng, Layout.toLocal(here).Z, 60), ROAM)
end

local function populate(rng: Random)
	for _ = 1, START_ANIMALS do
		local variant = pickVariant(rng)
		if not variant then
			return
		end
		local at = roamSpot(rng, nil, 0)
		local model = ChaseService.spawnAt(CFrame.new(at) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0), variant.Name, AnimalInfo.rollSize(rng))
		if model then
			local spot = AnimalNav.freeSpot(Vector2.new(at.X, at.Z), 30, AnimalNav.body(model), rng)
			if spot then
				model:PivotTo(model:GetPivot().Rotation + Vector3.new(spot.X, AnimalNav.ground(spot.X, spot.Y, 0), spot.Y))
			end
			moveIn(model, rng)
			ChaseService.roam(model, at, ROAM)
		end
	end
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
	Players.PlayerAdded:Connect(join)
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
					warn("[Farmerville] World 1 barrier:", err)
				end
			end
		end
	end)

	if #Animals.list() == 0 then
		warn("[Farmerville] World 1: no animals in ReplicatedStorage.Assets.Animals, so none will come out of the tunnels (see docs/ANIMALS.md).")
		return
	end
	local rng = Random.new()
	populate(rng)
	print(string.format("[Farmerville] World 1: %d animals in the meadow, %d tunnels", #residents, #Layout.TUNNELS))
	task.spawn(function()
		while true do
			task.wait(rng:NextNumber(SPAWN_EVERY.Min, SPAWN_EVERY.Max))
			local ok, err = pcall(function()
				tidy()
				if #residents < World1Service.MAX_ANIMALS then
					comeOut(rng)
				end
				for _, r in residents do
					if not r.busy and os.clock() > r.leaveAt and not r.model:GetAttribute("ChasedBy") and not r.model:GetAttribute("LedBy") then
						if not playerNear(Animals.currentCFrame(r.model).Position, SHY_DISTANCE) then
							task.spawn(goHome, r, rng)
							break -- one at a time
						end
					end
				end
			end)
			if not ok then
				warn("[Farmerville] World 1 animals:", err)
			end
		end
	end)
end

return World1Service
