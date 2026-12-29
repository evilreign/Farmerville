-- The Blender props in the place of the part-built ones (src/server/World/VillageProps.luau).
--   lune run tests/village_props/check.luau [dump.json]
-- Builds the real village and market with stand-ins of the right size for the
-- imported models, swaps, and checks that nothing part-built is left, that each new
-- prop stands where the old one stood, that signs keep their text, that a second
-- swap changes nothing, and that nothing at all happens while the pack is missing.
-- With a file name it also writes every part before and after, to draw a picture from.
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
	if not m:IsA("Model") then
		return m.CFrame
	end
	local root = m.PrimaryPart
	return if root then root.CFrame * (root.PivotOffset or CFrame.new()) else m:GetAttribute("TestPivot") or CFrame.new()
end
local function pivotTo(m, cf)
	local change = cf * getPivot(m):Inverse()
	for _, p in partsOf(m) do
		p.CFrame = change * p.CFrame
	end
	if not m.PrimaryPart then
		m:SetAttribute("TestPivot", cf)
	end
end
roblox.implementMethod("PVInstance", "GetPivot", getPivot)
roblox.implementMethod("PVInstance", "PivotTo", pivotTo)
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
local stubs = { StallGoods = { dress = function() end } }
local loaded = {}
local env
local function node(path)
	local self = { Name = string.match(path, "[^/]+$") }
	return setmetatable(self, {
		__index = function(_, key)
			if key == "Parent" then
				return node((string.gsub(path, "/[^/]+$", "")))
			elseif key == "FindFirstChild" or key == "WaitForChild" then
				return function(_, name)
					return if fs.isFile(path .. "/" .. name .. ".luau") or fs.isDir(path .. "/" .. name) then node(path .. "/" .. name) else nil
				end
			elseif key == "IsA" then
				return function(_, class)
					return class == "ModuleScript"
				end
			elseif key == "path" then
				return path
			end
			return node(path .. "/" .. key)
		end,
	})
end
local function load(module)
	local path = module.path
	if stubs[module.Name] then
		return stubs[module.Name]
	end
	if not loaded[path] then
		local own = table.clone(env)
		own.script = node(path)
		loaded[path] = { luau.load(fs.readFile(path .. ".luau"), { debugName = path, environment = own, injectGlobals = true })() }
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
local place = Instance.new("Folder")
local quiet = setmetatable({}, {
	__index = function()
		return function()
			return nil
		end
	end,
})
env = {
	Instance = Instance, CFrame = CFrame, Vector3 = Vector3, Vector2 = roblox.Vector2, Color3 = roblox.Color3, Enum = roblox.Enum, UDim2 = roblox.UDim2, UDim = roblox.UDim,
	Font = roblox.Font, NumberRange = roblox.NumberRange, NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
	ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint, Rect = roblox.Rect, Region3 = roblox.Region3, PhysicalProperties = roblox.PhysicalProperties,
	Random = Random, workspace = place, require = load, task = { wait = function() end, spawn = function() end, defer = function() end, delay = function() end },
	warn = function(...)
		print("warn:", ...)
	end,
	game = {
		GetService = function(_, name)
			return if name == "ReplicatedStorage" then replicated elseif name == "Workspace" then place else quiet
		end,
	},
}

-------------------------------------------------------------------------------
-- Stand-ins for the imported models, at the size and place they have in the file
-------------------------------------------------------------------------------
local function category(name)
	local f = Instance.new("Folder")
	f.Name = name
	f.Parent = assets
	return f
end
local function template(folder, name, parts)
	local m = Instance.new("Model")
	m.Name = name
	for part, box in parts do
		local p = Instance.new("MeshPart")
		p.Name = part
		p.Size = box[2] - box[1]
		p.CFrame = CFrame.new((box[1] + box[2]) / 2)
		p.Anchored = true
		p.Parent = m
	end
	local lo, hi = bounds(partsOf(m), CFrame.new())
	m:SetAttribute("TestPivot", CFrame.new((lo.X + hi.X) / 2, lo.Y, (lo.Z + hi.Z) / 2))
	m.Parent = folder
