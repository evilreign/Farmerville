--!strict
-- The light of the lava in the Dino Footprint Stepping Stones (see init.luau). It comes and goes with
-- the lava: a light in a spot called like a part that heats up.
local function glow(name: string, stone: string, x: number, z: number): { [string]: any }
	return { name = name, on = stone, at = Vector3.new(x, 1.6, z), PointLight = { Color = Color3.fromRGB(255, 130, 50), Range = 9, Brightness = 1 } }
end

return {
	land_dino_stones = {
		glow("LavaL", "StoneRexL", 1.75, -1.98),
		glow("LavaR", "StoneRexR", -1.75, 1.98),
	},
}
