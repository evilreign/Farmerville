--!strict
-- What the farm animals give: one good for each species. This is the only list
-- of them; the inventory, the index, the orders and the server all read it.
--
--   Goods.forSpecies("Cow")          -> { id = "cow_milk", name = "Cow Milk", ... } or nil
--   Goods.key("cow_milk", "Big")     -> "cow_milk:Big", how a good is counted and saved
--   Goods.parse("cow_milk:Big")      -> good, "Big"   (good, nil for an ordinary one; nil for a bad key)
--   Goods.label("cow_milk:Big")      -> "Big Cow Milk"
--
-- A player's goods are { [key] = count } (PlayerData data.goods, PlayerState.goods).
-- Sizes use the ids of AnimalInfo.SIZE_CLASSES. The pictures are Blender models
-- (assets/blender/animal_items.py and one script for each jungle zone), built by Shared/Models/Good.luau.

local Goods = {}

export type Good = {
	id: string, -- saved with players' data: never rename one
	name: string,
	description: string,
	species: { string }, -- the animals that give it
	source: string, -- "From cows"
	asset: string, -- the model in ReplicatedStorage.Assets.Goods
	shape: string, -- the stand-in until that is imported (Models/Good.luau)
	color: Color3, -- the stand-in's colour, and the tint behind the picture
	order: number, -- place in lists
}

-- A big, huge or gigantic animal gives a good of its own size this often, and
-- an ordinary one otherwise.
Goods.SIZED_CHANCE = 0.5

local rgb = Color3.fromRGB

Goods.LIST = {} :: { Good }
Goods.BY_ID = {} :: { [string]: Good }
local bySpecies: { [string]: Good } = {}

local function add(id: string, name: string, species: string, source: string, asset: string, shape: string, color: Color3, description: string)
	local good: Good = {
		id = id,
		name = name,
		description = description,
		species = { species },
		source = "From " .. source,
		asset = "Good_" .. asset,
		shape = shape,
		color = color,
		order = #Goods.LIST + 1,
	}
	table.insert(Goods.LIST, good)
	Goods.BY_ID[id] = good
	bySpecies[species] = good
end

add("cow_milk", "Cow Milk", "Cow", "cows", "CowMilk", "bottle", rgb(255, 250, 238), "Fresh from the pail, in a glass bottle.")
add("goat_milk", "Goat Milk", "Goat", "goats", "GoatMilk", "bottle", rgb(132, 190, 124), "Rich and creamy, under a gingham cloth.")
add("donkey_milk", "Donkey Milk", "Donkey", "donkeys", "DonkeyMilk", "bottle", rgb(108, 160, 200), "A rare treat, brought in an enamel churn.")
add("sheep_wool", "Sheep Wool", "Sheep", "sheep", "SheepWool", "ball", rgb(250, 240, 216), "A plump, curly fleece.")
add("llama_wool", "Llama Wool", "Llama", "llamas", "LlamaWool", "ball", rgb(214, 146, 88), "Spun into a warm ball of yarn.")
add("chicken_egg", "Chicken Egg", "Chicken", "chickens", "ChickenEgg", "egg", rgb(226, 168, 120), "Still warm from the nest.")
add("ostrich_egg", "Ostrich Egg", "Ostrich", "ostriches", "OstrichEgg", "egg", rgb(246, 232, 200), "One of these feeds the whole village.")
add("duck_feather", "Duck Feather", "Duck", "ducks", "DuckFeather", "feather", rgb(84, 172, 190), "White and curled, with a flash of blue.")
add("turkey_feather", "Turkey Feather", "Turkey", "turkeys", "TurkeyFeather", "feather", rgb(170, 100, 56), "Broad, barred and good for a hat.")
add("emu_feather", "Emu Feather", "Emu", "emus", "EmuFeather", "feather", rgb(150, 122, 96), "Two shaggy plumes from one quill.")
-- All hair is called the same; the picture and the source tell them apart.
add("horse_hair", "Tuft of Hair", "Horse", "horses", "HorseHair", "tuft", rgb(196, 108, 56), "Long and glossy, tied with a red ribbon.")
add("buffalo_hair", "Tuft of Hair", "Buffalo", "bison", "BuffaloHair", "tuft", rgb(128, 84, 54), "Thick, dark and shaggy.")
add("rabbit_hair", "Tuft of Hair", "Rabbit", "rabbits", "RabbitHair", "tuft", rgb(250, 240, 230), "The softest thing on the farm.")
add("truffle", "Truffle", "Pig", "pigs", "Truffle", "ball", rgb(112, 82, 68), "Sniffed out and dug up by a clever snout.")
add("frog_slime", "Frog Slime", "Frog", "frogs", "FrogSlime", "bottle", rgb(140, 214, 62), "Nobody asks what it's for.")
-- The jungle, Zone 4 (assets/blender/zone4_items.py).
add("jungle_dew", "Jungle Dew", "TreeFrog", "tree frogs", "JungleDew", "ball", rgb(120, 206, 240), "A perfect drop, carried down from the treetops.")
add("toucan_feather", "Toucan Feather", "Toucan", "toucans", "ToucanFeather", "feather", rgb(250, 190, 60), "Glossy black, dipped in yellow and red.")
add("eucalyptus_oil", "Eucalyptus Oil", "Koala", "koalas", "EucalyptusOil", "bottle", rgb(128, 196, 140), "Smells like a koala's breath, in a good way.")
add("sloth_moss", "Sloth Moss", "Sloth", "sloths", "SlothMoss", "ball", rgb(132, 180, 72), "It grew in the fur while nobody was moving.")
add("lemur_hair", "Tuft of Hair", "Lemur", "lemurs", "LemurHair", "tuft", rgb(120, 118, 128), "Ringed black and white, right to the tip.")

function Goods.forSpecies(species: string): Good?
	return bySpecies[species]
end

function Goods.key(id: string, classId: string?): string
	return if classId then id .. ":" .. classId else id
end

local CLASSES = { Big = true, Huge = true, Gigantic = true }

function Goods.parse(key: any): (Good?, string?)
	if type(key) ~= "string" then
		return nil, nil
	end
	local id, class = string.match(key, "^([^:]+):(.+)$")
	if not id then
		return Goods.BY_ID[key], nil
	elseif not CLASSES[class] then
		return nil, nil
	end
	local good = Goods.BY_ID[id]
	return good, if good then class else nil
end

function Goods.label(key: string): string
	local good, class = Goods.parse(key)
	if not good then
		return key
	end
	return if class then class .. " " .. good.name else good.name
end

-- The key an animal of this species and size class gives. `roll` is 0..1.
function Goods.roll(species: string, classId: string?, roll: number): string?
	local good = bySpecies[species]
	if not good then
		return nil
	end
	return Goods.key(good.id, if classId and roll < Goods.SIZED_CHANCE then classId else nil)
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

return Goods
