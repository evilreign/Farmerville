--!strict
-- Wild animals and the chase mechanic, server side (docs/CHASE.md).
--
--   ChaseService.start()             after the world and plots are built
--   ChaseService.Caught              BindableEvent: (player, variantName, profile) on every catch
--   ChaseService.catchHandlers       array of fn(player, model) -> boolean, tried in order on a catch.
--                                    The first to return true has dealt with it. If none does, the
--                                    animal is new: it goes into the player's bag (AnimalService).
--   ChaseService.setLoose(model, centre, radius)  a player's runaway joins the wild ones
--   ChaseService.remove(model)       takes a wild or loose animal out of the world
--   ChaseService.spawnCrowd(centre, count)  admin panel: many wild animals around a point, in no
--                                    zone, so they never count towards normal spawning
--   ChaseService.crowdSize() / clearCrowd()
--   ChaseService.spawnNear(player?)  Command Bar helper (server): a wild animal 26 studs ahead
--
-- What it does:
--   * Spawns a few wild horses and cows in the meadows between the market and
--     the farms (Config.WILD_ZONES below) and lets them wander. They are the
--     normal animals from Shared.Animals with the tag FV_WildAnimal.
--   * Gives every player the stats the chase reads: Player attributes
--     "Speed" and "Strength" (Config.PLAYER_DEFAULTS; nothing raises them yet).
--   * Requests (through Net, see docs/NETWORK_API.md):
--       ChaseBegin   { animal: Model }  -> { token, points, speed, chase, variant }
--       ChaseResult  { token, hits, misses, presses, finaleTime, distance } -> { caught, animal? }
--       ChaseCancel  { token }
--       ChaseDevSpawn { variant?, size? } Studio only: spawnNear(you)
--       ChaseDevStats { speed, strength } Studio only: set your stats
--   * While a chase runs the server runs the animal along the same flee path
--     the client gets, so other players see it bolt with the player behind it.
--     The client reports how the quick-time events went and the server checks
--     the numbers add up (Difficulty.isCatch) and that the chase took at least
--     as long as it could have.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local ChaseShared = Shared:WaitForChild("Chase")
local Config = require(ChaseShared:WaitForChild("Config"))
local AnimalStats = require(ChaseShared:WaitForChild("AnimalStats"))
local Difficulty = require(ChaseShared:WaitForChild("Difficulty"))
local Path = require(ChaseShared:WaitForChild("Path"))
local WorldLayout = require(Shared:WaitForChild("Config"):WaitForChild("WorldLayout"))

local AnimalService = require(script.Parent.AnimalService)
local Net = require(script.Parent.Net)

local ChaseService = {}

ChaseService.TAG = "FV_WildAnimal"
ChaseService.Caught = Instance.new("BindableEvent")
ChaseService.catchHandlers = {} :: { (Player, Model) -> boolean }

-- Meadow zones between the market and the farms: midway (in angle) between
-- neighbouring plots, RADIUS studs from the centre.
local ZONE_RADIUS_FROM_CENTRE = 225
local ZONE_WANDER = 34
local PER_ZONE = 2
local RESPAWN_AFTER = 45 -- seconds after a catch before a new animal appears in that zone
local CAUGHT_LINGER = 6 -- the caught animal stays this long, then fades away

type Zone = { centre: Vector3, animals: { Model } }
type Session = {
	player: Player,
	token: number,
	animal: Model,
	startedAt: number,
	chase: Difficulty.Chase,
	sampler: Path.Sampler,
	speed: number,
	running: boolean, -- the chase is still on
	moving: boolean, -- the server is running the animal along the path
	onArrive: (() -> ())?, -- after an escape: what to do at the end of the path
}

local folder: Folder? = nil
local zones: { Zone } = {}
local wanderStops: { [Model]: () -> () } = {}
local zoneOf: { [Model]: Zone } = {}
local sessions: { [Player]: Session } = {}
local cooldownUntil: { [Player]: number } = {}
local escapedFrom: { [Model]: { [Player]: number } } = {}
local nextToken = 0
local started = false

local function rootOf(player: Player): BasePart?
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

