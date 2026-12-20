--!strict
-- Rarity tiers used by decorations, fences, food and crates.
-- Order matters: index 1 is the most common.

export type RarityName = "Common" | "Uncommon" | "Rare" | "Epic" | "Legendary" | "Mythic"

export type RarityInfo = {
	name: RarityName,
	order: number,
	color: Color3, -- UI text and glow colour
	darkColor: Color3, -- UI card background tint
	shopWeight: number, -- relative chance to appear in the rotating decoration shop
	crateWeight: number, -- relative chance to roll from a crate
}

local list: { RarityInfo } = {
	{
		name = "Common",
		order = 1,
		color = Color3.fromRGB(205, 210, 214),
		darkColor = Color3.fromRGB(58, 62, 66),
		shopWeight = 50,
		crateWeight = 52,
	},
	{
		name = "Uncommon",
		order = 2,
		color = Color3.fromRGB(110, 214, 98),
		darkColor = Color3.fromRGB(32, 70, 34),
		shopWeight = 28,
		crateWeight = 27,
	},
	{
		name = "Rare",
		order = 3,
		color = Color3.fromRGB(70, 170, 245),
		darkColor = Color3.fromRGB(22, 52, 86),
		shopWeight = 13,
		crateWeight = 13,
	},
	{
		name = "Epic",
		order = 4,
		color = Color3.fromRGB(176, 100, 247),
		darkColor = Color3.fromRGB(56, 28, 88),
		shopWeight = 6,
		crateWeight = 5.6,
	},
	{
		name = "Legendary",
		order = 5,
		color = Color3.fromRGB(247, 186, 64),
		darkColor = Color3.fromRGB(88, 60, 14),
		shopWeight = 2.5,
		crateWeight = 2,
	},
	{
		name = "Mythic",
		order = 6,
		color = Color3.fromRGB(255, 84, 140),
		darkColor = Color3.fromRGB(92, 20, 46),
		shopWeight = 0.5,
		crateWeight = 0.4,
	},
}

local byName: { [string]: RarityInfo } = {}
for _, info in list do
	byName[info.name] = info
end

local Rarity = {
	LIST = list,
	BY_NAME = byName,
}

function Rarity.get(name: string): RarityInfo
	return byName[name] or list[1]
end

-- Picks a rarity name using the given weight field and a Random object.
function Rarity.roll(rng: Random, weightField: "shopWeight" | "crateWeight"): RarityName
	local total = 0
	for _, info in list do
		total += (info :: any)[weightField]
	end
	local pick = rng:NextNumber() * total
	for _, info in list do
		pick -= (info :: any)[weightField]
		if pick <= 0 then
			return info.name
		end
	end
	return "Common"
end

return Rarity
