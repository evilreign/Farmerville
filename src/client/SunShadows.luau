--!strict
-- The only one that turns the sun's shadows on and off. They are off in the cave (World2Light),
-- and everywhere for a player who switched them off in the settings menu.
--   SunShadows.want(on)    the player's setting
--   SunShadows.cave(on)    is the cave's light on?
local Lighting = game:GetService("Lighting")

local SunShadows = {}

local wanted, inCave = true, false

local function apply()
	Lighting.GlobalShadows = wanted and not inCave
end

function SunShadows.want(on: boolean)
	wanted = on
	apply()
end

function SunShadows.cave(on: boolean)
	inCave = on
	apply()
end

return SunShadows
