--!strict
-- Draws the paths of a farm so that all that touch become one (what goes where: PathShape). Only
-- blocks and wedges with a repeating picture, so it needs no meshes made while the game runs.
--
--   PathSurface.moves(id)               does it have moving parts, from its own model?
--   PathSurface.apply(model, id, shape, rec, at)  draws a path of the farm; does nothing if it is drawn
--                                       like that already
--   PathSurface.still(model)            only the picture, for a preview
--   PathSurface.covered(model)          for one that lies all under others
--   PathSurface.alone(model, id, size)  draws one that touches nothing, for the shop and previews
--   PathSurface.texture(piece, id, frame)  how the picture lies on a piece: offsets and turn in degrees
--   PathSurface.pieces(id, shape, rec)  the pieces of a path: blocks, and wedges on their sides

local Shared = script.Parent.Parent
local PathCurves = require(Shared.PathCurves)
local PathPictures = require(Shared.Config.PathPictures) :: { [string]: any }
local PathLayers = require(Shared.PathLayers)
local PathMoves = require(Shared.PathMoves)
local PathShape = require(Shared.PathShape)

local PathSurface = {}

local rgb = Color3.fromRGB
local DEEP = 0.5 -- how far a path reaches into the ground
local UNDER = 0.07 -- how far the ground of a cut path lies under its pieces: also under the models that move
local MORE = 0.005 -- blocks are this much bigger on each side, so that no line shows between them
local BAND = 0.75 -- width of the strip over a seam
local BAND_REPEAT = 2
local BAND_LIFT = 0.008
local OURS = { Surface = true, Under = true, Edge = true, Seam = true, Disc = true }
local LOOK = "PathLook" -- attribute: how the path is drawn now
local WAS = "PathShown" -- attribute of the parts of a moving path: how see-through they are
local HOME = "PathHome" -- attribute of those parts and their joints: where they are in a model by itself
local HOME_1 = "PathHome1" -- the other end of a joint of a scale, and on the scale its size
PathSurface.RUN = "PathRun" -- attribute: how far along its path a tile or an ember is; false if it is covered
-- Attribute of the scales, which only show while they are up.
PathSurface.LIFTS = "PathLifts"
PathSurface.WAY = "PathWay" -- attribute: the same for all tiles of a joined path, on one farm and one floor
PathSurface.TAG = "FV_Path" -- the models of the paths on farms
PathSurface.KIND = "PathKind"
-- A part that moves over the picture is this much higher than in its model. A cog has a dark window under
-- it, so that the cog in the picture isn't seen.
local OVER = { PathFish = 0.09, PathFishB = 0.09, PathPadA = 0.12, PathPadB = 0.12, PathCogA = 0.11, PathCogB = 0.11, PathCogC = 0.11 }
local RAISE = 0.04 -- a square of dragon scales lies this much higher, so that they come out just over the picture
local DISC = { color = rgb(80, 63, 71), radius = 1.41, top = 0.21 }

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

-- These have moving parts; PathMoves says where they show.
local MOVING = PathMoves.KINDS
local SCALES = "path_dragon"

local function kind(id: string): string
	return PathLayers.LOOKS[id].like or id
end

function PathSurface.moves(id: string): boolean
	return MOVING[id] ~= nil
end

-- A piece of the surface around (x, z). A wedge's right angle is at its +X and -Z.
export type Piece = { x: number, z: number, yaw: number, sx: number, sz: number, wedge: boolean }

-- The picture on the top of a block runs along -X and -Z, from the corner at +X and +Z, and a texture
-- turns round the middle of its face, clockwise from above. The face of a wedge counts as a full
-- rectangle. All pieces of a shape show one picture, as it lies in `frame`.
function PathSurface.texture(piece: Piece, id: string, frame: PathShape.Frame): (number, number, number)
	local cell = PathLayers.LOOKS[id].cell
	local dx, dz = piece.x - frame.x, piece.z - frame.z
	local c, s = math.cos(frame.yaw), math.sin(frame.yaw)
	local x, z = dx * c - dz * s, dx * s + dz * c
	local turn = math.deg(piece.yaw - frame.yaw)
	return (cell / 2 - x - piece.sx / 2) % cell, (cell / 2 - z - piece.sz / 2) % cell, turn % 360
