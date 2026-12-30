-- The abandoned mine at the end of World 1, and the portal it leads to.
--   lune run tests/mine/check.luau
-- 1. World 1's real builder stands it at the far end with stand-ins of the right size for the
--    models: its doorway where the Layout says, clear of the trail, the lion and everything else.
-- 2. A player digs it out with the real client: the rocks with the pickaxe, then the earth with the
--    shovel, one piece a blow, stopping and going on.
-- 3. The way through: who may dig, go in and link the portal, that the steps come in order, that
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
local PART_NAMES = { "part", "void", "throat", "board", "glow", "d", "dig", "root" }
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
local cut: { any } = {} -- the holes in the ground
local place = {
	GetAttribute = function() end,
	FindFirstChildOfClass = function()
		return { WriteVoxels = function() end, FillBlock = function(_, at, size, what)
			table.insert(cut, { at = at, size = size, what = what })
		end }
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
			if name == "RunService" or name == "TeleportService" then
				return { IsStudio = function()
					return true
				end, TeleportInitFailed = { Connect = function() end } }
			end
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
check(math.abs(dark.X - MINE.x) < 0.1 and math.abs(dark.Z - (MINE.z - 38)) < 0.1, string.format("its tunnel goes 38 studs into the rock (%.1f, %.1f)", dark.X, dark.Z - MINE.z))
local floorY = Layout.toWorld(0, Layout.groundHeight(MINE.x, MINE.z + 26) + OFF, 0).Y
local body = mine:FindFirstChild("Body")
check(math.abs(body.CFrame.Position.Y - body.Size.Y / 2 - floorY) < 0.3, string.format("it stands on the ground (%.2f)", body.CFrame.Position.Y - body.Size.Y / 2 - floorY))
local clear = {}
for i, name in { "Shade1", "Shade2", "Shade3", "Void" } do
	local sheet = mine:FindFirstChild(name)
	clear[i] = sheet.Transparency
	check(sheet.Material == roblox.Enum.Material.Neon and sheet.Color == roblox.Color3.new() and not sheet.CanCollide, name .. " is black, and nobody bumps into it")
	check(i == 1 or Layout.toLocal(sheet.CFrame.Position).Z < Layout.toLocal(mine:FindFirstChild(if i == 4 then "Shade3" else "Shade" .. i - 1).CFrame.Position).Z, name .. " hangs further in")
end
check(clear[1] > clear[2] and clear[2] > clear[3] and clear[3] > clear[4] and clear[4] == 0, "it fades to black")
local open, front = true, -math.huge
for deep = 2, 38 do -- the tunnel has its room in the hill, from its floor to over a head
	local floor = floorY - 0.2 * math.max(0, deep - 3)
	for _, up in { 0, 9 } do
		local at, hole = Layout.toWorld(MINE.x, 0, MINE.z - deep), false
		for _, c in cut do
			local off = c.at:PointToObjectSpace(Vector3.new(at.X, floor + up, at.Z))
			hole = hole or c.what == roblox.Enum.Material.Air and math.abs(off.X) + 8 <= c.size.X / 2 and math.abs(off.Y) <= c.size.Y / 2 and math.abs(off.Z) <= c.size.Z / 2 + 0.01
			front = math.max(front, Layout.toLocal(c.at.Position).Z + c.size.Z / 2)
		end
		open = open and hole
	end
end
check(open, "no ground stands in the tunnel")
check(front < MINE.z, "and the valley's floor keeps whole")
local stop = mine:FindFirstChild("MineStop")
check(stop.CanCollide and Layout.toLocal(stop.CFrame.Position).Z < MINE.z and Layout.toLocal(stop.CFrame.Position).Z > MINE.z - 4, "nobody walks down past the doorway")
local source = fs.readFile("src/client/AbandonedMine.luau")
local all = true
for _, part in partsOf(mine) do
	all = all and (not string.match(part.Name, "^%a+%d$") or string.match(part.Name, "^Shade") or string.match(part.Name, "^Ember") or string.find(source, '"' .. part.Name .. '"', 1, true) ~= nil)
end
check(all and mine:FindFirstChild("DigSpot") ~= nil and mine:FindFirstChild("DoorSpot") ~= nil, "the client knows every loose piece and the two spots")
check(mine:FindFirstChild("Throat").CanCollide == false and mine:FindFirstChild("Spoil1").Transparency == 1, "nobody bumps into the tunnel, and the dug out soil isn't there yet")

do -- a world that was baked with the mine as it was before
	local World1 = load(node("src/server/World/World1"))
	local holder = Instance.new("Folder")
	valley.Parent = holder
	check(World1.ensureMine(holder) == 0 and mine.Parent ~= nil, "a world with this mine keeps it")
	local cliffs, was = mine.Parent, mine:GetPivot()
	mine:FindFirstChild("Shade1").Name = "Old"
	check(World1.ensureMine(holder) == 1 and mine.Parent == nil, "an older one goes")
	local new
	for _, m in cliffs:GetChildren() do
		if m:HasTag("W1_Mine") then
			check(new == nil, "for one new one")
			new = m
		end
	end
	check(new and (new:GetPivot().Position - was.Position).Magnitude < 0.01 and World1.ensureMine(holder) == 0, "in the same place, once")
	mine = new
end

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
print("-- digging, on the player's own screen")
-------------------------------------------------------------------------------
do
	local function signal()
		local fns = {}
		return { Connect = function(_, f)
			table.insert(fns, f)
		end, Fire = function(_, ...)
			for _, f in fns do
				f(...)
			end
		end }
	end
	-- What lune's prompts and parts lack
	local signals: { [any]: any } = {}
	for _, name in { "PromptButtonHoldBegan", "PromptButtonHoldEnded", "Triggered" } do
		roblox.implementProperty("ProximityPrompt", name, function(prompt)
			local key = prompt.Name .. name
			signals[key] = signals[key] or signal()
			return signals[key]
		end, function() end)
	end
	roblox.implementMethod("ParticleEmitter", "Emit", function() end)
	roblox.implementProperty("Attachment", "WorldPosition", function() end, function() end)

	local clock, waiting = 0, {} :: { { thread: thread, at: number } }
	local beat = signal()
	local function resume(thread, ...)
		local fine, after = coroutine.resume(thread, ...)
		assert(fine, after)
		if coroutine.status(thread) ~= "dead" then
			table.insert(waiting, { thread = thread, at = clock + (after or 0) })
		end
	end
	local function spawn(f, ...)
		resume(coroutine.create(f), ...)
	end
	local function pass(seconds: number)
		local stop = clock + seconds
		while clock < stop do
			clock += 1 / 60
			local due = waiting
			waiting = {}
			for _, w in due do
				if w.at <= clock then
					resume(w.thread)
				else
					table.insert(waiting, w)
				end
			end
			beat:Fire(1 / 60)
		end
	end
	beat.Wait = function()
		coroutine.yield(0)
	end

	local mineRoot = { CFrame = CFrame.new(MINE.dig + Vector3.new(0, 2, 12)) }
	local rootPart = Instance.new("Part")
	rootPart.Name, rootPart.CFrame = "HumanoidRootPart", mineRoot.CFrame
	local humanoid = { Health = 100, UnequipTools = function() end }
	local me = { FindFirstChildOfClass = function()
		return humanoid
	end, FindFirstChild = function()
		return rootPart
	end }
	local asked, playing, told, walks = {} :: { string }, nil :: string?, "", true
	local serverSays = true
	local changed = signal()
	local current = { unlocks = {} :: any, mineOpen = true, isAdmin = false, levels = { speed = { level = 299 }, strength = { level = 299 } } }
	local fakes = {
		State = { current = current, Changed = changed },
		Loading = { travel = function(_, _, go, worldId)
			table.insert(asked, "to world " .. worldId)
			return go()
		end }, LeaveWarning = { check = function(go)
			go()
		end },
		Riding = { animal = function()
			return nil
		end },
		Notifications = { show = function(text)
			told = text
		end },
		Controls = { get = function()
			return { Enable = function()
				walks = true
			end, Disable = function()
				walks = false
			end }
		end },
		AnimationLibrary = { loadClip = function(_, name)
			return { Play = function()
				playing = name
			end, Stop = function()
				playing = nil
			end, Destroy = function() end }
		end },
		Net = { call = function(what, payload)
			table.insert(asked, what .. (if payload.tool then " " .. payload.tool else ""))
			if what == "DigMine" and serverSays then
				current.unlocks = { mine = true }
			end
			return { ok = serverSays }
		end },
	}
	for name, fake in fakes do
		stubs[name] = fake
	end
	local oldGame, oldTask, oldOs = env.game, env.task, env.os
	local services = {
		Players = { LocalPlayer = { Character = me } },
		RunService = { Heartbeat = beat },
		TweenService = { Create = function(_, part, _, goal)
			return { Play = function()
				part.CFrame = goal.CFrame
			end }
		end },
		CollectionService = { GetTagged = function()
			return { mine }
		end, GetInstanceAddedSignal = signal, GetInstanceRemovedSignal = signal },
		ReplicatedStorage = replicated,
	}
	env.game = { GetService = function(_, name)
		return services[name]
	end }
	local oldPlace = env.workspace
	env.workspace = Instance.new("Folder")
	roblox.implementMethod("Folder", "Raycast", function(_, from, way)
		return place.Raycast(place, from, way)
	end)
	env.task = { spawn = spawn, wait = function(s)
		coroutine.yield(s)
	end, delay = function() end }
	env.os = { clock = function()
		return clock
	end }
	env.TweenInfo = { new = function() end }
	-- What the ray up to a piece meets: 5 studs of open ground, and then the piece.
	local oldRay = place.Raycast
	place.Raycast = function(_, from, way)
		return { Position = from + way.Unit * math.min(5, way.Magnitude) }
	end
	env.RaycastParams = { new = function()
		return {}
	end }
	local layoutOf2 = load(node("src/shared/Config/World2Layout"))
	load(node("src/client/AbandonedMine")).start()
	local digPrompt = mine:FindFirstChild("DigSpot"):FindFirstChild("DigPrompt")
	local doorPrompt = mine:FindFirstChild("DoorSpot"):FindFirstChild("MinePrompt")
	local function gone(): (number, number)
		local rocks, earth = 0, 0
		for _, part in partsOf(mine) do
			local kind = string.match(part.Name, "^(%a+)%d$")
			if (kind == "Dirt" or kind == "Boulder" or kind == "Plank") and part.CanCollide == false then
				if string.sub(part.Name, 1, 4) == "Dirt" then
					earth += 1
				else
					rocks += 1
				end
			end
		end
		return rocks, earth
	end
	local function press()
		spawn(function()
			signals.DigPromptPromptButtonHoldBegan:Fire()
		end)
	end
	local function release()
		signals.DigPromptPromptButtonHoldEnded:Fire()
	end

	check(digPrompt.Enabled and digPrompt.HoldDuration == 0 and digPrompt.ObjectText == "Needs Strength 300", "too weak, the prompt says what it takes: " .. digPrompt.ObjectText)
	press()
	signals.DigPromptTriggered:Fire()
	pass(1)
	check(#asked == 0 and gone() == 0 and told == "You need Strength 300 for the pickaxe. You have 299.", told)
	current.levels.strength.level = 300
	changed:Fire()
	check(digPrompt.HoldDuration > 6 and digPrompt.HoldDuration < 8, string.format("strong enough: %s, %.1f seconds", digPrompt.ActionText, digPrompt.HoldDuration))
	press()
	pass(0.3)
	check(playing == "Dig_Pickaxe" and asked[1] == "HoldDigTool Pickaxe" and not walks and gone() == 0, "the pickaxe goes up")
	pass(2)
	local rocks, earth = gone()
	check(rocks == 3 and earth == 0, "three blows, three pieces")
	release()
	pass(0.5)
	check(playing == nil and asked[#asked] == "HoldDigTool" and walks, "letting go puts it away")
	pass(3)
	check(gone() == 3 and digPrompt.HoldDuration < 5, string.format("and keeps what is dug: %.1f seconds left", digPrompt.HoldDuration))
	press()
	pass(digPrompt.HoldDuration)
	rocks, earth = gone()
	release()
	signals.DigPromptTriggered:Fire()
	pass(0.5)
	check(rocks == 9 and earth == 0 and walks and playing == nil, "the hold ends just after the last rock")
	check(digPrompt.ObjectText == "Needs Speed 300" and digPrompt.HoldDuration == 0, "too slow for the shovel: " .. digPrompt.ObjectText)
	press()
	signals.DigPromptTriggered:Fire()
	pass(1)
	check(select(2, gone()) == 0 and playing == nil and told == "You need Speed 300 for the shovel. You have 299.", told)
	current.levels = { speed = { level = 300 }, strength = { level = 1 } }
	changed:Fire()
	check(digPrompt.Enabled and string.find(digPrompt.ActionText, "Shovel") ~= nil and not doorPrompt.Enabled, "then: " .. digPrompt.ActionText)
	press()
	pass(0.2)
	check(playing == "Dig_Shovel" and asked[#asked] == "HoldDigTool Shovel", "with the shovel")
	pass(1.5)
	check(select(2, gone()) == 2, "a heap a scoop")
	check(mine:FindFirstChild("Spoil1").Transparency == 0, "and it piles up at the side")
	pass(digPrompt.HoldDuration - 1.7)
	release()
	pass(2)
	check(asked[#asked] == "DigMine" and not digPrompt.Enabled and doorPrompt.Enabled and walks, "dug out: " .. told)
	local backSpot = env.workspace:FindFirstChild("MineBackSpot")
	local backPrompt = backSpot:FindFirstChild("BackPrompt")
	check(backPrompt.Enabled and not backSpot.CanCollide and (backSpot.CFrame.Position - layoutOf2.ENTRY_BACK).Magnitude < 0.01, "in World 2 the way back up is there too")
	serverSays = true
	signals.BackPromptTriggered:Fire()
	check(asked[#asked - 1] == "to world 1" and asked[#asked] == "LeaveMine" and string.find(told, "World 1", 1, true) ~= nil, "it takes them to World 1: " .. told)
	signals.MinePromptTriggered:Fire()
	check(asked[#asked - 1] == "to world 2" and asked[#asked] == "EnterMine", "and the other one down again")
	check(mine:FindFirstChild("Glow").Material.Name == "Neon", "the lamp is lit")
	current.unlocks = {}
	changed:Fire()
	check(gone() == 0 and select(2, gone()) == 0 and digPrompt.Enabled and not doorPrompt.Enabled and not backPrompt.Enabled and mine:FindFirstChild("Boulder1").Transparency == 0, "buried again, all of it is back")
	env.game, env.task, env.os, place.Raycast, env.workspace = oldGame, oldTask, oldOs, oldRay, oldPlace
	for name in fakes do
		stubs[name] = nil
	end
	table.clear(loaded)
end

-- The tools in the hand, by the same sum as the clips were made with.
do
	local Tool = load(node("src/shared/Models/DigTool"))
	for name, length in { Pickaxe = 4.4, Shovel = 4.75 } do
		local character = Instance.new("Model")
		local hand = Instance.new("Part")
		hand.Name, hand.Size, hand.CFrame = "RightHand", Vector3.new(1, 0.3, 1), CFrame.new(3, 5, 7) * CFrame.Angles(0.3, 1, 0)
		hand.Parent = character
		Tool.hold(character, name)
		Tool.hold(character, name)
		local count, body = 0, nil :: any
		for _, d in character:GetDescendants() do
			if d.Name == "Body" then
				count, body = count + 1, d
			end
		end
		check(count == 1 and not body.Anchored and not body.CanCollide and body:FindFirstChildOfClass("Weld") ~= nil, name .. ": one, in the hand")
		local at = (hand.CFrame * Tool.inHand(name, 0.3)):ToObjectSpace(body.CFrame)
		check(math.abs(at.Position.Y - length / 2) < 0.05 and math.abs(at.Position.X) < 0.02 and math.abs(at.Position.Z) < 0.07 and body.Size.Y > 4.3, string.format("%s: the handle's foot is at its origin (%.2f, %.2f, %.2f)", name, at.X, at.Y, at.Z))
		Tool.hold(character, nil)
		check(character:FindFirstChild("DigTool") == nil, name .. ": put away")
	end
end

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
local visits = {} -- who came up without a ticket
stubs.TicketService = { visit = function(who, worldId, zone)
	table.insert(visits, { who = who, world = worldId, zone = zone })
end }
table.insert(layouts, load(node("src/shared/Config/World2Layout")))
table.insert(layouts, { ORIGIN = Vector3.zero, VALLEY_END_Z = -1000, groundHeight = function()
	return 0
end, toWorld = Vector3.new })
local env0 = env.typeof
env.typeof = function(v)
	return if type(v) == "table" then "Instance" else typeof(v)
end
local held: { [any]: string? }, delayed = {}, {} :: { () -> () }
local RealTool = load(node("src/shared/Models/DigTool"))
stubs.DigTool = { isTool = RealTool.isTool, hold = function(character, tool)
	held[character] = tool
end }
env.task.delay = function(_, f)
	table.insert(delayed, f)
end
env.task.spawn = function() end -- PlaceTravel tells the other servers that this one is open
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
	saves[who] = { unlocks = {}, levels = { speed = { level = 300 }, strength = { level = 300 } } }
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

world2.open = false -- first as it was before it opened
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
	if not perks then
		saves[who].levels.strength.level = 299
		ok, why = ask(who, "HoldDigTool", { tool = "Pickaxe" })
		check(not ok and ask(who, "HoldDigTool", { tool = "Shovel" }) and not ask(who, "DigMine"), "Speed 300, Strength 299: " .. why)
		saves[who].levels = { speed = { level = 299 }, strength = { level = 300 } }
		ok, why = ask(who, "HoldDigTool", { tool = "Shovel" })
		check(not ok and ask(who, "HoldDigTool", { tool = "Pickaxe" }) and not ask(who, "DigMine") and not state(who).unlocks.mine, "Speed 299, Strength 300: " .. why)
		ask(who, "HoldDigTool", {})
		saves[who].levels = { speed = { level = 300 }, strength = { level = 300 } }
	else
		saves[who].levels = { speed = { level = 1 }, strength = { level = 1 } }
	end
	check(not ask(who, "HoldDigTool", { tool = "Hammer" }) and not ask(who, "HoldDigTool", { tool = 5 }) and held[who.Character] == nil, "no other tools")
	check(ask(who, "HoldDigTool", { tool = "Pickaxe" }) and held[who.Character] == "Pickaxe", "the pickaxe in hand")
	check(ask(who, "HoldDigTool", { tool = "Shovel" }) and held[who.Character] == "Shovel", "then the shovel")
	delayed[#delayed - 1]()
	check(held[who.Character] == "Shovel", "the pickaxe's time running out doesn't take the shovel")
	delayed[#delayed]()
	check(held[who.Character] == nil, "but its own does")
	ask(who, "HoldDigTool", { tool = "Shovel" })
	check(ask(who, "DigMine") and held[who.Character] == nil and state(who).unlocks.mine and not state(who).unlocks.world2, "dug out")
	who.body.CFrame = CFrame.new(MINE.door)
	saves[who].levels = { speed = { level = 1 }, strength = { level = 1 } } -- a rebirth
	check(ask(who, "EnterMine") and Travel.worldOf(who) == 2, "and in")
	local at = who.body.CFrame.Position
	check(cave.zoneAt(at) == 0 and math.abs(at.Y - cave.ORIGIN.Y - OFF - 3) < 1.5, string.format("on the floor of World 2's hub (%.1f)", at.Y - cave.ORIGIN.Y))
	local inside = cave.toLocal(at).Z
	check(inside > cave.ENTRY.mouth + 4 and inside < cave.ENTRY.last - 4 and who.body.CFrame.LookVector.Z < -0.99, "in the tunnel, facing out")
	check((at - cave.ENTRY_BACK).Magnitude < 12 and ask(who, "LeaveMine") and Travel.worldOf(who) == 1, "and back up from there")
	local up = who.body.CFrame
	local out = Layout.toLocal(up.Position)
	check(Layout.zoneAt(up.Position) == 9 and out.X == MINE.x and out.Z > MINE.z + 9 and out.Z < MINE.z + 26 and up.LookVector.Z > 0.99 and (up.Position - MINE.door).Magnitude < 15, string.format("in front of the mine, facing the valley (%.1f)", out.Z - MINE.z))
	local visit = visits[#visits]
	check(visit.who == who and visit.world == 1 and visit.zone == 9, "to look round, without a ticket")
	check(not ask(who, "LeaveMine") and visits[#visits] == visit, "only from the tunnel in World 2")
	check(ask(who, "EnterMine") and Travel.worldOf(who) == 2 and (who.body.CFrame.Position - at).Magnitude < 0.1, "and down once more")
	saves[who].unlocks.mine = nil
	ok, why = ask(who, "LeaveMine")
	check(ok == perks and Travel.worldOf(who) == (if perks then 1 else 2), "with the other end still buried only an admin gets through: " .. why)
	saves[who].unlocks.mine = true
	who.body.CFrame = CFrame.new(at) * CFrame.lookAlong(Vector3.zero, -Vector3.zAxis)
	local reach = (at - Travel.spots(2).portal.Position).Magnitude
	check(reach > 12 and reach < 60, string.format("%.0f studs from the portal", reach))
	if not perks then
		check(state(who).worlds["2"] == false, "being there isn't enough")
	end
	if reach > Mine.REACH then
		ok, why = ask(who, "LinkPortal", { worldId = 2 })
		check(not ok, "from where they come in: " .. why)
	end
	who.body.CFrame = Travel.spots(2).portal * CFrame.new(0, 3, -6)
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
