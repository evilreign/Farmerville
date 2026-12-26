--!strict
-- Draws lasso rope (client only), from the Blender rope pieces in
-- ReplicatedStorage.Assets.Lasso (assets/blender/lasso.py):
--   Lasso_Rope  1 stud of three-strand twisted rope along Z; copies tile end to end
--   Lasso_Loop  the noose: a flat ring (centreline radius 0.9) with the honda knot
--               on its -Z side and a short tail where the main line leaves
-- Until those are imported, the rope is built from three thin twisted strands
-- of parts, and the noose is a ring of that rope.
--
-- Every lasso from Dusty's stall has its own Lasso_Rope_<tier>, Lasso_Loop_<tier> and
-- Lasso_Coil_<tier> (assets/blender/worn_gear.py). Until those are imported, the pieces
-- above are used in that lasso's colour. `tier` is 1 when left out.
--
--   RopeMesh.tierOf(player) -> tier    the lasso a player owns (their attribute LassoTier)
--   local rope = RopeMesh.rope(parent, tier?)
--   rope:setPath(points)               a polyline (use RopeMesh.sag for a hanging rope)
--   rope:setVisible(on) / rope:destroy()
--   local loop = RopeMesh.loop(parent, tier?)
--   loop:place(centre, normal, toward, radius) -> tail tip (where the line attaches)
--   loop:setVisible(on) / loop:destroy()
--   RopeMesh.coil(tier?) -> Model      the spare rope for in the hand, about 1 stud across.
--                                      Its PrimaryPart (invisible) is where the fist grips:
--                                      weld that to the hand. The loops hang along its -Y,
--                                      in its YZ plane.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Build = require(Shared.Util.Build)
local Gear = require(Shared.Models.Gear)

local RopeMesh = {}

local THICK = 0.2 -- rope diameter (studs); rope:setThickness changes it per rope
local PIECE = 0.6 -- length of one rope piece along the path
local LAY_TURNS = math.rad(480) -- strand turn per stud (matches the Blender piece)
local COLORS = { Color3.fromRGB(176, 134, 82), Color3.fromRGB(150, 110, 64), Color3.fromRGB(190, 150, 98) }
-- Lasso_Loop: ring centre relative to the mesh's bounding-box centre, and the
-- tail tip relative to the ring centre, both in units of the ring's centreline
-- radius (0.9 studs in the Blender file).
local LOOP_RADIUS = 0.9
local LOOP_CENTRE_Z = 0.1395 / 2.265 -- fraction of Size.Z
local LOOP_TAIL = Vector3.new(0.29, 0, -1.26) / LOOP_RADIUS
-- Past this many times the mesh's own size the noose is built from rope
-- pieces instead (a scaled mesh would thicken the rope with it), so a giant's
-- noose is as big as its neck but the same rope as the line.
local LOOP_MAX_SCALE = 1.6
RopeMesh.LOOP_MAX_RADIUS = LOOP_RADIUS * LOOP_MAX_SCALE

local function find(name: string): MeshPart?
	local assets = ReplicatedStorage:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild("Lasso")
	local t = folder and folder:FindFirstChild(name)
	if t and t:IsA("MeshPart") then
		return t
	elseif t then
		local m = t:FindFirstChildWhichIsA("MeshPart", true)
		return m
	end
	return nil
end

-- The colours of the three strands, for a lasso whose own pieces aren't imported.
local function strandColors(tier: number): { Color3 }
	local main = Gear.COLORS.lasso[tier]
	if tier == 1 or not main then
		return COLORS
	end
	return { main, main:Lerp(Color3.new(), 0.16), main:Lerp(Color3.new(1, 1, 1), 0.12) }
end

-- A fresh copy of a lasso's piece, and how the importer left it turned (only pieces from
-- a pack, which Assets.splitPacks has put straight). Nil when there is nothing imported.
local function copyPiece(name: string, tier: number): (MeshPart?, CFrame)
	local own = find(name .. "_" .. tier)
	local source = own or find(name)
	if not source then
		return nil, CFrame.identity
	end
	local m = source:Clone()
	for _, c in m:GetChildren() do
		if not c:IsA("SurfaceAppearance") then
			c:Destroy()
		elseif not own and tier > 1 then
			pcall(function()
				(c :: any).Color = Gear.COLORS.lasso[tier]
			end)
		end
	end
	return m, if own then source.CFrame.Rotation else CFrame.identity
end

-- A size along the piece's own axes, for one that is `size` once turned.
local function turnedSize(turn: CFrame, size: Vector3): Vector3
	local v = turn:VectorToObjectSpace(size)
	return Vector3.new(math.abs(v.X), math.abs(v.Y), math.abs(v.Z))
