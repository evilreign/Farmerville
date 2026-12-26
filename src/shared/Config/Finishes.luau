--!strict
-- Gold and diamond animals: how often they turn up, what their goods are worth
-- and what they are called. Every chance and bonus is here.
--
--   Finishes.roll(rng)            -> "Gold", "Diamond" or nil, for a new wild animal (server only)
--   Finishes.get("Gold")          -> its entry below, or nil
--   Finishes.clean(anything)      -> "Gold", "Diamond" or nil: for saved data and requests
--   Finishes.times("Gold")        -> how many times the ordinary price; 1 for nil
--
-- An animal's finish is saved as AnimalRecord.finish and is the "Finish" attribute
-- of its model; nil means an ordinary animal. Its goods carry it in their key
-- (Config/Goods.luau). The look is Shared/FinishLook.luau.

local Finishes = {}

export type Finish = {
	id: string, -- saved with players' data: never rename one
	name: string, -- goes before the animal's and the item's name
	chance: number, -- share of all wild animals, every species and size alike
	times: number, -- its goods are worth this many times the ordinary price
	color: Color3, -- badges, name signs and sparkles
	ink: Color3, -- text on that colour
}

-- The switch. While it is off no wild animal turns gold or diamond; ones that
-- are already owned keep their finish. Studio can still spawn them from the admin panel.
Finishes.ENABLED = false

-- Rarest first. `times` was set by playing 40 simulated players for a day: at 3 and 10
-- they reach a zone or a rebirth about 5% sooner when they catch at random, and about
-- 10% sooner when they pick out the gold and diamond ones. 4 and 15 made that 15%.
Finishes.LIST = {
	{ id = "Diamond", name = "Diamond", chance = 1 / 200, times = 10, color = Color3.fromRGB(150, 226, 255), ink = Color3.fromRGB(14, 52, 84) },
	{ id = "Gold", name = "Gold", chance = 1 / 50, times = 3, color = Color3.fromRGB(255, 200, 60), ink = Color3.fromRGB(74, 44, 4) },
} :: { Finish }

local byId: { [string]: Finish } = {}
for _, finish in Finishes.LIST do
	byId[finish.id] = finish
end

-- A gold or diamond wild animal stays this many times as long before it goes home, so
-- that players who hear of it have time to get there.
Finishes.STAY_LONGER = 2

function Finishes.get(id: string?): Finish?
	return if id then byId[id] else nil
end

function Finishes.clean(raw: any): string?
	return if type(raw) == "string" and byId[raw] then raw else nil
end

function Finishes.times(id: string?): number
	local finish = Finishes.get(id)
	return if finish then finish.times else 1
end

-- `rng` is a Random. One number decides, so the chances are exactly the ones above.
function Finishes.roll(rng: { NextNumber: (any) -> number }): string?
	if not Finishes.ENABLED then
		return nil
	end
	local n = rng:NextNumber()
	for _, finish in Finishes.LIST do
		if n < finish.chance then
			return finish.id
		end
		n -= finish.chance
	end
	return nil
end

return Finishes
