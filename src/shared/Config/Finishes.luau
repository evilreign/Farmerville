--!strict
-- Gold and diamond animals: how often they turn up, what their goods are worth
-- and what they are called. Every chance and bonus is here.
--
--   Finishes.roll(rng)            -> "Gold", "Diamond" or nil (FinishLook.roll for a wild animal)
--   Finishes.get("Gold")          -> its entry below, or nil
--   Finishes.clean(anything)      -> "Gold", "Diamond" or nil: for saved data and requests
--   Finishes.allows("Rabbit", "Gold") -> false while that species is held back (HELD below)
--   Finishes.times("Gold")        -> how many times the ordinary price; 1 for nil
--
-- An animal's finish is saved as AnimalRecord.finish and is the "Finish" attribute
-- of its model; nil means an ordinary animal. Its goods carry it in their key
-- (Config/Goods.luau). The look is Shared/FinishLook.luau.

local SizeWorth = require(script.Parent.SizeWorth)

local Finishes = {}

export type Finish = {
	id: string, -- saved with players' data: never rename one
	name: string, -- goes before the animal's and the item's name
	wild: boolean, -- the switch: while it is off no wild animal turns into one. Owned ones keep it, and admins can spawn those whose look is imported
	chance: number, -- share of all wild animals, every species and size alike
	times: number, -- its goods are worth this many times the ordinary price
	color: Color3, -- badges, name signs and sparkles
	ink: Color3, -- text on that colour
}

-- Rarest first. Gold is worth a little more than a big one and diamond a little less than
-- a gigantic one, whatever those are set to.
-- About 140 animals an hour come out in a zone with players in it, so `chance` makes a gold
-- one every 2 hours or so there, and a diamond one every 7. They stay longer
-- (STAY_LONGER), so of the animals standing around twice as many are gold or diamond.
Finishes.LIST = {
	{ id = "Diamond", name = "Diamond", wild = true, chance = 1 / 1000, times = SizeWorth.Gigantic - 0.25, color = Color3.fromRGB(150, 226, 255), ink = Color3.fromRGB(14, 52, 84) },
	{ id = "Gold", name = "Gold", wild = true, chance = 1 / 250, times = SizeWorth.Big + 0.25, color = Color3.fromRGB(255, 200, 60), ink = Color3.fromRGB(74, 44, 4) },
} :: { Finish }

-- Species that don't come in a finish for now, because their look isn't good enough yet.
-- No wild one turns into it, admins can't spawn it, and the index leaves it out, so
-- nobody has an entry they can't complete. One a player already owns keeps its finish.
Finishes.HELD = {
	Gold = {}, -- { Rabbit = true } holds back gold rabbits
	-- Bone Canyon: no diamond bodies yet, the look of diamond animals is being redesigned.
	Diamond = { Velociraptor = true, Pteranodon = true, Pachycephalosaurus = true, Utahraptor = true, Stegosaurus = true },
} :: { [string]: { [string]: boolean } }

local byId: { [string]: Finish } = {}
for _, finish in Finishes.LIST do
	byId[finish.id] = finish
end

-- A gold or diamond wild animal stays this many times as long before it goes home, so
-- that players have time to find it.
Finishes.STAY_LONGER = 2

function Finishes.get(id: string?): Finish?
	return if id then byId[id] else nil
end

function Finishes.clean(raw: any): string?
	return if type(raw) == "string" and byId[raw] then raw else nil
end

function Finishes.allows(species: string, id: string): boolean
	local held = Finishes.HELD[id]
	return not (held and held[species])
end

function Finishes.times(id: string?): number
	local finish = Finishes.get(id)
	return if finish then finish.times else 1
end

-- `rng` is a Random. One number decides, so the chances are exactly the ones above.
function Finishes.roll(rng: { NextNumber: (any) -> number }): string?
	local n = rng:NextNumber()
	for _, finish in Finishes.LIST do
		if n < finish.chance then
			return if finish.wild then finish.id else nil
		end
		n -= finish.chance
	end
	return nil
end

return Finishes
