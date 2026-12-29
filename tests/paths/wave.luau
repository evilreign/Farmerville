-- The wave of a joined dragon scale path as a player sees it: plays the real client/DecorClips.luau with a
-- clock of its own, and looks at every square sixty times a second.
--   lune run tests/paths/wave.luau [folder of the game]
-- 1. The bright embers under the scales never show without closed scales over them (an orange flash).
--    Nor are scales ever half see-through: that can flash dark.
-- 2. A scale that is up can be seen, from its first move until it is flat again.
-- 3. The rows rise in the order in which the lights run, whichever way the path goes over its picture.
-- 4. Every tile lights up, and those that lie on each other do it together.
-- 5. Embers lie only under rows that show.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

local ROOT = if process.args[1] then process.args[1] .. "/" else ""
local CFrame, Vector3, Instance = roblox.CFrame, roblox.Vector3, roblox.Instance

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

-- The clock, and what waits for it.
local START = 1000
local now = START
local waiting = {}
local function resume(thread, ...)
	local ok, err = coroutine.resume(thread, ...)
	assert(ok, err)
end
local fakeTask = {
	wait = function(t)
		table.insert(waiting, { at = now + t, thread = coroutine.running() })
		return coroutine.yield()
	end,
	delay = function(t, f)
		table.insert(waiting, { at = now + t, thread = coroutine.create(f) })
	end,
	spawn = function(f)
		resume(coroutine.create(f))
	end,
}
-- Lune gives another value for the same instance every time, so tables go by a number.
local keys = 0
local function keyOf(inst): number
	local key = inst:GetAttribute("TestKey")
	if not key then
		keys += 1
		key = keys
		inst:SetAttribute("TestKey", key)
	end
	return key
end
local tweens = {}
local tweenService = {
	Create = function(_, inst, info, goal)
		return { Play = function()
			tweens[keyOf(inst)] = { from = inst.Transparency, to = goal.Transparency, at = now, takes = info }
		end }
	end,
}

local place = Instance.new("DataModel")
local world = place:GetService("Workspace")
local camera = { CFrame = CFrame.new(0, 10, 0) }
roblox.implementProperty("Workspace", "CurrentCamera", function()
	return camera
end, function() end)
roblox.implementMethod("Workspace", "GetServerTimeNow", function()
	return now
end)
roblox.implementMethod("Model", "GetPivot", function(m)
	return m.PrimaryPart.CFrame
end)
local tracks = {}
roblox.implementMethod("Animator", "LoadAnimation", function(animator, animation)
	local track
	track = {
		Length = 18, name = animation.AnimationId, at = now, offset = 0, weight = 0, playing = false,
		Play = function(self)
			self.playing = true
		end,
		Stop = function(self)
			self.playing = false
		end,
		AdjustWeight = function(self, weight)
			self.full = weight
		end,
		Destroy = function(self)
			tracks[keyOf(animator)][self] = nil
		end,
		GetMarkerReachedSignal = function()
			return { Connect = function() end }
		end,
	}
	setmetatable(track, {
		__index = function(self, key)
			return if key == "TimePosition" then (now - rawget(self, "at") + rawget(self, "offset")) % 18 else nil
		end,
		__newindex = function(self, key, value)
			if key == "TimePosition" then
				self.at, self.offset = now, value
			else
				rawset(self, key, value)
			end
		end,
	})
	tracks[keyOf(animator)] = tracks[keyOf(animator)] or {}
	tracks[keyOf(animator)][track] = true
	return track
end)

local models = {}
local character = { PrimaryPart = { Position = Vector3.new(0, -500, 0) } }
local services = {
	CollectionService = {
		GetInstanceAddedSignal = function()
			return { Connect = function() end }
		end,
		GetTagged = function()
			return models
		end,
	},
	Players = {
		GetPlayers = function()
			return { { Character = character } }
		end,
	},
	TweenService = tweenService,
}
services.CollectionService.GetInstanceRemovedSignal = services.CollectionService.GetInstanceAddedSignal

local loaded: { [string]: any } = {}
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "FindFirstChild" or key == "WaitForChild" then
				return function(_, name)
					return node(path .. "/" .. name)
				end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/") :: string else path .. "/" .. key)
		end,
	})
