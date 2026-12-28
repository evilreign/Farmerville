-- The abandoned mine at the end of World 1, and the portal it leads to.
--   lune run tests/mine/check.luau
-- 1. World 1's real builder stands it at the far end with stand-ins of the right size for the
--    models: its doorway where the Layout says, clear of the trail, the lion and everything else.
-- 2. The way through: who may dig, go in and link the portal, that the steps come in order, that
--    they are saved, and what a player without them hears at a portal.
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
local OFF = 2 -- the floor is this much above the heights in the Layouts, as Studio builds it
local layouts: { any } = {} -- where there is ground
local place = {
	FindFirstChildOfClass = function()
		return { WriteVoxels = function() end }
	end,
	Raycast = function(_, from, way)
		for _, layout in layouts do
			local at = from - layout.ORIGIN
			if math.abs(at.X) < 400 and at.Z < 150 and at.Z > layout.VALLEY_END_Z - 300 then
				local y = layout.groundHeight(at.X, at.Z) + OFF
				return if at.Y >= y and at.Y + way.Y <= y then { Position = layout.toWorld(at.X, y, at.Z) } else nil
			end
		end
		return nil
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
print("-- World 1, as the game builds it")
-------------------------------------------------------------------------------
local shelf = Instance.new("Folder")
shelf.Name = "World1"
shelf.Parent = assets
for _, file in fs.readDir("assets/World1") do
	if not string.match(file, "%.glb$") then
		continue
	end
	local data = fs.readFile("assets/World1/" .. file)
	local js = serde.decode("json", string.sub(data, 21, 20 + string.unpack("<I4", data, 13)))
	local models = {}
	for _, n in js.nodes do
		if n.mesh then
			local name, part = string.match(n.name, "^(.-)__(.+)$")
			if not name then
				name, part = string.gsub(file, "%.glb$", ""), n.name
			end
			local at, prim = n.translation or { 0, 0, 0 }, js.meshes[n.mesh + 1].primitives[1]
			local a = js.accessors[prim.attributes.POSITION + 1]
			models[name] = models[name] or {}
			models[name][part] = { Vector3.new(a.min[1] + at[1], a.min[2] + at[2], a.min[3] + at[3]), Vector3.new(a.max[1] + at[1], a.max[2] + at[2], a.max[3] + at[3]) }
		end
	end
	for name, parts in models do
		local m = Instance.new("Model")
		m.Name = name
		m:SetAttribute("FrontFixed", true)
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
local Layout = load(node("src/shared/Config/World1Layout"))
table.insert(layouts, Layout)
local root = Instance.new("Folder")
local valley = load(node("src/server/World/World1")).build(root)
local MINE = Layout.MINE
local mines = {}
for _, m in valley:GetDescendants() do
	if m:IsA("Model") and m:GetAttribute("AssetName") == "W1_AbandonedMine" then
		table.insert(mines, m)
	end
end
check(#mines == 1, "one mine is built")
local mine = mines[1]
check(mine:HasTag("W1_Mine"), "the players' own computers find it")
local dark = Layout.toLocal(mine:FindFirstChild("Void").CFrame.Position)
check(math.abs(dark.X - MINE.x) < 0.1 and math.abs(dark.Z - MINE.z) < 0.1, string.format("its doorway is where the Layout says (%.1f, %.1f)", dark.X, dark.Z))
local lowest = bounds(partsOf(mine), CFrame.new())
local floorY = Layout.toWorld(0, Layout.groundHeight(MINE.x, MINE.z) + OFF, 0).Y
check(math.abs(lowest.Y - floorY) < 3, string.format("it stands on the ground (%.2f)", lowest.Y - floorY))
local source = fs.readFile("src/client/AbandonedMine.luau")
local all = true
for _, part in partsOf(mine) do
	local piece = string.match(part.Name, "^(%a+)%d$")
	all = all and (piece == nil or string.find(source, piece, 1, true) ~= nil)
end
check(all and mine:FindFirstChild("DigSpot") ~= nil and mine:FindFirstChild("DoorSpot") ~= nil, "the client knows every loose piece and the two spots")
check(mine:FindFirstChild("Throat").CanCollide == false and mine:FindFirstChild("Spoil1").Transparency == 1, "nobody bumps into the tunnel, and the dug out soil isn't there yet")

-- What stands in the way of the dig: from the doorway out to the trail.
local from, to = Layout.toWorld(MINE.x - 7, 0, MINE.z + 12), Layout.toWorld(MINE.x + 7, 0, MINE.z + 44)
local inWay, inside = {}, {}
local mineLo, mineHi = bounds({ mine:FindFirstChild("Body") }, CFrame.new())
for _, m in valley:GetDescendants() do
	local name = m:IsA("Model") and m:GetAttribute("AssetName")
	if not name or m == mine then
		continue
	end
	local lo, hi = bounds(partsOf(m), CFrame.new())
	local where = Layout.toLocal((lo + hi) / 2)
	local solid = false
	for _, p in partsOf(m) do
		solid = solid or p.CanCollide
	end
	if solid and lo.X < to.X and hi.X > from.X and lo.Z < to.Z and hi.Z > from.Z then
		table.insert(inWay, string.format("%s at %.0f, %.0f", name, where.X, where.Z))
	end
	if name == "W1_LionRock" and lo.X < mineHi.X and hi.X > mineLo.X and lo.Z < mineHi.Z and hi.Z > mineLo.Z then
		table.insert(inside, name)
	end
end
check(#inWay == 0, "nothing stands in front of it " .. table.concat(inWay, ", "))
check(#inside == 0, "it and the lion stand apart")
check(mineLo.X - Layout.toWorld(Layout.trailX(MINE.z + 20), 0, 0).X > 12, "the trail runs past it")
check(Layout.zoneAt(MINE.dig) == #Layout.ZONES and Layout.zoneAt(MINE.door + Vector3.new(0, 0, 8)) == #Layout.ZONES, "it is in the last zone")

-------------------------------------------------------------------------------
print("-- the way through")
-------------------------------------------------------------------------------
local requests, provider = {}, nil :: any
stubs.Net = {
	register = function(name, f)
		requests[name] = f
	end,
	addStateProvider = function(f)
		local before = provider
		provider = function(who, state)
			if before then
				before(who, state)
			end
			f(who, state)
		end
	end,
	fail = function(e)
		return { ok = false, error = e }
	end,
	check = { int = function(n, lo, hi)
		return if type(n) == "number" and n % 1 == 0 and n >= lo and n <= hi then n else nil
	end },
}
local Worlds = load(node("src/shared/Config/Worlds"))
local saves: { [any]: any } = {}
stubs.PlayerData = { get = function(who)
	return saves[who]
end, isLoaded = function(who)
	return saves[who] ~= nil
end }
stubs.AdminList = { isAdmin = function(who)
	return who.perks
end }
table.insert(layouts, load(node("src/shared/Config/World2Layout")))
table.insert(layouts, { ORIGIN = Vector3.zero, VALLEY_END_Z = -1000, groundHeight = function()
	return 0
end, toWorld = Vector3.new })
local env0 = env.typeof
env.typeof = function(v)
	return if type(v) == "table" then "Instance" else typeof(v)
end
local Travel = load(node("src/server/Services/TravelService"))
local Mine = load(node("src/server/Services/MineService"))
env.typeof = env0
Travel.start()
Mine.start()

local function person(perks: boolean): any
	local body = { CFrame = CFrame.new(MINE.dig), Size = Vector3.new(2, 2, 1), IsA = function()
		return true
	end }
	local character = { Parent = true, FindFirstChild = function()
		return body
	end, FindFirstChildOfClass = function()
		return { Health = 100, HipHeight = 2, RigType = roblox.Enum.HumanoidRigType.R15 }
	end, PivotTo = function(_, cf)
		body.CFrame = cf
	end }
	local who = { Name = "Somebody", Character = character, body = body, perks = perks, RequestStreamAroundAsync = function() end, GetAttribute = function() end }
	saves[who] = { unlocks = {} }
	return who
end
local function state(who: any): any
	local s: any = {}
	provider(who, s)
	return s
end
local function ask(who: any, what: string, payload: any?): (boolean, string)
	local result = requests[what](who, payload or {})
	return result.ok, result.error or ""
end
local cave = layouts[2]
local world2 = Worlds.get(2)

check(world2.open == false, "World 2 is still closed to players")
local guest = person(false)
local ok, why = ask(guest, "DigMine")
check(not ok and not state(guest).mineOpen and next(saves[guest].unlocks) == nil, "until it opens nobody can dig: " .. why)
ok, why = ask(guest, "LinkPortal", { worldId = 2 })
check(not ok, "or link: " .. why)

-- The rest as it is for a player once it opens, and for an admin before that.
for _, perks in { false, true } do
	print(if perks then "   an admin, while it is closed" else "   a player, once it is open")
	world2.open = not perks
	local who = person(perks)
	check(state(who).mineOpen, "the mine can be dug out")
	ok, why = ask(who, "EnterMine")
	check(not ok and Travel.worldOf(who) == 1, "not in before that: " .. why)
	if not perks then
		check(state(who).worlds["2"] == false and state(who).worlds["1"], "the portal menu has World 2 locked")
		who.body.CFrame = Travel.spots(0).portal
		ok, why = ask(who, "UsePortal", { worldId = 2 })
		check(not ok and Travel.worldOf(who) == 0 and why == world2.unlockHint, "a portal says: " .. why)
	end
	who.body.CFrame = CFrame.new(MINE.dig + Vector3.new(0, 0, 60))
	ok, why = ask(who, "DigMine")
	check(not ok, "from far off: " .. why)
	who.body.CFrame = CFrame.new(MINE.dig)
	check(ask(who, "DigMine") and state(who).unlocks.mine and not state(who).unlocks.world2, "dug out")
	who.body.CFrame = CFrame.new(MINE.door)
	check(ask(who, "EnterMine") and Travel.worldOf(who) == 2, "and in")
	local at = who.body.CFrame.Position
	check(cave.zoneAt(at) == 1 and math.abs(at.Y - cave.ORIGIN.Y - OFF - 3) < 1.5, string.format("on the floor of World 2's first zone (%.1f)", at.Y - cave.ORIGIN.Y))
	local reach = (at - Travel.spots(2).link.Position).Magnitude
	check(reach > 12 and reach < 60, string.format("%.0f studs from the portal", reach))
	if not perks then
		check(state(who).worlds["2"] == false, "being there isn't enough")
	end
	if reach > Mine.REACH then
		ok, why = ask(who, "LinkPortal", { worldId = 2 })
		check(not ok, "from where they come in: " .. why)
	end
	who.body.CFrame = Travel.spots(2).link * CFrame.new(0, 3, -6)
	for _, wrong in { 0, 1, 3, 2.5, "2" } do
		check(not ask(who, "LinkPortal", { worldId = wrong }), "nothing to link for world " .. tostring(wrong))
	end
	check(ask(who, "LinkPortal", { worldId = 2 }) and state(who).worlds["2"] and state(who).unlocks.world2, "linked")
	check(ask(who, "UsePortal", { worldId = 0 }) and Travel.worldOf(who) == 0, "home through the linked portal")
	who.body.CFrame = Travel.spots(0).portal
	check(ask(who, "UsePortal", { worldId = 2 }) and Travel.worldOf(who) == 2 and cave.zoneAt(who.body.CFrame.Position) == 0, "and from home to World 2's hub")

	local saved = Worlds.cleanUnlocks(serde.decode("json", serde.encode("json", Worlds.cleanUnlocks(saves[who].unlocks))))
	check(saved.mine and saved.world2, "both are kept when they leave")
	saves[who].unlocks.other = true
	Mine.bury(who)
	check(not state(who).unlocks.mine and not state(who).unlocks.world2 and state(who).unlocks.other, "an admin can bury it again")
end
world2.open = false
local odd = Worlds.cleanUnlocks({ mine = "yes", world2 = 1, nonsense = true })
check(next(odd) == nil and next(Worlds.cleanUnlocks(nil)) == nil and next(Worlds.cleanUnlocks(5)) == nil, "a damaged save unlocks nothing")
local data = fs.readFile("src/server/Services/PlayerData.luau")
local _, times = string.gsub(data, "cleanUnlocks", "")
check(times == 2, "PlayerData loads and saves them")

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
