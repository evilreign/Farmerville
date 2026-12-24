--!strict
-- How the rooster race looks at each tier: the bird, what lies on the course, the
-- fence and the ground. Each player sees the look of the tier they own
-- (client/Training/RaceLook). The first is the farm look that is built into the
-- world; the rest come from assets/blender/race_courses.py and race_chickens.py.

local M = Enum.Material
local rgb = Color3.fromRGB

export type Theme = {
	key: string, -- models are W1_Race_<key>_<piece>
	rooster: string,
	chicken: string, -- the variant in Assets.Animals
	size: number,
	boost: string, -- what the word on screen calls the golden pickup
	hits: { [string]: string }, -- and what it shouts when you run into something
	sign: string,
	signColor: Color3,
	-- nil = the farm's own dirt and grass
	track: { material: Enum.Material, colors: { Color3 } }?,
	infield: { material: Enum.Material, color: Color3 }?,
	glow: Color3, -- the Glow parts, the sparkle of the change and the dust
	tint: Color3, -- plain stand-ins until the pack is imported
}

local Themes: { Theme } = {
	{
		key = "Farm",
		rooster = "Clucky",
		chicken = "Chicken_White",
		size = 1.7,
		boost = "CORN BOOST!",
		hits = { bale = "OOF!", hurdle = "CLONK!", mud = "SPLAT!", roller = "BONK!" },
		sign = "ROOSTER RUN",
		signColor = rgb(255, 244, 220),
		track = nil,
		infield = nil,
		glow = rgb(255, 216, 100),
		tint = rgb(240, 206, 120),
	},
	{
		key = "Wood",
		rooster = "Mossbeak",
		chicken = "RaceChicken_Moss",
		size = 1.75,
		boost = "GOLDEN ACORN!",
		hits = { bale = "BOING!", hurdle = "THUNK!", mud = "SPLOSH!", roller = "BONK!" },
		sign = "WILD WOOD",
		signColor = rgb(236, 255, 190),
		track = { material = M.Ground, colors = { rgb(104, 84, 58), rgb(98, 88, 56) } },
		infield = { material = M.LeafyGrass, color = rgb(74, 124, 62) },
		glow = rgb(170, 255, 130),
		tint = rgb(110, 160, 84),
	},
	{
		key = "Ice",
		rooster = "Frostfeather",
		chicken = "RaceChicken_Frost",
		size = 1.8,
		boost = "SNOWFLAKE RUSH!",
		hits = { bale = "CRUNCH!", hurdle = "CRACK!", mud = "BRRR!", roller = "SNOWBALLED!" },
		sign = "THE GLACIER",
		signColor = rgb(230, 250, 255),
		track = { material = M.Ice, colors = { rgb(190, 226, 244), rgb(178, 218, 240) } },
		infield = { material = M.Snow, color = rgb(240, 246, 252) },
		glow = rgb(130, 224, 255),
		tint = rgb(170, 216, 242),
	},
	{
		key = "Lava",
		rooster = "Magmaclaw",
		chicken = "RaceChicken_Magma",
		size = 1.9,
		boost = "FIRE BOOST!",
		hits = { bale = "CRASH!", hurdle = "SIZZLE!", mud = "HOT HOT HOT!", roller = "KABOOM!" },
		sign = "THE VOLCANO",
		signColor = rgb(255, 214, 130),
		track = { material = M.Basalt, colors = { rgb(82, 70, 74), rgb(74, 62, 68) } },
		infield = { material = M.CrackedLava, color = rgb(96, 60, 52) },
		glow = rgb(255, 122, 40),
		tint = rgb(92, 72, 76),
	},
	{
		key = "Castle",
		rooster = "Hydracluck",
		chicken = "RaceChicken_Hydra",
		size = 2.1,
		boost = "ROYAL BOOST!",
		hits = { bale = "CRASH!", hurdle = "CLANG!", mud = "SLIMED!", roller = "WHAM!" },
		sign = "DRAGON KEEP",
		signColor = rgb(255, 226, 140),
		track = { material = M.Cobblestone, colors = { rgb(150, 144, 156), rgb(140, 134, 148) } },
		infield = { material = M.Pavement, color = rgb(112, 104, 122) },
		glow = rgb(140, 255, 120),
		tint = rgb(150, 140, 160),
	},
	{
		key = "Space",
		rooster = "Cosmocluck",
		chicken = "RaceChicken_Cosmos",
		size = 2.3,
		boost = "STAR POWER!",
		hits = { bale = "CRASH LANDING!", hurdle = "ZAPPED!", mud = "SPAGHETTIFIED!", roller = "PLANETARY!" },
		sign = "THE GALAXY",
		signColor = rgb(180, 255, 246),
		track = { material = M.Slate, colors = { rgb(74, 58, 128), rgb(62, 52, 118) } },
		infield = { material = M.Slate, color = rgb(36, 28, 74) },
		glow = rgb(110, 246, 255),
		tint = rgb(120, 96, 190),
	},
}

return Themes
