-- Runtime look settings for the meadow (round 3): terrain material colours,
-- creek water and clouds. Lighting, post effects and the terrain grass blades
-- (Decoration, GrassLength) are set in default.project.json.
--
-- Ground cover is mostly LeafyGrass (no blades) with soft patches of Grass (the
-- only material that grows blades). Both get almost the same soft, bright
-- painterly green from the reference image, so a patch of blades blends into
-- the surrounding ground without a colour edge. The blades take their colour
-- from the Grass material colour.

local Atmosphere = {}

local M = Enum.Material

Atmosphere.MATERIAL_COLORS = {
	-- Meadow
	[M.LeafyGrass] = Color3.fromRGB(128, 192, 72), -- the main ground: soft bright painterly green
	[M.Grass] = Color3.fromRGB(126, 190, 70), -- blade patches: matched to LeafyGrass so they blend
	-- Paths and creek
	[M.Ground] = Color3.fromRGB(218, 194, 150), -- warm sandy dirt paths (palette: sandy path)
	[M.Sand] = Color3.fromRGB(212, 198, 160), -- creek shore, a touch paler than the paths
	[M.Mud] = Color3.fromRGB(138, 124, 98), -- soft grey-brown creek bed
	-- Soft defaults for materials other builders may paint (market paving, plazas).
	[M.Pavement] = Color3.fromRGB(206, 198, 182),
	[M.Cobblestone] = Color3.fromRGB(190, 180, 168),
	[M.Limestone] = Color3.fromRGB(224, 214, 190),
	[M.Sandstone] = Color3.fromRGB(214, 176, 132),
	[M.Rock] = Color3.fromRGB(150, 150, 176), -- lilac grey
	[M.Slate] = Color3.fromRGB(140, 142, 166),
	[M.Basalt] = Color3.fromRGB(128, 128, 150),
	[M.Brick] = Color3.fromRGB(196, 120, 96),
	[M.WoodPlanks] = Color3.fromRGB(176, 128, 86), -- warm timber
	[M.Snow] = Color3.fromRGB(244, 246, 250),
}

function Atmosphere.build(_parent: Instance?)
	local terrain = (workspace:FindFirstChildOfClass("Terrain") or (workspace :: any).Terrain) :: Terrain

	-- Creek water: clear, bright and slightly teal, with a soft reflection and
	-- small lively ripples.
	terrain.WaterColor = Color3.fromRGB(92, 170, 196)
	terrain.WaterTransparency = 0.6
	terrain.WaterReflectance = 0.4
	terrain.WaterWaveSize = 0.08
	terrain.WaterWaveSpeed = 10

	for material, color in Atmosphere.MATERIAL_COLORS do
		terrain:SetMaterialColor(material, color)
	end

	-- Soft, fluffy fair-weather clouds.
	local clouds = terrain:FindFirstChildOfClass("Clouds")
	if not clouds then
		clouds = Instance.new("Clouds")
	end
	clouds.Cover = 0.5
	clouds.Density = 0.5
	clouds.Color = Color3.fromRGB(255, 250, 242)
	clouds.Enabled = true
	clouds.Parent = terrain
end

return Atmosphere
