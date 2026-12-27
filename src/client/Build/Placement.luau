-- Shared helpers for build mode: plot frame, snapping, raycasts, validity, ghosts.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GuiService = game:GetService("GuiService")

local State = require(script.Parent.Parent.State)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local BarnWalls = require(Shared.BarnWalls)
local Catalog = require(Shared.Config.Catalog)
local Progression = require(Shared.Config.Progression)
local WorldLayout = require(Shared.Config.WorldLayout)

local Placement = {}

Placement.VALID_COLOR = Color3.fromRGB(130, 220, 120)
Placement.INVALID_COLOR = Color3.fromRGB(240, 110, 92)
Placement.SELECT_COLOR = Color3.fromRGB(120, 196, 240)
Placement.HOVER_COLOR = Color3.fromRGB(240, 248, 255)

-- How far above the aimed point the ground probe starts, and how far down
-- it looks. Every placed model's pivot is its BASE (Build.root sets the
-- Root's PivotOffset to its bottom), so a pivot at the probed surface height
-- puts the item flush on the ground: no Size.Y / 2 offsets anywhere.
Placement.PROBE_UP = 1.5
Placement.PROBE_DOWN = 400

---------------------------------------------------------------------------
-- Plot geometry
---------------------------------------------------------------------------
function Placement.plotFrame(plotId: number?): CFrame?
	local info = plotId and WorldLayout.PLOTS[plotId]
	return if info then info.cframe else nil
end

-- Yaw-only rotation of the plot frame.
function Placement.plotRotation(plotCF: CFrame): CFrame
	return plotCF - plotCF.Position
end

-- Ground height of the plot's build surface (top of the Land pad parts).
function Placement.groundY(plotModel: Instance?, plotCF: CFrame): number
	local best: number? = nil
	local land = plotModel and plotModel:FindFirstChild("Land")
	if land then
		for _, d in land:GetDescendants() do
			if d:IsA("BasePart") and d:GetAttribute("BuildSurface") then
				local top = d.CFrame.Position.Y + d.Size.Y / 2
				if not best or top > best then
					best = top
				end
			end
		end
	end
	return best or plotCF.Position.Y
end

-- Snaps a world point to the plot-aligned grid (XZ only).
function Placement.snapPoint(point: Vector3, step: number, plotCF: CFrame): Vector3
	local localPoint = plotCF:PointToObjectSpace(point)
	local x = math.floor(localPoint.X / step + 0.5) * step
	local z = math.floor(localPoint.Z / step + 0.5) * step
	return plotCF:PointToWorldSpace(Vector3.new(x, localPoint.Y, z))
end

-- An upright CFrame at pos, rotated yawDegrees relative to the plot's frame.
function Placement.makeCFrame(pos: Vector3, yawDegrees: number, plotCF: CFrame): CFrame
	return CFrame.new(pos) * Placement.plotRotation(plotCF) * CFrame.Angles(0, math.rad(yawDegrees), 0)
end

-- The yaw (degrees) of a world CFrame relative to the plot frame.
function Placement.yawOf(cf: CFrame, plotCF: CFrame): number
	local rel = plotCF:ToObjectSpace(cf)
	local look = rel.LookVector
	return math.deg(math.atan2(-look.X, -look.Z))
end

-- True if the rotated footprint of `size` at `cf` lies inside the unlocked land
-- square and the pivot is between the ground and MAX_BUILD_HEIGHT above it.
-- Mirrors the server check.
function Placement.isValid(cf: CFrame, size: Vector3, plotCF: CFrame, landSize: number, groundY: number): (boolean, string?)
	local half = landSize / 2 + 0.05
	local hx, hz = size.X / 2, size.Z / 2
	for _, corner in { Vector3.new(hx, 0, hz), Vector3.new(-hx, 0, hz), Vector3.new(hx, 0, -hz), Vector3.new(-hx, 0, -hz) } do
		local world = cf:PointToWorldSpace(corner)
		local rel = plotCF:PointToObjectSpace(world)
		if math.abs(rel.X) > half or math.abs(rel.Z) > half then
			return false, "outside"
		end
	end
	local y = cf.Position.Y
	if y < groundY - 1 then
		return false, "low"
	end
	if y > groundY + Progression.MAX_BUILD_HEIGHT then
		return false, "high"
	end
	return true, nil
end

