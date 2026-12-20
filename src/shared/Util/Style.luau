--!strict
-- Farmerville's soft, painterly look (see docs/ART_STYLE.md).
--
-- Style.apply(root) runs over every part in a model (or the whole world) and:
--   * swaps busy, high-contrast textures for calmer ones, so nothing looks
--     noisy or "half low-res" next to something else,
--   * lifts colours slightly towards a warm sky tone, so darks are never harsh.
-- The server applies it to the whole world after building, and Models applies
-- it to every item, barn and crate, so everything shares one finish.

local Style = {}

-- Busy material -> calm material. Anything not listed is kept.
Style.MATERIAL_MAP = {
	[Enum.Material.WoodPlanks] = Enum.Material.Wood,
	[Enum.Material.Cobblestone] = Enum.Material.Limestone,
	[Enum.Material.Pebble] = Enum.Material.Limestone,
	[Enum.Material.Rock] = Enum.Material.Limestone,
	[Enum.Material.Basalt] = Enum.Material.Limestone,
	[Enum.Material.Granite] = Enum.Material.Limestone,
	[Enum.Material.Slate] = Enum.Material.SmoothPlastic,
	[Enum.Material.Brick] = Enum.Material.Sandstone,
	[Enum.Material.CorrodedMetal] = Enum.Material.Metal,
	[Enum.Material.DiamondPlate] = Enum.Material.Metal,
	[Enum.Material.Grass] = Enum.Material.SmoothPlastic, -- part foliage: smooth painted look
	[Enum.Material.LeafyGrass] = Enum.Material.SmoothPlastic,
	[Enum.Material.Ground] = Enum.Material.Sand,
	[Enum.Material.Mud] = Enum.Material.Sand,
	[Enum.Material.Asphalt] = Enum.Material.Concrete,
	[Enum.Material.Pavement] = Enum.Material.Concrete,
	[Enum.Material.Cardboard] = Enum.Material.Fabric,
	[Enum.Material.CeramicTiles] = Enum.Material.Plastic,
	[Enum.Material.ClayRoofTiles] = Enum.Material.SmoothPlastic,
	[Enum.Material.RoofShingles] = Enum.Material.SmoothPlastic,
	[Enum.Material.Salt] = Enum.Material.Sand,
	[Enum.Material.Snow] = Enum.Material.Sand,
	[Enum.Material.Carpet] = Enum.Material.Fabric,
	[Enum.Material.Leather] = Enum.Material.Fabric,
	[Enum.Material.Rubber] = Enum.Material.SmoothPlastic,
}

local LIFT_TOWARD = Color3.fromRGB(255, 248, 236)
local LIFT = 0.1 -- how far every colour moves towards the warm sky tone
local MIN_VALUE = 0.16 -- no colour darker than this (HSV value)

function Style.color(c: Color3): Color3
	local lifted = c:Lerp(LIFT_TOWARD, LIFT)
	local h, s, v = lifted:ToHSV()
	if v < MIN_VALUE then
		v = MIN_VALUE
	end
	return Color3.fromHSV(h, s, v)
end

local function styled(part: BasePart): boolean
	return part:GetAttribute("FV_Styled") == true
end

function Style.part(part: BasePart)
	if styled(part) or part.Transparency >= 1 then
		return
	end
	local mat = part.Material
	if mat ~= Enum.Material.Neon and mat ~= Enum.Material.ForceField and mat ~= Enum.Material.Glass then
		local mapped = Style.MATERIAL_MAP[mat]
		if mapped then
			part.Material = mapped
		end
		part.Color = Style.color(part.Color)
	end
	part:SetAttribute("FV_Styled", true)
end

-- Applies the style to every BasePart under root (and root itself).
-- yieldEvery: yield with task.wait() every N parts (for big world passes).
function Style.apply(root: Instance, yieldEvery: number?)
	if root:IsA("BasePart") then
		Style.part(root)
	end
	local n = 0
	for _, d in root:GetDescendants() do
		if d:IsA("BasePart") then
			Style.part(d)
			n += 1
			if yieldEvery and n % yieldEvery == 0 then
				task.wait()
			end
		end
	end
end

return Style
