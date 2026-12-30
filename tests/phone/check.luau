-- Runs the real AnimalAnimator and PhoneMode against a small stand-in for Roblox.
--   lune run tests/phone/check.luau
-- 1. A clip whose first downloads fail must still end up moving the legs, and an
--    animal isn't shown while its clips are missing (for 4 seconds at most).
-- 2. The ground is looked up far less than once a frame, and the height is right.
-- 3. An animal out of view is moved, but only now and then.
-- 4. Far plants go and come back, a slow phone goes down to level 3 and no further,
--    one at 30 frames a second to level 2, and a computer changes nothing. Only the closest
--    animals throw a shadow, and all of them again when nothing limits it any more.
-- 5. Animals close by blink now and then, not together, without disturbing the clip
--    they are playing. One far off or behind the camera doesn't.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3, CFrame, Vector2 = roblox.Vector3, roblox.CFrame, roblox.Vector2

local clock = 100
local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- A clock of our own: waits end when `advance` gets there.
local sleeping = {}
local fakeTask = {}
function fakeTask.spawn(f, ...)
	local co = if type(f) == "thread" then f else coroutine.create(f)
	local ok, err = coroutine.resume(co, ...)
	if not ok then
		error(err)
	end
	return co
end
function fakeTask.wait(s)
	table.insert(sleeping, { at = clock + (s or 0), co = coroutine.running() })
	return coroutine.yield()
end
function fakeTask.delay(s, f)
	table.insert(sleeping, { at = clock + s, co = coroutine.create(f) })
end
local function wake()
	for i = #sleeping, 1, -1 do
		local s = sleeping[i]
		if s.at <= clock then
			table.remove(sleeping, i)
			fakeTask.spawn(s.co)
		end
	end
end

local function signal()
	local s = { fns = {} }
	function s:Connect(f)
		table.insert(self.fns, f)
		return { Disconnect = function() end }
	end
	function s:Fire(...)
		for _, f in self.fns do
			f(...)
		end
	end
	return s
end

local downloads: { [string]: number } = {} -- failures left
local loaded: { [string]: boolean } = {}

local Enum = {
	AssetFetchStatus = { Success = "Success", Failure = "Failure" },
	AnimationPriority = { Core = 0, Idle = 1 },
}
local env
local function world(touch: boolean)
	local heartbeat, preRender, added, removed = signal(), signal(), signal(), signal()
	local tagged = {}
	local lighting = {
		PrioritizeLightingQuality = true,
		GetChildren = function()
			return {}
		end,
	}
	local folderSignals = {}
	local plantList = {}
	local folder = {}
	folder.DescendantAdded, folder.DescendantRemoving = signal(), signal()
	function folder:WaitForChild(name)
		return if name == "Trees" and self.at == "World1" then self else setmetatable({ at = name, GetDescendants = function()
			return if name == "Flowers" then plantList else {}
		end }, { __index = folder })
	end
	local camera = { CFrame = CFrame.new(0, 10, 30), ViewportSize = Vector2.new(1600, 740), FieldOfView = 70 }
	local ws = { CurrentCamera = camera, Terrain = { Decoration = true } }
	function ws:WaitForChild(name)
		return folder:WaitForChild(name)
	end
	local services = {
		RunService = { Heartbeat = heartbeat, PreRender = preRender },
		CollectionService = {
			GetTagged = function()
				return tagged
			end,
			GetInstanceAddedSignal = function()
				return added
			end,
			GetInstanceRemovedSignal = function()
				return removed
			end,
		},
		Lighting = lighting,
		UserInputService = { TouchEnabled = touch, MouseEnabled = not touch },
		ContentProvider = {
			PreloadAsync = function(_, list, callback)
				for _, item in list do
					fakeTask.wait(0.2)
					local id = item.AnimationId
					if id then
						local left = downloads[id] or 0
						downloads[id] = left - 1
						if left <= 0 then
							loaded[id] = true
						end
						callback(id, if left <= 0 then "Success" else "Failure")
					end
				end
			end,
		},
		ReplicatedStorage = {
			WaitForChild = function(self)
				return self
			end,
		},
	}
	env = {
		game = {
			GetService = function(_, name)
				return services[name]
			end,
		},
		workspace = ws,
		task = fakeTask,
		os = {
			clock = function()
				return clock
			end,
		},
		Enum = Enum,
		Vector3 = Vector3,
		Vector2 = Vector2,
		CFrame = CFrame,
		Instance = {
			new = function(class)
				return if class == "BindableEvent" then signal() else { ClassName = class }
			end,
		},
		warn = print,
	}
	return { heartbeat = heartbeat, preRender = preRender, added = added, removed = removed, tagged = tagged, plants = plantList, workspace = ws, lighting = lighting, camera = camera }
