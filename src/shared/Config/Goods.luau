--!strict
-- What the farm animals give: one good for each species. This is the only list
-- of them; the inventory, the index, the orders and the server all read it.
--
--   Goods.forSpecies("Cow")          -> { id = "cow_milk", name = "Cow Milk", ... } or nil
--   Goods.key("cow_milk", "Big")     -> "cow_milk:Big", how a good is counted and saved
--   Goods.key("cow_milk", "Big", "Gold") -> "cow_milk:Big:Gold"; without a size "cow_milk:Gold"
--   Goods.parse("cow_milk:Big:Gold") -> good, "Big", "Gold"   (nil for each part it hasn't got; nil for a bad key)
--   Goods.label("cow_milk:Big:Gold") -> "Big Gold Cow Milk"
--
-- A player's goods are { [key] = count } (PlayerData data.goods, PlayerState.goods).
-- Sizes use the ids of AnimalInfo.SIZE_CLASSES, and gold and diamond those of
-- Config/Finishes.luau. The pictures are Blender models
-- (assets/blender/animal_items*.py), built by Shared/Models/Good.luau.

local Finishes = require(script.Parent.Finishes)

local Goods = {}

export type Good = {
	id: string, -- saved with players' data: never rename one
	name: string, -- always says which animal it is from
	description: string,
	species: { string }, -- the animals that give it
	asset: string, -- the model in ReplicatedStorage.Assets.Goods
	shape: string, -- the stand-in until that is imported (Models/Good.luau)
	color: Color3, -- the stand-in's colour, and the tint behind the picture
	order: number, -- place in lists
}

-- A big, huge or gigantic animal gives a good of its own size this often, and
-- an ordinary one otherwise.
Goods.SIZED_CHANCE = 0.5
-- The same for a gold or diamond animal and a good of its finish. A big gold one
-- rolls for each apart.
Goods.FINISH_CHANCE = 0.5

local rgb = Color3.fromRGB

Goods.LIST = {} :: { Good }
Goods.BY_ID = {} :: { [string]: Good }
local bySpecies: { [string]: Good } = {}

local function add(id: string, name: string, species: string, asset: string, shape: string, color: Color3, description: string)
	local good: Good = {
		id = id,
		name = name,
		description = description,
		species = { species },
		asset = "Good_" .. asset,
		shape = shape,
		color = color,
		order = #Goods.LIST + 1,
	}
	table.insert(Goods.LIST, good)
	Goods.BY_ID[id] = good
	bySpecies[species] = good
end

add("cow_milk", "Cow Milk", "Cow", "CowMilk", "bottle", rgb(255, 250, 238), "Fresh from the pail, in a glass bottle.")
add("goat_milk", "Goat Milk", "Goat", "GoatMilk", "bottle", rgb(132, 190, 124), "Rich and creamy, under a gingham cloth.")
add("donkey_milk", "Donkey Milk", "Donkey", "DonkeyMilk", "bottle", rgb(108, 160, 200), "A rare treat, brought in an enamel churn.")
add("sheep_wool", "Sheep Wool", "Sheep", "SheepWool", "ball", rgb(250, 240, 216), "A plump, curly fleece, and somebody is still in there.")
add("llama_wool", "Llama Wool", "Llama", "LlamaWool", "ball", rgb(214, 146, 88), "A ball of yarn, wound up to look like its owner.")
add("chicken_egg", "Chicken Egg", "Chicken", "ChickenEgg", "egg", rgb(226, 168, 120), "Three of them, still warm, and the hen came too.")
add("ostrich_egg", "Ostrich Egg", "Ostrich", "OstrichEgg", "egg", rgb(246, 232, 200), "One of these feeds the whole village.")
add("duck_feather", "Duck Feather", "Duck", "DuckFeather", "feather", rgb(84, 172, 190), "White, with a flash of blue, in an inkpot that nearly quacks.")
add("turkey_feather", "Turkey Feather", "Turkey", "TurkeyFeather", "feather", rgb(170, 100, 56), "Broad, barred and good for a hat.")
add("emu_feather", "Emu Feather", "Emu", "EmuFeather", "feather", rgb(150, 122, 96), "Two shaggy plumes from one quill.")
add("horse_hair", "Horsehair", "Horse", "HorseHair", "tuft", rgb(196, 108, 56), "A long, glossy mane, on a hobby horse of its own.")
add("buffalo_hair", "Buffalo Hair", "Buffalo", "BuffaloHair", "tuft", rgb(128, 84, 54), "Thick, dark and shaggy, with horns to match.")
add("rabbit_hair", "Rabbit Fur", "Rabbit", "RabbitHair", "tuft", rgb(250, 240, 230), "The softest thing on the farm, long ears and all.")
add("truffle", "Pig Truffle", "Pig", "Truffle", "ball", rgb(112, 82, 68), "The truffle that takes after the pig who found it.")
add("frog_slime", "Frog Slime", "Frog", "FrogSlime", "bottle", rgb(140, 214, 62), "Nobody asks what it's for.")
-- Zone 4
add("tree_frog_slime", "Tree Frog Slime", "TreeFrog", "TreeFrogSlime", "bottle", rgb(74, 206, 122), "It bubbles out of its bamboo cup and glows a little.")
add("toucan_feather", "Toucan Feather", "Toucan", "ToucanFeather", "feather", rgb(48, 48, 62), "Glossy black, with a tip as bright as the beak.")
add("koala_fur", "Koala Fur", "Koala", "KoalaFur", "tuft", rgb(168, 172, 182), "Thick and grey, and it smells of eucalyptus.")
add("sloth_milk", "Sloth Milk", "Sloth", "SlothMilk", "bottle", rgb(196, 206, 150), "It took all day to fill this.")
add("lemur_fur", "Lemur Fur", "Lemur", "LemurFur", "tuft", rgb(150, 150, 160), "Ringed in black and white, like the tail.")
-- Zone 5
add("flamingo_feather", "Flamingo Feather", "Flamingo", "FlamingoFeather", "feather", rgb(255, 130, 164), "The pinkest thing in the lagoon.")
add("macaque_fur", "Macaque Fur", "Macaque", "MacaqueFur", "tuft", rgb(190, 160, 126), "Warm enough for a hot spring in the snow.")
add("tortoise_egg", "Giant Tortoise Egg", "GiantTortoise", "TortoiseEgg", "egg", rgb(236, 228, 206), "Round, heavy and in no hurry to hatch.")
add("crocodile_tooth", "Crocodile Tooth", "Crocodile", "CrocodileTooth", "ball", rgb(244, 234, 208), "It had plenty to spare.")
add("hippo_milk", "Hippo Milk", "Hippo", "HippoMilk", "bottle", rgb(244, 176, 190), "A big jug from a very big mother.")
-- Zone 6
add("komodo_scale", "Komodo Dragon Scale", "KomodoDragon", "KomodoScale", "ball", rgb(128, 136, 142), "As tough as a knight's armour.")
add("anaconda_egg", "Anaconda Egg", "Anaconda", "AnacondaEgg", "egg", rgb(226, 226, 178), "Soft, long and best left alone.")
add("gorilla_hair", "Gorilla Hair", "Gorilla", "GorillaHair", "tuft", rgb(62, 62, 72), "Coarse and black, with a touch of silver.")
add("jaguar_milk", "Jaguar Milk", "Jaguar", "JaguarMilk", "bottle", rgb(236, 170, 76), "Whoever fetched this was very brave.")
add("tiger_fur", "Tiger Striped Fur", "Tiger", "TigerFur", "tuft", rgb(240, 134, 46), "Bold orange with stripes of black.")
-- Zone 7
add("iguana_egg", "Iguana Egg", "Iguana", "IguanaEgg", "egg", rgb(214, 230, 196), "Dug out of the warm sand.")
add("armadillo_milk", "Armadillo Milk", "Armadillo", "ArmadilloMilk", "bottle", rgb(204, 164, 130), "In a bottle as well armoured as its owner.")
add("vulture_feather", "Vulture Feather", "Vulture", "VultureFeather", "feather", rgb(78, 60, 52), "Dark, ragged and a little bit spooky.")
add("warthog_hair", "Warthog Hair", "Warthog", "WarthogHair", "tuft", rgb(146, 92, 62), "Stiff bristles, good for a brush.")
add("baboon_fur", "Baboon Fur", "Baboon", "BaboonFur", "tuft", rgb(160, 144, 94), "Olive and gold, from a proud cape.")
-- Zone 8
add("meerkat_milk", "Meerkat Milk", "Meerkat", "MeerkatMilk", "bottle", rgb(226, 190, 140), "A tiny bottle, always on the lookout.")
add("zebra_hair", "Zebra Striped Hair", "Zebra", "ZebraHair", "tuft", rgb(236, 236, 236), "Black on white, or white on black?")
add("gazelle_milk", "Gazelle Milk", "Gazelle", "GazelleMilk", "bottle", rgb(222, 164, 104), "Light, sweet and gone in a flash.")
add("hyena_fur", "Hyena Fur", "Hyena", "HyenaFur", "tuft", rgb(186, 154, 108), "Scruffy and spotted. No laughing matter.")
add("cobra_venom", "King Cobra Venom", "KingCobra", "CobraVenom", "bottle", rgb(164, 222, 60), "Handle with care, and never drink it.")
-- Zone 9
add("giraffe_hair", "Giraffe Tail Hair", "Giraffe", "GiraffeHair", "tuft", rgb(76, 54, 42), "Long, dark and strong as wire, in a braid.")
add("cheetah_fur", "Cheetah Spotted Fur", "Cheetah", "CheetahFur", "tuft", rgb(240, 190, 92), "Golden, with spots that look fast standing still.")
add("rhino_milk", "Rhino Milk", "Rhino", "RhinoMilk", "bottle", rgb(160, 164, 174), "Served in a churn that can take a knock.")
add("lion_hair", "Lion Mane Hair", "Lion", "LionHair", "tuft", rgb(200, 122, 46), "A rosette of mane, fit for the king of the savannah.")
add("elephant_milk", "Elephant Milk", "Elephant", "ElephantMilk", "bottle", rgb(150, 160, 180), "Enough here for the whole village.")
-- World 2, zone 1
add("skunk_perfume", "Skunk Perfume", "Skunk", "SkunkPerfume", "bottle", rgb(150, 80, 200), "One drop is plenty. Even the skunk wears a peg.")
add("red_fox_fur", "Red Fox Fur", "RedFox", "RedFoxFur", "tuft", rgb(226, 112, 50), "It sleeps like this. Please don't wake it.")
add("bighorn_wool", "Bighorn Winter Wool", "BighornSheep", "BighornWool", "ball", rgb(132, 98, 70), "It rubs its coat off on the rocks each spring.")
add("wolverine_fur", "Wolverine Fur", "Wolverine", "WolverineFur", "tuft", rgb(98, 68, 50), "Frost will not stick to it. Neither will manners.")
add("cougar_milk", "Cougar Milk", "Cougar", "CougarMilk", "bottle", rgb(206, 142, 84), "You never saw the cougar. It saw you.")
-- World 2, zone 2
add("dodo_egg", "Dodo Egg", "Dodo", "DodoEgg", "egg", rgb(238, 228, 204), "Only ever one. The dodo won't let go of it.")
add("procoptodon_fur", "Procoptodon Fur", "Procoptodon", "ProcoptodonFur", "tuft", rgb(196, 156, 104), "There's always room in the pouch for one more roll.")
add("irish_elk_milk", "Irish Elk Milk", "IrishElk", "IrishElkMilk", "bottle", rgb(176, 96, 56), "Takes up the whole shelf.")
add("andrewsarchus_hair", "Andrewsarchus Hair", "Andrewsarchus", "AndrewsarchusHair", "tuft", rgb(112, 80, 58), "Sweeps up. Eats what it finds.")
add("megatherium_fur", "Megatherium Fur", "Megatherium", "MegatheriumFur", "tuft", rgb(150, 100, 66), "One sloth, one whole carpet.")
-- World 2, zone 3
add("compsognathus_egg", "Compsognathus Egg", "Compsognathus", "CompsognathusEgg", "egg", rgb(168, 92, 62), "It ran off with the spoon.")
add("protoceratops_scale", "Protoceratops Scale", "Protoceratops", "ProtoceratopsScale", "ball", rgb(236, 180, 100), "A shield for somebody who already has one.")
add("gallimimus_skin", "Gallimimus Shed Skin", "Gallimimus", "GallimimusSkin", "ball", rgb(226, 204, 168), "It ran right out of its own skin.")
add("plateosaurus_egg", "Plateosaurus Egg", "Plateosaurus", "PlateosaurusEgg", "egg", rgb(206, 200, 146), "All neck and tail, and all of it round the egg.")
add("kentrosaurus_spike", "Kentrosaurus Spike", "Kentrosaurus", "KentrosaurusSpike", "ball", rgb(224, 170, 110), "It grew one too many. Lucky you.")
-- World 2, zone 4
add("microraptor_egg", "Microraptor Egg", "Microraptor", "MicroraptorEgg", "egg", rgb(70, 96, 160), "Four wings, one egg, no plans to share.")
add("psittacosaurus_quill", "Psittacosaurus Quill", "Psittacosaurus", "PsittacosaurusQuill", "tuft", rgb(170, 140, 92), "It writes back.")
add("glowcap_stag_milk", "Glowcap Stag Milk", "GlowcapStag", "GlowcapStagMilk", "bottle", rgb(150, 84, 48), "Glows in the dark. So will you.")
add("iguanodon_egg", "Iguanodon Egg", "Iguanodon", "IguanodonEgg", "egg", rgb(104, 140, 72), "Thumbs up from the parent.")
add("arthropleura_skin", "Arthropleura Shed Skin", "Arthropleura", "ArthropleuraSkin", "ball", rgb(116, 68, 68), "Sleeps one. Has far more legs than that.")
-- World 2, zone 5
add("carbuncle_fur", "Carbuncle Fur", "Carbuncle", "CarbuncleFur", "tuft", rgb(240, 210, 192), "The gem is not for sale. It checked.")
add("caihong_feather", "Caihong Rainbow Feather", "Caihong", "CaihongFeather", "tuft", rgb(42, 112, 220), "It can't stop looking at itself.")
add("pulmonoscorpius_shell", "Pulmonoscorpius Shell", "Pulmonoscorpius", "PulmonoscorpiusShell", "ball", rgb(76, 84, 106), "A safe place for gems. Mind the lid.")
add("ankylosaurus_egg", "Ankylosaurus Egg", "Ankylosaurus", "AnkylosaurusEgg", "egg", rgb(200, 224, 216), "The best guarded egg in the caverns.")
add("kosmoceratops_horn", "Kosmoceratops Horn Sheath", "Kosmoceratops", "KosmoceratopsHorn", "ball", rgb(206, 170, 120), "It only knows one tune, and it's loud.")
-- World 2, zone 6
add("leaellynasaura_egg", "Leaellynasaura Egg", "Leaellynasaura", "LeaellynasauraEgg", "egg", rgb(238, 230, 208), "Hatched a little early to say hello.")
add("dire_wolf_fur", "Dire Wolf Fur", "DireWolf", "DireWolfFur", "tuft", rgb(166, 158, 146), "A very warm hat. It bites the wind.")
add("woolly_rhino_milk", "Woolly Rhino Milk", "WoollyRhino", "WoollyRhinoMilk", "bottle", rgb(126, 82, 52), "On tap. Ask nicely first.")
add("yeti_milk", "Yeti Milk", "Yeti", "YetiMilk", "bottle", rgb(214, 224, 238), "It swears it hasn't had any.")
add("woolly_mammoth_wool", "Woolly Mammoth Wool", "WoollyMammoth", "WoollyMammothWool", "ball", rgb(148, 92, 56), "Brings its own knitting needles.")
-- World 2, zone 7
add("velociraptor_egg", "Velociraptor Egg", "Velociraptor", "VelociraptorEgg", "egg", rgb(142, 206, 198), "Nothing gets past this goalkeeper.")
add("pteranodon_skin", "Pteranodon Shed Skin", "Pteranodon", "PteranodonSkin", "ball", rgb(196, 146, 98), "Keeps the rain off. Hold on when it's windy.")
add("pachycephalosaurus_egg", "Pachycephalosaurus Egg", "Pachycephalosaurus", "PachycephalosaurusEgg", "egg", rgb(250, 240, 214), "Please, nobody say headbutt.")
add("utahraptor_tooth", "Utahraptor Tooth", "Utahraptor", "UtahraptorTooth", "ball", rgb(166, 76, 44), "It lost a tooth and gained a necklace.")
add("stegosaurus_spike", "Stegosaurus Tail Spike", "Stegosaurus", "StegosaurusSpike", "ball", rgb(222, 200, 160), "Too sharp for a teddy bear. Don't tell it.")
-- World 2, zone 8
add("fire_salamander_skin", "Fire Salamander Shed Skin", "FireSalamander", "FireSalamanderSkin", "ball", rgb(240, 150, 40), "A blanket that is already warm.")
add("concavenator_scale", "Concavenator Scale", "Concavenator", "ConcavenatorScale", "ball", rgb(224, 120, 56), "Goes much faster with the wind behind it.")
add("carnotaurus_egg", "Carnotaurus Egg", "Carnotaurus", "CarnotaurusEgg", "egg", rgb(150, 56, 44), "The only egg cup that growls.")
add("spinosaurus_egg", "Spinosaurus Egg", "Spinosaurus", "SpinosaurusEgg", "egg", rgb(232, 236, 228), "First class, right in front of the sail.")
add("trex_tooth", "T. Rex Tooth", "TRex", "TRexTooth", "ball", rgb(244, 232, 204), "Big tooth. Small arms. Nobody laughs.")
-- World 2, zone 9
add("griffin_feather", "Griffin Feather", "Griffin", "GriffinFeather", "tuft", rgb(236, 176, 62), "Solid gold, and it still tickles.")
add("tsintaosaurus_skin", "Tsintaosaurus Crest Skin", "Tsintaosaurus", "TsintaosaurusSkin", "ball", rgb(214, 160, 76), "Every party needs a hat like this.")
add("quetzalcoatlus_egg", "Quetzalcoatlus Egg", "Quetzalcoatlus", "QuetzalcoatlusEgg", "egg", rgb(250, 240, 214), "Special delivery. No signature needed.")
add("giganotosaurus_tooth", "Giganotosaurus Tooth", "Giganotosaurus", "GiganotosaurusTooth", "ball", rgb(246, 234, 206), "First prize for the biggest bite.")
add("brachiosaurus_tooth", "Brachiosaurus Tooth", "Brachiosaurus", "BrachiosaurusTooth", "ball", rgb(132, 166, 80), "It has a wobbly one coming next.")

function Goods.forSpecies(species: string): Good?
	return bySpecies[species]
end

function Goods.key(id: string, classId: string?, finishId: string?): string
	local key = if classId then id .. ":" .. classId else id
	return if finishId then key .. ":" .. finishId else key
end

local CLASSES = { Big = true, Huge = true, Gigantic = true }

-- The good, its size class and its finish.
function Goods.parse(key: any): (Good?, string?, string?)
	if type(key) ~= "string" then
		return nil, nil, nil
	end
	local parts = string.split(key, ":")
	local good = Goods.BY_ID[parts[1]]
	local class: string? = nil
	local at = 2
	if CLASSES[parts[at]] then
		class = parts[at]
		at += 1
	end
	local finish = Finishes.clean(parts[at])
	if finish then
		at += 1
	end
	if not good or parts[at] ~= nil then
		return nil, nil, nil -- unknown, or something left over
	end
	return good, class, finish
end

function Goods.label(key: string): string
	local good, class, finishId = Goods.parse(key)
	if not good then
		return key
	end
	local finish = Finishes.get(finishId)
	local name = if finish then finish.name .. " " .. good.name else good.name
	return if class then class .. " " .. name else name
end

-- The key an animal of this species, size class and finish gives. The rolls are
-- 0..1: `sizeRoll` decides whether it has the size, `finishRoll` whether it has the finish.
function Goods.roll(species: string, classId: string?, sizeRoll: number, finishId: string?, finishRoll: number): string?
	local good = bySpecies[species]
	if not good then
		return nil
	end
	return Goods.key(
		good.id,
		if classId and sizeRoll < Goods.SIZED_CHANCE then classId else nil,
		if finishId and finishRoll < Goods.FINISH_CHANCE then finishId else nil
	)
end

-- A clean copy of saved goods: known keys and whole numbers only.
function Goods.clean(raw: any): { [string]: number }
	local out = {}
	if type(raw) == "table" then
		for key, count in raw do
			if Goods.parse(key) and type(count) == "number" and count >= 1 and count < math.huge then
				out[key] = math.floor(count)
			end
		end
	end
	return out
end

-- A clean copy of when the last one of each was collected, for the goods they have.
function Goods.cleanTimes(raw: any, goods: { [string]: number }): { [string]: number }
	local out = {}
	if type(raw) == "table" then
		for key, time in raw do
			if goods[key] and type(time) == "number" and time > 0 and time < math.huge then
				out[key] = time
			end
		end
	end
	return out
end

return Goods
