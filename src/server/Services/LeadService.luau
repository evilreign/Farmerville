--!strict
-- The lasso: after a won chase in World 1 the animal walks along behind the
-- player on a rope, and is only claimed (into the bag, then the naming
-- screen) when they walk it back through the Zone 1 barrier to the hub
-- (docs/CHASE.md, "The lasso").
--
--   LeadService.start(hooks)                   once, from ChaseService.start
--   LeadService.shouldLead(player) -> bool     a catch here goes on the lasso (in a World 1 zone)
--   LeadService.isLeading(player) -> bool      one animal at a time
--   LeadService.lead(player, animal, variant, size, delay)  puts it on the lasso after `delay` s
--   LeadService.claim(player)                  bag + naming screen (also used for an instant claim)
--   LeadService.release(player)                lets it go: it turns wild again where it stands
--
-- World1Service (built in the World 1 thread) is looked up by name, so either
-- can merge first: LeftZone(player, zone, "barrier") claims, any other way
-- out of the zone releases. TravelService.onTravel releases too. Outside
-- World 1 (the farm world, admin spawns) a catch is claimed at once.
--
-- The rope is a Beam from the player's hand to the animal's neck bone. It
-- doesn't pull anything: the server walks the animal after the player with
-- Animals.moveTo, so its Walk / Run clips play as usual.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local AnimalStats = require(Shared:WaitForChild("Chase"):WaitForChild("AnimalStats"))

local AnimalService = require(script.Parent.AnimalService)
local Net = require(script.Parent.Net)

local LeadService = {}

export type Hooks = {
	setLoose: (Model, Vector3, number) -> (), -- turns it wild again
	remove: (Model) -> (), -- takes it out of the world
}

type Lead = {
	player: Player,
	animal: Model,
	variant: string,
	size: number,
	running: boolean,
	rope: { Instance },
}

local FOLLOW_GAP = 3.5 -- studs between the player and the animal's near end
local TICK = 0.25
local SNAP_DISTANCE = 30 -- further behind than this: it catches up by appearing right behind
local MAX_CLIP_RATE = 2 -- never trot faster than this many times its own Run speed (no gliding)
local ROPE_COLOR = Color3.fromRGB(150, 108, 62)

local hooks: Hooks? = nil
local leads: { [Player]: Lead } = {}
local World1: any = nil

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

-- The neck (or head) bone, else an attachment at the front top of the body.
local function neckOf(animal: Model): Attachment?
	local best: Attachment? = nil
	for _, d in animal:GetDescendants() do
		if d:IsA("Bone") then
			local n = string.lower(d.Name)
			if string.find(n, "neck") then
				return d
			elseif not best and string.find(n, "head") then
				best = d
			end
		end
	end
	if best then
		return best
	end
	local part = animal.PrimaryPart or animal:FindFirstChildWhichIsA("BasePart", true)
	if not part then
		return nil
	end
	local cf, size = animal:GetBoundingBox()
	local pivot = animal:GetPivot()
	local front = cf.Position + pivot.LookVector * size.Z * 0.35 + Vector3.yAxis * size.Y * 0.3
	local a = Instance.new("Attachment")
	a.Name = "FV_LassoNeck"
	a.WorldPosition = front
	a.Parent = part
	return a
end

local function makeRope(lead: Lead)
	local char = lead.player.Character
	local hand = char and (char:FindFirstChild("RightHand") or char:FindFirstChild("Right Arm"))
	local neck = neckOf(lead.animal)
	if not hand or not hand:IsA("BasePart") or not neck then
		return
	end
	local grip = Instance.new("Attachment")
	grip.Name = "FV_LassoGrip"
	grip.Position = Vector3.new(0, -hand.Size.Y * 0.4, 0)
	grip.Parent = hand
	local beam = Instance.new("Beam")
	beam.Name = "FV_Lasso"
	beam.Attachment0 = grip
	beam.Attachment1 = neck
	beam.Color = ColorSequence.new(ROPE_COLOR)
	beam.Width0 = 0.14
	beam.Width1 = 0.14
	beam.FaceCamera = true
	beam.Segments = 12
	beam.LightInfluence = 1
	beam.Texture = ""
	beam.Transparency = NumberSequence.new(0)
	beam.Parent = hand
	lead.rope = { grip, beam }
	if neck.Name == "FV_LassoNeck" then
		table.insert(lead.rope, neck)
	end