-- A barn model as BarnWalls wants it: { x, z, yaw } on the plot, and its tier.
function Placement.barnOn(barn: Instance?, plotCF: CFrame): (any, any)
	local tier = barn and Progression.BARN_TIERS[tonumber(barn:GetAttribute("BarnTier")) or 0]
	if not barn or not barn:IsA("Model") or not tier then
		return nil, nil
	end
	local pivot = barn:GetPivot()
	local at = plotCF:ToObjectSpace(pivot)
	return { x = at.X, z = at.Z, yaw = math.rad(Placement.yawOf(pivot, plotCF)) }, tier
end

-- Would this item go through the player's own barn? Mirrors the server check.
function Placement.inBarnWall(itemId: string?, cf: CFrame, size: Vector3, plotCF: CFrame): boolean
	local plot = State.plotModel()
	local barn, tier = Placement.barnOn(plot and plot:FindFirstChild("Barn"), plotCF)
	local item = itemId and Catalog.get(itemId)
	if not barn or not item then
		return false
	end
	local at = plotCF:ToObjectSpace(cf)
	return BarnWalls.blocks(barn, tier, {
		id = item.id,
		x = at.X,
		y = at.Y,
		z = at.Z,
		yaw = math.rad(Placement.yawOf(cf, plotCF)),
		len = if item.category == "Fence" then size.X else nil,
	})
end

-- The nearest spot beside the wall that `cf` is in, up to SLIDE studs away and on the
-- same floor; nil when there is none. `exclude` is for Placement.surfaceYAt.
local SLIDE, SLIDE_STEP = 4, 0.25
local SLIDE_PROBES = 8 -- free spots to try for one on the same floor
local slides: { Vector3 } = {}
for x = -SLIDE, SLIDE, SLIDE_STEP do
	for z = -SLIDE, SLIDE, SLIDE_STEP do
		-- Straight out of a wall in fine steps, out of a corner in coarser ones.
		if (x == 0) ~= (z == 0) or (x ~= 0 and x % 0.5 == 0 and z % 0.5 == 0) then
			table.insert(slides, Vector3.new(x, 0, z))
		end
	end
end
table.sort(slides, function(a, b)
	local da, db = a:Dot(a), b:Dot(b)
	if da ~= db then
		return da < db
	end
	return if a.X ~= b.X then a.X < b.X else a.Z < b.Z
end)
function Placement.besideBarn(itemId: string?, cf: CFrame, size: Vector3, plotCF: CFrame, landSize: number, groundY: number, exclude: { Instance }?): CFrame?
	local probes = 0
	for _, by in slides do
		local to = cf + plotCF:VectorToWorldSpace(by)
		if not Placement.inBarnWall(itemId, to, size, plotCF) and Placement.isValid(to, size, plotCF, landSize, groundY) then
			probes += 1
			local y = Placement.surfaceYAt(to.X, to.Z, to.Y + Placement.PROBE_UP, exclude)
			if y and math.abs(y - to.Y) <= Placement.PROBE_UP then
				to += Vector3.new(0, y - to.Y, 0)
				if not Placement.inBarnWall(itemId, to, size, plotCF) then
					return to
				end
			end
			if probes >= SLIDE_PROBES then
				return nil
			end
		end
	end
	return nil
end

---------------------------------------------------------------------------
-- Raycasting from the screen
---------------------------------------------------------------------------
-- Converts an input position to a ray. Mouse positions from
-- UserInputService:GetMouseLocation() are viewport points; touch and
-- InputObject positions are GUI points (without the top bar inset).
function Placement.screenRay(position: Vector2, isViewportPoint: boolean): Ray?
	local camera = workspace.CurrentCamera
	if not camera then
		return nil
	end
	if isViewportPoint then
		return camera:ViewportPointToRay(position.X, position.Y)
	end
	return camera:ScreenPointToRay(position.X, position.Y)
end

local function baseExcludes(extra: { Instance }?): { Instance }
	local list: { Instance } = {}
	for _, player in Players:GetPlayers() do
		if player.Character then
			table.insert(list, player.Character)
		end
	end
	local clientFolder = workspace:FindFirstChild("FV_BuildClient")
	if clientFolder then
		table.insert(list, clientFolder)
	end
	-- Animals wander: never build on top of one, and click what is behind it.
	local animals = workspace:FindFirstChild("FarmAnimals")
	if animals then
		table.insert(list, animals)
	end
	if extra then
		for _, inst in extra do
			table.insert(list, inst)
		end
	end
	return list
end

