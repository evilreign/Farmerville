--!strict
-- Riding your own animals: which ones can carry a player, where the rider sits and how fast
-- they go. The server's side is RideService, the rider's own is src/client/Riding.luau.
--
--   Riding.seat(model) -> Seat?          at the animal's real size; nil: nothing to sit on
--   Riding.guests(model) -> number       how many can sit behind its rider
--   Riding.guestSeat(model, n) -> Seat?  the n-th place behind the rider, from 1 on
--   Riding.canCarry(model) -> boolean    big enough for a saddle that fits a player
--   Riding.speedFactor(model) -> number  times the rider's own running speed
--   Riding.jumpFactor(model) -> number   times as high as the rider jumps on foot
--   Riding.gateReach(model) -> number    studs along the ground from the middle of the animal to a gate its rider can open
--   Riding.pose(seat) -> clip, clip?, number   how the rider's legs go: the second clip takes that share
--   Riding.sitting(character) -> number  studs from what they sit on up to the middle of their root part

local Animals = require(script.Parent.Animals)
local AnimalNav = require(script.Parent.AnimalNav)
local BarnGate = require(script.Parent.BarnGate)
local AnimalSeats = require(script.Parent.Config.AnimalSeats)
local AnimationIds = require(script.Parent.Chase.AnimationIds)
local Saddles = require(script.Parent.Saddles)
local Hips = require(script.Parent.Util.Hips)

local Riding = {}

-- Studs from the ground to the top of its back. Lower, and the rider's feet drag along the
-- ground; 0 makes every animal with a seat rideable. What counts is its real height, so a
-- big one of a small species can be ridden too. Its saddle has to fit a player as well: `least`
-- in SaddleShapes.
Riding.MIN_SEAT = 2

-- The rider's own speed counts for every animal, so training it is never wasted: a slow one
-- is a little faster than walking, the fastest half as fast again.
local FASTEST = 28 -- studs/s of a fleeing animal that gives all of the bonus
local BONUS = 0.5

-- The bigger, the higher it jumps: with the square root of how high its back is, as speed grows
-- with size. The lowest that can be ridden jumps as high as its rider does on foot, a horse 1.7
-- times and an elephant 2.3 times. More than MOST would only be a long time in the air.
local MOST = 5

-- The clips that move the rider with the animal's back (assets/animation/mount_r15.py), in the
-- order of the sines in AnimalSeats: how far each goes either way at full weight, and whether
-- that is in studs, which grow with the animal, or in degrees, which don't.
--
-- There are two sizes of each. Roblox drops a track that weighs less than 0.001, so in the
-- big ones an animal's breathing would be lost; and together they may not weigh over 1, so
-- the small ones can't throw anybody as high as a giant does.
Riding.BIG = { suffix = "", bob = 20, tilt = 90 }
Riding.SMALL = { suffix = "_Small", bob = 4, tilt = 20 }
Riding.MOVES = {
	{ clip = "Mount_Bob", studs = true },
	{ clip = "Mount_Bob2", studs = true },
	{ clip = "Mount_Sway", studs = true },
	{ clip = "Mount_Surge", studs = true },
	{ clip = "Mount_Rock", studs = false },
	{ clip = "Mount_Roll", studs = false },
}
export type Reach = typeof(Riding.BIG)
-- What it does under a rider in place of Idle, where that would throw them off: a meerkat
-- stands up on its hind legs. Its Idle in AnimalSeats is measured on this.
Riding.STILL = { Meerkat = "Graze" } :: { [string]: string }
Riding.LIFT = "Mount_Lift" -- holds them `bob` studs up

-- From a narrow back to a broad one, in the order of a seat's `fits`; Mount_Front on any broader.
local STRADDLE = { "Mount_Close", "Mount_Round", "Mount_Broad", "Mount_Wide" }
Riding.SEATS = { "Mount_Close", "Mount_Round", "Mount_Broad", "Mount_Wide", "Mount_Front", "Mount_Uphill", "Mount_Downhill" }
local BROAD = 3
local SQUEEZE = 1.1 -- this much bigger than Mount_Broad fits still does
local SPREAD = 1.4 -- this much bigger, and the legs are all the way in Mount_Wide
Riding.WIDE = AnimationIds.Mount_Wide > 0 -- until it is uploaded those animals take Mount_Front
-- Where the back goes up or down ahead of them, Mount_Front mixes with these, made for so many degrees.
local UPHILL, DOWNHILL = 60, -30
local HEELS = { 1.3, 1.6, 1.9, 2.2 } -- studs ahead of the rider that their legs rest on
local FRONT_LIFT = 0.3 -- studs; the thighs lie on the back then (mount_r15.py has it too)