end

local function block(face: PathShape.Face): Piece?
	if #face ~= 4 then
		return nil
	end
	local a, b, c, d = face[1], face[2], face[3], face[4]
	local ux, uz, vx, vz = b.x - a.x, b.z - a.z, d.x - a.x, d.z - a.z
	local u, v = math.sqrt(ux * ux + uz * uz), math.sqrt(vx * vx + vz * vz)
	if u < 1e-6 or v < 1e-6 or math.abs(ux * vx + uz * vz) > 0.001 * u * v or math.abs(a.x + c.x - b.x - d.x) + math.abs(a.z + c.z - b.z - d.z) > 0.002 then
		return nil
	end
	return { x = (a.x + c.x) / 2, z = (a.z + c.z) / 2, yaw = math.atan2(-uz, ux), sx = u, sz = v, wedge = false }
end

function PathSurface.pieces(id: string, shape: PathShape.Shape, rec: { x: number, z: number, yaw: number }): { Piece }
	local out: { Piece } = {}
	local function add(face: PathShape.Face)
		if shape.curved then
			for _, p in PathCurves.pieces(face) do
				table.insert(out, { x = p.x, z = p.z, yaw = p.yaw, sx = p.u, sz = p.v, wedge = p.wedge })
			end
			return
		end
		local whole = block(face)
		if whole then
			table.insert(out, whole)
			return
		end
		for _, t in PathShape.triangles(face) do
			local c, s = math.cos(t.yaw), math.sin(t.yaw)
			-- Seen as the top of a block, the face of a wedge on its side is a quarter turn back.
			table.insert(out, {
				x = t.x - s * t.along / 2 - c * t.across / 2,
				z = t.z - c * t.along / 2 + s * t.across / 2,
				yaw = t.yaw - math.pi / 2,
				sx = t.along,
				sz = t.across,
				wedge = true,
			})
		end
	end
	if shape.faces then
		for _, face in shape.faces do
			add(face)
		end
	else
		local size = PathShape.sizeOf(id) + 2 * MORE
		table.insert(out, { x = rec.x, z = rec.z, yaw = rec.yaw, sx = size, sz = size, wedge = false })
	end
	for _, face in shape.more do
		add(face)
	end
	return out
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

local function picture(part: BasePart, face: Enum.NormalId, image: string, u: number, v: number, sizeU: number, sizeV: number, color: Color3, turn: number)
	local texture = part:FindFirstChildOfClass("Texture") or Instance.new("Texture")
	texture.Face = face
	texture.Texture = "rbxassetid://" .. image
	texture.StudsPerTileU, texture.StudsPerTileV = sizeU, sizeV
	texture.OffsetStudsU, texture.OffsetStudsV = u, v
	texture.Rotation = turn % 360 -- Roblox makes 0 of anything below 0
	texture.Color3 = color
	texture.Parent = part
end

-- One piece of the surface. `home` as in draw().
local function surface(pool: Pool, id: string, home: CFrame, piece: Piece, frame: PathShape.Frame)
	local look = PathLayers.LOOKS[id]
	local height = look.top + DEEP
	local part = take(pool, if piece.wedge then "WedgePart" else "Part", "Surface")
	local middle = home * CFrame.new(piece.x, look.top - height / 2, piece.z) * CFrame.Angles(0, piece.yaw, 0)
	if piece.wedge then
		part.Size = Vector3.new(height, piece.sz, piece.sx)
		part.CFrame = middle * CFrame.Angles(0, math.pi / 2, 0) * CFrame.Angles(0, 0, math.pi / 2)
	else
		part.Size = Vector3.new(piece.sx, height, piece.sz)
		part.CFrame = middle
	end
	part.Color = LOOSE[kind(id)].color
	part.CanCollide = true
	local u, v, turn = PathSurface.texture(piece, id, frame)
	picture(part, if piece.wedge then Enum.NormalId.Right else Enum.NormalId.Top, PathPictures[kind(id)].id, u, v, look.cell, look.cell, Color3.new(1, 1, 1), turn)
	part.Parent = pool.model
