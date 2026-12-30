--!strict
-- Wild animals and the chase mechanic, server side (docs/CHASE.md).
--
--   ChaseService.start()             after the world and plots are built
--   ChaseService.Caught              BindableEvent: (player, variantName, profile) on every catch
--   ChaseService.catchHandlers       array of fn(player, model) -> boolean, tried in order on a catch.
--                                    The first to return true has dealt with it. If none does, the
--                                    animal is new: in a World 1 zone it goes on the lasso and is
--                                    claimed at the barrier (LeadService); anywhere else it goes
--                                    into the player's bag at once.
--   ChaseService.setLoose(model, centre, radius)  a player's runaway joins the wild ones
--   ChaseService.letOut(cframe, variant, size, finish?)  exactly this animal, wild, at the free spot
--                                    nearest to there, or nil (ReleaseService)
--   ChaseService.remove(model)       takes a wild or loose animal out of the world
--   ChaseService.spawnCrowd(centre, count)  admin panel: many wild animals around a point, in no
--                                    zone, so they never count towards normal spawning
--   ChaseService.spawnSized(centre, look, size, finish?)  admin panel: one random animal of that
--                                    size in front of a point; it counts as part of the crowd
--   ChaseService.crowdSize() / clearCrowd()  in World 1 the crowd runs home into the tunnels;
--                                    clearing again takes the ones on their way out at once
--   ChaseService.sendHome            fn(model) -> boolean, set by World1Service: walks a wild
--                                    animal into a tunnel, or false when it can't from there
--   ChaseService.spawnAt(cframe, variant?, size?, finish?)  a wild animal standing there, not chaseable
--                                    yet; an ordinary one without a finish (Config/Finishes.luau)
--   ChaseService.roam(model, centre, radius)  it can be chased, and wanders round `centre`
--   ChaseService.travel(model, goal, gait)  it can be chased, and walks to `goal`
--   ChaseService.hold(model)         stops it wandering; it can't be chased until the next roam
--   ChaseService.spawnNear(player?)  Command Bar helper (server): a wild animal 26 studs ahead
--
-- What it does:
--   * Looks after wild animals: the normal animals from Shared.Animals with the
--     tag FV_WildAnimal, wandering about. They live in World 1 (World1Service
--     decides where and when they turn up); none spawn in the farm world.
--   * Gives every player the stats the chase reads: Player attributes
--     "Speed" and "Strength" (Config.PLAYER_DEFAULTS until LevelService
--     has loaded their levels).
--   * Requests (through Net, see docs/NETWORK_API.md):
--       ChaseBegin   { animal: Model }  -> { token, points, speed, chase, variant }
--       ChaseResult  { token, presses, slipped, braced, tugTime, distance } -> { caught, animal? }
--       ChaseCancel  { token }
--       ChaseDevSpawn { variant?, size?, finish? } Studio only: spawnNear(you)
--       ChaseDevStats { speed, strength } Studio only: set your stats
--   * While a chase runs the server runs the animal along the same flee path
--     the client gets, so other players see it bolt with the player behind it.
--     The client reports how the rope tug went and the server replays the
--     knot from those counts (Difficulty.isCatch) and that the chase took at least
--     as long as it could have.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local AnimalHerd = require(Shared:WaitForChild("AnimalHerd"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local Finishes = require(Shared:WaitForChild("Config"):WaitForChild("Finishes"))
local FinishLook = require(Shared:WaitForChild("FinishLook"))
local Riding = require(Shared:WaitForChild("Riding"))
local Trails = require(Shared:WaitForChild("Trails"))
local Valleys = require(Shared:WaitForChild("Valleys"))
local ChaseShared = Shared:WaitForChild("Chase")
local Config = require(ChaseShared:WaitForChild("Config"))
local Wary = require(ChaseShared:WaitForChild("Wary"))
local ChaseReach = require(ChaseShared:WaitForChild("ChaseReach"))
local AnimalStats = require(ChaseShared:WaitForChild("AnimalStats"))
local Difficulty = require(ChaseShared:WaitForChild("Difficulty"))
local Path = require(ChaseShared:WaitForChild("Path"))

local LeadService = require(script.Parent.LeadService)
local Net = require(script.Parent.Net)
local TravelService = require(script.Parent.TravelService)

local ChaseService = {}

ChaseService.TAG = "FV_WildAnimal"
ChaseService.Caught = Instance.new("BindableEvent")
ChaseService.catchHandlers = {} :: { (Player, Model) -> boolean }

local ZONE_WANDER = 34
local CAUGHT_LINGER = 6 -- the caught animal stays this long, then fades away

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
	led: boolean?, -- caught and now on the lasso
	synced: boolean?, -- the chaser's client is streaming the animal (onSync)
	lastS: number?, -- its last distance along the path
	lastPos: Vector3?, -- where its animal was then, and which way it faced
	lastLook: Vector3?,
}

local folder: Folder? = nil
local wanderStops: { [Model]: () -> () } = {}
local sessions: { [Player]: Session } = {}
local cooldownUntil: { [Player]: number } = {}
-- The player's own computer moves them during a chase, and until its last scene is
-- over. A teleport before that would be undone, but would still end the trip.
local sceneUntil: { [Player]: number } = {}
-- Escaped animals the server is still running to the end of their path.
local fleeing: { [Model]: Session } = {}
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
	local middle = Trails.beside(Vector2.new(centre.X, centre.Z)) -- they keep off the trail
	wanderStops[model] = Animals.wander(model, Vector3.new(middle.X, centre.Y, middle.Y), radius or ZONE_WANDER, Trails.near)
end

-- A wild animal standing at `at`, set up but not chaseable or moving yet.
function ChaseService.spawnAt(at: CFrame, variantName: string?, size: number?, finish: string?): Model?
	local rng = Random.new()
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
	local model = Animals.spawn(variant, at, folder, size or AnimalInfo.rollSize(rng), finish)
	if not model then
		return nil
	end
	model.Name = variant.Name
	model:SetAttribute("Variant", variant.Name)
	model:SetAttribute("Wild", true)
	local profile = AnimalStats.get(variant.Name)
	model:SetAttribute("AnimalSpeed", profile.speed)
	model:SetAttribute("AnimalStrength", profile.strength)
	return model
end

-- Lets a wild animal wander round `centre` and be chased.
function ChaseService.roam(model: Model, centre: Vector3, radius: number?)
	startWander(model, centre, radius)
	CollectionService:AddTag(model, ChaseService.TAG)
end

-- Sends a wild animal to `goal`. It can be chased on the way, which ends the trip.
function ChaseService.travel(model: Model, goal: Vector3, gait: "Walk" | "Run")
	local stop = wanderStops[model]
	if stop then
		stop()
	end
	-- From where it is now, not from the end of the leg it is on.
	Animals.halt(model)
	wanderStops[model] = Animals.travel(model, goal, gait)
	CollectionService:AddTag(model, ChaseService.TAG)
end

-- Stops a wild animal where it is; it can't be chased until it roams again.
function ChaseService.hold(model: Model)
	local stop = wanderStops[model]
	if stop then
		stop()
	end
	wanderStops[model] = nil
	CollectionService:RemoveTag(model, ChaseService.TAG)
	Animals.halt(model)
end

local removeWild: (Model) -> ()

-- A wild animal at (or beside) `at`, wandering there. The first argument was
-- the animal's zone and is no longer used.
local function spawnWild(_zone: nil, at: CFrame, rng: Random, variantName: string?, size: number?, finish: string?): Model?
	local model = ChaseService.spawnAt(at, variantName, size, finish)
	if not model then
		return nil
	end
	-- Not inside a tree, a rock or another animal: the nearest free spot will do.
	local want = at.Position
	local spot = AnimalHerd.freeSpot(model, Vector2.new(want.X, want.Z), 12, rng)
	local stand = onGround(if spot then Vector3.new(spot.X, want.Y, spot.Y) else want)
	model:PivotTo(at.Rotation + stand)
	ChaseService.roam(model, stand)
	return model
end

function ChaseService.letOut(at: CFrame, variant: string, size: number, finish: string?): Model?
	local flat = Vector3.new(at.LookVector.X, 0, at.LookVector.Z)
	local look = if flat.Magnitude > 1e-3 then flat.Unit else Vector3.zAxis
	local model = spawnWild(nil, CFrame.lookAt(at.Position, at.Position + look), Random.new(), variant, size, finish)
	if model and model:GetAttribute("Variant") ~= variant then
		removeWild(model) -- its model isn't here, so another kind came instead
		return nil
	end
	return model
end

function removeWild(model: Model)
	local stop = wanderStops[model]
	if stop then
		stop()
	end
	wanderStops[model] = nil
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

-- Admin check without requiring AdminService (it requires this module).
-- AdminList (admin panel thread) when it's there, else the list in Server.Admins.
local adminCheck: ((Player) -> boolean)? = nil
local function isAdmin(player: Player): boolean
	if not adminCheck then
		local m = script.Parent:FindFirstChild("AdminList")
		local ok, mod = pcall(function()
			return if m and m:IsA("ModuleScript") then (require :: any)(m) else nil
		end)
		if ok and mod and type(mod.isAdmin) == "function" then
			adminCheck = mod.isAdmin
		else
			local listModule = script.Parent.Parent:FindFirstChild("Admins")
			local okList, list = pcall(function()
				return if listModule and listModule:IsA("ModuleScript") then (require :: any)(listModule) else {}
			end)
			local names: { [string]: boolean } = {}
			for _, n in (if okList and type(list) == "table" then list else {}) do
				if type(n) == "string" then
					names[string.lower(n)] = true
				end
			end
			adminCheck = function(p: Player): boolean
				return names[string.lower(p.Name)] == true
			end
		end
	end
	return (adminCheck :: (Player) -> boolean)(player)
end
ChaseService.isAdmin = isAdmin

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
function ChaseService.chaseSpeed(profile: AnimalStats.Profile, size: number?): number
	local flee = Animals.speed(profile.species, "Flee")
	-- Small animals get a lower floor: never more than MAX_FLEE_CLIP_RATE times
	-- their own flee speed, or the Flee clip can't keep up with the ground.
	local floor = math.min(Config.MIN_CHASE_SPEED, flee * Config.MAX_FLEE_CLIP_RATE)
	local v = math.clamp(flee * profile.cinematic.chaseSpeedScale, floor, Config.MAX_CHASE_SPEED)
	-- Bigger animals cover more ground, with the square root of their size
	-- (a 9x giant runs 3x as fast, its legs cycling at a third of the rate).
	return v * math.sqrt(math.max(size or 1, 0.1))
end

-- Runs the animal along the flee path from `fromDistance`, one leg per few points.
local function runAlong(session: Session, fromDistance: number)
	task.spawn(function()
		local s = fromDistance
		local sampler = session.sampler
		session.moving = true
		fleeing[session.animal] = session
		while session.moving and session.animal.Parent and s < sampler.length do
			local nextS = math.min(sampler.length, s + 9) -- short legs, to follow the bends
			local target = sampler:at(nextS)
			local dur = Animals.moveTo(session.animal, target, "Flee", session.speed)
			task.wait(dur)
			s = nextS
		end
		local wasMoving = session.moving
		session.moving = false
		if fleeing[session.animal] == session then
			fleeing[session.animal] = nil
		end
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
		AnimalHerd.wayDone(animal)
		-- The chase rope stays on for onlookers (Watch) until it's settled
		-- below: a catch that goes on the lasso hands it straight to the lead
		-- rope (LeadService), so there's one rope at every moment.
		animal:SetAttribute("LassoState", "tight")
		local pos, dir = session.sampler:at(math.clamp(distance or 0, 0, session.sampler.length))
		if session.lastPos and session.lastLook then
			-- Where the tug dragged it to, as everyone sees it.
			pos, dir = session.lastPos, session.lastLook
		end
		pos = onGround(pos)
		session.moving = false
		cancelMove(animal) -- or the run's last leg snaps it ahead later
		animal:PivotTo(CFrame.lookAt(pos, pos + dir))
		Animals.setState(animal, "Exhausted")
		animal:SetAttribute("Caught", true)
		CollectionService:RemoveTag(animal, ChaseService.TAG)
		local variant = (animal:GetAttribute("Variant") :: string?) or animal.Name
		local profile = AnimalStats.get(variant, Animals.finishOf(animal))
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
		local leading = false
		if not handled then
			local size = Animals.sizeOf(animal)
			if LeadService.shouldLead(session.player) then
				-- On the lasso until they walk it back through the Zone 1
				-- barrier (LeadService). The rope goes on as the cinematic ends.
				leading = true
				session.led = true
				LeadService.lead(session.player, animal, variant, size, Config.SUCCESS_LENGTH)
			else
				-- Outside World 1 there is no barrier: claimed straight away.
				record = LeadService.claim(session.player, animal, variant, size)
			end
		end
		if not leading then
			animal:SetAttribute("LassoBy", nil)
			animal:SetAttribute("LassoState", nil)
		end
		ChaseService.Caught:Fire(session.player, variant, profile)
		if not leading then
			task.delay(CAUGHT_LINGER, function()
				if animal.Parent then
					removeWild(animal)
				end
			end)
		end
	else
		-- It got away: finish the run, then settle down where it ended up.
		Wary.set(animal, session.player.UserId, Config.ESCAPE_COOLDOWN)
		-- The run along the flee path carries on (runAlong); once it arrives it
		-- settles down and wanders there.
		local function settle()
			AnimalHerd.wayDone(animal)
			if animal.Parent and not animal:GetAttribute("ChasedBy") then
				startWander(animal, animal:GetPivot().Position)
			end
		end
		session.onArrive = settle
		animal:SetAttribute("LassoBy", nil)
		animal:SetAttribute("LassoState", nil)
		if session.synced and (session.lastS or 0) > 0 and not session.moving then
			-- It carries on along the path from where the chaser last saw it.
			runAlong(session, session.lastS or 0)
		elseif not session.moving then
			settle()
		end
	end
	return record
end

-- `wait`: seconds until the player's client may ask about this animal again.
local SOON = 0.5
local function failFor(message: string, wait: number): any
	local r: any = Net.fail(message)
	r.wait = wait
	return r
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
	if player:GetAttribute("BattlesOff") == true then
		return Net.fail("Battles are switched off for you (admin menu).")
	end
	if player:GetAttribute("NoCatch") and not ownerId then
		return Net.fail("Catching takes tickets. Get them from the gate at the start.") -- TicketService.visit
	end
	if sessions[player] then
		return Net.fail("You're already chasing something!")
	end
	if player:GetAttribute(Riding.RIDING) or player:GetAttribute(Riding.WITH) then
		return failFor("Get off your animal first.", SOON)
	end
	if LeadService.isLeading(player) then
		local valley = Valleys.of(player)
		return Net.fail(string.format("You can only bring back one animal at a time. Lead this one back to the %s first.", if valley then valley.gate else "gate"))
	end
	local breath = (cooldownUntil[player] or 0) - os.clock()
	if breath > 0 then
		return failFor("Catch your breath first.", breath)
	end
	if animal:GetAttribute("ChasedBy") then
		return failFor("Someone else is already chasing it.", SOON)
	end
	local wary = Wary.left(animal, player.UserId)
	if wary > 0 then
		return failFor("It's wary of you now. Give it a moment.", wary)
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
	if flatDist > Config.TRIGGER_DISTANCE + math.max(size.X, size.Z) / 2 + 7 then
		return failFor("Get closer first.", SOON) -- it may be running past; the 7 is for a fast player, who is seen here a moment late
	end

	local variant = (animal:GetAttribute("Variant") :: string?) or animal.Name
	local profile = AnimalStats.get(variant, Animals.finishOf(animal))
	local ps, pt = ChaseService.statsOf(player)
	if isAdmin(player) and player:GetAttribute("MatchAnimalStats") == true then
		-- The admin menu's "match animal stats" switch: an even match. Off by
		-- default, so admins play with their real stats like everyone else.
		ps, pt = profile.speed, profile.strength
	end
	local chase = Difficulty.compute(ps, pt, profile.speed, profile.strength)
	if not chase.possible then
		local r: any = Net.fail(Difficulty.outmatchedText(chase, profile.cinematic.displayName))
		r.outmatched = true
		return r
	end
	nextToken += 1
	local seed = math.random(1, 2 ^ 30)
	-- Giants run sqrt(size) times faster, so they need that much more path.
	local pathLength = Config.PATH_LENGTH * math.sqrt(math.max(Animals.sizeOf(animal), 1))
	local points = Path.plan(apos, root.Position, profile.cinematic.weave, seed, AnimalNav.body(animal), pathLength, animal)
	local sampler = Path.sampler(points)
	-- Two players at the same moment: the first one has it.
	if animal:GetAttribute("ChasedBy") or sessions[player] then
		return failFor("Someone else is already chasing it.", SOON)
	end
	-- Still running from the last player: that run is over.
	local last = fleeing[animal]
	if last then
		last.moving = false
		fleeing[animal] = nil
	end
	AnimalHerd.clearWay(animal, points)
	local session: Session = {
		player = player,
		token = nextToken,
		animal = animal,
		startedAt = os.clock(),
		chase = chase,
		sampler = sampler,
		speed = ChaseService.chaseSpeed(profile, Animals.sizeOf(animal)),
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
	-- The standoff: it stares the player down until the draw.
	local toPlayer = Vector3.new(root.Position.X - here.Position.X, 0, root.Position.Z - here.Position.Z)
	-- The player may be right beside a long one, where its head would swing through them.
	-- It turns once they have walked off, on the chaser's client (onSync).
	local turns = not ChaseReach.inReach(toPlayer.Magnitude, AnimalNav.body(animal))
	animal:PivotTo(if turns then CFrame.lookAt(here.Position, here.Position + toPlayer) else here)
	Animals.setState(animal, "Idle")
	-- It bolts on the intro's cue, for everyone watching. A chaser's client that
	-- streams the animal (onSync, from the standoff on) says when itself.
	task.delay(Config.INTRO.bolt, function()
		if session.running then
			if not session.synced then
				Animals.setState(animal, "Startle")
			end
			-- The chaser's client streams the run from here (onSync); an
			-- older client that doesn't is run along the path by the server.
			task.delay(1.2, function()
				if session.running and not session.synced then
					runAlong(session, 0)
				end
			end)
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

-- The chaser's client, a few times a second: where its animal is, how fast it
-- runs, its clip, and the lasso's state. The server's animal follows, so
-- watchers see the chaser just behind it and the gap that shows how they're
-- doing, and their clients draw the lasso (ChaseWatch).
local LASSO_STATES = { swing = true, throw = true, tight = true }
-- Players' characters are shown to others this much later than an animal's
-- leg is: the animal waits for its chaser, or the gap looks studs too wide.
local CHARACTER_LAG = 0.18
local function onSync(player: Player, payload: any)
	local session = sessions[player]
	if not session or not session.running or type(payload) ~= "table" or payload.token ~= session.token then
		return
	end
	local pos, look = payload.pos, payload.look
	if typeof(pos) ~= "Vector3" or typeof(look) ~= "Vector3" or not Net.check.finite(payload.speed) then
		return
	end
	if pos.X ~= pos.X or pos.Y ~= pos.Y or pos.Z ~= pos.Z or look.X ~= look.X or look.Z ~= look.Z then
		return
	end
	local animal = session.animal
	local root = rootOf(player)
	if not animal.Parent or not root then
		return
	end
	-- It must stay near the chaser and run no faster than it can.
	local _, size = animal:GetBoundingBox()
	if (pos - root.Position).Magnitude > 60 + math.max(size.X, size.Z) then
		return
	end
	local speed = math.clamp(payload.speed :: number, 0, session.speed * 2 + 5)
	if not session.synced then
		session.synced = true
		session.moving = false -- a late stream takes over from the server's run
	end
	if Net.check.finite(payload.s) then
		session.lastS = math.clamp(payload.s :: number, 0, session.sampler.length)
	end
	local flatLook = Vector3.new(look.X, 0, look.Z)
	flatLook = if flatLook.Magnitude > 1e-3 then flatLook.Unit else Vector3.new(0, 0, -1)
	session.lastPos, session.lastLook = pos, flatLook
	local clip = if type(payload.clip) == "string" then payload.clip else "Flee"
	if Animals.GAITS[clip] and speed > 0.3 then
		-- A short leg ahead of where the chaser sees it: clients slide it along.
		local from = pos - flatLook * (speed * CHARACTER_LAG)
		local to = from + flatLook * math.max(speed * 0.35, 0.2)
		animal:SetAttribute("MoveFrom", from)
		animal:SetAttribute("MoveTo", to)
		animal:SetAttribute("MoveBack", nil)
		animal:SetAttribute("MoveSpeed", speed)
		animal:SetAttribute("MoveStart", workspace:GetServerTimeNow())
		animal:SetAttribute("MoveToken", ((animal:GetAttribute("MoveToken") :: number?) or 0) + 1)
		animal:SetAttribute("AnimalState", clip)
	else
		-- Standing, struggling or rearing on the rope: where it is.
		cancelMove(animal)
		local here = animal:GetPivot()
		if (here.Position - pos).Magnitude > 0.2 or here.LookVector:Dot(flatLook) < 0.995 then
			animal:PivotTo(CFrame.lookAt(pos, pos + flatLook))
		end
		if Animals.CLIPS and table.find(Animals.CLIPS, clip) then
			animal:SetAttribute("AnimalState", clip)
		end
	end
	local lasso = payload.lasso
	if type(lasso) == "string" and LASSO_STATES[lasso] then
		animal:SetAttribute("LassoBy", player.UserId)
		animal:SetAttribute("LassoState", lasso)
	elseif lasso == "none" then
		animal:SetAttribute("LassoBy", nil)
		animal:SetAttribute("LassoState", nil)
	end
end

local function result(player: Player, payload: any): any
	local session = sessions[player]
	if not session or payload.token ~= session.token then
		return Net.fail("That chase is over.")
	end
	local presses = Net.check.int(payload.presses, 0, 1000) or 0
	local slipped = Net.check.int(payload.slipped, 0, 100) or 0
	local braced = Net.check.int(payload.braced, 0, 100) or 0
	local tugTime = if Net.check.finite(payload.tugTime) then payload.tugTime :: number else math.huge
	local distance = if Net.check.finite(payload.distance) then payload.distance :: number else 0
	local chase = session.chase
	local caught = Difficulty.isCatch(chase, tugTime, presses, slipped, braced)
	-- The quickest possible catch: the standoff, the sprint, the throw, the tug.
	local minTime = Config.INTRO.length + Config.CHASE_RUN + Config.THROW_MIN_TIME + tugTime - 0.5
	if caught and os.clock() - session.startedAt < minTime then
		caught = false
	end
	local record = endSession(session, caught, distance)
	sceneUntil[player] = os.clock() + math.max(Config.SUCCESS_LENGTH, Config.FAIL_LENGTH) + 0.5
	return { ok = true, noStateChange = true, caught = caught, animal = record, led = session.led == true }
end

local function cancel(player: Player, payload: any): any
	local session = sessions[player]
	if session and payload.token == session.token then
		endSession(session, false)
		sceneUntil[player] = nil
	end
	return { ok = true, noStateChange = true }
end

-------------------------------------------------------------------------------
-- Studio helpers
-------------------------------------------------------------------------------
-- Spawns a wild animal 26 studs in front of `player` (default: the first
-- player) facing away from them. `variant` e.g. "Horse_Bay" and `size` e.g. 2.5
-- are random by default; `finish` is "Gold", "Diamond" or nil for an ordinary one.
function ChaseService.spawnNear(player: Player?, variant: string?, size: number?, finish: string?): Model?
	local p = player or Players:GetPlayers()[1]
	local root = p and rootOf(p)
	if not root then
		warn("[Farmerville] Chase: no player character to spawn near.")
		return nil
	end
	local look = Vector3.new(root.CFrame.LookVector.X, 0, root.CFrame.LookVector.Z).Unit
	local pos = root.Position + look * 26
	local ground = onGround(pos - Vector3.new(0, 3, 0))
	local model = spawnWild(nil, CFrame.lookAt(ground, ground + look), Random.new(), variant, size, finish)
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
local CROWD_PLACES = 80 -- free places to look for, per animal
local CROWD_LOOKS = 8 -- of those, how many to check for trees and rocks
local crowd: { [Model]: boolean } = {}
local crowdLeaving: { [Model]: boolean } = {}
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

-- Whether a crowd around `centre` may use a spot. In Worlds 1 and 2 that is only the
-- walkable floor of the valley, not the hub or behind the walls.
local function crowdFilter(centre: Vector3): (Vector3) -> boolean
	local valley = Valleys.at(centre)
	local layout = if valley then valley.layout else nil
	if not layout then
		return function()
			return true
		end
	end
	return function(at)
		local p = layout.toLocal(at)
		return p.Z < layout.BARRIER_Z and layout.floorDistance(p.X, p.Z) < CROWD_WALL_GAP
	end
end

-- A random spot around `centre` that the filter allows, each try a bit further
-- out. Nil when there is none.
local function crowdSpot(usable: (Vector3) -> boolean, centre: Vector3, first: Vector3, inner: number, rng: Random): Vector3?
	local at = first
	for try = 1, CROWD_TRIES do
		if usable(at) then
			return at
		end
		local a = rng:NextNumber(0, math.pi * 2)
		local r = rng:NextNumber(inner, math.max(inner, math.min(CROWD_OUTER + try * 5, CROWD_FURTHEST)))
		at = Vector3.new(centre.X + math.cos(a) * r, centre.Y, centre.Z + math.sin(a) * r)
	end
	return nil
end

-- A wild animal at `first`, or further out where no other animal is in its way.
-- Nil when there is no room for one of its size anywhere near.
local function spawnWithRoom(usable: (Vector3) -> boolean, centre: Vector3, first: Vector3, inner: number, rng: Random, size: number?, finish: string?, variant: string?): Model?
	local turned = CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0)
	local model = ChaseService.spawnAt(CFrame.new(first) * turned, variant, size, finish)
	if not model then
		return nil
	end
	local body = AnimalNav.body(model)
	local others = AnimalHerd.near(model, (first - centre).Magnitude + CROWD_FURTHEST)
	local look = turned.LookVector
	local heading = math.atan2(look.Z, look.X)
	local function clear(p: Vector2): boolean
		-- Lengthwise and across, so that it can turn round as well.
		return usable(Vector3.new(p.X, first.Y, p.Y))
			and not AnimalHerd.taken(model, others, p, heading)
			and not AnimalHerd.taken(model, others, p, heading + math.pi / 2)
	end
	local spot: Vector2? = nil
	local looks = 0
	for try = 1, CROWD_PLACES do
		local p = Vector2.new(first.X, first.Z)
		if try > 1 then
			local a = rng:NextNumber(0, math.pi * 2)
			local r = rng:NextNumber(inner, math.max(inner, CROWD_OUTER) + (CROWD_FURTHEST - CROWD_OUTER) * try / CROWD_PLACES)
			p = Vector2.new(centre.X + math.cos(a) * r, centre.Z + math.sin(a) * r)
		end
		if clear(p) then
			-- Beside a tree will do for a giant that fits nowhere in the open.
			spot = spot or p
			looks += 1
			local open = AnimalNav.freeSpot(p, 12, body, rng, function(q)
				return not clear(q)
			end)
			if open then
				spot = open
				break
			elseif looks >= CROWD_LOOKS then
				break
			end
		end
	end
	if not spot then
		model:Destroy()
		return nil
	end
	local stand = onGround(Vector3.new(spot.X, first.Y, spot.Y))
	model:PivotTo(turned + stand)
	ChaseService.roam(model, stand)
	crowd[model] = true
	return model
end

-- Spawns one wild animal of `size` (a random kind without `variant`) in front of `centre` (`look` is the
-- way to face), further off the bigger it is. An ordinary one without a `finish`. Nil when no animals are imported or
-- there is no room for it.
local SIZED_DISTANCE, SIZED_DISTANCE_PER_SIZE = 20, 6
function ChaseService.spawnSized(centre: Vector3, look: Vector3, size: number, finish: string?, variant: string?): Model?
	local rng = Random.new()
	local distance = SIZED_DISTANCE + SIZED_DISTANCE_PER_SIZE * size
	local flat = Vector3.new(look.X, 0, look.Z)
	local ahead = if flat.Magnitude > 1e-3 then flat.Unit else Vector3.new(0, 0, -1)
	local usable = crowdFilter(centre)
	local at = crowdSpot(usable, centre, centre + ahead * distance, distance, rng)
	return if at then spawnWithRoom(usable, centre, onGround(at), distance, rng, size, finish, variant) else nil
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
		for i = 1, count do
			if run ~= crowdRun then
				return
			end
			-- the golden angle gives an even spread
			local a = i * 2.39996
			local r = CROWD_INNER + (CROWD_OUTER - CROWD_INNER) * math.sqrt(i / count)
			local first = Vector3.new(centre.X + math.cos(a) * r, centre.Y, centre.Z + math.sin(a) * r)
			local at = crowdSpot(usable, centre, first, CROWD_INNER, rng)
			local ok, model = pcall(function(): Model?
				if not at then
					return nil
				end
				local variant = pickVariant(rng)
				if not variant then
					return nil
				end
				return spawnWithRoom(usable, centre, onGround(at), CROWD_INNER, rng, nil, FinishLook.roll(variant.Name, rng), variant.Name)
			end)
			crowdPending -= 1
			if not ok then
				warn("[Farmerville] Chase: couldn't spawn an animal:", model)
			end
			if i % CROWD_PER_STEP == 0 then
				task.wait()
			end
		end
	end)
	return count
end

ChaseService.sendHome = nil :: ((Model) -> boolean)?

local function spare(model: Model): boolean
	return model.Parent ~= nil and not model:GetAttribute("ChasedBy") and not model:GetAttribute("Caught")
end

-- Clears the crowd, except animals being chased or already caught. In World 1
-- they run home into the tunnels. Returns how many are going or gone.
function ChaseService.clearCrowd(): number
	crowdRun += 1
	crowdPending = 0
	local count = 0
	-- Asked again while some are still on their way: those go at once.
	for model in crowdLeaving do
		crowdLeaving[model] = nil
		if spare(model) then
			removeWild(model)
			count += 1
		end
	end
	local going: { Model } = {}
	for model in crowd do
		if spare(model) then
			crowd[model] = nil
			crowdLeaving[model] = true
			table.insert(going, model)
			count += 1
		end
	end
	task.spawn(function()
		for i, model in going do
			if crowdLeaving[model] and spare(model) then
				local ok, sent = pcall(function()
					return ChaseService.sendHome ~= nil and ChaseService.sendHome(model)
				end)
				if not ok then
					warn("[Farmerville] Chase: couldn't send an animal home:", sent)
				end
				if not ok or not sent then
					crowdLeaving[model] = nil
					removeWild(model)
				end
			end
			if i % CROWD_PER_STEP == 0 then
				task.wait()
			end
		end
	end)
	return count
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

	TravelService.addBlocker(function(player: Player): string?
		if sessions[player] or os.clock() < (sceneUntil[player] or 0) then
			return "Finish the chase first!"
		end
		return nil
	end)
	local sync = Net.remote("ChaseSync")
	if sync and sync:IsA("UnreliableRemoteEvent") then
		sync.OnServerEvent:Connect(function(player: Player, payload: any)
			local ok, err = pcall(onSync, player, payload)
			if not ok then
				warn("[Farmerville] Chase: sync failed:", err)
			end
		end)
	end
	Net.register("ChaseBegin", begin)
	Net.register("ChaseResult", result)
	Net.register("ChaseCancel", cancel)
	Net.register("ChaseDevSpawn", function(player, payload)
		if not RunService:IsStudio() then
			return Net.fail("Studio only.")
		end
		local size = if Net.check.finite(payload.size) then math.clamp(payload.size, 1, 20) else nil
		local m = ChaseService.spawnNear(player, Net.check.string(payload.variant), size, Finishes.clean(payload.finish))
		return if m then { ok = true, noStateChange = true } else Net.fail("No animals imported yet (see docs/ANIMALS.md).")
	end)
	Net.register("ChaseDevStats", function(player, payload)
		if not RunService:IsStudio() then
			return Net.fail("Studio only.")
		end
		local s = Net.check.finite(payload.speed) and math.max(payload.speed, 1)
		local t = Net.check.finite(payload.strength) and math.max(payload.strength, 1)
		if s then
			player:SetAttribute("Speed", s)
		end
		if t then
			player:SetAttribute("Strength", t)
		end
		return { ok = true, noStateChange = true }
	end)

	LeadService.start({
		setLoose = ChaseService.setLoose,
		remove = removeWild,
		-- As after an escape: no new chase between these two for a while.
		wary = function(animal: Model, player: Player)
			Wary.set(animal, player.UserId, Config.ESCAPE_COOLDOWN)
		end,
	})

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
		sceneUntil[p] = nil
	end)
end

return ChaseService
