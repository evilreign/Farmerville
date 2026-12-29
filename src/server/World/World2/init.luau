--!strict
-- World 2, Agartha: the cave under the earth (shape in Shared/Config/World2Layout.luau,
-- assets in assets/World2, docs/WORLD2.md).
--
--   World2.build(parent)  -> writes the terrain and builds parent.World2:
--     Cliffs, Tunnels, Rocks, Props, Hanging, Small, Hub, Gate, Boundary, Looks
--
-- What stands in a zone is in the module of that zone, Zone1 to Zone9 beside this one. This
-- module knows how to put it there: off the trail, clear of the gates and the animal tunnels,
-- and never two things in one spot. WorldBuilder calls it as part of the bake.
--
-- Assets that aren't imported yet are left out. The things the game needs to work (the
-- barriers, the edges, a dark opening for every tunnel) are always there.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Ground = require(Shared.Util.Ground)
local Layout = require(Shared.Config.World2Layout)
local Types = require(script.Types)
local ValleyKit = require(script.Parent.ValleyKit)

local World2 = {}

World2.NAME = "World2"
World2.stats = {} :: { [string]: number }

local SEED = 20277
local TAU = math.pi * 2
local M = Enum.Material
local VOXEL = 4
local CHUNK = 128
local FLOOR_Y = -16
local SOLID = 27 -- studs behind the edge of the floor, past the dark of the animal tunnels

local SCENERY = {} :: { Types.Scenery }
for i in Layout.ZONES do
	SCENERY[i] = (require :: any)(script:WaitForChild("Zone" .. i))
end

local folders: { [string]: Folder } = {}
local missing: { [string]: boolean } = {}

-- An area's gate, wall rocks and tunnel mouths. The mine's stand in for any that is missing.
type Skin = { gate: string, cliffs: { { name: string, width: number } }, mouths: { A: ValleyKit.TunnelLook, B: ValleyKit.TunnelLook } }
local rgb = Color3.fromRGB
local SKINS: { [string]: Skin } = {
	mine = {
		gate = "W2_MineGate",
		cliffs = { { name = "W2_MineCliff_A", width = 36 }, { name = "W2_MineCliff_C", width = 46 }, { name = "W2_MineCliff_B", width = 30 } },
		mouths = {
			A = { model = "W2_MineMouth_A", lamp = rgb(255, 196, 116), mist = { rgb(36, 24, 14), rgb(104, 72, 40) }, motes = rgb(255, 214, 130) },
			B = { model = "W2_MineMouth_B", lamp = rgb(255, 196, 116), mist = { rgb(14, 30, 36), rgb(44, 92, 100) }, motes = rgb(140, 236, 240) },
		},
	},
	deep = {
		gate = "W2_DeepGate",
		cliffs = { { name = "W2_DeepCliff_A", width = 36 }, { name = "W2_DeepCliff_C", width = 46 }, { name = "W2_DeepCliff_B", width = 30 } },
		mouths = {
			A = { model = "W2_DeepMouth_A", lamp = rgb(120, 230, 240), mist = { rgb(12, 30, 40), rgb(40, 96, 116) }, motes = rgb(130, 240, 250) },
			B = { model = "W2_DeepMouth_B", lamp = rgb(190, 150, 255), mist = { rgb(28, 16, 44), rgb(84, 56, 124) }, motes = rgb(206, 170, 255) },
		},
	},
	core = {
		gate = "W2_CoreGate",
		cliffs = { { name = "W2_CoreCliff_A", width = 36 }, { name = "W2_CoreCliff_C", width = 46 }, { name = "W2_CoreCliff_B", width = 30 } },
		mouths = {
			A = { model = "W2_CoreMouth_A", lamp = rgb(255, 150, 84), mist = { rgb(40, 14, 10), rgb(116, 46, 28) }, motes = rgb(255, 160, 96) },
			B = { model = "W2_CoreMouth_B", lamp = rgb(255, 206, 110), mist = { rgb(40, 28, 8), rgb(120, 88, 30) }, motes = rgb(255, 220, 130) },
		},
	},
	-- Frozen Vault asks for this one with `skin`.
	frost = {
		gate = "W2_DeepGate",
		cliffs = { { name = "W2_FrostCliff_A", width = 36 }, { name = "W2_FrostCliff_C", width = 46 }, { name = "W2_FrostCliff_B", width = 30 } },
		mouths = {
			A = { model = "W2_FrostMouth_A", lamp = rgb(170, 220, 255), mist = { rgb(22, 40, 58), rgb(84, 124, 156) }, motes = rgb(210, 236, 255) },
			B = { model = "W2_FrostMouth_B", lamp = rgb(190, 214, 255), mist = { rgb(26, 32, 60), rgb(92, 108, 160) }, motes = rgb(222, 232, 255) },
		},
	},
}
local function skinOf(zone: Layout.Zone): Skin
	return SKINS[SCENERY[zone.id].skin or zone.theme]
