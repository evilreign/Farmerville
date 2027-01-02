-- WorldBuilder: builds (or bakes) the whole Farmerville starting world.
--
--   WorldBuilder.build(opts?)  -> builds everything into workspace.World
--   WorldBuilder.bake()        -> Studio Edit mode, from the Command Bar. Use
--      the Fresh runner so Studio's module cache can't run old code:
--        require(game.ServerScriptService.Server.Fresh).bake()
--      Clears any old baked world and the terrain, builds everything, marks
--      workspace.World as Baked, then reminds you to save the place. What was
--      changed by hand comes back (MapEdits.luau, docs/MAP_EDITING.md).
--   WorldBuilder.handEdits()   -> says what was changed by hand
--   WorldBuilder.takeLiveEdits() -> puts what admins changed in the game itself into this map
--   WorldBuilder.forgetHandEdits() -> the next bake is as the code has it
--   WorldBuilder.clear()       -> removes the baked world (and, by default, the terrain)
--   WorldBuilder.isBaked()     -> true if workspace.World is a baked world
--   WorldBuilder.snapToGround() -> Studio command bar: re-seats every object in
--      an already-baked world (including ones you moved by hand) on the real
--      terrain surface and prints how many moved:
--        require(game.ServerScriptService.Server.Fresh).snapToGround()
--
--   WorldBuilder.keepOwnWorlds() -> on a server in a world's own place: takes the others out
--
-- Hierarchy produced (containers are Folders, every object is a Model directly
-- inside a Folder, so each tree, lamp, building, bench, signpost or stall can be
-- clicked and moved on its own in Studio):
--
--   workspace.World (Folder, attributes Baked/BakedAt when baked)
--     Nature   (Folder: Trees, Bushes, Flowers, Grass, Rocks, Boundary)
--     Village  (Folder of Folders of object Models)
--     Market   (Folder of Folders of object Models)
--     Portal   (Folder: the portal and ticket booth of every world)
--     Training (Folder: the bull yard and the race track; World/Training.luau)
--     World1   (Folder: the hub and meadow valley, 5000 studs east; World/World1.luau)
--     World2   (Folder: the cave of Agartha, 10,000 studs east; World/World2)
--     Spawn    (Folder: SpawnPlaza Model with the SpawnLocation)
--
-- After building, a structure pass is the safety net: any Model that only
-- groups other objects becomes a Folder (same name, attributes, tags and
-- children). Builders can mark a Model explicitly with the attribute
-- FV_Container = true (always a Folder) or FV_Object = true (never split).
-- Loose parts left in a converted group are gathered into one Model per
-- cluster of touching parts (a bench made of loose planks stays one bench).
-- NPC rigs (Humanoid), models with a PrimaryPart, imported assets and FV_Spin /
-- FV_Bob sub-models are never split.
--
-- Plots are NOT part of the world: PlotService builds them at runtime.

local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local Style = require(Shared.Util.Style)
local Ground = require(Shared.Util.Ground)
local Places = require(Shared.Config.Places)
local WorldLayout = require(Shared.Config.WorldLayout)
local Worlds = require(Shared.Config.Worlds)
local MapEdits = require(script.Parent.MapEdits)

local WorldBuilder = {}

-- Bumped with every world change, so the bake summary shows which code ran.
WorldBuilder.VERSION = "2026-12-29 r29 (seven farms, open views between them)"

WorldBuilder.WORLD_NAME = "World"
-- Built in this order. Nature goes before Village (Village avoids trees/rocks).
WorldBuilder.ORDER = { "Atmosphere", "Terrain", "Nature", "Village", "Market", "World1", "World2", "Portal", "TradingPost", "Training" }
-- Where each builder's output ends up inside World.
-- (Terrain writes voxels into workspace.Terrain and has no container.)
local CONTAINER_OF = {
	Nature = "Nature",
	Village = "Village",
	Market = "Market",
	Portal = "Portal",
	TradingPost = "TradingPost",
	World1 = "World1",
	World2 = "World2",
	Training = "Training",
}

-- The folders in World that the code makes.
local OWN: { [string]: boolean } = { Spawn = true, Misc = true }
for _, name in CONTAINER_OF do
	OWN[name] = true
end

-- Group names builders commonly use for containers (always Folders).
WorldBuilder.CONTAINER_NAMES = {
	Nature = true, Village = true, Market = true, Portal = true, TradingPost = true, Training = true, Spawn = true,
	Trees = true, Bushes = true, Flowers = true, Grass = true, Rocks = true, Boulders = true,
	GrassTufts = true, Boundary = true,
	PathEdging = true, Lamps = true, Signposts = true, PlotGates = true,
	Fences = true, Buildings = true, Footpaths = true, Props = true, PathPlants = true,
	Bunting = true, Stalls = true, NPCs = true, ShopSpots = true, Square = true,
	Decorations = true, Decor = true, Plants = true, Benches = true,
}

local function log(msg: string)
	print("[Farmerville] " .. msg)
end

local function timed(label: string, fn: () -> ()): boolean
	local t0 = os.clock()
	local ok, err = pcall(fn)
	if ok then
		log(string.format("%s built in %.2fs", label, os.clock() - t0))
	else
		warn(string.format("[Farmerville] %s failed after %.2fs: %s", label, os.clock() - t0, tostring(err)))
	end
	return ok
end

local function worldModules(): Instance?
	return script.Parent:FindFirstChild("World")
end

