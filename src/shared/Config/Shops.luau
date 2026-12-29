--!strict
-- The shop stalls in the central farmers market: 5 stalls around a fountain.
-- stall = which market slot (1 faces spawn, then clockwise seen from above).
-- Dusty sells lassos and boots, and Marina buckets and wells (docs/UPGRADES.md). Dusty sells
-- land and barns too when Progression.BY_REBIRTH is false.

local Progression = require(script.Parent.Progression)

export type Shop = {
	id: string,
	stall: number,
	title: string, -- sign above the stall, and the title of its menu
	signText: string?, -- the same words in two lines, for the sign, where one line would be too small
	npcName: string,
	tagline: string,
	open: boolean,
	accent: Color3, -- awning / sign colour
	awning: Color3?, -- stripes over the shop menu, where the stall's cloth is not the accent
	figure: string, -- the shopkeeper's mesh in Assets.NPCs
	outfit: { shirt: Color3, pants: Color3, skin: Color3 },
	categories: { string }, -- catalog categories sold here (for the UI)
}

local Shops: { Shop } = {
	{
		id = "decor",
		stall = 1,
		title = "Diana's Decorations",
		npcName = "Diana",
		tagline = "Every crate hides a pretty surprise! I get new ones every 10 minutes.",
		open = true,
		accent = Color3.fromRGB(196, 88, 120),
		figure = "NPC_Decor",
		outfit = { shirt = Color3.fromRGB(196, 88, 120), pants = Color3.fromRGB(70, 60, 90), skin = Color3.fromRGB(234, 192, 160) },
		categories = { "Decoration", "Landscaping" },
	},
	{
		id = "fences",
		stall = 2,
		title = "Fenwick's Fencing",
		npcName = "Fenwick",
		tagline = "Rare critters need tough fences, partner. I've got one for every animal!",
		open = true,
		accent = Color3.fromRGB(150, 104, 62),
		awning = Color3.fromRGB(96, 156, 84),
		figure = "NPC_Fences",
		outfit = { shirt = Color3.fromRGB(120, 140, 90), pants = Color3.fromRGB(80, 64, 48), skin = Color3.fromRGB(196, 144, 108) },
		categories = { "Fence" },
	},
	{
		id = "water",
		stall = 3,
		title = "Wells, Buckets & Troughs",
		signText = "Wells, Buckets\n& Troughs",
		npcName = "Marina",
		tagline = "Thirsty animals? I've got troughs, big buckets and speedy wells!",
		open = true,
		accent = Color3.fromRGB(70, 130, 180),
		figure = "NPC_Water",
		outfit = { shirt = Color3.fromRGB(70, 130, 180), pants = Color3.fromRGB(60, 66, 80), skin = Color3.fromRGB(140, 96, 70) },
		categories = { "Water" },
	},
	{
		id = "feed",
		stall = 4,
		title = "Amieon Grain Food Company",
		signText = "Amieon Grain\nFood Company",
		npcName = "Aemion",
		tagline = "Hungry animals? I've got tasty feed, and troughs to put it in!",
		open = true,
		accent = Color3.fromRGB(214, 164, 60),
		figure = "NPC_Food",
		outfit = { shirt = Color3.fromRGB(214, 164, 60), pants = Color3.fromRGB(70, 90, 120), skin = Color3.fromRGB(240, 204, 172) },
		categories = { "FoodTrough", "Food" },
	},
	{
		id = "training",
		stall = 5,
		title = "Dusty's Training Gear",
		npcName = "Dusty",
		tagline = if Progression.BY_REBIRTH
			then "Lassos for Strength, boots for Speed! Better gear means faster training, partner."
			else "Lassos, boots, more land and bigger barns. What'll it be, partner?",
		open = true,
		accent = Color3.fromRGB(196, 80, 66),
		figure = "NPC_Training",
		outfit = { shirt = Color3.fromRGB(204, 74, 66), pants = Color3.fromRGB(86, 112, 150), skin = Color3.fromRGB(196, 144, 108) },
		categories = {}, -- sells the upgrades in Config/Upgrades.luau (client UpgradeUI)
	},

}

return Shops
