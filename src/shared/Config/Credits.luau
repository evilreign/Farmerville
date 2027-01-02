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
	{ use = "Donkey", title = "Donkey, Braying", author = "designerschoice", source = "Freesound sound 803724", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Goat", title = "Goat making meeeh sound", author = "ShivamJoker", source = "Freesound sound 875971", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Pig", title = "Wild Boar / Grunting / Squealing", author = "TheVeoMammoth11", source = "Freesound sound 492654", license = "CC BY 3.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Donkey", title = "Donkey braying call field recording", author = "Garuda1982", source = "Freesound sound 539505", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Donkey", title = "Braying donkey, âne brayant", author = "beskhu", source = "Freesound sound 186704", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Donkey eating", title = "Donkey, Munching", author = "designerschoice", source = "Freesound sound 807771", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Chicken", title = "20110503_clucking.05.wav", author = "dobroide", source = "Freesound sound 120587", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Horse", author = "dobroide", source = "Freesound sound 116267", license = "CC BY 4.0", changes = "Cut short, noise removed." },
	{ use = "Tree frog", title = "2014-tree-frogs4", author = "alienistcog", source = "Freesound sound 241978", license = "CC BY 3.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Tree frog", title = "European tree frog", author = "reinsamba", source = "Freesound sound 15691", license = "CC BY 4.0", changes = "Cut short, noise removed." },
	{ use = "Koala", title = "Bellowing male koala (Andy), Movie S1", author = "Benjamin D. Charlton and others", source = "PLoS ONE 2011, article 0020329", license = "CC BY 4.0", changes = "Cut short, noise removed." },
	{ use = "Koala", title = "Grunting koala", author = "Cobi Calyx", source = "iNaturalist observation 252689328", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Koala", author = "Scott Warner", source = "iNaturalist observation 196230531", license = "CC BY 4.0", changes = "Cut short, noise removed, tone and pitch adjusted." },
	{ use = "Baboon", title = "Baboon", author = "Mings", source = "Freesound sound 160380", license = "CC BY 4.0", changes = "Cut short, noise removed." },
	{ use = "Hippo", title = "Hippopotamus, hippos making sounds nearby in the river", author = "YleArkisto", source = "Freesound sound 253082", license = "CC BY 4.0", changes = "Cut short." },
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