end

-- Parts that shine by themselves, by their name in Blender.
local GLOWS: { [string]: Color3 } = {
	Glow = rgb(255, 206, 134),
	GlowCyan = rgb(110, 226, 240),
	GlowGreen = rgb(140, 236, 150),
	GlowViolet = rgb(178, 136, 246),
	GlowPink = rgb(246, 150, 206),
	GlowRed = rgb(255, 118, 70),
	GlowLava = rgb(255, 118, 34),
	GlowIce = rgb(190, 230, 255),
	GlowGold = rgb(255, 204, 92),
}
local GLOW_RANGE = 22

-------------------------------------------------------------------------------
-- Terrain (one voxel pass, like World/Terrain.luau)
-------------------------------------------------------------------------------
local function sceneryAt(z: number): Types.Scenery
	return SCENERY[Layout.zoneOfZ(z).id]
end

-- The floor of one zone frays into the next for a few studs.
local FRAY = 14

-- The walls and the ceiling change along one long, slanting line, with no patches of one in
-- the other. Where the two are far apart
-- in colour, a stretch of a third lies between them.
local WALL_FRAY = 60
local BETWEEN: { [number]: { material: Enum.Material, length: number } } = { -- after this zone
	[3] = { material = M.Basalt, length = 64 }, -- brown rock, blue slate
	[6] = { material = M.Slate, length = 44 }, -- pale ice, black basalt
}
local function wallMaterial(x: number, z: number): Enum.Material
	local frayed = math.min(z + math.noise(x / 24, 3.3, 8.1) * WALL_FRAY, Layout.BARRIER_Z)
	local zone = Layout.zoneOfZ(frayed)
	for id, between in BETWEEN do
		if math.abs(frayed - Layout.ZONES[id].bottom) < between.length / 2 then
			return between.material
		end
	end
	return SCENERY[zone.id].wall
end

-- Near a gate some rocks and small things come from the zone behind it: half of them at the
-- gate itself, none from MIX studs on.
local MIX = 90
local function mixedZone(z: number, rng: Random): Layout.Zone
	local zone = Layout.zoneOfZ(z)
	local before, after = Layout.ZONES[zone.id - 1], Layout.ZONES[zone.id + 1]
	local roll = rng:NextNumber() * 2
	if before and roll < 1 - (zone.top - z) / MIX then
		return before
	elseif after and roll < 1 - (z - zone.bottom) / MIX then
		return after
	end
	return zone
end

-- The path along the valley is a mesh (assets/blender/world2_paths.py): terrain comes in
-- blocks of 4 studs, which gives a path stepped edges. Without the meshes it is terrain. In the
-- hub and zones 1 to 3 the same meshes bring the floor too, over the terrain.
local PATH_SINK = 0.5 -- SINK in world2_paths.py
local HUB_PATH_Z = -2.5 -- the middle of W2_Path_Hub
local function hasPaths(): boolean
	return Assets.get("World2", "W2_Path_Hub") ~= nil
end

local function floorMaterial(x: number, z: number, paths: boolean): Enum.Material
	local edge = math.noise(x / 9, z / 9, 4.4) * 3
	if z > Layout.BARRIER_Z then
		local r = math.sqrt(x * x + z * z)
		if paths then
			return SCENERY[1].floor
		elseif r < Layout.HUB_PAVED_RADIUS + edge or (math.abs(x) + edge < 8 and z < Layout.PORTAL_CLEAR_RADIUS + 22) then
			return M.Ground
		end
		return SCENERY[1].floor
	end
	if not paths and math.abs(x - Layout.trailX(z)) + edge < 7 and z > Layout.VALLEY_END_Z + 60 then
		return M.Ground
	end
	local frayed = z + math.noise(x / 12, z / 12, 2.2) * FRAY * 2
	local look = sceneryAt(frayed)
	local floor, patch = look.floor, look.patch
	if look.beyond and frayed < Layout.zoneOfZ(frayed).top - look.beyond.along then
		floor, patch = look.beyond.floor, look.beyond.patch
	end
	if patch and math.noise(x / 24, z / 24, 6.6) > 0.3 then
		return patch
	end
	return floor
end