end
services.ReplicatedStorage = setmetatable({}, { __index = function()
	return function()
		return node("src/shared")
	end
end })
local function run(path: string): any
	if loaded[path] == nil then
		loaded[path] = luau.load(fs.readFile(ROOT .. path .. ".luau"), {
			debugName = path,
			environment = {
				script = node(path),
				require = function(n)
					return run(n.path)
				end,
				game = { GetService = function(_, name)
					return services[name]
				end },
				workspace = world,
				task = fakeTask,
				os = { clock = function()
					return now
				end },
				Random = { new = function()
					return { NextNumber = function()
						return 0.4
					end }
				end },
				TweenInfo = { new = function(t)
					return t
				end },
				Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = CFrame, Color3 = roblox.Color3, Enum = roblox.Enum, Instance = Instance,
			},
		})()
	end
	return loaded[path]
end
roblox.implementProperty("Texture", "Rotation", function(texture)
	return texture:GetAttribute("Rotation") or 0
end, function(texture, value)
	texture:SetAttribute("Rotation", value)
end)
loaded["src/shared/BarnPen"] = {}
loaded["src/shared/Config/Catalog"] = { get = function(id)
	return { id = id, category = "Paths", size = Vector3.new(8, 0.4, 8) }
end }
loaded["src/shared/Models/DecorRig"] = { TAG = "FV_Clips" }
local clips = run("src/shared/Clips/Decor").clips
loaded["src/shared/Chase/ClipBuilder"] = {
	info = function(name)
		return clips[name] and { loop = true, priority = clips[name].priority }
	end,
	markers = function()
		return {}
	end,
}
loaded["src/client/Chase/AnimationLibrary"] = { contentId = function(name)
	return if clips[name] then name else nil
end }
local PathLayers = run("src/shared/PathLayers")
local PathShape = run("src/shared/PathShape")
local PathFaces = run("src/shared/PathFaces")
local PathMoves = run("src/shared/PathMoves")
local PathSurface = run("src/shared/Models/PathSurface")

-- How far up a scale is in a clip, in degrees, roughly: straight from key to key.
local curves = {}
local function angle(clip: string, joint: string, t: number): number
	local key = clip .. joint
	if not curves[key] then
		curves[key] = {}
		for _, k in clips[clip].keys do
			if k.poses[joint] then
				table.insert(curves[key], { k.t, math.abs(k.poses[joint][1]) + math.abs(k.poses[joint][2]) + math.abs(k.poses[joint][3]) })
			end
		end
	end
	local list = curves[key]
	for n = 2, #list do
		if t <= list[n][1] then
			local a, b = list[n - 1], list[n]
			return a[2] + (b[2] - a[2]) * (t - a[1]) / math.max(b[1] - a[1], 1e-6)
		end
	end
	return 0
end

local function at(x: number, z: number, degrees: number?)
	return { id = "path_dragon", x = x, y = 0, z = z, yaw = math.rad(degrees or 0) }
end
local function build(p, shape)
	local m = Instance.new("Model")
	local stand = CFrame.new(p.x, 0, p.z) * CFrame.Angles(0, p.yaw, 0)
	local function part(name: string, cf, size)
		local new = Instance.new("Part")
		new.Name, new.Size, new.CFrame, new.Parent = name, size, stand * cf, m
		return new
	end
	m.PrimaryPart = part("Body", CFrame.new(0, -0.2, 0), Vector3.new(8, 0.7, 8))
	part("Ember", CFrame.new(0, 0.09, 0), Vector3.new(7.94, 0.05, 7.94))
	for row = 0, 7 do
		for _, half in { "A", "B" } do
			part("PathScale" .. row .. half, CFrame.new(0, 0.15, 3.5 - row), Vector3.new(8, 0.1, 1))
		end
	end
	local controller = Instance.new("AnimationController")
	Instance.new("Animator").Parent = controller
	controller.Parent = m
	m:SetAttribute("Idle", "Path_Dragon_Idle")
	m:SetAttribute("Rig", "path_dragon")
	PathSurface.apply(m, p.id, shape, p, stand)
	m.Parent = world
	return m
end

type Seen = { asleep: number, apart: number, flashes: number, half: number, unseen: number, late: number, bare: number, rows: number }
local function visible(part): number
	local tween = tweens[keyOf(part)]
	if tween then
		local share = if tween.takes <= 0 then 1 else math.clamp((now - tween.at) / tween.takes, 0, 1)
		part.Transparency = tween.from + (tween.to - tween.from) * share
		if share >= 1 then
			tweens[keyOf(part)] = nil
		end
	end
	return 1 - part.Transparency
end

