-- Pictures for menus and the HUD, made in Blender (assets/blender/ui_kit.py, assets/UI).
-- `id` is the number of the uploaded image. While it is "", client UI/Art.luau draws the
-- look the game had before the picture.
-- `slice` is for pictures that stretch: the edges, in pixels of the picture, that keep their shape.
export type Picture = { id: string, size: Vector2, slice: Rect? }

local ICON = Vector2.new(256, 256)

local UIArt = {
	Kit = {
		Planks = { id = "", size = Vector2.new(1024, 512) }, -- stretches sideways, repeats downward
		Frame = { id = "", size = Vector2.new(512, 512), slice = Rect.new(124, 124, 388, 388) }, -- open in the middle
		Sign = { id = "", size = Vector2.new(768, 160), slice = Rect.new(96, 60, 672, 100) },
		Paper = { id = "", size = Vector2.new(512, 512), slice = Rect.new(52, 52, 460, 460) },
		ButtonGold = { id = "", size = Vector2.new(512, 160), slice = Rect.new(60, 60, 452, 100) },
		ButtonWood = { id = "", size = Vector2.new(512, 160), slice = Rect.new(60, 60, 452, 100) },
		ButtonRed = { id = "", size = Vector2.new(512, 160), slice = Rect.new(60, 60, 452, 100) }, -- the chase's LEAVE button
	} :: { [string]: Picture },
	Icons = {
		Rebirth = { id = "", size = ICON },
		Bolt = { id = "", size = ICON },
		Coins = { id = "", size = ICON },
		Trophy = { id = "", size = ICON },
		Boot = { id = "", size = ICON },
		Dumbbell = { id = "", size = ICON },
	} :: { [string]: Picture },
	-- The world portal's menu (assets/blender/portal_menu.py, assets/UI/Portal)
	Portal = {
		World_0 = { id = "", size = Vector2.new(512, 512) }, -- World_<id>: the look through the portal
		World_1 = { id = "", size = Vector2.new(512, 512) },
		World_2 = { id = "", size = Vector2.new(512, 512) },
		World_3 = { id = "", size = Vector2.new(512, 512) },
		Arch = { id = "", size = Vector2.new(640, 640) },
		ArchOff = { id = "", size = Vector2.new(640, 640) }, -- for a closed world
		Swirl = { id = "", size = Vector2.new(512, 512) },
		SwirlRim = { id = "", size = Vector2.new(512, 512) },
		Lock = { id = "", size = Vector2.new(512, 512) },
		Ticket = { id = "", size = ICON },
		PortalIcon = { id = "", size = ICON },
	} :: { [string]: Picture },
}

return UIArt