end

local function stop(lead: Lead)
	lead.running = false
	if leads[lead.player] == lead then
		leads[lead.player] = nil
	end
	for _, inst in lead.rope do
		inst:Destroy()
	end
	table.clear(lead.rope)
	local animal = lead.animal
	if animal.Parent then
		animal:SetAttribute("LedBy", nil)
	end
	lead.player:SetAttribute("LeadingAnimal", nil)
end

-- Every TICK: walk (or trot) to just behind the player.
local function follow(lead: Lead)
	local animal = lead.animal
	local species = (animal:GetAttribute("Species") :: string?) or Animals.speciesOf(lead.variant)
	local walk = Animals.speed(species, "Walk", lead.size)
	local run = Animals.speed(species, "Run", lead.size)
	local want = lengthOf(animal) / 2 + FOLLOW_GAP
	local legTarget: Vector3? = nil
	while lead.running and animal.Parent do
		local root = rootOf(lead.player)
		if root then
			local here = Animals.currentCFrame(animal).Position
			local toP = flat(root.Position - here)
			local d = toP.Magnitude
			if d > SNAP_DISTANCE then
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
					local top = math.max(math.min((humanoid and humanoid.WalkSpeed or 16) * 1.15, run * MAX_CLIP_RATE), walk)
					local speed = math.clamp((d - want) * 1.4 + walk * 0.5, walk, top)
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

-- A catch goes on the lasso only in a World 1 zone, and only once the World 1
-- code that fires the barrier event is there.
function LeadService.shouldLead(player: Player): boolean
	local zone = player:GetAttribute("World1Zone")
	return World1 ~= nil and type(zone) == "number" and zone >= 1
end

function LeadService.lead(player: Player, animal: Model, variant: string, size: number, delay: number)
	local old = leads[player]
	if old then
		LeadService.release(player)
	end
	local lead: Lead = { player = player, animal = animal, variant = variant, size = size, running = true, rope = {} }
	leads[player] = lead
	-- Keeps clearCrowd and spawn caps off it (it is still marked Caught).
	animal:SetAttribute("LedBy", player.UserId)
	player:SetAttribute("LeadingAnimal", AnimalStats.get(variant).cinematic.displayName)
	task.delay(delay, function()
		if leads[player] ~= lead or not animal.Parent then
			return
		end
		makeRope(lead)
		Net.notify(player, "Lasso on! Lead it back through the barrier to the hub to keep it.", "info")
		follow(lead)
	end)
end

-- Into the bag, and the naming screen opens on the player's screen.
function LeadService.claim(player: Player, animal: Model?, variant: string?, size: number?): AnimalInfo.AnimalRecord?
	local lead = leads[player]
	if lead then
		stop(lead)
		animal, variant, size = lead.animal, lead.variant, lead.size
	end
	if not variant then
		return nil
	end
	local s = size or 1
	local record = AnimalService.capture(player, variant, s)
	if record then
		local name = AnimalStats.get(variant).cinematic.displayName
		Net.notify(player, "You wrangled the " .. AnimalInfo.withClass(name, s) .. "! It's in your inventory.", "success")
		Net.fireClaimed(player, record)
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
		animal:SetAttribute("MoveToken", ((animal:GetAttribute("MoveToken") :: number?) or 0) + 1)
		animal:PivotTo(here)
		animal:SetAttribute("Caught", nil)
		Animals.setState(animal, "Idle")
		hooks.setLoose(animal, here.Position, 30)
	end
end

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
				LeadService.release(player)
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
			LeadService.release(player)
		end)
	end
	local function watch(player: Player)
		-- Dying or respawning drops the rope.
		player.CharacterRemoving:Connect(function()
			LeadService.release(player)
		end)
	end
	for _, p in Players:GetPlayers() do
		watch(p)
	end
	Players.PlayerAdded:Connect(watch)
	Players.PlayerRemoving:Connect(function(p)
		LeadService.release(p)
	end)
	-- An animal that is somehow destroyed while on the lasso.
	CollectionService:GetInstanceRemovedSignal(Animals.TAG):Connect(function(inst)
		for _, lead in leads do
			if lead.animal == inst then
				stop(lead)
			end
		end
	end)
end

return LeadService
