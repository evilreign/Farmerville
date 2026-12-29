-- The Dino Footprint Stepping Stones as players see them: plays the real client/DecorClips.luau with a clock of its own.
--   lune run tests/dino_stones/check.luau
-- 1. Each foot always shows one stone, and it is only changed while the lava hides it and both are equally hot.
-- 2. All five footprints come by, cold.
-- 3. Whoever comes later, or was away, sees the same as who was there all the time.
-- 4. The item is finished but in no crate.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3, Color3 = roblox.Vector3, roblox.Color3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local CLIP, ID = "Dino_Stones_Idle", "land_dino_stones"
local now = 0
local waiting = {}
local function resume(thread)
	local ok, err = coroutine.resume(thread)
	assert(ok, err)
end
local fakeTask = {
	wait = function(t)
		table.insert(waiting, { at = now + t, thread = coroutine.running() })
		return coroutine.yield()
	end,
	spawn = function(f)
		resume(coroutine.create(f))
	end,
}

local function eased(share: number, direction: string): number
	return if direction == "Out" then math.sin(share * math.pi / 2) else 0.5 - 0.5 * math.cos(share * math.pi)
end
local tweens: { [any]: { [string]: any } } = {}
local function settleTweens()
	for inst, list in tweens do
		for property, t in list do
			local share = if t.info.time <= 0 then 1 else math.clamp((now - t.at) / t.info.time, 0, 1)
			local k = eased(share, t.info.direction)
			inst[property] = if typeof(t.to) == "Color3" then t.from:Lerp(t.to, k) else t.from + (t.to - t.from) * k
			if share >= 1 then
				list[property] = nil
			end
		end
	end
end