end

-- Makes a row of dragon scales as wide as its path is there.
local function fit(joint: Motor6D, name: string, moves: PathMoves.Moves)
	local number = string.match(name, "^PathScale(%d+)")
	local part = joint.Part1
	if not (number and part) then
		return
	end
	if joint:GetAttribute(HOME_1) == nil then
		joint:SetAttribute(HOME_1, joint.C1)
		part:SetAttribute(HOME_1, part.Size)
	end
	local row = if moves.rows then moves.rows[(tonumber(number) :: number) + 1] else false
	local x, wide = 0, 1
	if row then
		x, wide = row.x, row.wide
	end
	local c1, size = joint:GetAttribute(HOME_1) :: CFrame, part:GetAttribute(HOME_1) :: Vector3
	part.Size = Vector3.new(size.X * wide, size.Y, size.Z)
	joint.C1 = CFrame.new(c1.X * wide, c1.Y, c1.Z) * c1.Rotation
	joint.C0 = CFrame.new(x, 0, 0) * joint.C0
end

-- Puts the moving parts of a path where they go. `stand` is where its model stands.
local function arrange(pool: Pool, moves: PathMoves.Moves, home: CFrame, stand: CFrame)
	local model = pool.model
	local cell = moves.cell
	local at = if cell then home * CFrame.new(cell.x, if moves.shown then 0 else RAISE, cell.z) * CFrame.Angles(0, cell.yaw, 0) else stand
	local parts, joints = {}, {}
	for _, d in model:GetDescendants() do
		if d:IsA("Motor6D") then
			if d:GetAttribute(HOME) == nil then
				d:SetAttribute(HOME, d.C0)
			end
			joints[d.Name] = d
		elseif d:IsA("BasePart") and d ~= model.PrimaryPart and not OURS[d.Name] then
			if d:GetAttribute(HOME) == nil then
				d:SetAttribute(HOME, stand:ToObjectSpace(d.CFrame))
			end
			table.insert(parts, d)
		end
	end
	for _, part in parts do
		-- What hangs on a joint comes along with the part that holds it.
		if not joints[part.Name] then
			part.CFrame = at * (part:GetAttribute(HOME) :: any)
		end
	end
	for name, joint in joints do
		local spot = moves.spots[name]
		local base = joint:GetAttribute(HOME) :: any
		local holder = joint.Part0
		if spot and holder then
			local height = (holder:GetAttribute(HOME) :: any).Y + base.Y + (OVER[name] or 0)
			joint.C0 = holder.CFrame:ToObjectSpace(home * CFrame.new(spot.x, height, spot.z) * CFrame.Angles(0, spot.yaw, 0))
			if string.find(name, "Cog") then
				local disc = take(pool, "Part", "Disc") :: Part
				disc.Shape = Enum.PartType.Cylinder
				disc.Size = Vector3.new(0.06, 2 * DISC.radius, 2 * DISC.radius)
				disc.CFrame = home * CFrame.new(spot.x, DISC.top - 0.03, spot.z) * CFrame.Angles(0, 0, math.pi / 2)
				disc.Color = DISC.color
				disc.CanCollide, disc.CanQuery = false, false
				disc.Parent = model
			end
		else
			joint.C0 = base
			fit(joint, name, moves)
		end
	end
	for _, part in parts do
		local shows = cell ~= nil or moves.spots[part.Name] ~= nil
		local row = string.match(part.Name, "^PathScale(%d+)")
		if row and moves.rows then
			shows = moves.rows[(tonumber(row) :: number) + 1] ~= false
		end
		if cell and not moves.shown then
			-- Nothing but the scales: the embers of the model are a bright sheet that would show round them.
			part:SetAttribute(PathSurface.LIFTS, if shows and row then true else nil)
			shows = false
		else
			part:SetAttribute(PathSurface.LIFTS, nil)
		end
		local was = part:GetAttribute(WAS)
		if not shows and was == nil then
			part:SetAttribute(WAS, part.Transparency)
			part.Transparency = 1
			part.CanCollide, part.CanQuery = false, false
		elseif shows and was ~= nil then
			part.Transparency = was :: number
			part:SetAttribute(WAS, nil)
			part.CanCollide, part.CanQuery = part.Name == "Body", part.Name == "Body"
		end
	end