Riding.RIDER = "RiddenBy" -- on the animal: its rider's UserId
Riding.RIDING = "Riding" -- on the player: the animal's uid
Riding.SPEED = "RideSpeed" -- on the character: speedFactor, for LevelService
Riding.WITH = "RidingWith" -- on a passenger: the UserId of the rider they sit behind
Riding.PLACE = "RidePlace" -- on a passenger: which place, from 1 on
Riding.SPOT = "RideSpot" -- on a passenger who gets off: the CFrame beside the animal to stand at
Riding.FACING = "RideFacing" -- on a rider the server has moved: Vector2(the yaw to go on with, when)
Riding.GUESTS = "RideGuests" -- on the animal: how many passengers it has now
Riding.ALONE = "RideAlone" -- on a player: they take no passengers

Riding.MAX_GUESTS = 7
local GAP = 1.6 -- studs from one to the next, each with their legs down the sides
local GAP_FRONT = 2.6 -- when somebody has their legs ahead
local HIPS = 0.4 -- studs before and behind the middle of a passenger that rest on what is under them
Riding.HOP_REACH = 7 -- studs from its body to hop on

export type Seat = {
	height: number, -- the top of its back above the ground, in the gait that holds it lowest
	lift: number, -- how much higher the rider sits, for their legs
	saddle: number, -- and for the saddle under them
	z: number, -- behind the middle of its feet
	half: number, -- half its width there
	scale: number, -- of the model, for `fits` and `bob`
	slope: number, -- degrees its back goes up under legs that go ahead
	fits: { number },
	bob: { [string]: AnimalSeats.Bob },
}

local function variantOf(model: Model): string
	return tostring(model:GetAttribute("Variant") or model.Name)
end

local function measured(model: Model): AnimalSeats.Seat?
	local variant = variantOf(model)
	return Saddles.seats(variant) or AnimalSeats[variant] or AnimalSeats[Animals.speciesOf(variant)]
end