local file = luau.load(fs.readFile("src/shared/Clips/Decor.luau"), { debugName = "clips" })()
local clip = file.clips[CLIP]
local LENGTH = clip.keys[#clip.keys].t
local function lavaUp(joint: string, t: number): number
	local before
	for _, key in clip.keys do
		local pose = key.poses[joint]
		if pose then
			if key.t >= t then
				return if before then before[2] + (pose[5] - before[2]) * (t - before[1]) / (key.t - before[1]) else pose[5]
			end
			before = { key.t, pose[5] }
		end
	end
	return 0
end

local rigs = luau.load(fs.readFile("src/shared/Config/DecorRigs.luau"), { debugName = "rigs", environment = { Color3 = Color3, Vector3 = Vector3 } })()
local rig = rigs[ID]

local function part(name: string, hidden: boolean)
	local look = { EmissiveStrength = rig.heats[name].cold, Color = Color3.new(1, 1, 1) }
	return { Name = name, Transparency = if hidden then 1 else 0, look = look, IsA = function(_, class)
		return class == "BasePart"
	end, FindFirstChildOfClass = function(_, class)
		return if class == "SurfaceAppearance" then look else nil
	end }
end

local eye = { x = 0 }
local function newModel(x: number)
	local parts = {}
	for name in rig.heats do
		parts[name] = part(name, table.find(rig.hides, name) ~= nil)
	end
	local m = { parts = parts, tracks = {}, Parent = true, PrimaryPart = nil }
	local animator = { LoadAnimation = function()
		local track = { Length = 0, at = now, offset = 0, fire = {}, last = 0 }
		function track.Play() end
		function track.Stop()
			m.track = nil
		end
		function track.Destroy() end
		function track.GetMarkerReachedSignal(_, name)
			return { Connect = function(_, f)
				track.fire[name] = f
			end }
		end
		setmetatable(track, {
			__index = function(self, key)
				return if key == "TimePosition" then (now - rawget(self, "at") + rawget(self, "offset")) % LENGTH else nil
			end,
			__newindex = function(self, key, value)
				if key == "TimePosition" then
					self.at, self.offset, self.last = now, value, value
				else
					rawset(self, key, value)
				end
			end,
		})
		m.track, m.loadedAt = track, now + 0.5
		return track
	end }
	function m.GetAttribute(_, name)
		return if name == "Idle" then CLIP elseif name == "Rig" then ID else nil
	end
	function m.FindFirstChild(_, name)
		return parts[name]
	end
	function m.FindFirstChildWhichIsA()
		return animator
	end
	function m.GetDescendants()
		return {}
	end
	function m.IsA()
		return true
	end
	function m.IsDescendantOf()
		return true
	end
	function m.GetPivot()
		return { Position = Vector3.new(x, 0, 0) }
	end
	return m
end

local added
local services = {
	CollectionService = {
		GetInstanceAddedSignal = function()
			return { Connect = function(_, f)
				added = f
			end }
		end,
		GetInstanceRemovedSignal = function()
			return { Connect = function() end }
		end,
		GetTagged = function()
			return {}
		end,
	},
	Players = {},
	TweenService = {
		Create = function(_, inst, info, goal)
			return { Play = function()
				tweens[inst] = tweens[inst] or {}
				for property, to in goal do
					tweens[inst][property] = { from = inst[property], to = to, at = now, info = info }
				end
				settleTweens()
			end }
		end,
		GetValue = function(_, share, _, direction)
			return eased(share, direction.Name)
		end,
	},
}
local function node(path: string)
	return setmetatable({ path = path }, { __index = function(_, key)
		if key == "FindFirstChild" or key == "WaitForChild" then
			return function(_, name)
				return node(path .. "/" .. name)
			end
		end
		return node(if key == "Parent" then string.match(path, "^(.*)/") :: string else path .. "/" .. key)
	end })
end
services.ReplicatedStorage = { FindFirstChild = function()
	return node("src/shared")
end }
local function marks()
	local out = {}
	for _, key in clip.keys do
		for _, name in key.markers do
			table.insert(out, { t = key.t, name = name })
		end
	end
	return out
end
local modules = {
	["src/shared/Config/DecorRigs"] = rigs,
	["src/shared/Models/DecorRig"] = { TAG = "FV_Clips" },
	["src/shared/PathMoves"] = {},
	["src/shared/Models/PathSurface"] = { RUN = "Run" },
	["src/shared/Chase/ClipBuilder"] = { info = function()
		return { loop = true, length = LENGTH }
	end, marks = marks, markers = function()
		local names = {}
		for _, mark in marks() do
			if not table.find(names, mark.name) then
				table.insert(names, mark.name)
			end
		end
		return names
	end },
	["src/client/Chase/AnimationLibrary"] = { contentId = function()
		return "id"
	end },
}
local DecorClips = luau.load(fs.readFile("src/client/DecorClips.luau"), {
	debugName = "DecorClips",
	environment = {
		script = node("src/client/DecorClips"),
		require = function(n)
			return assert(modules[n.path], n.path)
		end,
		game = { GetService = function(_, name)
			return services[name]
		end },
		workspace = {
			CurrentCamera = setmetatable({}, { __index = function()
				return { Position = Vector3.new(eye.x, 0, 0) }
			end }),
			GetServerTimeNow = function()
				return now
			end,
		},
		task = fakeTask,
		TweenInfo = { new = function(time, _, direction)
			return { time = time, direction = if direction then direction.Name else "Out" }
		end },
		Random = Random or { new = function()
			return {}
		end },
		Instance = { new = function()
			return {}
		end },
		Color3 = Color3, Vector3 = Vector3, Enum = roblox.Enum,
	},
})()

local function step(models, seconds: number, each: (() -> ())?)
	for _ = 1, math.round(seconds * 30) do
		now += 1 / 30
		for i = #waiting, 1, -1 do
			if waiting[i].at <= now then
				resume(table.remove(waiting, i).thread)
			end
		end
		for _, m in models do
			local track = m.track
			if track and track.Length == 0 and now > m.loadedAt then
				track.Length = LENGTH
				track.at, track.offset, track.last = now, 0, 0
			elseif track and track.Length > 0 then
				local t = track.TimePosition
				for _, mark in marks() do
					local passed = if t >= track.last then mark.t > track.last and mark.t <= t else mark.t > track.last or mark.t <= t
					if passed then
						track.fire[mark.name]()
					end
				end
				track.last = t
			end
		end
		settleTweens()
		if each then
			each()
		end
	end
end

local function shown(m, foot: string): (string?, number)
	local name, count = nil, 0
	for n, p in m.parts do
		if string.match(n, "^Stone") and string.sub(n, -1) == foot and p.Transparency < 1 then
			name, count = n, count + 1
		end
	end
	return name, count
end

DecorClips.start()
now = 1003
local first = newModel(0)
added(first)
step({ first }, 2)
local wrong, bare, uneven, cold = 0, 0, 0, {}
local last: { [string]: string } = {}
step({ first }, 2 * LENGTH, function()
	for _, foot in { "L", "R" } do
		local name, count = shown(first, foot)
		wrong += if count == 1 then 0 else 1
		if not name then
			continue
		end
		if last[foot] and last[foot] ~= name then
			local up = lavaUp("Lava" .. foot, first.track.TimePosition)
			bare += if up > 0.44 then 0 else 1
			local a, b = first.parts[name].look, first.parts[last[foot]].look
			uneven += if math.abs(a.EmissiveStrength - b.EmissiveStrength) < 0.01 and a.EmissiveStrength > 10.9 then 0 else 1
		end
		last[foot] = name
		if first.parts[name].look.EmissiveStrength < 0.001 then
			cold[name] = true
		end
	end
end)
check("always one stone for each foot", wrong == 0, wrong)
check("stones only change under the lava", bare == 0, bare)
check("and both are as hot then", uneven == 0, uneven)
local n = 0
for _ in cold do
	n += 1
end
check("all footprints come by cold", n == 10, n)

local apart, worst = 0, 0
local function compare(m)
	for name, p in m.parts do
		apart += if (p.Transparency < 1) == (first.parts[name].Transparency < 1) then 0 else 1
		worst = math.max(worst, math.abs(p.look.EmissiveStrength - first.parts[name].look.EmissiveStrength))
	end
end
local models = { first }
for i = 1, 24 do
	local m = newModel(i)
	added(m)
	table.insert(models, m)
	step(models, 1.4)
	compare(m)
	step(models, 5.3)
end
check("who comes later sees the same stones", apart == 0, apart)
check("about as hot", worst < 1.6, worst)
eye.x = 5000
step(models, 40)
eye.x = 0
step(models, 1.5)
apart, worst = 0, 0
local fresh = newModel(3)
added(fresh)
step({ fresh, table.unpack(models) }, 1.5)
for _, m in models do
	for name, p in m.parts do
		apart += if (p.Transparency < 1) == (fresh.parts[name].Transparency < 1) then 0 else 1
	end
end
check("the same after being away", apart == 0, apart)

local source = fs.readFile("src/shared/Config/Catalog.luau")
check("it is held back from the crates", string.find(source, "HELD_BACK = { " .. ID .. " = true }", 1, true) ~= nil)
if failed > 0 then
	error(failed .. " checks failed")
end