-------------------------------------------------------------------------------
-- Spawn: an invisible round SpawnLocation on the market lane, its top flush
-- with the ground. (It used to be a stone pad with rim stones and an inlaid
-- sun; the owner asked for that to go.)
-------------------------------------------------------------------------------
function WorldBuilder.buildSpawn(parent: Instance, at: CFrame?): Model
	local spawnCF = at or WorldLayout.SPAWN_CFRAME
	local pos = spawnCF.Position
	local look = spawnCF.LookVector
	local facing = Vector3.new(look.X, 0, look.Z)
	if facing.Magnitude < 1e-3 then
		facing = Vector3.new(0, 0, -1)
	end
	local groundY = if at then at.Position.Y else WorldLayout.GROUND_Y
	local centre = Vector3.new(pos.X, groundY, pos.Z)
	local base = CFrame.lookAt(centre, centre + facing.Unit)

	local STONE_LIGHT = Color3.fromRGB(232, 224, 204)

	local model = Build.model("SpawnPlaza")
	local PAD_THICK = 0.4
	local spawn = Instance.new("SpawnLocation")
	spawn.Name = "SpawnLocation"
	spawn.Shape = Enum.PartType.Cylinder
	spawn.Size = Vector3.new(PAD_THICK, 12, 12)
	-- Cylinder axis is its X; turn it upright. Top surface exactly at ground level.
	spawn.CFrame = base * CFrame.new(0, -PAD_THICK / 2, 0) * CFrame.Angles(0, 0, math.rad(90))
	spawn.Anchored = true
	spawn.CanTouch = true -- SpawnLocations need touch to work
	-- Invisible: the stone pad with its inlaid sun was removed at the owner's
	-- request. Players still spawn here, on the plain ground.
	spawn.Transparency = 1
	spawn.CastShadow = false
	spawn.Material = Enum.Material.Limestone
	spawn.Color = STONE_LIGHT
	spawn.TopSurface = Enum.SurfaceType.Smooth
	spawn.BottomSurface = Enum.SurfaceType.Smooth
	spawn.Neutral = true
	spawn.Duration = 0
	spawn.AllowTeamChangeOnTouch = false
	spawn.Enabled = true
	for _, child in spawn:GetChildren() do
		if child:IsA("Decal") then
			child:Destroy()
		end
	end
	spawn.Parent = model

	model.WorldPivot = base
	model.Parent = parent
	return model
end

-------------------------------------------------------------------------------
-- Structure pass
-------------------------------------------------------------------------------
local function horizontalSpan(minV: Vector3, maxV: Vector3): number
	return math.max(maxV.X - minV.X, maxV.Z - minV.Z)
end

-- World-space AABB of a part (rotation aware).
local function partAABB(p: BasePart): (Vector3, Vector3)
	local cf = p.CFrame
	local s = p.Size / 2
	local r, u, l = cf.RightVector, cf.UpVector, cf.LookVector
	local hx = math.abs(r.X) * s.X + math.abs(u.X) * s.Y + math.abs(l.X) * s.Z
	local hy = math.abs(r.Y) * s.X + math.abs(u.Y) * s.Y + math.abs(l.Y) * s.Z
	local hz = math.abs(r.Z) * s.X + math.abs(u.Z) * s.Y + math.abs(l.Z) * s.Z
	local h = Vector3.new(hx, hy, hz)
	return cf.Position - h, cf.Position + h
end

-- AABB of all parts under an instance (and itself). nil if no parts.
local function instAABB(inst: Instance): (Vector3?, Vector3?)
	local minV: Vector3?, maxV: Vector3? = nil, nil
	local function add(p: BasePart)
		local a, b = partAABB(p)
		minV = if minV then minV:Min(a) else a
		maxV = if maxV then maxV:Max(b) else b
	end
	if inst:IsA("BasePart") then
		add(inst)
	end
	for _, d in inst:GetDescendants() do
		if d:IsA("BasePart") then
			add(d)
		end
	end
	return minV, maxV
end

local function isTaggedAnimated(m: Instance): boolean
	return m:HasTag("FV_Spin") or m:HasTag("FV_Bob")
end

-- Decides whether a Model is a pure grouping container (true) or an object.
local classifyCache: { [Instance]: boolean } = {}
local function isContainer(m: Model): boolean
	local cached = classifyCache[m]
	if cached ~= nil then
		return cached
	end
	local result: boolean
	if m:GetAttribute("FV_Container") == true then
		result = true
	elseif m:GetAttribute("FV_Object") == true or m:GetAttribute("AssetName") ~= nil or m:GetAttribute("ItemId") ~= nil then
		result = false
	elseif m:FindFirstChildOfClass("Humanoid") or m:FindFirstChildOfClass("AnimationController") or isTaggedAnimated(m) then
		result = false
	elseif m:FindFirstChildOfClass("Folder") and not m:FindFirstChildWhichIsA("BasePart") then
		-- Groups Folders and no parts of its own: a container.
		result = true
	elseif m.PrimaryPart then
		result = false
	elseif WorldBuilder.CONTAINER_NAMES[m.Name] then
		result = true
	else
		result = false
		local children = m:GetChildren()
		local physical = 0
		local largest = 0
		local childContainer = false
		for _, c in children do
			if c:IsA("Model") then
				physical += 1
				if isContainer(c) then
					childContainer = true
				end
				local a, b = instAABB(c)
				if a and b then
					largest = math.max(largest, horizontalSpan(a, b))
				end
			elseif c:IsA("BasePart") then
				physical += 1
				local a, b = partAABB(c)
				largest = math.max(largest, horizontalSpan(a, b))
			end
		end
		if childContainer then
			result = true
		elseif physical >= 2 then
			-- Scattered group: spread far wider than any one of its pieces.
			local a, b = instAABB(m)
			if a and b then
				local span = horizontalSpan(a, b)
				result = span >= 60 and largest * 3 < span
			end
		end
	end
	classifyCache[m] = result
	return result