end

-- `home` is where (0, 0) of the shape lies in the world, at the height of the path.
local function draw(model: Model, id: string, shape: PathShape.Shape, rec: { x: number, z: number, yaw: number }, home: CFrame)
	local pool: Pool = { old = {}, model = model }
	for _, part in model:GetChildren() do
		if part:IsA("BasePart") and OURS[part.Name] then
			local key = part.Name .. part.ClassName
			pool.old[key] = pool.old[key] or {}
			table.insert(pool.old[key], part)
		end
	end
	local moves = shape.moves
	if moves then
		arrange(pool, moves, home, home * CFrame.new(rec.x, 0, rec.z) * CFrame.Angles(0, rec.yaw, 0))
	end
	local top = PathLayers.LOOKS[id].top
	local loose = LOOSE[kind(id)]
	for _, piece in PathSurface.pieces(id, shape, rec) do
		surface(pool, id, home, piece, shape.frame)
	end
	-- The colour of the path under its pieces, so that no grass shows between them. Where a corner is round it
	-- would stick out: those pieces go over each other instead.
	if shape.faces and #shape.faces > 0 and not shape.curved then
		local size = PathShape.sizeOf(id)
		local ground = take(pool, "Part", "Under")
		ground.Size = Vector3.new(size, DEEP, size)
		ground.CFrame = home * CFrame.new(rec.x, top - UNDER - DEEP / 2, rec.z) * CFrame.Angles(0, rec.yaw, 0)
		ground.Color = loose.color
		ground.CanCollide = true
		ground.Parent = model
	end
	for n, line in shape.lines do
		local dx, dz = line.x2 - line.x1, line.z2 - line.z1
		local length = math.sqrt(dx * dx + dz * dz) + (if shape.curved then (if line.other then 0.12 else 0.06) else 0)
		-- Its X runs along the line, its -Z away from the path.
		local along = home * CFrame.new((line.x1 + line.x2) / 2, 0, (line.z1 + line.z2) / 2) * CFrame.Angles(0, math.atan2(-line.nx, -line.nz), 0)
		if line.other then
			local other = LOOSE[kind(line.other)]
			local band = take(pool, "Part", "Seam")
			band.Size = Vector3.new(length, 0.05, BAND)
			-- Strips that cross each other never lie in one plane.
			band.CFrame = along * CFrame.new(0, top + BAND_LIFT + (n % 8) * 0.001 + (if id == SCALES or line.other == SCALES then 0.09 else 0) - 0.025, 0)
			band.Transparency = 1
			band.CanCollide, band.CanQuery = false, false
			picture(band, Enum.NormalId.Top, PathPictures.seam, (line.x1 * 7.3 + line.z1 * 3.1) % BAND_REPEAT, 0, BAND_REPEAT, BAND, if other.rank < loose.rank then other.color else loose.color, 0)
			band.Parent = model
		elseif loose.slope then
			local slope = loose.slope
			local fall = top + 0.03
			local edge = take(pool, "Part", "Edge")
			local wide = math.sqrt(slope * slope + fall * fall)
			edge.Size = Vector3.new(length, 0.05, wide)
			edge.CFrame = along * CFrame.new(0, top - fall / 2, -slope / 2) * CFrame.Angles(-math.atan2(fall, slope), 0, 0) * CFrame.new(0, -0.025, 0)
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

