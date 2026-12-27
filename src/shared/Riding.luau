--!strict
-- Riding your own animals: which ones can carry a player, where the rider sits and how fast
-- they go. The server's side is RideService, the rider's own is src/client/Riding.luau.
--
--   Riding.seat(model) -> Seat?          at the animal's real size; nil: nothing to sit on
--   Riding.canCarry(model) -> boolean    big enough for a player
--   Riding.speedFactor(model) -> number  times the rider's own running speed
--   Riding.gateReach(model) -> number    studs along the ground from the rider to a gate they can open
--   Riding.pose(seat) -> clip, clip?, number   how the rider's legs go: the second clip takes that share
--   Riding.sitting(character) -> number  studs from what they sit on up to the middle of their root part

local Animals = require(script.Parent.Animals)
local AnimalNav = require(script.Parent.AnimalNav)
local BarnGate = require(script.Parent.BarnGate)
local AnimalSeats = require(script.Parent.Config.AnimalSeats)

local Riding = {}

-- Studs from the ground to the top of its back. Lower, and the rider's feet drag along the
-- ground; 0 makes every animal with a seat rideable. What counts is its real height, so a
-- big one of a small species can be ridden too.
Riding.MIN_SEAT = 2

-- The rider's own speed counts for every animal, so training it is never wasted: a slow one
-- is a little faster than walking, the fastest half as fast again.
local FASTEST = 28 -- studs/s of a fleeing animal that gives all of the bonus
local BONUS = 0.5

-- How far the Mount_Bob clip goes either way, and Mount_Lift up, at full weight (BOB in
-- assets/animation/mount_r15.py).
Riding.BOB = 4

-- From a narrow back to a broad one, in the order of a seat's `fits`; Mount_Front on any broader.
local STRADDLE = { "Mount_Close", "Mount_Round", "Mount_Broad" }
local SQUEEZE = 1.1 -- this much bigger than Mount_Broad fits still does
local FRONT_LIFT = 0.3 -- studs; the thighs lie on the back then (mount_r15.py has it too)

Riding.RIDER = "RiddenBy" -- on the animal: its rider's UserId
Riding.RIDING = "Riding" -- on the player: the animal's uid
Riding.SPEED = "RideSpeed" -- on the character: speedFactor, for LevelService

export type Seat = {
	height: number, -- the top of its back above the ground, in the gait that holds it lowest
	lift: number, -- how much higher the rider sits, for their legs
	z: number, -- behind the middle of its feet
	half: number, -- half its width there
	scale: number, -- of the model, for `fits` and `bob`
	fits: { number },
	bob: { [string]: AnimalSeats.Bob },
}

function Riding.seat(model: Model): Seat?
	local variant = tostring(model:GetAttribute("Variant") or model.Name)
	local at = AnimalSeats[variant] or AnimalSeats[Animals.speciesOf(variant)]
	if not at then
		return nil
	end
	local scale = Animals.modelScale(model)
	local lift = if scale > at.fits[#at.fits] * SQUEEZE then FRONT_LIFT else 0
	return { height = at.height * scale, lift = lift, z = at.z * scale, half = at.half * scale, scale = scale, fits = at.fits, bob = at.bob }
end

function Riding.pose(seat: Seat): (string, string?, number)
	if seat.lift > 0 then
		return "Mount_Front", nil, 0
	end
	local before = 0
	for i, fits in seat.fits do
		if seat.scale <= fits then
			if i == 1 then
				break
			end
			return STRADDLE[i - 1], STRADDLE[i], (seat.scale - before) / (fits - before)
		end
		before = fits
	end
	return if before == 0 then STRADDLE[1] else STRADDLE[#STRADDLE], nil, 0
end

function Riding.canCarry(model: Model): boolean
	local seat = Riding.seat(model)
	return seat ~= nil and seat.height >= Riding.MIN_SEAT
end

function Riding.speedFactor(model: Model): number
	local flee = Animals.pace(model:GetAttribute("Species") :: string, "Flee", Animals.sizeOf(model))
	return 1 + BONUS * math.min(1, flee / FASTEST)
end

-- Its nose is at the gate long before its rider is.
local LONGEST = 40
function Riding.gateReach(model: Model): number
	local body = AnimalNav.body(model)
	return math.min(BarnGate.REACH + body.side + body.spine, LONGEST)
end

function Riding.sitting(character: Model): number
	local root = character:FindFirstChild("HumanoidRootPart")
	local lower = character:FindFirstChild("LowerTorso")
	local joint = lower and lower:FindFirstChild("Root")
	if lower and lower:IsA("BasePart") and joint and joint:IsA("Motor6D") then
		return joint.C1.Y - joint.C0.Y + lower.Size.Y / 2
	end
	return if root and root:IsA("BasePart") then root.Size.Y / 2 else 1
end

return Riding