end

-- Gathers loose parts directly inside `folder` into one Model per cluster of
-- touching parts. Invisible parts and very large parts (floors, walls) are
-- never merged. Returns the number of Models made.
local function clusterLooseParts(folder: Instance): number
	local parts: { BasePart } = {}
	for _, c in folder:GetChildren() do
		if c:IsA("BasePart") and c.Transparency < 1 and not c:IsA("SpawnLocation") then
			local a, b = partAABB(c)
			if horizontalSpan(a, b) <= 40 then
				table.insert(parts, c)
			end
		end
	end
	if #parts < 2 then
		return 0
	end
	local parent: { number } = {}
	local function find(i: number): number
		while parent[i] ~= i do
			parent[i] = parent[parent[i]]
			i = parent[i]
		end
		return i
	end
	local mins: { Vector3 }, maxs: { Vector3 } = {}, {}
	local CELL = 8
	local grid: { [number]: { number } } = {}
	local PAD = 0.05
	for i, p in parts do
		parent[i] = i
		local a, b = partAABB(p)
		mins[i] = a - Vector3.one * PAD
		maxs[i] = b + Vector3.one * PAD
	end
	local function key(ix: number, iz: number): number
		return (ix + 32768) * 65536 + (iz + 32768)
	end
	for i = 1, #parts do
		local a, b = mins[i], maxs[i]
		local seen: { [number]: boolean } = {}
		for ix = math.floor(a.X / CELL), math.floor(b.X / CELL) do
			for iz = math.floor(a.Z / CELL), math.floor(b.Z / CELL) do
				local k = key(ix, iz)
				local bucket = grid[k]
				if bucket then
					for _, j in bucket do
						if not seen[j] then
							seen[j] = true
							local c, d = mins[j], maxs[j]
							if a.X <= d.X and b.X >= c.X and a.Y <= d.Y and b.Y >= c.Y and a.Z <= d.Z and b.Z >= c.Z then
								local ri, rj = find(i), find(j)
								if ri ~= rj then
									parent[ri] = rj
								end
							end
						end
					end
					table.insert(bucket, i)
				else
					grid[k] = { i }
				end
			end
		end
	end
	local groups: { [number]: { number } } = {}
	for i = 1, #parts do
		local r = find(i)
		local g = groups[r]
		if not g then
			g = {}
			groups[r] = g
		end
		table.insert(g, i)
	end
	local made = 0
	for _, g in groups do
		if #g >= 2 then
			local biggest, bigVol = parts[g[1]], -1
			local lo, hi = mins[g[1]], maxs[g[1]]
			for _, i in g do
				local p = parts[i]
				local vol = p.Size.X * p.Size.Y * p.Size.Z
				if vol > bigVol then
					biggest, bigVol = p, vol
				end
				lo, hi = lo:Min(mins[i]), hi:Max(maxs[i])
			end
			local model = Instance.new("Model")
			local name = biggest.Name
			if name == "Part" or name == "" then
				-- Generic part names: call it after its group ("Fences" -> "Fence").
				name = string.gsub(folder.Name, "s$", "")
			end
			model.Name = name
			model:SetAttribute("FV_Object", true) -- a cluster is never split again
			for _, i in g do
				parts[i].Parent = model
			end
			local c = (lo + hi) / 2
			model.WorldPivot = CFrame.new(c.X, lo.Y + PAD, c.Z)
			model.Parent = folder
			made += 1
		end
	end
	return made
end

local function toFolder(m: Model): Folder
	local f = Instance.new("Folder")
	f.Name = m.Name
	for k, v in m:GetAttributes() do
		f:SetAttribute(k, v)
	end
	for _, tag in m:GetTags() do
		f:AddTag(tag)
	end
	for _, c in m:GetChildren() do
		c.Parent = f
	end
	f.Parent = m.Parent
	m:Destroy()
	return f
end

export type StructureStats = { folders: number, objects: number, converted: number, clustered: number, looseParts: number }

-- Walks a container (Folder) and enforces the hierarchy below it.
local function enforce(container: Instance, stats: StructureStats)
	local hadLoose = false
	for _, c in container:GetChildren() do
		if c:IsA("Model") then
			if isContainer(c) then
				local f = toFolder(c)
				stats.converted += 1
				-- Parts that were loose in a grouping Model get clustered.
				stats.clustered += clusterLooseParts(f)
				enforce(f, stats)
			else
				stats.objects += 1
			end
		elseif c:IsA("Folder") then
			enforce(c, stats)
		elseif c:IsA("BasePart") then
			hadLoose = true
		end
	end
	if container:IsA("Folder") then
		stats.folders += 1
	end
	if hadLoose then
		for _, c in container:GetChildren() do
			if c:IsA("BasePart") then
				stats.looseParts += 1
			end
		end
	end
	Build.throttle(50)
end