end
local function readGlb(path)
	local data = fs.readFile(path)
	local js = serde.decode("json", string.sub(data, 21, 20 + string.unpack("<I4", data, 13)))
	local models = {}
	for _, n in js.nodes do
		if n.mesh then
			local at = n.translation or { 0, 0, 0 }
			local lo, hi
			for _, prim in js.meshes[n.mesh + 1].primitives do
				local a = js.accessors[prim.attributes.POSITION + 1]
				local l, h = Vector3.new(a.min[1] + at[1], a.min[2] + at[2], a.min[3] + at[3]), Vector3.new(a.max[1] + at[1], a.max[2] + at[2], a.max[3] + at[3])
				lo, hi = if lo then lo:Min(l) else l, if hi then hi:Max(h) else h
			end
			local model, part = string.match(n.name, "^(.-)__(.+)$")
			if not model then
				model, part = string.match(path, "([^/]+)%.glb$"), n.name
			end
			models[model] = models[model] or {}
			models[model][part] = { lo, hi }
		end
	end
	return models
end

local props = category("Props")
-- What the world was baked with: plants, the buildings and the market's own props.
for folder, into in { Props = props, Buildings = category("Buildings"), Flowers = category("Flowers"), Trees = category("Trees") } do
	for _, file in fs.readDir("assets/" .. folder) do
		if string.match(file, "%.glb$") and not string.match(file, "^FarmPack_") then
			for name, parts in readGlb("assets/" .. folder .. "/" .. file) do
				template(into, name, parts)
			end
		end
	end
end

-------------------------------------------------------------------------------
-- The world as it was baked
-------------------------------------------------------------------------------
local world = Instance.new("Folder")
world.Name = "World"
world.Parent = place
local shared = replicated.Shared
load(node("src/server/World/Village")).build(world)
load(node("src/server/World/Market")).build(world)
load(shared.Util.Style).apply(world)
check(world:FindFirstChild("Village") ~= nil and world:FindFirstChild("Market") ~= nil, "the village and the market are built")

local KINDS = { "Barrel", "Crate", "HayBale", "MilkChurn", "Cart", "Trough", "Bench", "FlowerPot", "Planter", "Mailbox", "Signpost", "RailFence", "VegetableGarden", "Orchard", "CafeTable", "WaterTrough", "RoundBales", "SteppingStone" }
local function look()
	local seen = { count = {}, at = {}, parts = 0, basic = {}, text = 0, flowers = {} }
	for _, d in world:GetDescendants() do
		if d:IsA("BasePart") then
			seen.parts += 1
		end
		if d:IsA("SurfaceGui") and d:FindFirstAncestor("Signposts") then
			seen.text += 1
		end
		if d:GetAttribute("AssetCategory") == "Flowers" then
			table.insert(seen.flowers, getPivot(d).Position)
		end
		if table.find(KINDS, d.Name) and (d:IsA("Model") or d.Name == "SteppingStone") then
			seen.count[d.Name] = (seen.count[d.Name] or 0) + 1
			seen.at[d.Name] = seen.at[d.Name] or {}
			if d:IsA("Model") then
				-- Without its Root: how big it is, and where.
				local seenParts = {}
				for _, p in partsOf(d) do
					if p.Name ~= "Root" and p.Transparency < 1 then
						table.insert(seenParts, p)
						if not p:IsA("MeshPart") then
							seen.basic[d.Name] = (seen.basic[d.Name] or 0) + 1
						end
					end
				end
				local lo, hi = bounds(seenParts, CFrame.new())
				table.insert(seen.at[d.Name], { lo = lo, hi = hi, pivot = getPivot(d).Position })
			else
				table.insert(seen.at[d.Name], { lo = d.CFrame.Position - Vector3.one, hi = d.CFrame.Position + Vector3.one, pivot = d.CFrame.Position })
				if not d:IsA("MeshPart") then
					seen.basic.SteppingStone = (seen.basic.SteppingStone or 0) + 1
				end
			end
		end
	end
	return seen
