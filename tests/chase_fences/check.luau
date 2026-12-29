-- Fences round a chase stay where they are, unless they really cover the player or the animal
-- (src/client/Chase/Cinematic.luau, InTheWay.luau).
--   lune run tests/chase_fences/check.luau
-- Plays the real camera through the walk-off and the standoff in a fenced pen, in several pens and places.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local CFrame, Vector2, Vector3, Enum = roblox.CFrame, roblox.Vector2, roblox.Vector3, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local InTheWay = luau.load(fs.readFile("src/client/Chase/InTheWay.luau"), { environment = { Vector3 = Vector3 } })()
local CINEMATIC = process.args[1] or "src/client/Chase/Cinematic.luau" -- another version, to compare

-- The rule on its own: one panel, 8 studs long, across Z = 0.
do
	local box, size = CFrame.new(0, 2.15, 0), Vector3.new(7.6, 4.3, 0.75)
	local function covers(cam, target)
		return InTheWay.covers(box, size, cam, (target - cam).Unit, { target })
	end
	check("a panel between the camera and the player counts", covers(Vector3.new(0, 2, 12), Vector3.new(0, 3, -5)))
	check("one behind the player doesn't", not covers(Vector3.new(0, 2, 12), Vector3.new(0, 3, 2)))
	check("one beside the line doesn't", not covers(Vector3.new(6, 2, 12), Vector3.new(6, 3, -5)))
	check("one seen over from above doesn't", not covers(Vector3.new(0, 20, 10), Vector3.new(0, 3, -5)))
	check("one right at the lens counts", covers(Vector3.new(6, 2, 2), Vector3.new(7, 3, -9)))
	check("a target behind the camera doesn't count", not InTheWay.covers(box, size, Vector3.new(0, 2, 9), Vector3.new(0, 0, 1), { Vector3.new(0, 3, -5) }))
end

-- A made-up farm: flat ground and fence meshes, which queries can't see (FenceMesh).
local now = 0
local function anything(): any
	return setmetatable({}, { __index = function()
		return anything()
	end, __call = function()
		return anything()
	end })
end
local function instance(class: string, props: any): any
	props.ClassName = class
	props.kids = {}
	function props:IsA(c)
		return c == class or (c == "BasePart" and (class == "Part" or class == "MeshPart"))
	end
	function props:GetDescendants()
		local list = {}
		for _, k in self.kids do
			table.insert(list, k)
			for _, d in k:GetDescendants() do
				table.insert(list, d)
			end
		end
		return list
	end
	function props:GetChildren()
		return self.kids
	end
	function props:FindFirstChild()
		return nil
	end
	function props:FindFirstChildOfClass()
		return nil
	end
	function props:GetAttribute(name)
		return self.attributes and self.attributes[name]
	end
	function props:FindFirstAncestorOfClass(c)
		local at = self.Parent
		while at and at.ClassName ~= c do
			at = at.Parent
		end
		return at
	end
	if props.Parent then
		table.insert(props.Parent.kids, props)
	end
	return props
end

local function world()
	local w: any = instance("Workspace", { Name = "Workspace" })
	w.Terrain = instance("Terrain", { Name = "Terrain", Decoration = false })
	function w:Raycast(from, way)
		if way.Y < 0 and from.Y >= 0 and from.Y + way.Y <= 0 then
			local k = -from.Y / way.Y
			return { Instance = self.Terrain, Position = from + way * k, Normal = Vector3.yAxis, Distance = way.Magnitude * k, Material = Enum.Material.Ground }
		end
		return nil
	end
	function w:GetPartBoundsInBox()
		return {}
	end
	return w
end
local function mesh(w, model, cf, size)
	local part = instance("MeshPart", { Name = "Body", Parent = model, CFrame = cf, Position = cf.Position, Size = size, Transparency = 0, LocalTransparencyModifier = 0, CanQuery = false })
	return part
end
-- A section of `len` studs, as FenceMesh builds it (tier 1).
local function section(w, cf, len)
	local model = instance("Model", { Name = "Fence", Parent = w, attributes = { FenceLength = len } })
	mesh(w, model, cf * CFrame.new(-len / 2, 2.43, 0), Vector3.new(1.086, 4.86, 1.103))
	mesh(w, model, cf * CFrame.new(len / 2, 2.43, 0), Vector3.new(1.086, 4.86, 1.103))
	mesh(w, model, cf * CFrame.new(0, 2.15, -0.16), Vector3.new(len - 0.4, 4.3, 0.75))
end
local function pen(w, half)
	for i = -half + 4, half - 4, 8 do
		section(w, CFrame.new(i, 0, half), 8)
		section(w, CFrame.new(i, 0, -half), 8)
		section(w, CFrame.new(half, 0, i) * CFrame.Angles(0, math.pi / 2, 0), 8)
		section(w, CFrame.new(-half, 0, i) * CFrame.Angles(0, math.pi / 2, 0), 8)
	end