-- Ensures every direct child of `world` is a Folder and every object is a
-- Model directly inside a Folder. Returns counts.
function WorldBuilder.structure(world: Instance): StructureStats
	table.clear(classifyCache)
	local stats: StructureStats = { folders = 0, objects = 0, converted = 0, clustered = 0, looseParts = 0 }
	for _, c in world:GetChildren() do
		if c:IsA("Model") and not c:FindFirstChildOfClass("Humanoid") then
			-- Top level children are always containers.
			local f = toFolder(c)
			stats.converted += 1
			stats.clustered += clusterLooseParts(f)
		end
	end
	-- Loose top-level parts or object models go into a Misc folder.
	local misc: Folder? = nil
	for _, c in world:GetChildren() do
		if c:IsA("BasePart") or c:IsA("Model") then
			if not misc then
				misc = Build.folder("Misc", world)
			end
			c.Parent = misc
		end
	end
	enforce(world, stats)
	table.clear(classifyCache)
	return stats
end

-------------------------------------------------------------------------------
-- Ground snapping (safety net, see Shared/Util/Ground.luau)
--
-- Builders place things on the analytic height field (Terrain.groundHeightAt).
-- After the terrain is written, every object's bounding-box bottom is moved
-- onto the surface the engine really built (a downward raycast against
-- Terrain only). Each object keeps its designed relation to the ground: the
-- offset "bottom minus analytic ground" (rocks and plinths are sunk a little,
-- an NPC stands on a deck) is stored once in the attribute FV_GroundOffset and
-- reused by later snaps, so a re-snap after hand edits keeps those sinks.
-- Things that rest on other objects or hang in the air (offset above 0.6
-- studs) are left alone, as are the boundary wall and the shop spots.
-------------------------------------------------------------------------------
-- The market stands on its own flat brick floor part, so it isn't snapped to
-- the terrain (that would sink everything into the floor). World 1 stands its
-- own things on its own terrain.
WorldBuilder.NO_SNAP_FOLDERS = { Boundary = true, ShopSpots = true, Market = true, World1 = true, World2 = true }
local REST_LIMIT = 0.6 -- an object whose bottom is more than this above the ground rests on something else

-- Analytic ground: the Terrain module's height field plus the Village's own
-- mounds (the windmill rise). Falls back to WorldLayout.GROUND_Y.
local function analyticGround(): (number, number) -> number
	local modules = worldModules()
	local terrainFn: any = nil
	local villageFn: any = nil
	if modules then
		local t = modules:FindFirstChild("Terrain")
		if t then
			local ok, mod = pcall(require, t)
			if ok and type(mod) == "table" and type((mod :: any).groundHeightAt) == "function" then
				terrainFn = (mod :: any).groundHeightAt
			end
		end
		local v = modules:FindFirstChild("Village")
		if v then
			local ok, mod = pcall(require, v)
			if ok and type(mod) == "table" and type((mod :: any).groundAt) == "function" then
				villageFn = (mod :: any).groundAt
			end
		end
	end
	return function(x: number, z: number): number
		local fn = villageFn or terrainFn
		if fn then
			local ok, h = pcall(fn, x, z)
			if ok and type(h) == "number" and h == h then
				return h
			end
		end
		return WorldLayout.GROUND_Y
	end
end

-- How far below the ground an object may intentionally sit.
local function maxSink(obj: Instance, folderName: string, height: number): number
	local category = obj:GetAttribute("AssetCategory")
	if category == "Rocks" then
		return math.max(0.6, height * 0.35)
	elseif folderName == "Buildings" or obj:GetAttribute("FV_Building") == true then
		return 2.5 -- stone plinths reach a little into the ground
	end
	return REST_LIMIT
end

export type SnapStats = { checked: number, moved: number, resting: number, missed: number, maxDelta: number }

function WorldBuilder.snapToGround(world: Instance?, opts: { quiet: boolean? }?): SnapStats
	local o = opts or {}
	local root = world or Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	local stats: SnapStats = { checked = 0, moved = 0, resting = 0, missed = 0, maxDelta = 0 }
	if not root then
		warn("[Farmerville] snapToGround: there is no workspace.World to snap")
		return stats
	end
	local analytic = analyticGround()
	local function snapOne(obj: Instance, folderName: string)
		local cf, size = Ground.bounds(obj)
		if not (cf and size) then
			return
		end
		stats.checked += 1
		local radius = if obj:GetAttribute("AssetCategory") == "Trees" then 1.5 else nil
		local offset = obj:GetAttribute("FV_GroundOffset")
		if type(offset) ~= "number" then
			local height = Ground.boxHeight(cf, size)
			local bottom = cf.Position.Y - height / 2
			local g = Ground.footprintY(cf, size, radius, analytic) or WorldLayout.GROUND_Y
			local raw = bottom - g
			local sink = maxSink(obj, folderName, height)
			if raw > REST_LIMIT or raw < -(sink + 6) then
				-- Resting on something else, hanging, or deliberately deep.
				stats.resting += 1
				return
			end
			offset = math.max(raw, -sink)
			obj:SetAttribute("FV_GroundOffset", math.floor((offset :: number) * 100 + 0.5) / 100)
		end
		local delta = Ground.snap(obj, { offset = offset :: number, radius = radius })
		if delta == nil then
			stats.missed += 1
		elseif delta ~= 0 then
			stats.moved += 1
			stats.maxDelta = math.max(stats.maxDelta, math.abs(delta))
		end
	end
	local function visit(container: Instance)
		for _, c in container:GetChildren() do
			if c:IsA("Folder") then
				if not WorldBuilder.NO_SNAP_FOLDERS[c.Name] then
					visit(c)
				end
			elseif c:GetAttribute("FV_NoSnap") ~= true then
				if c:IsA("Model") or (c:IsA("BasePart") and c.Transparency < 1) then
					snapOne(c, container.Name)
				end
			end
		end
		Build.throttle(20)
	end
	visit(root)
	if not o.quiet then
		log(string.format(
			"snapToGround: %d objects checked, %d moved onto the terrain surface (largest move %.2f studs), %d resting on other objects, %d not over terrain",
			stats.checked,
			stats.moved,
			stats.maxDelta,
			stats.resting,
			stats.missed
		))
		if stats.missed == stats.checked and stats.checked > 0 and Ground.available() then
			warn("[Farmerville] snapToGround found no terrain under any object: build or bake the terrain first")
		end
	end
	WorldBuilder.lastSnap = stats
	return stats
