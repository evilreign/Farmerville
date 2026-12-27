--!strict
-- Draws the paths of a farm so that all that touch become one (what goes where: PathShape). Only
-- blocks and wedges with a repeating picture, so it needs no meshes made while the game runs.
--
--   PathSurface.ready(id)               are the pictures uploaded (Config/PathPictures)?
--   PathSurface.apply(model, id, shape, rec)  draws a path of the farm; does nothing if it is drawn
--                                       like that already
--   PathSurface.alone(model, id, size)  draws one that touches nothing, for the shop and previews
--   PathSurface.texture(piece, id)      where the picture lies on a piece: offsets and is it upside down

local Shared = script.Parent.Parent
local PathPictures = require(Shared.Config.PathPictures) :: { [string]: any }
local PathLayers = require(Shared.PathLayers)
local PathShape = require(Shared.PathShape)

local PathSurface = {}

local rgb = Color3.fromRGB
local DEEP = 0.5 -- how far a path reaches into the ground
local BAND = 1.5 -- width of the strip over a seam
local BAND_REPEAT = 3
local BAND_LIFT = 0.008
local LOOK = "PathLook" -- attribute: how the path is drawn now
local WAS = "PathShown" -- attribute of the parts of a moving path: how see-through they are

-- The loose stuff of each path: its sides, its slope into the grass, and what lies over the seam to
-- another kind, where the one with the lower number wins. `slope` is how far it runs out.
type Loose = { color: Color3, rank: number, slope: number? }
local LOOSE: { [string]: Loose } = {
	path_dirt = { color = rgb(183, 135, 92), rank = 1, slope = 0.3 },
	land_path_gravel = { color = rgb(185, 172, 149), rank = 2, slope = 0.3 },
	land_path_cobble = { color = rgb(196, 174, 139), rank = 3, slope = 0.3 },
	land_path_flagstone = { color = rgb(113, 172, 70), rank = 4, slope = 0.3 },
	path_brook = { color = rgb(176, 156, 122), rank = 5, slope = 0.3 },
	path_log = { color = rgb(127, 90, 62), rank = 6, slope = 0.3 },
	path_brick = { color = rgb(150, 108, 86), rank = 7 },
	land_path_boardwalk = { color = rgb(120, 84, 58), rank = 8 },
	path_cogs = { color = rgb(150, 104, 56), rank = 9 },
	path_mosaic = { color = rgb(226, 220, 204), rank = 10 },
	path_dragon = { color = rgb(150, 60, 34), rank = 11 },
}
PathSurface.LOOSE = LOOSE

-- These have moving parts. They show where the path is whole.
local MOVING = { path_brook = true, path_cogs = true, path_dragon = true }

local function kind(id: string): string
	return PathLayers.LOOKS[id].like or id
end

local complete = true
for key, picture in PathPictures do
	if key == "seam" then
		complete = complete and picture ~= ""
	else
		complete = complete and picture.id ~= "" and picture.turned ~= ""
	end
end

function PathSurface.ready(id: string): boolean
	return complete and PathLayers.isPath(id)
end

function PathSurface.moves(id: string): boolean
	return MOVING[id] == true
end

-- The picture on the top of a block runs along -X and -Z, from the corner at +X and +Z. A wedge
-- lies on its side; there are four ways to lay one with its picture along the same lines, and in
-- two of those the picture is upside down.
function PathSurface.texture(piece: PathShape.Piece, id: string): (number, number, boolean)
	local cell = PathLayers.LOOKS[id].cell
	local turned = piece.cz == 1
	local side = if turned then 1 else -1
	return (cell / 2 + side * piece.x - piece.sx / 2) % cell, (cell / 2 + side * piece.z - piece.sz / 2) % cell, turned
end

-- How a piece lies, around its middle.
local function laid(piece: PathShape.Piece): CFrame
	if not piece.cx then
		return CFrame.identity
	end
	local turned = piece.cz == 1
	local right = (piece.cx == 1) ~= turned
	return CFrame.Angles(0, (if right then 1 else -1) * math.pi / 2 + (if turned then math.pi else 0), 0) * CFrame.Angles(0, 0, (if right then 1 else -1) * math.pi / 2)
