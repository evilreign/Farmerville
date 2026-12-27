--!strict
-- Carries a player on the back of one of their own animals. FarmAnimalService decides who
-- rides what, and what happens to the animal before and after.
--
--   RideService.refusal(player, animal) -> string?     why they can't get on right now
--   RideService.ride(player, animal, going) -> Ending  yields until they are off, or going() is false
--   RideService.isOn(player, animal) -> boolean
--   RideService.animalOf(player) -> Model?
--   RideService.getOff(player, beside)                 at once. beside: puts them on the ground next to it
--
-- The player's own Humanoid stays what moves, so keyboard, touch, gamepad, jumping, the camera
-- and what others see all work as on foot. It is held up at the height of the animal's back
-- (HipHeight), and the animal hangs from it on welds without any weight or collisions. So
-- nothing here runs per frame, and the animal can't lag behind its rider.
--
-- A box as high as the animal's back goes along, or they would glide over fences. It is no
-- wider than a gate lets through, and stays off the ground for slopes and steps.
--
-- The rider's client steers and animates (src/client/Riding.luau); Riding.RIDER on the animal
-- keeps AnimalAnimator from moving it.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Animals = require(Shared.Animals)
local AnimalNav = require(Shared.AnimalNav)
local Riding = require(Shared.Riding)
local Ground = require(Shared.Util.Ground)
local TrainingConfig = require(Shared.Training.Config)

local LevelService = require(script.Parent.LevelService)
local TravelService = require(script.Parent.TravelService)

local RideService = {}

RideService.REACH = 25 -- studs from the animal's body to get on
RideService.TICK = 0.25

local HEAD = 4 -- studs a sitting player needs over the animal's back
local BODY_WIDTH = 3 -- of the box, at most: fence gates are 6 wide, the barn's small doors too
local BODY_CLEAR = 2 -- studs the box stays off the ground, at most
local ABYSS = 80 -- studs above where Roblox deletes what falls: the animal must be off by then

-- off: they got off, or something took them off. stopped: going() said so. fell: over the edge
export type Ending = "off" | "stopped" | "fell"

type Ride = {
	player: Player,
	character: Model,
	humanoid: Humanoid,
	root: BasePart,
	animal: Model,
	hip: number, -- the Humanoid's own HipHeight
	made: { Instance }, -- welds and the box
	parts: { BasePart }, -- the animal's
	died: RBXScriptConnection,
}

local rides: { [Player]: Ride } = {}

local function bodyOf(player: Player): (Model?, Humanoid?, BasePart?)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if character and character.Parent and humanoid and humanoid.Health > 0 and root and root:IsA("BasePart") then
		return character, humanoid, root
	end
	return nil, nil, nil
end

local function upright(cf: CFrame): CFrame
	local look = Vector3.new(cf.LookVector.X, 0, cf.LookVector.Z)
	return if look.Magnitude > 0.01 then CFrame.lookAt(cf.Position, cf.Position + look) else CFrame.new(cf.Position)
end

-- What is solid to a player. Other players and animals don't count.
local function solid(): RaycastParams
	local ignore: { Instance } = {}
	local animals = Workspace:FindFirstChild("FarmAnimals")
	if animals then
		table.insert(ignore, animals)
	end
	for _, other in Players:GetPlayers() do
		if other.Character then
			table.insert(ignore, other.Character)
		end
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true
	params.IgnoreWater = true
	return params
end

function RideService.refusal(player: Player, animal: Model): string?
	local name = tostring(animal:GetAttribute("AnimalName") or "This animal")
	local seat = Riding.seat(animal)
	if not seat then
		return name .. " has no back to sit on."
	elseif not Riding.canCarry(animal) then
		return name .. " is too small to carry you."
	end
	local character, _, root = bodyOf(player)
	if not character or not root or player:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true then
		return "You can't ride right now."
	end
	local why = TravelService.blocked(player)
	if why then
		return why
	end
	local at = Animals.currentCFrame(animal)
	local away = Vector3.new(at.X - root.Position.X, 0, at.Z - root.Position.Z).Magnitude
	if away > RideService.REACH + AnimalNav.body(animal).side then
		return "Walk up to " .. name .. " first."
	end
	-- From just over its feet, so that a floor right over its back counts as well.
	local from = (at * CFrame.new(0, 1.5, seat.z)).Position
	if Workspace:Spherecast(from, 0.8, Vector3.new(0, seat.height + HEAD - 1.5, 0), solid()) then
		return "There's no room to sit on " .. name .. " here. Take it outside on the leash first."
	end
	return nil
end

function RideService.isOn(player: Player, animal: Model): boolean
	local ride = rides[player]
	return ride ~= nil and ride.animal == animal
end

function RideService.animalOf(player: Player): Model?
	local ride = rides[player]
	return ride and ride.animal
end

local function weld(ride: Ride, part: BasePart, offset: CFrame)
	local w = Instance.new("Weld")
	w.Name = "RideWeld"
	w.Part0 = ride.root
	w.Part1 = part
	w.C0 = offset
	w.Parent = part
	table.insert(ride.made, w)
end