-- How high its back is at rest, at z.
local function topAt(back: AnimalSeats.Back, z: number): number
	local tops = back.tops
	local n = math.clamp((z - back.from) / back.step + 1, 1, #tops)
	local i = math.min(#tops - 1, math.floor(n))
	return tops[i] + (tops[i + 1] - tops[i]) * (n - i)
end

local function slopeAt(back: AnimalSeats.Back, z: number, scale: number): number
	local top, steepest = topAt(back, z), -math.huge
	for _, ahead in HEELS do
		steepest = math.max(steepest, math.deg(math.atan2((topAt(back, z - ahead / scale) - top) * scale, ahead)))
	end
	return math.clamp(steepest, DOWNHILL, UPHILL)
end

-- The biggest size with a leg down either side.
local function straddled(fits: { number }): number
	return math.max(fits[BROAD] * SQUEEZE, if Riding.WIDE then fits[#fits] else 0)
end

local function scaled(at: AnimalSeats.Place, from: AnimalSeats.Seat, scale: number, saddle: number): Seat
	local lift = if scale > straddled(at.fits) then FRONT_LIFT else 0
	return {
		height = at.height * scale,
		lift = lift,
		saddle = saddle * scale,
		z = at.z * scale,
		half = from.half * scale,
		scale = scale,
		slope = if lift > 0 then slopeAt(from.back, at.z, scale) else 0,
		fits = at.fits,
		bob = at.bob,
	}
end

function Riding.seat(model: Model): Seat?
	local at = measured(model)
	local variant = variantOf(model)
	local shape = Saddles.shape(variant)
	local saddle = if shape and Saddles.template(variant) then shape.seat else 0
	return if at then scaled(at, at, Animals.modelScale(model), saddle) else nil
end

-- What the back does between two of its measured places, `k` of the way from a to b. They go
-- up and down as one sine each, at the same beat, so what is between them does too.
local function between(a: AnimalSeats.Place, b: AnimalSeats.Place, k: number, back: AnimalSeats.Back): AnimalSeats.Place
	local function mix(x: number, y: number): number
		return x + (y - x) * k
	end
	local bob, fits = {}, {}
	for gait, one in a.bob do
		local other = b.bob[gait]
		local waves: { { number } } = {}
		for i, wave in one.waves do
			local times, muchA, muchB = wave[1], wave[2], other.waves[i][2]
			local turnA, turnB = 2 * math.pi * wave[3], 2 * math.pi * other.waves[i][3]
			local x = mix(muchA * math.cos(turnA), muchB * math.cos(turnB))
			local y = mix(muchA * math.sin(turnA), muchB * math.sin(turnB))
			waves[i] = { times, math.sqrt(x * x + y * y), math.atan2(y, x) / (2 * math.pi) % 1 }
		end
		bob[gait] = { up = mix(one.up, other.up), waves = waves }
	end
	for i, size in a.fits do
		fits[i] = mix(size, b.fits[i])
	end
	-- Its back isn't straight in between: on a giant every dip is studs deep.
	local z = mix(a.z, b.z)
	local dip = topAt(back, z) - mix(topAt(back, a.z), topAt(back, b.z))
	return { height = mix(a.height, b.height) + dip, z = z, fits = fits, bob = bob }
end

-- How much higher than the bare back a saddle is there: the most of it that is under somebody. Below 0
-- where a spike comes through.
local function saddleUnder(variant: string, back: AnimalSeats.Back, z: number, reach: number): number
	local shape = Saddles.shape(variant)
	if not shape or not Saddles.template(variant) then
		return 0
	end
	local most: number? = nil
	for i = -2, 2 do
		local at = z + i / 2 * reach
		local top = Saddles.top(shape, at)
		if top then
			local over = top - topAt(back, at)
			most = math.max(most or over, over)
		end
	end
	return most or 0
end

-- Every place behind the rider, front to back.
local function guestSeats(model: Model): { Seat }
	local at = measured(model)
	if not at then
		return {}
	end
	local scale, variant = Animals.modelScale(model), variantOf(model)
	local rows: { AnimalSeats.Place } = { at }
	for _, row in at.behind do
		table.insert(rows, row)
	end
	-- Only on the saddle, where there is one.
	local stop = (Saddles.last(variant) or math.huge) - HIPS / scale
	local function lined(gap: number): ({ Seat }, boolean)
		local seats, ahead = {}, scaled(at, at, scale, 0).lift > 0
		local n = 1
		for i = 1, #rows - 1 do
			local from, to = rows[i], rows[i + 1]
			while n <= Riding.MAX_GUESTS and at.z + n * gap / scale <= math.min(to.z, stop) do
				local place = between(from, to, (at.z + n * gap / scale - from.z) / (to.z - from.z), at.back)
				local seat = scaled(place, at, scale, saddleUnder(variant, at.back, place.z, HIPS / scale))
				ahead = ahead or seat.lift > 0
				table.insert(seats, seat)
				n += 1
			end
		end
		return seats, ahead
	end
	local seats, ahead = lined(GAP)
	if ahead then
		seats = lined(GAP_FRONT)
	end
	return seats
end

function Riding.guests(model: Model): number
	return if Riding.canCarry(model) then #guestSeats(model) else 0
end

function Riding.guestSeat(model: Model, n: number): Seat?
	return guestSeats(model)[n]
end

function Riding.pose(seat: Seat): (string, string?, number)
	if seat.lift > 0 then
		local steep = seat.slope / (if seat.slope > 0 then UPHILL else DOWNHILL)
		if steep < 0.02 then
			return "Mount_Front", nil, 0
		end
		return "Mount_Front", if seat.slope > 0 then "Mount_Uphill" else "Mount_Downhill", steep
	end
	local before = 0
	for i = 1, BROAD do
		local fits = seat.fits[i]
		if seat.scale <= fits then
			if i == 1 then
				break
			end
			return STRADDLE[i - 1], STRADDLE[i], (seat.scale - before) / (fits - before)
		end
		before = fits
	end
	if before == 0 then
		return STRADDLE[1], nil, 0
	elseif not Riding.WIDE then
		return STRADDLE[BROAD], nil, 0
	end
	local full = math.clamp(seat.fits[#seat.fits], before * SQUEEZE, before * SPREAD)
	return STRADDLE[BROAD], STRADDLE[#STRADDLE], math.min(1, (seat.scale - before) / (full - before))
end

function Riding.canCarry(model: Model): boolean
	local seat, shape = Riding.seat(model), Saddles.shape(variantOf(model))
	return seat ~= nil and seat.height >= Riding.MIN_SEAT and (shape == nil or seat.scale >= shape.least)
end

function Riding.speedFactor(model: Model): number
	local flee = Animals.pace(model:GetAttribute("Species") :: string, "Flee", Animals.sizeOf(model))
	return 1 + BONUS * math.min(1, flee / FASTEST)
end

function Riding.jumpFactor(model: Model): number
	local seat = Riding.seat(model)
	return if seat then math.clamp(math.sqrt(seat.height / Riding.MIN_SEAT), 1, MOST) else 1
end

-- Its nose is at the gate long before its rider is.
local LONGEST = 40
function Riding.gateReach(model: Model): number
	local body = AnimalNav.body(model)
	return math.min(BarnGate.REACH + body.side + body.spine, LONGEST)
end

Riding.sitting = Hips.sitting

return Riding
