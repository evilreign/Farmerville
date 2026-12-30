--!strict
-- Carries a player on the back of one of their own animals. FarmAnimalService decides who
-- rides what, and what happens to the animal before and after.
--
--   RideService.refusal(player, animal) -> string?     why they can't get on right now
--   RideService.ride(player, animal, going) -> Ending  yields until they are off, or going() is false
--   RideService.isOn(player, animal) -> boolean
--   RideService.animalOf(player) -> Model?
--   RideService.getOff(player, beside)                 at once. beside: puts them on the ground next to it
--   RideService.hopOff(player, beside)                 the same for a passenger
--   RideService.isGuest(player) -> boolean
--   RideService.putDown(player, ground)                the rider and their animal, on that spot
--   RideService.travel(player, spot) -> boolean        the same with their passengers, far away: near `spot` (on
--                                                      the ground) where the animal has room, facing its way
--   RideService.guestsOf(player) -> { Player }         who sits behind this rider
--
-- Requests: HopOn { rider }     sit behind another player (their UserId) on the animal they ride
--           HopOff {}
--           RideAlone { alone } a rider wants no passengers; those they have get off
--
-- The player's own Humanoid stays what moves, so keyboard, touch, gamepad, jumping, the camera
-- and what others see all work as on foot. It is held up at the height of the animal's back
-- (HipHeight), and the animal hangs from it on welds without any weight or collisions. So
-- nothing here runs per frame, and the animal can't lag behind its rider.
--
-- A box as high as the animal's back goes along, or they would glide over fences. It is no
-- wider than a gate lets through, and stays off the ground for slopes and steps.
--
-- Passengers sit behind the rider wherever its back has room (Riding.guests). They hang from the
-- rider's root part too, sitting and without weight, so the rider's client moves them all.
-- They get off by jumping or with their button. When the ride ends for whatever reason they
-- are put on the ground first. They only come along with My Farm and Market (RideService.travel).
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
local Sitting = require(Shared.Util.Sitting)
local TrainingConfig = require(Shared.Training.Config)

local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)
local TravelService = require(script.Parent.TravelService)

local RideService = {}

RideService.REACH = 25 -- studs from the animal's body to get on
RideService.TICK = 0.25

local HEAD = 4 -- studs a sitting player needs over the animal's back
local BODY_WIDTH = 3 -- of the box, at most: fence gates are 6 wide, the barn's small doors too
local BODY_CLEAR = 2 -- studs the box stays off the ground, at most
local ABYSS = 80 -- studs above where Roblox deletes what falls: the animal must be off by then
local LOOK_AHEAD = 0.6 -- seconds of falling that count as done: at the bottom that is 250 studs
local STEP_BACK, FURTHEST = 4, 120 -- studs: where a big animal looks for room when it travels
local ASIDE = { 0, 8, -8, 16, -16, 24, -24 }
local UNDER = 5000 -- studs down without anything solid: they are under the map

-- off: they got off, or something took them off. stopped: going() said so. fell: over the edge
export type Ending = "off" | "stopped" | "fell"

type Guest = {
	player: Player,
	character: Model,
	humanoid: Humanoid,
	root: BasePart,
	place: number,
	z: number, -- where along the animal
	hip: number,
	weld: Weld,
	light: { BasePart }, -- parts made massless
	conns: { RBXScriptConnection },
}

type Ride = {
	player: Player,
	character: Model,
	humanoid: Humanoid,
	root: BasePart,
	animal: Model,
	hip: number, -- the Humanoid's own HipHeight
	jump: { height: number, power: number }, -- and its own JumpHeight and JumpPower
	made: { Instance }, -- welds and the box
	parts: { BasePart }, -- the animal's
	died: RBXScriptConnection,
	lift: number, -- its root part over the animal's feet
	z: number, -- and behind the middle of them
	guests: { [number]: Guest }, -- by place
}

local rides: { [Player]: Ride } = {}
local guestOf: { [Player]: Ride } = {}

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
		return name .. " is too small for a saddle."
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
	if Workspace:Spherecast(from, 0.8, Vector3.new(0, seat.height + seat.saddle + HEAD - 1.5, 0), solid()) then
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