local function getOn(player: Player, animal: Model): boolean
	local character, humanoid, root = bodyOf(player)
	local seat = Riding.seat(animal)
	if not character or not humanoid or not root or not seat then
		return false
	end
	RideService.getOff(player, false) -- one at a time
	Animals.halt(animal) -- also what it was in the middle of would move it later on
	local at = upright(animal:GetPivot())
	animal:PivotTo(at)
	local lift = seat.height + seat.lift + Riding.sitting(character)
	local rootAt = at * CFrame.new(0, lift, seat.z)

	local ride: Ride = {
		player = player,
		character = character,
		humanoid = humanoid,
		root = root,
		animal = animal,
		hip = humanoid.HipHeight,
		made = {},
		parts = {},
		died = humanoid.Died:Connect(function()
			RideService.getOff(player, false) -- before the character comes apart
		end),
	}
	rides[player] = ride
	-- First, so that no client still moves the animal once it hangs from the rider.
	animal:SetAttribute(Riding.RIDER, player.UserId)
	player:SetAttribute(Riding.RIDING, animal:GetAttribute("AnimalUid"))

	humanoid.Sit = false
	character:PivotTo(rootAt)
	-- For R15, HipHeight is from the ground to the root part's underside; R6 adds its legs.
	humanoid.HipHeight = lift - root.Size.Y / 2 - (if humanoid.RigType == Enum.HumanoidRigType.R6 then 2 else 0)

	for _, part in animal:GetDescendants() do
		if part:IsA("BasePart") then
			part.Massless = true
			part.RootPriority = -127 -- the character's root part stays the one that moves it all
			weld(ride, part, rootAt:ToObjectSpace(part.CFrame))
			table.insert(ride.parts, part)
		end
	end
	for _, part in ride.parts do
		part.Anchored = false
	end

	local clear = math.min(BODY_CLEAR, seat.height * 0.35)
	local box = Instance.new("Part")
	box.Name = "RideBody"
	box.Size = Vector3.new(math.min(BODY_WIDTH, seat.half * 2), seat.height - clear, BODY_WIDTH)
	box.Transparency = 1
	box.CanTouch = false
	box.CanQuery = false
	box.CastShadow = false
	box.Massless = true
	box.RootPriority = -127
	box.CustomPhysicalProperties = PhysicalProperties.new(0.7, 0, 0, 100, 1) -- slides along walls
	local offset = CFrame.new(0, (seat.height + clear) / 2 - lift, 0)
	box.CFrame = rootAt * offset
	weld(ride, box, offset)
	box.Parent = character
	table.insert(ride.made, box)

	character:SetAttribute(Riding.SPEED, Riding.speedFactor(animal))
	LevelService.refreshRunSpeed(player)
	return true
end

-- An open spot next to the animal: at its left as from a horse, or wherever there is one.
local function spotBeside(animal: Model, at: CFrame): Vector3
	local side = AnimalNav.body(animal).side + 1
	local from = at.Position + Vector3.new(0, 2.5, 0)
	local params = solid()
	for _, turn in { 90, -90, 180, 0 } do
		local way = (at * CFrame.Angles(0, math.rad(turn), 0)).LookVector * side
		if not Workspace:Spherecast(from, 1, way, params) then
			local spot = at.Position + way
			return Vector3.new(spot.X, AnimalNav.ground(spot.X, spot.Z, at.Y), spot.Z)
		end
	end
	return at.Position -- where it stands itself: nobody bumps into an animal
end

function RideService.getOff(player: Player, beside: boolean)
	local ride = rides[player]
	if not ride then
		return
	end
	rides[player] = nil
	ride.died:Disconnect()
	local animal = ride.animal
	local at = upright(animal:GetPivot())
	for _, thing in ride.made do
		thing:Destroy()
	end
	for _, part in ride.parts do
		part.Anchored = true
		part.Massless = false
		part.RootPriority = 0
	end
	at = at.Rotation + Vector3.new(at.X, AnimalNav.ground(at.X, at.Z, at.Y), at.Z)
	animal:PivotTo(at)

	ride.humanoid.HipHeight = ride.hip
	ride.character:SetAttribute(Riding.SPEED, nil)
	if player.Character == ride.character then
		LevelService.refreshRunSpeed(player)
		if beside and ride.humanoid.Health > 0 then
			ride.character:PivotTo(Ground.characterCFrame(ride.character, spotBeside(animal, at), at.LookVector))
			ride.root.AssemblyLinearVelocity = Vector3.zero
		end
	end
	player:SetAttribute(Riding.RIDING, nil)
	animal:SetAttribute(Riding.RIDER, nil) -- last: from here on clients move it again
end

function RideService.ride(player: Player, animal: Model, going: () -> boolean): Ending
	if RideService.refusal(player, animal) ~= nil or not getOn(player, animal) then
		return "off"
	end
	local ride = rides[player]
	while rides[player] == ride do
		if ride.root.Position.Y < Workspace.FallenPartsDestroyHeight + ABYSS then
			RideService.getOff(player, false)
			return "fell"
		elseif not going() then
			RideService.getOff(player, true)
			return "stopped"
		end
		task.wait(RideService.TICK)
	end
	return "off"
end

return RideService
