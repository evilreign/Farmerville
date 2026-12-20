--!strict
-- The shop stalls in the central farmers market. The market has 8
-- stalls in a ring around a fountain; 6 are open now and 2 are reserved for future shops.
-- stall = which of the 8 market ring slots (1 is just right of the south entrance, then
-- clockwise seen from above).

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
		title = "Rosie's Curiosities",
		npcName = "Rosie",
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
		tagline = "Bigger tanks, smarter pumps. Keep your animals happy and watered.",
		open = true,
		accent = Color3.fromRGB(70, 130, 180),
		outfit = { shirt = Color3.fromRGB(70, 130, 180), pants = Color3.fromRGB(60, 66, 80), skin = Color3.fromRGB(140, 96, 70) },
		categories = { "Water" },
	},
	{
		id = "feed",
		stall = 4,
		title = "Golden Grain Feed Co.",
		npcName = "Barley",
		tagline = "Feed for every rarity, and troughs to serve it in.",
		open = true,
		accent = Color3.fromRGB(214, 164, 60),
		outfit = { shirt = Color3.fromRGB(214, 164, 60), pants = Color3.fromRGB(70, 90, 120), skin = Color3.fromRGB(240, 204, 172) },
		categories = { "Food", "Feeder" },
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
	{
		id = "land",
		stall = 6,
		title = "Land & Barn Office",
		npcName = "Mayor Hollis",
		tagline = "Grow your land and raise a bigger barn.",
		open = true,
		accent = Color3.fromRGB(64, 96, 70),
		outfit = { shirt = Color3.fromRGB(52, 64, 90), pants = Color3.fromRGB(40, 40, 48), skin = Color3.fromRGB(224, 180, 150) },
		categories = {},
	},
	{
		id = "animals",
		stall = 7,
		title = "Animal Trader",
		npcName = "Coming Soon",
		tagline = "Opening soon: bring your animals home from distant worlds.",
		open = false,
		accent = Color3.fromRGB(120, 100, 80),
		outfit = { shirt = Color3.fromRGB(120, 100, 80), pants = Color3.fromRGB(60, 50, 40), skin = Color3.fromRGB(200, 160, 130) },
		categories = {},
	},
	{
		id = "produce",
		stall = 8,
		title = "Produce Market",
		npcName = "Coming Soon",
		tagline = "Opening soon: sell milk, truffles and more from your animals.",
		open = false,
		accent = Color3.fromRGB(150, 80, 60),
		outfit = { shirt = Color3.fromRGB(150, 80, 60), pants = Color3.fromRGB(60, 50, 40), skin = Color3.fromRGB(200, 160, 130) },
		categories = {},
	},
}

return Shops
