--!strict
-- Rarity tiers used by animals, decorations, fences, food and crates.
-- Order matters: index 1 is the most common. The last three are for World 2's animals and their
-- fences only (Config/Feed.luau, ZONE_TIERS): no crate gives them, and the best feed is Mythic.

export type RarityName = "Common" | "Uncommon" | "Rare" | "Epic" | "Legendary" | "Mythic" | "Exotic" | "Ancient" | "Divine"

export type RarityInfo = {
	name: RarityName,
	order: number,
	color: Color3, -- UI text and glow colour
	darkColor: Color3, -- UI card background tint
	crateWeight: number, -- chance in percent that a crate gives this rarity (they add up to 100)
}

local list: { RarityInfo } = {
	{
		name = "Common",
		order = 1,
		color = Color3.fromRGB(205, 210, 214),
		darkColor = Color3.fromRGB(58, 62, 66),
		crateWeight = 51.4,
	},
	{
		name = "Uncommon",
		order = 2,
		color = Color3.fromRGB(110, 214, 98),
		darkColor = Color3.fromRGB(32, 70, 34),
		crateWeight = 27,
	},
	{
		name = "Rare",
		order = 3,
		color = Color3.fromRGB(70, 170, 245),
		darkColor = Color3.fromRGB(22, 52, 86),
		crateWeight = 13,
	},
	{
		name = "Epic",
		order = 4,
		color = Color3.fromRGB(176, 100, 247),
		darkColor = Color3.fromRGB(56, 28, 88),
		crateWeight = 5.6,
	},
	{
		name = "Legendary",
		order = 5,
		color = Color3.fromRGB(247, 186, 64),
		darkColor = Color3.fromRGB(88, 60, 14),
		crateWeight = 2,
	},
	{
		name = "Mythic",
		order = 6,
		color = Color3.fromRGB(255, 84, 140),
		darkColor = Color3.fromRGB(92, 20, 46),
		crateWeight = 1,
	},
	{
		name = "Exotic",
		order = 7,
		color = Color3.fromRGB(44, 214, 190),
		darkColor = Color3.fromRGB(10, 70, 64),
		crateWeight = 0,
	},
	{
		name = "Ancient",
		order = 8,
		color = Color3.fromRGB(255, 128, 44),
		darkColor = Color3.fromRGB(92, 42, 10),
		crateWeight = 0,
	},
	{
		name = "Divine",
		order = 9,
		color = Color3.fromRGB(240, 52, 44),
		darkColor = Color3.fromRGB(92, 14, 14),
		crateWeight = 0,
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

return Rarity