local function buildTerrain()
	local terrain = workspace:FindFirstChildOfClass("Terrain") or (workspace :: any).Terrain
	local reach = Layout.EDGE_WIDTH
	local function down(v: number): number
		return math.floor(v / CHUNK) * CHUNK
	end
	local x0, x1 = down(-Layout.VALLEY_HALF_WIDTH - reach), Layout.VALLEY_HALF_WIDTH + reach
	local z0, z1 = down(Layout.VALLEY_END_Z - reach), Layout.HUB_RADIUS + reach
	local n = CHUNK // VOXEL
	local lastYield = os.clock()
	local paths = hasPaths()
	local known: { [number]: number } = {}
	local function roofAt(x: number, z: number): number
		local key = x * 8192 + z
		local y = known[key]
		if not y then
			y = Layout.ceilingHeight(x, z)
			known[key] = y
		end
		return y
	end
	-- How high the rock over a spot goes. Near a wall the ceiling can rise 30 studs from one
	-- block to the next: unless the rock reaches past the ones beside it, the sky shows.
	local function rockTop(x: number, z: number): number
		local highest = -math.huge
		for dx = -VOXEL, VOXEL, VOXEL do
			for dz = -VOXEL, VOXEL, VOXEL do
				highest = math.max(highest, roofAt(x + dx, z + dz))
			end
		end
		return highest + Layout.ROOF_THICKNESS
	end
	for cx = x0, x1, CHUNK do
		for cz = z0, z1, CHUNK do
			local floors, roofs, tops, floorMats, wallMats = {}, {}, {}, {}, {}
			local top = -math.huge
			for i = 1, n do
				for k = 1, n do
					local x, z = cx + (i - 0.5) * VOXEL, cz + (k - 0.5) * VOXEL
					local d = Layout.floorDistance(x, z)
					local idx = (i - 1) * n + k
					if d < reach then
						floors[idx] = Layout.groundHeight(x, z)
						-- Deep in the rock there is no room between the floor and the ceiling.
						roofs[idx] = if d > SOLID and not Layout.inEntry(x, z) then floors[idx] else roofAt(x, z)
						tops[idx] = rockTop(x, z)
						local wall = wallMaterial(x, z)
						floorMats[idx] = if d > 6 then wall else floorMaterial(x, z, paths)
						wallMats[idx] = wall
						top = math.max(top, tops[idx], floors[idx])
					else
						floors[idx] = false
					end
				end
			end
			if top > -math.huge then
				local ceiling = math.ceil(top / VOXEL) * VOXEL + VOXEL
				local ny = (ceiling - FLOOR_Y) // VOXEL
				local mat, occ = table.create(n), table.create(n)
				for i = 1, n do
					mat[i], occ[i] = table.create(ny), table.create(ny)
					for j = 1, ny do
						local mr, or_ = table.create(n, M.Air), table.create(n, 0)
						local y = FLOOR_Y + (j - 1) * VOXEL
						for k = 1, n do
							local idx = (i - 1) * n + k
							local floor = floors[idx]
							if not floor then
								continue
							end
							local roof = roofs[idx]
							local below = math.clamp((floor - y) / VOXEL, 0, 1)
							local above = if y < tops[idx] then math.clamp((y + VOXEL - roof) / VOXEL, 0, 1) else 0
							if below > 0 or above > 0 then
								mr[k] = if below >= above then floorMats[idx] else wallMats[idx]
								or_[k] = math.min(1, below + above)
							end
						end
						mat[i][j], occ[i][j] = mr, or_
					end
				end
				local from = Layout.toWorld(cx, FLOOR_Y, cz)
				terrain:WriteVoxels(Region3.new(from, from + Vector3.new(CHUNK, ceiling - FLOOR_Y, CHUNK)), VOXEL, mat, occ)
			end
			if os.clock() - lastYield > 0.2 then
				task.wait()
				lastYield = os.clock()
			end
		end
	end
end

-------------------------------------------------------------------------------
-- Placing things
-------------------------------------------------------------------------------
local taken: { { x: number, z: number, r: number } } = {}

local function free(x: number, z: number, r: number): boolean
	for _, t in taken do
		local dx, dz = x - t.x, z - t.z
		if dx * dx + dz * dz < (r + t.r) * (r + t.r) then
			return false
		end
	end
	return true
end

local function take(x: number, z: number, r: number)
	table.insert(taken, { x = x, z = z, r = r })
end

-- Local heights of the floor and the rock overhead as Roblox really builds them. The
-- terrain comes out about 2 studs off the heights in the Layout, so those are only used
-- where there is no terrain to measure.
local function groundY(x: number, z: number): number
	local d = Layout.floorDistance(x, z)
	if d > -6 and d <= 4 then
		-- Near a wall it begins to rise, so there it is measured on the trail beside it.
		z = math.min(z, 30)
		x = Layout.trailX(z)
	end
	local p = Layout.toWorld(x, 0, z)
	local y = Ground.terrainY(p.X, p.Z)
	return if y then y - Layout.ORIGIN.Y else Layout.groundHeight(x, z)
end

local function ceilingY(x: number, z: number): number
	local p = Layout.toWorld(x, 0, z)
	local y = Ground.roofY(p.X, p.Z)
	return if y then y - Layout.ORIGIN.Y else Layout.ceilingHeight(x, z)
end

local function new(name: string): Instance?
	local t = Assets.get("World2", name)
	if not t then
		missing[name] = true
	end
	return t