-- `rec` and the shape are in the plot's own places; the model stands at `at`.
function PathSurface.apply(model: Model, id: string, shape: PathShape.Shape, rec: { x: number, z: number, yaw: number }, at: CFrame)
	local frame = shape.frame
	local c, s = math.cos(rec.yaw), math.sin(rec.yaw)
	local function from(x: number, z: number): string
		local dx, dz = x - rec.x, z - rec.z
		return string.format("%.3f,%.3f", dx * c - dz * s + 0, dx * s + dz * c + 0)
	end
	local words = { if shape.curved then "curved" else "", from(frame.x, frame.z), string.format("%.4f", (frame.yaw - rec.yaw) % (2 * math.pi)) }
	local moves = shape.moves
	if moves then
		local cell = moves.cell
		table.insert(words, if cell then from(cell.x, cell.z)  else "-")
		for _, row in moves.rows or {} do
			table.insert(words, if row then string.format("%.2f*%.3f", row.x, row.wide) else "")
		end
		for _, part in PathMoves.KINDS[id].parts do
			local spot = moves.spots[part.name]
			table.insert(words, if spot then from(spot.x, spot.z) else "-")
		end
	end
	for _, line in shape.lines do
		table.insert(words, from(line.x1, line.z1) .. ">" .. from(line.x2, line.z2) .. (line.other or ""))
	end
	for _, faces in { shape.faces or {}, shape.more } do
		table.insert(words, "/")
		for _, face in faces do
			table.insert(words, "*")
			for _, p in face do
				table.insert(words, from(p.x, p.z))
			end
		end
	end
	local look = table.concat(words, " ")
	local home = at * CFrame.Angles(0, -rec.yaw, 0) * CFrame.new(-rec.x, 0, -rec.z)
	if model:GetAttribute(LOOK) ~= look then
		model:SetAttribute(LOOK, look)
		draw(model, id, shape, rec, home)
	end
	if not model:HasTag(PathSurface.TAG) then
		model:SetAttribute(PathSurface.KIND, kind(id))
		model:AddTag(PathSurface.TAG)
	end
	-- Which of its embers light up when.
	local run = shape.run
	if run then
		-- The clip goes by where its scales are, which can be a little beside the tile.
		local cell = moves and moves.cell
		local far = if cell then PathMoves.runAt(run, cell.x, cell.z, true) :: number else run.at
		model:SetAttribute(PathSurface.RUN, math.round(far * 100) / 100)
		model:SetAttribute(PathSurface.WAY, string.format("%.2f %.2f", frame.x, frame.z))
		for _, spot in model:GetDescendants() do
			if spot:IsA("Attachment") and string.match(spot.Name, "^Wave%d") then
				local p = home:PointToObjectSpace(spot.WorldPosition)
				-- Embers fly where a scale rises.
				local flies = cell ~= nil
				if cell and moves and moves.rows then
					local q = (CFrame.new(cell.x, 0, cell.z) * CFrame.Angles(0, cell.yaw, 0)):PointToObjectSpace(p)
					local row = moves.rows[math.clamp(math.floor(PathShape.sizeOf(id) / 2 - q.Z) + 1, 1, #moves.rows)]
					flies = row and math.abs(q.X - row.x) < row.wide * PathShape.sizeOf(id) / 2 or false
				end
				spot:SetAttribute(PathSurface.RUN, if flies then math.round((PathMoves.runAt(run, p.X, p.Z, true) :: number) * 100) / 100 else false)
			end
		end
	end
end

-- For a preview: only the picture of dragon scales. Half see-through, the bright embers under the model
-- would shine through it, and its clip would light it up under your feet.
function PathSurface.still(model: Model)
	if not model:FindFirstChild("PathScale0A") then
		return
	end
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and (d.Name == "Ember" or d.Name == "Body" or string.match(d.Name, "^PathScale%d")) then
			d.Transparency = 1
		end
	end
	model:RemoveTag("FV_Clips")
	local ember = model:FindFirstChild("Ember")
	local at = ember and ember:GetAttribute(HOME)
	if at and not model:FindFirstChild("Surface") then
		-- By itself it was only the model (PathShape.alone).
		local shape = PathShape.alone(PathShape.sizeOf(SCALES))
		draw(model, SCALES, shape, { x = 0, z = 0, yaw = 0 }, (ember :: BasePart).CFrame * (at :: CFrame):Inverse())
	end
end

-- For a path that is all covered.
function PathSurface.covered(model: Model)
	if model:GetAttribute(PathSurface.RUN) ~= nil then
		model:SetAttribute(PathSurface.RUN, false)
	end
end

function PathSurface.alone(model: Model, id: string, size: number)
	draw(model, id, PathShape.alone(size, id), { x = 0, z = 0, yaw = 0 }, CFrame.identity)
end

return PathSurface
