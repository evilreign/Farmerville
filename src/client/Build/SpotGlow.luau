-- The soft flash round an animal you are about to put down: green where it can stand, red where
-- it can't, gold where it could run away. Its outline and a glow on the ground go up and down together.
--   local glow = SpotGlow.new(highlight, size)   highlight, size: the see-through animal's
--   glow.step(cf, color, clock)                  every frame; a new color starts at its brightest
--   glow.destroy()
local Placement = require(script.Parent.Placement)

local SpotGlow = {}

local BEAT = 1.1 -- seconds from one flash to the next
local OUTLINE = { 0, 0.55 } -- how see-through each part is at its brightest and at its faintest
local FILL = { 0.5, 0.85 }
-- The glow is two flat discs, so that it fades out towards its edge.
local DISCS = {
	{ wide = 1.2, lift = 0.14, look = { 0.5, 0.88 } },
	{ wide = 1.5, lift = 0.1, look = { 0.72, 0.95 } },
}

local function between(look: { number }, faint: number): number
	return look[1] + (look[2] - look[1]) * faint
end

function SpotGlow.new(highlight: Highlight, size: Vector3)
	local across = math.max(size.X, size.Z) + 0.5
	local discs: { Part } = {}
	for i, disc in DISCS do
		local part = Instance.new("Part")
		part.Name = "SpotGlow"
		part.Shape = Enum.PartType.Cylinder
		part.Size = Vector3.new(0.05, across * disc.wide, across * disc.wide)
		part.Material = Enum.Material.Neon
		part.Anchored = true
		part.CanCollide = false
		part.CanQuery = false
		part.CanTouch = false
		part.CastShadow = false
		part.Transparency = 1
		part.Parent = Placement.clientFolder()
		discs[i] = part
	end

	local shown: Color3? = nil
	local since = 0
	local glow = {}

	function glow.step(cf: CFrame, color: Color3, clock: number)
		if color ~= shown then
			shown, since = color, clock
		end
		local faint = 0.5 - 0.5 * math.cos((clock - since) / BEAT * 2 * math.pi)
		highlight.FillColor = color
		highlight.OutlineColor = color
		highlight.FillTransparency = between(FILL, faint)
		highlight.OutlineTransparency = between(OUTLINE, faint)
		for i, disc in DISCS do
			-- A cylinder lies on its side, so it is tipped over to be flat.
			discs[i].CFrame = cf * CFrame.new(0, disc.lift, 0) * CFrame.Angles(0, 0, math.pi / 2)
			discs[i].Color = color
			discs[i].Transparency = between(disc.look, faint)
		end
	end

	function glow.destroy()
		for _, part in discs do
			part:Destroy()
		end
	end

	return glow
end

return SpotGlow
