-- What is new in each published version, for the "What's new" menu (client UI/ChangelogMenu.luau).
--
-- TO ADD AN UPDATE: put a new entry at the top of LIST, before the version is saved in Studio.
--   version  its number in Roblox. A higher number than a player has seen makes the menu pop up
--            for them once. No new entry: no pop-up, for a version with only small fixes.
--   date     the day it is published
--   title    the biggest change, in a few words
--   lines    two to ten changes, the biggest on top, one short
--            sentence each, in words for players. Only what they can see: nothing for admins, and
--            nothing from a world that is still closed.
-- A version that was never published has no entry: what was in it goes with the next one.
-- Players see the newest SHOWN; older entries can be taken out.
-- Check: lune run tests/changelog/check.luau
export type Update = { version: number, date: string, title: string, lines: { string } }

local Changelog = {}

Changelog.SHOWN = 10

Changelog.LIST = {
	{
		version = 141,
		date = "Jan 2",
		title = "Western chases and longer days",
		lines = {
			"Chases have western music, and a catch has its own jingle.",
			"Days last 30 minutes, and items come 2x as fast for the first 3 of them.",
			"Dragon path scales rise in a wave from where you step.",
			"Cobblestone paths have new round stones, also the ones already on farms.",
			"Sit down on the benches around the market and the village.",
			"See when a friend goes to another world.",
			"The giant scorpion blinks with all its eyes.",
			"A new arrow sign shows the way to the bucking bulls.",
			"Crates sink into the ground after you open them.",
			"Troughs can't overlap, and Hank's truck no longer parks in the leaderboard.",
		},
	},
	{
		version = 139,
		date = "Jan 1",
		title = "Louder, livelier animals",
		lines = {
			"New sounds for the tiger, lion, elephant, koala, vulture, baboon and more.",
			"Nine animals have mouths that open, from the duck to the gorilla.",
			"The Komodo dragon has a long forked tongue, and the giant millipede bigger pincers.",
			"Animals are louder and call more often, and the music is quieter.",
			"Footsteps match the feet of running animals.",
			"Dragon scale paths light up in one smooth wave.",
			"New springs and glowing archway lights in Zone 8.",
			"Food troughs remember their feed. Run out, and you pour the next rarity down.",
			"The Animal Index shows which finds are new.",
			"Cleaner portals and less flickering in World 1.",
		},
	},
	{
		version = 122,
		date = "Dec 30",
		title = "World 2 goes a lot faster",
		lines = {
			"Levels past 300 need less XP. World 2 training has new prices.",
			"Crates glow with golden light when you open them.",
			"The bigger the animal you ride, the higher it jumps.",
			"Nights are much lighter, and the sun glides on phones.",
			"The menu buttons are at the top of the screen now. Controllers: press D-pad right.",
			"Search your items in build mode.",
			"Hard catches are harder, but Nearly impossible ones can be won!",
			"No more tiny orders: cheap ones ask for more and pay more.",
			"Advertise two kinds of one item, such as Big and Diamond.",
			"Switching lanes on the chicken run is smoother.",
		},
	},
	{
		version = 120,
		date = "Dec 30",
		title = "Smoother and faster",
		lines = {
			"The game runs smoother on phones.",
			"Shorter loading between worlds.",
			"Sheep, goats, pigs, llamas and donkeys have their own sounds.",
			"Phones: shadows come back when you turn them on again in Settings.",
		},
	},
	{
		version = 117,
		date = "Dec 30",
		title = "Saddle up!",
		lines = {
			"Ride with a saddle and leather reins, shaped to each animal.",
			"The Stegosaurus and Spinosaurus carry you in a seat on stilts!",
			"Bigger animals fit more passengers. Very small ones can't be ridden.",
			"Frogs, ducks, chickens, rabbits and turkeys have their own sounds.",
			"Wild animals keep off the trails, and yours cross your paths less.",
			"Get closer to a wild animal to start a chase.",
			"Every world has its own servers now, so there is less to load.",
		},
	},
	{
		version = 115,
		date = "Dec 29",
		title = "Day and night",
		lines = {
			"The sun sets after 10 minutes, and the moon is out for 5.",
			"Early bird! Items come 2x as fast in the first minute of the day.",
			"A grand new fountain stands in the middle of the market.",
			"New settings: volume, less motion, shadows and lower graphics.",
			"Visit World 1 again through the mine at the start of World 2.",
			"Animals a little above your level are easier to catch.",
			"Bull rides move less, and you can see other riders' hot streaks.",
			"See how full your bucket is, and how soon an animal is ready.",
			"Take an advertised item out again at Hank's order board.",
			"Dragon paths light up together, and loading screens are sharper.",
		},
	},
	{
		version = 114,
		date = "Dec 29",
		title = "More boosts and easier paths",
		lines = {
			"Chicken races have twice as many boosts to grab.",
			"Move all works for paths: move and turn a whole path at once.",
			"Animals walk right up to the trough to eat and drink.",
			"Golden Maples glow with a soft gold light.",
			"Gates wait to open until you're closer.",
		},
	},
	{
		version = 113,
		date = "Dec 29",
		title = "Pteranodons and faster running",
		lines = {
			"Pteranodons join Bone Canyon, and Griffins have bigger wings.",
			"The higher your Speed level, the faster you run everywhere.",
			"Reach World 2 to advertise two items. One order can want both!",
			"Animals tab: see rarity and odds, and release any you don't need.",
			"Animals far above your level are much harder to catch now!",
			"Gates open when you walk up, and animals keep off your paths.",
			"New feed for Exotic, Ancient and Divine animals. Those you own switch when picked up.",
			"Curve your paths tile by tile: pick a tile and press Curved.",
			"Bull rides count hits in a row and show your arrows to others.",
			"Sort your goods by price, rarity, name or newest.",
		},
	},
	{
		version = 111,
		date = "Dec 29",
		title = "World 2 is open!",
		lines = {
			"Dig out the old mine at the end of World 1 to find World 2.",
			"Glowcap Grove, Amber Tusk and Eternal Sun fences for Exotic, Ancient and Divine animals.",
			"World 1 now fits 7 farms, with clearer views and more scenery.",
			"Curved paths! Press Curved when you build for round corners.",
			"Wave and dance! Press C or the Emotes button.",
			"Watch others race and ride bulls.",
			"Your mount comes along to My Farm and Market, and riders no longer slide around.",
			"Help your neighbors: pour your bucket into their water troughs.",
			"Take out your hammer anywhere to look at your items.",
			"Animals flash green or red while you place them.",
		},
	},
	{
		version = 108,
		date = "Dec 28",
		title = "Room for gigantic animals",
		lines = {
			"Gigantic animals can now go in any pen with enough space for them.",
			"Catch runaway animals within 10 minutes, or they're gone for good!",
			"Building fences on a phone is more accurate.",
			"The lasso chase fills the whole screen on phones.",
		},
	},
	{
		version = 106,
		date = "Dec 28",
		title = "The Chicken Run arena",
		lines = {
			"The chicken run has its own western arena, and an arrow sign shows the way there.",
			"Diamond animals and items have a sparkling new look.",
			"The tutorial now teaches selling and upgrades too.",
			"This board! The News button opens it any time.",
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
