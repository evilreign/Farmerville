-- Strength by zone (src/shared/Animals.luau), read as text because the module needs Roblox.
--   lune run tests/zone_strength/check.luau
-- Zones 10 to 18 are World 2's. One without animals yet is skipped.
-- 1. Every animal in Animals.ZONES has its strength.
-- 2. The weakest animal of a zone is stronger than the strongest one of the zone before.
local fs = require("@lune/fs")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local source = string.gsub(fs.readFile("src/shared/Animals.luau"), "\r", "")

local strengths: { [string]: number } = {}
local species: string? = nil
for line in string.gmatch(source, "[^\n]+") do
	species = string.match(line, "^\t(%w+) = {$") or species
	local strength = string.match(line, "^\t\tstats = {.-strength = ([%d%.]+)")
	if strength and species then
		strengths[species] = tonumber(strength) :: number
	end
end

local list = string.match(source, "\nAnimals%.ZONES = {\n(.-)\n}") or ""
local zone = 0
local before: { name: string, strength: number }? = nil
for line in string.gmatch(list, "[^\n]+") do
	local names = {}
	for name in string.gmatch(string.gsub(line, "%-%-.*", ""), '"(%w+)"') do
		table.insert(names, name)
	end
	if #names > 0 then
		zone += 1
		local weakest, strongest = nil :: any, nil :: any
		local missing = {}
		for _, name in names do
			local strength = strengths[name]
			if not strength then
				table.insert(missing, name)
				continue
			end
			if not weakest or strength < weakest.strength then
				weakest = { name = name, strength = strength }
			end
			if not strongest or strength > strongest.strength then
				strongest = { name = name, strength = strength }
			end
		end
		check("zone " .. zone .. ": every animal has its strength", #missing == 0, if #missing > 0 then table.concat(missing, ", ") else nil)
		if before and weakest then
			check(
				string.format("zone %d is stronger than zone %d", zone, zone - 1),
				weakest.strength > before.strength,
				string.format("%s %g, %s %g", weakest.name, weakest.strength, before.name, before.strength)
			)
		end
		before = strongest or before
	end
end
check("the zones were found", zone >= 12, zone)

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