end

function RopeMesh.tierOf(player: Instance?): number
	local tier = player and player:GetAttribute("LassoTier")
	return if type(tier) == "number" then tier else 1
end

local function prep(p: BasePart, parent: Instance)
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = true
	p.Parent = parent
end

-- Parallel-transported frame along a polyline, so the twist doesn't jump at bends.
local function frames(points: { Vector3 }): { CFrame }
	local out = {}
	local up = Vector3.yAxis
	for i = 1, #points - 1 do
		local a, b = points[i], points[i + 1]
		local d = b - a
		if d.Magnitude < 1e-4 then
			d = Vector3.zAxis * 1e-3
		end
		local f = d.Unit
		up = up - f * up:Dot(f)
		if up.Magnitude < 1e-3 then
			up = if math.abs(f.Y) < 0.9 then Vector3.yAxis else Vector3.xAxis
			up = (up - f * up:Dot(f))
		end
		up = up.Unit
		out[i] = CFrame.lookAt(a:Lerp(b, 0.5), b, up)
	end
	return out
end

-- Resample a polyline into pieces about PIECE long.
local function resample(points: { Vector3 }): { Vector3 }
	local total = 0
	for i = 1, #points - 1 do
		total += (points[i + 1] - points[i]).Magnitude
	end
	local n = math.max(1, math.ceil(total / PIECE))
	local step = total / n
	local out = { points[1] }
	local seg, segPos = 1, 0
	for k = 1, n do
		local want = k * step
		while seg < #points - 1 and segPos + (points[seg + 1] - points[seg]).Magnitude < want - 1e-6 do
			segPos += (points[seg + 1] - points[seg]).Magnitude
			seg += 1
		end
		local len = (points[seg + 1] - points[seg]).Magnitude
		local t = if len > 1e-6 then math.clamp((want - segPos) / len, 0, 1) else 1
		out[k + 1] = points[seg]:Lerp(points[seg + 1], t)
	end
	return out
end

-- A hanging rope from a to b: `sag` studs of droop at the middle.
function RopeMesh.sag(a: Vector3, b: Vector3, sag: number, n: number?): { Vector3 }
	local count = n or 12
	local out = {}
	for i = 0, count do
		local t = i / count
		out[i + 1] = a:Lerp(b, t) - Vector3.yAxis * (sag * 4 * t * (1 - t))
	end
	return out
end

-- A circle of `r` round `centre` facing `normal`, starting and ending at `from` direction.
function RopeMesh.circle(centre: Vector3, normal: Vector3, r: number, n: number?): { Vector3 }
	local count = n or 14
	local nn = if normal.Magnitude > 1e-3 then normal.Unit else Vector3.yAxis
	local u = nn:Cross(if math.abs(nn.Y) > 0.9 then Vector3.xAxis else Vector3.yAxis).Unit
	local v = nn:Cross(u)
	local out = {}
	for i = 0, count do
		local th = i / count * math.pi * 2
		out[i + 1] = centre + (u * math.cos(th) + v * math.sin(th)) * r
	end
	return out
end

-- An oval: semi-axis `ra` along `major` (made perpendicular to `normal`),
-- `rb` across it. A noose pulled snug round a neck that is taller than wide.
function RopeMesh.ellipse(centre: Vector3, normal: Vector3, major: Vector3, ra: number, rb: number, n: number?): { Vector3 }
	local count = n or 14
	local nn = if normal.Magnitude > 1e-3 then normal.Unit else Vector3.yAxis
	local u = major - nn * major:Dot(nn)
	if u.Magnitude < 1e-3 then
		return RopeMesh.circle(centre, nn, ra, count)
	end
	u = u.Unit
	local v = nn:Cross(u)
	local out = {}
	for i = 0, count do
		local th = i / count * math.pi * 2
		out[i + 1] = centre + u * (math.cos(th) * ra) + v * (math.sin(th) * rb)
	end
	return out
end

export type Rope = {
	setPath: (self: Rope, points: { Vector3 }) -> (),
	setVisible: (self: Rope, on: boolean) -> (),
	setThickness: (self: Rope, d: number) -> (),
	destroy: (self: Rope) -> (),
}