end

local grounds = 0
local function hill(x: number, z: number): number
	grounds += 1
	return math.sin(x * 0.1) * 2 + math.cos(z * 0.13)
end

-- Animals.along, cut out of the real file.
local source = fs.readFile("src/shared/Animals.luau")
local from = assert(string.find(source, "function Animals.along", 1, true))
local to = assert(select(2, string.find(source, "\nend\n", from, true)))
local GAITS = { Walk = true, Run = true, Flee = true }
local Animals = {
	TAG = "FV_Animal",
	GAITS = GAITS,
	ONE_SHOT = { Startle = true },
	SPECIES = { Cow = {} },
	speciesOf = function(name)
		return string.split(name, "_")[1]
	end,
	MAX_CLIP_RATE = 3,
	speed = function(_, gait, size)
		return (if gait == "Walk" then 3 elseif gait == "Run" then 12 else 18) * (size or 1)
	end,
	turnRate = function()
		return 4
	end,
	sizeOf = function()
		return 1
	end,
	gaitAt = function()
		return "Walk", 1
	end,
	clipSource = function(species, clip)
		return "rbxassetid://" .. species .. clip
	end,
}
Animals.pace = Animals.speed
Animals.along = luau.load("local Animals = {}\n" .. string.sub(source, from, to) .. "\nreturn Animals.along", {
	environment = {
		Vector3 = Vector3,
		math = math,
		AnimalNav = {
			ground = function(x, z)
				return hill(x, z)
			end,
		},
		workspace = {
			GetServerTimeNow = function()
				return clock
			end,
		},
	},
	injectGlobals = true,
})()

local function module(path: string)
	env.require = function()
		return Animals
	end
	env.script = {}
	return luau.load(fs.readFile(path), { environment = env, injectGlobals = true })()
end

local function cow(at)
	local tracks = {}
	local animator = { IsA = function() end, tracks = tracks }
	function animator:LoadAnimation(anim)
		local t = { IsPlaying = false, Speed = 1, id = anim.AnimationId, late = downloads[anim.AnimationId] ~= nil and downloads[anim.AnimationId] > 0 }
		-- As in Roblox: empty until the clip is in, and for good if its download failed.
		setmetatable(t, {
			__index = function(_, k)
				return if k == "Length" then (if loaded[t.id] and not t.late then 1 else 0) else nil
			end,
		})
		function t:Play()
			t.IsPlaying = true
			t.playedAt = clock
		end
		function t:Stop()
			t.IsPlaying = false
		end
		function t:Destroy() end
		function t:AdjustSpeed() end
		table.insert(tracks, t)
		return t
	end
	local model
	local mesh = { LocalTransparencyModifier = 0, TextureID = "", IsA = function(_, c)
		return c == "BasePart" or c == "MeshPart"
	end }
	model = { Name = "Cow_Brown", attributes = {}, cf = CFrame.new(at), moves = 0, mesh = mesh, animator = animator }
	function model:IsA(c)
		return c == "Model"
	end
	function model:GetAttribute(k)
		return self.attributes[k]
	end
	function model:GetPivot()
		return self.cf
	end
	function model:PivotTo(cf)
		self.cf = cf
		self.moves += 1
	end
	function model:GetDescendants()
		return { mesh }
	end
	function model:FindFirstChildWhichIsA()
		return {}
	end
	function model:FindFirstChildOfClass()
		return { FindFirstChildOfClass = function()
			return animator
		end }
	end
	return model
end

local function frames(w, seconds: number, dt: number, each)
	for _ = 1, math.round(seconds / dt) do
		clock += dt
		wake()
		w.heartbeat:Fire(dt)
		w.preRender:Fire(dt)
		if each then
			each()
		end
	end
end
local function walk(model, a, b)
	model.attributes.MoveFrom, model.attributes.MoveTo, model.attributes.MoveSpeed = a, b, 3
	model.attributes.MoveStart, model.attributes.AnimalState = clock, "Walk"
end

