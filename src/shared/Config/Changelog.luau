-- What is new in each published version, for the "What's new" menu (client UI/ChangelogMenu.luau).
--
-- TO ADD AN UPDATE: put a new entry at the top of LIST, before the version is saved in Studio.
--   version  its number in Roblox. A higher number than a player has seen makes the menu pop up
--            for them once. No new entry: no pop-up, for a version with only small fixes.
--   date     the day it is published
--   title    the biggest change, in a few words
--   lines    two to four big changes, one short sentence each, in words for players. Only what
--            they can see: nothing for admins, and nothing from a world that is still closed.
-- A version that was never published has no entry: what was in it goes with the next one.
-- Players see the newest SHOWN; older entries can be taken out.
-- Check: lune run tests/changelog/check.luau
export type Update = { version: number, date: string, title: string, lines: { string } }

local Changelog = {}

Changelog.SHOWN = 10

Changelog.LIST = {
	{
		version = 106,
		date = "Dec 29",
		title = "What's new in Farmerville",
		lines = {
			"This board! The News button by your coins opens it any time.",
			"The tutorial now teaches selling and upgrades too.",
			"Bulls now pay about as much XP as the chicken run, if you keep a hot streak.",
			"Gates are easier to open when animals or troughs are close by.",
		},
	},
	{
		version = 105,
		date = "Dec 28",
		title = "The Chicken Run arena",
		lines = {
			"The chicken run has its own western arena with a big gate.",
			"A new arrow sign in the village shows you the way there.",
		},
	},
	{
		version = 104,
		date = "Dec 28",
		title = "Bull riding hot streaks",
		lines = {
			"Hits in a row make the bull faster and pay up to 50% more XP.",
			"Three hits in a row and your bull catches fire!",
			"A big warning shows when a maxed stat earns no XP.",
		},
	},
	{
		version = 103,
		date = "Dec 28",
		title = "36 new training upgrades",
		lines = {
			"18 new bulls to ride and 18 new chickens to race, each with its own look.",
			"Open up to 6 crates at once.",
			"Zones 2 to 5 of World 1 are quicker to get through.",
			"Sell animals you don't need to Hank at the Trading Post.",
		},
	},
	{
		version = 101,
		date = "Dec 27",
		title = "Easier fences and troughs",
		lines = {
			"Store all: put a whole row of joined fences away with one button.",
			"A trough your animals can't use now tells you what is wrong.",
			"An old mine has turned up at the far end of World 1. It's buried tight, for now.",
		},
	},
	{
		version = 99,
		date = "Dec 27",
		title = "Tougher wild animals",
		lines = {
			"Animals with more Speed or Strength than you are much harder to catch.",
			"Train up first, or bring your very best lasso skills!",
		},
	},
	{
		version = 97,
		date = "Dec 27",
		title = "Player cards",
		lines = {
			"Click another player to see their Speed and Strength, and to ask for a trade.",
			"Paths join up without lines between the tiles.",
			"An animal you ride can't get lost any more.",
		},
	},
	{
		version = 94,
		date = "Dec 27",
		title = "Build on phone and controller",
		lines = {
			"Walk, look around and turn items while you build, on a phone or with a controller.",
			"Five new buckets, all bigger than the golden one.",
			"Drag anything from your inventory to the number bar.",
			"Hold R to turn an item smoothly.",
		},
	},
	{
		version = 90,
		date = "Dec 27",
		title = "Open your own crates",
		lines = {
			"Carry a crate, open it yourself and watch the wheel pick your prize.",
			"Add coins to a trade.",
			"Stronger training upgrades, and new music.",
			"When your barn grows, everything around it moves along.",
		},
	},
	{
		version = 89,
		date = "Dec 27",
		title = "Ride together",
		lines = {
			"Friends can hop on behind you. Bigger animals carry more riders.",
			"Five new lassos and boots, from Frost to Cosmic.",
			"Riders can open gates without getting off.",
		},
	},
	{
		version = 88,
		date = "Dec 27",
		title = "Ride your animals",
		lines = {
			"Get on any of your animals and ride it around Farmerville.",
			"Trade animals and items with other players.",
			"A truck comes to pick up the orders you fill.",
			"See the exact odds of every wild animal you face.",
		},
	},
} :: { Update }

Changelog.LATEST = Changelog.LIST[1].version

return Changelog