end

-- Parts are used again, so a change doesn't make a whole path blink.
type Pool = { old: { [string]: { BasePart } }, model: Model }

local function take(pool: Pool, class: string, name: string): BasePart
	local list = pool.old[name .. class]
	local part = list and table.remove(list)
	if part then
		return part
	end
	local new = Instance.new(class) :: any
	new.Name = name
	new.Anchored = true
	new.CanTouch = false
	new.CastShadow = false
	new.Material = Enum.Material.SmoothPlastic
	new.TopSurface, new.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	new:SetAttribute("FV_Styled", true) -- the colours are those of the pictures
	return new
end

local function picture(part: BasePart, face: Enum.NormalId, image: string, u: number, v: number, sizeU: number, sizeV: number, color: Color3)
	local texture = part:FindFirstChildOfClass("Texture") or Instance.new("Texture")
	texture.Face = face
	texture.Texture = "rbxassetid://" .. image
	texture.StudsPerTileU, texture.StudsPerTileV = sizeU, sizeV
	texture.OffsetStudsU, texture.OffsetStudsV = u, v
	texture.Color3 = color
	texture.Parent = part
end

-- A square of the surface: its middle (x, z) from the picture's, along the picture. `base` is where
-- the picture's middle lies in the world.
local function square(pool: Pool, id: string, base: CFrame, x: number, z: number, size: number, turn: number)
	local look = PathPictures[kind(id)]
	local top = PathLayers.LOOKS[id].top
	local cell = PathLayers.LOOKS[id].cell
	local height = top + DEEP
	for _, piece in PathShape.pieces(size, turn) do
		if math.min(piece.sx, piece.sz) < 0.05 then
			continue
		end
		local there = table.clone(piece)
		there.x += x
		there.z += z
		local u, v, turned = PathSurface.texture(there, id)
		local lying = laid(piece)
		local wedge = piece.cx ~= nil
		local part = take(pool, if wedge then "WedgePart" else "Part", "Surface")
		part.Size = if wedge then Vector3.new(height, piece.sz, piece.sx) else Vector3.new(piece.sx, height, piece.sz)
		part.CFrame = base * CFrame.new(there.x, top - height / 2, there.z) * lying
		part.Color = LOOSE[kind(id)].color
		part.CanCollide = true
		local face = if not wedge then Enum.NormalId.Top elseif (piece.cx == 1) ~= turned then Enum.NormalId.Right else Enum.NormalId.Left
		picture(part, face, if turned then look.turned or look.id else look.id, u, v, cell, cell, Color3.new(1, 1, 1))
		part.Parent = pool.model
	end
end

