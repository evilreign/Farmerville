-- The wave of a joined dragon scale path as a player sees it: plays the real client/DecorClips.luau with a
-- clock of its own, and looks at every square sixty times a second.
--   lune run tests/paths/wave.luau [folder of the game]
-- 1. Only scales come up, all at once: never half see-through, and never the bright embers under them.
-- 2. A scale that is up can be seen, from its first move until it is flat again.
-- 3. The rows rise in one wave over the whole path: tiles that touch or lie on each other are in step.
-- 4. Every tile lights up that has room, no row sticks out of the path, and none lies in another.
-- 5. Where somebody steps on it, the same wave runs out from under their feet, to the front and to the back.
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
			if goal.Transparency == nil then
				inst.Brightness = goal.Brightness -- at once
				return
			end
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
local clips
roblox.implementMethod("Animator", "LoadAnimation", function(animator, animation)
	local track
	track = {
		Length = clips[animation.AnimationId].keys[#clips[animation.AnimationId].keys].t, name = animation.AnimationId, at = now, offset = 0, weight = 0, playing = false,
		Play = function(self)
			self.at, self.offset = now, 0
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
			return if key == "TimePosition" then now - rawget(self, "at") + rawget(self, "offset") else nil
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
local walkers = {} -- where each player is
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
			return #walkers > 0 and walkers or { { Character = character } }
		end,
	},
	TweenService = tweenService,
	ContentProvider = { PreloadAsync = function() end },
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
clips = run("src/shared/Clips/Decor").clips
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
	m.PrimaryPart = part("Hitbox", CFrame.identity, Vector3.new(8, 1, 8))
	m.PrimaryPart.Transparency = 1
	local root = part("HumanoidRootPart", CFrame.identity, Vector3.new(1, 1, 1))
	root.Transparency = 1
	local body = part("Body", CFrame.new(0, -0.2, 0), Vector3.new(8, 0.7, 8))
	part("Ember", CFrame.new(0, 0.09, 0), Vector3.new(7.94, 0.05, 7.94))
	for row = 0, 7 do
		-- As in FarmPack_Paths: two halves with a gap in turn, each hinged at its back.
		for n, half in { "A", "B" } do
			local name = "PathScale" .. row .. half
			local size = Vector3.new(if row % 2 == 0 or n == 2 then 6.98 else 7.98, 0.14, 1.6)
			local aside = if row % 2 == 0 then (if n == 1 then 0.5 else -0.5) else 0
			local joint = Instance.new("Motor6D")
			joint.Name = name
			joint.C0, joint.C1 = CFrame.new(0, 0.25, 4 - row), CFrame.new(-aside, 0, 0.8)
			joint.Part0, joint.Part1 = root, part(name, CFrame.new(aside, 0.05, 3.2 - row), size)
			joint.Parent = root
		end
	end
	local lit = Instance.new("Attachment")
	lit.Name = "Lit"
	local light = Instance.new("PointLight")
	light.Brightness, light.Enabled = 5, false
	light.Parent, lit.Parent = lit, body
	local controller = Instance.new("AnimationController")
	Instance.new("Animator").Parent = controller
	controller.Parent = m
	m:SetAttribute("Idle", "Path_Dragon_Idle")
	m:SetAttribute("Rig", "path_dragon")
	PathSurface.apply(m, p.id, shape, p, stand)
	m.Parent = world
	return m
end

type Seen = { asleep: number, out: number, twice: number, all: number, apart: number, flashes: number, half: number, unseen: number, late: number, rows: number }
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
	-- Where every row of scales is.
	local asleep, out, twice, all = 0, 0, 0, 0
	local picture, rects = {}, {}
	for i, shape in shapes do
		for _, faces in { shape.faces or { PathFaces.square(paths[i].x, paths[i].z, paths[i].yaw, 8, 8) }, shape.more } do
			for _, face in faces do
				table.insert(picture, face)
			end
		end
		for row = 0, 7 do
			local from, to, hinge = math.huge, -math.huge, nil
			for _, d in models[i]:GetDescendants() do
				if d:IsA("Motor6D") and string.match(d.Name, "^PathScale" .. row) and d.Part1:GetAttribute(PathSurface.LIFTS) then
					hinge = d.Part0.CFrame * d.C0
					from, to = math.min(from, -d.C1.X - d.Part1.Size.X / 2), math.max(to, -d.C1.X + d.Part1.Size.X / 2)
				end
			end
			if hinge then
				local q = hinge * Vector3.new((from + to) / 2, 0, -0.5)
				local look = hinge.LookVector
				table.insert(rects, { i = i, face = PathFaces.square(q.X, q.Z, math.atan2(-look.X, -look.Z), to - from, 1) })
			end
		end
	end
	local function left(face, others): number
		local rest = { face }
		for _, other in others do
			rest = PathFaces.without(rest, other)
		end
		return PathFaces.areaOf(rest)
	end
	local lit = {}
	for n, a in rects do
		table.insert(lit, a.face)
		out = math.max(out, left(a.face, picture))
		for m = n + 1, #rects do
			twice = math.max(twice, PathFaces.areaOf({ a.face }) - left(a.face, { rects[m].face }))
		end
	end
	local size, dark = 0, 0
	for i, p in paths do
		local own = PathFaces.square(p.x, p.z, p.yaw, 8, 8)
		size += 64 - left(own, picture)
		local still = left(own, lit)
		dark += still
		asleep += if still - left(own, picture) > 40 then 1 else 0
	end
	all = 1 - dark / size
	loaded["src/client/DecorClips"] = nil
	run("src/client/DecorClips").start()
	local seen = { asleep = asleep, out = out, twice = twice, all = all, flashes = 0, half = 0, unseen = 0, late = 0, apart = 0, rows = 0 }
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
			if part:IsA("BasePart") and not string.match(part.Name, "^PathScale%d") and part.Name ~= "Surface" and part.Name ~= "Under" and part.Name ~= "Edge" then
				table.insert(glows, part)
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
				if visible(part) > 0 then
					seen.flashes += 1
				end
			end
			local track, awake
			for t in tracks[keyOf(one.animator)] or {} do
				if string.match(t.name, "^Path_Dragon_Step") then
					awake = if t.TimePosition < t.Length then t else awake
				else
					track = t
				end
			end
			if awake or not track then
				continue
			end
			local time = track.TimePosition % 18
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
		local p
		for _, d in models[peak.i]:GetDescendants() do
			if d:IsA("Motor6D") and d.Part1 == peak.part then
				p = d.Part0.CFrame * d.C0 * Vector3.new(0, 0, -0.5) -- nothing plays here, so the part itself isn't there
			end
		end
		-- The middle of the wave is at a tile a little before its scales are all up.
		local due = PathMoves.WAVE.at + PathMoves.runAt(run, p.X, p.Z, true) * PathMoves.WAVE.pace
		local off = (peak.at - due + 9) % 18 - 9
		seen.late = math.max(seen.late, math.abs(off - 0.1))
		seen.rows += 1
		peak.p = p
	end
	-- Between two rows near each other there is no more time than the wave needs from one to the other.
	for _, a in peaks do
		for _, b in peaks do
			local way = (a.p - b.p).Magnitude
			if a.i < b.i and way < 10 then
				local off = math.abs((a.at - b.at + 9) % 18 - 9)
				seen.apart = math.max(seen.apart, off - way * PathMoves.WAVE.pace)
			end
		end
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
	check(one.name .. ": every tile lights up", seen.asleep == 0 and seen.all > 0.6, string.format("%d don't, %.0f%% of the path does", seen.asleep, seen.all * 100))
	check(one.name .. ": no row sticks out or lies in another", seen.out < 0.5 and seen.twice < 0.05, string.format("%.2f, %.2f", seen.out, seen.twice))
	check(one.name .. ": near tiles are in step", seen.apart < 0.2, string.format("%.2f s", seen.apart))
	check(one.name .. ": nothing but scales shows", seen.flashes == 0, seen.flashes .. " frames")
	check(one.name .. ": never half see-through", seen.half == 0, seen.half)
	check(one.name .. ": scales are seen while they are up", seen.unseen == 0, seen.unseen .. " frames")
	check(one.name .. ": rows rise with the lights", seen.rows > 0 and seen.late < 0.3, string.format("%d halves of rows, %.2f s off at most", seen.rows, seen.late))
end
-- From under somebody's feet. `who`: where each player is at a time, or nil.
local function walk(name: string, paths, seconds: number, who: { (number) -> any }, looks: { [string]: any })
	for _, p in paths do
		p.curved = looks.curved or false
	end
	local shapes = PathShape.join(paths, PathLayers.lifts(paths))
	models, tracks, tweens, waiting = {}, {}, {}, {}
	now = START - START % 18 + (looks.at or 0.5)
	local from = now
	for i, p in paths do
		table.insert(models, build(p, shapes[i]))
	end
	walkers = {}
	for n in who do
		walkers[n] = { Character = { PrimaryPart = { Position = Vector3.new(0, -500, 0) } } }
	end
	loaded["src/client/DecorClips"] = nil
	run("src/client/DecorClips").start()
	local rows, list = {}, {}
	for i, m in models do
		local animator = m:FindFirstChildWhichIsA("Animator", true)
		for _, d in m:GetDescendants() do
			if d:IsA("Motor6D") and d.Part1:GetAttribute(PathSurface.LIFTS) then
				local p = d.Part0.CFrame * d.C0 * Vector3.new(0, 0, -0.5)
				table.insert(list, { i = i, part = d.Part1, animator = animator, p = p, ups = {}, middle = m.PrimaryPart.CFrame.Position })
			end
		end
	end
	local unseen, cut, dark = 0, 0, 0
	local last = {}
	for frame = 1, seconds * 60 do
		now = from + frame / 60
		for n, where in who do
			walkers[n].Character.PrimaryPart.Position = where(frame / 60) or Vector3.new(0, -500, 0)
		end
		for n = #waiting, 1, -1 do
			local one = waiting[n]
			if one.at <= now then
				table.remove(waiting, n)
				resume(one.thread)
			end
		end
		for _, one in list do
			local key = keyOf(one.animator)
			local track
			for t in tracks[key] or {} do
				if string.match(t.name, "^Path_Dragon_Step") and t.TimePosition < t.Length and t.TimePosition >= 0 then
					cut += if track then 1 else 0 -- two at once
					track = t
				end
			end
			if not track then
				continue
			end
			local begun = now - track.TimePosition
			if last[key] and begun - last[key] > 0.05 and begun - last[key] < 3 then
				cut += 1
			end
			last[key] = begun
			local up = angle(track.name, one.part.Name, track.TimePosition)
			unseen += if up > 1 and visible(one.part) < 1 then 1 else 0
			local light = models[one.i]:FindFirstChild("Lit", true):FindFirstChildOfClass("PointLight")
			dark += if up > 30 and light.Brightness < 5 then 1 else 0
			local top = one.ups[#one.ups]
			if up > 30 then
				if not top or now - top.last > 0.5 then
					table.insert(one.ups, { at = now, up = up, last = now })
				elseif up > top.up then
					top.at, top.up, top.last = now, up, now
				end
			end
		end
	end
	for _, d in models do
		local light = d:FindFirstChild("Lit", true):FindFirstChildOfClass("PointLight")
		dark += if light.Enabled and looks.ends then 1 else 0
	end
	local least, most, off = math.huge, 0, 0
	local away = math.huge
	for _, one in list do
		least, most = math.min(least, #one.ups), math.max(most, #one.ups)
		if looks.feet and one.ups[1] then
			-- How far from the feet, in the frame of the path.
			local frame = shapes[one.i].frame
			local c, s = math.cos(frame.yaw), math.sin(frame.yaw)
			local dx, dz = one.p.X - looks.feet.X, one.p.Z - looks.feet.Z
			local z = dx * s + dz * c
			local wait = one.ups[1].at - from - looks.steps - 0.38
			local far = math.abs(z) * PathMoves.WAVE.pace
			off = math.max(off, far - wait, wait - far - 0.25 * PathMoves.WAVE.pace * math.sqrt(dx * dx + dz * dz))
			away = math.min(away, wait)
		end
	end
	check(name .. ": everything comes up", least >= 1 and most <= (looks.most or 1), least .. " to " .. most .. " times")
	check(name .. ": never cut short or unseen", cut == 0 and unseen == 0, cut .. ", " .. unseen)
	check(name .. ": lit while the scales are up", dark == 0, dark)
	if looks.feet then
		check(name .. ": out from the feet, in order", off < 0.25 and away < 0.2, string.format("%.2f s off, %.2f s until the first", off, away))
	end
	for _, m in models do
		m:Destroy()
	end
	walkers = {}
end
for _, curved in { false, true } do
	local more = if curved then ", curved" else ""
	for _, one in scenes do
		if one.curved == curved and not one.step then
			for _, k in { 1, math.ceil(#one.paths / 2), #one.paths } do
				local feet = Vector3.new(one.paths[k].x + 0.3, 3, one.paths[k].z - 0.7)
				walk("feet on tile " .. k .. ", " .. one.name, one.paths, 11, { function(t)
					return if t > 1 then feet else nil
				end }, { feet = feet, steps = 1, curved = curved, ends = true })
			end
		end
	end
	local long = {}
	for n = 0, 9 do
		table.insert(long, at(0, -8 * n))
	end
	walk("running along" .. more, long, 11, { function(t)
		return if t > 1 and t < 6 then Vector3.new(0.5, 3, 3 - 16 * (t - 1)) else nil
	end }, { most = 3, curved = curved })
	walk("walking back and forth" .. more, long, 17, { function(t)
		return Vector3.new(0.5, 3, -36 + 20 * math.sin(t))
	end }, { most = 5, curved = curved, at = 2 })
	walk("three players" .. more, long, 12, {
		function(t)
			return if t > 1 then Vector3.new(0, 3, 0) else nil
		end,
		function(t)
			return if t > 2 then Vector3.new(0, 3, -72) else nil
		end,
		function(t)
			return if t > 3.5 then Vector3.new(0, 3, -36) else nil
		end,
	}, { most = 2, curved = curved })
	walk("the wave of the path comes by" .. more, long, 12, { function(t)
		return if t > 2 then Vector3.new(0, 3, -36) else nil
	end }, { curved = curved, at = 11 })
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