function RideService.isGuest(player: Player): boolean
	return guestOf[player] ~= nil
end

function RideService.putDown(player: Player, ground: Vector3)
	local ride = rides[player]
	if ride then
		-- The animal and the passengers hang from the root part and come along.
		ride.root.CFrame = upright(ride.root.CFrame).Rotation + ground + Vector3.new(0, ride.lift + 0.2, 0)
		ride.root.AssemblyLinearVelocity = Vector3.zero
	end
end

function RideService.guestsOf(player: Player): { Player }
	local ride, list = rides[player], {}
	for _, guest in if ride then ride.guests else {} do
		table.insert(list, guest.player)
	end
	return list
end

-- Nothing solid where the animal and the people on it would be? `at`: its feet.
local function hasRoom(body: { side: number, spine: number, height: number }, top: number, at: CFrame, params: RaycastParams): boolean
	local low = math.max(1.5, body.height * 0.15) -- steps, kerbs and the roll of the meadow don't matter
	local slab = Vector3.new(body.side * 2, 1, (body.side + body.spine) * 2)
	return Workspace:Blockcast(at + Vector3.new(0, top, 0), slab, Vector3.new(0, low + 0.5 - top, 0), params) == nil
end

-- The nearest to `spot` with room for the animal, going back from what it faces: out of the
-- market or away from the farm, over open land. `spot` itself when there is none.
local function landing(ride: Ride, spot: CFrame): CFrame
	local body, params = AnimalNav.body(ride.animal), solid()
	local top = math.max(body.height, ride.lift + HEAD)
	for back = 0, FURTHEST, STEP_BACK do
		for _, aside in ASIDE do
			if math.abs(aside) > back then
				continue
			end
			local at = spot * CFrame.new(aside, 0, back)
			at += Vector3.new(0, AnimalNav.ground(at.X, at.Z, spot.Y) - at.Y, 0)
			if hasRoom(body, top, at, params) then
				return at
			end
		end
	end
	return spot
end

function RideService.travel(player: Player, spot: CFrame): boolean
	local ride = rides[player]
	if not ride then
		return false
	end
	local at = landing(ride, upright(spot))
	-- The rider's client steers: without this it would turn the animal straight back.
	player:SetAttribute(Riding.FACING, Vector2.new(math.atan2(-at.LookVector.X, -at.LookVector.Z), os.clock()))
	ride.root.CFrame = at * CFrame.new(0, ride.lift + 0.2, ride.z)
	ride.root.AssemblyLinearVelocity = Vector3.zero
	return true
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
	RideService.hopOff(player, false)
	Animals.halt(animal) -- also what it was in the middle of would move it later on
	local at = upright(animal:GetPivot())
	animal:PivotTo(at)
	local lift = seat.height + seat.lift + seat.saddle + Riding.sitting(character)
	local rootAt = at * CFrame.new(0, lift, seat.z)

	local ride: Ride = {
		player = player,
		character = character,
		humanoid = humanoid,
		root = root,
		animal = animal,
		hip = humanoid.HipHeight,
		jump = { height = humanoid.JumpHeight, power = humanoid.JumpPower },
		made = {},
		parts = {},
		lift = lift,
		z = seat.z,
		guests = {},
		died = humanoid.Died:Connect(function()
			RideService.getOff(player, false) -- before the character comes apart
		end),
	}
	rides[player] = ride
	-- First, so that no client still moves the animal once it hangs from the rider.
	animal:SetAttribute(Riding.RIDER, player.UserId)
	player:SetAttribute(Riding.RIDING, animal:GetAttribute("AnimalUid"))

	Sitting.standUp(humanoid)
	character:PivotTo(rootAt)
	-- For R15, HipHeight is from the ground to the root part's underside; R6 adds its legs.
	humanoid.HipHeight = lift - root.Size.Y / 2 - (if humanoid.RigType == Enum.HumanoidRigType.R6 then 2 else 0)
	-- Both, because UseJumpPower says which one counts. Power is the speed it takes off with.
	local higher = Riding.jumpFactor(animal)
	humanoid.JumpHeight = ride.jump.height * higher
	humanoid.JumpPower = ride.jump.power * math.sqrt(higher)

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
-- `at`: the animal, or the place on it they come from.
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
	for _, guest in table.clone(ride.guests) do
		RideService.hopOff(guest.player, true) -- while the animal is still where they were
	end
	rides[player] = nil
	ride.died:Disconnect()
	local animal = ride.animal
	local at = upright(animal:GetPivot())
	for _, thing in ride.made do
		thing:Destroy()
	end
	local broken = false
	for _, part in ride.parts do
		broken = broken or part.Parent == nil
		part.Anchored = true
		part.Massless = false
		part.RootPriority = 0
	end
	at = at.Rotation + Vector3.new(at.X, AnimalNav.ground(at.X, at.Z, at.Y), at.Z)
	animal:PivotTo(at)

	ride.humanoid.HipHeight = ride.hip
	ride.humanoid.JumpHeight = ride.jump.height
	ride.humanoid.JumpPower = ride.jump.power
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
	if broken then
		animal:Destroy() -- Roblox deleted some of it: FarmAnimalService makes it anew
	end
