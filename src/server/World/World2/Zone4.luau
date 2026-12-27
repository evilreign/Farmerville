--!strict
-- Glowcap Forest: giant glowing mushrooms. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

return {
	look = {
		ambient = Color3.fromRGB(120, 146, 178),
		haze = Color3.fromRGB(92, 126, 160),
		density = 0.28,
		tint = Color3.fromRGB(236, 246, 255),
	},
	floor = Enum.Material.Limestone,
	wall = Enum.Material.Slate,
	props = {},
	small = {},
	smallCount = 0,
} :: Types.Scenery
