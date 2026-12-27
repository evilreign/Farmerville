-- Fence drawing tool: click to start, click to end; the run is split into
-- sections of at most 8 studs (n = ceil(L / 8), each L / n long), exactly like
-- the server does. Ends snap to existing fence ends within 2 studs, to the side of
-- the barn (its walls close a pen like a fence does, see Shared/FarmPens) and to the grid; directions snap to 15 degree steps unless Shift is held.
--   local tool = FenceTool.new(ctx)
--     ctx = { itemId, plotCF, groundY, landSize: () -> number, snapStep: () -> number,
--             itemsFolder: () -> Instance?, barn: () -> Instance?, notify: (string, string) -> (),
--             count: (itemId) -> number, call: (name, payload) -> { ok, ... }   -- Net.call }
--   tool:update(hitPosition?, freeAngle)   every frame
--   tool:click()                           start / commit
--   tool:endChain()                        stop chaining (Esc / right-click)
--   tool:destroy()
--   FenceTool.ends(items, except?)         where the fences on a plot end
--   FenceTool.placeSection(opts)           where a section that is moved belongs, so that its
--                                          ends meet other fences, the barn or the grid
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Placement = require(script.Parent.Placement)
local Util = require(script.Parent.Parent.Util)
local Theme = require(script.Parent.Parent.UI.Theme)
local Bubble = require(script.Parent.Parent.UI.Bubble)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Models = require(Shared.Models)
local Progression = require(Shared.Config.Progression)
local BarnWalls = require(Shared.BarnWalls)
local FarmPens = require(Shared.FarmPens)

local FenceTool = {}
FenceTool.__index = FenceTool

local SECTION = Catalog.FENCE_SECTION_LENGTH
local END_SNAP = 2
local BARN_SNAP = 2.5
local DEPTH = 1.2 -- of a fence
local EDGE = 1.5 -- studs a moved section may stick out over the land and still be pulled in
local ANGLE_STEP = 15
local REBUILD_INTERVAL = 0.06

local function flat(v: Vector3, y: number): Vector3
	return Vector3.new(v.X, y, v.Z)
end

local LABEL_TEXT = Theme.Colors.text
local LABEL_BAD = Theme.Colors.coralDeep
local HEX_FAINT = Theme.hex(Theme.Colors.woodTextDim)
local HEX_BAD = Theme.hex(Theme.Colors.woodBad)

local function marker(color: Color3, size: number): Part
	local p = Instance.new("Part")
	p.Name = "FenceMarker"
	p.Shape = Enum.PartType.Ball
	p.Size = Vector3.new(size, size, size)
	p.Material = Enum.Material.Neon
	p.Color = color
	p.Transparency = 0.15
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	return p
end

function FenceTool.new(ctx: { [string]: any })
	local self = setmetatable({}, FenceTool)
	self.ctx = ctx
	self.itemId = ctx.itemId
	self.start = nil :: Vector3?
	self.finish = nil :: Vector3?
	self.cursorValid = false
	self.runValid = false
	self.sections = 0
	self.sectionLength = 0
	self.busy = false
	self.ends = {} :: { Vector3 }
	self.extraEnds = {} :: { Vector3 }
	self.endsDirty = true
	self.onBarn = false -- the cursor is on the barn's wall
	self.startOnBarn = false
	self.barnInWay = false
	self.lastEndsScan = 0
	self.preview = nil :: Model?
	self.previewKey = ""
	self.lastBuild = 0
	self.connections = {}

	local folder = Placement.clientFolder()
	self.startMarker = marker(Color3.fromRGB(255, 206, 100), 1.1)
	self.startMarker.Parent = nil
	self.cursorMarker = marker(Color3.fromRGB(255, 250, 235), 0.9)
	self.cursorMarker.Parent = folder

	-- floating length label
	local gui = Instance.new("BillboardGui")
	gui.Name = "FenceLabel"
	gui.Size = UDim2.fromOffset(480, 90)
	gui.StudsOffsetWorldSpace = Vector3.new(0, 4, 0)
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.MaxDistance = 600
	gui.Adornee = self.cursorMarker
	-- sits at the bottom of the (invisible) label area, as big as its text
	local bubble = Bubble.create({
		Name = "Length",
		richText = true,
		align = Enum.TextXAlignment.Center,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -4),
		Parent = gui,
	})
	gui.Parent = self.cursorMarker
	self.label = bubble.label
	self.setLabel = bubble.setText
	self.labelGui = gui

	local items = ctx.itemsFolder()
	if items then
		table.insert(self.connections, items.ChildAdded:Connect(function()
			self.endsDirty = true
		end))
		table.insert(self.connections, items.ChildRemoved:Connect(function()
			self.endsDirty = true
		end))
	end
	return self