end

local function light(model: Model, lamps: boolean)
	for _, d in model:GetDescendants() do
		if not d:IsA("BasePart") then
			continue
		end
		local glow = GLOWS[d.Name]
		if glow then
			for _, look in d:GetChildren() do
				if look:IsA("SurfaceAppearance") then
					look:Destroy()
				end
			end
			if d:IsA("MeshPart") then
				d.TextureID = ""
			end
			d.Material = M.Neon
			d.Color = glow
			d.CastShadow = false
			d.CanCollide = false
			if lamps then
				ValleyKit.lamp(d, glow, GLOW_RANGE, 1.1)
			end
		elseif d.Name == "Fire" then
			ValleyKit.lightFires(model, 1, "Fire")
		end
	end
end

local function spawnAt(template: Instance?, folder: string, at: Vector3, yaw: number, opts: Types.Options?): Model?
	if not template then
		return nil
	end
	local o: Types.Options = opts or {}
	local model = Assets.spawn(template, CFrame.new(at) * CFrame.Angles(0, yaw, 0), o.scale, folders[folder])
	World2.stats[folder] = (World2.stats[folder] or 0) + 1
	light(model, o.lamp ~= false)
	if o.flat then
		for _, d in model:GetDescendants() do
			if d:IsA("BasePart") then
				Build.decor(d)
			end
		end
	end
	return model
end

-- Puts one asset on the floor at a local point, turned so its front (+Z) faces `yaw`.
local function put(name: string, folder: string, x: number, z: number, yaw: number, opts: Types.Options?): Model?
	local sink = if opts and opts.sink then opts.sink else 0
	return spawnAt(new(name), folder, Layout.toWorld(x, groundY(x, z) - sink, z), yaw, opts)
end

local function buildPaths()
	-- Some floors are a little uneven (ice). A path lies on the highest spot under it, and
	-- its edges reach PATH_SINK down.
	local function lay(name: string, z: number, from: number, to: number)
		local highest = -math.huge
		for at = from, to, 8 do
			for side = -8, 8, 8 do
				highest = math.max(highest, groundY(Layout.trailX(at) + side, at))
			end
		end
		put(name, "Paths", 0, z, 0, { sink = PATH_SINK + groundY(0, z) - highest, flat = true })
	end
	lay("W2_Path_Hub", HUB_PATH_Z, Layout.BARRIER_Z + 4, 24)
	for _, zone in Layout.ZONES do
		lay("W2_Path_" .. zone.id, (zone.top + zone.bottom) / 2, zone.bottom + 4, zone.top - 4)
	end
end

-- Hangs one from the ceiling, its top a little way into the rock, or with its lowest point
-- `bottom` studs above the floor.
local HANG_INTO = 2.5
local function hang(name: string, x: number, z: number, yaw: number, opts: Types.Options?): Model?
	local template = new(name)
	if not template then
		return nil
	end
	local height = Assets.templateHeight(template) * (if opts and opts.scale then opts.scale else 1)
	local y = if opts and opts.bottom then groundY(x, z) + opts.bottom else ceilingY(x, z) - height + HANG_INTO
	return spawnAt(template, "Hanging", Layout.toWorld(x, y, z), yaw, opts)
end

-- Yaw that turns an asset's front towards the local direction (dx, dz).
local function facing(dx: number, dz: number): number
	return math.atan2(dx, dz)
end