-- `home` is where (0, 0) of the shape lies in the world, at the height of the path.
local function draw(model: Model, id: string, shape: PathShape.Shape, rec: { x: number, z: number, yaw: number }, home: CFrame)
	local pool: Pool = { old = {}, model = model }
	for _, part in model:GetChildren() do
		if part:IsA("BasePart") and (part.Name == "Surface" or part.Name == "Edge" or part.Name == "Seam") then
			local key = part.Name .. part.ClassName
			pool.old[key] = pool.old[key] or {}
			table.insert(pool.old[key], part)
		end
	end
	local moving = MOVING[id] and shape.whole
	if MOVING[id] then
		for _, part in model:GetDescendants() do
			if part:IsA("BasePart") and part ~= model.PrimaryPart and part.Name ~= "Surface" and part.Name ~= "Edge" and part.Name ~= "Seam" then
				local was = part:GetAttribute(WAS)
				if not moving and was == nil then
					part:SetAttribute(WAS, part.Transparency)
					part.Transparency = 1
				elseif moving and was ~= nil then
					part.Transparency = was :: number
					part:SetAttribute(WAS, nil)
				end
			end
		end
	end

	local top = PathLayers.LOOKS[id].top
	local loose = LOOSE[kind(id)]
	if not moving then
		local frame = shape.frame
		local base = home * CFrame.new(frame.x, 0, frame.z) * CFrame.Angles(0, frame.yaw, 0)
		local c, s = math.cos(frame.yaw), math.sin(frame.yaw)
		local function add(x: number, z: number, size: number, yaw: number)
			local dx, dz = x - frame.x, z - frame.z
			square(pool, id, base, dx * c - dz * s, dx * s + dz * c, size, yaw - frame.yaw)
		end
		add(rec.x, rec.z, PathShape.sizeOf(id), rec.yaw)
		for _, fill in shape.fill do
			add(fill.x, fill.z, fill.size, fill.yaw)
		end
	end
	for n, line in shape.lines do
		local dx, dz = line.x2 - line.x1, line.z2 - line.z1
		local length = math.sqrt(dx * dx + dz * dz)
		-- Its X runs along the line, its -Z away from the path.
		local along = home * CFrame.new((line.x1 + line.x2) / 2, 0, (line.z1 + line.z2) / 2) * CFrame.Angles(0, math.atan2(-line.nx, -line.nz), 0)
		if line.other then
			local other = LOOSE[kind(line.other)]
			local band = take(pool, "Part", "Seam")
			band.Size = Vector3.new(length, 0.05, BAND)
			-- Strips that cross each other never lie in one plane.
			band.CFrame = along * CFrame.new(0, top + BAND_LIFT + (n % 8) * 0.001 + (if moving then 0.04 else 0) - 0.025, 0)
			band.Transparency = 1
			band.CanCollide, band.CanQuery = false, false
			picture(band, Enum.NormalId.Top, PathPictures.seam, (line.x1 * 7.3 + line.z1 * 3.1) % BAND_REPEAT, 0, BAND_REPEAT, BAND, if other.rank < loose.rank then other.color else loose.color)
			band.Parent = model
		elseif loose.slope and not moving then
			local slope = loose.slope
			local fall = top + 0.03
			local edge = take(pool, "Part", "Edge")
			local wide = math.sqrt(slope * slope + fall * fall)
			edge.Size = Vector3.new(length, 0.05, wide)
			edge.CFrame = along * CFrame.new(0, top - fall / 2 - 0.004, -slope / 2) * CFrame.Angles(-math.atan2(fall, slope), 0, 0) * CFrame.new(0, -0.025, 0)
			edge.Color = loose.color
			edge.CanCollide, edge.CanQuery = false, false
			edge.Parent = model
		end
	end
	for _, list in pool.old do
		for _, part in list do
			part:Destroy()
		end
	end
end

-- `rec` and the shape are in the plot's own places; the model stands where it belongs already.
function PathSurface.apply(model: Model, id: string, shape: PathShape.Shape, rec: { x: number, z: number, yaw: number })
	local frame = shape.frame
	local c, s = math.cos(rec.yaw), math.sin(rec.yaw)
	local function from(x: number, z: number): string
		local dx, dz = x - rec.x, z - rec.z
		return string.format("%.3f,%.3f", dx * c - dz * s + 0, dx * s + dz * c + 0)
	end
	local words = { from(frame.x, frame.z), string.format("%.4f", (frame.yaw - rec.yaw) % (2 * math.pi)), tostring(shape.whole) }
	for _, line in shape.lines do
		table.insert(words, from(line.x1, line.z1) .. ">" .. from(line.x2, line.z2) .. (line.other or ""))
	end
	for _, fill in shape.fill do
		table.insert(words, from(fill.x, fill.z) .. string.format("*%.3f", fill.size))
	end
	local look = table.concat(words, " ")
	if model:GetAttribute(LOOK) == look then
		return
	end
	model:SetAttribute(LOOK, look)
	draw(model, id, shape, rec, model:GetPivot() * CFrame.Angles(0, -rec.yaw, 0) * CFrame.new(-rec.x, 0, -rec.z))
end

function PathSurface.alone(model: Model, id: string, size: number)
	draw(model, id, PathShape.alone(size), { x = 0, z = 0, yaw = 0 }, CFrame.identity)
end

return PathSurface
