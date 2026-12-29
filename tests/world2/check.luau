-- World 2 as the game builds it (src/server/World/World2), without Studio.
--   lune run tests/world2/check.luau [dump.json]
-- Runs the real builder with stand-ins of the right size for the models in assets/World2,
-- and checks that the trail, the gates and the ways out of the animal tunnels are clear,
-- that nothing stands inside something else or reaches into the ceiling, and that each zone
-- keeps to what a phone can take. With a file name it writes where everything stands, for
-- assets/blender/world2_view.py to draw. (Lune has other random numbers than Roblox, so
-- things stand in other spots than in the game, by the same rules.)
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local Instance, CFrame0, Vector3 = roblox.Instance, roblox.CFrame, roblox.Vector3
local failed = 0
local function check(ok: boolean, what: string)
	print((if ok then "ok    " else "FAIL  ") .. what)
	if not ok then
		failed += 1
	end
end

local MAX_TRIANGLES, MAX_LIGHTS = 350000, 40 -- in a zone

-------------------------------------------------------------------------------
-- What lune's Roblox library lacks
-------------------------------------------------------------------------------
local CFrame = setmetatable({
	lookAt = function(at, to, up)
		local back = (at - to).Unit
		local right = (up or Vector3.yAxis):Cross(back)
		right = if right.Magnitude < 1e-4 then Vector3.xAxis else right.Unit
		return CFrame0.fromMatrix(at, right, back:Cross(right), back)
	end,
}, { __index = CFrame0 })

local function partsOf(model)
	local out = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(out, d)
		end
	end
	return out
end
local function bounds(parts, frame)
	local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
	for _, p in parts do
		local c, h = frame:ToObjectSpace(p.CFrame), p.Size / 2
		local r, u, b = c.RightVector * h.X, c.UpVector * h.Y, c.LookVector * h.Z
		local reach = Vector3.new(math.abs(r.X) + math.abs(u.X) + math.abs(b.X), math.abs(r.Y) + math.abs(u.Y) + math.abs(b.Y), math.abs(r.Z) + math.abs(u.Z) + math.abs(b.Z))
		lo, hi = lo:Min(c.Position - reach), hi:Max(c.Position + reach)
	end
	return lo, hi
end
local function getPivot(m)
	return if m:IsA("Model") then m:GetAttribute("TestPivot") or CFrame.new() else m.CFrame
end
roblox.implementMethod("PVInstance", "GetPivot", getPivot)
roblox.implementMethod("PVInstance", "PivotTo", function(m, cf)
	local change = cf * getPivot(m):Inverse()
	for _, p in partsOf(m) do
		p.CFrame = change * p.CFrame
	end
	m:SetAttribute("TestPivot", cf)
end)
roblox.implementMethod("Model", "GetScale", function(m)
	return m:GetAttribute("TestScale") or 1
end)
roblox.implementMethod("Model", "ScaleTo", function(m, to)
	local by, pivot = to / m:GetScale(), getPivot(m)
	for _, p in partsOf(m) do
		local at = pivot:ToObjectSpace(p.CFrame)
		p.Size *= by
		p.CFrame = pivot * (at + at.Position * (by - 1))
	end
	m:SetAttribute("TestScale", to)
end)
roblox.implementMethod("Model", "GetBoundingBox", function(m)
	local frame = getPivot(m)
	frame -= frame.Position
	local lo, hi = bounds(partsOf(m), frame)
	return frame * CFrame.new((lo + hi) / 2), hi - lo
end)

local Random = {}
Random.__index = Random
function Random.new(seed)
	return setmetatable({ s = (seed or 1) % 2147483647 }, Random)
end
function Random:NextNumber(a, b)
	self.s = (self.s * 16807 + 11) % 2147483647
	return (a or 0) + ((b or 1) - (a or 0)) * self.s / 2147483647
end
function Random:NextInteger(a, b)
	return math.min(b, a + math.floor(self:NextNumber() * (b - a + 1)))
end