local scenes = {}
local function scene(name: string, paths, step: number?)
	table.insert(scenes, { name = name, paths = paths, step = step, curved = false })
end
local function line(dx: number, dz: number, degrees: number, more: number?)
	local out = {}
	for n = 0, 4 do
		table.insert(out, at(n * dx * (more or 8), n * dz * (more or 8), degrees))
	end
	return out
end
scene("along the scales", line(0, -1, 0))
scene("against the scales", line(0, 1, 0))
scene("across them", line(1, 0, 0))
scene("across them, turned", line(0, 1, 90))
scene("tiles that overlap", line(0, -1, 0, 5))
scene("round a corner", { at(0, 0), at(8, 0), at(16, 0), at(16, 8), at(16, 16), at(16, 24) })
scene("there and back", { at(0, 0), at(0, -8), at(0, -16), at(8, -16), at(16, -16), at(16, -8), at(16, 0) })
scene("a crossing", { at(0, 0), at(0, 8), at(0, -8), at(0, 16), at(8, 0), at(-8, 0) })
scene("on top of each other", { at(0, 0), at(3, 0), at(5, 3), at(2, 5) })
scene("on top of each other and turned", { at(0, 0), at(3, 1, 20), at(5, 4, 50), at(-6, 3, 75) })
scene("a turned bend", { at(0, 20), at(6.86, 18.79, 20), at(12.86, 15.3, 40), at(17.3, 10, 60), at(19.7, 3.4, 80) })
do
	local yard = {}
	for x = 0, 3 do
		for z = 0, 3 do
			table.insert(yard, at(x * 8, z * 8))
		end
	end
	scene("a yard", yard)
end
scene("somebody on it", line(0, -1, 0), 2)

local function play(paths, step: number?, curved: boolean): Seen
	for _, p in paths do
		p.curved = curved
	end
	local shapes = PathShape.join(paths, PathLayers.lifts(paths))
	models, tracks, tweens, waiting = {}, {}, {}, {}
	now = START
	for i, p in paths do
		table.insert(models, build(p, shapes[i]))
	end
	-- Which tiles have scales that rise, and do those on each other rise as one?
	local asleep, apart = 0, 0
	for i, shape in shapes do
		local rows = 0
		for row = 0, 7 do
			rows += if models[i]:FindFirstChild("PathScale" .. row .. "A"):GetAttribute(PathSurface.LIFTS) then 1 else 0
		end
		-- Each has some, unless the ones on it have taken all its room.
		local free = { PathFaces.square(paths[i].x, paths[i].z, paths[i].yaw, 8, 8) }
		for j, other in shapes do
			local cell = other.moves.cell
			if j ~= i and cell then
				for row = 1, 8 do
					if not other.moves.rows or other.moves.rows[row] then
						local q = CFrame.new(cell.x, 0, cell.z) * CFrame.Angles(0, cell.yaw, 0) * Vector3.new(0, 0, 4.5 - row)
						free = PathFaces.without(free, PathFaces.square(q.X, q.Z, cell.yaw, 8, 1))
					end
				end
			end
		end
		asleep += if rows == 0 and PathFaces.areaOf(free) > 24 then 1 else 0
		for j = i + 1, #paths do
			local shared = 64 - PathFaces.areaOf(PathFaces.without({ PathFaces.square(paths[i].x, paths[i].z, paths[i].yaw, 8, 8) }, PathFaces.square(paths[j].x, paths[j].z, paths[j].yaw, 8, 8)))
			if shared > 16 then
				local a, b = models[i], models[j]
				apart += if a:GetAttribute(PathSurface.RUN) == b:GetAttribute(PathSurface.RUN) and a:GetAttribute("Idle") == b:GetAttribute("Idle") then 0 else 1
			end
		end
	end
	loaded["src/client/DecorClips"] = nil
	run("src/client/DecorClips").start()
	local seen = { asleep = asleep, apart = apart, flashes = 0, half = 0, unseen = 0, late = 0, bare = 0, rows = 0 }
	local peaks = {}
	local list = {}
	for i, m in models do
		local scales = {}
		for _, part in m:GetChildren() do
			local row = string.match(part.Name, "^PathScale(%d)")
			if row and part:GetAttribute(PathSurface.LIFTS) then
				table.insert(scales, part)
			end
		end
		local glows = {}
		for _, part in m:GetChildren() do
			if (part.Name == "Ember" or part.Name == "Glow") and part:GetAttribute(PathSurface.LIFTS) then
				table.insert(glows, part)
				local size = 0
				for _, scale in scales do
					if string.sub(scale.Name, -1) == "A" then
						size += 1
					end
				end
				if part.Size.Z > size + 0.01 then
					seen.bare += 1
				end
			end
		end
		list[i] = { scales = scales, glows = glows, animator = m:FindFirstChildWhichIsA("Animator", true) }
	end
	for frame = 1, 24 * 60 do
		now = START + frame / 60
		character.PrimaryPart.Position = if step and frame > 200 and frame < 500 then Vector3.new(paths[step].x, 3, paths[step].z) else Vector3.new(0, -500, 0)
		for n = #waiting, 1, -1 do
			local one = waiting[n]
			if one.at <= now then
				table.remove(waiting, n)
				resume(one.thread)
			end
		end
		if frame < 60 then
			continue -- the clips are only just loaded
		end
		for i, one in list do
			local least = 1
			for _, part in one.scales do
				least = math.min(least, visible(part))
			end
			for _, part in one.scales do
				local much = visible(part)
				seen.half += if much > 0 and much < 1 then 1 else 0
			end
			for _, part in one.glows do
				if visible(part) > 0 and least < 1 then
					seen.flashes += 1
				end
			end
			local track, awake
			for t in tracks[keyOf(one.animator)] or {} do
				if t.name == "Path_Dragon_Awake" then
					awake = t
				else
					track = t
				end
			end
			if awake or not track then
				continue
			end
			local time = track.TimePosition
			if time < 11.6 or track.full == 0.01 then
				continue -- between two waves
			end
			for _, part in one.scales do
				local up = angle(track.name, part.Name, time)
				if up > 1 and visible(part) < 1 then
					seen.unseen += 1
				end
				if up > 30 then
					local key = i .. part.Name
					local peak = peaks[key]
					if not peak or up > peak.up and now - peak.at < 1 then
						peaks[key] = { up = up, at = now, i = i, part = part }
					end
				end
			end
		end
	end
	for _, peak in peaks do
		local run = shapes[peak.i].run
		local p = peak.part.CFrame.Position
		-- The middle of the wave is at a tile a little before its scales are all up.
		local due = PathMoves.WAVE.at + PathMoves.runAt(run, p.X, p.Z, true) * PathMoves.WAVE.pace
		local off = (peak.at - due + 9) % 18 - 9
		seen.late = math.max(seen.late, math.abs(off - 0.1))
		seen.rows += 1
	end
	for _, m in models do
		m:Destroy()
	end
	return seen