-- Cancels the snap Animals.moveTo schedules at the end of the current leg.
local function cancelMove(animal: Model)
	animal:SetAttribute("MoveToken", ((animal:GetAttribute("MoveToken") :: number?) or 0) + 1)
end

-- `p` moved onto the ground there.
local function onGround(p: Vector3): Vector3
	return Vector3.new(p.X, AnimalNav.ground(p.X, p.Z, p.Y), p.Z)
end

-------------------------------------------------------------------------------
-- Wild animals
-------------------------------------------------------------------------------
local function pickVariant(rng: Random): Model?
	local all = Animals.list()
	if #all == 0 then
		return nil
	end
	return all[rng:NextInteger(1, #all)]
end

local function startWander(model: Model, centre: Vector3, radius: number?)
	local stop = wanderStops[model]
	if stop then
		stop()
	end
	wanderStops[model] = Animals.wander(model, centre, radius or ZONE_WANDER)
end

local function spawnWild(zone: Zone?, at: CFrame?, rng: Random, variantName: string?, size: number?): Model?
	local variant = pickVariant(rng)
	if variantName then
		local f = Animals.folder()
		local t = f and f:FindFirstChild(variantName)
		if t and t:IsA("Model") then
			variant = t
		end
	end
	if not variant or not folder then
		return nil
	end
	local cf = at
	if not cf then
		local z = zone :: Zone
		local a = rng:NextNumber(0, math.pi * 2)
		local r = ZONE_WANDER * 0.6 * math.sqrt(rng:NextNumber())
		local x, zz = z.centre.X + math.cos(a) * r, z.centre.Z + math.sin(a) * r
		cf = CFrame.new(x, z.centre.Y, zz) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0)
	end
	local model = Animals.spawn(variant, cf :: CFrame, folder, size or AnimalInfo.rollSize(rng))
	if not model then
		return nil
	end
	-- Not inside a tree or a rock: the nearest free spot will do.
	local want = (cf :: CFrame).Position
	local spot = AnimalNav.freeSpot(Vector2.new(want.X, want.Z), if zone then ZONE_WANDER else 12, AnimalNav.body(model), rng)
	local stand = onGround(if spot then Vector3.new(spot.X, want.Y, spot.Y) else want)
	model:PivotTo((cf :: CFrame).Rotation + stand)
	model.Name = variant.Name
	model:SetAttribute("Variant", variant.Name)
	model:SetAttribute("Wild", true)
	local profile = AnimalStats.get(variant.Name)
	model:SetAttribute("AnimalSpeed", profile.speed)
	model:SetAttribute("AnimalStrength", profile.strength)
	CollectionService:AddTag(model, ChaseService.TAG)
	if zone then
		zoneOf[model] = zone
		table.insert(zone.animals, model)
		startWander(model, zone.centre)
	else
		startWander(model, stand)
	end
	return model
end

local function removeWild(model: Model)
	local stop = wanderStops[model]
	if stop then
		stop()
	end
	wanderStops[model] = nil
	escapedFrom[model] = nil
	local zone = zoneOf[model]
	zoneOf[model] = nil
	if zone then
		local i = table.find(zone.animals, model)
		if i then
			table.remove(zone.animals, i)
		end
	end
	model:Destroy()
end

-- A player's own animal has run off their farm (FarmAnimalService): it roams
-- around `centre` like a wild one until its owner (its OwnerUserId attribute)
-- wins the chase.
function ChaseService.setLoose(model: Model, centre: Vector3, radius: number)
	local profile = AnimalStats.get((model:GetAttribute("Variant") :: string?) or model.Name)
	model:SetAttribute("AnimalSpeed", profile.speed)
	model:SetAttribute("AnimalStrength", profile.strength)
	CollectionService:AddTag(model, ChaseService.TAG)
	startWander(model, centre, radius)
end

-- Takes a wild or loose animal out of the world.
ChaseService.remove = removeWild

local function buildZones()
	local plots = WorldLayout.PLOTS
	local angles: { number } = {}
	for _, p in plots do
		table.insert(angles, math.atan2(p.center.X, p.center.Z))
	end
	table.sort(angles)
	for i, a in angles do
		local b = angles[i % #angles + 1]
		if b <= a then
			b += math.pi * 2
		end
		local mid = (a + b) / 2
		local x, z = math.sin(mid) * ZONE_RADIUS_FROM_CENTRE, math.cos(mid) * ZONE_RADIUS_FROM_CENTRE
		local zone: Zone = { centre = onGround(Vector3.new(x, WorldLayout.GROUND_Y, z)), animals = {} }
		table.insert(zones, zone)
	end
end

-------------------------------------------------------------------------------
-- Player stats
-------------------------------------------------------------------------------
local function setupPlayer(player: Player)
	if player:GetAttribute("Speed") == nil then
		player:SetAttribute("Speed", Config.PLAYER_DEFAULTS.speed)
	end
	if player:GetAttribute("Strength") == nil then
		player:SetAttribute("Strength", Config.PLAYER_DEFAULTS.strength)
	end
end

function ChaseService.statsOf(player: Player): (number, number)
	local s = player:GetAttribute("Speed")
	local t = player:GetAttribute("Strength")
	return (if type(s) == "number" then s else Config.PLAYER_DEFAULTS.speed),
		(if type(t) == "number" then t else Config.PLAYER_DEFAULTS.strength)
end

-------------------------------------------------------------------------------
-- Chase sessions
-------------------------------------------------------------------------------
-- Ground speed of a chase for an animal (studs/s): faster animals run faster.
-- It follows the species' own Flee clip speed, so a horse gallops flat out and
-- a chicken scurries, and its legs match the ground. Clamped so slow animals
-- are still a sprint for the player and fast ones stay readable.
function ChaseService.chaseSpeed(profile: AnimalStats.Profile): number
	local flee = Animals.speed(profile.species, "Flee")
	return math.clamp(flee * profile.cinematic.chaseSpeedScale, Config.MIN_CHASE_SPEED, Config.MAX_CHASE_SPEED)
end

-- Runs the animal along the flee path from `fromDistance`, one leg per few points.
local function runAlong(session: Session, fromDistance: number)
	task.spawn(function()
		local s = fromDistance
		local sampler = session.sampler
		session.moving = true
		while session.moving and session.animal.Parent and s < sampler.length do
			local nextS = math.min(sampler.length, s + 9) -- short legs, to follow the bends
			local target = sampler:at(nextS)
			local dur = Animals.moveTo(session.animal, target, "Flee", session.speed)
			task.wait(dur)
			s = nextS
		end
		local wasMoving = session.moving
		session.moving = false
		local arrive = session.onArrive
		if wasMoving and arrive then
			arrive()
		end
	end)
end

-- Returns the new animal's record when a catch put one in the player's bag.
local function endSession(session: Session, caught: boolean, distance: number?): AnimalInfo.AnimalRecord?
	if sessions[session.player] ~= session then
		return nil
	end
	sessions[session.player] = nil
	session.running = false
	cooldownUntil[session.player] = os.clock() + Config.PLAYER_COOLDOWN
	local animal = session.animal
	if not animal.Parent then
		return nil
	end
	local record: AnimalInfo.AnimalRecord? = nil
	animal:SetAttribute("ChasedBy", nil)
	if caught then
		local pos, dir = session.sampler:at(math.clamp(distance or 0, 0, session.sampler.length))
		pos = onGround(pos)
		session.moving = false
		cancelMove(animal) -- or the run's last leg snaps it ahead later
		animal:PivotTo(CFrame.lookAt(pos, pos + dir))
		Animals.setState(animal, "Exhausted")
		animal:SetAttribute("Caught", true)
		CollectionService:RemoveTag(animal, ChaseService.TAG)
		local variant = (animal:GetAttribute("Variant") :: string?) or animal.Name
		local profile = AnimalStats.get(variant)
		local handled = false
		for _, handler in ChaseService.catchHandlers do
			local ok, result = pcall(handler, session.player, animal)
			if not ok then
				warn("[Farmerville] Chase: a catch handler failed:", result)
			elseif result then
				handled = true
				break
			end
		end
		if not handled then
			local size = Animals.sizeOf(animal)
			record = AnimalService.capture(session.player, variant, size)
			Net.notify(session.player, "You caught the " .. AnimalInfo.withClass(profile.cinematic.displayName, size) .. "!", "success")
		end
		ChaseService.Caught:Fire(session.player, variant, profile)
		local zone = zoneOf[animal]
		task.delay(CAUGHT_LINGER, function()
			if animal.Parent then
				removeWild(animal)
			end
		end)
		if zone then
			task.delay(RESPAWN_AFTER, function()
				if #zone.animals < PER_ZONE then
					spawnWild(zone, nil, Random.new())
				end
			end)
		end
	else
		-- It got away: finish the run, then settle down where it ended up.
		local list = escapedFrom[animal] or {}
		list[session.player] = os.clock() + Config.ESCAPE_COOLDOWN
		escapedFrom[animal] = list
		-- The run along the flee path carries on (runAlong); once it arrives it
		-- settles down and wanders there.
		local function settle()
			if animal.Parent and not animal:GetAttribute("ChasedBy") then
				startWander(animal, animal:GetPivot().Position)
			end
		end
		session.onArrive = settle
		if not session.moving then
			settle()
		end
	end
	return record
end

local function begin(player: Player, payload: any): any
	local raw = payload.animal
	if typeof(raw) ~= "Instance" then
		return Net.fail("That animal can't be chased.")
	end
	local inst = raw :: Instance
	if not inst:IsA("Model") or not CollectionService:HasTag(inst, ChaseService.TAG) then
		return Net.fail("That animal can't be chased.")
	end
	local animal = inst :: Model
	local ownerId = animal:GetAttribute("OwnerUserId")
	if ownerId and ownerId ~= player.UserId then
		return Net.fail("That animal belongs to " .. tostring(animal:GetAttribute("OwnerName")) .. ".")
	end
	if sessions[player] then
		return Net.fail("You're already chasing something!")
	end
	if (cooldownUntil[player] or 0) > os.clock() then
		return Net.fail("Catch your breath first.")
	end
	if animal:GetAttribute("ChasedBy") then
		return Net.fail("Someone else is already chasing it.")
	end
	local esc = escapedFrom[animal]
	if esc and (esc[player] or 0) > os.clock() then
		return Net.fail("It's wary of you now. Give it a moment.")
	end
	local root = rootOf(player)
	local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	if not root or not humanoid or humanoid.Health <= 0 then
		return Net.fail("No character.")
	end
	local _, size = animal:GetBoundingBox()
	local here = Animals.currentCFrame(animal)
	local apos = here.Position
	local flatDist = (Vector3.new(root.Position.X, 0, root.Position.Z) - Vector3.new(apos.X, 0, apos.Z)).Magnitude
	if flatDist > Config.TRIGGER_DISTANCE + math.max(size.X, size.Z) / 2 + 8 then
		return Net.fail("Get closer first.")
	end

	local variant = (animal:GetAttribute("Variant") :: string?) or animal.Name
	local profile = AnimalStats.get(variant)
	local ps, pt = ChaseService.statsOf(player)
	local chase = Difficulty.compute(ps, pt, profile.speed, profile.strength)
	nextToken += 1
	local seed = math.random(1, 2 ^ 30)
	local points = Path.plan(apos, root.Position, profile.cinematic.weave, seed, AnimalNav.body(animal))
	local sampler = Path.sampler(points)
	local session: Session = {
		player = player,
		token = nextToken,
		animal = animal,
		startedAt = os.clock(),
		chase = chase,
		sampler = sampler,
		speed = ChaseService.chaseSpeed(profile),
		running = true,
		moving = false,
		onArrive = nil,
	}
	sessions[player] = session
	local stop = wanderStops[animal]
	if stop then
		stop()
		wanderStops[animal] = nil
	end
	animal:SetAttribute("ChasedBy", player.UserId)
	-- Stop it where clients see it (the path starts there).
	cancelMove(animal)
	animal:PivotTo(here)
	Animals.setState(animal, "Startle")
	-- It bolts on the intro's cue, for everyone watching.
	task.delay(Config.INTRO.bolt, function()
		if session.running then
			runAlong(session, 0)
		end
	end)
	-- Safety net: a client that never reports back loses the animal.
	task.delay(120, function()
		if sessions[player] == session then
			endSession(session, false)
		end
	end)
	return {
		ok = true,
		noStateChange = true,
		token = session.token,
		points = points,
		speed = session.speed,
		chase = chase,
		variant = variant,
		playerSpeed = ps,
		playerStrength = pt,
	}
end

local function result(player: Player, payload: any): any
	local session = sessions[player]
	if not session or payload.token ~= session.token then
		return Net.fail("That chase is over.")
	end
	local hits = Net.check.int(payload.hits, 0, 100) or 0
	local misses = Net.check.int(payload.misses, 0, 100) or 0
	local presses = Net.check.int(payload.presses, 0, 500) or 0
	local finaleTime = if Net.check.finite(payload.finaleTime) then payload.finaleTime :: number else math.huge
	local distance = if Net.check.finite(payload.distance) then payload.distance :: number else 0
	local chase = session.chase
	local caught = Difficulty.isCatch(chase, hits, misses, presses, finaleTime)
	-- The quickest possible catch: intro, one prompt per hit, the dive, the presses.
	local minTime = Config.INTRO.length + chase.hitsNeeded * 0.3 + Config.FINALE_LEAD_IN * 0.5 + finaleTime - 0.5
	if caught and os.clock() - session.startedAt < minTime then
		caught = false
	end
	local record = endSession(session, caught, distance)
	return { ok = true, noStateChange = true, caught = caught, animal = record }
end

local function cancel(player: Player, payload: any): any
	local session = sessions[player]
	if session and payload.token == session.token then
		endSession(session, false)
	end
	return { ok = true, noStateChange = true }
end

-------------------------------------------------------------------------------
-- Studio helpers
-------------------------------------------------------------------------------
-- Spawns a wild animal 26 studs in front of `player` (default: the first
-- player) facing away from them. `variant` e.g. "Horse_Bay" and `size` e.g. 2.5
-- are random by default.
function ChaseService.spawnNear(player: Player?, variant: string?, size: number?): Model?
	local p = player or Players:GetPlayers()[1]
	local root = p and rootOf(p)
	if not root then
		warn("[Farmerville] Chase: no player character to spawn near.")
		return nil
	end
	local look = Vector3.new(root.CFrame.LookVector.X, 0, root.CFrame.LookVector.Z).Unit
	local pos = root.Position + look * 26
	local ground = onGround(pos - Vector3.new(0, 3, 0))
	local model = spawnWild(nil, CFrame.lookAt(ground, ground + look), Random.new(), variant, size)
	if model then
		print(string.format("[Farmerville] Chase: spawned a %s wild %s in front of %s. Walk up to it!", AnimalInfo.sizeText(Animals.sizeOf(model)), model.Name, p.Name))
	else
		warn("[Farmerville] Chase: no animals imported (see docs/ANIMALS.md).")
	end
	return model
end

-- The admin panel's crowd (AdminService).
local CROWD_INNER, CROWD_OUTER = 12, 75 -- studs from the centre
local CROWD_WALL_GAP = -8 -- floorDistance: this far inside the valley's edge
local CROWD_TRIES = 300 -- other spots to try, each a bit further out up to CROWD_FURTHEST
local CROWD_FURTHEST = 300
local CROWD_PER_STEP = 4
local crowd: { [Model]: boolean } = {}
local crowdPending = 0
local crowdRun = 0 -- goes up on a clear, which stops crowds still spawning

function ChaseService.crowdSize(): number
	local n = crowdPending
	for model in crowd do
		if model.Parent then
			n += 1
		else
			crowd[model] = nil
		end
	end
	return n
end

-- Whether a crowd around `centre` may use a spot. In World 1 that is only the
-- walkable floor of the valley, not the hub or behind the walls.
local function crowdFilter(centre: Vector3): (Vector3) -> boolean
	local module = Shared:WaitForChild("Config"):FindFirstChild("World1Layout")
	local layout = module and (require :: any)(module)
	if not layout or not layout.contains(centre) then
		return function()
			return true
		end
	end
	return function(at)
		local p = layout.toLocal(at)
		return p.Z < layout.BARRIER_Z and layout.floorDistance(p.X, p.Z) < CROWD_WALL_GAP
	end
end

-- Spawns `count` random wild animals spread evenly around `centre`, a few at a
-- time. Returns how many are on their way (0 when no animals are imported).
function ChaseService.spawnCrowd(centre: Vector3, count: number): number
	if #Animals.list() == 0 then
		return 0
	end
	local run = crowdRun
	crowdPending += count
	task.spawn(function()
		local rng = Random.new()
		local usable = crowdFilter(centre)
		local function around(a: number, r: number): Vector3
			return Vector3.new(centre.X + math.cos(a) * r, centre.Y, centre.Z + math.sin(a) * r)
		end
		for i = 1, count do
			if run ~= crowdRun then
				return
			end
			-- the golden angle gives an even spread
			local at = around(i * 2.39996, CROWD_INNER + (CROWD_OUTER - CROWD_INNER) * math.sqrt(i / count))
			for try = 1, CROWD_TRIES do
				if usable(at) then
					break
				end
				at = around(rng:NextNumber(0, math.pi * 2), rng:NextNumber(CROWD_INNER, math.min(CROWD_OUTER + try * 5, CROWD_FURTHEST)))
			end
			local ok, model = pcall(function()
				if not usable(at) then
					return nil
				end
				return spawnWild(nil, CFrame.new(onGround(at)) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0), rng)
			end)
			crowdPending -= 1
			if not ok then
				warn("[Farmerville] Chase: couldn't spawn an animal:", model)
			elseif model then
				crowd[model] = true
			end
			if i % CROWD_PER_STEP == 0 then
				task.wait()
			end
		end
	end)
	return count
end

-- Removes the crowd, except animals being chased or already caught.
function ChaseService.clearCrowd(): number
	crowdRun += 1
	crowdPending = 0
	local removed = 0
	for model in crowd do
		if model.Parent and not model:GetAttribute("ChasedBy") and not model:GetAttribute("Caught") then
			crowd[model] = nil
			removeWild(model)
			removed += 1
		end
	end
	return removed
end

function ChaseService.start()
	if started then
		return
	end
	started = true
	local f = workspace:FindFirstChild("WildAnimals")
	if not f then
		f = Instance.new("Folder")
		;(f :: Instance).Name = "WildAnimals"
		;(f :: Instance).Parent = workspace
	end
	folder = f :: Folder

	Net.register("ChaseBegin", begin)
	Net.register("ChaseResult", result)
	Net.register("ChaseCancel", cancel)
	Net.register("ChaseDevSpawn", function(player, payload)
		if not RunService:IsStudio() then
			return Net.fail("Studio only.")
		end
		local size = if Net.check.finite(payload.size) then math.clamp(payload.size, 1, 20) else nil
		local m = ChaseService.spawnNear(player, Net.check.string(payload.variant), size)
		return if m then { ok = true, noStateChange = true } else Net.fail("No animals imported yet (see docs/ANIMALS.md).")
	end)
	Net.register("ChaseDevStats", function(player, payload)
		if not RunService:IsStudio() then
			return Net.fail("Studio only.")
		end
		local s = Net.check.finite(payload.speed) and math.clamp(payload.speed, 1, 100)
		local t = Net.check.finite(payload.strength) and math.clamp(payload.strength, 1, 100)
		if s then
			player:SetAttribute("Speed", s)
		end
		if t then
			player:SetAttribute("Strength", t)
		end
		return { ok = true, noStateChange = true }
	end)

	for _, p in Players:GetPlayers() do
		setupPlayer(p)
	end
	Players.PlayerAdded:Connect(setupPlayer)
	Players.PlayerRemoving:Connect(function(p)
		local s = sessions[p]
		if s then
			endSession(s, false)
		end
		cooldownUntil[p] = nil
	end)

	buildZones()
	if #Animals.list() == 0 then
		warn("[Farmerville] Chase: no animals in ReplicatedStorage.Assets.Animals, so no wild animals spawned (see docs/ANIMALS.md).")
		return
	end
	local rng = Random.new()
	local count = 0
	for _, zone in zones do
		for _ = 1, PER_ZONE do
			if spawnWild(zone, nil, rng) then
				count += 1
			end
		end
	end
	print(string.format("[Farmerville] Chase: %d wild animals roaming in %d meadows", count, #zones))
end

return ChaseService