end

-------------------------------------------------------------------------------
-- Passengers
-------------------------------------------------------------------------------
local function countGuests(ride: Ride)
	local n = 0
	for _ in ride.guests do
		n += 1
	end
	ride.animal:SetAttribute(Riding.GUESTS, if n > 0 then n else nil)
end

-- Why they can't hop on, or the ride and the first free place.
local function placeFor(player: Player, rider: Player?): (string?, Ride?, number)
	local ride = rider and rides[rider]
	if not rider or not ride then
		return "They aren't riding any more.", nil, 0
	elseif rider == player or rides[player] then
		return "Get off your animal first.", nil, 0
	elseif rider:GetAttribute(Riding.ALONE) then
		return rider.DisplayName .. " is riding alone.", nil, 0
	end
	local character, _, root = bodyOf(player)
	if not character or not root or player:GetAttribute(TrainingConfig.BUSY_ATTRIBUTE) == true then
		return "You can't ride right now.", nil, 0
	end
	local why = TravelService.blocked(player)
	if why then
		return why, nil, 0
	end
	local at, body = ride.animal:GetPivot(), AnimalNav.body(ride.animal)
	local away = Vector3.new(at.X - root.Position.X, 0, at.Z - root.Position.Z).Magnitude
	-- Some more than their own client allows, because it is on the move.
	if away > body.side + body.spine + Riding.HOP_REACH * 2 then
		return "Walk up to the animal first.", nil, 0
	end
	for place = 1, Riding.guests(ride.animal) do
		if not ride.guests[place] then
			return nil, ride, place
		end
	end
	return "There's no room left on its back.", nil, 0
end

local function hopOn(player: Player, rider: Player?): string?
	if rider and rides[rider] and guestOf[player] == rides[rider] then
		return nil -- already there
	end
	local why, ride, place = placeFor(player, rider)
	local character, humanoid, root = bodyOf(player)
	local seat = ride and Riding.guestSeat(ride.animal, place)
	if why or not ride or not character or not humanoid or not root or not seat then
		return why or "You can't ride right now."
	end
	RideService.hopOff(player, false)
	Sitting.standUp(humanoid) -- from a swing
	local up = seat.height + seat.lift + seat.saddle + Riding.sitting(character)
	local offset = CFrame.new(0, up - ride.lift, seat.z - ride.z)
	local guest: Guest = {
		player = player,
		character = character,
		humanoid = humanoid,
		root = root,
		place = place,
		z = seat.z,
		hip = humanoid.HipHeight,
		weld = Instance.new("Weld"),
		light = {},
		conns = {},
	}
	ride.guests[place] = guest
	guestOf[player] = ride
	for _, part in character:GetDescendants() do
		if part:IsA("BasePart") and not part.Massless then
			part.Massless = true
			table.insert(guest.light, part)
		end
	end
	root.RootPriority = -127 -- the rider's stays the one that moves them all
	humanoid.HipHeight = ride.humanoid.HipHeight -- the clips are stretched by it (client Riding.luau)
	humanoid.Sit = true
	character:PivotTo(ride.root.CFrame * offset)
	guest.weld.Name = "RideWeld"
	guest.weld.Part0 = ride.root
	guest.weld.Part1 = root
	guest.weld.C0 = offset
	guest.weld.Parent = root
	pcall(function()
		ride.root:SetNetworkOwner(ride.player)
	end)
	table.insert(guest.conns, humanoid.Died:Connect(function()
		RideService.hopOff(player, false)
	end))
	table.insert(guest.conns, humanoid:GetPropertyChangedSignal("Sit"):Connect(function()
		if not humanoid.Sit then
			RideService.hopOff(player, true) -- they jumped
		end
	end))
	player:SetAttribute(Riding.PLACE, place)
	player:SetAttribute(Riding.WITH, ride.player.UserId)
	countGuests(ride)
	return nil