end

-------------------------------------------------------------------------------
-- Build
-------------------------------------------------------------------------------
local function countParts(inst: Instance): number
	local n = 0
	for _, d in inst:GetDescendants() do
		if d:IsA("BasePart") then
			n += 1
		end
	end
	return n
end

export type BuildOptions = {
	replace: boolean?, -- destroy an existing workspace.World first (default true)
	skip: { [string]: boolean }?, -- builder names to skip (e.g. { Terrain = true })
	quiet: boolean?,
}

function WorldBuilder.build(opts: BuildOptions?): Folder
	local o = opts or {}
	local t0 = os.clock()
	local existing = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	if existing and o.replace ~= false then
		existing:Destroy()
		existing = nil
	end
	local world = (existing or Build.folder(WorldBuilder.WORLD_NAME)) :: Folder
	world.Parent = Workspace

	local modules = worldModules()
	for _, name in WorldBuilder.ORDER do
		if o.skip and o.skip[name] then
			continue
		end
		local module = modules and modules:FindFirstChild(name)
		if not (module and module:IsA("ModuleScript")) then
			warn("[Farmerville] World." .. name .. " not found, skipping")
			continue
		end
		local containerName = CONTAINER_OF[name]
		timed(name, function()
			local builder = require(module) :: any
			builder.build(world)
		end)
		-- Safety: a builder that ignored the parent and put its container in
		-- the workspace gets moved into World.
		if containerName and not world:FindFirstChild(containerName) then
			local stray = Workspace:FindFirstChild(containerName)
			if stray and stray ~= world then
				stray.Parent = world
			end
		end
	end

	if not (o.skip and o.skip.Spawn) then
		timed("Spawn", function()
			local spawnFolder = world:FindFirstChild("Spawn") or Build.folder("Spawn", world)
			WorldBuilder.buildSpawn(spawnFolder)
		end)
	end

	-- The shared soft finish (docs/ART_STYLE.md). Style marks parts with
	-- FV_Styled, so re-running is harmless.
	timed("Style", function()
		for _, child in world:GetChildren() do
			if child:IsA("Model") and child:FindFirstChildOfClass("Humanoid") then
				continue
			end
			Style.apply(child, 2000)
		end
	end)

	local structure: StructureStats? = nil
	timed("Structure", function()
		structure = WorldBuilder.structure(world)
	end)

	-- Seat every object on the terrain surface the engine really built.
	if not (o.skip and o.skip.Snap) then
		timed("Snap", function()
			task.wait() -- let the terrain voxels settle before raycasting
			WorldBuilder.snapToGround(world, { quiet = o.quiet })
		end)
	end

	timed("Village props", function()
		WorldBuilder.swapProps(world)
	end)

	local parts = countParts(world)
	WorldBuilder.lastStats = {
		seconds = os.clock() - t0,
		parts = parts,
		structure = structure,
		perContainer = {},
	}
	for _, c in world:GetChildren() do
		WorldBuilder.lastStats.perContainer[c.Name] = countParts(c)
	end
	if not o.quiet then
		log(string.format("world ready in %.2fs (%d parts)", os.clock() - t0, parts))
	end
	return world
end

-- Blender props in the place of the part-built ones (World/VillageProps.luau).
function WorldBuilder.swapProps(world: Instance?): number
	local modules = worldModules()
	local module = modules and modules:FindFirstChild("VillageProps")
	local signs = modules and modules:FindFirstChild("PlotSign") -- and the farms' new gates
	local portal = modules and modules:FindFirstChild("PortalSign") -- and the arrows to the portal
	local arena = modules and modules:FindFirstChild("ChickenArena") -- and the arena round the race track
	local boards = modules and modules:FindFirstChild("Leaderboards") -- and room for the leaderboards
	local root = world or Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	if boards and root then
		(require(boards) :: any).makeRoom(root)
	end
	local training = modules and modules:FindFirstChild("Training") -- and the path to it
	if training then
		(require(training) :: any).clearBlades()
	end
	local world1 = modules and modules:FindFirstChild("World1") -- and the old mine, whose tunnel goes on now
	local village = modules and modules:FindFirstChild("Village") -- and a signpost that the bake had no room for
	local missing = if village then (require(village) :: any).ensureSignposts(world) else 0
	return missing + (if module then (require(module) :: any).swap(world) else 0)
		+ (if signs then (require(signs) :: any).swap(world) else 0)
		+ (if portal then (require(portal) :: any).ensure(world) else 0)
		+ (if arena then (require(arena) :: any).ensure(world) else 0)
		+ (if world1 then (require(world1) :: any).ensureMine(world) else 0)
