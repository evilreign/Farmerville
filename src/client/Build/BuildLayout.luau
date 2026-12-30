--!strict
-- Where build mode's board goes, in the screen's own units (Components.screen).
--   BuildLayout.place(width, height, scale, touch) -> { left, width, bottom, controls }
--
-- On a computer it stands in the middle, above the numbered bar (the hammer's slot).
-- On a touch screen that bar is hidden, and the board goes between the HUD's dock
-- and the jump button; on a narrow one (a phone held upright) it goes above both.
local DockLayout = require(script.Parent.Parent.UI.DockLayout)

local BuildLayout = {}

BuildLayout.HEIGHT = 136 -- of the board
BuildLayout.TABS = 50 -- what stands on top of it takes this much more
local WIDEST = 930
local HOTBAR = 74 -- pixels, HotbarShown.HEIGHT
local EDGE = 12
-- Roblox's jump button: how far in from the right and up from the bottom it reaches, in
-- pixels, on a phone and on a tablet (a screen of more than 500 on its short side).
local JUMP_PHONE, JUMP_TABLET = Vector2.new(95, 90), Vector2.new(170, 210)
local NARROW = 900

export type Layout = {
	left: number,
	width: number,
	bottom: number, -- free space under the board
	controls: number, -- free space under the turn and place buttons on the right
}

function BuildLayout.place(width: number, height: number, scale: number, touch: boolean): Layout
	local left, right, bottom, controls = EDGE, EDGE, HOTBAR / scale, 0
	if touch then
		local jump = (if math.min(width, height) * scale <= 500 then JUMP_PHONE else JUMP_TABLET) / scale
		controls = jump.Y + EDGE
		if width < NARROW then
			bottom = jump.Y + EDGE
			controls = bottom + BuildLayout.HEIGHT + BuildLayout.TABS + EDGE
		else
			left = DockLayout.LEFT + DockLayout.BUTTON * DockLayout.LARGEST + EDGE
			right = jump.X + EDGE
			bottom = EDGE
		end
	end
	local room = width - left - right
	local wide = math.min(room, WIDEST)
	return { left = left + (room - wide) / 2, width = wide, bottom = bottom, controls = controls }
end

return BuildLayout