local function choose(from: { [string]: number }, rng: Random): string
	local names, total = {}, 0
	for name, weight in from do
		table.insert(names, name)
		total += weight
	end
	table.sort(names) -- the same every time for the same seed
	local roll = rng:NextNumber() * total
	for _, name in names do
		roll -= from[name]
		if roll <= 0 then
			return name
		end
	end
	return names[#names]
end

-------------------------------------------------------------------------------
-- Tunnels
-------------------------------------------------------------------------------
local SWIRL_SPEED = -50 -- degrees a second

local function buildTunnels(rng: Random)
	for _, t in Layout.TUNNELS do
		take(t.x, t.z, 24)
		local look = skinOf(Layout.ZONES[t.zone]).mouths[t.kind]
		local name = if new(look.model) then look.model else SKINS.mine.mouths[t.kind].model
		local model = put(name, "Tunnels", t.x, t.z, facing(t.inward.X, t.inward.Z))
		if model then
			model.Name = "Tunnel_" .. t.id
			-- Line the opening up with the spot the animals come out of.
			local void = model:FindFirstChild("Void", true)
			if void and void:IsA("BasePart") then
				local off = t.void - void.Position
				model:PivotTo(model:GetPivot() + Vector3.new(off.X, 0, off.Z))
				void.CastShadow = false
			end
			local swirl = model:FindFirstChild("SwirlGlow", true)
			if swirl and swirl:IsA("BasePart") then
				Build.decor(swirl)
				swirl.Transparency = 0.05 -- above 0 so its soft alpha blends instead of cutting out
				local inner = swirl:Clone()
				inner.Size *= 0.6
				inner.CFrame += t.inward * 0.12
				for _, layer in { { part = swirl, speed = SWIRL_SPEED }, { part = inner, speed = SWIRL_SPEED * 1.8 } } do
					local spin = Build.model("Swirl")
					spin.WorldPivot = CFrame.new(layer.part.Position)
					layer.part.Parent = spin
					spin:SetAttribute("SpinAxis", t.inward)
					spin:SetAttribute("SpinSpeed", layer.speed)
					spin:AddTag("FV_Spin")
					spin.Parent = model
				end
			end
		else
			model = Build.model("Tunnel_" .. t.id);
			(model :: Model):SetAttribute("FV_Object", true)
			local c = CFrame.lookAt(t.void, t.void + t.inward)
			Build.part({ Name = "Void", Size = Vector3.new(16, 16, 1), CFrame = c * CFrame.new(0, 8, 0), Material = M.Neon, Color = Color3.new(0, 0, 0), noShadow = true, Parent = model });
			(model :: Model).Parent = folders.Tunnels
		end
		ValleyKit.voidEffects(t, look, model :: Model, rng)
	end
end

-------------------------------------------------------------------------------
-- The walls: rocks along the edge of the floor
-------------------------------------------------------------------------------

-- `at(s)` gives the local point on the floor's edge at s studs along the run and the
-- direction into the open.
local mixing = Random.new(SEED + 4) -- its own numbers, so the rocks stand where they always did
local function cliffLine(rng: Random, length: number, at: (number) -> (number, number, number, number), blocked: (number) -> boolean)
	local s, last = 0, 0
	while s < length do
		local _, startZ = at(s)
		local list = skinOf(Layout.zoneOfZ(startZ)).cliffs
		if not new(list[1].name) then
			list = SKINS.mine.cliffs
		end
		local pick = rng:NextInteger(1, #list)
		if pick == last then
			pick = pick % #list + 1
		end
		local scale = rng:NextNumber(0.88, 1.12)
		if s + list[pick].width * scale > length + 6 then
			pick = #list
		end
		local w = list[pick].width * scale
		-- The last one ends where the run does: past it is a gate.
		local ends = s + w > length + 6
		if ends then
			s = length - w
		end
		local mid = s + w / 2
		if blocked(s) or blocked(mid) or blocked(s + w) then
			if ends then
				break
			end
			s += 5
			continue
		end
		last = pick
		local x, z, ix, iz = at(mid)
		local cx, cz = x - ix * 9, z - iz * 9
		-- Sits at the level of the floor in front of it: its back is buried in the wall.
		local floor = groundY(x + ix * 4, z + iz * 4)
		local other = skinOf(mixedZone(z, mixing)).cliffs[pick] -- as wide as this one
		local name = if new(other.name) then other.name else list[pick].name
		spawnAt(new(name), "Cliffs", Layout.toWorld(cx, floor - 0.4, cz), facing(ix, iz) + rng:NextNumber(-0.12, 0.12), { scale = scale })
		take(cx, cz, 9)
		take(cx + iz * w * 0.3, cz - ix * w * 0.3, 8)
		take(cx - iz * w * 0.3, cz + ix * w * 0.3, 8)
		s += w + rng:NextNumber(-3, 3)
		if ends then
			break
		end
	end
end

local ENTRY_ROCKS = 19 -- studs along the wall, each side of the way in, that W2_MineEntryMouth fills
local function buildCliffs(rng: Random)
	local length = Layout.BARRIER_Z - 14 - Layout.VALLEY_END_Z
	for side = -1, 1, 2 do
		cliffLine(rng, length, function(s)
			local z = Layout.BARRIER_Z - 14 - s
			local e = 6
			local slope = (Layout.halfWidth(z - e, side) - Layout.halfWidth(z + e, side)) / (2 * e)
			local n = Vector3.new(-side, 0, -slope).Unit
			return side * Layout.halfWidth(z, side), z, n.X, n.Z
		end, function(s)
			local z = Layout.BARRIER_Z - 14 - s
			for i = 2, #Layout.ZONES do
				if math.abs(z - Layout.ZONES[i].top) < 12 then
					return true -- the gate's own rocks stand here
				end
			end
			for _, t in Layout.TUNNELS do
				if t.inward.X == -side and math.abs(z - t.z) < Layout.TUNNEL_HALF_WIDTH - 1 then
					return true
				end
			end
			local landmark = sceneryAt(z).keepWall
			for _, gap in landmark or {} do
				if gap.side == side and math.abs(z - (Layout.zoneOfZ(z).top - gap.along)) < gap.room then
					return true
				end
			end
			return false
		end)
	end
	-- The far end, unless Zone 9 puts something there itself.
	if not SCENERY[#SCENERY].closesEnd then
		cliffLine(rng, Layout.VALLEY_HALF_WIDTH * 2 - 10, function(s)
			return s - Layout.VALLEY_HALF_WIDTH + 5, Layout.VALLEY_END_Z, 0, 1
		end, function()
			return false
		end)
	end
	-- Round the hub, leaving the barrier's side open. The way in from World 1 has rocks of its own.
	local gap = 0.62 -- radians each side of north
	cliffLine(rng, (TAU - gap * 2) * Layout.HUB_RADIUS, function(s)
		local a = math.pi + gap + s / Layout.HUB_RADIUS -- 0 = south (+Z), pi = north
		local x, z = math.sin(a), math.cos(a)
		return x * Layout.HUB_RADIUS, z * Layout.HUB_RADIUS, -x, -z
	end, function(s)
		return math.abs(math.pi + gap + s / Layout.HUB_RADIUS - TAU) * Layout.HUB_RADIUS < ENTRY_ROCKS
	end)
end

-------------------------------------------------------------------------------
-- The barriers and their gates
-------------------------------------------------------------------------------
local function buildGate(zone: Layout.Zone)
	local z = zone.top
	local floor = groundY(0, z)
	local title = "ZONE " .. zone.id
	local skin = skinOf(zone)
	local gate = put(if new(skin.gate) then skin.gate else SKINS.mine.gate, "Gate", 0, z, 0)
	take(-30, z, 9)
	take(30, z, 9)
	local seller = Layout.SELLERS[zone.id] -- built by Portal.luau
	take(seller.x, seller.z, Layout.SELLER_CLEAR_RADIUS)
	local board = gate and gate:FindFirstChild("Sign", true)
	if gate and board and board:IsA("BasePart") then
		gate.Name = "Gate_" .. zone.id
		local plate = Build.part({
			Name = "NamePlate",
			Size = Vector3.new(15.6, 4, 0.05),
			CFrame = CFrame.new(Layout.toWorld(0, board.Position.Y, z + 1.1)),
			Transparency = 1,
			decor = true,
			Parent = gate,
		})
		ValleyKit.label(Enum.NormalId.Back, plate, title, zone.name, rgb(58, 38, 24))
	end

	local holder = Build.model("Barrier")
	holder:SetAttribute("FV_Object", true)
	-- Between zones it reaches into the invisible walls, so there is no gap.
	local barrier = Build.part({
		Name = "Zone" .. zone.id .. "Barrier",
		Size = Vector3.new(Layout.BARRIER_WIDTH + (if zone.id > 1 then 4 else 0), Layout.BARRIER_HEIGHT, 1),
		CFrame = CFrame.new(Layout.toWorld(0, floor + Layout.BARRIER_HEIGHT / 2, z)),
		Material = M.Glass,
		Color = rgb(255, 222, 170),
		Transparency = 0.82,
		noShadow = true,
		Parent = holder,
	})
	barrier:SetAttribute("Zone", zone.id)
	-- Opens for who has a ticket for the zone (client/World1, server World1Service).
	barrier:AddTag("W2_Barrier")
	for side = -1, 1, 2 do
		local plate = Build.part({
			Name = "Words",
			Size = Vector3.new(24, 7, 0.05),
			CFrame = CFrame.new(Layout.toWorld(0, floor + 6.8, z + side * 0.6)),
			Transparency = 1,
			decor = true,
			Parent = holder,
		})
		if side == 1 then
			ValleyKit.label(Enum.NormalId.Back, plate, title, nil, Color3.new(1, 1, 1))
		elseif zone.id == 1 then
			ValleyKit.label(Enum.NormalId.Front, plate, "MINE GATE", "Bring your animal through here to claim it", Color3.new(1, 1, 1))
		else
			ValleyKit.label(Enum.NormalId.Front, plate, "ZONE " .. zone.id - 1, "This way to the Mine Gate", Color3.new(1, 1, 1))
		end
	end
	holder.Parent = folders.Gate
end

-------------------------------------------------------------------------------
-- The hub: the yard above the mine
-------------------------------------------------------------------------------
-- The tunnel the player came through. Its rocks stop them; the walls inside don't (Layout.ENTRY
-- and the boundary do that), so that nothing catches on them.
local ENTRY_SHADES = { Shade1 = 0.6, Shade2 = 0.5, Shade3 = 0.4 } -- how much you see through them
local function buildEntry()
	local entry = Layout.ENTRY
	take(0, entry.mouth, entry.clearRadius)
	local model = put("W2_MineEntryMouth", "Hub", 0, (entry.mouth + entry.dark) / 2, facing(0, -1))
	if not model then
		return
	end
	for _, d in model:GetDescendants() do
		if not d:IsA("BasePart") then
			continue
		end
		if d.Name ~= "West" and d.Name ~= "East" then
			Build.decor(d)
		end
		local clear = if d.Name == "Void" then 0 else ENTRY_SHADES[d.Name]
		if clear then
			if d:IsA("MeshPart") then
				d.TextureID = ""
			end
			d.Material, d.Color, d.Transparency = M.Neon, Color3.new(), clear
		end
	end
	local void = model:FindFirstChild("Void", true)
	if void and void:IsA("BasePart") then
		local off = Layout.toWorld(0, 0, entry.dark) - void.CFrame.Position
		model:PivotTo(model:GetPivot() + Vector3.new(off.X, 0, off.Z))
	end
end

local function buildHub(rng: Random)
	buildEntry()
	local portal = Layout.toLocal(Layout.PORTAL_CFRAME.Position) -- built by Portal.luau
	take(portal.X, portal.Z, Layout.PORTAL_CLEAR_RADIUS)
	take(0, 24, 8)
	take(0, -8, Layout.HUB_PAVED_RADIUS - 6)
	take(0, -34, 14)
	local function stand(name: string, x: number, z: number, r: number, yaw: number?)
		put(name, "Hub", x, z, yaw or facing(-x, -z))
		take(x, z, r)
	end
	stand("W2_MineOfficeHouse", -29, 4, 12)
	stand("W2_MineHeadFrame", 31, -5, 12)
	stand("W2_MineLanternPost", -13, -18, 2, 0)
	stand("W2_MineLanternPost", 13, -18, 2, 0)
	stand("W2_MineLanternPost", -13, 30, 2, math.pi)
	stand("W2_MineLanternPost", 34, 16, 2)
	stand("W2_MineToolRack", -22, -21, 5)
	stand("W2_MineCrates", -21, 28, 5)
	stand("W2_MineBarrels", -31, 20, 5)
	for _ = 1, if next(SCENERY[1].small) then 26 else 0 do
		local a, r = rng:NextNumber(0, TAU), rng:NextNumber(22, 42)
		local x, z = math.sin(a) * r, math.cos(a) * r
		if free(x, z, 1.6) and math.abs(x) > 9 then
			put(choose(SCENERY[1].small, rng), "Small", x, z, rng:NextNumber(0, TAU), { scale = rng:NextNumber(0.8, 1.3), lamp = false, flat = true })
			take(x, z, 1.6)
		end
	end
end

-------------------------------------------------------------------------------
-- A zone
-------------------------------------------------------------------------------
type Spots = { { x: number, z: number } }

-- The point furthest from everything in `placed`, out of a handful of tries: random, but
-- without the clumps and bald spots that plain chance leaves.
local EVEN_TRIES = 10
local function spread(placed: Spots, try: () -> (number?, number?)): (number?, number?)
	local bestX: number?, bestZ: number?
	local best = -1
	for _ = 1, EVEN_TRIES do
		local x, z = try()
		if not (x and z) then
			break
		end
		local nearest = math.huge
		for _, p in placed do
			nearest = math.min(nearest, (p.x - x) ^ 2 + (p.z - z) ^ 2)
		end
		if nearest > best then
			best, bestX, bestZ = nearest, x, z
		end
	end
	if bestX and bestZ then
		table.insert(placed, { x = bestX, z = bestZ })
	end
	return bestX, bestZ
end

local function buildZone(zone: Layout.Zone, look: Types.Scenery, rng: Random)
	local function spin(): number
		return rng:NextNumber(0, TAU)
	end
	-- Room for a prop on the floor: off the trail, clear of the gates and out of the tunnels' way.
	local function open(x: number, z: number, r: number): boolean
		return Layout.zoneDistance(x, z, zone.id) < -r
			and z < zone.top - 24 - r
			and z > zone.bottom + 18
			and math.abs(x - Layout.trailX(z)) > 9 + r
			and not Layout.inTunnelLane(x, z, r)
			and free(x, z, r)
	end
	local function scatter(n: number, r: number, near: number?, fn: (number, number) -> (), spots: Spots?, test: ((number, number) -> boolean)?)
		local tries, limit = 0, n * 360
		local placed = spots or {}
		local function try(): (number?, number?)
			while tries < limit do
				tries += 1
				local x = rng:NextNumber(-Layout.VALLEY_HALF_WIDTH, Layout.VALLEY_HALF_WIDTH)
				local z = rng:NextNumber(zone.bottom, zone.top)
				if (if test then test(x, z) else open(x, z, r)) and (not near or Layout.floorDistance(x, z) > -near - r) then
					return x, z
				end
			end
			return nil, nil
		end
		for _ = 1, n do
			local x, z = spread(placed, try)
			if not (x and z) then
				break
			end
			fn(x, z)
		end
	end

	for _, item in look.acrossTrail or {} do
		local z = zone.top - item.along
		local x = Layout.trailX(z)
		put(item.name, "Props", x, z, facing(Layout.trailX(z + 4) - Layout.trailX(z - 4), 8), { scale = item.scale, lamp = item.lamp })
		take(x, z, item.r or 19)
	end
	if look.build then
		look.build({
			put = function(name: string, x: number, z: number, yaw: number?, opts: Types.Options?): Model?
				return put(name, "Props", x, z, yaw or 0, opts)
			end,
			hang = hang,
			take = take,
			free = free,
			open = open,
			facing = facing,
			lamp = ValleyKit.lamp,
			groundY = groundY,
			headroom = function(x: number, z: number): number
				return ceilingY(x, z) - groundY(x, z)
			end,
			layout = Layout,
			folder = folders.Props,
			rng = rng,
		}, zone)
	end
	local built: Spots = {} -- props of every kind keep away from each other
	for _, prop in look.props do
		local range = prop.scale or NumberRange.new(0.9, 1.1)
		scatter(prop.count, prop.r, prop.near, function(x, z)
			local row = prop.row or 1
			-- A run of pieces follows the valley; the rest face any way they like.
			local yaw = if prop.inward then facing(Layout.trailX(z) - x, 0) + rng:NextNumber(-0.35, 0.35)
				elseif row > 1 then math.pi / 2 + rng:NextNumber(-0.3, 0.3)
				else spin()
			local scale = if row > 1 then 1 else rng:NextNumber(range.Min, range.Max)
			for k = 1, row do
				local off = (k - (row + 1) / 2) * (prop.step or 0)
				put(prop.name, "Props", x + math.cos(yaw) * off, z - math.sin(yaw) * off, yaw, { scale = scale, lamp = prop.lamp, flat = prop.flat })
			end
			take(x, z, prop.r)
		end, built)
	end
	for _, item in look.hanging or {} do
		local range = item.scale or NumberRange.new(0.8, 1.2)
		local spots: Spots = {}
		scatter(item.count, item.r, nil, function(x, z)
			hang(item.name, x, z, spin(), { scale = rng:NextNumber(range.Min, range.Max), lamp = item.lamp })
		end, spots, function(x, z)
			if Layout.zoneDistance(x, z, zone.id) > -item.r or z > zone.top - 30 or z < zone.bottom + 30 then
				return false
			end
			return true
		end)
	end
	if next(look.small) then
		local mix = Random.new(SEED + 30 + zone.id)
		scatter(look.smallCount, 1.6, nil, function(x, z)
			local own = choose(look.small, rng)
			local from = mixedZone(z, mix)
			local small = SCENERY[from.id].small
			put(if from ~= zone and next(small) then choose(small, mix) else own, "Small", x, z, spin(), { scale = rng:NextNumber(0.8, 1.4), lamp = false, flat = true })
			take(x, z, 1.6)
		end)
	end
end

-- Light and air, zone by zone, for the client (client World2Light.luau).
local function writeLooks()
	for i, zone in Layout.ZONES do
		local mark = Build.folder("Zone" .. zone.id, folders.Looks)
		local look = SCENERY[i].look
		mark:SetAttribute("Ambient", look.ambient)
		mark:SetAttribute("Haze", look.haze)
		mark:SetAttribute("Density", look.density)
		mark:SetAttribute("Tint", look.tint)
	end
end

-------------------------------------------------------------------------------
function World2.build(parent: Instance?): Folder
	local root = parent or workspace
	local old = root:FindFirstChild(World2.NAME)
	if old then
		old:Destroy()
	end
	table.clear(taken)
	table.clear(missing)
	table.clear(World2.stats)
	local world = Build.folder(World2.NAME)
	for _, name in { "Cliffs", "Tunnels", "Rocks", "Props", "Hanging", "Small", "Hub", "Gate", "Boundary", "Looks", "Paths" } do
		folders[name] = Build.folder(name, world)
	end
	writeLooks()
	buildTerrain()
	task.wait() -- let the terrain settle: things are stood on it with raycasts
	buildPaths()
	buildTunnels(Random.new(SEED + 1))
	for _, zone in Layout.ZONES do
		buildGate(zone)
	end
	buildCliffs(Random.new(SEED + 2))
	buildHub(Random.new(SEED + 3))
	-- Random numbers of its own for each zone, so work on one leaves the others as they are.
	for i, zone in Layout.ZONES do
		buildZone(zone, SCENERY[i], Random.new(SEED + 10 + i))
	end
	ValleyKit.boundary(Layout, folders.Boundary)
	world.Parent = root

	local names = {}
	for name in missing do
		table.insert(names, name)
	end
	if #names > 0 then
		table.sort(names)
		warn("[Farmerville] World 2 is missing assets: import these from assets/World2, then bake again (docs/WORLD2.md): " .. table.concat(names, ", "))
	end
	return world
end

return World2
