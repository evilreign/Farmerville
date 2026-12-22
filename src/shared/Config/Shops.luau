--!strict
-- The shop stalls in the central farmers market: 5 stalls around a fountain.
-- stall = which market slot (1 faces spawn, then clockwise seen from above).
-- Land and barn upgrades are sold at the upgrade shop (Config/Upgrades.luau).

export type Shop = {
	id: string,
	stall: number,
	title: string, -- sign above the stall
	npcName: string,
	tagline: string,
	open: boolean,
	accent: Color3, -- awning / sign colour
	outfit: { shirt: Color3, pants: Color3, skin: Color3 },
	categories: { string }, -- catalog categories sold here (for the UI)
}

local Shops: { Shop } = {
	{
		id = "decor",
		stall = 1,
		title = "Diana's Decorations",
		npcName = "Diana",
		tagline = "Fresh decorations every 30 minutes, and crates full of surprises!",
		open = true,
		accent = Color3.fromRGB(196, 88, 120),
		outfit = { shirt = Color3.fromRGB(196, 88, 120), pants = Color3.fromRGB(70, 60, 90), skin = Color3.fromRGB(234, 192, 160) },
		categories = { "Decoration" },
	},
	{
		id = "fences",
		stall = 2,
		title = "Fenwick's Fencing",
		npcName = "Fenwick",
		tagline = "Every animal needs the right fence. Rarer animals, sturdier fences.",
		open = true,
		accent = Color3.fromRGB(150, 104, 62),
		outfit = { shirt = Color3.fromRGB(120, 140, 90), pants = Color3.fromRGB(80, 64, 48), skin = Color3.fromRGB(196, 144, 108) },
		categories = { "Fence" },
	},
	{
		id = "water",
		stall = 3,
		title = "Wells & Troughs",
		npcName = "Marina",
		tagline = "Six troughs, from plastic to marble. Fence one in and fill it from your well.",
		open = true,
		accent = Color3.fromRGB(70, 130, 180),
		outfit = { shirt = Color3.fromRGB(70, 130, 180), pants = Color3.fromRGB(60, 66, 80), skin = Color3.fromRGB(140, 96, 70) },
		categories = { "Water" },
	},
	{
		id = "feed",
		stall = 4,
		title = "Golden Grain Food Co.",
		npcName = "Aemion",
		tagline = "Everything your animals eat, and the troughs to serve it in. Fresh food arrives soon!",
		open = true,
		accent = Color3.fromRGB(214, 164, 60),
		outfit = { shirt = Color3.fromRGB(214, 164, 60), pants = Color3.fromRGB(70, 90, 120), skin = Color3.fromRGB(240, 204, 172) },
		categories = { "Feeder" }, -- food goes on sale once animals arrive
	},
	{
		id = "builder",
		stall = 5,
		title = "Builder's Yard",
		npcName = "Mason",
		tagline = "Paths, hedges, walls and trees to shape your land.",
		open = true,
		accent = Color3.fromRGB(110, 120, 128),
		outfit = { shirt = Color3.fromRGB(220, 120, 50), pants = Color3.fromRGB(64, 70, 84), skin = Color3.fromRGB(176, 128, 96) },
		categories = { "Landscaping" },
	},



}

return Shops
