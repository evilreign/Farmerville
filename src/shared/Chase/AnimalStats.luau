--!strict
-- Built-in stats for every animal species, plus the per-creature knobs the
-- chase cinematic reads so it plays differently for each animal.
--
--   speed     how fast the animal is. Compared with the player's Speed stat:
--             a faster animal gives shorter key windows and more keys to hit.
--   strength  how hard it is to hold. Compared with the player's Strength
--             stat: a stronger animal gives less time for the 20 presses.
--
-- Both are on the same scale as the player's stats (Config.PLAYER_DEFAULTS,
-- 10 = an average farmer). They are per species and live with the animal in
-- Animals.SPECIES (Shared/Animals.luau): every horse has the same numbers,
-- every cow the same. VARIANTS can only change the cinematic look.

local Animals = require(script.Parent.Parent.Animals)

local AnimalStats = {}

export type Cinematic = {
	-- Shown in the title card.
	displayName: string,
	-- Colour of the dust kicked up by its hooves.
	dustColor: Color3,
	-- How much it bucks and sways while the player hangs on (0..1).
	buck: number,
	-- How hard it weaves left/right while fleeing (0..1).
	weave: number,
	-- Ground speed of the chase relative to the species' Run clip speed
	-- (Animals.speed(species, "Flee")). 1 = the clip's natural pace.
	chaseSpeedScale: number,
	-- Short flavour line under the name on the title card.
	tagline: string,
}

export type Profile = {
	species: string,
	speed: number,
	strength: number,
	cinematic: Cinematic,
}

AnimalStats.SPECIES = {
	Horse = {
		cinematic = {
			displayName = "Wild Horse",
			dustColor = Color3.fromRGB(196, 170, 128),
			buck = 0.9,
			weave = 0.55,
			chaseSpeedScale = 1.0,
			tagline = "Fast and skittish",
		},
	},
	Cow = {
		cinematic = {
			displayName = "Wild Cow",
			dustColor = Color3.fromRGB(176, 152, 112),
			buck = 0.6,
			weave = 0.3,
			chaseSpeedScale = 1.0,
			tagline = "Slow but stubborn",
		},
	},
} :: { [string]: { cinematic: Cinematic } }

-- Per-variant cinematic overrides (look only; stats are per species).
AnimalStats.VARIANTS = {
	Cow_Highland = { cinematic = { displayName = "Wild Highland Cow" } },
} :: { [string]: any }

local FALLBACK = {
	speed = 10,
	strength = 10,
	cinematic = {
		displayName = "Wild Animal",
		dustColor = Color3.fromRGB(190, 166, 124),
		buck = 0.6,
		weave = 0.4,
		chaseSpeedScale = 1.0,
		tagline = "",
	},
}

-- "Horse_Bay" -> "Horse"
local function speciesOf(name: string): string
	return (string.match(name, "^([^_]+)")) or name
end

-- The stats of a variant ("Horse_Bay") or species ("Horse").
function AnimalStats.get(variantOrSpecies: string): Profile
	local species = speciesOf(variantOrSpecies)
	local base: { cinematic: Cinematic } = AnimalStats.SPECIES[species] or FALLBACK
	local over = AnimalStats.VARIANTS[variantOrSpecies] or {}
	local cin = table.clone(base.cinematic)
	if type(over.cinematic) == "table" then
		for k, v in over.cinematic do
			(cin :: any)[k] = v
		end
	end
	local stats = if Animals.SPECIES[species] then Animals.stats(species) else { speed = FALLBACK.speed, strength = FALLBACK.strength }
	return {
		species = species,
		speed = stats.speed,
		strength = stats.strength,
		cinematic = cin,
	}
end

return AnimalStats
