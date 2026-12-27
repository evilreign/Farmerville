--!strict
-- Frozen Vault: ice and frozen things. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

return {
	look = {
		ambient = Color3.fromRGB(120, 146, 178),
		haze = Color3.fromRGB(92, 126, 160),
		density = 0.28,
		tint = Color3.fromRGB(236, 246, 255),
	},
	floor = Enum.Material.Ice,
	wall = Enum.Material.Glacier,
	props = {},
	small = {},
	smallCount = 0,
} :: Types.Scenery