end

function FenceTool:setItem(itemId: string)
	self.itemId = itemId
	self.previewKey = ""
end

function FenceTool:height(): number
	local item = Catalog.get(self.itemId)
	local stats = item and item.stats :: any
	return if stats and stats.height then stats.height else 5
end

function FenceTool.ends(items: Instance, except: Instance?): { Vector3 }
	local ends = {}
	for _, child in items:GetChildren() do
		local len = child:GetAttribute("FenceLength")
		if child ~= except and child:IsA("Model") and type(len) == "number" then
			local pivot = child:GetPivot()
			table.insert(ends, (pivot * CFrame.new(len / 2, 0, 0)).Position)
			table.insert(ends, (pivot * CFrame.new(-len / 2, 0, 0)).Position)
		end
	end
	return ends
end

-- Collects the end points of every fence section on the plot.
function FenceTool:scanEnds()
	local now = os.clock()
	if not self.endsDirty and now - self.lastEndsScan < 1 then
		return
	end
	self.endsDirty = false
	self.lastEndsScan = now
	local ends = {}
	local items = self.ctx.itemsFolder()
	if items then
		ends = FenceTool.ends(items)
	end
	for _, p in self.extraEnds do
		table.insert(ends, p)
	end
	self.ends = ends
end

-- Ground height under a point: the surface found by a downward probe (the
-- plot pad, terrain, a barn floor), ignoring other placed items so fences
-- never perch on decorations. Falls back to the plot's build height.
local function groundAt(p: Vector3, groundY: number, items: Instance?): number
	local y = Placement.surfaceYAt(p.X, p.Z, groundY + 6, if items then { items } else nil)
	if not y or math.abs(y - groundY) > 6 then
		return groundY
	end
	return y
end

function FenceTool:groundAt(p: Vector3): number
	return groundAt(p, self.ctx.groundY, self.ctx.itemsFolder())
end

function FenceTool:nearestEnd(point: Vector3): Vector3?
	local best, bestDist = nil, END_SNAP * END_SNAP
	for _, e in self.ends do
		local dx, dz = e.X - point.X, e.Z - point.Z
		local d = dx * dx + dz * dz
		if d <= bestDist then
			best, bestDist = e, d
		end
	end
	if self.start then
		-- also allow closing onto the start of the current chain
		local s = self.chainStart
		if s then
			local dx, dz = s.X - point.X, s.Z - point.Z
			if dx * dx + dz * dz <= bestDist then
				best = s
			end
		end
	end
	return best
end

-- The spot on the side of the barn to end a fence at, when `point` is close to it.
-- `start` is the fence's other end, to come in straight. A fence inside the barn ends on
-- the inner side of its walls.
local function wallSpot(barn: Instance?, point: Vector3, start: Vector3?): Vector3?
	local tier = barn and Progression.BARN_TIERS[barn:GetAttribute("BarnTier")]
	if not barn or not tier then
		return nil
	end
	-- Measured from the barn itself, which stands straight in its own space.
	local pivot = barn:GetPivot()
	local function flatIn(p: Vector3): Vector2
		local rel = pivot:PointToObjectSpace(p)
		return Vector2.new(rel.X, rel.Z)
	end
	local own = { x = 0, z = 0, yaw = 0 }
	local at = flatIn(point)
	local spot
	if BarnWalls.inside(own, tier, flatIn(start or point)) then
		spot = BarnWalls.nearestInside(own, tier, at)
		if (spot - at).Magnitude > BARN_SNAP then
			spot = nil
		end
	else
		spot = FarmPens.snap(own, tier, at, BARN_SNAP, if start then flatIn(start) else nil)
	end
	return if spot then flat(pivot:PointToWorldSpace(Vector3.new(spot.X, 0, spot.Y)), point.Y) else nil
end

function FenceTool:barnWall(point: Vector3, start: Vector3?): Vector3?
	return wallSpot(self.ctx.barn(), point, start)
end