end

-- All of them with round corners too (PathCurves).
for n = 1, #scenes do
	local one = scenes[n]
	table.insert(scenes, { name = one.name .. ", curved", paths = one.paths, step = one.step, curved = true })
end
for _, one in scenes do
	local seen = play(one.paths, one.step, one.curved)
	check(one.name .. ": every tile lights up", seen.asleep == 0, seen.asleep .. " don't")
	check(one.name .. ": tiles on each other light up together", seen.apart == 0, seen.apart .. " pairs don't")
	check(one.name .. ": no orange flash", seen.flashes == 0, seen.flashes .. " frames")
	check(one.name .. ": never half see-through", seen.half == 0, seen.half)
	check(one.name .. ": embers only under rows that show", seen.bare == 0, seen.bare)
	check(one.name .. ": scales are seen while they are up", seen.unseen == 0, seen.unseen .. " frames")
	-- Across a tile all its rows rise at once, so half a tile (4 studs) is the most that one can be off.
	check(one.name .. ": rows rise with the lights", seen.rows > 0 and seen.late < 4 * PathMoves.WAVE.pace + 0.1, string.format("%d halves of rows, %.2f s off at most", seen.rows, seen.late))
end
-- The see-through preview of a tile that you place is only the picture.
do
	local p = at(0, 0)
	local m = build(p, PathShape.join({ p }, PathLayers.lifts({ p }))[1])
	PathSurface.alone(m, p.id, 8)
	local before = 1 - m:FindFirstChild("Ember").Transparency
	PathSurface.still(m)
	local shows = 0
	for _, part in m:GetChildren() do
		shows += if part:IsA("BasePart") and part.Name ~= "Surface" and part.Transparency < 1 then 1 else 0
	end
	local surface = m:FindFirstChild("Surface")
	check("the preview while placing is the picture, without embers", before > 0 and shows == 0 and surface ~= nil and surface.Transparency == 0
		and surface.CFrame.Position.Magnitude < 1, shows)
end

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