end

local source = fs.readFile(CINEMATIC)
local function load(w): any
	local script: any = { Parent = setmetatable({}, { __index = function(_, k)
		return k
	end }) }
	local Effects = { new = function()
		return setmetatable({}, { __index = function(_, k)
			return if k == "folder" then function()
				return nil
			end else function() end
		end })
	end }
	local Config = luau.load(fs.readFile("src/shared/Chase/Config.luau"), { environment = { Vector3 = Vector3, CFrame = CFrame, Enum = Enum, Color3 = roblox.Color3 } })()
	local modules = {
		Types = {},
		Effects = Effects,
		InTheWay = InTheWay,
		BoneRest = function(b)
			return b
		end,
		Config = Config,
		FaceFrames = {},
		Animals = { modelScale = function()
			return 1
		end, speciesOf = function(n)
			return n
		end },
	}
	local function path(name)
		return { name = name, WaitForChild = function(_, k)
			return path(k)
		end }
	end
	local chunk = luau.load(source, { debugName = "Cinematic", environment = {
		workspace = w,
		script = script,
		game = { GetService = function(_, name)
			return if name == "ReplicatedStorage" then path(name) else anything()
		end },
		require = function(m)
			local name = if type(m) == "string" then m else m.name
			return modules[name] or anything()
		end,
		os = { clock = function()
			return now
		end },
		CFrame = CFrame,
		Vector3 = Vector3,
		Vector2 = Vector2,
		Enum = Enum,
		RaycastParams = { new = function()
			return {}
		end },
		OverlapParams = { new = function()
			return {}
		end },
		Random = { new = function()
			return anything()
		end },
		warn = function(...)
			failed += 1
			print("FAIL  warned:", ...)
		end,
	} })
	return chunk(), Config
end

-- Is any of the part's box on the screen?
local function onScreen(camera, part): boolean
	local tanY = math.tan(math.rad(camera.FieldOfView) / 2)
	local tanX = tanY * camera.ViewportSize.X / camera.ViewportSize.Y
	for _, fx in { -0.5, -0.25, 0, 0.25, 0.5 } do
		for _, fy in { -0.5, 0, 0.5 } do
			local l = camera.CFrame:PointToObjectSpace(part.CFrame * Vector3.new(part.Size.X * fx, part.Size.Y * fy, 0))
			if l.Z < -0.2 and math.abs(l.X) < -l.Z * tanX and math.abs(l.Y) < -l.Z * tanY then
				return true
			end
		end
	end
	return false
end