end

-- Adds World 1 to a world that was baked before it existed.
function WorldBuilder.ensureWorld1()
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	local modules = worldModules()
	local module = modules and modules:FindFirstChild("World1")
	if world and module and Places.holds(1) and not world:FindFirstChild("World1") then
		timed("World1", function()
			(require(module) :: any).build(world)
		end)
	end
	-- Older bakes have tunnels with a grey frame round the black.
	local valley = world and world:FindFirstChild("World1")
	local tunnels = valley and valley:FindFirstChild("Tunnels")
	local kit = modules and modules:FindFirstChild("ValleyKit")
	if tunnels and kit then
		(require(kit) :: any).blackLining(tunnels)
	end
	-- The hub's notice board stood in front of the Zone 1 ticket booth and was
	-- removed (owner's request); older bakes still have it.
	local hub = world and world:FindFirstChild("World1") and world.World1:FindFirstChild("Hub")
	if hub and not (world :: Instance):GetAttribute(MapEdits.BASE) then
		for _, m in hub:GetChildren() do
			if m.Name == "Prop_NoticeBoard" or m:GetAttribute("AssetName") == "Prop_NoticeBoard" then
				m:Destroy()
			end
		end
	end
end

-- The same for World 2, once it is open. Until then an older bake does without it.
function WorldBuilder.ensureWorld2()
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	local modules = worldModules()
	local module = modules and modules:FindFirstChild("World2")
	local info = Worlds.get(2)
	if world and module and info and info.open and Places.holds(2) and not world:FindFirstChild("World2") then
		timed("World2", function()
			(require(module) :: any).build(world)
		end)
	end
end

-- All of the worlds are in the file that every place is published from (Config/Places.luau). Takes
-- out the ones that this place isn't for, and their land: Roblox draws terrain from thousands of
-- studs away, whatever the streaming distance. Returns how many things went.
function WorldBuilder.keepOwnWorlds(): number
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	local gone = 0
	local function remove(inst: Instance)
		gone += 1
		inst:Destroy()
	end
	for _, child in if world then world:GetChildren() else {} do
		local id = tonumber(string.match(child.Name, "^World(%d+)$"))
		if child.Name == "Portal" or not (id or OWN[child.Name]) then
			-- The portals and ticket sellers of all worlds together, and what was put straight into World
			-- or in a new folder by hand. The worlds are far apart, so where one stands says whose it is.
			local function sortOut(thing: Instance)
				if thing:IsA("PVInstance") then
					if not Places.holds(WorldBuilder.worldAt((thing :: any):GetPivot().Position)) then
						remove(thing)
					end
				else
					for _, inside in thing:GetChildren() do
						sortOut(inside)
					end
				end
			end
			sortOut(child)
		elseif not Places.holds(id or Worlds.HOME) then
			remove(child)
		end
	end
	local here = Places.here()
	if world and here then
		-- The spawn went with the village: here it is in front of the world's own portal. Any other
		-- would bring some players to the farm's empty land, as Roblox picks one by chance. The file
		-- has one from Studio's template, outside of our world.
		for _, thing in Workspace:GetDescendants() do
			if thing:IsA("SpawnLocation") then
				remove(thing)
			end
		end
		local folder = Build.folder("Spawn", world)
		local layout = require(Shared.Config:FindFirstChild("World" .. here .. "Layout")) :: any
		WorldBuilder.buildSpawn(folder, layout.ARRIVAL_CFRAME)
		local plate = Workspace:FindFirstChild("Baseplate") -- Studio's template too, under the market
		if plate then
			remove(plate)
		end
	end
	WorldBuilder.clearOtherLand()
	return gone
end

-- Where a world's terrain is: two corners on the ground, with room to spare.
local LAND_MARGIN = 128 -- its builders write blocks of this size
local function landOf(worldId: number): (Vector3?, Vector3?)
	if worldId == Worlds.HOME then
		local half = WorldLayout.WORLD_HALF + LAND_MARGIN
		return Vector3.new(-half, 0, -half), Vector3.new(half, 0, half)
	end
	local module = Shared.Config:FindFirstChild("World" .. worldId .. "Layout")
	if not module then
		return nil, nil
	end
	local layout = require(module) :: any
	local out = layout.EDGE_WIDTH + LAND_MARGIN
	local x = layout.VALLEY_HALF_WIDTH + out
	return layout.toWorld(-x, 0, layout.VALLEY_END_Z - out), layout.toWorld(x, 0, layout.HUB_RADIUS + out)
end

-- Takes the land of the worlds that aren't in this place out of the terrain.
local LAND_PIECE = 256 -- Roblox fills only so much at once
local LAND_BOTTOM, LAND_TOP = -128, 384 -- under the lowest ground, over the highest hills and the cave's roof
function WorldBuilder.clearOtherLand()
	local terrain = Workspace:FindFirstChildOfClass("Terrain")
	if not terrain then
		return
	end
	local size = Vector3.new(LAND_PIECE, LAND_TOP - LAND_BOTTOM, LAND_PIECE)
	for _, info in Worlds.LIST do
		local from, to = landOf(info.id)
		if not from or not to or Places.holds(info.id) then
			continue
		end
		-- On the grid of the voxels, or a thin rim would stay.
		local x0, z0 = math.floor(from.X / LAND_PIECE) * LAND_PIECE, math.floor(from.Z / LAND_PIECE) * LAND_PIECE
		for x = x0, to.X, LAND_PIECE do
			for z = z0, to.Z, LAND_PIECE do
				terrain:FillBlock(CFrame.new(Vector3.new(x, LAND_BOTTOM, z) + size / 2), size, Enum.Material.Air)
			end
		end
	end
end

-- The world whose portal is nearest.
function WorldBuilder.worldAt(position: Vector3): number
	local best, nearest = Worlds.HOME, (WorldLayout.PORTAL_CFRAME.Position - position).Magnitude
	for _, info in Worlds.LIST do
		local module = Shared.Config:FindFirstChild("World" .. info.id .. "Layout")
		local distance = if module then ((require(module) :: any).PORTAL_CFRAME.Position - position).Magnitude else math.huge
		if distance < nearest then
			best, nearest = info.id, distance
		end
	end
	return best
end

-------------------------------------------------------------------------------
-- Bake (Studio Edit mode)
-------------------------------------------------------------------------------
function WorldBuilder.isBaked(): boolean
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	return world ~= nil and world:GetAttribute("Baked") == true
end

-- Removes the baked world. clearTerrain defaults to true.
function WorldBuilder.clear(clearTerrain: boolean?)
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	if world then
		WorldBuilder.handEdits() -- written down first; if that fails, the world stays
		world:Destroy()
	end
	-- Old runtime-era containers, if a previous version left any behind.
	for _, name in { "Nature", "Village", "Market", "SpawnPlaza" } do
		local old = Workspace:FindFirstChild(name)
		if old and not old:IsA("Terrain") then
			old:Destroy()
		end
	end
	if clearTerrain ~= false then
		local terrain = Workspace:FindFirstChildOfClass("Terrain")
		if terrain then
			terrain:Clear()
		end
	end
end

local function setSelection(list: { Instance })
	pcall(function()
		(game:GetService("Selection") :: any):Set(list)
	end)
end

-- Reads the terrain Studio actually holds after a bake and checks the things
-- the owner cares about: no water anywhere, and the market is one flat, solid
-- Brick floor at Y = 0. Returns a list of report lines. Needs real terrain
-- (Studio); in tests ReadVoxels may be unavailable and it reports that.
function WorldBuilder.verifyTerrain(): { string }
	local lines = {}
	local terrain = Workspace:FindFirstChildOfClass("Terrain")
	local ok, err = pcall(function()
		assert(terrain, "no Terrain")
		local M = Enum.Material
		-- 1. Water anywhere in the world (Y -24..16, in 256-stud tiles).
		local water = 0
		local half = 1024
		for x0 = -half, half - 256, 256 do
			for z0 = -half, half - 256, 256 do
				local region = Region3.new(Vector3.new(x0, -24, z0), Vector3.new(x0 + 256, 16, z0 + 256))
				local mats = terrain:ReadVoxels(region, 4)
				-- ipairs: the array ReadVoxels returns also holds a Size field.
				for _, plane in ipairs(mats) do
					for _, row in ipairs(plane) do
						for _, m in ipairs(row) do
							if m == M.Water then
								water += 1
							end
						end
					end
				end
			end
		end
		table.insert(lines, string.format("  %s Water voxels in the world: %d", if water == 0 then "OK " else "BAD", water))

		-- 2. Market floor: every 4x4 column inside the paved circle must be a
		-- full Brick voxel in Y -4..0 with nothing solid above it.
		local R = WorldLayout.MARKET_OUTER_RADIUS or WorldLayout.MARKET_RADIUS
		local lim = math.floor(R / 4) * 4
		local region = Region3.new(Vector3.new(-lim, -8, -lim), Vector3.new(lim, 8, lim))
		local mats, occ = terrain:ReadVoxels(region, 4)
		-- y layers: [-8,-4], [-4,0], [0,4], [4,8]
		local cols, notBrick, notFull, above = 0, 0, 0, 0
		for i = 1, #mats do
			for k = 1, #mats[i][1] do
				local cx = -lim + (i - 0.5) * 4
				local cz = -lim + (k - 0.5) * 4
				if cx * cx + cz * cz < (R - 3) * (R - 3) then
					cols += 1
					if mats[i][2][k] ~= M.Brick then
						notBrick += 1
					end
					if occ[i][2][k] < 0.99 then
						notFull += 1
					end
					if occ[i][3][k] > 0.01 or occ[i][4][k] > 0.01 then
						above += 1
					end
				end
			end
		end
		local good = notBrick == 0 and notFull == 0 and above == 0
		table.insert(lines, string.format("  %s Market floor: %d columns checked, %d not Brick, %d not full (dips), %d with ground above Y=0 (bumps)", if good then "OK " else "BAD", cols, notBrick, notFull, above))
	end)
	if not ok then
		table.insert(lines, "  (Terrain check skipped: " .. tostring(err) .. ")")
	end
	return lines
end

function WorldBuilder.bake(): Folder
	local t0 = os.clock()
	print("[Farmerville] Baking the world... this takes a little while, Studio may pause briefly.")
	setSelection({})
	WorldBuilder.clear(true)
	local ready, problem = pcall(function()
		require(Shared.Util.Assets).prepareTemplates()
	end)
	if not ready then
		warn("[Farmerville] The imported models could not all be prepared: " .. tostring(problem))
	end
	local world = WorldBuilder.build({ replace = true, quiet = true })
	local cave = world:FindFirstChild("World2")
	if cave then
		require(Shared.Util.Assets).matchShapes(cave)
	end
	MapEdits.remember(world)
	local edits = MapEdits.apply(world)
	world:SetAttribute("Baked", true)
	world:SetAttribute("BakedAt", os.time())
	world:SetAttribute("BakedVersion", WorldBuilder.VERSION)
	setSelection({})

	local s = WorldBuilder.lastStats or {}
	local st = s.structure or {}
	local lines = {
		"",
		"==================== Farmerville world baked ====================",
		"  Code version: " .. WorldBuilder.VERSION,
		string.format("  Time: %.1fs   Parts: %d", os.clock() - t0, s.parts or 0),
		string.format("  Folders: %d   Objects (Models): %d   Groups converted: %d", st.folders or 0, st.objects or 0, st.converted or 0),
	}
	for name, n in s.perContainer or {} do
		table.insert(lines, string.format("    World.%s: %d parts", name, n))
	end
	local modules = worldModules()
	local natureModule = modules and modules:FindFirstChild("Nature")
	if natureModule then
		local ok, Nature = pcall(require, natureModule)
		local ns = ok and (Nature :: any).stats
		if ns then
			table.insert(lines, string.format("  Nature: %d trees, %d bushes, %d flowers, %d grass tufts, %d rocks", ns.trees or 0, ns.bushes or 0, ns.flowers or 0, ns.grassTufts or 0, ns.rocks or 0))
			if ns.trees == 0 and ns.bushes == 0 and ns.flowers == 0 then
				table.insert(lines, "  (No vegetation: import the assets into ReplicatedStorage.Assets, then bake again.)")
			end
		end
	end
	local sn = WorldBuilder.lastSnap
	if sn then
		table.insert(lines, string.format("  Ground snap: %d of %d objects moved onto the real terrain surface (largest %.2f studs).", sn.moved, sn.checked, sn.maxDelta))
	end
	table.insert(lines, "  Terrain check:")
	for _, l in WorldBuilder.verifyTerrain() do
		table.insert(lines, l)
	end
	table.insert(lines, "  " .. MapEdits.describe(edits) .. ". All of that is back.")
	table.insert(lines, "  Every object in workspace.World is its own Model: click it and move it (docs/MAP_EDITING.md).")
	table.insert(lines, "  Plots are still built when the game runs (they depend on owners).")
	table.insert(lines, "  >>> Now SAVE the place (File > Save, or Ctrl+S) to keep the baked world. <<<")
	table.insert(lines, "  To rebuild later, run the same command again (it replaces the old world).")
	table.insert(lines, "==================================================================")
	print(table.concat(lines, "\n"))
	return world
end

-- Command bar: require(game.ServerScriptService.Server.Fresh).handEdits()
-- Writes down what was changed by hand in the world, and says how much that is. Bake, clear and
-- sortAssets do this by themselves.
function WorldBuilder.handEdits()
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	if not world then
		return
	end
	local pasted = MapEdits.adopt(world, WorldBuilder.worldAt)
	if pasted > 0 then
		print(string.format("[Farmerville] Moved %d pasted models from Workspace into the world", pasted))
	end
	local edits = MapEdits.capture(world)
	if edits then
		print("[Farmerville] " .. MapEdits.describe(edits))
	else
		warn("[Farmerville] This world has no list of what the code built yet, so handwork in it isn't known. sortAssets() or bake() makes one.")
	end
end

-- Command bar: require(game.ServerScriptService.Server.Fresh).keepAsIs("Market/Decor/Fountain")
-- For something that was changed by hand before the list of what the code built was made.
function WorldBuilder.keepAsIs(path: string)
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	assert(world, "There is no world")
	print(string.format("[Farmerville] %d things called %s stay as they are now, also after a bake", MapEdits.keepAsIs(world, path), path))
	WorldBuilder.handEdits()
end

-- Command bar: require(game.ServerScriptService.Server.Fresh).forgetHandEdits()
function WorldBuilder.forgetHandEdits()
	MapEdits.forget()
	print("[Farmerville] What was changed by hand is forgotten: the next bake is as the code has it.")
end

-- Command bar: require(game.ServerScriptService.Server.Fresh).takeLiveEdits()
-- What admins moved, turned and deleted in the game itself (LiveMap.luau), done to this map too. From
-- then on it is handwork like any other. Without this it only shows in the game.
function WorldBuilder.takeLiveEdits()
	WorldBuilder.handEdits()
	print("[Farmerville] " .. (require(script.Parent:FindFirstChild("LiveMap")) :: any).intoStudio())
	WorldBuilder.handEdits()
end

-- Command bar: require(game.ServerScriptService.Server.Fresh).sortAssets()
-- Moves freshly imported asset models from Workspace into ReplicatedStorage.Assets.
-- When the village's props are among them, the world gets them right away.
function WorldBuilder.sortAssets(): number
	local Assets = require(game:GetService("ReplicatedStorage").Shared.Util.Assets)
	WorldBuilder.handEdits()
	local moved = Assets.sortImported(workspace)
	local world = Workspace:FindFirstChild(WorldBuilder.WORLD_NAME)
	local swapped = if world then MapEdits.around(world, WorldBuilder.swapProps) else 0
	if swapped > 0 then
		print("[Farmerville] The world has new props. Save the place to keep them.")
	end
	return moved
end

return WorldBuilder