-------------------------------------------------------------------------------
-- The game's modules, loaded from src
-------------------------------------------------------------------------------
local stubs = {}
local loaded = {}
local env
local function node(path)
	return setmetatable({ Name = string.match(path, "[^/]+$") }, {
		__index = function(_, key)
			if key == "Parent" then
				return node((string.gsub(path, "/[^/]+$", "")))
			elseif key == "FindFirstChild" or key == "WaitForChild" then
				return function(_, name)
					return if fs.isFile(path .. "/" .. name .. ".luau") or fs.isDir(path .. "/" .. name) then node(path .. "/" .. name) else nil
				end
			elseif key == "path" then
				return path
			end
			return node(path .. "/" .. key)
		end,
	})
end
-- Lune's parts have no Position. What the builders call the parts they ask for it:
local PART_NAMES = { "part", "void", "throat", "board", "glow", "d" }
local function load(module)
	local path = module.path
	if stubs[module.Name] then
		return stubs[module.Name]
	end
	if not loaded[path] then
		local own = table.clone(env)
		own.script = node(path)
		local file = if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
		local source = fs.readFile(file)
		for _, name in PART_NAMES do
			source = string.gsub(source, "%f[%w_]" .. name .. "%.Position", name .. ".CFrame.Position")
		end
		loaded[path] = { luau.load(source, { debugName = file, environment = own, injectGlobals = true })() }
	end
	return loaded[path][1]
end

local assets = Instance.new("Folder")
assets.Name = "Assets"
local replicated = { Shared = node("src/shared") }
function replicated:FindFirstChild(name)
	return if name == "Assets" then assets elseif name == "Shared" then self.Shared else nil
