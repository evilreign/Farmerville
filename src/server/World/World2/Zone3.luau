--!strict
-- The Breakthrough: the wall where the first dinosaurs appear. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

return {
	look = {
		ambient = Color3.fromRGB(172, 148, 126),
		haze = Color3.fromRGB(150, 122, 98),
		density = 0.24,
		tint = Color3.fromRGB(255, 244, 226),
	},
	floor = Enum.Material.Asphalt,
	wall = Enum.Material.Rock,
	props = {},
	small = {},
	smallCount = 0,
} :: Types.Scenery