-- World vegetation (imported trees, bushes, flowers, rocks: Models of
-- MeshParts under workspace.World.Nature, or workspace.Nature in older
-- builds). Raycasts look through it when the hit lies outside the player's
-- own plot, so a canopy in front of the camera never swallows a click or
-- becomes a surface to place on. Inside the plot it counts like anything else.
function Placement.natureFolders(): { Instance }
	local out = {}
	local world = workspace:FindFirstChild("World")
	local a = world and world:FindFirstChild("Nature")
	if a then
		table.insert(out, a)
	end
	local b = workspace:FindFirstChild("Nature")
	if b and b ~= a then
		table.insert(out, b)
	end
	return out
end

function Placement.isNature(part: Instance): boolean
	for _, folder in Placement.natureFolders() do
		if part:IsDescendantOf(folder) then
			return true
		end
	end
	return false
end

-- True if a world point is outside the local player's unlocked land square
-- (or the player has no plot).
function Placement.outsideOwnPlot(point: Vector3): boolean
	local plotCF = Placement.plotFrame(State.current.plotId)
	if not plotCF then
		return true
	end
	local half = State.landSize() / 2
	local lp = plotCF:PointToObjectSpace(point)
	return math.abs(lp.X) > half or math.abs(lp.Z) > half
end

local function skipNature(result: RaycastResult): boolean
	return Placement.isNature(result.Instance) and Placement.outsideOwnPlot(result.Position)
end

-- What to add to a raycast exclude list after skipping a hit: the whole
-- vegetation object (its outermost Model) for nature, else just the part.
local function excludeTarget(part: Instance): Instance
	if not Placement.isNature(part) then
		return part
	end
	local best: Instance = part
	local current = part.Parent
	while current and current ~= workspace do
		if current:IsA("Model") then
			best = current
		elseif current:IsA("Folder") then
			break
		end
		current = current.Parent
	end
	return best
end

-- mode "surface": skips item Root boxes so items can be stacked on real surfaces.
-- mode "select":  keeps Root hits (items are selected through their Root).
function Placement.raycast(ray: Ray, mode: string, extraExclude: { Instance }?): RaycastResult?
	local exclude = baseExcludes(extraExclude)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = true
	local direction = ray.Direction.Unit * 1500
	for _ = 1, 10 do
		params.FilterDescendantsInstances = exclude
		local result = workspace:Raycast(ray.Origin, direction, params)
		if not result then
			return nil
		end
		local part = result.Instance
		local skip = false
		local barn = if mode == "surface" then Placement.barnModelFrom(part) else nil
		if barn and part:GetAttribute("BuildSurface") ~= true then
			-- Aiming at a barn's walls or roof while placing: look through them
			-- to the barn floors (so the upper level and interior can be
			-- furnished from outside) or to whatever lies beyond the barn.
			local floors = {}
			for _, d in barn:GetDescendants() do
				if d:IsA("BasePart") and d:GetAttribute("BuildSurface") == true then
					table.insert(floors, d)
				end
			end
			local floorParams = RaycastParams.new()
			floorParams.FilterType = Enum.RaycastFilterType.Include
			floorParams.FilterDescendantsInstances = floors
			local floorHit = if #floors > 0 then workspace:Raycast(ray.Origin, direction, floorParams) else nil
			table.insert(exclude, barn)
			params.FilterDescendantsInstances = exclude
			local beyond = workspace:Raycast(ray.Origin, direction, params)
			if floorHit and (not beyond or floorHit.Distance <= beyond.Distance) then
				return floorHit
			end
			if beyond and beyond.Instance.Name ~= "Root" then
				return beyond
			end
			if not beyond then
				return nil
			end
			part = beyond.Instance
			result = beyond
		end
		if mode == "surface" and part.Name == "Root" then
			skip = true
		elseif skipNature(result) then
			skip = true
		elseif part:IsA("BasePart") and part.Transparency >= 1 and part.Name ~= "Root" and not part.CanCollide and part:GetAttribute("BuildSurface") ~= true then
			-- invisible helpers (trigger volumes, prompt anchors); the invisible
			-- plot build pad (BuildSurface) is a real surface and is kept
			skip = true
		end
		if not skip then
			return result
		end
		table.insert(exclude, excludeTarget(part))
	end
	return nil
end

