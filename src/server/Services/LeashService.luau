--!strict
-- Walks one of a player's own animals behind them on a rope, with its usual
-- Walk and Run clips. FarmAnimalService decides who is on the leash, and what
-- happens before and after; this only does the walking.
--
--   LeashService.follow(player, animal, going)   yields until going() is false
--
-- The animal comes straight to its owner when nothing is in between. Otherwise
-- it goes to where it last could, and from there takes the way they took: through
-- the gate and round the barn, not through the wall. One that is too far behind
-- (its owner teleported, or stood outside its pen) appears next to them.
--
-- It waits where it is, without the rope, while its owner trains, is in a chase
-- or has no character. Other animals look out for it (Shared/AnimalHerd.luau);
-- itself it goes where its owner goes.
--
-- Every client draws the rope (src/client/Chase/LeadRopes.luau) for an animal
-- with the tag and LedBy.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Animals = require(Shared.Animals)
local AnimalNav = require(Shared.AnimalNav)
local TrainingConfig = require(Shared.Training.Config)

local LeadService = require(script.Parent.LeadService)
local TravelService = require(script.Parent.TravelService)

local LeashService = {}

LeashService.GAP = 3.5 -- studs between the player and the animal's nose (LeadRopes draws it for this)
LeashService.TICK = 0.25
LeashService.TOO_FAR = 60 -- further behind its place than this: it appears next to them
LeashService.GRAZE_AFTER = 6 -- seconds of standing around before it puts its head down

local CRUMB = 2 -- studs the player walks between two points of the way they took
local JUMP = 28 -- further than that at once is a teleport
local START_AT = 1.5 -- studs behind its place before it sets off
local FEET = 2.5 -- studs from the middle of a character down to about its feet
local BODY = 0.8 -- how wide the look ahead is, half
local EYES = 1.5 -- and how high above the ground

local function rootOf(player: Player): BasePart?
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

local function busy(player: Player): boolean
	return player:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true or TravelService.blocked(player) ~= nil
end

-- Is there nothing solid between two points on the ground? Players and animals
-- don't count.
local function clear(from: Vector3, to: Vector3): boolean
	local ignore: { Instance } = {}
	local animals = Workspace:FindFirstChild("FarmAnimals")
	if animals then
		table.insert(ignore, animals)
	end
	for _, player in Players:GetPlayers() do
		if player.Character then
			table.insert(ignore, player.Character)
		end
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true
	params.IgnoreWater = true
	local up = Vector3.new(0, EYES, 0)
	return (to - from).Magnitude < 0.1 or Workspace:Spherecast(from + up, BODY, to - from, params) == nil
end

-- Next to the player, facing the way they do: behind them, or else on whichever
-- side is open.
local function appear(animal: Model, root: BasePart, want: number)
	local look = flat(root.CFrame.LookVector)
	look = if look.Magnitude > 0.01 then look.Unit else Vector3.zAxis
	local feet = root.Position - Vector3.new(0, FEET, 0)
	local at = feet - look * want
	for _, turn in { 0, 45, -45, 90, -90, 135, -135, 180 } do
		local spot = feet - CFrame.Angles(0, math.rad(turn), 0):VectorToWorldSpace(look) * want
		if clear(feet, spot) then
			at = spot
			break
		end
	end
	at = Vector3.new(at.X, AnimalNav.ground(at.X, at.Z, at.Y), at.Z)
	Animals.halt(animal)
	animal:PivotTo(CFrame.lookAt(at, at + look))
end

function LeashService.follow(player: Player, animal: Model, going: () -> boolean)
	local species = animal:GetAttribute("Species") :: string
	local size = Animals.sizeOf(animal)
	local walk = Animals.pace(species, "Walk", size)
	local box = animal:GetExtentsSize()
	local want = math.max(box.X, box.Z) / 2 + LeashService.GAP

	local trail: { Vector3 } = {} -- the way to the player, once it isn't straight
	local leg: Vector3? = nil -- where it is walking to
	local roped, arrived = false, false
	local stoodAt = os.clock()

	local function rope(on: boolean)
		if on ~= roped then
			roped = on
			if on then
				animal:SetAttribute("LedBy", player.UserId)
				CollectionService:AddTag(animal, LeadService.ROPE_TAG)
			else
				CollectionService:RemoveTag(animal, LeadService.ROPE_TAG)
				animal:SetAttribute("LedBy", nil)
			end
		end
	end
	local function stand()
		if leg then
			leg = nil
			Animals.halt(animal)
		end
		stoodAt = os.clock()
	end

	while going() and animal.Parent do
		local root = rootOf(player)
		if not root or busy(player) then
			rope(false)
			stand()
			task.wait(LeashService.TICK)
			continue
		end

		local here = Animals.currentCFrame(animal).Position
		local feet = root.Position - Vector3.new(0, FEET, 0)
		if clear(here, feet) then
			trail = { feet }
		else
			local last = trail[#trail]
			local step = if last then flat(feet - last).Magnitude else 0
			if step > JUMP then
				arrived = false -- they were put somewhere else, so there is no way to follow
			elseif not last or step > CRUMB then
				table.insert(trail, feet)
			end
			-- On to the next point as soon as it can get there.
			while #trail > 1 and (flat(trail[1] - here).Magnitude < 0.5 or clear(here, trail[2])) do
				table.remove(trail, 1)
			end
		end
		local first = trail[1]
		local toFirst = flat(first - here).Magnitude
		local left = toFirst - want -- studs to its place behind them
		for i = 2, #trail do
			left += flat(trail[i] - trail[i - 1]).Magnitude
		end

		if left > LeashService.TOO_FAR or (not arrived and not clear(here, feet)) then
			appear(animal, root, want)
			trail, leg = {}, nil
			stoodAt = os.clock()
		elseif left > START_AT then
			local target = here + flat(first - here).Unit * math.min(left, toFirst)
			target = Vector3.new(target.X, first.Y, target.Z)
			if toFirst > 0.1 and (not leg or flat(target - leg).Magnitude > START_AT) then
				-- It keeps up with any player; its legs go as fast as they can
				-- (Animals.MAX_CLIP_RATE).
				local humanoid = (player.Character :: Model):FindFirstChildOfClass("Humanoid")
				local theirs = if humanoid then humanoid.WalkSpeed else 16
				local top = math.max(theirs * 1.15, walk)
				local speed = math.clamp(left * LeadService.eager(theirs) + walk * 0.5, walk, top)
				animal:PivotTo(Animals.currentCFrame(animal))
				-- Clients pick the clip that suits the speed (Animals.gaitAt).
				Animals.moveTo(animal, target, if speed > walk * 1.6 then "Run" else "Walk", speed)
				leg = target
			end
			stoodAt = os.clock()
		elseif leg and (left < -0.5 or animal:GetAttribute("MoveStart") == nil) then
			stand()
		elseif not leg and os.clock() - stoodAt > LeashService.GRAZE_AFTER and animal:GetAttribute("AnimalState") == "Idle" then
			Animals.setState(animal, "Graze")
		end
		arrived = true
		rope(true)
		task.wait(LeashService.TICK)
	end

	if animal.Parent then
		rope(false)
		Animals.halt(animal)
	end
end

return LeashService
