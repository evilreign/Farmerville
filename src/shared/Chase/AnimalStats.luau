--!strict
-- Built-in stats for every animal species, plus the per-creature knobs the
-- chase cinematic reads so it plays differently for each animal.
--
--   speed     how fast the animal is. Compared with the player's Speed stat:
--             a faster animal lunges more often on the rope, with less time
--             to brace, and rips out more rope when you don't.
--   strength  how hard it is to hold. Compared with the player's Strength
--             stat: a stronger animal pulls harder, so you have to haul faster.
--
-- Both are on the same scale as the player's levels (1 to 30 before a
-- rebirth, docs/LEVELS.md; Config.PLAYER_DEFAULTS is a new player). They are per species and live with the animal in
-- Animals.SPECIES (Shared/Animals.luau): every horse has the same numbers,
-- every cow the same. VARIANTS can only change the cinematic look.

local Animals = require(script.Parent.Parent.Animals)
local AnimalInfo = require(script.Parent.Parent.AnimalInfo)
local Finishes = require(script.Parent.Parent.Config.Finishes)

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
	Sheep = {
		cinematic = {
			displayName = "Wild Sheep",
			dustColor = Color3.fromRGB(186, 170, 132),
			buck = 0.5,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "Fluffy and flighty",
		},
	},
	Goat = {
		cinematic = {
			displayName = "Wild Goat",
			dustColor = Color3.fromRGB(170, 150, 116),
			buck = 0.8,
			weave = 0.8,
			chaseSpeedScale = 1.0,
			tagline = "Nimble and headstrong",
		},
	},
	Pig = {
		cinematic = {
			displayName = "Wild Pig",
			dustColor = Color3.fromRGB(150, 120, 90),
			buck = 0.7,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "Slippery when caught",
		},
	},
	Buffalo = {
		cinematic = {
			displayName = "Wild Buffalo",
			dustColor = Color3.fromRGB(170, 140, 100),
			buck = 0.9,
			weave = 0.25,
			chaseSpeedScale = 1.0,
			tagline = "A mountain of muscle",
		},
	},
	Donkey = {
		cinematic = {
			displayName = "Wild Donkey",
			dustColor = Color3.fromRGB(186, 164, 124),
			buck = 0.8,
			weave = 0.35,
			chaseSpeedScale = 1.0,
			tagline = "Stubborn to the bone",
		},
	},
	Llama = {
		cinematic = {
			displayName = "Wild Llama",
			dustColor = Color3.fromRGB(190, 170, 130),
			buck = 0.6,
			weave = 0.45,
			chaseSpeedScale = 1.0,
			tagline = "Watch out for spit",
		},
	},
	Chicken = {
		cinematic = {
			displayName = "Wild Chicken",
			dustColor = Color3.fromRGB(196, 180, 140),
			buck = 0.4,
			weave = 0.9,
			chaseSpeedScale = 1.0,
			tagline = "All feathers and panic",
		},
	},
	Duck = {
		cinematic = {
			displayName = "Wild Duck",
			dustColor = Color3.fromRGB(176, 164, 128),
			buck = 0.4,
			weave = 0.8,
			chaseSpeedScale = 1.0,
			tagline = "Waddles faster than you think",
		},
	},
	Turkey = {
		cinematic = {
			displayName = "Wild Turkey",
			dustColor = Color3.fromRGB(180, 160, 120),
			buck = 0.5,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "Proud and puffed up",
		},
	},
	Ostrich = {
		cinematic = {
			displayName = "Wild Ostrich",
			dustColor = Color3.fromRGB(200, 176, 130),
			buck = 0.8,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "Fastest legs on the farm",
		},
	},
	Emu = {
		cinematic = {
			displayName = "Wild Emu",
			dustColor = Color3.fromRGB(196, 170, 126),
			buck = 0.7,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "Shaggy and speedy",
		},
	},
	Rabbit = {
		cinematic = {
			displayName = "Wild Rabbit",
			dustColor = Color3.fromRGB(180, 166, 128),
			buck = 0.5,
			weave = 1.0,
			chaseSpeedScale = 1.0,
			tagline = "Zigs, zags and gone",
		},
	},
	Frog = {
		cinematic = {
			displayName = "Wild Frog",
			dustColor = Color3.fromRGB(120, 130, 90),
			buck = 0.5,
			weave = 0.9,
			chaseSpeedScale = 1.0,
			tagline = "Hop, hop, hop away",
		},
	},
	TreeFrog = {
		cinematic = {
			displayName = "Wild Tree Frog",
			dustColor = Color3.fromRGB(112, 128, 84),
			buck = 0.5,
			weave = 0.95,
			chaseSpeedScale = 1.0,
			tagline = "Sticks to everything but the ground",
		},
	},
	Toucan = {
		cinematic = {
			displayName = "Wild Toucan",
			dustColor = Color3.fromRGB(150, 140, 100),
			buck = 0.5,
			weave = 0.75,
			chaseSpeedScale = 1.0,
			tagline = "All bill and big opinions",
		},
	},
	Koala = {
		cinematic = {
			displayName = "Wild Koala",
			dustColor = Color3.fromRGB(158, 142, 104),
			buck = 0.75,
			weave = 0.3,
			chaseSpeedScale = 1.0,
			tagline = "Hugs hard, bites harder",
		},
	},
	Sloth = {
		cinematic = {
			displayName = "Wild Sloth",
			dustColor = Color3.fromRGB(136, 132, 92),
			buck = 0.6,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "In no hurry, impossible to budge",
		},
	},
	Lemur = {
		cinematic = {
			displayName = "Wild Lemur",
			dustColor = Color3.fromRGB(168, 146, 102),
			buck = 0.8,
			weave = 0.95,
			chaseSpeedScale = 1.0,
			tagline = "Springs for legs, tail for steering",
		},
	},
	Flamingo = {
		cinematic = {
			displayName = "Wild Flamingo",
			dustColor = Color3.fromRGB(196, 168, 150),
			buck = 0.7,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "Pink, proud and quick to panic",
		},
	},
	Macaque = {
		cinematic = {
			displayName = "Wild Macaque",
			dustColor = Color3.fromRGB(150, 128, 92),
			buck = 0.9,
			weave = 0.95,
			chaseSpeedScale = 1.0,
			tagline = "Clever hands, quicker feet",
		},
	},
	GiantTortoise = {
		cinematic = {
			displayName = "Wild Giant Tortoise",
			dustColor = Color3.fromRGB(140, 124, 92),
			buck = 0.35,
			weave = 0.15,
			chaseSpeedScale = 1.0,
			tagline = "No hurry, no stopping it",
		},
	},
	Crocodile = {
		cinematic = {
			displayName = "Wild Crocodile",
			dustColor = Color3.fromRGB(118, 112, 82),
			buck = 1.0,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "All teeth, no manners",
		},
	},
	Hippo = {
		cinematic = {
			displayName = "Wild Hippo",
			dustColor = Color3.fromRGB(112, 90, 76),
			buck = 0.85,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "Two tons of bad temper",
		},
	},
	KomodoDragon = {
		cinematic = {
			displayName = "Wild Komodo Dragon",
			dustColor = Color3.fromRGB(150, 132, 98),
			buck = 0.6,
			weave = 0.45,
			chaseSpeedScale = 1.0,
			tagline = "The last of the dragons",
		},
	},
	Anaconda = {
		cinematic = {
			displayName = "Wild Anaconda",
			dustColor = Color3.fromRGB(132, 126, 88),
			buck = 0.7,
			weave = 0.8,
			chaseSpeedScale = 1.0,
			tagline = "All squeeze, no legs",
		},
	},
	Gorilla = {
		cinematic = {
			displayName = "Wild Gorilla",
			dustColor = Color3.fromRGB(150, 128, 96),
			buck = 0.9,
			weave = 0.35,
			chaseSpeedScale = 1.0,
			tagline = "King of the jungle gym",
		},
	},
	Jaguar = {
		cinematic = {
			displayName = "Wild Jaguar",
			dustColor = Color3.fromRGB(164, 140, 100),
			buck = 0.9,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "You won't hear it coming",
		},
	},
	Tiger = {
		cinematic = {
			displayName = "Wild Tiger",
			dustColor = Color3.fromRGB(170, 142, 100),
			buck = 1.0,
			weave = 0.55,
			chaseSpeedScale = 1.0,
			tagline = "Lord of the Sunken Temple",
		},
	},
	-- Savannah, Zone 7
	Iguana = {
		cinematic = {
			displayName = "Wild Iguana",
			dustColor = Color3.fromRGB(206, 178, 116),
			buck = 0.6,
			weave = 0.8,
			chaseSpeedScale = 1.0,
			tagline = "Sunbathes, then scrambles",
		},
	},
	Armadillo = {
		cinematic = {
			displayName = "Wild Armadillo",
			dustColor = Color3.fromRGB(198, 160, 104),
			buck = 0.5,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "Armoured and in a hurry",
		},
	},
	Vulture = {
		cinematic = {
			displayName = "Wild Vulture",
			dustColor = Color3.fromRGB(204, 176, 120),
			buck = 0.7,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "Bald, hunched and hungry",
		},
	},
	Warthog = {
		cinematic = {
			displayName = "Wild Warthog",
			dustColor = Color3.fromRGB(190, 146, 92),
			buck = 0.9,
			weave = 0.45,
			chaseSpeedScale = 1.0,
			tagline = "Tail up, tusks first",
		},
	},
	Baboon = {
		cinematic = {
			displayName = "Wild Baboon",
			dustColor = Color3.fromRGB(200, 168, 112),
			buck = 1.0,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "Clever hands, big teeth",
		},
	},
	-- Savannah, Zone 8
	Meerkat = {
		cinematic = {
			displayName = "Wild Meerkat",
			dustColor = Color3.fromRGB(208, 174, 112),
			buck = 0.5,
			weave = 0.85,
			chaseSpeedScale = 1.0,
			tagline = "Always on the lookout",
		},
	},
	Zebra = {
		cinematic = {
			displayName = "Wild Zebra",
			dustColor = Color3.fromRGB(204, 170, 112),
			buck = 0.95,
			weave = 0.55,
			chaseSpeedScale = 1.0,
			tagline = "Kicks first, stripes second",
		},
	},
	Gazelle = {
		cinematic = {
			displayName = "Wild Gazelle",
			dustColor = Color3.fromRGB(210, 178, 120),
			buck = 0.8,
			weave = 0.9,
			chaseSpeedScale = 1.0,
			tagline = "Here, there and gone",
		},
	},
	Hyena = {
		cinematic = {
			displayName = "Wild Hyena",
			dustColor = Color3.fromRGB(196, 162, 108),
			buck = 0.9,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "The joke is on you",
		},
	},
	KingCobra = {
		cinematic = {
			displayName = "Wild King Cobra",
			dustColor = Color3.fromRGB(200, 170, 114),
			buck = 0.75,
			weave = 0.75,
			chaseSpeedScale = 1.0,
			tagline = "Long live the king",
		},
	},
	Giraffe = {
		cinematic = {
			displayName = "Wild Giraffe",
			dustColor = Color3.fromRGB(184, 124, 84),
			buck = 0.75,
			weave = 0.3,
			chaseSpeedScale = 1.0,
			tagline = "Head in the clouds, hooves like hammers",
		},
	},
	Cheetah = {
		cinematic = {
			displayName = "Wild Cheetah",
			dustColor = Color3.fromRGB(196, 134, 90),
			buck = 0.8,
			weave = 0.85,
			chaseSpeedScale = 1.0,
			tagline = "Gone before the dust lands",
		},
	},
	Rhino = {
		cinematic = {
			displayName = "Wild Rhino",
			dustColor = Color3.fromRGB(172, 110, 76),
			buck = 1.0,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "Charge first, look later",
		},
	},
	Lion = {
		cinematic = {
			displayName = "Wild Lion",
			dustColor = Color3.fromRGB(188, 126, 82),
			buck = 1.0,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "King of Red Rock Ridge",
		},
	},
	Elephant = {
		cinematic = {
			displayName = "Wild Elephant",
			dustColor = Color3.fromRGB(178, 114, 78),
			buck = 0.9,
			weave = 0.15,
			chaseSpeedScale = 1.0,
			tagline = "It never forgets a lasso",
		},
	},
	Skunk = {
		cinematic = {
			displayName = "Wild Skunk",
			dustColor = Color3.fromRGB(150, 138, 124),
			buck = 0.5,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "Hold your nose",
		},
	},
	RedFox = {
		cinematic = {
			displayName = "Wild Red Fox",
			dustColor = Color3.fromRGB(172, 146, 116),
			buck = 0.65,
			weave = 0.9,
			chaseSpeedScale = 1.0,
			tagline = "Sly, and it knows it",
		},
	},
	BighornSheep = {
		cinematic = {
			displayName = "Wild Bighorn Sheep",
			dustColor = Color3.fromRGB(166, 152, 132),
			buck = 0.8,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "It will not back down",
		},
	},
	Wolverine = {
		cinematic = {
			displayName = "Wild Wolverine",
			dustColor = Color3.fromRGB(140, 122, 102),
			buck = 0.9,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "Small bear, big temper",
		},
	},
	Cougar = {
		cinematic = {
			displayName = "Wild Cougar",
			dustColor = Color3.fromRGB(176, 148, 116),
			buck = 0.85,
			weave = 0.75,
			chaseSpeedScale = 1.0,
			tagline = "You never hear it coming",
		},
	},
	Dodo = {
		cinematic = {
			displayName = "Wild Dodo",
			dustColor = Color3.fromRGB(186, 170, 150),
			buck = 0.5,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "Not extinct down here",
		},
	},
	Procoptodon = {
		cinematic = {
			displayName = "Wild Procoptodon",
			dustColor = Color3.fromRGB(178, 150, 122),
			buck = 0.8,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "The biggest kangaroo ever",
		},
	},
	IrishElk = {
		cinematic = {
			displayName = "Wild Irish Elk",
			dustColor = Color3.fromRGB(160, 148, 126),
			buck = 0.75,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "Mind the antlers",
		},
	},
	Andrewsarchus = {
		cinematic = {
			displayName = "Wild Andrewsarchus",
			dustColor = Color3.fromRGB(156, 136, 112),
			buck = 0.85,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "All jaws and no manners",
		},
	},
	Megatherium = {
		cinematic = {
			displayName = "Wild Megatherium",
			dustColor = Color3.fromRGB(150, 132, 110),
			buck = 0.9,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "A sloth the size of an elephant",
		},
	},
	Compsognathus = {
		cinematic = {
			displayName = "Wild Compsognathus",
			dustColor = Color3.fromRGB(186, 152, 108),
			buck = 0.6,
			weave = 0.9,
			chaseSpeedScale = 1.0,
			tagline = "Small, quick and always hungry",
		},
	},
	Protoceratops = {
		cinematic = {
			displayName = "Wild Protoceratops",
			dustColor = Color3.fromRGB(196, 160, 112),
			buck = 0.7,
			weave = 0.3,
			chaseSpeedScale = 1.0,
			tagline = "Headstrong, frill and all",
		},
	},
	Gallimimus = {
		cinematic = {
			displayName = "Wild Gallimimus",
			dustColor = Color3.fromRGB(190, 156, 112),
			buck = 0.6,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "Built to outrun everything",
		},
	},
	Plateosaurus = {
		cinematic = {
			displayName = "Wild Plateosaurus",
			dustColor = Color3.fromRGB(176, 146, 106),
			buck = 0.75,
			weave = 0.3,
			chaseSpeedScale = 1.0,
			tagline = "Slow to anger, hard to stop",
		},
	},
	Kentrosaurus = {
		cinematic = {
			displayName = "Wild Kentrosaurus",
			dustColor = Color3.fromRGB(170, 142, 104),
			buck = 0.85,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "Watch the spikes",
		},
	},
	-- World 2, zone 4 (Glowcap Forest)
	Microraptor = {
		cinematic = {
			displayName = "Wild Microraptor",
			dustColor = Color3.fromRGB(96, 120, 104),
			buck = 0.55,
			weave = 0.95,
			chaseSpeedScale = 1.0,
			tagline = "Four wings and a bad temper",
		},
	},
	Psittacosaurus = {
		cinematic = {
			displayName = "Wild Psittacosaurus",
			dustColor = Color3.fromRGB(110, 116, 88),
			buck = 0.65,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "A parrot's beak and a temper to match",
		},
	},
	GlowcapStag = {
		cinematic = {
			displayName = "Wild Glowcap Stag",
			dustColor = Color3.fromRGB(104, 128, 110),
			buck = 0.75,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "Follow the glow",
		},
	},
	Iguanodon = {
		cinematic = {
			displayName = "Wild Iguanodon",
			dustColor = Color3.fromRGB(112, 112, 90),
			buck = 0.8,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "Two thumbs, both sharp",
		},
	},
	Arthropleura = {
		cinematic = {
			displayName = "Wild Arthropleura",
			dustColor = Color3.fromRGB(110, 96, 80),
			buck = 0.6,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "So many legs, all of them fast",
		},
	},
	-- World 2, zone 5 (Crystal Caverns)
	Carbuncle = {
		cinematic = {
			displayName = "Wild Carbuncle",
			dustColor = Color3.fromRGB(214, 196, 220),
			buck = 0.6,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "The gem is not for sale",
		},
	},
	Caihong = {
		cinematic = {
			displayName = "Wild Caihong",
			dustColor = Color3.fromRGB(188, 190, 214),
			buck = 0.55,
			weave = 0.65,
			chaseSpeedScale = 1.0,
			tagline = "Blink and it's a rainbow",
		},
	},
	Pulmonoscorpius = {
		cinematic = {
			displayName = "Wild Pulmonoscorpius",
			dustColor = Color3.fromRGB(176, 172, 196),
			buck = 0.6,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "Mind both ends",
		},
	},
	Ankylosaurus = {
		cinematic = {
			displayName = "Wild Ankylosaurus",
			dustColor = Color3.fromRGB(180, 168, 186),
			buck = 0.9,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "Built like a boulder",
		},
	},
	Kosmoceratops = {
		cinematic = {
			displayName = "Wild Kosmoceratops",
			dustColor = Color3.fromRGB(186, 172, 188),
			buck = 0.85,
			weave = 0.3,
			chaseSpeedScale = 1.0,
			tagline = "Fifteen horns, no patience",
		},
	},
	-- World 2, zone 6 (Frozen Vault)
	Leaellynasaura = {
		cinematic = {
			displayName = "Wild Leaellynasaura",
			dustColor = Color3.fromRGB(206, 218, 230),
			buck = 0.6,
			weave = 0.9,
			chaseSpeedScale = 1.0,
			tagline = "Mostly tail, and quick with it",
		},
	},
	DireWolf = {
		cinematic = {
			displayName = "Wild Dire Wolf",
			dustColor = Color3.fromRGB(198, 212, 226),
			buck = 0.85,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "Winter runs with the pack",
		},
	},
	WoollyRhino = {
		cinematic = {
			displayName = "Wild Woolly Rhino",
			dustColor = Color3.fromRGB(202, 214, 226),
			buck = 1.0,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "An ice age with a horn on it",
		},
	},
	Yeti = {
		cinematic = {
			displayName = "Wild Yeti",
			dustColor = Color3.fromRGB(212, 222, 234),
			buck = 0.9,
			weave = 0.35,
			chaseSpeedScale = 1.0,
			tagline = "Nobody will believe you",
		},
	},
	WoollyMammoth = {
		cinematic = {
			displayName = "Wild Woolly Mammoth",
			dustColor = Color3.fromRGB(204, 214, 224),
			buck = 0.9,
			weave = 0.15,
			chaseSpeedScale = 1.0,
			tagline = "The ice remembers its steps",
		},
	},
	-- World 2, zone 7 (Bone Canyon)
	Velociraptor = {
		cinematic = {
			displayName = "Wild Velociraptor",
			dustColor = Color3.fromRGB(202, 170, 124),
			buck = 0.65,
			weave = 0.8,
			chaseSpeedScale = 1.0,
			tagline = "Its name means swift thief",
		},
	},
	Pteranodon = {
		cinematic = {
			displayName = "Wild Pteranodon",
			dustColor = Color3.fromRGB(206, 178, 134),
			buck = 0.6,
			weave = 0.5,
			chaseSpeedScale = 1.0,
			tagline = "All that beak, and not one tooth",
		},
	},
	Pachycephalosaurus = {
		cinematic = {
			displayName = "Wild Pachycephalosaurus",
			dustColor = Color3.fromRGB(196, 160, 116),
			buck = 0.8,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "Thick-headed, and proud of it",
		},
	},
	Utahraptor = {
		cinematic = {
			displayName = "Wild Utahraptor",
			dustColor = Color3.fromRGB(198, 156, 110),
			buck = 0.8,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "The biggest raptor ever found",
		},
	},
	Stegosaurus = {
		cinematic = {
			displayName = "Wild Stegosaurus",
			dustColor = Color3.fromRGB(188, 152, 108),
			buck = 0.9,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "Small brain, big spikes",
		},
	},
	-- World 2, zone 8 (Lava Fields)
	FireSalamander = {
		cinematic = {
			displayName = "Wild Fire Salamander",
			dustColor = Color3.fromRGB(120, 104, 96),
			buck = 0.6,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "Born in the embers",
		},
	},
	Concavenator = {
		cinematic = {
			displayName = "Wild Concavenator",
			dustColor = Color3.fromRGB(134, 110, 96),
			buck = 0.75,
			weave = 0.6,
			chaseSpeedScale = 1.0,
			tagline = "The hunter with a hump",
		},
	},
	Carnotaurus = {
		cinematic = {
			displayName = "Wild Carnotaurus",
			dustColor = Color3.fromRGB(132, 104, 92),
			buck = 0.85,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "All horns, hardly any arms",
		},
	},
	Spinosaurus = {
		cinematic = {
			displayName = "Wild Spinosaurus",
			dustColor = Color3.fromRGB(126, 108, 98),
			buck = 0.85,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "King of the lava river",
		},
	},
	TRex = {
		cinematic = {
			displayName = "Wild T. Rex",
			dustColor = Color3.fromRGB(124, 102, 90),
			buck = 0.95,
			weave = 0.2,
			chaseSpeedScale = 1.0,
			tagline = "The boss of all dinosaurs",
		},
	},
	-- World 2, zone 9 (Golden City)
	Griffin = {
		cinematic = {
			displayName = "Wild Griffin",
			dustColor = Color3.fromRGB(214, 184, 110),
			buck = 0.8,
			weave = 0.8,
			chaseSpeedScale = 1.0,
			tagline = "Half eagle, half lion, all pride",
		},
	},
	Tsintaosaurus = {
		cinematic = {
			displayName = "Wild Tsintaosaurus",
			dustColor = Color3.fromRGB(206, 178, 126),
			buck = 0.65,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "Follow the crest",
		},
	},
	Quetzalcoatlus = {
		cinematic = {
			displayName = "Wild Quetzalcoatlus",
			dustColor = Color3.fromRGB(204, 176, 130),
			buck = 0.6,
			weave = 0.7,
			chaseSpeedScale = 1.0,
			tagline = "As tall as a giraffe, and that beak",
		},
	},
	Giganotosaurus = {
		cinematic = {
			displayName = "Wild Giganotosaurus",
			dustColor = Color3.fromRGB(186, 146, 92),
			buck = 0.95,
			weave = 0.4,
			chaseSpeedScale = 1.0,
			tagline = "The biggest bite in the Golden City",
		},
	},
	Brachiosaurus = {
		cinematic = {
			displayName = "Wild Brachiosaurus",
			dustColor = Color3.fromRGB(170, 150, 110),
			buck = 0.7,
			weave = 0.15,
			chaseSpeedScale = 1.0,
			tagline = "The ground shakes before you see it",
		},
	},
} :: { [string]: { cinematic: Cinematic } }

