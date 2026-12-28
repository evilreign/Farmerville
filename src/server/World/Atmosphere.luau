-- Runtime look settings for the meadow (round 3): terrain material colours
-- and clouds. There is no water on the map. Lighting, post effects and the terrain grass blades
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
	-- Paths
	[M.Ground] = Color3.fromRGB(218, 194, 150), -- warm sandy dirt paths (palette: sandy path)
	[M.Mud] = Color3.fromRGB(138, 124, 98),
	-- Soft defaults for materials other builders may paint (market paving, plazas).
	[M.Cobblestone] = Color3.fromRGB(206, 196, 180), -- market lane: warm pale stone
	-- Market plaza: soft warm terracotta-sand brick (the old red was harsh).
	[M.Brick] = Color3.fromRGB(214, 168, 136),
	[M.WoodPlanks] = Color3.fromRGB(176, 128, 86), -- warm timber
	-- World 1's savannah, from where the jungle ends to the red ridge (World1.luau, DRY).
	-- These materials are used nowhere else, and none of them grows blades of grass.
	[M.Snow] = Color3.fromRGB(158, 194, 76), -- fresh olive
	[M.Salt] = Color3.fromRGB(190, 192, 82), -- olive gold
	[M.Sand] = Color3.fromRGB(216, 182, 86), -- golden grass
	[M.Concrete] = Color3.fromRGB(216, 158, 88), -- rust gold
	[M.Sandstone] = Color3.fromRGB(206, 126, 82), -- red earth
	-- World 2, the cave (World/World2). Used nowhere else either.
	[M.Rock] = Color3.fromRGB(128, 106, 94), -- the mine's walls and ceiling
	[M.Asphalt] = Color3.fromRGB(158, 128, 100), -- its floor of packed earth
	[M.Slate] = Color3.fromRGB(88, 96, 138), -- Crystal Deep's walls
	[M.Limestone] = Color3.fromRGB(92, 134, 134), -- and floor
	[M.Glacier] = Color3.fromRGB(158, 196, 224), -- the Frozen Vault's walls
	[M.Ice] = Color3.fromRGB(208, 230, 242), -- and floor
	[M.Basalt] = Color3.fromRGB(88, 72, 76), -- The Core's walls
	[M.Pavement] = Color3.fromRGB(176, 146, 116), -- and floor
}

function Atmosphere.build(_parent: Instance?)
	local terrain = (workspace:FindFirstChildOfClass("Terrain") or (workspace :: any).Terrain) :: Terrain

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
