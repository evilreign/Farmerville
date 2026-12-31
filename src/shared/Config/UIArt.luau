-- Pictures for menus and the HUD, made in Blender (assets/blender/ui_kit.py, assets/UI).
-- `id` is the number of the uploaded image. While it is "", client UI/Art.luau draws the
-- look the game had before the picture.
-- `slice` is for pictures that stretch: the edges, in pixels of the picture, that keep their shape.
export type Picture = { id: string, size: Vector2, slice: Rect? }

local ICON = Vector2.new(256, 256)

local UIArt = {
	Kit = {
		Planks = { id = "83374537505733", size = Vector2.new(1024, 512) }, -- stretches sideways, repeats downward
		Frame = { id = "84558379207518", size = Vector2.new(512, 512), slice = Rect.new(124, 124, 388, 388) }, -- open in the middle
		Sign = { id = "101453556592322", size = Vector2.new(768, 160), slice = Rect.new(96, 60, 672, 100) },
		Paper = { id = "117361283306225", size = Vector2.new(512, 512), slice = Rect.new(52, 52, 460, 460) },
		ButtonGold = { id = "84682503517808", size = Vector2.new(512, 160), slice = Rect.new(60, 60, 452, 100) },
		ButtonWood = { id = "84182277035205", size = Vector2.new(512, 160), slice = Rect.new(60, 60, 452, 100) },
		ButtonRed = { id = "92685629555194", size = Vector2.new(512, 160), slice = Rect.new(60, 60, 452, 100) }, -- the chase's LEAVE button
		Ribbon = { id = "97908904140027", size = Vector2.new(512, 112), slice = Rect.new(60, 40, 452, 72) }, -- "NEW" in the changelog
	} :: { [string]: Picture },
	Icons = {
		Rebirth = { id = "117132766321747", size = Vector2.new(512, 512) },
		Shop = { id = "82741795083891", size = Vector2.new(512, 512) },
		Trade = { id = "107795648508604", size = Vector2.new(512, 512) },
		News = { id = "93813354347561", size = Vector2.new(512, 512) }, -- the changelog
		Settings = { id = "131928430903204", size = Vector2.new(512, 512) },
		Bolt = { id = "75749159393677", size = ICON },
		Coins = { id = "122069576212246", size = ICON },
		Trophy = { id = "111856872047795", size = ICON },
		Boot = { id = "127189552274320", size = ICON },
		Farm = { id = "80527241255305", size = ICON },
		RebirthFarm = { id = "124892489399924", size = Vector2.new(944, 944) }, -- the "Time to rebirth!" screen's picture
		EarlyBird = { id = "115832835204116", size = Vector2.new(512, 512) }, -- the morning bonus
		Star = { id = "132417963972917", size = ICON }, -- the result card of the training minigames
		StarEmpty = { id = "72453081027198", size = ICON },
		Dumbbell = { id = "99583695440621", size = ICON },
		-- build mode
		Hammer = { id = "128909505047698", size = ICON },
		Move = { id = "103699430267594", size = ICON },
		Turn = { id = "97269766546449", size = ICON },
		Store = { id = "87666185231696", size = ICON },
		Magnet = { id = "109471904374065", size = ICON },
		Check = { id = "78038335981548", size = ICON },
		Cross = { id = "101401309061184", size = ICON },
		Fence = { id = "136284155644857", size = ICON },
		Gate = { id = "136464490880455", size = ICON },
		Trough = { id = "91003782124611", size = ICON },
		Garden = { id = "128099848154784", size = ICON },
		Decor = { id = "79348180088180", size = ICON },
		Path = { id = "116076332681316", size = ICON },
	} :: { [string]: Picture },
	-- The emotes (assets/blender/emotes.py, assets/UI/Emotes): the HUD's button, and a card for each
	Emotes = {
		Emotes = { id = "75515639159656", size = Vector2.new(512, 512) },
		Wave = { id = "91619047240879", size = Vector2.new(512, 512) },
		SideStep = { id = "128085521893514", size = Vector2.new(512, 512) },
		Chicken = { id = "79451671433420", size = Vector2.new(512, 512) },
		Hoedown = { id = "73941710879715", size = Vector2.new(512, 512) },
		Disco = { id = "117697498114378", size = Vector2.new(512, 512) },
	} :: { [string]: Picture },
	-- The words in the clouds (assets/blender/welcome_clouds.py, assets/UI/Sky; client WelcomeClouds.luau).
	-- They stay out of the sky until all three have an id.
	Sky = {
		Welcome = { id = "88550912416678", size = Vector2.new(1024, 205) },
		Farme = { id = "120001013879511", size = Vector2.new(1024, 407) },
		Rville = { id = "87326661339496", size = Vector2.new(1024, 372) },
		-- In the sky itself (client DayNight.luau); Roblox's own sun and moon until they have an id
		Sun = { id = "127488734899498", size = Vector2.new(512, 512) },
		Moon = { id = "93323052517447", size = Vector2.new(512, 512) },
	} :: { [string]: Picture },
	-- The market fountain's falling water (client Fountain.luau): Roblox's own, from their lesson on waterfalls
	-- (create.roblox.com/docs/tutorials/use-case-tutorials/vfx/create-waterfalls). With "" only drops fall.
	Water = {
		Stream = { id = "16808804567", size = ICON },
	} :: { [string]: Picture },
	-- The bull ride (assets/UI/Ride): the discs the bull flings and the rope loops they fall into
	Ride = {
		DiscLeft = { id = "111828186692888", size = ICON },
		DiscDown = { id = "129510210502945", size = ICON },
		DiscUp = { id = "120822425140308", size = ICON },
		DiscRight = { id = "75359704236742", size = ICON },
		LoopLeft = { id = "92442434624769", size = ICON },
		LoopDown = { id = "95270945534237", size = ICON },
		LoopUp = { id = "113562782284313", size = ICON },
		LoopRight = { id = "114574503088038", size = ICON },
		Flame = { id = "115703136636659", size = ICON }, -- beside the count of a hot streak
	} :: { [string]: Picture },
	-- What is coming on the chicken run (client Training/RaceDanger.luau, assets/UI/Danger)
	Danger = {
		Bull = { id = "", size = ICON },
		Tornado = { id = "", size = ICON },
		Boards = { id = "", size = ICON },
		Arrow = { id = "", size = ICON }, -- points down; the game turns it
	} :: { [string]: Picture },
	-- The world portal's menu (assets/blender/portal_menu.py, assets/UI/Portal)
	Portal = {
		World_0 = { id = "110457260684150", size = Vector2.new(512, 512) }, -- World_<id>: the look through the portal
		World_1 = { id = "131176966063220", size = Vector2.new(512, 512) },
		World_2 = { id = "101932418022986", size = Vector2.new(512, 512) },
		World_3 = { id = "124592157628843", size = Vector2.new(512, 512) },
		Arch = { id = "106288758131408", size = Vector2.new(640, 640) },
		ArchOff = { id = "102015414241995", size = Vector2.new(640, 640) }, -- for a closed world
		Swirl = { id = "93098633369028", size = Vector2.new(512, 512) },
		SwirlRim = { id = "132251187118660", size = Vector2.new(512, 512) },
		Lock = { id = "138832543950467", size = Vector2.new(512, 512) },
		Ticket = { id = "77603646898319", size = ICON },
		PortalIcon = { id = "94029321917121", size = ICON },
	} :: { [string]: Picture },
	-- The loading screens (assets/blender/loading_farm.py, portal_menu.py --loading, assets/UI/Loading).
	-- Roblox makes a picture over 1024 smaller, so the sharp ones are in pieces, row by row from
	-- the top left. A set shows once each piece has an id, over the plain picture.
	Loading = {
		Farm = { id = "75431460773986", size = Vector2.new(1024, 576) },
		Farm_1 = { id = "75752117882750", size = Vector2.new(1024, 576) }, -- 2 x 2, for screens up to 1400 wide
		Farm_2 = { id = "84966424036985", size = Vector2.new(1024, 576) },
		Farm_3 = { id = "135046149640904", size = Vector2.new(1024, 576) },
		Farm_4 = { id = "80523108351804", size = Vector2.new(1024, 576) },
		Farm4K_1 = { id = "134039963685816", size = Vector2.new(960, 720) }, -- 4 x 3, for larger ones: also sharper on a 1080p screen
		Farm4K_2 = { id = "81876874073977", size = Vector2.new(960, 720) },
		Farm4K_3 = { id = "125030750201603", size = Vector2.new(960, 720) },
		Farm4K_4 = { id = "136902623020563", size = Vector2.new(960, 720) },
		Farm4K_5 = { id = "119236002207694", size = Vector2.new(960, 720) },
		Farm4K_6 = { id = "139033051985977", size = Vector2.new(960, 720) },
		Farm4K_7 = { id = "84438281926735", size = Vector2.new(960, 720) },
		Farm4K_8 = { id = "97820030655654", size = Vector2.new(960, 720) },
		Farm4K_9 = { id = "93018976509200", size = Vector2.new(960, 720) },
		Farm4K_10 = { id = "122746359690836", size = Vector2.new(960, 720) },
		Farm4K_11 = { id = "119336134009569", size = Vector2.new(960, 720) },
		Farm4K_12 = { id = "75664852549654", size = Vector2.new(960, 720) },
		Blades = { id = "129171759659396", size = Vector2.new(1024, 1024) }, -- of the windmill in it
		Chicken = { id = "76930793220802", size = Vector2.new(1024, 512) }, -- walking, 4 x 2 pictures
		Sign_1 = { id = "74821145326220", size = Vector2.new(768, 320) }, -- left and right half, for large screens
		Sign_2 = { id = "116583298041176", size = Vector2.new(768, 320) },
		Swirl_1 = { id = "131899174429691", size = Vector2.new(1024, 1024) }, -- the portal's: the upper half of 4 x 4
		Swirl_2 = { id = "82038412902598", size = Vector2.new(1024, 1024) },
		Swirl_3 = { id = "125689696714042", size = Vector2.new(1024, 1024) },
		Swirl_4 = { id = "111879396017608", size = Vector2.new(1024, 1024) },
		Swirl_5 = { id = "115102048511475", size = Vector2.new(1024, 1024) },
		Swirl_6 = { id = "99661277379796", size = Vector2.new(1024, 1024) },
		Swirl_7 = { id = "102030937765014", size = Vector2.new(1024, 1024) },
		Swirl_8 = { id = "90834226548351", size = Vector2.new(1024, 1024) },
		Rim = { id = "103297599550883", size = Vector2.new(1024, 1024) }, -- its outer rim
		World_0_1 = { id = "98810673327456", size = Vector2.new(704, 704) }, -- World_<id>_: the look into a world, 2 x 2
		World_0_2 = { id = "132129061944371", size = Vector2.new(704, 704) },
		World_0_3 = { id = "113758134885238", size = Vector2.new(704, 704) },
		World_0_4 = { id = "71512608700279", size = Vector2.new(704, 704) },
		World_1_1 = { id = "104571509033891", size = Vector2.new(704, 704) },
		World_1_2 = { id = "133561407402550", size = Vector2.new(704, 704) },
		World_1_3 = { id = "126104056537567", size = Vector2.new(704, 704) },
		World_1_4 = { id = "109698217540929", size = Vector2.new(704, 704) },
		World_2_1 = { id = "89824625406417", size = Vector2.new(704, 704) },
		World_2_2 = { id = "73136723002173", size = Vector2.new(704, 704) },
		World_2_3 = { id = "81810679351459", size = Vector2.new(704, 704) },
		World_2_4 = { id = "103273346184818", size = Vector2.new(704, 704) },
	} :: { [string]: Picture },
}

return UIArt
