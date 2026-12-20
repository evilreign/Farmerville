-- Runtime look settings for the meadow: terrain water, terrain material colours
-- and clouds. Lighting and post effects are set by the integrator in
-- default.project.json (Future lighting, Atmosphere, Bloom, SunRays,
-- ColorCorrection, DepthOfField, Sky, golden hour).
--
-- Palette: warm late-afternoon meadow (docs/ART_STYLE.md). Grass is a lush,
-- slightly olive green rather than lime, so it sits well under the golden
-- ColorCorrection tint; earth tones lean warm brown; rocks are warm grey.

local Atmosphere = {}

local M = Enum.Material

Atmosphere.MATERIAL_COLORS = {
	[M.Grass] = Color3.fromRGB(94, 128, 52), -- meadow grass (lush, a touch olive)
	[M.LeafyGrass] = Color3.fromRGB(76, 108, 44), -- hollows, forest floor, undergrowth
	[M.Ground] = Color3.fromRGB(112, 92, 66), -- bare warm earth patches
	[M.Mud] = Color3.fromRGB(84, 68, 52), -- wet banks
	[M.Sand] = Color3.fromRGB(184, 166, 128), -- pond beaches (muted, not yellow)
	[M.Rock] = Color3.fromRGB(122, 116, 106), -- warm fieldstone grey
	[M.Slate] = Color3.fromRGB(94, 98, 100), -- hill tops
}

function Atmosphere.build(_parent: Instance?)
	local terrain = (workspace:FindFirstChildOfClass("Terrain") or workspace.Terrain) :: Terrain

	-- Water: clear, slightly green-teal pond water with a soft reflection.
	terrain.WaterColor = Color3.fromRGB(46, 84, 78)
	terrain.WaterReflectance = 0.55
	terrain.WaterTransparency = 0.42
	terrain.WaterWaveSize = 0.07
	terrain.WaterWaveSpeed = 7

	for material, color in Atmosphere.MATERIAL_COLORS do
		terrain:SetMaterialColor(material, color)
	end

	-- Animated grass blades on Grass terrain (may be Studio-only on some
	-- engine versions; set Decoration = true in default.project.json too).
	pcall(function()
		(terrain :: any).Decoration = true
	end)

	-- Soft fair-weather clouds catching the warm sun.
	local clouds = terrain:FindFirstChildOfClass("Clouds")
	if not clouds then
		clouds = Instance.new("Clouds")
	end
	clouds.Cover = 0.52
	clouds.Density = 0.6
	clouds.Color = Color3.fromRGB(255, 244, 228)
	clouds.Enabled = true
	clouds.Parent = terrain
end

return Atmosphere
