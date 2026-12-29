--!strict
-- Why to train: the animals that more Speed and Strength let you catch.
--   Goals.row(stat, levels, caught?) -> { Goal }   the next one, a cooler one and a huge one
--       stat: "speed" or "strength": each says how much of it that animal takes
--             "both": each says which zone it lives in; `caught` is the species they just caught
--   Goals.before(stat, levels), Goals.after(stat, levels, levelsGained)   a note about a minigame
--   Goals.caught(species, levels), Goals.farewell(levels)
--   Goals.special(variant)   what Big, Huge, Gigantic and Gold mean, shown on the animal they caught
--   Goals.orders(variant)    what one special item does to an order, on an order of EXAMPLE coins
--
-- Pure logic, tested in tests/tutorial/goals.luau.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local Animals = require(Shared.Animals)
local OpenZones = require(Shared.OpenZones)
local Finishes = require(Shared.Config.Finishes)
local Goods = require(Shared.Config.Goods)
local Orders = require(Shared.Config.Orders)
local SizeWorth = require(Shared.Config.SizeWorth)

local Goals = {}

export type Stat = "speed" | "strength"
export type Levels = { speed: number, strength: number }
export type Goal = {
	species: string,
	name: string,
	line: string,
	variant: string?, -- this colour of it
	finish: string?,
	share: number?, -- how large its picture is, of the whole; nil: larger than the one before it
}
export type Note = { text: string, detail: string, animals: { Goal } }

-- What to dream of, weakest first.
local COOL: { [string]: { string } } = {
	speed = { "Horse", "Tiger", "Cheetah" },
	strength = { "Buffalo", "Gorilla", "Elephant" },
	both = { "Horse", "Tiger", "Elephant" },
}
local WORDS = {
	speed = {
		before = "Race to get faster!",
		why = "Faster farmers catch bigger animals.",
		level = "You're faster! Speed %d",
		more = "You got faster!",
		keep = "Keep racing to catch bigger animals!",
	},
	strength = {
		before = "Ride to get stronger!",
		why = "Stronger farmers catch bigger animals.",
		level = "You're stronger! Strength %d",
		more = "You got stronger!",
		keep = "Keep riding to catch bigger animals!",
	},
}

local function need(species: string, stat: string): number
	local stats = Animals.stats(species) :: any
	return if stat == "both" then stats.speed + stats.strength else stats[stat]
end

function Goals.row(stat: Stat | "both", levels: Levels, caught: string?): { Goal }
	local have: Levels = levels
	if caught then
		local stats = Animals.stats(caught)
		have = { speed = math.max(levels.speed, stats.speed), strength = math.max(levels.strength, stats.strength) }
	end
	local function isAhead(species: string): boolean
		local stats = Animals.stats(species)
		return (stat ~= "strength" and stats.speed > have.speed) or (stat ~= "speed" and stats.strength > have.strength)
	end
	local zones: { [string]: number } = {}
	local nearest: string? = nil
	for zone, list in OpenZones.of(Animals.ZONES) do
		for _, species in list do
			zones[species] = zone
			if isAhead(species) and (not nearest or need(species, stat) < need(nearest, stat)) then
				nearest = species
			end
		end
	end
	local cool = COOL[stat]
	local picks: { string } = if nearest then { nearest } else {}
	for i, species in cool do
		-- One on the way there, and the last.
		local further = isAhead(species) and nearest and need(species, stat) > need(picks[#picks], stat)
		if further and (#picks < 2 or i == #cool) then
			table.insert(picks, species)
		end
	end
	if #picks == 0 then
		picks = { cool[#cool] } -- they can catch everything
	end
	local out = {}
	for _, species in picks do
		table.insert(out, {
			species = species,
			name = AnimalInfo.speciesName(species),
			line = if stat == "both" then OpenZones.label(zones[species]) else string.format("%s %d", if stat == "speed" then "Speed" else "Strength", need(species, stat)),
		})
	end
	return out
end

function Goals.before(stat: Stat, levels: Levels): Note
	return { text = WORDS[stat].before, detail = WORDS[stat].why, animals = Goals.row(stat, levels) }
end

function Goals.after(stat: Stat, levels: Levels, levelsGained: number): Note
	local words = WORDS[stat]
	return {
		text = if levelsGained > 0 then string.format(words.level, (levels :: any)[stat]) else words.more,
		detail = words.keep,
		animals = Goals.row(stat, levels),
	}
end

function Goals.caught(species: string, levels: Levels): Note
	local name = AnimalInfo.speciesName(species)
	return {
		text = string.format("You caught %s %s!", if string.find(name, "^[AEIOU]") then "an" else "a", name),
		detail = "Keep training to catch bigger animals!",
		animals = Goals.row("both", levels, species),
	}
end

-- Only half of what such an animal gives is special too (Goods.SIZED_CHANCE), so: "up to".
function Goals.special(variant: string): Note
	local species = AnimalInfo.speciesOf(variant)
	local function kind(name: string, times: number, share: number, finish: string?): Goal
		return { species = species, variant = variant, name = name, line = string.format("Up to %gx", times), share = share, finish = finish }
	end
	return {
		text = "Some animals are special!",
		detail = "They're rare, and multiply ANY order's pay!",
		animals = {
			kind("Big", SizeWorth.Big, 0.5),
			kind("Huge", SizeWorth.Huge, 0.75),
			kind("Gigantic", SizeWorth.Gigantic, 1),
			kind("Gold", Finishes.times("Gold"), 0.6, "Gold"),
		},
	}
end

-- The number of a special item multiplies all that the order pays, also for the other items in
-- it, and that goes for every order that asks for the item (Orders.payout).
local EXAMPLE = 500
function Goals.orders(variant: string): Note
	local species = AnimalInfo.speciesOf(variant)
	local good = Goods.forSpecies(species)
	local function pays(name: string, share: number, class: string?, finish: string?): Goal
		local order: any = { pay = EXAMPLE }
		local coins = Orders.payout(order, { Goods.key((good :: any).id, class, finish) })
		return {
			species = species,
			variant = variant,
			name = name,
			line = string.gsub(tostring(coins), "^(%d+)(%d%d%d)$", "%1,%2") .. " coins",
			share = share,
			finish = finish,
		}
	end
	return {
		text = "Special items multiply ANY order!",
		detail = "One in an order multiplies all of its pay.",
		animals = if good
			then {
				pays("Normal", 0.4),
				pays("Big", 0.55, "Big"),
				pays("Gold", 0.55, nil, "Gold"),
				pays("Gigantic", 1, "Gigantic"),
			}
			else {},
	}
end

function Goals.farewell(levels: Levels): Note
	return {
		text = "You're a farmer now!",
		detail = "Keep training to catch bigger animals!",
		animals = Goals.row("both", levels),
	}
end

return Goals