-- True if a part is something an item may stand on when probing straight
-- down: not a Root box, not an invisible helper, not a barn wall or roof
-- (the barn's floors are BuildSurface parts and do count).
function Placement.isStandable(part: Instance): boolean
	if not part:IsA("BasePart") then
		return part:IsA("Terrain")
	end
	if part:IsA("Terrain") then
		return true
	end
	if part:GetAttribute("BuildSurface") == true then
		return true
	end
	if part.Name == "Root" then
		return false
	end
	if part.Transparency >= 1 and not part.CanCollide then
		return false
	end
	if Placement.barnModelFrom(part) then
		return false
	end
	return true
end

-- Probes straight down at (x, z) from fromY and returns the height of the
-- first standable surface (terrain, the plot pad, barn floors, the tops of
-- other items), or nil if there is nothing below.
function Placement.surfaceYAt(x: number, z: number, fromY: number, extraExclude: { Instance }?): number?
	local exclude = baseExcludes(extraExclude)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = true
	local origin = Vector3.new(x, fromY, z)
	local direction = Vector3.new(0, -Placement.PROBE_DOWN, 0)
	for _ = 1, 10 do
		params.FilterDescendantsInstances = exclude
		local result = workspace:Raycast(origin, direction, params)
		if not result then
			return nil
		end
		local part = result.Instance
		-- only upward-facing hits count as a floor
		if Placement.isStandable(part) and result.Normal.Y > 0.35 and not skipNature(result) then
			return result.Position.Y
		end
		table.insert(exclude, excludeTarget(part))
	end
	return nil
end

-- The ground point for an item aimed at by `ray`, with its XZ snapped to the
-- plot grid. Returns the base position (pivot) for the item: X/Z snapped, Y
-- exactly on the surface under the snapped point. `exclude` holds models to
-- ignore (the item being moved). fallbackY is used if nothing is hit at all.
function Placement.groundPoint(ray: Ray, step: number, plotCF: CFrame, fallbackY: number, exclude: { Instance }?): (Vector3?, RaycastResult?)
	local hit = Placement.raycast(ray, "surface", exclude)
	local point: Vector3?
	local probeFrom: number
	if hit then
		point = hit.Position
		if hit.Normal.Y > 0.6 then
			-- a floor: probe from a little above it, so small steps and slopes
			-- under the snapped point are followed
			probeFrom = hit.Position.Y + Placement.PROBE_UP
		else
			-- a wall or the side of something: drop to whatever floor is under it
			point = hit.Position + hit.Normal * 0.05
			probeFrom = hit.Position.Y + 0.25
		end
	else
		point = Placement.rayPlane(ray, fallbackY)
		probeFrom = fallbackY + Placement.PROBE_UP
	end
	if not point then
		return nil, hit
	end
	local snapped = Placement.snapPoint(point, step, plotCF)
	local y = Placement.surfaceYAt(snapped.X, snapped.Z, probeFrom, exclude)
	if not y then
		-- nothing under the snapped point (e.g. off an edge): keep the hit height
		y = if hit then hit.Position.Y else fallbackY
	end
	return Vector3.new(snapped.X, y :: number, snapped.Z), hit
end

-- The barn model (attribute BarnTier) that a part belongs to, if any.
function Placement.barnModelFrom(part: Instance?): Model?
	local current = part
	while current and current ~= workspace do
		if current:IsA("Model") and current:GetAttribute("BarnTier") ~= nil then
			return current
		end
		current = current.Parent
	end
	return nil
end

-- Fallback: intersect the ray with the horizontal plane at height y.
function Placement.rayPlane(ray: Ray, y: number): Vector3?
	local dy = ray.Direction.Y
	if math.abs(dy) < 1e-4 then
		return nil
	end
	local t = (y - ray.Origin.Y) / dy
	if t < 0 then
		return nil
	end
	return ray.Origin + ray.Direction * t
end

---------------------------------------------------------------------------
-- Placed items
---------------------------------------------------------------------------
-- The placed model (attribute Uid) that a hit part belongs to, and its plot.
function Placement.placedModelFrom(part: Instance?): (Model?, Model?)
	local current = part
	local found: Model? = nil
	while current and current ~= workspace do
		if not found and current:IsA("Model") and current:GetAttribute("Uid") ~= nil then
			found = current
		end
		if found and current:IsA("Model") and current:GetAttribute("PlotId") ~= nil then
			return found, current
		end
		current = current.Parent
	end
	return nil, nil
end

function Placement.isFence(model: Instance): boolean
	return type(model:GetAttribute("FenceLength")) == "number"
end

-- How far along the ray a model's visible parts are, or nil if it only passes
-- between them, such as through the gap between two rails. Many decorations have
-- no visible part that a ray can hit: their Root box counts instead.
function Placement.seenAt(ray: Ray, model: Model): number?
	local parts = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 0.9 and d.CanQuery then
			table.insert(parts, d)
		end
	end
	local root = model:FindFirstChild("Root")
	if #parts == 0 and root and root:IsA("BasePart") and not Placement.isFence(model) then
		table.insert(parts, root)
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = parts
	local hit = workspace:Raycast(ray.Origin, ray.Direction.Unit * 1500, params)
	return hit and hit.Distance
end

-- Size used for footprint checks: the Root part, else the bounding box.
function Placement.modelSize(model: Model): Vector3
	local root = model.PrimaryPart or model:FindFirstChild("Root")
	if root and root:IsA("BasePart") then
		return root.Size
	end
	local _, size = model:GetBoundingBox()
	return size
end

---------------------------------------------------------------------------
-- Ghosts
---------------------------------------------------------------------------
function Placement.clientFolder(): Folder
	local folder = workspace:FindFirstChild("FV_BuildClient")
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = "FV_BuildClient"
		folder.Parent = workspace
	end
	return folder :: Folder
end

-- Makes a model into a see-through, non-interactive preview with a Highlight.
function Placement.makeGhost(model: Model): (Model, Highlight)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
			d.Anchored = true
			if d.Name == "Root" then
				d.Transparency = 1
			elseif d.Transparency < 1 then
				d.Transparency = 0.4 + d.Transparency * 0.6
			end
		elseif d:IsA("Texture") and d.Transparency < 1 then
			d.Transparency = 0.4 + d.Transparency * 0.6
		elseif d:IsA("ParticleEmitter") or d:IsA("Sparkles") or d:IsA("Fire") or d:IsA("Smoke") then
			d.Enabled = false
		elseif d:IsA("Light") then
			d.Enabled = false
		elseif d:IsA("ProximityPrompt") or d:IsA("ClickDetector") then
			d:Destroy()
		end
	end
	local highlight = Instance.new("Highlight")
	highlight.Name = "GhostHighlight"
	highlight.FillColor = Placement.VALID_COLOR
	highlight.OutlineColor = Placement.VALID_COLOR
	highlight.FillTransparency = 0.78
	highlight.OutlineTransparency = 0.05
	highlight.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	highlight.Adornee = model
	highlight.Parent = model
	model.Parent = Placement.clientFolder()
	return model, highlight
end

function Placement.setGhostValid(highlight: Highlight?, valid: boolean)
	if not highlight then
		return
	end
	local color = if valid then Placement.VALID_COLOR else Placement.INVALID_COLOR
	highlight.FillColor = color
	highlight.OutlineColor = color
end

-- Hides (locally) or restores a placed model while it is being moved.
function Placement.setLocallyHidden(model: Model, hidden: boolean)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = if hidden then 1 else 0
		elseif d:IsA("Light") or d:IsA("ParticleEmitter") or d:IsA("Beam") or d:IsA("Trail") then
			if hidden then
				if d:GetAttribute("FV_WasEnabled") == nil then
					d:SetAttribute("FV_WasEnabled", (d :: any).Enabled)
				end
				(d :: any).Enabled = false
			else
				local was = d:GetAttribute("FV_WasEnabled")
				if was ~= nil then
					(d :: any).Enabled = was
					d:SetAttribute("FV_WasEnabled", nil)
				end
			end
		elseif d:IsA("ProximityPrompt") then
			-- No filling a trough that is in the player's hands. The server never
			-- changes a prompt's reach.
			if hidden then
				if d:GetAttribute("FV_WasReach") == nil then
					d:SetAttribute("FV_WasReach", d.MaxActivationDistance)
				end
				d.MaxActivationDistance = 0
			else
				local reach = d:GetAttribute("FV_WasReach")
				if reach ~= nil then
					d.MaxActivationDistance = reach
					d:SetAttribute("FV_WasReach", nil)
				end
			end
		elseif d:IsA("Decal") or d:IsA("Texture") then
			d.LocalTransparencyModifier = if hidden then 1 else 0
		end
	end
end

-- The player's unlocked land size, from state (or the plot's attribute).
function Placement.landSize(): number
	return State.landSize()
end

-- GuiService inset, used to convert between GUI and viewport coordinates.
function Placement.guiInset(): Vector2
	local ok, inset = pcall(function()
		return GuiService:GetGuiInset()
	end)
	return if ok and typeof(inset) == "Vector2" then inset else Vector2.zero
end

return Placement
