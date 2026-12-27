--!strict
-- Plot growth: land expansions, barn upgrades, and how space is measured.
--
-- Space is measured in UNITS. One unit is a 4 x 4 stud square of floor
-- (16 square studs). Fence enclosures and barn floors hold twice their area
-- (SPACE_MULTIPLIER in FarmPens and BarnPen) and report it in units, so a player can compare them with what an animal needs
-- (for example, an animal that needs 15 units fits in a 20 unit enclosure).

local Progression = {}

Progression.STUDS_PER_UNIT_SIDE = 4
Progression.SQ_STUDS_PER_UNIT = 16

function Progression.areaToUnits(squareStuds: number): number
	return math.floor(squareStuds / Progression.SQ_STUDS_PER_UNIT * 10 + 0.5) / 10
end

-- A new player starts with nothing but a Zone 1 ticket (Worlds.STARTING_TICKETS): the
-- first animal pays for everything after it.
Progression.STARTING_COINS = 0

-- How high above the plot ground a player can stack items (studs).
Progression.MAX_BUILD_HEIGHT = 90

---------------------------------------------------------------------------
-- How land and barns grow: true = they come with rebirths, by the table below, and
-- aren't sold. false = they are bought with coins at Dusty's stall, for the `cost` of
-- each tier. Nobody loses land or a barn they have, whichever it is and was.
---------------------------------------------------------------------------
Progression.BY_REBIRTH = true
-- May players move their barn in build mode? Off for now (Alex). Barns that were moved
-- before stay where they are, and a bigger barn still finds its own room.
Progression.BARN_MOVES = false

-- The land and barn tier a player has from that many rebirths on. The barn tier's
-- minLandTier must fit the land (tests/rebirth_farm checks).
Progression.REBIRTH_TIERS = {
	[0] = { land = 1, barn = 1 },
	[1] = { land = 3, barn = 3 },
	[2] = { land = 5, barn = 5 },
	[3] = { land = 7, barn = 7 },
	[4] = { land = 8, barn = 8 },
	[5] = { land = 9, barn = 9 },
	[6] = { land = 10, barn = 10 },
	[7] = { land = 11, barn = 11 },
} :: { [number]: { land: number, barn: number } }

-- The land and barn tier of a player with this many rebirths who has these tiers now.
function Progression.tiersAt(rebirths: number, landTier: number, barnTier: number): (number, number)
	if not Progression.BY_REBIRTH then
		return landTier, barnTier
	end
	local given = Progression.REBIRTH_TIERS[math.min(rebirths, #Progression.REBIRTH_TIERS)]
	return math.max(landTier, given.land), math.max(barnTier, given.barn)
end

---------------------------------------------------------------------------
-- Land: the usable square of the plot grows from the centre outwards.
-- Tier 1 is free; there are 10 expansions up to the full 256 x 256 claim.
---------------------------------------------------------------------------
export type LandTier = { tier: number, size: number, cost: number }

Progression.LAND_TIERS = {
	{ tier = 1, size = 96, cost = 0 },
	{ tier = 2, size = 112, cost = 1000 },
	{ tier = 3, size = 128, cost = 3000 },
	{ tier = 4, size = 144, cost = 10000 },
	{ tier = 5, size = 160, cost = 35000 },
	{ tier = 6, size = 176, cost = 100000 },
	{ tier = 7, size = 192, cost = 300000 },
	{ tier = 8, size = 208, cost = 1000000 },
	{ tier = 9, size = 224, cost = 5000000 },
	{ tier = 10, size = 240, cost = 30000000 },
	{ tier = 11, size = 256, cost = 500000000 },
} :: { LandTier }

---------------------------------------------------------------------------
-- Barn: every tier has two levels (ground floor + upper floor) and an attached
-- outdoor pen (paddock) on its right-hand side. Tier 1 is free; there are 10
-- upgrades. Sizes are in studs.
--   width  = along the barn front (local X)
--   depth  = front to back (local Z)
--   penDepth = how far the outdoor pen extends out from the barn's right wall
-- The barn's total footprint (barn + pen) must fit inside the unlocked land,
-- so some upgrades ask for a land expansion first (minLandTier).
---------------------------------------------------------------------------
export type BarnTier = {
	tier: number,
	name: string,
	width: number,
	depth: number,
	groundHeight: number, -- ground floor wall height
	upperHeight: number, -- upper floor wall height (to the eaves)
	penDepth: number,
	cost: number,
	minLandTier: number,
}

Progression.BARN_TIERS = {
	{ tier = 1, name = "Homestead Shed", width = 24, depth = 32, groundHeight = 13, upperHeight = 9, penDepth = 16, cost = 0, minLandTier = 1 },
	{ tier = 2, name = "Small Barn", width = 28, depth = 36, groundHeight = 13, upperHeight = 10, penDepth = 18, cost = 1500, minLandTier = 1 },
	{ tier = 3, name = "Farmstead Barn", width = 32, depth = 40, groundHeight = 14, upperHeight = 10, penDepth = 20, cost = 5000, minLandTier = 1 },
	{ tier = 4, name = "Timber Barn", width = 32, depth = 48, groundHeight = 14, upperHeight = 11, penDepth = 22, cost = 18000, minLandTier = 2 },
	{ tier = 5, name = "Bank Barn", width = 36, depth = 52, groundHeight = 15, upperHeight = 11, penDepth = 24, cost = 60000, minLandTier = 3 },
	{ tier = 6, name = "Gambrel Barn", width = 40, depth = 56, groundHeight = 15, upperHeight = 12, penDepth = 26, cost = 200000, minLandTier = 4 },
	{ tier = 7, name = "Grand Gambrel", width = 44, depth = 60, groundHeight = 16, upperHeight = 12, penDepth = 28, cost = 600000, minLandTier = 5 },
	{ tier = 8, name = "Dairy Hall", width = 48, depth = 66, groundHeight = 16, upperHeight = 13, penDepth = 30, cost = 2000000, minLandTier = 6 },
	{ tier = 9, name = "Estate Barn", width = 52, depth = 72, groundHeight = 17, upperHeight = 13, penDepth = 32, cost = 12000000, minLandTier = 7 },
	{ tier = 10, name = "Manor Barn", width = 56, depth = 80, groundHeight = 17, upperHeight = 14, penDepth = 34, cost = 75000000, minLandTier = 8 },
	{ tier = 11, name = "Royal Stables", width = 64, depth = 88, groundHeight = 18, upperHeight = 15, penDepth = 36, cost = 1000000000, minLandTier = 9 },
} :: { BarnTier }

-- Floor space of one barn level, in units.
function Progression.barnFloorUnits(tier: BarnTier): number
	return Progression.areaToUnits(tier.width * tier.depth)
end

-- Outdoor pen space, in units. The pen runs the full depth of the barn.
function Progression.barnPenUnits(tier: BarnTier): number
	return Progression.areaToUnits(tier.penDepth * tier.depth)
end

-- Total XZ footprint of the barn including its pen (for placement checks).
function Progression.barnFootprint(tier: BarnTier): Vector2
	return Vector2.new(tier.width + tier.penDepth, tier.depth)
end

return Progression