end

function RideService.hopOff(player: Player, beside: boolean)
	local ride = guestOf[player]
	if not ride then
		return
	end
	guestOf[player] = nil
	player:SetAttribute(Riding.SPOT, nil)
	for place, guest in table.clone(ride.guests) do
		if guest.player ~= player then
			continue
		end
		ride.guests[place] = nil
		for _, conn in guest.conns do
			conn:Disconnect()
		end
		guest.weld:Destroy()
		for _, part in guest.light do
			part.Massless = false
		end
		guest.root.RootPriority = 0
		guest.humanoid.HipHeight = guest.hip
		guest.humanoid.Sit = false
		if player.Character == guest.character and guest.humanoid.Health > 0 then
			if beside then
				local at = upright(ride.animal:GetPivot())
				local spot = Ground.characterCFrame(guest.character, spotBeside(ride.animal, at * CFrame.new(0, 0, guest.z)), at.LookVector)
				guest.character:PivotTo(spot)
				guest.root.AssemblyLinearVelocity = Vector3.zero
				player:SetAttribute(Riding.SPOT, spot) -- their client goes there too
			end
			pcall(function()
				guest.root:SetNetworkOwner(player)
			end)
		end
	end
	player:SetAttribute(Riding.WITH, nil)
	player:SetAttribute(Riding.PLACE, nil)
	countGuests(ride)
end

Players.PlayerRemoving:Connect(function(player)
	RideService.hopOff(player, false)
end)

Net.register("HopOn", function(player: Player, payload: any)
	local id = Net.check.int(payload.rider, -1e15, 1e15)
	local rider = nil
	for _, other in Players:GetPlayers() do
		if id and other.UserId == id then
			rider = other
		end
	end
	local why = hopOn(player, rider)
	return if why then Net.fail(why) else { ok = true, noStateChange = true }
end)

Net.register("HopOff", function(player: Player)
	RideService.hopOff(player, true)
	return { ok = true, noStateChange = true }
end)

Net.register("RideAlone", function(player: Player, payload: any)
	local alone = payload.alone == true
	player:SetAttribute(Riding.ALONE, if alone then true else nil)
	local ride = rides[player]
	if alone and ride then
		for _, guest in table.clone(ride.guests) do
			RideService.hopOff(guest.player, true)
		end
	end
	return { ok = true, noStateChange = true }
end)

-- Went through the ground: there is ground over them and nothing under them. Where it is.
local function groundOver(ride: Ride): Vector3?
	local at = ride.root.Position
	local y = Ground.terrainY(at.X, at.Z)
	if not y or at.Y > y or Workspace:Raycast(at, Vector3.new(0, -UNDER, 0), solid()) then
		return nil
	end
	return Vector3.new(at.X, y, at.Z)
end

function RideService.ride(player: Player, animal: Model, going: () -> boolean): Ending
	if RideService.refusal(player, animal) ~= nil or not getOn(player, animal) then
		return "off"
	end
	local ride = rides[player]
	while rides[player] == ride do
		local over = groundOver(ride)
		local falling = math.min(0, ride.root.AssemblyLinearVelocity.Y) * LOOK_AHEAD
		if not going() then
			RideService.getOff(player, animal.Parent ~= nil)
			return "stopped"
		elseif over then
			RideService.putDown(player, over)
		elseif ride.root.Position.Y + falling < Workspace.FallenPartsDestroyHeight + ABYSS then
			RideService.getOff(player, false)
			return "fell"
		end
		task.wait(RideService.TICK)
	end
	return "off"
end

return RideService