end
local function dump()
	local out = {}
	for _, d in world:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 1 then
			local asset = d:FindFirstAncestorWhichIsA("Model")
			local c = { d.CFrame:GetComponents() }
			table.insert(out, {
				name = d.Name,
				model = if asset then asset.Name else "",
				asset = if asset then asset:GetAttribute("AssetName") else nil,
				shape = if d:IsA("MeshPart") then "Mesh" elseif d:IsA("WedgePart") then "Wedge" elseif d.Shape == roblox.Enum.PartType.Cylinder then "Cylinder" elseif d.Shape == roblox.Enum.PartType.Ball then "Ball" else "Block",
				size = { d.Size.X, d.Size.Y, d.Size.Z },
				cf = c,
				color = { d.Color.R, d.Color.G, d.Color.B },
				alpha = 1 - d.Transparency,
			})
		end
	end
	return out
end

local VillageProps = load(node("src/server/World/VillageProps"))
local before = look()
local list = {}
for _, kind in KINDS do
	table.insert(list, string.format("%d %s", before.count[kind] or 0, kind))
end
print("      " .. table.concat(list, ", "))
for _, kind in KINDS do
	if kind ~= "Cart" and kind ~= "Bench" then
		check((before.basic[kind] or 0) > 0, kind .. " is in the world, built from parts")
	end
end

check(VillageProps.swap(world) == 0 and look().parts == before.parts, "without the pack nothing is touched")

local models = readGlb("assets/Props/FarmPack_Village.glb")
for name, parts in models do
	template(props, name, parts)
end
local missing = {}
for _, name in VillageProps.MODELS do
	if not models["Prop_" .. name] then
		table.insert(missing, name)
	end