-- Per-variant cinematic overrides (look only; stats are per species).
AnimalStats.VARIANTS = {
	Cow_Highland = { cinematic = { displayName = "Wild Highland Cow" } },
	Cow_Bull = { cinematic = { displayName = "Wild Bull", tagline = "Horns first, questions later", buck = 1.0 } },
	Pig_Hog = { cinematic = { displayName = "Wild Hog", tagline = "Tusks and temper", buck = 0.9 } },
	Gorilla_Silverback = { cinematic = { displayName = "Wild Silverback", tagline = "The boss of the jungle" } },
	Cheetah_King = { cinematic = { displayName = "Wild King Cheetah", tagline = "Royal stripes, royal speed" } },
	Lion_Lioness = { cinematic = { displayName = "Wild Lioness", tagline = "She does the hunting around here" } },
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

-- The stats of a variant ("Horse_Bay") or species ("Horse"). A gold or diamond one
-- (`finish`) is called "Gold Horse" instead of "Wild Horse"; its numbers are the same.
function AnimalStats.get(variantOrSpecies: string, finish: string?): Profile
	local species = speciesOf(variantOrSpecies)
	local base: { cinematic: Cinematic } = AnimalStats.SPECIES[species] or FALLBACK
	local over = AnimalStats.VARIANTS[variantOrSpecies] or {}
	local cin = table.clone(base.cinematic)
	if type(over.cinematic) == "table" then
		for k, v in over.cinematic do
			(cin :: any)[k] = v
		end
	end
	if Finishes.get(finish) then
		cin.displayName = AnimalInfo.label(variantOrSpecies, nil, finish)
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