-- One chase: the walk-off, the wide, both close-ups and the hip shot, as Controller plays them.
local function play(half: number, from: any, animalAt: any, seed: number, long: number)
	local w = world()
	pen(w, half)
	now = 0
	local Cinematic, Config = load(w)
	local at, step = seed, 0
	local rng = {
		NextNumber = function(_, a, b)
			at = (at * 16807) % 2147483647
			local r = at / 2147483647
			return if a then a + (b - a) * r else r
		end,
	}
	function rng:NextInteger(a, b)
		return math.floor(self:NextNumber(a, b + 0.999))
	end
	local size = Vector3.new(long * 0.45, long * 0.8, long)
	local character = instance("Model", { Name = "Player", Parent = w })
	local animal = instance("Model", { Name = "Cow", Parent = w, attributes = { Species = "Cow" }, GetPivot = function()
		return CFrame.new(animalAt)
	end })
	local dir = (from - animalAt).Unit
	local root = { CFrame = CFrame.lookAt(from, from - dir), Position = from, Size = Vector3.new(2, 2, 1), Parent = w }
	local camera: any = { CFrame = CFrame.lookAt(from + dir * 10 + Vector3.new(0, 5, 0), from), FieldOfView = 70, ViewportSize = Vector2.new(1280, 720) }
	local scene = {
		camera = camera, character = character, root = root, animal = animal, animalSize = size, variant = 1, rng = rng,
		humanoid = { RigType = Enum.HumanoidRigType.R15, HipHeight = 2 },
		profile = { cinematic = { buck = 0.5 } }, playerCF = root.CFrame, animalCF = CFrame.lookAt(animalAt, from * Vector3.new(1, 0, 1)),
		velocity = Vector3.zero, gap = 0.75, timeScale = 1, setTimeScale = function() end,
	}
	local cine = Cinematic.new(scene)
	local result = { popped = {}, faded = {}, missing = 0, blocked = 0, frames = 0 }
	local parts = {}
	for _, d in w:GetDescendants() do
		if d.ClassName == "MeshPart" then
			table.insert(parts, d)
		end
	end
	local function frame(shot, cut)
		local before = {}
		for _, p in parts do
			before[p] = p.LocalTransparencyModifier
		end
		local eyeBefore = camera.CFrame.Position
		now += 1 / 30
		step += 1
		cine:update(1 / 30, "intro", 0)
		result.frames += 1
		-- The camera can cut by itself (into a wide seen through a fence): the picture jumps.
		cut = cut or (camera.CFrame.Position - eyeBefore).Magnitude > 6
		for _, p in parts do
			local change = p.LocalTransparencyModifier - before[p]
			if change > 0 and not cut and onScreen(camera, p) then
				if change > 0.5 then
					result.popped[p] = shot
				else
					result.faded[p] = shot
				end
			end
		end
		local head, body = scene.playerCF.Position + Vector3.new(0, 2.4, 0), animalAt + Vector3.new(0, size.Y / 2, 0)
		-- Gone, but nowhere near the way to the player or the animal, or the lens.
		if step % 5 == 0 then
			local eye = camera.CFrame.Position
			for _, p in parts do
				if
					p.LocalTransparencyModifier > 0.5
					and onScreen(camera, p)
					and (p.Position - eye).Magnitude > 8
					and not InTheWay.crosses(p.CFrame, p.Size, eye, scene.playerCF.Position, 1.5)
					and not InTheWay.crosses(p.CFrame, p.Size, eye, head, 1.5)
					and not InTheWay.crosses(p.CFrame, p.Size, eye, body, math.max(1.5, long * 0.6))
				then
					result.missing += 1
				end
			end
		end
		-- The player's head and the middle of the animal, straight from the lens.
		for _, target in { head, body } do
			local d = target - camera.CFrame.Position
			if d:Dot(camera.CFrame.LookVector) > 0 then
				for _, p in parts do
					if p.LocalTransparencyModifier < 0.5 and InTheWay.crosses(p.CFrame, p.Size, camera.CFrame.Position, target - d.Unit * 0.8, 0) then
						result.blocked += 1
						break
					end
				end
			end
		end
	end
	local away = (from - animalAt) * Vector3.new(1, 0, 1)
	local need = math.max(Config.STANDOFF_GAP + long / 2 - away.Magnitude, Config.STANDOFF_WALK_MIN)
	local walkDir = away.Unit
	local to = from + walkDir * need
	cine:event("walkAway", { from = from, to = to, seconds = 3 })
	local walked = 0
	local cut = true
	while walked < need do
		walked = math.min(need, walked + Config.STANDOFF_WALK_SPEED / 30)
		local p = from + walkDir * walked
		scene.playerCF = CFrame.lookAt(p, p + walkDir)
		frame("aerial", cut)
		cut = false
	end
	scene.playerCF = CFrame.lookAt(to, to - walkDir)
	for _ = 1, 38 do
		frame("aerial", false)
	end
	for _, s in { { "standoffStart", nil, 60, false }, { "standoffEyes", "player", 45, true }, { "standoffEyes", "animal", 45, true }, { "standoffWide", nil, 45, true } } do
		cine:event(s[1] :: string, { who = s[2] })
		for i = 1, s[3] :: number do
			frame(s[1] :: string, s[4] and i == 1)
		end
	end
	cine:destroy()
	result.left = 0
	for _, p in parts do
		if p.LocalTransparencyModifier ~= 0 then
			result.left += 1
		end
	end
	return result
end

local missing = 0
local popped, faded, aerial, blocked, frames, left, runs = 0, 0, 0, 0, 0, 0, 0
local by = {}
for _, half in { 12, 16, 24 } do
	for _, turn in { 0, 40, 90, 200 } do
		for seed = 1, 2 do
			for _, long in { 2, 8 } do
				local d = CFrame.Angles(0, math.rad(turn), 0) * Vector3.new(0, 0, 1)
				local r = play(half, d * (long / 2 + 3) + Vector3.new(0, 3, 0), Vector3.zero, seed * 7919, long)
				runs += 1
				for _, shot in r.popped do
					popped += 1
					by[shot] = (by[shot] or 0) + 1
				end
				for _, shot in r.faded do
					faded += 1
					by[shot] = (by[shot] or 0) + 1
					aerial += if shot == "aerial" then 1 else 0
				end
				blocked += r.blocked
				missing += r.missing
				frames += r.frames
				left += r.left
			end
		end
	end
end
print(`{runs} chases, {frames} frames. Fence parts gone in view: {popped} at once, {faded} faded. Views blocked: {blocked}. Gone for nothing: {missing}`)
for shot, n in by do
	print("   " .. shot, n)
end
check("no fence pops out of the picture", popped == 0, popped)
check("none fades out in the shot from above", aerial == 0, aerial)
check("none is gone that covers nothing", missing == 0, missing)
check("hardly any fades out in view", faded <= runs / 4, faded)
check("the player and the animal are never behind a fence for long", blocked / frames < 0.01, `{blocked} of {frames} frames`)
check("every fence is back afterwards", left == 0, left)

if failed > 0 then
	error(failed .. " failed")
end
print("all passed")