function RopeMesh.rope(parent: Instance, tier: number?): Rope
	local tpl, turn = copyPiece("Lasso_Rope", tier or 1)
	local colors = strandColors(tier or 1)
	local thick = THICK
	local folder = Instance.new("Folder")
	folder.Name = "LassoRope"
	folder.Parent = parent
	local pieces: { { BasePart } } = {}
	local visible = true

	local function piece(i: number): { BasePart }
		local p = pieces[i]
		if p then
			return p
		end
		local parts: { BasePart } = {}
		if tpl then
			local m = tpl:Clone()
			prep(m, folder)
			parts[1] = m
		else
			for s = 1, 3 do
				local strand = Instance.new("Part")
				strand.Shape = Enum.PartType.Cylinder
				strand.Material = Enum.Material.Fabric
				strand.Color = colors[s]
				strand.TopSurface = Enum.SurfaceType.Smooth
				strand.BottomSurface = Enum.SurfaceType.Smooth
				prep(strand, folder)
				parts[s] = strand
			end
		end
		pieces[i] = parts
		return parts
	end

	local self = {} :: Rope

	function self:setPath(points: { Vector3 })
		if #points < 2 then
			self:setVisible(false)
			return
		end
		local pts = resample(points)
		local fr = frames(pts)
		local moveParts: { BasePart } = {}
		local moveCFs: { CFrame } = {}
		local along = 0
		for i, cf in fr do
			local len = (pts[i + 1] - pts[i]).Magnitude
			local parts = piece(i)
			if tpl then
				local p = parts[1]
				-- A stretched piece keeps its twist pattern, so copies still meet.
				p.Size = turnedSize(turn, Vector3.new(thick, thick, len + 0.01))
				table.insert(moveParts, p)
				table.insert(moveCFs, cf * turn)
				p.Transparency = if visible then 0 else 1
			else
				local roll = along * LAY_TURNS
				for s, strand in parts do
					local th = roll + (s - 1) * math.pi * 2 / 3
					local off = Vector3.new(math.cos(th), math.sin(th), 0) * thick * 0.24
					strand.Size = Vector3.new(len + 0.03, thick * 0.55, thick * 0.55)
					table.insert(moveParts, strand)
					-- Cylinders run along X: turn them onto the rope's Z.
					table.insert(moveCFs, cf * CFrame.new(off) * CFrame.Angles(0, math.rad(90), 0))
					strand.Transparency = if visible then 0 else 1
				end
			end
			along += len
		end
		-- Hide pieces this path doesn't need.
		for i = #fr + 1, #pieces do
			for _, p in pieces[i] do
				p.Transparency = 1
			end
		end
		workspace:BulkMoveTo(moveParts, moveCFs, Enum.BulkMoveMode.FireCFrameChanged)
	end

	-- Thinner rope for a small animal (a chicken's noose is a few tenths of a stud).
	function self:setThickness(d: number)
		thick = d
	end

	function self:setVisible(on: boolean)
		visible = on
		for _, parts in pieces do
			for _, p in parts do
				p.Transparency = if on then 0 else 1
			end
		end
	end

	function self:destroy()
		folder:Destroy()
		table.clear(pieces)
	end

	return self
end

export type Loop = {
	place: (self: Loop, centre: Vector3, normal: Vector3, toward: Vector3, radius: number, minor: number?, major: Vector3?) -> Vector3,
	setVisible: (self: Loop, on: boolean) -> (),
	setThickness: (self: Loop, d: number) -> (),
	setRingOnly: (self: Loop, on: boolean) -> (),
	destroy: (self: Loop) -> (),
}

function RopeMesh.loop(parent: Instance, tier: number?): Loop
	local mesh, turn = copyPiece("Lasso_Loop", tier or 1)
	local ring: Rope? = nil
	local baseSize = Vector3.one
	if mesh then
		local s = turn:VectorToWorldSpace(mesh.Size)
		baseSize = Vector3.new(math.abs(s.X), math.abs(s.Y), math.abs(s.Z))
		prep(mesh, parent)
	else
		ring = RopeMesh.rope(parent, tier)
	end

	-- The ring drawn from rope pieces, round or oval; returns where the line
	-- leaves it (the point of the ring towards `fwd`).
	local function ringPath(r: Rope, centre: Vector3, n: Vector3, fwd: Vector3, radius: number, minor: number?, major: Vector3?): Vector3
		local count = math.clamp(math.floor(radius * 8), 16, 64)
		if minor and major and minor < radius * 0.98 then
			local u = major - n * major:Dot(n)
			if u.Magnitude > 1e-3 then
				u = u.Unit
				local v = n:Cross(u)
				r:setPath(RopeMesh.ellipse(centre, n, u, radius, minor, count))
				local th = math.atan2(fwd:Dot(v) / minor, fwd:Dot(u) / radius)
				return centre + u * (math.cos(th) * radius) + v * (math.sin(th) * minor)
			end
		end
		r:setPath(RopeMesh.circle(centre, n, radius, count))
		return centre + fwd * radius
	end

	local self = {} :: Loop
	local visible = true
	local thick = THICK

	-- The ring's rope (when it is drawn from rope pieces), like Rope:setThickness.
	function self:setThickness(d: number)
		thick = d
		if ring then
			ring:setThickness(d)
		end
	end
	local big = false -- drawn as a rope ring (past LOOP_MAX_SCALE)
	local ringOnly = false
	-- Always a rope ring (a noose that will outgrow the mesh), never a swap.
	function self:setRingOnly(on: boolean)
		ringOnly = on
	end

	-- The ring lies in the plane facing `normal`; its honda and tail point at
	-- `toward` (where the line goes). Returns the tail tip.
	-- With `minor` and `major` the ring is an oval (rope ring only; the mesh
	-- stays round): `radius` along `major`, `minor` across.
	function self:place(centre: Vector3, normal: Vector3, toward: Vector3, radius: number, minor: number?, major: Vector3?): Vector3
		local n = if normal.Magnitude > 1e-3 then normal.Unit else Vector3.yAxis
		local fwd = toward - centre
		fwd -= n * fwd:Dot(n)
		if fwd.Magnitude < 1e-3 then
			fwd = n:Cross(if math.abs(n.Y) > 0.9 then Vector3.xAxis else Vector3.yAxis)
		end
		fwd = fwd.Unit
		-- Ring frame: Y = normal, -Z (LookVector) = towards the line.
		local frame = CFrame.lookAt(centre, centre + fwd, n)
		local k = radius / LOOP_RADIUS
		local m = mesh
		big = ringOnly or k > LOOP_MAX_SCALE
		if m and big then
			m.Transparency = 1
			if not ring then
				local made = RopeMesh.rope(parent, tier)
				made:setThickness(thick)
				ring = made
			end
			local r = ring :: Rope
			r:setVisible(visible)
			return ringPath(r, centre, n, fwd, radius, minor, major)
		elseif m then
			m.Transparency = if visible then 0 else 1
			if ring then
				ring:setVisible(false)
			end
			local size = baseSize * k
			m.Size = turnedSize(turn, size)
			m.CFrame = frame * CFrame.new(0, 0, -LOOP_CENTRE_Z * size.Z) * turn
			return (frame :: CFrame) * (LOOP_TAIL * radius)
		end
		local r = ring :: Rope
		return ringPath(r, centre, n, fwd, radius, minor, major)
	end

	function self:setVisible(on: boolean)
		visible = on
		local useRing = big or ringOnly or mesh == nil
		if mesh then
			mesh.Transparency = if on and not useRing then 0 else 1
		end
		if ring then
			ring:setVisible(on and useRing)
		end
	end

	function self:destroy()
		if mesh then
			mesh:Destroy()
		end
		if ring then
			ring:destroy()
		end
	end

	return self
end

local COIL_RADIUS = 0.4

function RopeMesh.coil(tier: number?): Model
	local model = Instance.new("Model")
	model.Name = "LassoCoil"
	local grip = Instance.new("Part")
	grip.Name = "Grip"
	grip.Size = Vector3.one * 0.2
	grip.Transparency = 1
	local parts: { BasePart } = { grip }
	local mesh, turn = copyPiece("Lasso_Coil", tier or 1)
	if mesh then
		local s = turn:VectorToWorldSpace(mesh.Size)
		-- The binding at the top is what the fist closes on.
		mesh.CFrame = CFrame.new(0, 0.1 - math.abs(s.Y) / 2, 0) * turn
		table.insert(parts, mesh)
	else
		local colors = strandColors(tier or 1)
		for ring = 1, 3 do
			local x, r = (ring - 2) * 0.12, COIL_RADIUS - (ring % 2) * 0.03
			for i = 0, 11 do
				local a, b = i * math.pi / 6, (i + 1) * math.pi / 6
				table.insert(parts, Build.cylinderBetween(
					Vector3.new(x, math.cos(a) * r - COIL_RADIUS, math.sin(a) * r),
					Vector3.new(x, math.cos(b) * r - COIL_RADIUS, math.sin(b) * r),
					0.12,
					{ Name = "Rope", Color = colors[ring] }
				))
			end
		end
	end
	for _, p in parts do
		p.Anchored = false
		p.Massless = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		if p ~= grip then
			local weld = Instance.new("Weld")
			weld.Part0 = grip
			weld.Part1 = p
			weld.C0 = p.CFrame
			weld.Parent = p
		end
		p.Parent = model
	end
	model.PrimaryPart = grip
	return model
end

return RopeMesh