end
check(#missing == 0 and VillageProps.ready(), "every model it asks for is in the file " .. table.concat(missing, ", "))

local pictures = { before = dump() }
local swapped = VillageProps.swap(world)
local after = look()
pictures.after = dump()
print(string.format("      %d swapped, %d parts before, %d after, %d flowers fewer", swapped, before.parts, after.parts, #before.flowers - #after.flowers))
check(after.parts < before.parts, "the world has fewer parts")
check(after.text == before.text and after.text > 0, "every sign has its text")
local stuck = 0
for _, kind in { "FlowerPot", "Planter" } do
	for _, pot in after.at[kind] do
		for _, f in after.flowers do
			if f.X > pot.lo.X and f.X < pot.hi.X and f.Z > pot.lo.Z and f.Z < pot.hi.Z then
				stuck += 1
			end
		end
	end
end
check(stuck == 0, "no old flowers are left in the new pots and planters")
for _, kind in KINDS do
	local n = before.count[kind] or 0
	check(after.count[kind] == before.count[kind] and (after.basic[kind] or 0) == 0, string.format("%s: %d of them, none from parts", kind, n))
	-- Each still stands where one stood: same pivot, and about the same room taken up.
	local worst, off = 0, 0
	for _, b in before.at[kind] or {} do
		local best, match = math.huge, nil
		for _, a in after.at[kind] or {} do
			local d = (Vector3.new(a.pivot.X, 0, a.pivot.Z) - Vector3.new(b.pivot.X, 0, b.pivot.Z)).Magnitude
			if d < best then
				best, match = d, a
			end
		end
		if not match then
			worst = math.huge
			continue
		end
		off = math.max(off, best)
		for _, axis in { "X", "Y", "Z" } do
			worst = math.max(worst, math.abs((match.lo[axis] + match.hi[axis] - b.lo[axis] - b.hi[axis]) / 2), math.abs(match.lo.Y - b.lo.Y))
		end
	end
	check(off < (if kind == "Cart" then 0.8 else 0.7) and worst < (if kind == "Cart" then 1.6 else 1.2), string.format("%s: at most %.2f from the old spot, middle %.2f", kind, off, worst))
end

-- Players have to fit between the stools: the tables in the world collide by their shape.
local tables, open = 0, 0
for _, d in world:GetDescendants() do
	if d.Name == "CafeTable" and d:IsA("MeshPart") then
		tables += 1
		if d.CollisionFidelity == roblox.Enum.CollisionFidelity.PreciseConvexDecomposition then
			open += 1
		end
	end
end
check(tables == before.count.CafeTable and open == tables, string.format("%d of %d cafe tables collide by their shape", open, tables))

local again = VillageProps.swap(world)
local later = look()
check(again == 0 and later.parts == after.parts and later.text == after.text, "a second swap changes nothing (" .. again .. ")")

-- The farms' new gates (src/server/World/PlotSign.luau).
local PlotSign = load(node("src/server/World/PlotSign"))
local gates = world.Village.Gates
local stood = {}
for _, g in gates:GetChildren() do
	stood[g.Name] = getPivot(g)
end
check(PlotSign.swap(world) == 0, "without their pack the gates stay as they are")
for name, parts in readGlb("assets/Props/FarmPack_PlotGate.glb") do
	template(props, name, parts)
end
check(PlotSign.swap(world) == 6 and #gates:GetChildren() == 6, "all six gates are swapped")
for id = 1, 6 do
	local g = gates:FindFirstChild("PlotGate_" .. id)
	local here, was = getPivot(g), stood[g.Name]
	local lo, hi = bounds(partsOf(g), here)
	local board, lettering = g:FindFirstChild("PlotSign"), g:FindFirstChild("Lettering")
	check((here.Position - was.Position).Magnitude < 0.3 and math.abs(here.LookVector:Dot(was.LookVector)) > 0.999 and hi.X - lo.X < 35.4 and hi.Z - lo.Z < 3.1,
		string.format("gate %d stands where the old one stood, %.1f by %.1f by %.1f", id, hi.X - lo.X, hi.Y - lo.Y, hi.Z - lo.Z))
	local blo, bhi = bounds({ board }, here)
	local off, sides = 0, { 0, 0 }
	for _, letter in lettering:GetChildren() do
		local llo, lhi = bounds({ letter }, here)
		local front = (llo.Z + lhi.Z) / 2 > (blo.Z + bhi.Z) / 2
		sides[if front then 1 else 2] += 1
		off = math.max(off, math.abs(if front then llo.Z - bhi.Z else blo.Z - lhi.Z))
		if llo.X < blo.X or lhi.X > bhi.X or llo.Y < blo.Y or lhi.Y > bhi.Y then
			off = math.huge
		end
	end
	check(sides[1] == 5 and sides[2] == 5 and off < 0.01, string.format("gate %d has five letters flat on each side of its board", id))
	PlotSign.write(g, PlotSign.farm("Alex"))
	check(#g.Lettering:GetChildren() == 2 * 12, string.format("gate %d takes a player's name in their place", id))
end
check(PlotSign.swap(world) == 0, "a second swap leaves the gates alone")

-- The arrows to the portal (src/server/World/PortalSign.luau).
local PortalSign = load(node("src/server/World/PortalSign"))
local Layout, Course, Training = load(shared.Config.WorldLayout), load(shared.Training.LongCourse), load(shared.Config.TrainingLayout)
check(PortalSign.ensure(world) == 0, "without their model there are no signs to the portal")
for name, parts in readGlb("assets/Props/FarmPack_PortalSign.glb") do
	template(props, name, parts)
end
-- An importer may have turned the model any way round.
for turn = 0, 3 do
	local at, to = Vector3.new(30, 2, -40), Vector3.new(-50, 2, 90)
	local model = props.Prop_PortalSign
	pivotTo(model, CFrame.Angles(0, turn * math.pi / 2, 0) * getPivot(model))
	local s = PortalSign.spawn(at, to)
	local post, arrow = s:FindFirstChild("Post", true).CFrame.Position, s:FindFirstChild("Arrow", true).CFrame.Position
	local way = (arrow - post) * Vector3.new(1, 0, 1)
	check(way.Unit:Dot((to - at).Unit) > 0.999 and ((post - at) * Vector3.new(1, 0, 1)).Magnitude < 0.01, string.format("turned %d degrees in the file, a sign still stands on its spot and points right", turn * 90))
end
local signs, spots = world.Village.Signposts, Layout.PORTAL_SIGNS
check(PortalSign.ensure(world) == #spots, #spots .. " signs to the portal go up")
local farm = serde.decode("json", fs.readFile("tests/long_race/farm.json")).items
for _, spot in spots do
	local s = signs:FindFirstChild("PortalSign_" .. spot.name)
	local post, arrow = s:FindFirstChild("Post", true), s:FindFirstChild("Arrow", true)
	local here = post.CFrame.Position * Vector3.new(1, 0, 1)
	local to = Layout.PORTAL_CFRAME.Position - here
	local way = ((arrow.CFrame.Position - post.CFrame.Position) * Vector3.new(1, 0, 1)).Unit
	local path, course, thing = math.huge, math.huge, math.huge
	for reach = -4, 8, 2 do
		local p = here + way * reach
		if math.abs(reach) < 2 then
			path = math.min(path, Layout.distanceToPath(p.X, p.Z))
		end
		local along, off = Course.nearest(p.X, p.Z)
		local real = (Course.at(along).Position - p) * Vector3.new(1, 0, 1)
		course = math.min(course, math.max(math.abs(off), real.Magnitude))
		for _, row in farm do
			local box = CFrame.new(row[5], 0, row[6]) * CFrame.Angles(0, math.rad(row[10]), 0)
			local q = box:PointToObjectSpace(p)
			if row[8] > 4 and not string.find(row[2], "Tree") then
				thing = math.min(thing, Vector3.new(math.max(math.abs(q.X) - row[7] / 2, 0), 0, math.max(math.abs(q.Z) - row[9] / 2, 0)).Magnitude)
			end
		end
	end
	local solid = 0
	for _, p in partsOf(s) do
		solid += if p.CanCollide then 1 else 0
	end
	check(way:Dot(to.Unit) > 0.999 and path > 2 and course > Training.RAIL_OFFSET + 4 and thing > 0.8 and solid == 1,
		string.format("%s points at the portal, %.1f from a path, %.1f from the course's middle, %.1f from anything tall", spot.name, path, course, thing))
end
check(PortalSign.ensure(world) == 0, "a second time puts up no more")
-- A place that was saved with more of them, and one that was moved by hand.
local kept = signs.PortalSign_Spawn
pivotTo(kept, getPivot(kept) + Vector3.new(3, 0, 0))
local moved, others = getPivot(kept).Position, #signs:GetChildren()
for _, name in { "MarketNorth", "MarketWest" } do
	PortalSign.spawn(Vector3.new(26, 2, -69), Vector3.new(75, 2, 63), signs).Name = "PortalSign_" .. name
end
check(PortalSign.ensure(world) == 2 and #signs:GetChildren() == others and kept.Parent == signs and (getPivot(kept).Position - moved).Magnitude < 0.01,
	"signs that are off the list come down, and nothing else changes")

-- The arrow to the chicken run, from the same module.
for name, parts in readGlb("assets/Props/FarmPack_ChickenRunSign.glb") do
	template(props, name, parts)
end
check(PortalSign.ensure(world) == #Layout.CHICKEN_RUN_SIGNS and #signs:GetChildren() == others + #Layout.CHICKEN_RUN_SIGNS, "the sign to the chicken run goes up once its model is there, and the portal's stay")
for _, spot in Layout.CHICKEN_RUN_SIGNS do
	local s = signs:FindFirstChild("ChickenRunSign_" .. spot.name)
	local here = s:FindFirstChild("Post", true).CFrame.Position * Vector3.new(1, 0, 1)
	local way = ((s:FindFirstChild("Arrow", true).CFrame.Position - here) * Vector3.new(1, 0, 1)).Unit
	local to = Training.RACE_SIGN_UP.Position * Vector3.new(1, 0, 1) - here
	local course, solid = math.huge, 0
	for reach = -6, 8, 2 do
		local p = here + way * reach
		local _, off = Course.nearest(p.X, p.Z)
		course = math.min(course, math.abs(off))
	end
	for _, p in partsOf(s) do
		solid += if p.CanCollide then 1 else 0
	end
	local path = Layout.distanceToPath(here.X, here.Z)
	-- The trading post's counter stays in view of whoever walks up to it.
	local booth = Layout.TRADING_POST_CFRAME:PointToObjectSpace(here)
	local aside = math.deg(math.atan2(math.abs(booth.X), -booth.Z))
	check((s:FindFirstChild("Post", true).CFrame.Position * Vector3.new(1, 0, 1) - Vector3.new(spot.x, 0, spot.z)).Magnitude < 0.01 and way:Dot(to.Unit) > 0.999
		and path > 2 and course > Training.RAIL_OFFSET + 4 and aside > 40 and booth.Magnitude > Layout.TRADING_POST_RADIUS + 1.5 and solid == 1,
		string.format("%s points at the chicken run, %.1f from a path, %.1f from the course's middle, %d degrees aside of the trading post's front", spot.name, path, course, aside))
end
check(PortalSign.ensure(world) == 0, "a second time puts up no more of either")

-- The arena round the chicken run (src/server/World/ChickenArena.luau).
local Arena = load(node("src/server/World/ChickenArena"))
local training = world:FindFirstChild("Training")
if not training then
	training = Instance.new("Folder")
	training.Name = "Training"
	training.Parent = world
end
check(Arena.ensure(world) == 0, "without its models there is no arena")
for name, parts in readGlb("assets/Props/FarmPack_ChickenArena.glb") do
	template(props, name, parts)
end
local function things()
	local n = 0
	for _, name in { "Nature", "Village" } do
		local c = world:FindFirstChild(name)
		n += if c then #c:GetDescendants() else 0
	end
	return n
end
local had = things()
local plan = Training.arena()
check(Arena.ensure(world) == #plan and #training.ChickenArena:GetChildren() == #plan, #plan .. " pieces of the arena go up")
check(things() == had, "nothing in the village had to go for it")
do
	-- Each piece where Blender's own origin says: the shift is from the file.
	local wrong, off = {}, 0
	for i, model in training.ChickenArena:GetChildren() do
		local seen = {}
		for _, p in partsOf(model) do
			if p.Name ~= "Solid" then
				table.insert(seen, p)
			end
		end
		local lo, hi = bounds(seen, plan[i].cframe)
		local shift = Training.ARENA_SHIFT[plan[i].model]
		local err = math.max(math.abs((lo.X + hi.X) / 2 - shift.X), math.abs((lo.Z + hi.Z) / 2 - shift.Y))
		off = math.max(off, err)
		if err > 0.02 then
			wrong[plan[i].model] = true
		end
	end
	check(next(wrong) == nil, string.format("every piece stands right (%.3f off)", off))
	-- What you bump into: off the track and its fence, the farm paths, and what already stands there.
	local track, path, course, tall = math.huge, math.huge, math.huge, math.huge
	local entrance = math.huge
	for i, model in training.ChickenArena:GetChildren() do
		for _, p in model:GetChildren() do
			if p.Name == "Solid" then
				local cf, half = p.CFrame, p.Size / 2
				for _, u in { -1, -0.5, 0, 0.5, 1 } do
					for _, v in { -1, 0, 1 } do
						local at = (cf * CFrame.new(u * half.X, 0, v * half.Z)).Position
						track = math.min(track, Training.trackOffset(at.X, at.Z))
						path = math.min(path, Layout.distanceToPath(at.X, at.Z))
						local along = Course.nearest(at.X, at.Z)
						course = math.min(course, ((Course.at(along).Position - at) * Vector3.new(1, 0, 1)).Magnitude)
						for _, row in farm do
							local q = (CFrame.new(row[5], 0, row[6]) * CFrame.Angles(0, math.rad(row[10]), 0)):PointToObjectSpace(at)
							tall = math.min(tall, Vector3.new(math.max(math.abs(q.X) - row[7] / 2, 0), 0, math.max(math.abs(q.Z) - row[9] / 2, 0)).Magnitude)
						end
						-- The straight way in: through the gate to where you sign up and to the gap in the rail.
						for t = 0, 1, 0.05 do
							for _, to in { Training.RACE_SIGN_UP.Position, Training.trackAt(-12, Training.RAIL_OFFSET).Position } do
								local from = (Training.TRACK_CFRAME * CFrame.new(Training.ARENA_GATE_X, 0, Training.ARENA_GATE_Z - 12)).Position
								entrance = math.min(entrance, ((from:Lerp(to, t) - at) * Vector3.new(1, 0, 1)).Magnitude)
							end
						end
					end
				end
			end
		end
	end
	check(track > Training.RAIL_OFFSET + Training.VERGE, string.format("the arena is %.1f from the middle of the track, outside the ground of every course", track))
	check(path > 3, string.format("%.1f from the nearest farm path", path))
	check(course > 30, string.format("%.1f from the racer's own course", course))
	check(tall > 1.5, string.format("%.1f from anything that stands there", tall))
	check(entrance > 5, string.format("%.1f clear on both sides of the way in", entrance))
end
check(Arena.ensure(world) == 0, "a second time builds nothing")
do
	-- The path to it, and a tree in front of the gate like the one in the saved world (-90, 27).
	local nature = world:FindFirstChild("Nature")
	if not nature then
		nature = Instance.new("Folder")
		nature.Name = "Nature"
		nature.Parent = world
	end
	local trees = nature:FindFirstChild("Trees")
	if not trees then
		trees = Instance.new("Folder")
		trees.Name = "Trees"
		trees.Parent = nature
	end
	local function tree(x, z)
		local m = Instance.new("Model")
		m.Name = "Tree"
		m:SetAttribute("TestPivot", CFrame.new(x, 2, z))
		m.Parent = trees
		return m
	end
	local inFront, aside = tree(-90, 27), tree(-60, 80)
	Arena.ensure(world)
	check(inFront.Parent == nil and aside.Parent == trees, "a tree in front of the gate goes, one further off stays")
	local function local_(x, z)
		return Training.TRACK_CFRAME * Vector3.new(x, 0, z)
	end
	local broken, paved = 0, false
	for z = Training.ARENA_PATH_FROM + 1, Training.ARENA_PATH_TO - 1 do
		local p = local_(Training.ARENA_GATE_X, z)
		broken += if Training.onArenaPath(p.X, p.Z) then 0 else 1
		paved = paved or p.Magnitude < Layout.MARKET_OUTER_RADIUS
	end
	check(broken == 0 and paved and Training.ARENA_PATH_HALF < 11.35 - 1.5, "the path runs unbroken from the lane through the gate to the track")
	check(Training.ARENA_PATH_TO < -Training.TURN_RADIUS - Training.RAIL_OFFSET, "and stops at the track's fence")
end

if process.args[1] then
	fs.writeFile(process.args[1], serde.encode("json", pictures))
end
if failed > 0 then
	error(failed .. " failed")
end