-- 1 and 2
do
	local w = world(true)
	for _, clip in { "Walk", "Idle", "Run", "Graze" } do
		downloads["rbxassetid://Cow" .. clip] = 4 -- fails four times
	end
	local AnimalAnimator = module("src/client/AnimalAnimator.luau")
	AnimalAnimator.start()
	local model = cow(Vector3.new(0, 0, 0))
	w.added:Fire(model)
	check("hidden while its clips are missing", model.mesh.LocalTransparencyModifier == 1)
	walk(model, Vector3.new(0, 0, 0), Vector3.new(90, 0, 0))
	frames(w, 5, 1 / 60)
	check("shown after 4 seconds at most", model.mesh.LocalTransparencyModifier == 0)
	check("counted as gliding meanwhile", AnimalAnimator.counts().gliding == 1)
	w.camera.CFrame = CFrame.new(40, 10, 40)
	frames(w, 16, 1 / 60)
	local c = AnimalAnimator.counts()
	check("legs move after four failed downloads", c.gliding == 0 and c.moving == 1, "gliding " .. c.gliding)
	grounds = 0
	local worst = 0
	frames(w, 5, 1 / 60, function()
		local p = model.cf.Position
		worst = math.max(worst, math.abs(p.Y - (math.sin(p.X * 0.1) * 2 + math.cos(p.Z * 0.13))))
	end)
	check("ground lookups in 300 frames", grounds < 25, grounds)
	check("height off by at most", worst < 0.02, worst)
	-- 3
	w.camera.CFrame = CFrame.new(80, 10, 40) * CFrame.Angles(0, math.pi, 0)
	model.moves = 0
	local x = model.cf.Position.X
	frames(w, 3, 1 / 60)
	check("moves out of view in 180 frames", model.moves >= 12 and model.moves <= 20, model.moves)
	check("still where it should be", math.abs(model.cf.Position.X - x - 9) < 0.9, model.cf.Position.X - x)
end

-- 4
local function phone(fps: number, touch: boolean): (any, any, any, any)
	local w = world(touch)
	local function plant(x)
		return { Size = Vector3.new(2, 2, 2), Position = Vector3.new(x, 0, 0), CastShadow = true, LocalTransparencyModifier = 0, IsA = function()
			return true
		end }
	end
	local near, far = plant(5), plant(400)
	table.insert(w.plants, near)
	table.insert(w.plants, far)
	local PhoneMode = module("src/client/PhoneMode.luau")
	PhoneMode.start(function()
		return false
	end)
	frames(w, 120, 1 / fps)
	return PhoneMode, w, near, far
end
do
	local mode, w, near, far = phone(60, true)
	check("a fast phone stays at level 1", mode.level() == 1, mode.level())
	check("near plant shows, far one doesn't", near.LocalTransparencyModifier == 0 and far.LocalTransparencyModifier == 1)
	check("only the near one throws a shadow", near.CastShadow and not far.CastShadow)
	w.camera.CFrame = CFrame.new(400, 10, 30)
	frames(w, 1, 1 / 60)
	check("they swap when you walk over", near.LocalTransparencyModifier == 1 and far.LocalTransparencyModifier == 0 and far.CastShadow)
	mode, w = phone(30, true)
	check("30 frames a second: level 2", mode.level() == 2 and w.workspace.Terrain.Decoration == false, mode.level())
	mode = phone(15, true)
	check("15 frames a second: level 3", mode.level() == 3, mode.level())
	mode, w, near, far = phone(15, false)
	mode.setLow(true)
	frames(w, 1, 1 / 60)
	check("lower graphics on a computer: the last level", mode.level() == 3 and not w.lighting.PrioritizeLightingQuality and w.workspace.Terrain.Decoration == false and far.LocalTransparencyModifier == 1 and not near.CastShadow)
	frames(w, 60, 1 / 60)
	mode.setLow(false)
	frames(w, 60, 1 / 15)
	check("and off again: all as it was", mode.level() == 0 and w.lighting.PrioritizeLightingQuality and w.workspace.Terrain.Decoration and far.LocalTransparencyModifier == 0 and far.CastShadow and near.CastShadow, mode.level())
	mode = phone(60, true)
	mode.setLow(true)
	mode.setLow(false)
	check("a phone goes back to its own level", mode.level() == 1, mode.level())
	mode, w, near, far = phone(15, false)
	check("a computer changes nothing", mode.level() == 0 and w.lighting.PrioritizeLightingQuality and far.LocalTransparencyModifier == 0 and far.CastShadow)
