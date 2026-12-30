-- The recordings in the game whose license asks for credit, for the Credits page (client
-- UI/CreditsMenu.luau, opened from the settings menu). While LIST is empty there is no button.
--
-- TO ADD A SOUND: put an entry in LIST in the same change that puts the sound in the game.
--   use      what it is in the game, such as "Koala"
--   title    the recording's own title; leave it out if it has none
--   author   who recorded it, as they write it
--   source   the site and the recording's number there: "iNaturalist observation 252689328",
--            "Freesound sound 177253"
--   license  one of LICENSES
--   changes  what we did to it: "Cut short, with noise removed."
-- NO WEB ADDRESSES: Roblox doesn't allow them in a game. The full link goes in
-- assets/audio/recordings/SOURCES.md, in a row that says "CC BY".
-- CC0 recordings need no entry. Never use a non-commercial (NC) or no-derivatives (ND) one.
-- Check: lune run tests/credits/check.luau
export type Credit = { use: string, title: string?, author: string, source: string, license: string, changes: string }

local Credits = {}

Credits.LICENSES = {
	["CC BY 4.0"] = "Creative Commons Attribution 4.0 (CC BY 4.0)",
	["CC BY 3.0"] = "Creative Commons Attribution 3.0 (CC BY 3.0)",
}

Credits.LIST = {
	{ use = "Koala", title = "Grunting koala", author = "Cobi Calyx", source = "iNaturalist observation 252689328", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Koala", author = "Scott Warner", source = "iNaturalist observation 196230531", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Koala", author = "Ben Fisher", source = "iNaturalist observation 254893210", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Horse", title = "Horse Nicker 2", author = "GoodListener", source = "Freesound sound 322449", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Tree frog", title = "2014-tree-frogs4", author = "alienistcog", source = "Freesound sound 241978", license = "CC BY 3.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Donkey", title = "Donkey, Braying", author = "designerschoice", source = "Freesound sound 803724", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
} :: { Credit }

-- What the page says about one: its heading, and the lines under it.
function Credits.words(credit: Credit): (string, { string })
	local heading = if credit.title then string.format("%s: “%s”", credit.use, credit.title) else credit.use
	return heading, {
		string.format("Recorded by %s (%s)", credit.author, credit.source),
		"License: " .. Credits.LICENSES[credit.license],
		"Changes: " .. credit.changes,
	}
end

return Credits
