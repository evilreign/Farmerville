--!strict
-- Golden City of Agartha: the golden city at the end. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

return {
	look = {
		ambient = Color3.fromRGB(176, 134, 118),
		haze = Color3.fromRGB(160, 100, 78),
		density = 0.28,
		tint = Color3.fromRGB(255, 238, 222),
	},
	floor = Enum.Material.Pavement,
	wall = Enum.Material.Basalt,
	props = {},
	small = {},
	smallCount = 0,
} :: Types.Scenery