end
replicated.WaitForChild = replicated.FindFirstChild
local caveLayout
local voxelChunks = 0
-- The rock: how full each block of 4 studs is, by its place counted from the lowest corner.
local NX, NY, NZ = 96, 64, 1024
local LOW = Vector3.new(-192, -32, -3840)
local full: { [number]: number } = {}
local made: { [number]: string } = {} -- and its material
local bore: any = nil -- the hole in the rock for the rocket's shaft. The shaft closes it, so the rock counts as whole
local terrain = {
	FillCylinder = function(_, at, height, radius)
		assert(bore == nil, "one hole only")
		bore = { at = at, height = height, radius = radius }
	end,
	WriteVoxels = function(_, region, _, mat, occ)
		voxelChunks += 1
		assert(#mat == 32)
		local corner = (caveLayout.toLocal(region.CFrame.Position - region.Size / 2) - LOW) / 4
		local cx, cy, cz = math.round(corner.X), math.round(corner.Y), math.round(corner.Z)
		for i, plane in occ do
			for j, row in plane do
				local at = ((cx + i - 1) * NY + cy + j - 1) * NZ + cz
				for k, v in row do
					if v > 0 then
						full[at + k - 1] = v
						made[at + k - 1] = mat[i][j][k].Name
					end
				end
			end
		end
	end,
}

-- Where the open air of the cave gets to from the hub: nil if the rock closes it in all
-- round, or the zones (0 = hub) in which it reaches the sky.
local function leaks(): { number }?
	local found: { [number]: boolean } = {}
	local start = (Vector3.new(0, 8, 0) - LOW) / 4
	local first = (math.floor(start.X) * NY + math.floor(start.Y)) * NZ + math.floor(start.Z)
	local seen, queue, head = { [first] = true }, { first }, 1
	local STEPS = {} -- also across corners, where two blocks of rock only just touch
	for dx = -1, 1 do
		for dy = -1, 1 do
			for dz = -1, 1 do
				if dx ~= 0 or dy ~= 0 or dz ~= 0 then
					table.insert(STEPS, (dx * NY + dy) * NZ + dz)
				end
			end
		end
	end
	while head <= #queue do
		local at = queue[head]
		head += 1
		local z = at % NZ
		local y = at // NZ % NY
		local x = at // NZ // NY
		local px, pz = LOW.X + (x + 0.5) * 4, LOW.Z + (z + 0.5) * 4
		-- Outside: behind the ceiling, or past the rock at the side.
		if LOW.Y + y * 4 > caveLayout.ceilingHeight(px, pz) + 4 or caveLayout.floorDistance(px, pz) >= caveLayout.EDGE_WIDTH then
			found[if pz > caveLayout.BARRIER_Z then 0 else caveLayout.zoneOfZ(pz).id] = true
			continue
		end
		for _, step in STEPS do
			local to = at + step
			if not seen[to] and (full[to] or 0) < 0.5 then
				seen[to] = true
				table.insert(queue, to)
			end
		end
	end
	local list = {}
	for zone in found do
		table.insert(list, zone)
	end
	table.sort(list)
	return if #list > 0 then list else nil
end
-- The rock as Studio builds it from the voxels: the floor 2 studs above the heights in the
-- Layout (measured), and the ceiling taken to be as much below. A ray that starts in rock
-- finds nothing.
local OFF = 2
local place = {
	FindFirstChildOfClass = function()
		return terrain
	end,
	Raycast = function(_, from, way)
		local at = caveLayout.toLocal(from)
		if caveLayout.floorDistance(at.X, at.Z) >= caveLayout.EDGE_WIDTH then
			return nil
		end
		local floor, ceiling = caveLayout.groundHeight(at.X, at.Z) + OFF, caveLayout.ceilingHeight(at.X, at.Z) - OFF
		local top = math.max(floor, ceiling + caveLayout.ROOF_THICKNESS)
		local y = if way.Y < 0 then (if at.Y >= top then top elseif at.Y >= floor and at.Y <= ceiling then floor else nil)
			elseif at.Y >= floor and at.Y <= ceiling then ceiling
			else nil
		return if y then { Position = caveLayout.toWorld(at.X, y, at.Z) } else nil
	end,
}
env = {
	Instance = Instance, CFrame = CFrame, Vector3 = Vector3, Vector2 = roblox.Vector2, Color3 = roblox.Color3, Enum = roblox.Enum, UDim2 = roblox.UDim2, UDim = roblox.UDim,
	Font = roblox.Font, NumberRange = roblox.NumberRange, NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
	ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint, Region3 = roblox.Region3,
	RaycastParams = { new = function()
		return {}
	end },
	Random = Random, workspace = place, require = load, task = { wait = function() end },
	warn = function(...)
		print("warn:", ...)
	end,
	game = {
		GetService = function(_, name)
			return if name == "ReplicatedStorage" then replicated else place
		end,
	},
}

-------------------------------------------------------------------------------
-- Stand-ins for the models, at the size and place they have in the file
-------------------------------------------------------------------------------
local shelf = Instance.new("Folder")
shelf.Name = "World2"
shelf.Parent = assets
local triangles = {} -- of each model
local packs = "assets/World2"
for _, a in process.args do
	if string.sub(a, 1, 8) == "--packs=" then
		packs = string.sub(a, 9)
	end
end
for _, file in if fs.isDir(packs) then fs.readDir(packs) else {} do
	if not string.match(file, "%.glb$") then
		continue
	end
	local data = fs.readFile(packs .. "/" .. file)
	local js = serde.decode("json", string.sub(data, 21, 20 + string.unpack("<I4", data, 13)))
	local models = {}
	for _, n in js.nodes do
		if n.mesh then
			local model, part = string.match(n.name, "^(.-)__(.+)$")
			local at, prim = n.translation or { 0, 0, 0 }, js.meshes[n.mesh + 1].primitives[1]
			local a = js.accessors[prim.attributes.POSITION + 1]
			models[model] = models[model] or {}
			models[model][part] = { Vector3.new(a.min[1] + at[1], a.min[2] + at[2], a.min[3] + at[3]), Vector3.new(a.max[1] + at[1], a.max[2] + at[2], a.max[3] + at[3]) }
			triangles[model] = (triangles[model] or 0) + js.accessors[prim.indices + 1].count / 3
		end
	end
	for name, parts in models do
		local m = Instance.new("Model")
		m.Name = name
		for part, box in parts do
			local p = Instance.new("MeshPart")
			p.Name, p.Size, p.CFrame, p.Anchored = part, box[2] - box[1], CFrame.new((box[1] + box[2]) / 2), true
			p.Parent = m
		end
		local lo, hi = bounds(partsOf(m), CFrame.new())
		m:SetAttribute("TestPivot", CFrame.new((lo.X + hi.X) / 2, lo.Y, (lo.Z + hi.Z) / 2))
		m.Parent = shelf
	end
end

-------------------------------------------------------------------------------
caveLayout = load(node("src/shared/Config/World2Layout"))
local world = Instance.new("Folder")
load(node("src/server/World/World2")).build(world)
local cave = world:FindFirstChild("World2")
local Layout = caveLayout
check(cave ~= nil and voxelChunks > 0, "World 2 is built")

local placed, zones = {}, {}
for i in Layout.ZONES do
	zones[i] = { triangles = 0, lights = 0, models = 0 }
end
local FOLDERS = { "Cliffs", "Tunnels", "Rocks", "Props", "Hanging", "Small", "Hub", "Gate", "Paths" }
local inTrail, inLane, inRoof, loosePillars, sunk, loose, inGate = {}, {}, {}, {}, {}, {}, {}
for _, folder in FOLDERS do
	for _, m in cave[folder]:GetChildren() do
		local name = m:GetAttribute("AssetName")
		if not name then
			continue
		end
		local lo, hi = bounds(partsOf(m), CFrame.new())
		local at = Layout.toLocal((lo + hi) / 2)
		local low, high = Layout.toLocal(lo), Layout.toLocal(hi)
		local pivot = getPivot(m)
		local spot = Layout.toLocal(pivot.Position)
		table.insert(placed, { name = name, folder = folder, at = { spot.X, spot.Y, spot.Z }, yaw = math.atan2(-pivot.LookVector.X, -pivot.LookVector.Z), scale = m:GetScale() })
		local count = zones[Layout.zoneOfZ(at.Z).id]
		count.models += 1
		count.triangles += triangles[name] or 0
		for _, d in m:GetDescendants() do
			if d:IsA("PointLight") then
				count.lights += 1
			end
		end
		local flat = true -- nothing to bump into: the player walks through it
		for _, part in partsOf(m) do
			flat = flat and not part.CanCollide
		end
		-- Everything but what hangs stands on the floor the player sees.
		if folder ~= "Hanging" and name ~= "W2_Rocket" and Layout.floorDistance(spot.X, spot.Z) <= 4 and math.abs(spot.Y - OFF) > 0.6 then
			table.insert(sunk, string.format("%s (at %.1f, floor %.1f)", name, spot.Y, OFF))
		end
		-- The rocks along the walls leave every gate free.
		for _, zone in if folder == "Cliffs" then Layout.ZONES else {} do
			local dx, dz = math.max(low.X, -high.X, 0), math.max(low.Z - zone.top, zone.top - high.Z, 0)
			if dx < Layout.BARRIER_WIDTH / 2 - 2 and dz < 2 then
				table.insert(inGate, string.format("%s at %.0f, %.0f", name, spot.X, spot.Z))
			end
		end
		if folder == "Paths" and high.Y < OFF + 0.05 then
			table.insert(sunk, name .. " is under the floor")
		end
		if folder == "Hanging" and high.Y < Layout.ceilingHeight(spot.X, spot.Z) - OFF then
			table.insert(loose, name)
		end
		if folder == "Props" and not flat then
			local across = string.find(name, "Arch") or string.find(name, "Gate")
			local radius = math.min(high.X - low.X, high.Z - low.Z) / 2
			if not across and at.Z < -60 and math.abs(at.X - Layout.trailX(at.Z)) < 7 + radius then
				table.insert(inTrail, name)
			end
			if not across and Layout.inTunnelLane(at.X, at.Z, 0) then
				table.insert(inLane, name)
			end
			local over = high.Y - (Layout.ceilingHeight(at.X, at.Z) - OFF)
			if string.find(name, "Pillar") then -- holds the roof up, so it has to meet it
				if over < 0 or over > 4 then
					table.insert(loosePillars, string.format("%s (%.0f past the ceiling)", name, over))
				end
			-- The gem walls are rock themselves: their tops may run on into it, and the roof comes down onto the Breakthrough's.
			elseif over > (if string.find(name, "GemWall") then 3 elseif string.find(name, "BreakWall") or name == "W2_BreakBreachArch" then 16 else 1) then
				table.insert(inRoof, string.format("%s (%.0f high, ceiling %.0f)", name, high.Y, Layout.ceilingHeight(at.X, at.Z)))
			end
		end
	end
end
-- The portal stands beside the way out of the tunnel to World 1, where players arrive.
local portalAt, arriveAt = Layout.toLocal(Layout.PORTAL_CFRAME.Position), Layout.toLocal(Layout.ARRIVAL_CFRAME.Position)
local entryAt = Layout.toLocal(Layout.ENTRY_ARRIVAL_CFRAME.Position)
local inPortal = {}
for _, folder in FOLDERS do
	for _, m in cave[folder]:GetChildren() do
		if m:GetAttribute("AssetName") and folder ~= "Paths" and folder ~= "Small" then
			local pivot = getPivot(m)
			for _, part in partsOf(m) do
				local lo, hi = bounds({ part }, pivot) -- in its own directions: the wall rocks are long
				for spot, clear in if part.CanCollide then { [portalAt] = 12, [arriveAt] = 5, [entryAt] = 5 } else {} do
					local at = pivot:PointToObjectSpace(Layout.toWorld(spot.X, OFF, spot.Z))
					local dx, dz = math.max(lo.X - at.X, at.X - hi.X, 0), math.max(lo.Z - at.Z, at.Z - hi.Z, 0)
					if math.sqrt(dx * dx + dz * dz) < clear and lo.Y + pivot.Position.Y < Layout.ORIGIN.Y + OFF + 24 then
						local where = Layout.toLocal(pivot.Position)
						table.insert(inPortal, string.format("%s %s (%s) at %.0f, %.0f", m:GetAttribute("AssetName"), part.Name, folder, where.X, where.Z))
					end
				end
			end
		end
	end
end
check(#inPortal == 0, "nothing stands where the portal is, or where players arrive " .. table.concat(inPortal, ", "))
for _, spot in { Layout.PORTAL_CFRAME, Layout.ARRIVAL_CFRAME, Layout.ENTRY_ARRIVAL_CFRAME } do
	check(Layout.zoneAt(spot.Position) == 0, "in the hub")
end
check(Layout.floorDistance(portalAt.X, portalAt.Z) < -8 and Layout.floorDistance(arriveAt.X, arriveAt.Z) < -8, "both are out on the floor")
-- Out of the tunnel into the hub nothing invisible is in the way, and it ends before the dark.
local function walled(x, z)
	for _, wall in cave.Boundary:GetChildren() do
		local at, half = wall.CFrame:PointToObjectSpace(Layout.toWorld(x, wall.CFrame.Position.Y, z)), wall.Size / 2
		if math.abs(at.X) < half.X + 1 and math.abs(at.Z) < half.Z + 1 then
			return true
		end
	end
	return false
end
local free = true
for z = 0, Layout.ENTRY.last - 2 do
	free = free and not walled(0, z) and not walled(-3, z) and not walled(3, z)
end
check(free, "the way from the tunnel to the hub is open")
check(walled(0, Layout.ENTRY.last) and walled(Layout.ENTRY.halfWidth, entryAt.Z) and walled(-Layout.ENTRY.halfWidth, entryAt.Z), "and the tunnel keeps players in")
local barriers = 0
for _, d in cave:GetDescendants() do
	if d.Name == "Words" then
		check(d.CFrame.Position.Y > OFF + 5, "words on a barrier are at eye height")
	elseif string.match(d.Name, "^Zone%dBarrier$") then
		barriers += if math.abs(d.CFrame.Position.Y - d.Size.Y / 2 - OFF) < 0.1 then 1 else 0
	end
end
check(barriers == #Layout.ZONES, "every barrier stands on the floor")
check(#sunk == 0, "everything stands on the floor " .. table.concat(sunk, ", ", 1, math.min(#sunk, 8)))
check(#inGate == 0, "no wall rock stands in a gate " .. table.concat(inGate, ", "))
check(#loose == 0, "what hangs reaches the ceiling " .. table.concat(loose, ", "))
check(#inTrail == 0, "nothing stands on the trail " .. table.concat(inTrail, ", "))
check(#inLane == 0, "nothing stands in front of a tunnel " .. table.concat(inLane, ", "))
check(#inRoof == 0, "nothing reaches into the ceiling " .. table.concat(inRoof, ", "))
check(#loosePillars == 0, "every pillar meets the ceiling " .. table.concat(loosePillars, ", "))
for i, zone in Layout.ZONES do
	local z = zones[i]
	print(string.format("      Zone %d %s: %d models, %d triangles, %d lights", i, zone.name, z.models, z.triangles, z.lights))
	check(z.triangles <= MAX_TRIANGLES and z.lights <= MAX_LIGHTS, "Zone " .. i .. " is light enough for phones")
end
-- The rocket to World 3: room to walk round its court and up its stair, and a free way up into
-- the shaft, whose upper end is in the rock on every side.
do
	local function boxOf(m)
		local lo, hi = bounds(partsOf(m), CFrame.new())
		return Layout.toLocal(lo), Layout.toLocal(hi)
	end
	local rocket, shaft = cave.Props:FindFirstChild("W2_Rocket"), cave.Hanging:FindFirstChild("W2_RocketShaft")
	local prompt = nil
	for _, d in cave.Props:GetDescendants() do
		if d:IsA("ProximityPrompt") and d:HasTag("FV_RocketPrompt") then
			prompt = d
		end
	end
	check(rocket ~= nil and shaft ~= nil and prompt ~= nil and cave.Props:FindFirstChild("W2_RocketPad") ~= nil, "the rocket stands in its court")
	if rocket and shaft and prompt then
		local frame = getPivot(rocket)
		local at = Layout.toLocal(frame.Position)
		local _, nose = boxOf(rocket)
		local mouth, crown = boxOf(shaft)
		local free, buried = nose.Y < mouth.Y - 5, true
		for i = 0, 23 do
			local dx, dz = math.sin(i / 24 * math.pi * 2), math.cos(i / 24 * math.pi * 2)
			free = free and Layout.ceilingHeight(at.X + dx * 9, at.Z + dz * 9) - OFF > mouth.Y
			buried = buried and crown.Y > Layout.ceilingHeight(at.X + dx * 11, at.Z + dz * 11)
		end
		check(free, "nothing is in the rocket's way up to the shaft")
		-- The shaft: its wall hides the edge of the hole in the rock, and its lid the end of it.
		local lid = Layout.toLocal((shaft:FindFirstChild("Shade") :: any).CFrame.Position).Y
		local bottom = Layout.toLocal(bore.at.Position).Y - bore.height / 2
		local inner, outer = string.match(fs.readFile("assets/blender/world2_rocketshaft.py"), "INNER, OUTER = ([%d%.]+), ([%d%.]+)")
		check(bore.radius - 5 > tonumber(inner) :: number and bore.radius <= tonumber(outer) :: number, "the edge of the hole in the rock is between the two walls of the shaft")
		check(bottom <= mouth.Y + 0.1 and bottom + bore.height > lid + 3, "and its end is behind the lid")
		local lowest, highest = math.huge, -math.huge
		for i = 0, 23 do
			for r = 17, 24, 3.5 do
				local h = Layout.ceilingHeight(at.X + math.sin(i / 24 * math.pi * 2) * r, at.Z + math.cos(i / 24 * math.pi * 2) * r)
				lowest, highest = math.min(lowest, h), math.max(highest, h)
			end
		end
		check(highest - lowest < 3 and lowest > mouth.Y + 20, string.format("as much of the shaft shows on every side (%.1f to %.1f)", lowest - OFF - mouth.Y, highest - OFF - mouth.Y))
		-- The rigs: every joint at rest leaves its part where the model has it.
		local joints, off, loose = 0, 0, {}
		for _, m in { rocket, shaft } do
			for _, d in m:GetDescendants() do
				if d:IsA("Motor6D") or d:IsA("Weld") then
					joints += if d:IsA("Motor6D") then 1 else 0
					off = math.max(off, ((d.Part0.CFrame * d.C0 * d.C1:Inverse()).Position - d.Part1.CFrame.Position).Magnitude)
				elseif d:IsA("BasePart") and not d.Anchored and not (d:FindFirstChildOfClass("Motor6D") or d:FindFirstChildOfClass("Weld")) then
					table.insert(loose, d.Name)
				end
			end
		end
		check(joints == 14 and off < 0.01 and #loose == 0, "the hatch, the flames and the roof doors hang on their joints " .. joints .. " " .. table.concat(loose, ", "))
		-- The passenger's camera: over the floor, and not inside anything.
		local shots = load(node("src/client/RocketShots"))
		local blind = {}
		for t = 0, 16.8, 0.2 do
			local h = if t > 11.5 then math.min(160, 6.3 * (t - 11.5) ^ 2) else 0
			local eye = shots.at(t, 2 + h)
			local spot = Layout.toLocal(frame * CFrame0.new(eye - Vector3.new(0, 2, 0)).Position)
			for _, folder in { "Props", "Hanging", "Cliffs", "Rocks" } do
				for _, m in cave[folder]:GetChildren() do
					local lo, hi = boxOf(m)
					if not string.find(m:GetAttribute("AssetName") or "Rocket", "Rocket") and spot.X > lo.X - 1 and spot.X < hi.X + 1 and spot.Y > lo.Y - 1 and spot.Y < hi.Y + 1 and spot.Z > lo.Z - 1 and spot.Z < hi.Z + 1 then
						blind[m:GetAttribute("AssetName") .. " " .. t] = true
					end
				end
			end
			for _, m in cave.Tunnels:GetChildren() do -- their boxes hold the open space in front of the mouth too
				local mouth = Layout.toLocal(getPivot(m).Position)
				if (mouth - spot).Magnitude < 21 then
					blind[m.Name .. " " .. t] = true
				end
			end
			if spot.Y < Layout.groundHeight(spot.X, spot.Z) + 3 or (spot.Y < 60 and spot.Y > Layout.ceilingHeight(spot.X, spot.Z) - 4) then
				blind["rock " .. t] = true
			end
		end
		local list = {}
		for name in blind do
			table.insert(list, name)
		end
		check(#list == 0, "the camera of the launch has a clear view " .. table.concat(list, ", "))
		check(buried, "the shaft ends in the rock on every side")
		-- The dais, and the stair with some room round it
		local spots = { { at, 14.5 } }
		for ahead = 16, 32, 4 do
			table.insert(spots, { at + frame:VectorToWorldSpace(Vector3.new(0, 0, ahead)), 5 })
		end
		local close = {}
		for _, m in cave.Props:GetChildren() do
			local name = m:GetAttribute("AssetName")
			if not name or string.find(name, "Rocket") then
				continue
			end
			local solid = false
			for _, part in partsOf(m) do
				solid = solid or part.CanCollide
			end
			local lo, hi = boxOf(m)
			for _, spot in if solid then spots else {} do
				local dx, dz = math.max(lo.X - spot[1].X, spot[1].X - hi.X, 0), math.max(lo.Z - spot[1].Z, spot[1].Z - hi.Z, 0)
				if math.sqrt(dx * dx + dz * dz) < spot[2] then
					table.insert(close, name)
					break
				end
			end
		end
		check(#close == 0, "nothing stands in the rocket's court " .. table.concat(close, ", "))
		local door = frame:PointToObjectSpace(prompt.Parent.CFrame.Position)
		check(math.abs(door.X) < 0.1 and door.Z > 6 and door.Z < 12 and door.Y > 9 and door.Y < 13, "the prompt is at the rocket's door")
	end
end
local sky = leaks()
check(sky == nil, "no sky shows between the rocks " .. (if sky then "(zones " .. table.concat(sky, ", ") .. ")" else ""))
local open = true
for z = Layout.BARRIER_Z - 4, Layout.VALLEY_END_Z + 4, -4 do
	open = open and Layout.ceilingHeight(Layout.trailX(z), z) > 34 and Layout.groundHeight(Layout.trailX(z), z) == 0
end
check(open, "the trail is level, with room overhead, all the way")

local out = process.args[1]
if out and string.sub(out, 1, 2) ~= "--" then
	local sceneries = {}
	for i in Layout.ZONES do
		sceneries[i] = load(node("src/server/World/World2/Zone" .. i))
	end
	local function pastBeyond(z)
		local zone = Layout.zoneOfZ(z)
		local beyond = sceneries[zone.id].beyond
		return beyond and z < zone.top - beyond.along
	end
	local colorOf = {}
	for material, color in load(node("src/server/World/Atmosphere")).MATERIAL_COLORS do
		colorOf[material.Name] = { color.R, color.G, color.B }
	end
	-- The colour of the first rock from height y on, going up or down.
	local function colorFrom(x, y, z, way)
		local column = math.floor((x - LOW.X) / 4) * NY
		local row = math.floor((z - LOW.Z) / 4)
		for j = math.floor((y - LOW.Y) / 4), if way > 0 then NY - 1 else 0, way do
			local name = made[(column + j) * NZ + row]
			if name then
				return colorOf[name]
			end
		end
		return false
	end
	local grid = {}
	for z = 88, Layout.VALLEY_END_Z - 40, -4 do
		for x = -124, 124, 4 do
			local d = Layout.floorDistance(x, z)
			if d < Layout.EDGE_WIDTH then
				table.insert(grid, { x, z, math.round(Layout.groundHeight(x, z) * 100) / 100, math.round(Layout.ceilingHeight(x, z) * 100) / 100, if math.abs(x - Layout.trailX(z)) + math.noise(x / 9, z / 9, 4.4) * 3 < 7 and z < 47 and not cave.Paths:FindFirstChildWhichIsA("Model") then 1 elseif d > 6 then 2 elseif pastBeyond(z) then 3 else 0, colorFrom(x, (Layout.groundHeight(x, z) + Layout.ceilingHeight(x, z)) / 2, z, -1), colorFrom(x, (Layout.groundHeight(x, z) + Layout.ceilingHeight(x, z)) / 2, z, 1) })
			end
		end
	end
	local looks = {}
	for i in Layout.ZONES do
		local s = sceneries[i]
		local function c(v)
			return { v.R, v.G, v.B }
		end
		local colors = {} -- by name: two of lune's enum items are never the same key
		for material, color in load(node("src/server/World/Atmosphere")).MATERIAL_COLORS do
			colors[material.Name] = color
		end
		looks[i] = { ambient = c(s.look.ambient), haze = c(s.look.haze), density = s.look.density, tint = c(s.look.tint), floor = c(colors[s.floor.Name]), wall = c(colors[s.wall.Name]), trail = c(colors.Ground), beyond = if s.beyond then c(colors[s.beyond.floor.Name]) else nil }
	end
	-- Every block of rock, for the picture's walls and ceiling: how full, and of which material.
	local names, numbers, cells = {}, {}, buffer.create(NX * NY * NZ * 2)
	for at, v in full do
		local name = made[at]
		if not numbers[name] then
			table.insert(names, { name, colorOf[name] })
			numbers[name] = #names
		end
		if at >= 0 and at < NX * NY * NZ then
			buffer.writeu8(cells, at * 2, math.round(v * 255))
			buffer.writeu8(cells, at * 2 + 1, numbers[name])
		end
	end
	fs.writeFile((string.gsub(out, "%.json$", "") .. ".rock"), cells)
	fs.writeFile(out, serde.encode("json", { rock = { size = { NX, NY, NZ }, low = { LOW.X, LOW.Y, LOW.Z }, materials = names }, placed = placed, grid = grid, looks = looks }))
end
process.exit(if failed == 0 then 0 else 1)