end

do
	local w = world(true)
	w.camera.CFrame = CFrame.new(0, 10, 0)
	local function beast(x)
		local m = cow(Vector3.new(x, 0, 0))
		m.mesh.CastShadow = true
		m.DescendantAdded = signal()
		return m
	end
	local beasts = {}
	for i = 1, 10 do
		beasts[i] = beast(i * 5)
		table.insert(w.tagged, beasts[i])
	end
	local function shaded(): string
		local out = ""
		for _, m in beasts do
			out ..= if m.mesh.CastShadow then "1" else "0"
		end
		return out
	end
	local PhoneMode = module("src/client/PhoneMode.luau")
	PhoneMode.start(function()
		return false
	end)
	frames(w, 1, 1 / 60)
	check("a phone: the six closest animals throw a shadow", shaded() == "1111110000", shaded())
	w.camera.CFrame = CFrame.new(55, 10, 0)
	frames(w, 1, 1 / 60)
	check("others when you walk over", shaded() == "0000111111", shaded())
	local new = beast(55)
	w.added:Fire(new)
	frames(w, 1, 1 / 60)
	check("a new one takes its turn, and still only six do", new.mesh.CastShadow and shaded() == "0000011111", shaded())
	local late = { CastShadow = true, IsA = function()
		return true
	end }
	beasts[1].DescendantAdded:Fire(late)
	check("a part that comes in later follows its animal", not late.CastShadow)
	w.removed:Fire(beasts[1])
	check("one that leaves is as it came", beasts[1].mesh.CastShadow and late.CastShadow)
	PhoneMode.setLow(true)
	frames(w, 1, 1 / 60)
	check("lower graphics: none", shaded() == "1000000000" and not new.mesh.CastShadow, shaded())
	PhoneMode.setLow(false)
	frames(w, 1, 1 / 60)
	check("and off again: the closest six are back", shaded() == "1000011111" and new.mesh.CastShadow, shaded())
end
do
	local w = world(false)
	local m = cow(Vector3.new(0, 0, 0))
	m.mesh.CastShadow, m.DescendantAdded = true, signal()
	table.insert(w.tagged, m)
	local PhoneMode = module("src/client/PhoneMode.luau")
	PhoneMode.start(function()
		return false
	end)
	PhoneMode.setLow(true)
	frames(w, 1, 1 / 60)
	local off = not m.mesh.CastShadow
	PhoneMode.setLow(false)
	check("a computer: gone with lower graphics, back without", off and m.mesh.CastShadow)
end

-- 5
do
	local w = world(true)
	w.camera.CFrame = CFrame.new(0, 10, 30)
	local AnimalAnimator = module("src/client/AnimalAnimator.luau")
	AnimalAnimator.start()
	local near, other, far, behind = cow(Vector3.new(0, 0, 0)), cow(Vector3.new(8, 0, 0)), cow(Vector3.new(0, 0, -100)), cow(Vector3.new(0, 0, 70))
	local herd = { near, other, far, behind }
	local blinks = {}
	for _, m in herd do
		w.added:Fire(m)
		blinks[m] = {}
	end
	local disturbed = false
	frames(w, 120, 1 / 60, function()
		for _, m in herd do
			local loop = false
			for _, t in m.animator.tracks do
				if t.id == "rbxassetid://CowBlink" then
					local list = blinks[m]
					if t.playedAt == clock then
						table.insert(list, clock)
					elseif t.IsPlaying and clock - t.playedAt > 0.33 then
						t.IsPlaying = false -- it plays once
					end
				elseif t.IsPlaying then
					loop = true
				end
			end
			if m == near and #blinks[m] > 0 and not loop then
				disturbed = true
			end
		end
	end)
	check("blinks in two minutes", #blinks[near] >= 18 and #blinks[near] <= 45, #blinks[near])
	check("the other one too", #blinks[other] >= 18 and #blinks[other] <= 45, #blinks[other])
	check("not one far off or behind you", #blinks[far] == 0 and #blinks[behind] == 0, #blinks[far] + #blinks[behind])
	local together = 0
	for _, a in blinks[near] do
		for _, b in blinks[other] do
			together += if math.abs(a - b) < 0.05 then 1 else 0
		end
	end
	check("they don't blink together", together <= 5, together)
	check("the clip under it goes on", not disturbed)
end

if failed > 0 then
	error(failed .. " failed")
end
