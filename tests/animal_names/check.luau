-- The name of every animal a player can own reads as words: "Rainbow Black Caihong", not "RainbowBlack Caihong".
--   lune run tests/animal_names/check.luau
local fs = require("@lune/fs")
local World = require("../leaving/server")
local server = World.newServer(World.newStore())
local AnimalInfo = server.run("src/shared/AnimalInfo")

local failed, names = 0, 0
local function check(name: string, ok: boolean, detail: any?)
	if not ok then
		failed += 1
	end
	if not ok or detail then
		print((if ok then "ok    " else "FAIL  ") .. name .. (if detail then "  (" .. tostring(detail) .. ")" else ""))
	end
end

local two = {}
for _, file in fs.readDir("assets/Animals") do
	local variant = string.match(file, "^(%w+_%w+)%.glb$")
	if variant and AnimalInfo.SPECIES[AnimalInfo.speciesOf(variant)] and not string.find(variant, "_Gold$") and not string.find(variant, "_Diamond$") then
		local label = AnimalInfo.label(variant)
		names += 1
		check(variant .. " is run together: " .. label, not string.find(label, "%l%u"))
		local species, colour = string.match(variant, "^([^_]+)_(.+)$")
		if string.find(colour, "%l%u") then
			table.insert(two, label)
			check(variant .. " caught before keeps its old name", AnimalInfo.savedName(colour .. " " .. AnimalInfo.speciesName(species), variant) == label)
		end
	end
end
table.sort(two)
check("colours of two words", #two > 0, table.concat(two, ", "))
check("the caihong", AnimalInfo.label("Caihong_RainbowBlack") == "Rainbow Black Caihong", AnimalInfo.label("Caihong_RainbowBlack"))
check("and stays small", AnimalInfo.label("Arthropleura_BlackAndGold") == "Black and Gold Arthropleura", AnimalInfo.label("Arthropleura_BlackAndGold"))
check("a name the player chose stays", AnimalInfo.savedName("McDuck", "Caihong_RainbowBlack") == "McDuck")
check("so does one like a colour of one word", AnimalInfo.savedName("Bull Cow", "Cow_Bull") == "Bull Cow")
print(if failed == 0 then `all good, {names} names` else `{failed} WRONG`)
if failed > 0 then
	error("animal names")
end
