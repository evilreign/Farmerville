-- Client-only build-mode overlay: glowing border of the unlocked land, a
-- subtle 4-stud grid inside it, and a faint outline of the full plot claim.
--   Overlay.show(plotCF, landSize, groundY)   (re-call to resize)
--   Overlay.hide()
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Placement = require(script.Parent.Placement)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local WorldLayout = require(Shared.Config.WorldLayout)

local Overlay = {}

local folder: Folder? = nil
local shownKey = ""

local GRID = 4
-- soft, light colours that read on the bright grass without looking harsh
local MINOR_COLOR = Color3.fromRGB(255, 255, 248)
local MAJOR_COLOR = Color3.fromRGB(238, 252, 224)
local EDGE_COLOR = Color3.fromRGB(176, 236, 150)
local CLAIM_COLOR = Color3.fromRGB(206, 232, 255)

local function linePart(parent: Instance, cf: CFrame, size: Vector3, color: Color3, transparency: number, neon: boolean)
	local p = Instance.new("Part")
	p.Name = "OverlayLine"
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
	p.Color = color
	p.Transparency = transparency
	p.Size = size
	p.CFrame = cf
	p.Parent = parent
	return p
end

function Overlay.hide()
	if folder then
		folder:Destroy()
		folder = nil
	end
	shownKey = ""
end

function Overlay.show(plotCF: CFrame, landSize: number, groundY: number)
	local key = string.format("%s|%d|%.2f", tostring(plotCF.Position), landSize, groundY)
	if key == shownKey and folder and folder.Parent then
		return
	end
	Overlay.hide()
	shownKey = key
	local f = Instance.new("Folder")
	f.Name = "Overlay"
	local half = landSize / 2
	local rot = Placement.plotRotation(plotCF)
	local base = CFrame.new(plotCF.Position.X, groundY, plotCF.Position.Z) * rot

	-- grid lines (plot-local X and Z)
	local count = math.floor(landSize / GRID)
	for i = 1, count - 1 do
		local offset = -half + i * GRID
		local major = (math.floor(offset + 0.5) % 16) == 0
		local thickness = if major then 0.14 else 0.07
		local transparency = if major then 0.55 else 0.78
		local color = if major then MAJOR_COLOR else MINOR_COLOR
		linePart(f, base * CFrame.new(offset, 0.05, 0), Vector3.new(thickness, 0.04, landSize), color, transparency, false)
		linePart(f, base * CFrame.new(0, 0.05, offset), Vector3.new(landSize, 0.04, thickness), color, transparency, false)
	end

	-- glowing border of the unlocked land, with corner posts
	local edge = 0.35
	for _, side in { { 0, -half, landSize + edge, edge }, { 0, half, landSize + edge, edge }, { -half, 0, edge, landSize + edge }, { half, 0, edge, landSize + edge } } do
		linePart(f, base * CFrame.new(side[1], 0.12, side[2]), Vector3.new(side[3], 0.16, side[4]), EDGE_COLOR, 0.1, true)
	end
	for _, c in { { -half, -half }, { half, -half }, { -half, half }, { half, half } } do
		linePart(f, base * CFrame.new(c[1], 1.6, c[2]), Vector3.new(0.6, 3.2, 0.6), EDGE_COLOR, 0.15, true)
		linePart(f, base * CFrame.new(c[1], 0.1, c[2]), Vector3.new(1.6, 0.2, 1.6), EDGE_COLOR, 0.35, true)
	end

	-- faint outline of the full claim so players can see where they can grow
	local maxSize = WorldLayout.PLOT_MAX_SIZE
	if landSize < maxSize then
		local mh = maxSize / 2
		for _, side in { { 0, -mh, maxSize, 0.2 }, { 0, mh, maxSize, 0.2 }, { -mh, 0, 0.2, maxSize }, { mh, 0, 0.2, maxSize } } do
			linePart(f, base * CFrame.new(side[1], 0.08, side[2]), Vector3.new(side[3], 0.06, side[4]), CLAIM_COLOR, 0.55, false)
		end
	end

	f.Parent = Placement.clientFolder()
	folder = f
end

return Overlay