-- Is the barn in the way of the fence from the start to `point`? If so, also the spot on
-- its wall where the fence can end, unless that is right at the start.
function FenceTool:barnBetween(point: Vector3): (boolean, Vector3?)
	local plotCF: CFrame = self.ctx.plotCF
	local barn, tier = Placement.barnOn(self.ctx.barn(), plotCF)
	if not barn then
		return false, nil
	end
	local function on(p: Vector3): Vector2
		local rel = plotCF:PointToObjectSpace(p)
		return Vector2.new(rel.X, rel.Z)
	end
	local a, b = on(self.start), on(point)
	if not BarnWalls.blocksRun(barn, tier, a, b) then
		return false, nil
	end
	local stop = BarnWalls.stop(barn, tier, a, b)
	local world = flat(plotCF:PointToWorldSpace(Vector3.new(stop.X, 0, stop.Y)), point.Y)
	local wall = self:barnWall(world, nil) or world -- beside a doorway, not in front of it
	if (on(wall) - a).Magnitude < 1 or BarnWalls.blocksRun(barn, tier, a, on(wall)) then
		return true, nil
	end
	return true, wall
end

-- opts: point (its middle, where it is aimed), yaw (degrees), length, ends (FenceTool.ends of
-- the others), barn, items, step, reach (studs to another fence's end), plotCF, landSize, groundY
function FenceTool.placeSection(opts: { [string]: any }): Vector3
	local plotCF: CFrame, groundY: number = opts.plotCF, opts.groundY
	local point = flat(opts.point, groundY)
	local half = Placement.makeCFrame(Vector3.zero, opts.yaw, plotCF).RightVector * (opts.length / 2)
	local tips = { point + half, point - half }

	local by: Vector3? = nil
	local least: number = opts.reach
	for _, tip in tips do
		for _, e in opts.ends do
			local gap = flat(e, groundY) - tip
			if gap.Magnitude <= least then
				by, least = gap, gap.Magnitude
			end
		end
	end
	if not by then
		for i, tip in tips do
			local wall = wallSpot(opts.barn, tip, tips[3 - i])
			if wall and (not by or (wall - tip).Magnitude < by.Magnitude) then
				by = wall - tip
			end
		end
	end
	if not by then
		-- An end goes on the grid, not the middle: a section isn't always 8 studs long.
		for _, tip in tips do
			local gap = flat(Placement.snapPoint(tip, opts.step, plotCF), groundY) - tip
			if not by or gap.Magnitude < by.Magnitude - 1e-3 then
				by = gap
			end
		end
	end
	point += by :: Vector3

	-- At the edge of the land it stands just inside it, as a new fence does.
	local rel, along = plotCF:PointToObjectSpace(point), plotCF:VectorToObjectSpace(half)
	local function inside(at: number, reach: number): number
		local limit = opts.landSize / 2 - reach
		local over = math.abs(at) - limit
		return if over > 0 and over <= EDGE then math.sign(at) * limit else at
	end
	local thick = DEPTH / opts.length -- half its depth, per stud of half its length
	local x = inside(rel.X, math.abs(along.X) + math.abs(along.Z) * thick)
	local z = inside(rel.Z, math.abs(along.Z) + math.abs(along.X) * thick)
	point = plotCF:PointToWorldSpace(Vector3.new(x, rel.Y, z))
	return flat(point, groundAt(point, groundY, opts.items))
end

function FenceTool:clearPreview()
	if self.preview then
		self.preview:Destroy()
		self.preview = nil
	end
	self.previewKey = ""
end

function FenceTool:buildPreview(n: number, len: number)
	self:clearPreview()
	local model = Instance.new("Model")
	model.Name = "FencePreview"
	local ok, first = pcall(Models.buildFence, self.itemId, len)
	if not ok or not first then
		return
	end
	-- ghost styling on the first section, then clone it
	for _, d in first:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
			if d.Name == "Root" then
				d.Transparency = 1
			elseif d.Transparency < 1 then
				d.Transparency = 0.35 + d.Transparency * 0.65
			end
		elseif d:IsA("Light") or d:IsA("ParticleEmitter") or d:IsA("Beam") or d:IsA("Sparkles") then
			d:Destroy()
		end
	end
	first.Name = "Section1"
	first.Parent = model
	for i = 2, n do
		local c = first:Clone()
		c.Name = "Section" .. i
		c.Parent = model
	end
	local highlight = Instance.new("Highlight")
	highlight.FillTransparency = 0.8
	highlight.OutlineTransparency = 0.1
	highlight.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	highlight.Adornee = model
	highlight.Parent = model
	model.Parent = Placement.clientFolder()
	self.preview = model
end

function FenceTool:update(hit: Vector3?, freeAngle: boolean)
	local ctx = self.ctx
	local groundY: number = ctx.groundY
	self:scanEnds()
	if not hit then
		self.cursorMarker.Transparency = 1
		self.labelGui.Enabled = false
		self.finish = nil
		return
	end
	self.cursorMarker.Transparency = 0.15
	local raw = flat(hit, groundY)
	local snappedEnd = self:nearestEnd(raw)
	local point: Vector3
	self.onBarn = false
	if snappedEnd then
		point = flat(snappedEnd, groundY)
	else
		local step = if freeAngle then 0.25 else ctx.snapStep()
		point = Placement.snapPoint(raw, step, ctx.plotCF)
		point = flat(point, groundY)
		if self.start and not freeAngle then
			-- angle snap relative to the plot axes
			local rot = Placement.plotRotation(ctx.plotCF)
			local rel = rot:VectorToObjectSpace(point - self.start)
			local length = Vector2.new(rel.X, rel.Z).Magnitude
			if length > 0.01 then
				local angle = math.atan2(rel.Z, rel.X)
				local stepRad = math.rad(ANGLE_STEP)
				angle = math.floor(angle / stepRad + 0.5) * stepRad
				local s = math.max(step, 0.25)
				length = math.max(s, math.floor(length / s + 0.5) * s)
				local dir = rot:VectorToWorldSpace(Vector3.new(math.cos(angle), 0, math.sin(angle)))
				point = flat(self.start + dir * length, groundY)
			end
		end
		-- Near the barn it ends on its wall, coming in at the same angle.
		local straight = if (flat(point, 0) - flat(raw, 0)).Magnitude < 4 then point else raw
		local wall = self:barnWall(raw, nil) and (self:barnWall(straight, self.start) or self:barnWall(raw, nil))
		if wall then
			point = wall
			self.onBarn = true
		end
	end
	self.barnInWay = false
	if self.start then
		-- It goes no further than the first wall of the barn.
		local blocked, wall = self:barnBetween(point)
		if wall then
			point, snappedEnd = wall, nil
			self.onBarn = true
		else
			self.barnInWay = blocked
		end
	end
	point = flat(point, self:groundAt(point))
	self.finish = point
	self.cursorMarker.CFrame = CFrame.new(point + Vector3.new(0, 0.4, 0))
	self.cursorMarker.Color = if snappedEnd or self.onBarn then Color3.fromRGB(110, 200, 250) else Color3.fromRGB(255, 252, 240)

	local landSize = ctx.landSize()
	local plotCF = ctx.plotCF
	local inside = Placement.isValid(CFrame.new(point), Vector3.new(0.1, 1, 0.1), plotCF, landSize, groundY)
	self.cursorValid = inside

	if not self.start then
		self:clearPreview()
		self.labelGui.Enabled = true
		self.label.TextColor3 = if inside then LABEL_TEXT else LABEL_BAD
		local owned = self.ctx.count(self.itemId)
		self.setLabel(
			if inside
				then string.format("Click to start a fence  <font color=\"%s\">(own %d)</font>", HEX_FAINT, owned)
				else "Start inside your land"
		)
		self.sections = 0
		return
	end

	local delta = point - self.start
	local length = Vector2.new(delta.X, delta.Z).Magnitude
	if length < 1 then
		self:clearPreview()
		self.sections = 0
		self.runValid = false
		self.labelGui.Enabled = true
		self.label.TextColor3 = LABEL_TEXT
		self.setLabel("Move to draw the fence")
		return
	end
	local n = math.ceil(length / SECTION - 1e-3)
	local len = length / n
	self.sections = n
	self.sectionLength = len
	local dir = Vector3.new(delta.X, 0, delta.Z).Unit
	local height = self:height()

	local valid = not self.barnInWay
	local cfs = {}
	for i = 1, n do
		local center = self.start + dir * (len * (i - 0.5))
		-- each section's base sits on the ground under its middle
		local cf = CFrame.fromMatrix(flat(center, self:groundAt(center)), dir, Vector3.yAxis)
		cfs[i] = cf
		if not Placement.isValid(cf, Vector3.new(len, height, 1.2), plotCF, landSize, groundY) then
			valid = false
		end
	end
	local owned = self.ctx.count(self.itemId)
	local enough = owned >= n
	self.runValid = valid

	local key = string.format("%s|%d|%d", self.itemId, n, math.floor(len * 50 + 0.5))
	local now = os.clock()
	if key ~= self.previewKey and (now - self.lastBuild >= REBUILD_INTERVAL or not self.preview) then
		self.lastBuild = now
		self:buildPreview(n, len)
		self.previewKey = key
	end
	local preview = self.preview
	if preview then
		for i = 1, n do
			local section = preview:FindFirstChild("Section" .. i) :: Model?
			if section then
				section:PivotTo(cfs[i])
			end
		end
		local highlight = preview:FindFirstChildOfClass("Highlight")
		Placement.setGhostValid(highlight, valid and enough)
	end

	self.labelGui.Enabled = true
	local good = valid and enough
	self.label.TextColor3 = if good then LABEL_TEXT else LABEL_BAD
	local status = if self.barnInWay
		then string.format("  <font color=\"%s\">the barn is in the way</font>", HEX_BAD)
		elseif not valid then string.format("  <font color=\"%s\">outside your land</font>", HEX_BAD) elseif not enough then string.format("  <font color=\"%s\">need more</font>", HEX_BAD) else ""
	self.setLabel(string.format("%s studs  ·  %d section%s  ·  own %d%s", Util.round1(length), n, if n == 1 then "" else "s", owned, status))
end

function FenceTool:click()
	if self.busy then
		return
	end
	local point = self.finish
	if not point then
		return
	end
	local notify = self.ctx.notify
	if not self.start then
		if not self.cursorValid then
			notify("Start the fence inside your unlocked land.", "error")
			return
		end
		self.start = point
		self.chainStart = point
		self.startOnBarn = self.onBarn
		self.startMarker.CFrame = CFrame.new(point + Vector3.new(0, 0.4, 0))
		self.startMarker.Parent = Placement.clientFolder()
		return
	end
	if self.sections < 1 then
		return
	end
	if not self.runValid then
		notify(if self.barnInWay then BarnWalls.MESSAGE else "That fence would go outside your land.", "error")
		return
	end
	local owned = self.ctx.count(self.itemId)
	if owned < self.sections then
		local item = Catalog.get(self.itemId)
		notify(string.format("You need %d sections of %s but have %d. Buy more at Fenwick's Fencing.", self.sections, if item then item.name else "fence", owned), "error")
		return
	end
	self.busy = true
	local a, b = self.start :: Vector3, point
	local endsOnBarn = self.onBarn
	-- Send the ground height each previewed section stands on, so the server
	-- places the fence exactly where the ghost was.
	local ys = {}
	local delta = b - a
	local length = Vector2.new(delta.X, delta.Z).Magnitude
	if length >= 1 then
		local n = math.ceil(length / SECTION - 1e-3)
		local dir = Vector3.new(delta.X, 0, delta.Z).Unit
		for i = 1, n do
			ys[i] = self:groundAt(a + dir * (length / n * (i - 0.5)))
		end
	end
	local result = self.ctx.call("PlaceFence", { itemId = self.itemId, a = a, b = b, ys = ys })
	self.busy = false
	if result.ok then
		-- remember the new ends right away so the next run snaps before replication
		table.insert(self.extraEnds, a)
		table.insert(self.extraEnds, b)
		self.endsDirty = true
		self:clearPreview()
		local closed = self.chainStart and (Vector2.new(b.X - self.chainStart.X, b.Z - self.chainStart.Z).Magnitude < 0.05)
		if result.joinedBarn then
			self:endChain()
			notify("Pen joined to your barn! Its gate is open now, and they share their space.", "success")
		elseif closed or (endsOnBarn and self.startOnBarn) then
			-- the pen is closed: stop chaining
			self:endChain()
			notify("Pen closed! Walk up to its gate to open it.", "success")
		else
			self.start = b
			self.startMarker.CFrame = CFrame.new(b + Vector3.new(0, 0.4, 0))
		end
	end
end

function FenceTool:endChain()
	self.start = nil
	self.chainStart = nil
	self.startOnBarn = false
	self.startMarker.Parent = nil
	self:clearPreview()
end

function FenceTool:hasStart(): boolean
	return self.start ~= nil
end

function FenceTool:destroy()
	for _, c in self.connections do
		c:Disconnect()
	end
	self.connections = {}
	self:clearPreview()
	self.startMarker:Destroy()
	self.cursorMarker:Destroy()
end

return FenceTool
