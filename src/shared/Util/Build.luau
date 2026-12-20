--!strict
-- Small helpers for building geometry from code. Every world and item builder
-- uses these so parts share the same defaults (anchored, smooth surfaces,
-- touch events off) and the same performance rules.
--
-- Performance rules applied here:
--   * Every part is Anchored with CanTouch = false (no physics or touch cost).
--   * Build.decor(part) also turns off CanCollide, CanQuery and CastShadow,
--     for small detail parts (trim, flowers, leaves, nails, bulbs...).
--   * Parts are parented last, after all properties are set.

local Build = {}

export type Props = { [string]: any }

local DEFAULTS = {
	Anchored = true,
	CanTouch = false,
	TopSurface = Enum.SurfaceType.Smooth,
	BottomSurface = Enum.SurfaceType.Smooth,
	Material = Enum.Material.SmoothPlastic,
}

local function apply(inst: Instance, props: Props)
	local parent = props.Parent
	local decor = props.decor
	local noShadow = props.noShadow
	for k, v in DEFAULTS do
		if props[k] == nil then
			(inst :: any)[k] = v
		end
	end
	for k, v in props do
		if k ~= "Parent" and k ~= "decor" and k ~= "noShadow" then
			(inst :: any)[k] = v
		end
	end
	if decor then
		Build.decor(inst :: BasePart)
	elseif noShadow then
		(inst :: BasePart).CastShadow = false
	end
	if parent then
		inst.Parent = parent
	end
end

-- Turns a part into non-interactive detail: no collisions, raycasts or shadow.
function Build.decor(part: BasePart): BasePart
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CastShadow = false
	return part
end

-- A block part. Pass any Part properties, plus:
--   decor = true   -> Build.decor
--   noShadow = true -> CastShadow false only
function Build.part(props: Props): Part
	local p = Instance.new("Part")
	apply(p, props)
	return p
end

function Build.wedge(props: Props): WedgePart
	local p = Instance.new("WedgePart")
	apply(p, props)
	return p
end

function Build.cornerWedge(props: Props): CornerWedgePart
	local p = Instance.new("CornerWedgePart")
	apply(p, props)
	return p
end

-- A sphere. props.Diameter (number) sets a uniform size; or pass Size for an
-- ellipsoid-looking ball (Roblox balls are always round; use Size for scale
-- of the collision box only, so prefer Diameter).
function Build.ball(props: Props): Part
	local d = props.Diameter
	props.Diameter = nil
	if d then
		props.Size = Vector3.new(d, d, d)
	end
	props.Shape = Enum.PartType.Ball
	local p = Instance.new("Part")
	apply(p, props)
	return p
end

-- A cylinder whose axis points along the given CFrame's UpVector (Y).
-- props.Height and props.Diameter set its size; props.CFrame places its centre.
function Build.cylinder(props: Props): Part
	local h = props.Height or 1
	local d = props.Diameter or 1
	props.Height = nil
	props.Diameter = nil
	local cf: CFrame = props.CFrame or CFrame.new()
	props.CFrame = cf * CFrame.Angles(0, 0, math.rad(90))
	props.Size = Vector3.new(h, d, d)
	props.Shape = Enum.PartType.Cylinder
	local p = Instance.new("Part")
	apply(p, props)
	return p
end

-- A cylinder running from point a to point b.
function Build.cylinderBetween(a: Vector3, b: Vector3, diameter: number, props: Props): Part
	local mid = (a + b) / 2
	local len = (b - a).Magnitude
	local cf = CFrame.lookAt(mid, b) * CFrame.Angles(math.rad(-90), 0, 0) -- Y axis along a->b
	props.CFrame = cf
	props.Height = len
	props.Diameter = diameter
	return Build.cylinder(props)
end

-- A rectangular beam running from a to b with a square/rect cross-section.
-- props.Width (X) and props.Thickness (Y of the beam's cross-section) default to 1.
-- up is the direction the beam's top face points (default world up).
function Build.beam(a: Vector3, b: Vector3, props: Props, up: Vector3?): Part
	local width = props.Width or 1
	local thickness = props.Thickness or width
	props.Width = nil
	props.Thickness = nil
	local mid = (a + b) / 2
	local len = (b - a).Magnitude
	local dir = (b - a).Unit
	local upVec = up or Vector3.yAxis
	if math.abs(dir:Dot(upVec)) > 0.999 then
		upVec = Vector3.xAxis
	end
	props.CFrame = CFrame.lookAt(mid, mid + dir, upVec)
	props.Size = Vector3.new(width, thickness, len)
	return Build.part(props)
end

-- Creates a Model.
function Build.model(name: string, parent: Instance?): Model
	local m = Instance.new("Model")
	m.Name = name
	if parent then
		m.Parent = parent
	end
	return m
end

-- Creates a Folder.
function Build.folder(name: string, parent: Instance?): Folder
	local f = Instance.new("Folder")
	f.Name = name
	if parent then
		f.Parent = parent
	end
	return f
end

-- Adds an invisible "Root" part as the model's PrimaryPart. Its bottom sits on
-- the model's pivot, so a model built around the origin with its base at Y = 0
-- gets a Root of the given size centred at (0, size.Y/2, 0) and the pivot at
-- the origin. Placement code moves the model with model:PivotTo(cf).
function Build.root(model: Model, size: Vector3): Part
	local root = Build.part({
		Name = "Root",
		Size = size,
		CFrame = CFrame.new(0, size.Y / 2, 0),
		Transparency = 1,
		CanCollide = false,
		CanQuery = true, -- build mode raycasts select items through their Root
		CastShadow = false,
		Parent = model,
	})
	-- The pivot must sit at the Root's BOTTOM, so PivotTo(groundCFrame) puts the
	-- model's base flush on the ground. With a PrimaryPart, a model's pivot is
	-- PrimaryPart.CFrame * PrimaryPart.PivotOffset, so set the offset explicitly.
	root.PivotOffset = CFrame.new(0, -size.Y / 2, 0)
	model.PrimaryPart = root
	return root
end

-- Returns a colour nudged in hue/saturation/value by up to the given amounts,
-- for natural variation (weathered planks, leaves, stones).
function Build.vary(color: Color3, rng: Random, hue: number?, sat: number?, val: number?): Color3
	local h, s, v = color:ToHSV()
	local dh = (hue or 0.015) * (rng:NextNumber() * 2 - 1)
	local ds = (sat or 0.06) * (rng:NextNumber() * 2 - 1)
	local dv = (val or 0.08) * (rng:NextNumber() * 2 - 1)
	return Color3.fromHSV((h + dh) % 1, math.clamp(s + ds, 0, 1), math.clamp(v + dv, 0, 1))
end

-- Adds a light to a part. kind = "Point" | "Spot" | "Surface".
function Build.light(part: BasePart, kind: string, props: Props): Light
	local light = Instance.new((kind .. "Light") :: any) :: Light
	for k, v in props do
		(light :: any)[k] = v
	end
	light.Parent = part
	return light
end

-- Moves every part of a model by a CFrame offset (useful for sub-assemblies
-- built at the origin). Prefer model:PivotTo for whole models.
function Build.offset(model: Instance, cf: CFrame)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CFrame = cf * d.CFrame
		end
	end
end

-- Yields briefly every `every` calls so large builds don't freeze the server.
local counter = 0
function Build.throttle(every: number?)
	counter += 1
	if counter % (every or 200) == 0 then
		task.wait()
	end
end

return Build
